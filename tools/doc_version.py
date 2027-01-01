#!/usr/bin/env python3

# Copyright (c) 2026 Hexminds Technology Co., Ltd.
# SPDX-License-Identifier: Apache-2.0

"""Document version commit lock: a body change without a version bump is rejected.

Usage:
    python tools/doc_version.py --check
    python tools/doc_version.py --bump docs/high-level-design.md
    python tools/doc_version.py --selftest
    python tools/doc_version.py --root <repository root>

Rules (docs/process/document-versioning.md):
  - Compare against HEAD; files absent from HEAD (new documents) need no bump.
  - Body changed while `version` stayed the same -> error.
  - Generated artifacts (test-cases.md, context-map.md) and the ADR template are exempt.
  - Outside a Git repository -> print `skipped` and exit 0.

Exit code: 0 = pass or skipped; 1 = a changed document was not bumped.
"""

from __future__ import annotations

import argparse
import datetime
import re
import subprocess
import sys
from pathlib import Path

import env_config  # noqa: F401

ROOT = Path(__file__).resolve().parent.parent

EXEMPT_NAMES = {"test-cases.md", "context-map.md", "0000-template.md"}
EXEMPT_DIRS = {"superpowers", "zh-Hans"}
VERSION_RE = re.compile(r"^version:\s*(\d+)\.(\d+)\s*$", re.MULTILINE)
DATE_LINE_RE = re.compile(r"^last_reviewed:\s*.*$", re.MULTILINE)


def controlled_files(root: Path) -> list[Path]:
    files = [root / "AGENTS.md"]
    docs = root / "docs"
    if docs.is_dir():
        for path in sorted(docs.rglob("*.md")):
            if EXEMPT_DIRS & set(path.parts) or path.name in EXEMPT_NAMES:
                continue
            files.append(path)
    return [p for p in files if p.is_file()]


def split_frontmatter(text: str) -> tuple[str, str]:
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---":
        return "", text
    for index in range(1, len(lines)):
        if lines[index].strip() == "---":
            return "\n".join(lines[1:index]), "\n".join(lines[index + 1 :])
    return "", text


def read_version(text: str) -> tuple[int, int] | None:
    head, _ = split_frontmatter(text)
    match = VERSION_RE.search(head)
    if not match:
        return None
    return int(match.group(1)), int(match.group(2))


