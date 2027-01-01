---
title: Adopt document-driven development with ADRs, task cards and gates
adr_id: ADR-0001
version: 0.2
status: Accepted
owner: funnyddq
last_reviewed: 2027-01-01
deciders: funnyddq
date: 2026-12-18
category: adr
source_of_truth: true
---

# ADR-0001 Adopt document-driven development with ADRs, task cards and gates

## 1. Context

The project starts from an empty directory. Decisions made in the first weeks are the ones future contributors most need to understand, and AI collaborators lose context between sessions. Code alone records what was built, not why, which alternatives were rejected, or which constraints are deliberate.

At the same time, a process that depends on human discipline alone drifts: documents fall out of sync, generated files get hand-edited, versions stop meaning anything, and "done" becomes an opinion.

## 2. Decision

Adopt the following framework, all of it version-controlled:

1. **Controlled documents** under `docs/` with YAML frontmatter, unique `doc_id`, an explicit status and a self-version. `AGENTS.md` is the AI entry point; `docs/index.md` is the map.
2. **ADRs** for L2/L3 decisions. Only `Accepted` ADRs bind. The index in `docs/adr/README.md` is the lookup entry.
3. **Task cards** in `tracking/task-cards/` as the authorization boundary for yellow-zone and above work. A card is `Confirmed` before implementation starts and contains a five-element design proposal.
4. **Session handoffs** in `.ai/sessions/` for per-session facts, written at every session end or context switch.
5. **TDD** for behavior changes: a failing test is observed before the implementation.
6. **Gates** that make the rules machine-checkable: document framework, version lock, `.ai` index sync, context budgets, context map sync and source formatting. Gates run in CTest and in the pre-commit hook.
7. **Generated artifacts** are produced only by their generators and verified with `--check`.

## 3. Consequences

Positive:

- Every decision has a written reason and a stable identifier.
- A new session can reconstruct the state and the constraints from a bounded reading list.
- Documentation drift is detected by a command instead of by review attention.
- "Done" has a checklist with measured evidence.

Negative and accepted trade-offs:

- Overhead: even small changes require a version bump when they touch a controlled document.
- The gate scripts are themselves code that must be maintained and self-tested.
- Writing a design proposal before code slows the start of trivial-looking work; this is intentional, because most rework comes from starting with the wrong picture.

Obligations created by this decision:

- New documents are registered in `docs/index.md` and carry frontmatter.
- New requirements are traced in `docs/traceability.md`.
- New CTest cases get an entry in `tests/test-cases.cmake`.
- Process changes that alter the rules themselves are L3.

## 4. Alternatives considered

| Alternative | Why it was rejected |
| --- | --- |
| Code-only repository with a README | Cheap to start, but decisions and rejected alternatives vanish; AI sessions re-litigate settled questions. |
| Documents without gates | The rules would depend on attention; drift is discovered late or never. |
| A wiki or issue tracker as the source of truth | Not versioned with the code, not reviewable in the same diff, and not available offline. |
| Heavyweight formal specification | Disproportionate for a scaffold; the controlled documents are intentionally small. |

## 5. Review triggers

Revisit when the document count makes the startup reading list exceed the context budget twice in a row, or when gate maintenance consumes more effort than the defects it prevents.
