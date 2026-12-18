---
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

- **Read whole**: [`development-status.md`](./development-status.md) (<= 24 KB) and the latest handoff under `.ai/sessions/`.
- **Read by section**: find the start line here, then read 1-3 sections with `Read`'s `offset`/`limit`, never more than 150 lines at a time.
- **Never read whole**: `development-log.md`, `test-cases.md`, `tests/test-cases.cmake`, Golden files and any build output. Locate with `grep`, then read by range.
- **Granularity**: level-two headings. For finer anchors use `grep -n '^### ' <doc>`.
- **`development-log.md` is not listed**: it is appended batch by batch; locate entries with `grep -nE '^## ' docs/development-log.md`.
- **Line numbers drift**: this table reflects the working tree when it was generated; when a heading is unchanged, relocate it with `grep -n '^## ' <doc>` and regenerate this file.

## 1. Reading recipes by task type

| Task type | Must read | As needed |
| --- | --- | --- |
| Any task | `AGENTS.md`, all of `development-status.md`, latest handoff | Section 2 of this file |
| Kernel logic change | `high-level-design.md` sections 1-4, `testing.md` section 1.1 | The matching ADR |
| Boot chain / console change | `high-level-design.md` sections 2-4, `testing.md` section 1.1 | `operations.md` section 2 |
| Documentation batch | `index.md` sections 1/4/5, `testing.md` section 1.1 | The affected documents |
| Build / cross-platform | `operations.md` sections 1-3, `technology-selection.md` | `tools/` build entry |
| Process change | `process/change-control.md` section 1 | The affected process documents |

## 2. Document section index

### `docs/index.md` — 10 KB / 174 lines

| Section | Start line | Approx. KB |
| --- | --- | --- |
| `## 1. Document map` | 18 | 6.8 |
| `## 2. Reading order` | 119 | 0.8 |
| `## 3. Document status` | 130 | 0.5 |
| `## 4. Frontmatter conventions` | 141 | 0.8 |
| `## 5. Maintenance rules` | 165 | 0.6 |

### `docs/development-status.md` — 4 KB / 68 lines

| Section | Start line | Approx. KB |
| --- | --- | --- |
| `## Current phase: P1 Foundation complete; P2 first bootable kernel not started` | 16 | 1.0 |
| `## Status highlights` | 28 | 0.6 |
| `## Next steps (recommended order)` | 36 | 0.4 |
| `## Open items and known issues` | 43 | 0.7 |
| `## Key numbers (measured 2026-12-18)` | 53 | 0.4 |
| `## Document map and maintenance` | 63 | 0.3 |

### `docs/charter.md` — 6 KB / 96 lines

| Section | Start line | Approx. KB |
| --- | --- | --- |
| `## 1. Vision` | 16 | 0.6 |
| `## 2. What we do` | 22 | 1.0 |
| `## 3. What we do not do (Non-goals)` | 34 | 0.6 |
| `## 4. Principles` | 44 | 0.4 |
| `## 5. Invariants` | 53 | 1.3 |
| `## 6. Success metrics` | 68 | 0.6 |
| `## 7. Security and privacy boundary` | 80 | 0.8 |
| `## 8. Relationship to other documents` | 90 | 0.3 |

### `docs/requirements.md` — 3 KB / 51 lines

| Section | Start line | Approx. KB |
| --- | --- | --- |
| `## 1. Functional requirements` | 16 | 1.6 |
| `## 2. Non-functional requirements` | 28 | 0.8 |
| `## 3. Users` | 37 | 0.3 |
| `## 4. Rules` | 45 | 0.4 |

### `docs/high-level-design.md` — 3 KB / 80 lines

