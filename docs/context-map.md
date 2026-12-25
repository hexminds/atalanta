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

### `docs/index.md` — 11 KB / 176 lines

| Section | Start line | Approx. KB |
| --- | --- | --- |
| `## 1. Document map` | 18 | 7.3 |
| `## 2. Reading order` | 121 | 0.8 |
| `## 3. Document status` | 132 | 0.5 |
| `## 4. Frontmatter conventions` | 143 | 0.8 |
| `## 5. Maintenance rules` | 167 | 0.6 |

### `docs/development-status.md` — 18 KB / 69 lines

| Section | Start line | Approx. KB |
| --- | --- | --- |
| `## Current phase: user pointer validation complete (ADR-0037 `Accepted` / TC-039 `Done`); P23 complete — static KEX loader and syscall/sysret fast path (ADR-0036 `Accepted` / TC-038 `Done`); P23.1 complete — Windows-style process/thread model with W^X/NX (ADR-0036 `Accepted` / TC-037 `Done`); P22 complete — ring-3 per-process address spaces (ADR-0035 `Accepted` / TC-036 `Done`); P21 ring-3 user-mode privilege infrastructure (ADR-0034 `Accepted` / TC-035 `Done`); P20 kernel heap allocator (ADR-0033 `Accepted` / TC-033 `Done`); P19 shell variable-name Tab completion (ADR-0030 `Accepted` / TC-030 `Done`); P18 shell Tab completion of directory/file names (ADR-0027 `Accepted` / TC-027 `Done`) and command names (ADR-0029 `Accepted` / TC-029 `Done`); P16 shell-variable assignment extended with a variable reference (ADR-0028 `Accepted` / TC-028 `Done`)` | 16 | 6.9 |
| `## Status highlights` | 22 | 5.1 |
| `## Next steps (recommended order)` | 31 | 0.5 |
| `## Open items and known issues` | 37 | 3.8 |
| `## Key numbers (measured 2026-12-25)` | 52 | 0.7 |
| `## Document map and maintenance` | 64 | 0.3 |

### `docs/charter.md` — 6 KB / 96 lines

| Section | Start line | Approx. KB |
| --- | --- | --- |
| `## 1. Vision` | 16 | 0.6 |
| `## 2. What we do` | 22 | 1.0 |
| `## 3. What we do not do (Non-goals)` | 34 | 0.7 |
| `## 4. Principles` | 44 | 0.4 |
| `## 5. Invariants` | 53 | 1.5 |
| `## 6. Success metrics` | 68 | 0.6 |
| `## 7. Security and privacy boundary` | 80 | 0.8 |
| `## 8. Relationship to other documents` | 90 | 0.3 |

### `docs/requirements.md` — 26 KB / 79 lines

| Section | Start line | Approx. KB |
| --- | --- | --- |
| `## 1. Functional requirements` | 16 | 24.1 |
| `## 2. Non-functional requirements` | 55 | 1.2 |
| `## 3. Users` | 65 | 0.3 |
| `## 4. Rules` | 73 | 0.4 |

### `docs/high-level-design.md` — 49 KB / 351 lines

