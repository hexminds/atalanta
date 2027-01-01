#!/usr/bin/env python3

# Copyright (c) 2026 Hexminds Technology Co., Ltd.
# SPDX-License-Identifier: Apache-2.0

"""Unified tiered verification orchestrator for Atalanta (Python 3 stdlib only).

Eliminates ad-hoc, duplicated gate/smoke runs by providing one cross-platform
entry point across five verification tiers (see docs/process/dev-test-playbook.md):

    python tools/verify.py --docs-only            # T0: doc/index/budget gates only
    python tools/verify.py --gates-only           # T0+: fast doc/index/budget gates for post-Handoff closeout
    python tools/verify.py --only fb_console      # T1: targeted TDD boot round(s)
    python tools/verify.py --fast                 # T2: doc gates + core parallel smoke + Golden
    python tools/verify.py                        # T3: doc gates + CTest + full 32-round parallel smoke + Golden (stamps .verify_stamp.json)
    python tools/verify.py --determinism          # T4: T3 + 2x build-only byte-identity check (stamps .verify_stamp.json)

Optional flags:
    --force           ignore .verify_stamp.json and force full build/smoke re-run
    -j N, --jobs N    parallel Bochs worker count (default min(6, cpu_count); 1=serial)
    --list            list registered boot smoke rounds and exit
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

REPO_ROOT = Path(__file__).resolve().parent.parent
TOOLS_DIR = REPO_ROOT / "tools"
STAMP_FILE = REPO_ROOT / ".verify_stamp.json"
TIER_RANK = {"t3": 1, "t4_determinism": 2}

if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))
import env_config as ec  # noqa: E402

DOC_GATES: list[tuple[str, list[str]]] = [
    ("check_docs", [sys.executable, str(TOOLS_DIR / "check_docs.py"), "--selftest"]),
    ("gen_test_docs", [sys.executable, str(TOOLS_DIR / "gen_test_docs.py"), "--check"]),
    ("doc_version", [sys.executable, str(TOOLS_DIR / "doc_version.py"), "--check"]),
    ("gen_ai_index", [sys.executable, str(TOOLS_DIR / "gen_ai_index.py"), "--check"]),
    ("gen_context_map", [sys.executable, str(TOOLS_DIR / "gen_context_map.py"), "--check"]),
    ("context_budget", [sys.executable, str(TOOLS_DIR / "check_context_budget.py")]),
    ("context_boot", [sys.executable, str(TOOLS_DIR / "check_context_budget.py"), "--boot"]),
    ("check_copyright", [sys.executable, str(TOOLS_DIR / "check_copyright.py")]),
]


def clean_env() -> dict[str, str]:
    return ec.sanitized_env()


def _git_stdout(args: list[str], env: dict[str, str]) -> str:
    p = subprocess.run(
        ["git", *args],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    return p.stdout or ""


def _is_doc_only_path(rel: str) -> bool:
    norm = rel.replace("\\", "/").removeprefix("./")
    return (
        norm == ".verify_stamp.json"
        or norm.startswith(".ai/")
        or norm.startswith("docs/site/")
        or norm.endswith(".md")
    )


def _compute_code_fingerprint(env: dict[str, str], base_ref: str = "HEAD") -> tuple[str, str]:
    """Compute a deterministic SHA-256 over non-doc workspace changes vs base_ref and upstream tools."""
    head = _git_stdout(["rev-parse", "HEAD"], env).strip() or "UNKNOWN"
    h = hashlib.sha256()
    h.update(f"platform={sys.platform}\n".encode("utf-8"))

    changed: set[str] = set()
    for cmd in (["diff", "--name-only", base_ref], ["ls-files", "--others", "--exclude-standard"]):
        for line in _git_stdout(cmd, env).splitlines():
            s = line.strip()
            if s:
                changed.add(s)

    for rel in sorted(changed):
        if _is_doc_only_path(rel):
            continue
        p = REPO_ROOT / rel
        if p.is_file():
            fh = hashlib.sha256(p.read_bytes()).hexdigest()
            h.update(f"file:{rel}:{fh}\n".encode("utf-8"))
        else:
            h.update(f"deleted:{rel}\n".encode("utf-8"))

    # Include resolved upstream toolchain binary stats so rebuilding matumc/tatum invalidates the stamp.
    for name, resolver in (
        ("matumc", ec.resolve_matumc),
        ("tatum", ec.resolve_tatum),
        ("tatum_link", ec.resolve_tatum_link),
    ):
        try:
            tool_path, _ = resolver(env=env)
        except Exception:
            tool_path = None
        if tool_path:
            tp = Path(tool_path)
            try:
                st = tp.stat()
                h.update(f"tool:{name}:{tp.resolve()}:{st.st_size}:{st.st_mtime_ns}\n".encode("utf-8"))
            except OSError:
                h.update(f"tool:{name}:{tool_path}:missing\n".encode("utf-8"))
        else:
            h.update(f"tool:{name}:none\n".encode("utf-8"))

    return h.hexdigest(), head


def _stamp_is_valid(stamp: dict, requested_tier: str, env: dict[str, str]) -> tuple[bool, str]:
    if TIER_RANK.get(str(stamp.get("tier", "")), 0) < TIER_RANK[requested_tier]:
        return False, ""
    stamped_head = str(stamp.get("head", "")).strip()
    if not stamped_head or stamped_head == "UNKNOWN":
        return False, ""
    chk = subprocess.run(
        ["git", "cat-file", "-e", f"{stamped_head}^{{commit}}"],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        check=False,
    )
    if chk.returncode != 0:
        return False, ""
    fp_vs_stamped, _ = _compute_code_fingerprint(env, base_ref=stamped_head)
    return fp_vs_stamped == stamp.get("fingerprint"), fp_vs_stamped


def _load_stamp() -> dict | None:
    if not STAMP_FILE.is_file():
        return None
    try:
        data = json.loads(STAMP_FILE.read_text(encoding="utf-8"))
        if isinstance(data, dict) and data.get("version") == 1:
            return data
    except Exception:
        return None
    return None


def _save_stamp(tier: str, fingerprint: str, head: str) -> None:
    payload = {
        "version": 1,
        "tier": tier,
        "fingerprint": fingerprint,
        "head": head,
        "platform": sys.platform,
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    STAMP_FILE.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def run_step(label: str, cmd: list[str], env: dict[str, str]) -> tuple[bool, float]:
    t0 = time.time()
    print(f"==> [{label}] {' '.join(cmd)}", flush=True)
    proc = subprocess.run(cmd, cwd=str(REPO_ROOT), env=env)
    dur = time.time() - t0
    status = "OK" if proc.returncode == 0 else f"FAIL (rc={proc.returncode})"
    print(f"<== [{label}] {status} in {dur:.2f}s", flush=True)
    return proc.returncode == 0, dur


def run_doc_gates(env: dict[str, str]) -> bool:
    t0 = time.time()
    for label, cmd in DOC_GATES:
        ok, _ = run_step(f"gate:{label}", cmd, env)
        if not ok:
            return False
    print(f"[verify] all {len(DOC_GATES)} document gates passed in {time.time() - t0:.2f}s", flush=True)
    return True


def run_determinism_check(env: dict[str, str]) -> bool:
    tmp_base = REPO_ROOT / "tmp"
    tmp_base.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="det_", dir=tmp_base) as tmp_s:
        d1 = Path(tmp_s) / "run1"
        d2 = Path(tmp_s) / "run2"
        ok1, _ = run_step(
            "determinism:pass1",
            [sys.executable, "-u", str(TOOLS_DIR / "build_os.py"), "--build-only", "--out", str(d1)],
            env,
        )
        if not ok1:
            return False
        ok2, _ = run_step(
            "determinism:pass2",
            [sys.executable, "-u", str(TOOLS_DIR / "build_os.py"), "--build-only", "--out", str(d2)],
            env,
        )
        if not ok2:
            return False
        for img in ("atalanta-floppy.img", "atalanta-root.img"):
            h1 = hashlib.sha256((d1 / img).read_bytes()).hexdigest()
            h2 = hashlib.sha256((d2 / img).read_bytes()).hexdigest()
            if h1 != h2:
                print(f"[verify] determinism FAIL: {img} differs ({h1} vs {h2})", flush=True)
                return False
            print(f"[verify] determinism OK: {img} sha256={h1}", flush=True)
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description="Unified tiered verification orchestrator for Atalanta.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--docs-only", action="store_true", help="T0: run document/index/budget gates only")
    mode.add_argument(
        "--gates-only",
        action="store_true",
        help="T0+: run fast document/index/budget gates only (for post-Handoff closeout)",
    )
    mode.add_argument("--only", metavar="R1,R2", help="T1: build + run only the named boot smoke round(s)")
    mode.add_argument("--fast", action="store_true", help="T2: doc gates + core parallel boot smoke + Golden")
    mode.add_argument("--determinism", action="store_true", help="T4: full close-out + 2x byte-identity check")
    parser.add_argument("--force", action="store_true", help="Ignore .verify_stamp.json and force full re-run")
    parser.add_argument("--list", action="store_true", help="list registered boot smoke rounds and exit")
    parser.add_argument("-j", "--jobs", type=int, default=0, help="parallel Bochs workers (default auto; 1=serial)")
    args = parser.parse_args()

    env = clean_env()
    if args.list:
        return subprocess.run(
            [sys.executable, str(TOOLS_DIR / "build_os.py"), "--list"],
            cwd=str(REPO_ROOT),
            env=env,
        ).returncode

    t0 = time.time()
    jobs_args = ["-j", str(args.jobs)] if args.jobs > 0 else []

    if args.docs_only or args.gates_only:
        tag = "docs-only" if args.docs_only else "gates-only"
        ok = run_doc_gates(env)
        print(f"[verify] {tag} {'PASS' if ok else 'FAIL'} in {time.time() - t0:.2f}s", flush=True)
        return 0 if ok else 1

    if args.only:
        ok, _ = run_step(
            "tdd:only",
            [sys.executable, "-u", str(TOOLS_DIR / "build_os.py"), "--only", args.only] + jobs_args,
            env,
        )
        print(f"[verify] only({args.only}) {'PASS' if ok else 'FAIL'} in {time.time() - t0:.2f}s", flush=True)
        return 0 if ok else 1

    if not run_doc_gates(env):
        print(f"[verify] FAIL in {time.time() - t0:.2f}s", flush=True)
        return 1

    if args.fast:
        ok, _ = run_step(
            "smoke:fast",
            [sys.executable, "-u", str(TOOLS_DIR / "build_os.py"), "--fast", "--check-golden"] + jobs_args,
            env,
        )
        print(f"[verify] fast {'PASS' if ok else 'FAIL'} in {time.time() - t0:.2f}s", flush=True)
        return 0 if ok else 1

    # T3 / T4: check code-fingerprint stamp before running CTest + Bochs + Golden
    requested_tier = "t4_determinism" if args.determinism else "t3"
    fp, head = _compute_code_fingerprint(env)
    if not args.force:
        stamp = _load_stamp()
        if stamp is not None:
            ok_stamp, matched_fp = _stamp_is_valid(stamp, requested_tier, env)
            if ok_stamp:
                print(
                    f"[SKIP] Code/test contents unchanged since last {stamp['tier']} pass "
                    f"({stamp.get('timestamp', 'unknown')}, sha256={matched_fp[:12]}); "
                    "reusing verification result (pass --force to re-run).",
                    flush=True,
                )
                print(f"[verify] {requested_tier} PASS (cached) in {time.time() - t0:.2f}s", flush=True)
                return 0

    # T3 / T4: full close-out (single-config CTest + full parallel Bochs + Golden)
    ok_ctest, _ = run_step(
        "ctest:debug",
        [sys.executable, str(TOOLS_DIR / "build.py"), "-c", "debug", "--test"],
        env,
    )
    if not ok_ctest:
        print(f"[verify] FAIL in {time.time() - t0:.2f}s", flush=True)
        return 1

    ok_smoke, _ = run_step(
        "smoke:full",
        [sys.executable, "-u", str(TOOLS_DIR / "build_os.py"), "--check-golden"] + jobs_args,
        env,
    )
    if not ok_smoke:
        print(f"[verify] FAIL in {time.time() - t0:.2f}s", flush=True)
        return 1

    if args.determinism:
        if not run_determinism_check(env):
            print(f"[verify] FAIL in {time.time() - t0:.2f}s", flush=True)
            return 1

    _save_stamp(requested_tier, fp, head)
    tier = "determinism" if args.determinism else "full"
    print(f"[verify] {tier} PASS in {time.time() - t0:.2f}s", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