| Section | Start line | Approx. KB |
| --- | --- | --- |
| `## 1. Layers` | 16 | 0.6 |
| `## 2. Boot chain` | 26 | 0.5 |
| `## 3. Kernel contract (INV-07)` | 34 | 0.5 |
| `## 4. Console driver` | 43 | 0.3 |
| `## 5. Build pipeline` | 51 | 0.3 |
| `## 6. Module duties` | 60 | 0.3 |
| `## 7. Cross-platform build` | 69 | 0.2 |
| `## 8. Not yet decided (to be fixed by ADR)` | 73 | 0.3 |

### `docs/testing.md` — 4 KB / 82 lines

| Section | Start line | Approx. KB |
| --- | --- | --- |
| `## 1. Strategy` | 16 | 1.2 |
| `## 2. Gates` | 36 | 0.8 |
| `## 3. Tests` | 50 | 0.5 |
| `## 4. External dependencies` | 60 | 0.2 |
| `## 5. Golden policy` | 64 | 0.3 |
| `## 6. Test data` | 68 | 0.1 |
| `## 7. Forbidden practices` | 72 | 0.2 |
| `## 8. Reporting` | 79 | 0.2 |

### `docs/operations.md` — 3 KB / 74 lines

| Section | Start line | Approx. KB |
| --- | --- | --- |
| `## 1. Environment` | 16 | 0.6 |
| `## 2. Build and test` | 27 | 0.9 |
| `## 3. Environment pitfalls` | 53 | 0.6 |
| `## 4. Temporary outputs` | 60 | 0.1 |
| `## 5. Release and rollback` | 64 | 0.3 |
| `## 6. Backup and recovery` | 71 | 0.2 |

### `docs/security-privacy.md` — 3 KB / 52 lines

| Section | Start line | Approx. KB |
| --- | --- | --- |
| `## 1. Trust boundary` | 16 | 0.7 |
| `## 2. Threat model` | 27 | 1.0 |
| `## 3. Resource limits` | 37 | 0.3 |
| `## 4. Filesystem and privacy` | 44 | 0.2 |
| `## 5. Known gaps` | 48 | 0.3 |

### `docs/traceability.md` — 2 KB / 33 lines

| Section | Start line | Approx. KB |
| --- | --- | --- |
| `## Gaps` | 30 | 0.3 |

### `docs/c-coding-style.md` — 4 KB / 89 lines

| Section | Start line | Approx. KB |
| --- | --- | --- |
| `## 1. Language level` | 16 | 0.4 |
| `## 2. Files and naming` | 22 | 0.5 |
| `## 3. Layout` | 33 | 0.3 |
| `## 4. Functions and interfaces` | 41 | 0.5 |
| `## 5. Formatting baseline` | 50 | 0.2 |
| `## 6. Comments` | 54 | 0.3 |
| `## 7. Memory and errors` | 61 | 0.2 |
| `## 8. Warnings` | 67 | 0.1 |
| `## 9. Verification` | 72 | 0.3 |
| `## 10. Review checklist` | 81 | 0.4 |

### `docs/roles.md` — 3 KB / 50 lines

| Section | Start line | Approx. KB |
| --- | --- | --- |
| `## 1. Role table` | 16 | 1.1 |
| `## 2. Reading paths` | 28 | 0.7 |
| `## 3. Decision boundaries` | 40 | 0.3 |
| `## 4. Maintenance` | 47 | 0.2 |

### `docs/plan/roadmap.md` — 3 KB / 54 lines

| Section | Start line | Approx. KB |
| --- | --- | --- |
| `## 1. Phase P1 — Foundation (complete)` | 16 | 0.7 |
| `## 2. Phase P2 — First bootable kernel (not started)` | 26 | 1.1 |
| `## 3. Phase P3 — Hardening (planned)` | 39 | 0.5 |
| `## 4. Sequencing rules` | 48 | 0.3 |

### `docs/plan/risks.md` — 2 KB / 31 lines

| Section | Start line | Approx. KB |
| --- | --- | --- |
| `## Review rules` | 26 | 0.3 |

### `docs/process/ai-workflow.md` — 5 KB / 97 lines

