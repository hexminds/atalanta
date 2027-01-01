#!/usr/bin/env python3

# Copyright (c) 2026 Hexminds Technology Co., Ltd.
# SPDX-License-Identifier: Apache-2.0

"""Reflow Markdown prose to one paragraph per physical line.

Preserves frontmatter, headings, code fences, tables, horizontal rules and blank
lines. Joins wrapped prose / list items / blockquotes into single physical lines.
Verifies that the multiset of non-space tokens is unchanged (no content lost).

Usage:
    python tools/reflow_md.py           # report files that would change
    python tools/reflow_md.py --write   # apply the reflow
"""
import re
import sys
from pathlib import Path

import env_config  # noqa: F401

ROOT = Path(__file__).resolve().parent.parent

GENERATED = {
    "docs/context-map.md",
    "docs/test-cases.md",
    ".ai/sessions/INDEX.md",
    "tracking/task-cards/INDEX.md",
}

H1_RE = re.compile(r"^#{1,6}\s")
FENCE_RE = re.compile(r"^(```+|~~~+)")
LIST_RE = re.compile(r"^(\s*)([-*+]|\d+[.)])(\s+)(.*)$")
QUOTE_RE = re.compile(r"^(\s*)>\s?")


def is_hr(line: str) -> bool:
    s = line.strip()
    return bool(s) and s[0] in "-*_" and len(s) >= 3 and set(s) == {s[0]}


def gather_list(lines, i):
    n = len(lines)
    out = []
    while i < n:
        line = lines[i]
        s = line.strip()
        if s == "" or is_hr(line) or H1_RE.match(s) or FENCE_RE.match(s) or s.startswith("|") or s.startswith(">"):
            break
        lm = LIST_RE.match(line)
        if not lm:
            break
        indent, marker, _, rest = lm.groups()
        parts = [rest]
        i += 1
        while i < n:
            nx = lines[i]
            ns = nx.strip()
            if ns == "" or is_hr(nx) or H1_RE.match(ns) or FENCE_RE.match(ns) or ns.startswith("|") or ns.startswith(">"):
                break
            nlm = LIST_RE.match(nx)
            if nlm:
                break  # any new list item starts a new physical line
            if not (nx.startswith(" ") or nx.startswith("\t")):
                break  # flush-left content is not a continuation
            parts.append(ns)
            i += 1
        out.append(indent + marker + " " + " ".join(parts))
    return out, i


def gather_quote(lines, i):
    n = len(lines)
    out = []
    while i < n:
        line = lines[i]
        if not line.strip().startswith(">"):
            break
        m = QUOTE_RE.match(line)
        parts = [(line[m.end():] if m else line.lstrip(">")).strip()]
        i += 1
        while i < n:
            nx = lines[i]
            ns = nx.strip()
            if ns == "" or not ns.startswith(">"):
                break
            qm = QUOTE_RE.match(nx)
            inner = (nx[qm.end():] if qm else nx.lstrip(">")).strip()
            if not inner:
                break
            parts.append(inner)
            i += 1
        out.append("> " + " ".join(parts))
    return out, i


def reflow(lines):
    out = []
    i = 0
    n = len(lines)
    if n and lines[0].strip() == "---":
        out.append(lines[0])
        i = 1
        while i < n and lines[i].strip() != "---":
            out.append(lines[i])
            i += 1
        if i < n:
            out.append(lines[i])
            i += 1
    while i < n:
        line = lines[i]
        s = line.strip()
        if s == "":
            out.append(line)
            i += 1
            continue
        if is_hr(line):
            out.append(line)
            i += 1
            continue
        if H1_RE.match(s):
            out.append(line)
            i += 1
            continue
        fm = FENCE_RE.match(s)
        if fm:
            fence = fm.group(1)
            out.append(line)
            i += 1
            while i < n and not lines[i].strip().startswith(fence):
                out.append(lines[i])
                i += 1
            if i < n:
                out.append(lines[i])
                i += 1
            continue
        if s.startswith("|"):
            while i < n and lines[i].strip().startswith("|"):
                out.append(lines[i])
                i += 1
            continue
        if LIST_RE.match(line):
            block, i = gather_list(lines, i)
            out.extend(block)
            continue
        if s.startswith(">"):
            block, i = gather_quote(lines, i)
            out.extend(block)
            continue
        parts = [s]
        i += 1
        while i < n:
            ns = lines[i].strip()
            if (
                ns == ""
                or is_hr(lines[i])
                or H1_RE.match(ns)
                or FENCE_RE.match(ns)
                or ns.startswith("|")
                or ns.startswith(">")
                or LIST_RE.match(lines[i])
            ):
                break
            parts.append(ns)
            i += 1
        out.append(" ".join(parts))
    return out


def content_tokens(text: str) -> list:
    # Blockquote markers (`>`, `>>`) are structural and legitimately collapse when a
    # wrapped blockquote is joined into a single line, so exclude them from the check.
    return [t for t in re.findall(r"\S+", text) if not re.fullmatch(r">+", t)]


def process(path: Path, write: bool) -> bool:
    raw = path.read_bytes()
    text = raw.decode("utf-8")
    crlf = "\r\n" in text
    body = text.replace("\r\n", "\n")
    had_final_newline = body.endswith("\n")
    if had_final_newline:
        body = body[:-1]
    lines = body.split("\n")
    new_lines = reflow(lines)
    new_body = "\n".join(new_lines)
    if had_final_newline:
        new_body += "\n"
    new_text = new_body.replace("\n", "\r\n") if crlf else new_body
    if content_tokens(text) != content_tokens(new_text):
        print(f"TOKEN-MISMATCH {path.relative_to(ROOT).as_posix()}", file=sys.stderr)
        return False
    changed = new_text != text
    if changed and write:
        path.write_bytes(new_text.encode("utf-8"))
    return changed


def main() -> int:
    write = "--write" in sys.argv
    files = sorted(
        p for p in ROOT.rglob("*.md")
        if p.relative_to(ROOT).as_posix() not in GENERATED
    )
    changed = 0
    total = 0
    for path in files:
        total += 1
        try:
            c = process(path, write)
        except Exception as exc:  # noqa: BLE001
            print(f"ERROR {path.relative_to(ROOT).as_posix()}: {exc}", file=sys.stderr)
            return 1
        if c:
            changed += 1
            print(f"{'REWROTE' if write else 'WOULD-CHANGE'} {path.relative_to(ROOT).as_posix()}")
    print(f"summary: {changed}/{total} files changed (write={write})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
