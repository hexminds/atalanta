#!/usr/bin/env python3
"""Unified tiered verification orchestrator for Atalanta (Python 3 stdlib only).

Eliminates ad-hoc, duplicated gate/smoke runs by providing one cross-platform
entry point across five verification tiers (see docs/process/dev-test-playbook.md):

    python tools/verify.py --docs-only            # T0: doc/index/budget gates only
    python tools/verify.py --only fb_console      # T1: targeted TDD boot round(s)
    python tools/verify.py --fast                 # T2: doc gates + core parallel smoke + Golden
    python tools/verify.py                        # T3: doc gates + CTest + full 32-round parallel smoke + Golden
    python tools/verify.py --determinism          # T4: T3 + 2x build-only byte-identity check

Optional flags:
    -j N, --jobs N    parallel Bochs worker count (default min(6, cpu_count); 1=serial)
    --list            list registered boot smoke rounds and exit
"""

from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

REPO_ROOT = Path(__file__).resolve().parent.parent
TOOLS_DIR = REPO_ROOT / "tools"
TESTS_DIR = REPO_ROOT / "tests"

DOC_GATES: list[tuple[str, list[str]]] = [
    ("check_docs", [sys.executable, str(TESTS_DIR / "check_docs.py"), "--selftest"]),
    ("gen_test_docs", [sys.executable, str(TESTS_DIR / "gen_test_docs.py"), "--check"]),
    ("doc_version", [sys.executable, str(TESTS_DIR / "doc_version.py"), "--check"]),
    ("gen_ai_index", [sys.executable, str(TOOLS_DIR / "gen_ai_index.py"), "--check"]),
    ("gen_context_map", [sys.executable, str(TOOLS_DIR / "gen_context_map.py"), "--check"]),
    ("context_budget", [sys.executable, str(TOOLS_DIR / "check_context_budget.py")]),
    ("context_boot", [sys.executable, str(TOOLS_DIR / "check_context_budget.py"), "--boot"]),
]


def clean_env() -> dict[str, str]:
    env = os.environ.copy()
    for key in ("http_proxy", "https_proxy", "HTTP_PROXY", "HTTPS_PROXY", "PYTHONPATH"):
        env.pop(key, None)
    return env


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
    mode.add_argument("--only", metavar="R1,R2", help="T1: build + run only the named boot smoke round(s)")
    mode.add_argument("--fast", action="store_true", help="T2: doc gates + core parallel boot smoke + Golden")
    mode.add_argument("--determinism", action="store_true", help="T4: full close-out + 2x byte-identity check")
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

    if args.docs_only:
        ok = run_doc_gates(env)
        print(f"[verify] docs-only {'PASS' if ok else 'FAIL'} in {time.time() - t0:.2f}s", flush=True)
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

    tier = "determinism" if args.determinism else "full"
    print(f"[verify] {tier} PASS in {time.time() - t0:.2f}s", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
