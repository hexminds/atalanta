#!/usr/bin/env python3
"""Single entry point for C formatting and static analysis.

Formatting uses the repository-root .clang-format as the only baseline; rules are in
docs/c-coding-style.md sections 5 and 9.

Usage:
    python tools/format.py                 # format all managed files in place
    python tools/format.py --check         # check only; exit 1 on differences
    python tools/format.py --check --staged  # check staged files (pre-commit)
    python tools/format.py --tidy          # clang-tidy (needs compile_commands.json)

Managed scope: .c and .h files under src/ and include/atalanta/. Generated files, when
introduced, must be listed in EXCLUDE and regenerated rather than reformatted.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

EXCLUDE: set[str] = set()
SOURCES = ("src", "include/atalanta")


def find_tool(names: tuple[str, ...]) -> str | None:
    for name in names:
        found = shutil.which(name)
        if found:
            return found
    return None


def fallback_files() -> list[str]:
    files: list[str] = []
    for source in SOURCES:
        base = ROOT / source
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*")):
            if path.suffix in {".c", ".h"}:
                files.append(path.relative_to(ROOT).as_posix())
    return [rel for rel in files if rel not in EXCLUDE]


def tracked_files() -> list[str]:
    try:
        out = subprocess.run(
            ["git", "ls-files", "--", *SOURCES],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        return fallback_files()
    files = []
    for line in out.splitlines():
        line = line.strip()
        if line and line not in EXCLUDE and line.endswith((".c", ".h")):
            files.append(line)
    return files


def staged_files() -> list[str]:
    try:
        out = subprocess.run(
            ["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR", "--", *SOURCES],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        print("format: not a Git repository; no staged files to check", file=sys.stderr)
        return []
    files = []
    for line in out.splitlines():
        line = line.strip()
        if line and line not in EXCLUDE and line.endswith((".c", ".h")):
            files.append(line)
    return files


def check(files: list[str], tool: str) -> int:
    bad = []
    for rel in files:
        result = subprocess.run(
            [tool, "--dry-run", "-Werror", f"--style=file:{ROOT / '.clang-format'}", rel],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            bad.append(rel)
    if not bad:
        print(f"OK clang-format ({len(files)} file(s))")
        return 0
    print(f"FAIL clang-format: {len(bad)} file(s) differ from .clang-format", file=sys.stderr)
    for rel in bad:
        print(f"  {rel}", file=sys.stderr)
    print("", file=sys.stderr)
    print("fix: python tools/format.py", file=sys.stderr)
    print("rules: docs/c-coding-style.md sections 5 and 9; do not use --no-verify.", file=sys.stderr)
    return 1


def format_in_place(files: list[str], tool: str) -> int:
    changed = []
    for rel in files:
        path = ROOT / rel
        before = path.read_bytes()
        result = subprocess.run(
            [tool, "-i", f"--style=file:{ROOT / '.clang-format'}", rel],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            print(f"FAIL clang-format: {rel}", file=sys.stderr)
            if result.stderr:
                print(result.stderr.rstrip(), file=sys.stderr)
            return 1
        if path.read_bytes() != before:
            changed.append(rel)
    print(f"clang-format: scanned {len(files)} file(s), reformatted {len(changed)}")
    for rel in changed:
        print(f"  {rel}")
    return 0


def run_tidy(files: list[str], tool: str) -> int:
    build_dir = ROOT / "build"
    compdb = build_dir / "compile_commands.json"
    if not compdb.is_file():
        print(
            "format: build/compile_commands.json is missing; configure once with "
            "cmake -S . -B build -DCMAKE_EXPORT_COMPILE_COMMANDS=ON",
            file=sys.stderr,
        )
        return 2
    bad = 0
    for rel in files:
        result = subprocess.run(
            [tool, "-p", str(build_dir), "--quiet", rel],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            bad += 1
            print(f"FAIL clang-tidy: {rel}", file=sys.stderr)
            if result.stdout:
                print(result.stdout.rstrip(), file=sys.stderr)
    if bad:
        print(f"clang-tidy: {bad} file(s) reported warnings", file=sys.stderr)
        return 1
    print(f"OK clang-tidy ({len(files)} file(s))")
    return 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="C formatting and static analysis entry point")
    parser.add_argument("--check", action="store_true", help="check only, change nothing")
    parser.add_argument("--staged", action="store_true", help="only staged files")
    parser.add_argument("--tidy", action="store_true", help="run clang-tidy instead of clang-format")
    parser.add_argument("files", nargs="*", help="optional file list relative to the repository root")
    args = parser.parse_args(argv)

    if args.files:
        files = [rel for rel in args.files if rel not in EXCLUDE and rel.endswith((".c", ".h"))]
    elif args.staged:
        files = staged_files()
    else:
        files = tracked_files()

    if not files:
        print("OK no files to process")
        return 0

    tool = find_tool(("clang-tidy", "clang-tidy.exe")) if args.tidy else find_tool(
        ("clang-format", "clang-format.exe")
    )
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
    sys.exit(main(sys.argv[1:]))