| Section | Start line | Approx. KB |
| --- | --- | --- |
| `## 1. Permission tiers` | 15 | 0.5 |
| `## 2. Task lifecycle` | 23 | 1.9 |
| `## 3. Context loading matrix` | 57 | 0.8 |
| `## 4. Locator commands` | 70 | 0.2 |
| `## 5. Wrap-up actions` | 78 | 0.6 |
| `## 6. Anti-patterns` | 89 | 0.3 |

### `docs/process/task-card.md` — 4 KB / 95 lines

| Section | Start line | Approx. KB |
| --- | --- | --- |
| `## 1. Rules` | 15 | 1.2 |
| `## 2. Template` | 29 | 1.8 |
| `## 3. Relation to the handoff` | 92 | 0.3 |

### `docs/process/change-control.md` — 3 KB / 59 lines

| Section | Start line | Approx. KB |
| --- | --- | --- |
| `## 1. Change levels` | 13 | 0.8 |
| `## 2. Levels versus the verification matrix` | 24 | 0.7 |
| `## 3. Document sync order` | 37 | 0.4 |
| `## 4. When inconsistencies appear` | 43 | 0.3 |
| `## 5. When an ADR is needed but time is short` | 50 | 0.2 |
| `## 6. Rollback` | 54 | 0.2 |

### `docs/process/definition-of-done.md` — 3 KB / 80 lines

| Section | Start line | Approx. KB |
| --- | --- | --- |
| `## 1. Three levels` | 15 | 0.3 |
| `## 2. Task checklist` | 23 | 0.6 |
| `## 3. Batch checklist (before committing)` | 34 | 0.8 |
| `## 4. Stage checklist` | 61 | 0.3 |
| `## 5. Six kinds of fake completion` | 68 | 0.4 |
| `## 6. Report format` | 77 | 0.3 |

### `docs/process/document-versioning.md` — 3 KB / 65 lines

| Section | Start line | Approx. KB |
| --- | --- | --- |
| `## 1. Version semantics` | 15 | 0.3 |
| `## 2. What counts as a substantive change` | 23 | 0.6 |
| `## 3. Exemptions` | 36 | 0.3 |
| `## 4. The commit lock` | 44 | 0.4 |
| `## 5. Relation to the hook` | 58 | 0.4 |
| `## 6. Review` | 62 | 0.2 |

### `docs/process/session-handoff.md` — 4 KB / 118 lines

| Section | Start line | Approx. KB |
| --- | --- | --- |
| `## 1. Why it is mandatory` | 13 | 0.3 |
| `## 2. Division of labour` | 17 | 0.7 |
| `## 3. When to write` | 29 | 0.7 |
| `## 4. Template` | 45 | 1.2 |
| `## 5. Opening protocol` | 102 | 0.4 |
| `## 6. Retention` | 113 | 0.2 |

### `docs/process/tdd-policy.md` — 3 KB / 78 lines

| Section | Start line | Approx. KB |
| --- | --- | --- |
| `## 1. Scope` | 15 | 0.5 |
| `## 2. Three requirements of the red phase` | 26 | 0.3 |
| `## 3. Gate scripts must be tested too` | 32 | 0.2 |
| `## 4. Green phase and refactoring` | 36 | 0.3 |
| `## 5. Legitimate sources of expected values` | 42 | 0.3 |
| `## 6. Common deviations` | 49 | 0.5 |
| `## 7. Failure handling (red line)` | 58 | 0.4 |
| `## 8. Coverage dimensions` | 69 | 0.4 |

## 3. Frequently used locator commands

```sh
grep -nE '^## |^### ' docs/high-level-design.md
grep -nE '^## ' docs/development-log.md | tail -20
grep -n '^### ' .ai/sessions/INDEX.md
```

## 4. Maintenance

Re-run `python tools/gen_context_map.py` after changing headings; `--check` compares content only. Section headings are the navigation contract, so changing one requires regenerating this file in the same batch. Size ceilings live in `tools/check_context_budget.py`.
