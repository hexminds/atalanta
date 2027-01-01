#!/usr/bin/env python3

# Copyright (c) 2026 Hexminds Technology Co., Ltd.
# SPDX-License-Identifier: Apache-2.0

"""Size gate for the session-start context and per-file records.

Python 3 standard library only (INV-05). The auto-generated `.ai/STATUS.md` board and
the latest handoff are read at session start; the milestone status snapshot is read on
demand, and handoffs and task cards are capped per file so one long record does not
raise the cost of every later session.

Usage:
    python tools/check_context_budget.py
    python tools/check_context_budget.py --boot
    python tools/check_context_budget.py --selftest
"""

from __future__ import annotations

import argparse
import re
import sys
import tempfile
from pathlib import Path

import env_config  # noqa: F401

ROOT = Path(__file__).resolve().parent.parent
KB = 1024

RULES: tuple[tuple[str, int, str, str | None], ...] = (
    (".ai/STATUS.md", 6 * KB, "auto-generated status board (session-start quick view)", None),
    ("docs/development-status.md", 24 * KB, "milestone status snapshot (read on demand)", None),
    ("docs/context-map.md", 32 * KB, "section locator (read on demand)", None),
    ("AGENTS.md", 16 * KB, "AI contract (injected every session)", None),
    (".ai/sessions/SESSION-*.md", 8 * KB, "one session handoff", "2026-12-02"),
    ("tracking/task-cards/TC-*.md", 24 * KB, "one task card", "2026-12-02"),
)

SESSION_DATE_RE = re.compile(r"SESSION-(\d{4})(\d{2})(\d{2})-")
CARD_DATE_RE = re.compile(r"^created:\s*(\d{4})-(\d{2})-(\d{2})\s*$", re.MULTILINE)


def file_date(path: Path, glob: str) -> str | None:
    if glob.endswith("SESSION-*.md"):
        match = SESSION_DATE_RE.search(path.name)
        if match:
            return f"{match.group(1)}-{match.group(2)}-{match.group(3)}"
        return None
    if glob.endswith("TC-*.md"):
        head = path.read_text(encoding="utf-8", errors="replace")[:600]
        match = CARD_DATE_RE.search(head)
        if match:
            return f"{match.group(1)}-{match.group(2)}-{match.group(3)}"
    return None


def measure(glob: str, root: Path) -> list[Path]:
    if "/" in glob:
        head, tail = glob.rsplit("/", 1)
        base = root / head
        return sorted(p for p in base.rglob(tail) if p.is_file()) if base.is_dir() else []
    path = root / glob
    return [path] if path.is_file() else []


def check_root(root: Path, rules=RULES) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    notes: list[str] = []
    for glob, cap, label, since in rules:
        files = measure(glob, root)
        if not files:
            continue
        sizes = sorted(((path.stat().st_size, path) for path in files), reverse=True)
        notes.append(f"{label}: {len(files)} file(s), largest {sizes[0][0] / KB:.1f} KB / cap {cap / KB:.0f} KB")
        for size, path in sizes:
            if size <= cap:
                continue
            if since is not None:
                date = file_date(path, glob)
                if date is not None and date < since:
                    continue
            rel = path.relative_to(root).as_posix()
            errors.append(f"{rel}: {size / KB:.1f} KB exceeds the {cap / KB:.0f} KB cap ({label})")
    return errors, notes


def boot_files(root: Path) -> list[tuple[str, Path]]:
    items: list[tuple[str, Path]] = []
    agents = root / "AGENTS.md"
    if agents.is_file():
        items.append(("AGENTS.md (injected)", agents))
    ai_status = root / ".ai" / "STATUS.md"
    if ai_status.is_file():
        items.append((".ai/STATUS.md (auto status board)", ai_status))
    else:
        status = root / "docs" / "development-status.md"
        if status.is_file():
            items.append(("development-status.md (read whole)", status))
    sessions = root / ".ai" / "sessions"
    if sessions.is_dir():
        names = sorted(
            (p for p in sessions.rglob("SESSION-*.md") if p.parent == sessions),
            key=lambda p: p.name,
            reverse=True,
        )
        if names:
            items.append((f"{names[0].name} (latest handoff)", names[0]))
    return items


def estimate_tokens(path: Path) -> int:
    text = path.read_text(encoding="utf-8", errors="replace")
    cjk = sum(1 for char in text if "\u4e00" <= char <= "\u9fff")
    return int(cjk * 0.65 + (len(text) - cjk) / 3.8)


def check_boot(root: Path, max_tokens: int) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    notes: list[str] = []
    total = 0
    for label, path in boot_files(root):
        tokens = estimate_tokens(path)
        total += tokens
        notes.append(f"{label}: {path.stat().st_size / KB:.1f} KB ~= {tokens:,} tokens")
    notes.append(f"startup total ~= {total:,} tokens / cap {max_tokens:,}")
    if total > max_tokens:
        errors.append(
            f"startup reading is ~= {total:,} tokens, above the {max_tokens:,} cap: "
            "move history from status into the development log first"
        )
    return errors, notes


def selftest() -> int:
    failures: list[str] = []
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "docs").mkdir()
        (root / ".ai" / "sessions").mkdir(parents=True)
        (root / "docs" / "development-status.md").write_text("ok", encoding="utf-8")
        errors, notes = check_root(root, (("docs/development-status.md", 100, "sample", None),))
        if errors or not notes:
            failures.append("a small file must pass and produce a note")
        (root / "docs" / "development-status.md").write_text("x" * 200, encoding="utf-8")
        errors, _ = check_root(root, (("docs/development-status.md", 100, "sample", None),))
        if not errors:
            failures.append("an oversized file must fail")
        archived = root / ".ai" / "sessions" / "archive" / "2026-11" / "SESSION-20261101-01.md"
        archived.parent.mkdir(parents=True)
        archived.write_text("y" * 200, encoding="utf-8")
        errors, _ = check_root(root, ((".ai/sessions/SESSION-*.md", 100, "handoff", "2026-12-02"),))
        if errors:
            failures.append("records older than the effective date must pass")
        current = root / ".ai" / "sessions" / "SESSION-20261202-01.md"
        current.write_text("z" * 200, encoding="utf-8")
        errors, _ = check_root(root, ((".ai/sessions/SESSION-*.md", 100, "handoff", "2026-12-02"),))
        if not errors:
            failures.append("records on or after the effective date must be checked")
    for item in failures:
        print(f"selftest: {item}")
    if not failures:
        print("selftest: ok")
    return 0 if not failures else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check session-start context size budgets")
    parser.add_argument("--selftest", action="store_true", help="run the self-test in a temporary directory")
    parser.add_argument("--boot", action="store_true", help="estimate the startup reading cost")
    parser.add_argument("--max-tokens", type=int, default=20000, help="warning threshold for --boot")
    args = parser.parse_args(argv)

    if args.selftest:
        return selftest()

    if args.boot:
        errors, notes = check_boot(ROOT, args.max_tokens)
        for note in notes:
            print(f"- {note}")
        if errors:
            print("")
            for error in errors:
                print(f"FAIL {error}")
            return 1
        print("context-boot: ok")
        return 0

    errors, notes = check_root(ROOT)
    for note in notes:
        print(f"- {note}")
    if errors:
        print("")
        for error in errors:
            print(f"FAIL {error}")
        print("")
        print("Trim by moving history into tracking/development-log.md; keep only current facts here.")
        return 1
    print("context-budget: ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