| Section | Start line | Approx. KB |
| --- | --- | --- |
| `## 1. Layers` | 16 | 2.1 |
| `## 2. Boot chain` | 31 | 1.0 |
| `## 3. Kernel contract (INV-07)` | 41 | 1.3 |
| `## 4. Console driver` | 52 | 0.3 |
| `## 5. Build pipeline` | 60 | 1.1 |
| `## 6. Module duties` | 76 | 3.3 |
| `## 7. Host build (Windows-first)` | 94 | 0.3 |
| `## 8. Decided by ADR-0002` | 98 | 0.5 |
| `## 9. Decided by ADR-0006` | 106 | 0.7 |
| `## 10. Decided by ADR-0008` | 117 | 0.9 |
| `## 11. Decided by ADR-0009` | 126 | 1.0 |
| `## 12. Decided by ADR-0010` | 135 | 1.1 |
| `## 13. Decided by ADR-0012` | 143 | 1.3 |
| `## 14. Decided by ADR-0011` | 151 | 1.6 |
| `## 15. Decided by ADR-0013` | 161 | 1.6 |
| `## 16. Decided by ADR-0014` | 170 | 1.6 |
| `## 17. Decided by ADR-0015` | 179 | 2.3 |
| `## 18. Decided by ADR-0016` | 188 | 1.7 |
| `## 19. Decided by ADR-0017` | 198 | 2.0 |
| `## 20. Decided by ADR-0018` | 210 | 1.4 |
| `## 21. Decided by ADR-0019` | 220 | 1.4 |
| `## 22. Decided by ADR-0020` | 230 | 1.2 |
| `## 23. Decided by ADR-0021` | 240 | 1.6 |
| `## 24. Decided by ADR-0022` | 249 | 2.2 |
| `## 25. Decided by ADR-0026` | 259 | 1.9 |
| `## 26. Decided by ADR-0027` | 269 | 1.3 |
| `## 27. Decided by ADR-0029` | 278 | 1.4 |
| `## 28. Decided by ADR-0030` | 287 | 1.5 |
| `## 29. Decided by ADR-0033` | 296 | 0.9 |
| `## 30. Decided by ADR-0034` | 305 | 1.4 |
| `## 31. Decided by ADR-0035` | 316 | 2.1 |
| `## 32. Decided by ADR-0036` | 327 | 2.0 |
| `## 33. Static KEX loading and syscall entry` | 337 | 1.6 |
| `## 34. User string validation` | 346 | 0.6 |

### `docs/testing.md` — 17 KB / 96 lines

| Section | Start line | Approx. KB |
| --- | --- | --- |
| `## 1. Strategy` | 16 | 1.3 |
| `## 2. Gates` | 36 | 0.6 |
| `## 3. Tests` | 47 | 13.5 |
| `## 4. External dependencies` | 74 | 0.3 |
| `## 5. Golden policy` | 78 | 0.4 |
| `## 6. Test data` | 82 | 0.1 |
| `## 7. Forbidden practices` | 86 | 0.2 |
| `## 8. Reporting` | 93 | 0.2 |

### `docs/operations.md` — 6 KB / 92 lines

| Section | Start line | Approx. KB |
| --- | --- | --- |
| `## 1. Environment` | 16 | 0.5 |
| `## 2. Build and test` | 27 | 3.1 |
| `## 3. Environment pitfalls` | 70 | 1.1 |
| `## 4. Temporary outputs` | 78 | 0.1 |
| `## 5. Release and rollback` | 82 | 0.3 |
| `## 6. Backup and recovery` | 89 | 0.2 |

### `docs/security-privacy.md` — 3 KB / 53 lines

| Section | Start line | Approx. KB |
| --- | --- | --- |
| `## 1. Trust boundary` | 16 | 0.7 |
| `## 2. Threat model` | 27 | 1.3 |
| `## 3. Resource limits` | 38 | 0.3 |
| `## 4. Filesystem and privacy` | 45 | 0.2 |
| `## 5. Known gaps` | 49 | 0.6 |

### `docs/traceability.md` — 17 KB / 60 lines

| Section | Start line | Approx. KB |
| --- | --- | --- |
| `## Gaps` | 57 | 6.4 |

### `docs/c-coding-style.md` — 4 KB / 89 lines

| Section | Start line | Approx. KB |
| --- | --- | --- |
| `## 1. Language level` | 16 | 0.4 |
| `## 2. Files and naming` | 22 | 0.8 |
| `## 3. Layout` | 35 | 0.3 |
| `## 4. Functions and interfaces` | 43 | 0.5 |
| `## 5. Formatting baseline` | 52 | 0.1 |
| `## 6. Comments` | 56 | 0.3 |
| `## 7. Memory and errors` | 63 | 0.2 |
| `## 8. Warnings` | 69 | 0.1 |
| `## 9. Verification` | 74 | 0.3 |
| `## 10. Review checklist` | 82 | 0.3 |

### `docs/roles.md` — 3 KB / 50 lines

| Section | Start line | Approx. KB |
| --- | --- | --- |
| `## 1. Role table` | 16 | 1.1 |
| `## 2. Reading paths` | 28 | 0.7 |
| `## 3. Decision boundaries` | 40 | 0.3 |
| `## 4. Maintenance` | 47 | 0.2 |

