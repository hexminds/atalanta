#!/usr/bin/env python3

# Copyright (c) 2026 Hexminds Technology Co., Ltd.
# SPDX-License-Identifier: Apache-2.0

"""Validate the documentation framework (frontmatter, IDs, ADRs, links, index coverage).

Usage:
    python tools/check_docs.py
    python tools/check_docs.py --selftest
    python tools/check_docs.py --root <repository root>

Checks:
  1. AGENTS.md and docs/**/*.md (except docs/superpowers/ and docs/zh-Hans/) carry the
     seven frontmatter fields with legal values.
  2. doc_id (adr_id for ADRs) is globally unique; the template placeholder is skipped.
  3. ADR file names match adr_id, numbers start at 0001 and are contiguous, and
     docs/adr/README.md indexes every ADR.
  4. Relative Markdown links to .md targets resolve to existing files.
  5. docs/index.md registers every file directly under docs/.
  6. Referenced IDs exist: ADR-NNNN, INV-NN, BUG-NNN, SESSION-YYYYMMDD-NN, FR-NN,
     NFR-NN and RISK-NN.
  7. Every requirement defined in docs/requirements.md has a row in docs/traceability.md.
  8. Controlled subdirectories are registered by their manifest (adr/README.md) or by
     docs/index.md (process/, plan/, reference/).
  9. ADR-0047 technology-selection gate: ADRs beyond the ADR-0001..ADR-0046 grandfather
     allowlist carry a 'Technology-selection sync:' line whose referenced selection
     section exists and holds the four element markers plus 2 fenced code blocks
     (an explicit N/A exemption requires a reason).

Exit code: 0 = all checks pass; 1 = problems found.
"""

from __future__ import annotations

import argparse
import re
import shutil
import sys
import tempfile
from pathlib import Path

import env_config  # noqa: F401

ROOT = Path(__file__).resolve().parent.parent

