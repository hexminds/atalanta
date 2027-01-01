#!/usr/bin/env python3

# Copyright (c) 2026 Hexminds Technology Co., Ltd.
# SPDX-License-Identifier: Apache-2.0

"""Shared environment sanitization, local config and tool discovery for Atalanta.

Modeled on sibling Matum's tools/env_config.py (Python 3 stdlib only, INV-05).

Deterministic tool resolution precedence across machines and shells:
    1. Explicit CLI argument (when provided by caller)
    2. Explicit environment variable (MATUMC / MATUM_COMPILER, MATUM_TATUM,
       MATUM_TATUM_LINK, MATUM_BOCHS)
    3. Repository-local `.atalanta.local.json` (gitignored; see `.atalanta.local.example.json`)
    4. System PATH
    5. Repository `.tools/bin` (for prebuilt toolchain bundles)
    6. Sibling repositories (`../matum`, `../tatum`, deterministic `release` before `debug`) / OS install paths
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile

REPO_ROOT = Path(__file__).resolve().parent.parent

# Single source of truth: docs/process/environment-reproducibility.md.
PYTHON_MIN = (3, 10)
if sys.version_info < PYTHON_MIN:
    print(
        f"[FATAL] Python {'.'.join(map(str, PYTHON_MIN))}+ required to run atalanta tools; "
        f"current is {'.'.join(map(str, sys.version_info[:3]))} at {sys.executable}.",
        file=sys.stderr,
    )
    print(
        "Install a 3.10+ interpreter and ensure `python`/`python3` resolves to it: "
        "docs/process/environment-reproducibility.md.",
        file=sys.stderr,
    )
    sys.exit(1)

POISON_VARS = (
    "http_proxy",
    "https_proxy",
    "HTTP_PROXY",
    "HTTPS_PROXY",
    "PYTHONPATH",
    "PYTHONHOME",
)


def load_local_config(repo_root: Path = REPO_ROOT) -> tuple[dict, str | None]:
    """Load optional `.atalanta.local.json`. Returns (config_dict, error_message)."""
    cfg_path = repo_root / ".atalanta.local.json"
    if not cfg_path.is_file():
        return {}, None
    try:
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return {}, f"{cfg_path.name} must be a JSON object"
        return data, None
    except Exception as exc:
        return {}, f"failed to parse {cfg_path.name}: {exc}"


def detect_duplicate_case_env(env: dict[str, str] | None = None) -> list[list[str]]:
    """Detect environment variable keys that differ only by letter case."""
    src = env if env is not None else os.environ
    buckets: dict[str, list[str]] = {}
    for k in src.keys():
        buckets.setdefault(k.lower(), []).append(k)
    return [sorted(v) for v in buckets.values() if len(v) > 1]


def sanitized_env(base_env: dict[str, str] | None = None) -> dict[str, str]:
    """Return a clean copy of the environment with known poison vars removed."""
    env = dict(base_env if base_env is not None else os.environ)
    for key in list(env.keys()):
        if key in POISON_VARS or key.lower() in (
            "http_proxy",
            "https_proxy",
            "pythonpath",
            "pythonhome",
        ):
            env.pop(key, None)
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def get_path_key(env: dict[str, str]) -> str:
    if sys.platform == "win32":
        for k in env.keys():
            if k.lower() == "path":
                return k
    return "PATH"


def resolve_tool(
    config_key: str,
    env_vars: tuple[str, ...],
    exe_names: tuple[str, ...],
    fallback_candidates: list[Path],
    *,
    local_cfg: dict | None = None,
    env: dict[str, str] | None = None,
    explicit: str = "",
    repo_root: Path = REPO_ROOT,
) -> tuple[str | None, str]:
    """Resolve an executable following the deterministic 6-level precedence chain."""
    env_map = env if env is not None else os.environ
    cfg = local_cfg if local_cfg is not None else load_local_config(repo_root)[0]

    if explicit:
        p = Path(explicit)
        if not p.is_absolute():
            p = repo_root / p
        if p.is_file():
            return str(p.resolve()), "cli"

    for ev_name in env_vars:
        ev = env_map.get(ev_name, "").strip()
        if ev and Path(ev).is_file():
            return str(Path(ev).resolve()), f"env:{ev_name}"

    lv = str(cfg.get(config_key, "") or "").strip()
    if lv:
        p = Path(lv)
        if not p.is_absolute():
            p = repo_root / p
        if p.is_file():
            return str(p.resolve()), ".atalanta.local.json"

    path_val = env_map.get(get_path_key(env_map), "")
    for name in exe_names:
        found = shutil.which(name, path=path_val)
        if found and os.path.isfile(found):
            return str(Path(found).resolve()), "PATH"

    tools_bin = repo_root / ".tools" / "bin"
    for name in exe_names:
        cand = tools_bin / name
        if cand.is_file():
            return str(cand.resolve()), ".tools/bin"

    for cand in fallback_candidates:
        if cand.is_file():
            return str(cand.resolve()), "fallback"

    return None, "missing"


def resolve_matumc(
    local_cfg: dict | None = None,
    env: dict[str, str] | None = None,
    repo_root: Path = REPO_ROOT,
) -> tuple[str | None, str]:
    parent = repo_root.parent
    cands = [
        parent / "matum" / "build" / "debug" / "bin" / "matumc.exe",
        parent / "matum" / "build" / "debug" / "bin" / "matumc",
        parent / "matum" / "build" / "debug" / "matumc.exe",
        parent / "matum" / "build" / "debug" / "matumc",
        parent / "matum" / "build" / "release" / "bin" / "matumc.exe",
        parent / "matum" / "build" / "release" / "bin" / "matumc",
        parent / "matum" / "build" / "release" / "matumc.exe",
        parent / "matum" / "build" / "release" / "matumc",
        parent / "matum" / "build" / "matumc.exe",
        parent / "matum" / "build" / "matumc",
        parent / "matum" / "build-release" / "matumc.exe",
        parent / "matum" / "build-release" / "matumc",
    ]
    exes = ("matumc.exe", "matumc") if sys.platform == "win32" else ("matumc",)
    return resolve_tool(
        "matumc",
        ("MATUMC", "MATUM_COMPILER"),
        exes,
        cands,
        local_cfg=local_cfg,
        env=env,
        repo_root=repo_root,
    )


def _tatum_candidates(exe_names: tuple[str, ...], repo_root: Path) -> list[Path]:
    parent = repo_root.parent
    rels = (
        "tatum/build/debug/bin",
        "tatum/build/release/bin",
        "tatum/build/bin",
        "tatum/build-release/bin",
        "tatum/build-release/bin/Release",
        "tatum/build/bin/Release",
    )
    out: list[Path] = []
    for rel in rels:
        for exe in exe_names:
            out.append(parent / rel / exe)
    return out


def resolve_tatum(
    local_cfg: dict | None = None,
    env: dict[str, str] | None = None,
    repo_root: Path = REPO_ROOT,
) -> tuple[str | None, str]:
    exes = ("tatum.exe", "tatum") if sys.platform == "win32" else ("tatum",)
    return resolve_tool(
        "tatum",
        ("MATUM_TATUM",),
        exes,
        _tatum_candidates(exes, repo_root),
        local_cfg=local_cfg,
        env=env,
        repo_root=repo_root,
    )


def resolve_tatum_link(
    tatum_exe: str | None = None,
    local_cfg: dict | None = None,
    env: dict[str, str] | None = None,
    repo_root: Path = REPO_ROOT,
) -> tuple[str | None, str]:
    exes = ("tatum-link.exe", "tatum-link") if sys.platform == "win32" else ("tatum-link",)
    cands: list[Path] = []
    if tatum_exe:
        for exe in exes:
            cands.append(Path(tatum_exe).parent / exe)
    cands.extend(_tatum_candidates(exes, repo_root))
    return resolve_tool(
        "tatum_link",
        ("MATUM_TATUM_LINK",),
        exes,
        cands,
        local_cfg=local_cfg,
        env=env,
        repo_root=repo_root,
    )


def resolve_bochs(
    local_cfg: dict | None = None,
    env: dict[str, str] | None = None,
    repo_root: Path = REPO_ROOT,
) -> tuple[str | None, str]:
    exes = ("bochs.exe", "bochs") if sys.platform == "win32" else ("bochs",)
    cands = [
        Path(r"C:\Program Files\Bochs-3.1\bochs.exe"),
        Path(r"C:\Program Files (x86)\Bochs-3.1\bochs.exe"),
        Path("/usr/bin/bochs"),
        Path("/usr/local/bin/bochs"),
    ]
    return resolve_tool(
        "bochs",
        ("MATUM_BOCHS",),
        exes,
        cands,
        local_cfg=local_cfg,
        env=env,
        repo_root=repo_root,
    )


def default_jobs(local_cfg: dict | None = None) -> int:
    cfg = local_cfg if local_cfg is not None else load_local_config()[0]
    raw = cfg.get("jobs")
    if isinstance(raw, int) and raw >= 1:
        return raw
    return min(6, os.cpu_count() or 4)


def _hidden_subprocess_kwargs() -> dict:
    if os.name != "nt":
        return {}
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = subprocess.SW_HIDE
    return {
        "startupinfo": si,
        "creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000),
    }


def probe_tatum_capabilities(
    tatum_exe: str,
    env: dict[str, str] | None = None,
) -> tuple[bool, str]:
    """Verify upstream tatum supports flat-bin and COFF64 long-symbol binary offsets."""
    long_sym = "atalanta_doctor_long_symbol_probe"
    asm_win64 = f".code\nPUBLIC {long_sym}\n{long_sym}:\n  ret\nEND\n"
    asm_bin = "bits 16\nnop\n"
    kwargs = _hidden_subprocess_kwargs()
    try:
        with tempfile.TemporaryDirectory(prefix="atalanta_tatum_probe_") as td:
            td_path = Path(td)
            bin_src = td_path / "boot_probe.ttm"
            bin_out = td_path / "boot_probe.bin"
            bin_src.write_text(asm_bin, encoding="ascii")
            p_bin = subprocess.run(
                [tatum_exe, "-f", "bin", "-o", str(bin_out), str(bin_src)],
                capture_output=True,
                text=True,
                env=env,
                timeout=15,
                **kwargs,
            )
            if p_bin.returncode != 0 or not bin_out.is_file() or bin_out.read_bytes() != b"\x90":
                return False, f"flat-bin probe failed (exit={p_bin.returncode})"

            asm_p = td_path / "coff_probe.asm"
            obj_p = td_path / "coff_probe.obj"
            asm_p.write_text(asm_win64, encoding="ascii")
            p_obj = subprocess.run(
                [tatum_exe, "--syntax=masm", "-f", "win64", "-o", str(obj_p), str(asm_p)],
                capture_output=True,
                text=True,
                env=env,
                timeout=15,
                **kwargs,
            )
            if p_obj.returncode != 0 or not obj_p.is_file():
                return False, f"win64 assemble failed (exit={p_obj.returncode})"
            b = obj_p.read_bytes()
            if len(b) < 20:
                return False, "invalid COFF64 header"
            symoff, nsym = struct.unpack_from("<II", b, 8)
            stroff = symoff + nsym * 18
            for i in range(nsym):
                e = symoff + i * 18
                if e + 18 > len(b):
                    break
                raw = b[e : e + 8]
                if raw[:4] == b"\0\0\0\0":
                    (off,) = struct.unpack_from("<I", raw, 4)
                    if b[stroff + off : stroff + off + len(long_sym)] == long_sym.encode("ascii"):
                        return True, "flat-bin + COFF64 long-symbol binary offset OK"
            return False, "legacy ASCII '/offset' encoding (rebuild ../tatum >= 6522c142)"
    except Exception as exc:
        return False, f"probe error: {exc}"


def probe_matumc_freestanding(
    matumc_exe: str,
    tatum_exe: str | None = None,
    env: dict[str, str] | None = None,
) -> tuple[bool, str]:
    """Verify upstream matumc compiles minimal --target=x64-freestanding code."""
    src = "function probe_entry(): i64 {\n    return 0;\n}\n"
    probe_env = dict(env if env is not None else os.environ)
    if tatum_exe:
        probe_env["MATUM_TATUM"] = tatum_exe
    kwargs = _hidden_subprocess_kwargs()
    try:
        with tempfile.TemporaryDirectory(prefix="atalanta_matumc_probe_") as td:
            td_path = Path(td)
            src_p = td_path / "probe.mtm"
            asm_p = td_path / "probe.asm"
            obj_p = td_path / "probe.obj"
            src_p.write_text(src, encoding="ascii")
            proc = subprocess.run(
                [
                    matumc_exe,
                    "--target=x64-freestanding",
                    "--entry",
                    "probe_entry",
                    "-c",
                    str(asm_p),
                    "-o",
                    str(obj_p),
                    str(src_p),
                ],
                capture_output=True,
                text=True,
                env=probe_env,
                timeout=15,
                **kwargs,
            )
            if proc.returncode != 0 or not obj_p.is_file() or obj_p.stat().st_size < 20:
                err_line = ((proc.stderr or "") + "\n" + (proc.stdout or "")).strip().splitlines()
                hint = err_line[0].strip() if err_line else f"exit={proc.returncode}"
                return False, f"x64-freestanding probe failed ({hint})"
            return True, f"x64-freestanding codegen OK ({obj_p.stat().st_size} bytes COFF64)"
    except Exception as exc:
        return False, f"probe error: {exc}"
