#!/usr/bin/env python3

# Copyright (c) 2026 Hexminds Technology Co., Ltd.
# SPDX-License-Identifier: Apache-2.0

"""Environment diagnostics tool for Atalanta (`python tools/doctor.py`).

Modeled on sibling Matum's tools/doctor.py (Python 3 stdlib only, INV-05).
Checks required and optional developer tools, detects known environment hazards
(duplicate-case proxy vars, missing git hooks, missing Bochs ROMs), and prints
actionable remediation commands for any newly cloned developer machine.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys

TOOLS_DIR = Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import env_config as ec  # noqa: E402


def _run_first_line(cmd: list[str], env: dict[str, str] | None = None) -> tuple[int, str]:
    kwargs = {}
    if os.name == "nt":
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = subprocess.SW_HIDE
        kwargs = {
            "startupinfo": si,
            "creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000),
        }
    try:
        p = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
            timeout=10,
            **kwargs,
        )
        out = ((p.stdout or "") + "\n" + (p.stderr or "")).strip().splitlines()
        return p.returncode, (out[0].strip() if out else "")
    except Exception as exc:
        return -1, str(exc)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Diagnose Atalanta development environment.")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON.")
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Exit non-zero on warnings as well as failures.",
    )
    args = parser.parse_args(argv)

    checks: list[dict] = []

    def add(name: str, level: str, required: bool, detail: str, fix: str = "") -> None:
        checks.append(
            {
                "name": name,
                "status": level,  # OK | WARN | FAIL
                "required": required,
                "detail": detail,
                "fix": fix,
            }
        )

    # 1. Python >= 3.10
    py_ver = platform.python_version()
    py_ok = sys.version_info >= (3, 10)
    add(
        "python",
        "OK" if py_ok else "FAIL",
        True,
        f"{py_ver} ({sys.executable})",
        "" if py_ok else "Install Python 3.10+",
    )

    # 2. Local config (.atalanta.local.json)
    local_cfg, cfg_err = ec.load_local_config()
    if cfg_err:
        add("local_config", "WARN", False, cfg_err, "Fix JSON syntax in .atalanta.local.json")
    elif local_cfg:
        add("local_config", "OK", False, ".atalanta.local.json loaded")
    else:
        add(
            "local_config",
            "OK",
            False,
            "not set (optional; copy .atalanta.local.example.json to override tool paths)",
        )

    # 3. Duplicate-case env vars / poison vars hazard
    dups = ec.detect_duplicate_case_env()
    if dups:
        add(
            "env_duplicate_case",
            "WARN",
            False,
            f"host env has duplicate-case keys: {dups} (tools/*.py auto-sanitizes, but raw shells may fail)",
            "Prefer `python tools/verify.py` or remove duplicate proxy vars from host env",
        )
    else:
        add("env_duplicate_case", "OK", False, "no duplicate-case environment variables")

    # 4. Git & core.hooksPath
    git_exe = shutil.which("git")
    if not git_exe:
        add("git", "FAIL", True, "git not found on PATH", "Install Git")
    else:
        rc, hooks = _run_first_line(
            [git_exe, "-C", str(ec.REPO_ROOT), "config", "--get", "core.hooksPath"]
        )
        if rc == 0 and hooks == ".githooks":
            add("git_hooks", "OK", True, "core.hooksPath = .githooks")
        else:
            add(
                "git_hooks",
                "WARN",
                False,
                f"core.hooksPath = '{hooks or '(unset)'}' (expected '.githooks')",
                "python tools/setup_hooks.py",
            )

    clean_env = ec.sanitized_env()

    # 5. CMake & Ninja (PATH + Visual Studio bundled CMake/Ninja on Windows)
    path_val = clean_env.get(ec.get_path_key(clean_env), "")
    cmake_path = shutil.which("cmake", path=path_val) or ""
    ninja_path = shutil.which("ninja", path=path_val) or ""
    if sys.platform == "win32" and (not cmake_path or not ninja_path):
        try:
            import build as _build_mod

            vs_root = _build_mod._vs_install_path()
            if vs_root:
                vs_cmake = vs_root / "Common7" / "IDE" / "CommonExtensions" / "Microsoft" / "CMake"
                if not cmake_path and (vs_cmake / "CMake" / "bin" / "cmake.exe").is_file():
                    cmake_path = str(vs_cmake / "CMake" / "bin" / "cmake.exe")
                if not ninja_path and (vs_cmake / "Ninja" / "ninja.exe").is_file():
                    ninja_path = str(vs_cmake / "Ninja" / "ninja.exe")
        except Exception:
            pass

    if cmake_path:
        _, ver = _run_first_line([cmake_path, "--version"], env=clean_env)
        add("cmake", "OK", False, f"{ver} ({cmake_path})")
    else:
        add("cmake", "WARN", False, "cmake not found (optional: needed for CTest preset runs)", "Install CMake or VS CMake tools")

    if ninja_path:
        _, ver = _run_first_line([ninja_path, "--version"], env=clean_env)
        add("ninja", "OK", False, f"v{ver} ({ninja_path})")
    else:
        add("ninja", "WARN", False, "ninja not found (optional: needed for CMakePresets.json)", "Install Ninja or VS CMake tools")

    # 6. tatum & tatum-link (+ flat-bin & COFF64 long-symbol capability probe)
    tatum, tatum_src = ec.resolve_tatum(local_cfg=local_cfg, env=clean_env)
    if tatum:
        _, tver = _run_first_line([tatum, "--version"], env=clean_env)
        add("tatum", "OK", True, f"{tatum} (via {tatum_src}; {tver or 'ok'})")
        ok_tatum_cap, msg_tatum_cap = ec.probe_tatum_capabilities(tatum, env=clean_env)
        add(
            "tatum_capabilities",
            "OK" if ok_tatum_cap else "WARN",
            False,
            msg_tatum_cap,
            "" if ok_tatum_cap else "Rebuild ../tatum release binary (>= 6522c142) or point .atalanta.local.json `tatum` to updated build",
        )
    else:
        add(
            "tatum",
            "FAIL",
            True,
            "tatum not found",
            "Build ../tatum, place in .tools/bin, set MATUM_TATUM, or set `tatum` in .atalanta.local.json",
        )

    tlink, tlink_src = ec.resolve_tatum_link(tatum, local_cfg=local_cfg, env=clean_env)
    if tlink:
        add("tatum_link", "OK", True, f"{tlink} (via {tlink_src})")
    else:
        add(
            "tatum_link",
            "FAIL",
            True,
            "tatum-link not found",
            "Build ../tatum, place in .tools/bin, set MATUM_TATUM_LINK, or set `tatum_link` in .atalanta.local.json",
        )

    # 7. matumc (+ x64-freestanding capability probe)
    matumc, matumc_src = ec.resolve_matumc(local_cfg=local_cfg, env=clean_env)
    if matumc:
        add("matumc", "OK", True, f"{matumc} (via {matumc_src})")
        ok_mc_cap, msg_mc_cap = ec.probe_matumc_freestanding(matumc, tatum_exe=tatum, env=clean_env)
        add(
            "matumc_freestanding",
            "OK" if ok_mc_cap else "WARN",
            False,
            msg_mc_cap,
            "" if ok_mc_cap else "Rebuild ../matum release binary or check `matumc` / `tatum` paths in .atalanta.local.json",
        )
    else:
        add(
            "matumc",
            "FAIL",
            True,
            "matumc not found",
            "Build ../matum, place in .tools/bin, set MATUMC, or set `matumc` in .atalanta.local.json",
        )

    # 8. Bochs + BIOS/VGABIOS ROMs (optional for --build-only, required for boot smoke)
    bochs, bochs_src = ec.resolve_bochs(local_cfg=local_cfg, env=clean_env)
    if bochs:
        bdir = Path(bochs).parent
        bios_ok = (bdir / "BIOS-bochs-latest").is_file()
        vga_ok = (bdir / "VGABIOS-lgpl-latest.bin").is_file() or (bdir / "VGABIOS-lgpl-latest").is_file()
        if bios_ok and vga_ok:
            add("bochs", "OK", False, f"{bochs} (via {bochs_src}; BIOS+VGABIOS ROMs ok)")
        else:
            add(
                "bochs",
                "WARN",
                False,
                f"{bochs} (via {bochs_src}; missing BIOS/VGABIOS ROMs in {bdir})",
                "Install complete Bochs 3.1 distribution with BIOS-bochs-latest and VGABIOS-lgpl-latest",
            )
    else:
        add(
            "bochs",
            "WARN",
            False,
            "bochs not found (optional: --build-only works, boot smoke tests will skip)",
            "Install Bochs 3.1, set MATUM_BOCHS, or set `bochs` in .atalanta.local.json",
        )

    fails = sum(1 for c in checks if c["status"] == "FAIL")
    warns = sum(1 for c in checks if c["status"] == "WARN")

    if args.json:
        print(
            json.dumps(
                {
                    "ok": fails == 0 and (not args.strict or warns == 0),
                    "fails": fails,
                    "warnings": warns,
                    "checks": checks,
                },
                indent=2,
            )
        )
    else:
        print("Atalanta Environment Doctor")
        print("=" * 60)
        for c in checks:
            tag = f"[{c['status']:4s}]"
            print(f"  {tag} {c['name']:20s} {c['detail']}")
            if c["fix"] and c["status"] != "OK":
                print(f"         fix: {c['fix']}")
        print("=" * 60)
        print(f"Summary: {len(checks) - fails - warns} ok, {warns} warning(s), {fails} failure(s)")

    if fails > 0 or (args.strict and warns > 0):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