### `docs/plan/roadmap.md` — 41 KB / 318 lines

| Section | Start line | Approx. KB |
| --- | --- | --- |
| `## 1. Phase P1 — Foundation (complete)` | 16 | 0.7 |
| `## 2. Phase P2 — First bootable kernel (complete)` | 26 | 1.1 |
| `## 3. Phase P3 — Hardening (complete; cross-host byte-identity deferred)` | 39 | 1.7 |
| `## 4. Phase P4 — Filesystem (complete)` | 56 | 1.4 |
| `## 5. Phase P5 — FAT32 overwrite and interactive debugger (done)` | 69 | 1.5 |
| `## 6. Phase P6 — Persistent interactive root disk (complete)` | 80 | 1.0 |
| `## 7. Phase P7 — FAT32 append (`>>`) redirection (done)` | 90 | 1.1 |
| `## 8. Phase P8 — FAT32 delete (`rm`) (done)` | 100 | 1.3 |
| `## 9. Phase P9 — Writable multi-cluster files (done)` | 110 | 1.4 |
| `## 10. Phase P10 — FAT32 subdirectories (done)` | 120 | 1.6 |
| `## 11. Phase P11 — FAT32 long file names (done)` | 130 | 1.4 |
| `## 12. Phase P12 — Shell `\|` pipeline (done)` | 140 | 1.2 |
| `## 13. Phase P13 — Shell chained `\|` pipeline with `>`/`>>` composition (done)` | 150 | 1.5 |
| `## 14. Phase P14 — Shell stdin consumers `wc`/`head`/`tail` (done)` | 160 | 1.5 |
| `## 15. Phase P15 — Shell pipeline completion (done)` | 170 | 1.5 |
| `## 16. Phase P16 — Hermes shell variables, `$env:` and prompt (done)` | 180 | 2.9 |
| `## 17. Phase P17 — Kernel multitasking (done)` | 190 | 1.4 |
| `## 18. Phase P18 — Shell Tab completion (done)` | 200 | 1.8 |
| `## 19. Phase P19 — Shell variable-name Tab completion (done)` | 210 | 1.7 |
| `## 20. Phase P20 — Kernel heap allocator (done)` | 220 | 1.1 |
| `## 21. Phase P21 — Ring-3 user-mode privilege infrastructure (done)` | 230 | 1.1 |
| `## 22. Phase P22 — Ring-3 per-process address spaces (done)` | 240 | 1.3 |
| `## 23. Phase P23 — Ring-3 Batch C: Windows-style process/thread model, KEX static loader and the syscall/sysret fast path (complete)` | 250 | 3.2 |
| `## 24. Phase P24 — Disk KEX loading and Hermes `exec` (planned)` | 263 | 1.5 |
| `## 25. Phase P25 — Blocking scheduler (`BLOCKED` state) and minimal handle/I/O syscalls (planned)` | 273 | 1.1 |
| `## 26. Engineering health slot — Kernel modularization and legacy cleanup (planned, between P24 and P25)` | 283 | 0.9 |
| `## 27. Phase P26 — Capability handles and per-process rights boundary (planned, ADR-0032 Step 4)` | 291 | 0.7 |
| `## 28. Phase P27 — Object metadata layer and zero-guess loader (planned, ADR-0032 Steps 3 & 5)` | 299 | 0.8 |
| `## 29. Phase P28 — Cross-host byte-identity and userland migration (external trigger)` | 307 | 0.4 |
| `## 30. Sequencing rules` | 311 | 0.5 |

### `docs/plan/risks.md` — 3 KB / 33 lines

| Section | Start line | Approx. KB |
| --- | --- | --- |
| `## Review rules` | 28 | 0.3 |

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

### `docs/process/definition-of-done.md` — 3 KB / 79 lines

| Section | Start line | Approx. KB |
| --- | --- | --- |
| `## 1. Three levels` | 15 | 0.3 |
| `## 2. Task checklist` | 23 | 0.6 |
| `## 3. Batch checklist (before committing)` | 34 | 0.7 |
| `## 4. Stage checklist` | 60 | 0.3 |
| `## 5. Six kinds of fake completion` | 67 | 0.4 |
| `## 6. Report format` | 76 | 0.3 |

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
