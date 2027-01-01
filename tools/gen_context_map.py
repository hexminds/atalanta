#!/usr/bin/env python3

# Copyright (c) 2026 Hexminds Technology Co., Ltd.
# SPDX-License-Identifier: Apache-2.0

"""Generate docs/context-map.md: document section -> start line -> approximate size.

Python 3 standard library only (INV-05).

Usage:
    python tools/gen_context_map.py           # regenerate
    python tools/gen_context_map.py --check   # verify only
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import env_config  # noqa: F401

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "context-map.md"

# (path, maximum heading level to include)
DOCS = [
    ("docs/index.md", 2),
    ("docs/development-status.md", 2),
    ("docs/charter.md", 2),
    ("docs/requirements.md", 2),
    ("docs/high-level-design.md", 2),
    ("docs/testing.md", 2),
    ("docs/operations.md", 2),
    ("docs/security-privacy.md", 2),
    ("docs/traceability.md", 2),
    ("docs/c-coding-style.md", 2),
    ("docs/roles.md", 2),
    ("docs/plan/roadmap.md", 2),
    ("docs/plan/risks.md", 2),
    ("docs/process/ai-workflow.md", 2),
    ("docs/process/task-card.md", 2),
    ("docs/process/change-control.md", 2),
    ("docs/process/definition-of-done.md", 2),
    ("docs/process/document-versioning.md", 2),
    ("docs/process/session-handoff.md", 2),
    ("docs/process/tdd-policy.md", 2),
]

HEADING_RE = re.compile(r"^(#{1,6})\s+(.+)$")

PREAMBLE = """---
title: Context Map
doc_id: DOC-CONTEXT-MAP
version: 0.1
status: Accepted
owner: funnyddq
last_reviewed: 2026-12-18
category: overview
source_of_truth: false
---

# Context Map

This file answers one question: **which sections should I read for this task**. It is navigation, not a source of truth; content and line numbers follow each document.

- **Read whole**: [`.ai/STATUS.md`](../.ai/STATUS.md) (auto-generated status board, <= 6 KB) and the latest handoff under `.ai/sessions/`; [`development-status.md`](./development-status.md) (<= 24 KB) is a milestone snapshot read on demand.
- **Read by section**: find the start line here, then read 1-3 sections with `Read`'s `offset`/`limit`, never more than 150 lines at a time.
- **Never read whole**: `development-log.md`, `test-cases.md`, `tests/test-cases.cmake`, Golden files and any build output. Locate with `grep`, then read by range.
- **Granularity**: level-two headings. For finer anchors use `grep -n '^### ' <doc>`.
- **`development-log.md` is not listed**: it is appended batch by batch; locate entries with `grep -nE '^## ' tracking/development-log.md`.
- **Line numbers drift**: this table reflects the working tree when it was generated; when a heading is unchanged, relocate it with `grep -n '^## ' <doc>` and regenerate this file.

## 1. Reading recipes by task type

| Task type | Must read | As needed |
| --- | --- | --- |
| Any task | `AGENTS.md`, `.ai/STATUS.md`, latest handoff | Section 2 of this file, `development-status.md` on demand |
| Kernel logic change | `high-level-design.md` sections 1-4, `testing.md` section 1.1 | The matching ADR |
| Boot chain / console change | `high-level-design.md` sections 2-4, `testing.md` section 1.1 | `operations.md` section 2 |
| Documentation batch | `index.md` sections 1/4/5, `testing.md` section 1.1 | The affected documents |
| Build / cross-platform | `operations.md` sections 1-3, `technology-selection.md` | `tools/` build entry |
| Process change | `process/change-control.md` section 1 | The affected process documents |

## 2. Document section index
"""

TRAILER = """## 3. Frequently used locator commands

```sh
grep -nE '^## |^### ' docs/high-level-design.md
grep -nE '^## ' tracking/development-log.md | tail -20
grep -n '^### ' .ai/sessions/INDEX.md
```

## 4. Maintenance

Re-run `python tools/gen_context_map.py` after changing headings; `--check` compares content only. Section headings are the navigation contract, so changing one requires regenerating this file in the same batch. Size ceilings live in `tools/check_context_budget.py`.
"""


def section_kb(lines: list[str], start: int, end: int) -> float:
    total = sum(len(line.encode("utf-8")) + 1 for line in lines[start : end + 1])
    return total / 1024


def render() -> str:
    parts: list[str] = [PREAMBLE]
    for rel, max_level in DOCS:
        path = ROOT / rel
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        lines = text.split("\n")
        size_kb = len(text.encode("utf-8")) / 1024
        parts.append(f"### `{rel}` — {size_kb:,.0f} KB / {len(lines)} lines\n")
        parts.append("| Section | Start line | Approx. KB |")
        parts.append("| --- | --- | --- |")
        heads: list[tuple[int, int, str]] = []
        in_fence = False
        for index, line in enumerate(lines):
            if line.lstrip().startswith("```"):
                in_fence = not in_fence
                continue
            if in_fence:
                continue
            match = HEADING_RE.match(line)
            if not match:
                continue
            level = len(match.group(1))
            if level < 2 or level > max_level:
                continue
            heads.append((index, level, match.group(2).strip()))
        for position, (index, level, title) in enumerate(heads):
            end = len(lines) - 1
            for next_index, next_level, _ in heads[position + 1 :]:
                if next_level <= level:
                    end = next_index - 1
                    break
            label = ("#" * level) + " " + title.replace("|", "\\|")
            parts.append(f"| `{label}` | {index + 1} | {section_kb(lines, index, end):.1f} |")
        parts.append("")
    parts.append(TRAILER)
    return "\n".join(parts)


def keep_current_version(rendered: str) -> str:
    """Keep the version of the existing file; the document gate owns version bumps."""
    if not OUT.is_file():
        return rendered
    current = OUT.read_text(encoding="utf-8")
    match = re.search(r"^version:\s*(\S+)\s*$", current, re.MULTILINE)
    if not match:
        return rendered
    return re.sub(
        r"^version:\s*\S+\s*$",
        f"version: {match.group(1)}",
        rendered,
        count=1,
        flags=re.MULTILINE,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate docs/context-map.md")
    parser.add_argument("--check", action="store_true", help="verify only")
    args = parser.parse_args(argv)

    rendered = keep_current_version(render())
    if args.check:
        current = OUT.read_text(encoding="utf-8") if OUT.is_file() else ""
        if current != rendered:
            print("context-map: docs/context-map.md is stale; rerun this script")
            return 1
        print("context-map: ok")
        return 0

    OUT.write_text(rendered, encoding="utf-8", newline="\n")
    print(f"context-map: wrote {OUT.relative_to(ROOT)} ({len(rendered.encode('utf-8'))} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