def git(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(root), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def is_git_repo(root: Path) -> bool:
    try:
        result = git(root, "rev-parse", "--is-inside-work-tree")
    except (OSError, subprocess.SubprocessError):
        return False
    return result.returncode == 0 and result.stdout.strip() == "true"


def head_text(root: Path, rel: str) -> str | None:
    result = git(root, "show", f"HEAD:{rel}")
    if result.returncode != 0:
        return None
    return result.stdout


def check(root: Path) -> tuple[bool, list[str], dict[str, int]]:
    if not is_git_repo(root):
        return True, [], {"skipped": 1, "checked": 0, "stale": 0}

    errors: list[str] = []
    checked = 0
    stale = 0
    for path in controlled_files(root):
        rel = path.relative_to(root).as_posix()
        old = head_text(root, rel)
        if old is None:
            continue
        new = path.read_text(encoding="utf-8")
        if old == new:
            continue
        checked += 1
        old_version = read_version(old)
        new_version = read_version(new)
        if old_version is None or new_version is None:
            continue
        if split_frontmatter(old)[1] == split_frontmatter(new)[1]:
            continue
        if new_version == old_version:
            stale += 1
            errors.append(
                f"{rel}: body changed but version is still "
                f"{old_version[0]}.{old_version[1]} (expected "
                f"{old_version[0]}.{old_version[1] + 1})"
            )
    return (not errors), errors, {"skipped": 0, "checked": checked, "stale": stale}


def bump(root: Path, targets: list[str]) -> int:
    today = datetime.date.today().isoformat()
    rc = 0
    for raw in targets:
        path = Path(raw) if Path(raw).is_absolute() else (root / raw).resolve()
        if not path.is_file():
            print(f"doc_version: file does not exist: {raw}")
            rc = 1
            continue
        text = path.read_text(encoding="utf-8")
        version = read_version(text)
        if version is None:
            print(f"doc_version: {raw} has no version field; skipped")
            rc = 1
            continue
        new_version = f"{version[0]}.{version[1] + 1}"
        head, body = split_frontmatter(text)
        if not head:
            print(f"doc_version: {raw} has no frontmatter; skipped")
            rc = 1
            continue
        new_head = VERSION_RE.sub(f"version: {new_version}", head, count=1)
        if DATE_LINE_RE.search(new_head):
            new_head = DATE_LINE_RE.sub(f"last_reviewed: {today}", new_head, count=1)
        new_text = "---\n" + new_head + "\n---\n" + body
        with path.open("w", encoding="utf-8", newline="\n") as handle:
            handle.write(new_text)
        print(f"doc_version: {raw} {version[0]}.{version[1]} -> {new_version}")
    return rc


def _selftest() -> list[str]:
    failures: list[str] = []
    doc = (
        "---\ntitle: sample\ndoc_id: DOC-SAMPLE\nversion: 0.1\nstatus: Accepted\n"
        "owner: tester\nlast_reviewed: 2026-01-01\nsource_of_truth: true\n---\n\n"
        "# sample\n\nbody\n"
    )
    with __import__("tempfile").TemporaryDirectory() as tmp:
        repo = Path(tmp)
        (repo / "docs").mkdir()
        (repo / "AGENTS.md").write_text("---\ntitle: a\nversion: 0.1\n---\n\nrules\n", encoding="utf-8")
        target = repo / "docs" / "sample.md"
        target.write_text(doc, encoding="utf-8")
        git(repo, "init", "-q")
        git(repo, "-c", "user.email=t@example.com", "-c", "user.name=t", "add", "-A")
        git(repo, "-c", "user.email=t@example.com", "-c", "user.name=t", "commit", "-qm", "init")

        ok, errors, _ = check(repo)
        if not ok:
            failures.append(f"selftest baseline must pass: {errors}")

        target.write_text(doc.replace("body\n", "changed body\n"), encoding="utf-8")
        ok2, errors2, stats2 = check(repo)
        if ok2:
            failures.append("selftest did not detect an unbumped body change")
        elif not any("0.2" in error for error in errors2):
            failures.append(f"selftest message does not name the expected version: {errors2}")
        if stats2["stale"] != 1:
            failures.append(f"selftest stale count must be 1, got {stats2['stale']}")

        if bump(repo, ["docs/sample.md"]) != 0:
            failures.append("selftest: --bump failed")
        ok3, errors3, _ = check(repo)
        if not ok3:
            failures.append(f"selftest: still failing after bump: {errors3}")
        if read_version(target.read_text(encoding="utf-8")) != (0, 2):
            failures.append("selftest: --bump did not produce 0.2")

        (repo / "docs" / "new.md").write_text(doc.replace("DOC-SAMPLE", "DOC-NEW"), encoding="utf-8")
        ok4, errors4, _ = check(repo)
        if not ok4:
            failures.append(f"selftest: a new document must not require a bump: {errors4}")

        (repo / "docs" / "test-cases.md").write_text(doc, encoding="utf-8")
        ok5, errors5, _ = check(repo)
        if not ok5:
            failures.append(f"selftest: generated artifacts must be exempt: {errors5}")
    return failures


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Document version commit lock")
    parser.add_argument("--root", type=Path, default=ROOT, help="repository root")
    parser.add_argument("--check", action="store_true", help="check for missing bumps (default)")
    parser.add_argument("--bump", nargs="+", metavar="FILE", help="increment the version of each file")
    parser.add_argument("--selftest", action="store_true", help="verify the lock in a temporary repository")
    args = parser.parse_args(argv)

    if args.bump:
        return bump(args.root, args.bump)

    ok, errors, stats = check(args.root)
    if stats["skipped"]:
        print("doc_version: skipped (not inside a Git repository)")
    elif not ok:
        print(f"doc_version: {len(errors)} document(s) changed without a version bump")
        for error in errors:
            print(f"  - {error}")
        print("  fix: python tools/doc_version.py --bump <file>")
    else:
        print(f"doc_version: OK ({stats['checked']} changed document(s), all bumped)")
    rc = 0 if ok else 1

    if args.selftest:
        failures = _selftest()
        if failures:
            print(f"doc_version selftest: {len(failures)} failure(s)")
            for item in failures:
                print(f"  - {item}")
            rc = 1
        else:
            print("doc_version selftest: OK (baseline / missing bump / bump / new / exempt)")
    return rc


if __name__ == "__main__":
    sys.exit(main())