REQUIRED_FIELDS = ("title", "version", "status", "owner", "last_reviewed", "source_of_truth")
DOC_STATUS = {"Draft", "Accepted", "Archived", "Deprecated"}
ADR_STATUS = {"Proposed", "Accepted", "Superseded", "Deprecated", "Rejected"}
VERSION_RE = re.compile(r"^\d+\.\d+$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ADR_FILE_RE = re.compile(r"^(\d{4})-(.+)\.md$")
ADR_ID_RE = re.compile(r"^ADR-(\d{4})$")
LINK_RE = re.compile(r"\]\(([^)\s]+)\)")
DOC_ID_RE = re.compile(r"^[A-Z][A-Z0-9-]*$")

REF_RE = {
    "ADR": re.compile(r"\bADR-(\d{4})\b"),
    "INV": re.compile(r"\bINV-(\d{2})\b"),
    "BUG": re.compile(r"\bBUG-(\d{3})\b"),
    "SESSION": re.compile(r"\bSESSION-(\d{8}-\d{2})\b"),
    "FR": re.compile(r"\bFR-(\d{2,})\b"),
    "NFR": re.compile(r"\bNFR-(\d{2,})\b"),
    "RISK": re.compile(r"\bRISK-(\d{2})\b"),
}
BUG_HEADING_RE = re.compile(r"^##\s+(BUG-\d{3})\b", re.MULTILINE)
REQ_ROW_RE = re.compile(r"^\|\s*((?:N?FR)-\d{2,})\s*\|", re.MULTILINE)
RISK_ROW_RE = re.compile(r"^\|\s*(RISK-\d{2})\s*\|", re.MULTILINE)

# ADR-0047 technology-selection gate: ADRs numbered up to and including 0046 existed
# when ADR-0047 was accepted and are grandfathered; every ADR beyond the allowlist
# must carry a `Technology-selection sync:` line (selection reference or N/A + reason).
GRANDFATHERED_ADRS = frozenset(range(1, 47))
TECH_SYNC_RE = re.compile(r"^Technology-selection sync:\s*(.*)$", re.MULTILINE)
SELECTION_REF_RE = re.compile(r"docs/technology-selection\.md\s*§\s*(\d+(?:\.\d+)*)")
ELEMENT_MARKERS = ("background", "alternative", "rationale", "example")

EXEMPT_DIR_NAMES = {"superpowers", "zh-Hans"}
SUBDIR_MANIFESTS: dict[str, str | None] = {
    "adr": "adr/README.md",
    "process": None,
    "plan": None,
    "reference": None,
}


def controlled_files(root: Path) -> list[Path]:
    files = [root / "AGENTS.md"]
    docs = root / "docs"
    if docs.is_dir():
        for path in sorted(docs.rglob("*.md")):
            if EXEMPT_DIR_NAMES & set(path.parts):
                continue
            files.append(path)
    return [p for p in files if p.is_file()]


def parse_frontmatter(path: Path) -> tuple[dict[str, str] | None, list[str]]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        return None, [f"{path}: cannot read ({exc})"]
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---":
        return None, [f"{path}: missing frontmatter (first line is not ---)"]
    fields: dict[str, str] = {}
    for index in range(1, len(lines)):
        line = lines[index]
        if line.strip() == "---":
            return fields, []
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if ":" not in line:
            return None, [f"{path}:{index + 1}: unparsable frontmatter line: {line!r}"]
        key, _, value = line.partition(":")
        fields[key.strip()] = value.strip()
    return None, [f"{path}: frontmatter is not closed (missing ---)"]


def check_fields(path: Path, fields: dict[str, str], is_adr: bool, skip_values: bool = False) -> list[str]:
    errors: list[str] = []
    rel = path.relative_to(ROOT) if path.is_relative_to(ROOT) else path
    id_key = "adr_id" if is_adr else "doc_id"
    if id_key not in fields:
        errors.append(f"{rel}: frontmatter is missing {id_key}")
    for key in REQUIRED_FIELDS:
        if key not in fields:
            errors.append(f"{rel}: frontmatter is missing field {key}")
    if "title" in fields and not fields["title"]:
        errors.append(f"{rel}: title is empty")
    if skip_values:
        return errors
    if "version" in fields and not VERSION_RE.match(fields["version"]):
        errors.append(f"{rel}: version must be x.y, got {fields['version']!r}")
    allowed = ADR_STATUS if is_adr else DOC_STATUS
    if "status" in fields and fields["status"] not in allowed:
        errors.append(f"{rel}: status={fields['status']!r} is not one of {sorted(allowed)}")
    if "owner" in fields and not fields["owner"]:
        errors.append(f"{rel}: owner is empty")
    if "last_reviewed" in fields and not DATE_RE.match(fields["last_reviewed"]):
        errors.append(f"{rel}: last_reviewed must be YYYY-MM-DD, got {fields['last_reviewed']!r}")
    if "source_of_truth" in fields and fields["source_of_truth"] not in {"true", "false"}:
        errors.append(f"{rel}: source_of_truth must be true/false, got {fields['source_of_truth']!r}")
    if fields.get("status") == "Draft" and fields.get("source_of_truth") == "true":
        errors.append(f"{rel}: status=Draft must not set source_of_truth: true")
    return errors


def archived_session(root: Path, cleaned: str) -> bool:
    name = Path(cleaned).name
    if not name.startswith("SESSION-"):
        return False
    archive = root / ".ai" / "sessions" / "archive"
    return archive.is_dir() and any(archive.rglob(name))


def check_links(path: Path, root: Path) -> tuple[int, list[str]]:
    errors: list[str] = []
    checked = 0
    text = path.read_text(encoding="utf-8")
    for target in LINK_RE.findall(text):
        if target.startswith(("http://", "https://", "mailto:", "#")):
            continue
        if "{" in target or "<" in target:
            continue
        cleaned = target.split("#", 1)[0]
        if not cleaned.endswith(".md"):
            continue
        checked += 1
        resolved = (path.parent / cleaned).resolve()
        if not resolved.exists() and not archived_session(root, cleaned):
            errors.append(f"{path.relative_to(root)}: link target does not exist: {target}")
    return checked, errors


def check_adr(root: Path, docs: dict[Path, dict[str, str]]) -> tuple[int, list[str]]:
    errors: list[str] = []
    adr_dir = root / "docs" / "adr"
    if not adr_dir.is_dir():
        return 0, ["docs/adr/ does not exist"]
    numbers: list[int] = []
    for path in sorted(adr_dir.glob("*.md")):
        if path.name == "README.md":
            continue
        match = ADR_FILE_RE.match(path.name)
        if not match:
            errors.append(f"docs/adr/{path.name}: file name must be NNNN-slug.md")
            continue
        number = int(match.group(1))
        if number == 0:
            continue
        numbers.append(number)
        fields = docs.get(path)
        if fields is None:
            continue
        adr_id = fields.get("adr_id", "")
        id_match = ADR_ID_RE.match(adr_id)
        if not id_match:
            errors.append(f"docs/adr/{path.name}: adr_id must be ADR-NNNN, got {adr_id!r}")
        elif int(id_match.group(1)) != number:
            errors.append(
                f"docs/adr/{path.name}: adr_id {adr_id} does not match file number {number:04d}"
            )
    if numbers:
        missing = [n for n in range(1, max(numbers) + 1) if n not in numbers]
        if missing:
            errors.append(
                "docs/adr/: ADR numbers are not contiguous; missing "
                + ", ".join(f"ADR-{n:04d}" for n in missing)
            )
        duplicated = sorted({n for n in numbers if numbers.count(n) > 1})
        if duplicated:
            errors.append(
                "docs/adr/: duplicated ADR numbers " + ", ".join(f"ADR-{n:04d}" for n in duplicated)
            )
    index = adr_dir / "README.md"
    if index.is_file():
        text = index.read_text(encoding="utf-8")
        for number in sorted(set(numbers)):
            if f"ADR-{number:04d}" not in text:
                errors.append(f"docs/adr/README.md: index is missing ADR-{number:04d}")
    else:
        errors.append("docs/adr/README.md does not exist")
    return len(numbers), errors


def defined_ids(root: Path) -> dict[str, set[str]]:
    defined: dict[str, set[str]] = {kind: set() for kind in REF_RE}
    adr_dir = root / "docs" / "adr"
    if adr_dir.is_dir():
        for path in adr_dir.glob("*.md"):
            match = ADR_FILE_RE.match(path.name)
            if match and int(match.group(1)) != 0:
                defined["ADR"].add(f"ADR-{int(match.group(1)):04d}")
    charter = root / "docs" / "charter.md"
    if charter.is_file():
        defined["INV"] = {f"INV-{n}" for n in REF_RE["INV"].findall(charter.read_text(encoding="utf-8"))}
    bug_log = root / "tracking" / "bug-log.md"
    if bug_log.is_file():
        defined["BUG"] = set(BUG_HEADING_RE.findall(bug_log.read_text(encoding="utf-8")))
    sessions = root / ".ai" / "sessions"
    if sessions.is_dir():
        for path in sessions.rglob("SESSION-*.md"):
            defined["SESSION"].add(path.stem)
    risks = root / "docs" / "plan" / "risks.md"
    if risks.is_file():
        defined["RISK"] = set(RISK_ROW_RE.findall(risks.read_text(encoding="utf-8")))
    requirements = root / "docs" / "requirements.md"
    if requirements.is_file():
        for token in REQ_ROW_RE.findall(requirements.read_text(encoding="utf-8")):
            defined["FR" if token.startswith("FR-") else "NFR"].add(token)
    return defined


def check_id_refs(path: Path, root: Path, defined: dict[str, set[str]]) -> tuple[int, list[str]]:
    errors: list[str] = []
    text = path.read_text(encoding="utf-8")
    checked = 0
    for kind, pattern in REF_RE.items():
        seen: set[str] = set()
        for raw in pattern.findall(text):
            token = f"{kind}-{raw}"
            checked += 1
            if token in seen:
                continue
            seen.add(token)
            if token not in defined[kind]:
                errors.append(f"{path.relative_to(root)}: reference to undefined {token}")
    return checked, errors


def check_traceability(root: Path, defined: dict[str, set[str]]) -> tuple[int, list[str]]:
    tokens = defined["FR"] | defined["NFR"]
    if not tokens:
        return 0, []
    trace = root / "docs" / "traceability.md"
    if not trace.is_file():
        return 0, ["docs/traceability.md does not exist but requirements are defined"]
    text = trace.read_text(encoding="utf-8")
    errors = [
        f"docs/traceability.md: matrix is missing {token}"
        for token in sorted(tokens)
        if token not in text
    ]
    return len(tokens), errors


def check_index(root: Path) -> tuple[int, list[str]]:
    index = root / "docs" / "index.md"
    if not index.is_file():
        return 0, ["docs/index.md does not exist"]
    text = index.read_text(encoding="utf-8")
    listed = 0
    errors: list[str] = []
    for path in sorted((root / "docs").glob("*.md")):
        if path.name == "index.md":
            continue
        listed += 1
        if path.name not in text:
            errors.append(f"docs/index.md: document map does not register {path.name}")
    return listed, errors


def check_subdir_coverage(root: Path) -> tuple[int, list[str]]:
    errors: list[str] = []
    index = root / "docs" / "index.md"
    index_text = index.read_text(encoding="utf-8") if index.is_file() else ""
    checked = 0
    for subdir, manifest_rel in SUBDIR_MANIFESTS.items():
        directory = root / "docs" / subdir
        if not directory.is_dir():
            continue
        if manifest_rel is None:
            manifest_text = index_text
            manifest_label = "index.md"
        else:
            manifest = root / "docs" / manifest_rel
            manifest_text = manifest.read_text(encoding="utf-8") if manifest.is_file() else ""
            manifest_label = manifest_rel
        for path in sorted(directory.glob("*.md")):
            if path.name == "README.md":
                continue
            adr_match = ADR_FILE_RE.match(path.name) if subdir == "adr" else None
            if subdir == "adr" and (not adr_match or int(adr_match.group(1)) == 0):
                continue
            checked += 1
            token = f"ADR-{int(adr_match.group(1)):04d}" if adr_match else path.name
            if token not in manifest_text:
                errors.append(f"{manifest_label}: does not register {subdir}/{path.name}")
    return checked, errors


def _strip_frontmatter(text: str) -> str:
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---":
        return text
    for index in range(1, len(lines)):
        if lines[index].strip() == "---":
            return "\n".join(lines[index + 1 :])
    return text


def _selection_section(text: str | None, section_id: str) -> str | None:
    """Return the section of ``text`` whose heading contains ``section_id``."""
    if text is None:
        return None
    heading_re = re.compile(r"^(#{1,6})\s+(.*)$")
    id_re = re.compile(r"(?<![\d.])" + re.escape(section_id) + r"(?![\d.])")
    lines = text.split("\n")
    start = None
    level = 0
    for index, line in enumerate(lines):
        match = heading_re.match(line)
        if match and id_re.search(match.group(2)):
            start = index
            level = len(match.group(1))
            break
    if start is None:
        return None
    end = len(lines)
    for index in range(start + 1, len(lines)):
        match = heading_re.match(lines[index])
        if match and len(match.group(1)) <= level:
            end = index
            break
    return "\n".join(lines[start:end])


def check_tech_selection_sync(root: Path, docs: dict[Path, dict[str, str]]) -> tuple[int, list[str]]:
    """ADR-0047 layer-1 gate: ADRs beyond the grandfather allowlist stay in sync
    with docs/technology-selection.md."""
    errors: list[str] = []
    selection_path = root / "docs" / "technology-selection.md"
    selection_text: str | None = None
    if selection_path.is_file():
        selection_text = selection_path.read_text(encoding="utf-8")
    checked = 0
    for path, fields in sorted(docs.items()):
        if path.parent.name != "adr" or path.name == "0000-template.md":
            continue
        match = ADR_FILE_RE.match(path.name)
        if not match or int(match.group(1)) in GRANDFATHERED_ADRS:
            continue
        if fields.get("status") not in {"Proposed", "Accepted"}:
            continue
        checked += 1
        body = _strip_frontmatter(path.read_text(encoding="utf-8"))
        sync = TECH_SYNC_RE.search(body)
        if sync is None:
            errors.append(
                f"docs/adr/{path.name}: ADR beyond the ADR-0047 grandfather allowlist "
                "is missing a 'Technology-selection sync:' line"
            )
            continue
        value = sync.group(1).strip()
        if value.upper().startswith("N/A"):
            reason = value[3:].strip().lstrip("-—:").strip()
            if not reason:
                errors.append(
                    f"docs/adr/{path.name}: 'Technology-selection sync: N/A' requires a reason"
                )
            continue
        ref = SELECTION_REF_RE.search(value)
        if ref is None:
            errors.append(
                f"docs/adr/{path.name}: 'Technology-selection sync' must reference "
                "docs/technology-selection.md §x.y"
            )
            continue
        section_id = ref.group(1)
        section = _selection_section(selection_text, section_id)
        if section is None:
            errors.append(
                f"docs/adr/{path.name}: technology-selection sync references missing "
                f"section §{section_id} in docs/technology-selection.md"
            )
            continue
        fences = len(re.findall(r"^```", section, re.MULTILINE))
        if fences < 4:
            errors.append(
                f"docs/adr/{path.name}: technology-selection section §{section_id} needs "
                f"at least 2 fenced code blocks, found {fences // 2}"
            )
            continue
        lowered = section.lower()
        missing = [marker for marker in ELEMENT_MARKERS if marker not in lowered]
        if missing:
            errors.append(
                f"docs/adr/{path.name}: technology-selection section §{section_id} is missing "
                f"element markers: {', '.join(missing)}"
            )
    return checked, errors


def run(root: Path) -> tuple[bool, list[str], dict[str, int]]:
    files = controlled_files(root)
    errors: list[str] = []
    docs: dict[Path, dict[str, str]] = {}
    ids: dict[str, Path] = {}

    for path in files:
        is_adr = path.parent.name == "adr" and ADR_FILE_RE.match(path.name) is not None
        fields, field_errors = parse_frontmatter(path)
        if field_errors:
            errors.extend(field_errors)
            continue
        assert fields is not None
        docs[path] = fields
        errors.extend(check_fields(path, fields, is_adr, skip_values=path.name == "0000-template.md"))
        id_key = "adr_id" if is_adr else "doc_id"
        value = fields.get(id_key, "")
        if value and not DOC_ID_RE.match(value):
            errors.append(f"{path.name}: {id_key}={value!r} must use uppercase letters, digits and hyphens")
        if value and value not in {"ADR-XXXX"}:
            if value in ids and ids[value] != path:
                errors.append(f"{id_key} duplicated: {value} in {ids[value].name} and {path.name}")
            else:
                ids[value] = path

    link_count = 0
    for path in files:
        checked, link_errors = check_links(path, root)
        link_count += checked
        errors.extend(link_errors)

    defined = defined_ids(root)
    ref_count = 0
    for path in files:
        checked, ref_errors = check_id_refs(path, root, defined)
        ref_count += checked
        errors.extend(ref_errors)

    traced, trace_errors = check_traceability(root, defined)
    errors.extend(trace_errors)
    adr_count, adr_errors = check_adr(root, docs)
    errors.extend(adr_errors)
    indexed, index_errors = check_index(root)
    errors.extend(index_errors)
    subdir_count, subdir_errors = check_subdir_coverage(root)
    errors.extend(subdir_errors)
    synced, sync_errors = check_tech_selection_sync(root, docs)
    errors.extend(sync_errors)

    stats = {
        "docs": len(files),
        "ids": len(ids),
        "links": link_count,
        "refs": ref_count,
        "traced": traced,
        "adrs": adr_count,
        "indexed": indexed,
        "subdir": subdir_count,
        "tech_sync": synced,
    }
    return (not errors), errors, stats


def _fm(title: str, doc_id: str | None, adr_id: str | None = None) -> str:
    lines = ["---", f"title: {title}"]
    if adr_id is not None:
        lines.append(f"adr_id: {adr_id}")
    if doc_id is not None:
        lines.append(f"doc_id: {doc_id}")
    lines += [
        "version: 0.1",
        "status: Accepted",
        "owner: tester",
        "last_reviewed: 2026-01-01",
        "source_of_truth: true",
        "---",
        "",
        f"# {title}",
        "",
    ]
    return "\n".join(lines)


def _build_fixture(root: Path) -> None:
    (root / "docs" / "adr").mkdir(parents=True)
    (root / "docs" / "plan").mkdir(parents=True)
    (root / ".ai" / "sessions").mkdir(parents=True)
    (root / "AGENTS.md").write_text(_fm("agents", "AGENTS"), encoding="utf-8")
    (root / "docs" / "a.md").write_text(
        _fm("a", "DOC-A")
        + "See ADR-0001, INV-01, FR-01, BUG-001, SESSION-20260101-01 and RISK-01.\n",
        encoding="utf-8",
    )
    (root / "docs" / "charter.md").write_text(
        _fm("charter", "CHARTER") + "| INV-01 | sample invariant |\n", encoding="utf-8"
    )
    (root / "docs" / "index.md").write_text(
        _fm("index", "INDEX")
        + "See [a.md](a.md), [charter.md](charter.md), [requirements.md](requirements.md), "
        "[traceability.md](traceability.md), [technology-selection.md](technology-selection.md) "
        "and [risks.md](plan/risks.md).\n",
        encoding="utf-8",
    )
    (root / "docs" / "technology-selection.md").write_text(
        _fm("technology selection", "TECH")
        + "## 4. ADR sync records\n\n"
        "### 4.1 Sample record\n\n"
        "Background and problem. Alternatives considered. Conclusion and rationale.\n\n"
        "```text\nsingle example block\n```\n\n"
        "### 4.2 Markerless record\n\n"
        "Background and problem. Alternatives considered. Examples follow.\n\n"
        "```text\nblock one\n```\n\n"
        "```text\nblock two\n```\n",
        encoding="utf-8",
    )
    (root / "docs" / "plan" / "risks.md").write_text(
        _fm("risks", "PLAN-RISKS") + "| RISK-01 | sample risk |\n", encoding="utf-8"
    )
    (root / "docs" / "requirements.md").write_text(
        _fm("requirements", "REQ") + "| FR-01 | sample requirement |\n", encoding="utf-8"
    )
    (root / "docs" / "traceability.md").write_text(
        _fm("traceability", "TRACE") + "| FR-01 | design | ADR-0001 | code | test | Implemented |\n",
        encoding="utf-8",
    )
    (root / "tracking").mkdir(parents=True)
    (root / "tracking" / "bug-log.md").write_text("# Bug ledger\n\n## BUG-001 sample\n", encoding="utf-8")
    (root / ".ai" / "sessions" / "SESSION-20260101-01.md").write_text(
        "# SESSION-20260101-01 sample\n", encoding="utf-8"
    )
    (root / "docs" / "adr" / "README.md").write_text(
        _fm("adr index", "ADR-INDEX")
        + "| ADR-0001 | one |\n| ADR-0002 | two |\n| ADR-0003 | three |\n",
        encoding="utf-8",
    )
    (root / "docs" / "adr" / "0000-template.md").write_text(
        _fm("template", None, "ADR-XXXX"), encoding="utf-8"
    )
    (root / "docs" / "adr" / "0001-one.md").write_text(_fm("one", None, "ADR-0001"), encoding="utf-8")
    (root / "docs" / "adr" / "0002-two.md").write_text(_fm("two", None, "ADR-0002"), encoding="utf-8")
    (root / "docs" / "adr" / "0003-three.md").write_text(
        _fm("three", None, "ADR-0003")
        + "Technology-selection sync: N/A - governance sample ADR in the selftest fixture.\n",
        encoding="utf-8",
    )


def _selftest() -> tuple[list[str], int]:
    failures: list[str] = []
    cases = [
        (
            "missing doc_id",
            "docs/a.md",
            "missing doc_id",
            lambda text: text.replace("doc_id: DOC-A\n", ""),
        ),
        (
            "adr_id mismatch",
            "docs/adr/0002-two.md",
            "does not match file number",
            lambda text: text.replace("adr_id: ADR-0002", "adr_id: ADR-0009"),
        ),
        (
            "broken link",
            "docs/a.md",
            "link target does not exist",
            lambda text: text + "[bad](./missing.md)\n",
        ),
        (
            "undefined ADR",
            "docs/a.md",
            "undefined ADR-0007",
            lambda text: text + "See ADR-0007.\n",
        ),
        (
            "missing traceability row",
            "docs/requirements.md",
            "matrix is missing FR-02",
            lambda text: text + "| FR-02 | new requirement |\n",
        ),
        (
            "unregistered document",
            "docs/index.md",
            "does not register a.md",
            lambda text: text.replace("[a.md](a.md)", "the sample"),
        ),
        (
            "Draft marked as source of truth",
            "docs/a.md",
            "status=Draft must not set",
            lambda text: text.replace("status: Accepted", "status: Draft"),
        ),
        # ADR-0047 technology-selection gate cases. The grandfather allowlist is
        # shrunk so the fixture's ADR-0003 acts as a beyond-allowlist ADR (a real
        # fixture would otherwise need 47 contiguous ADR files).
        (
            "missing tech-selection sync",
            "docs/adr/0003-three.md",
            "missing a 'Technology-selection sync:' line",
            lambda text: text.replace(
                "Technology-selection sync: N/A - governance sample ADR in the selftest fixture.\n",
                "",
            ),
        ),
        (
            "N/A without reason",
            "docs/adr/0003-three.md",
            "requires a reason",
            lambda text: text.replace(
                "Technology-selection sync: N/A - governance sample ADR in the selftest fixture.\n",
                "Technology-selection sync: N/A\n",
            ),
        ),
        (
            "unresolved selection section",
            "docs/adr/0003-three.md",
            "references missing section",
            lambda text: text.replace(
                "Technology-selection sync: N/A - governance sample ADR in the selftest fixture.\n",
                "Technology-selection sync: docs/technology-selection.md §9.99\n",
            ),
        ),
        (
            "thin selection section",
            "docs/adr/0003-three.md",
            "needs at least 2 fenced code blocks",
            lambda text: text.replace(
                "Technology-selection sync: N/A - governance sample ADR in the selftest fixture.\n",
                "Technology-selection sync: docs/technology-selection.md §4.1\n",
            ),
        ),
        (
            "selection section missing markers",
            "docs/adr/0003-three.md",
            "missing element markers",
            lambda text: text.replace(
                "Technology-selection sync: N/A - governance sample ADR in the selftest fixture.\n",
                "Technology-selection sync: docs/technology-selection.md §4.2\n",
            ),
        ),
    ]
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp) / "base"
        _build_fixture(base)
        ok, errors, _ = run(base)
        if not ok:
            failures.append(f"selftest baseline must pass, got: {errors}")
        global GRANDFATHERED_ADRS
        saved_allowlist = GRANDFATHERED_ADRS
        GRANDFATHERED_ADRS = frozenset(range(1, 3))
        try:
            for label, rel, needle, mutate in cases:
                work = Path(tmp) / f"case-{label.replace(' ', '-')}"
                shutil.copytree(base, work)
                target = work / rel
                target.write_text(mutate(target.read_text(encoding="utf-8")), encoding="utf-8")
                ok_case, errors_case, _ = run(work)
                if ok_case:
                    failures.append(f"selftest did not detect: {label}")
                elif not any(needle in error for error in errors_case):
                    failures.append(f"selftest message lacks {needle!r}: {label} ({errors_case})")
        finally:
            GRANDFATHERED_ADRS = saved_allowlist
        work = Path(tmp) / "case-adr-gap"
        shutil.copytree(base, work)
        (work / "docs" / "adr" / "0001-one.md").unlink()
        ok_gap, errors_gap, _ = run(work)
        if ok_gap or not any("not contiguous" in error for error in errors_gap):
            failures.append(f"selftest did not detect an ADR gap ({errors_gap})")
    return failures, len(cases) + 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate the documentation framework")
    parser.add_argument("--root", type=Path, default=ROOT, help="repository root")
    parser.add_argument("--selftest", action="store_true", help="inject errors into a fixture")
    args = parser.parse_args(argv)

    ok, errors, stats = run(args.root)
    if not ok:
        print(f"check_docs: {len(errors)} problem(s)")
        for error in errors:
            print(f"  - {error}")
    else:
        print(
            f"check_docs: OK ({stats['docs']} docs, {stats['ids']} unique ids, "
            f"{stats['links']} links, {stats['refs']} id refs, "
            f"{stats['traced']} requirements traced, {stats['adrs']} ADRs, "
            f"{stats['indexed']} indexed, {stats['tech_sync']} tech-selection syncs)"
        )
    rc = 0 if ok else 1

    if args.selftest:
        failures, class_count = _selftest()
        if failures:
            print(f"check_docs selftest: {len(failures)} failure(s)")
            for item in failures:
                print(f"  - {item}")
            rc = 1
        else:
            print(f"check_docs selftest: OK ({class_count} error classes detected)")
    return rc


if __name__ == "__main__":
    sys.exit(main())
