#!/usr/bin/env python3

# Copyright (c) 2026 Hexminds Technology Co., Ltd.
# SPDX-License-Identifier: Apache-2.0

"""Unified C/C++ source formatting and static-check entry point for Atalanta.

Aligned with tatum/tools/format.py and matum/tools/format.py. Uses the root
`.clang-format` as the sole style authority (style=file). Does not touch `.mtm`
source files.

Usage:
    python tools/format.py                   # format all tracked C/H files in place
    python tools/format.py --check           # check only; exit 1 on formatting diff
    python tools/format.py --check --staged  # check staged C/H files only (for pre-commit)
    python tools/format.py --tidy            # run clang-tidy (requires compile_commands.json)
"""

from __future__ import annotations

import argparse
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
EXCLUDE: set[str] = set()
C_EXTS = (".c", ".h", ".cpp", ".hpp")


def find_clang_format() -> str | None:
    for name in ("clang-format", "clang-format.exe"):
        found = shutil.which(name)
        if found:
            return found
    return None


def find_clang_tidy() -> str | None:
    for name in ("clang-tidy", "clang-tidy.exe"):
        found = shutil.which(name)
        if found:
            return found
    return None


def tracked_files() -> list[str]:
    try:
        out = subprocess.run(
            ["git", "ls-files"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError) as exc:
        print(f"format: failed to list git tracked files: {exc}", file=sys.stderr)
        return []
    return [
        line.strip().replace("\\", "/")
        for line in out.splitlines()
        if line.strip() and line.strip().replace("\\", "/") not in EXCLUDE and line.strip().endswith(C_EXTS)
    ]


def staged_files() -> list[str]:
    try:
        out = subprocess.run(
            ["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError) as exc:
        print(f"format: failed to list staged files: {exc}", file=sys.stderr)
        return []
    return [
        line.strip().replace("\\", "/")
        for line in out.splitlines()
        if line.strip() and line.strip().replace("\\", "/") not in EXCLUDE and line.strip().endswith(C_EXTS)
    ]


def check(files: list[str], tool: str) -> int:
    bad = []
    for rel in files:
        res = subprocess.run(
            [tool, "--dry-run", "-Werror", f"--style=file:{ROOT / '.clang-format'}", rel],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if res.returncode != 0:
            bad.append(rel)
    if not bad:
        print(f"OK clang-format ({len(files)} files)")
        return 0
    print(f"FAIL clang-format: {len(bad)} file(s) violate .clang-format", file=sys.stderr)
    for rel in bad:
        print(f"  {rel}", file=sys.stderr)
    print("", file=sys.stderr)
    print("Fix: python tools/format.py " + " ".join(bad), file=sys.stderr)
    return 1


def format_in_place(files: list[str], tool: str) -> int:
    changed = []
    for rel in files:
        path = ROOT / rel
        before = path.read_bytes()
        res = subprocess.run(
            [tool, "-i", f"--style=file:{ROOT / '.clang-format'}", rel],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if res.returncode != 0:
            print(f"FAIL clang-format: {rel}", file=sys.stderr)
            if res.stderr:
                print(res.stderr.rstrip(), file=sys.stderr)
            return 1
        if path.read_bytes() != before:
            changed.append(rel)
    print(f"clang-format: scanned {len(files)} file(s), reformatted {len(changed)}")
    for rel in changed:
        print(f"  {rel}")
    return 0


def run_tidy(files: list[str], tool: str) -> int:
    compdb = ROOT / "build" / "debug" / "compile_commands.json"
    if not compdb.is_file():
        compdb = ROOT / "build" / "compile_commands.json"
    if not compdb.is_file():
        print(
            "format: missing compile_commands.json; configure with "
            "cmake --preset debug -DCMAKE_EXPORT_COMPILE_COMMANDS=ON",
            file=sys.stderr,
        )
        return 2
    bad = 0
    for rel in files:
        res = subprocess.run(
            [tool, "-p", str(compdb.parent), "--quiet", rel],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if res.returncode != 0:
            bad += 1
            print(f"FAIL clang-tidy: {rel}", file=sys.stderr)
            if res.stdout:
                print(res.stdout.rstrip(), file=sys.stderr)
    if bad:
        print(f"clang-tidy: {bad} file(s) with warnings", file=sys.stderr)
        return 1
    print(f"OK clang-tidy ({len(files)} files)")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Atalanta C/C++ source formatting and static checks")
    ap.add_argument("--check", action="store_true", help="check only, do not modify files")
    ap.add_argument("--staged", action="store_true", help="check staged C/H files only")
    ap.add_argument("--tidy", action="store_true", help="run clang-tidy instead of clang-format")
    ap.add_argument("files", nargs="*", help="optional subset of paths relative to repo root")
    args = ap.parse_args(argv)

    if args.files:
        files = [f.replace("\\", "/") for f in args.files if f.replace("\\", "/") not in EXCLUDE and f.endswith(C_EXTS)]
    elif args.staged:
        files = staged_files()
    else:
        files = tracked_files()

    if not files:
        print("OK clang-format (no C/H files to check)")
        return 0

    tool = find_clang_tidy() if args.tidy else find_clang_format()
    if not tool:
        name = "clang-tidy" if args.tidy else "clang-format"
        print(f"format: {name} not found; install LLVM and retry", file=sys.stderr)
        return 2

    if args.tidy:
        return run_tidy(files, tool)
    if args.check:
        return check(files, tool)
    return format_in_place(files, tool)


if __name__ == "__main__":
    sys.exit(main())
