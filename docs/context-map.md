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

### `docs/index.md` — 13 KB / 189 lines

| Section | Start line | Approx. KB |
| --- | --- | --- |
| `## 1. Document map` | 18 | 8.3 |
| `## 2. Reading order` | 132 | 0.9 |
| `## 3. Document status` | 143 | 0.5 |
| `## 4. Frontmatter conventions` | 154 | 1.3 |
| `## 5. Maintenance rules` | 179 | 0.8 |

### `docs/development-status.md` — 14 KB / 54 lines

| Section | Start line | Approx. KB |
| --- | --- | --- |
| `## Current state` | 16 | 7.3 |
| `## Open items and limits` | 26 | 3.9 |
| `## Next steps` | 41 | 0.7 |
| `## Key numbers (measured by command)` | 47 | 1.1 |

### `docs/charter.md` — 6 KB / 96 lines

| Section | Start line | Approx. KB |
| --- | --- | --- |
| `## 1. Vision` | 16 | 0.6 |
| `## 2. What we do` | 22 | 1.1 |
| `## 3. What we do not do (Non-goals)` | 34 | 0.7 |
| `## 4. Principles` | 44 | 0.4 |
| `## 5. Invariants` | 53 | 1.5 |
| `## 6. Success metrics` | 68 | 0.6 |
| `## 7. Security and privacy boundary` | 80 | 0.8 |
| `## 8. Relationship to other documents` | 90 | 0.3 |

### `docs/requirements.md` — 39 KB / 87 lines

| Section | Start line | Approx. KB |
| --- | --- | --- |
| `## 1. Functional requirements` | 16 | 35.8 |
| `## 2. Non-functional requirements` | 63 | 1.7 |
| `## 3. Users` | 73 | 0.3 |
| `## 4. Rules` | 81 | 0.4 |

### `docs/high-level-design.md` — 72 KB / 403 lines

| Section | Start line | Approx. KB |
| --- | --- | --- |
| `## 1. Layers` | 16 | 2.1 |
| `## 2. Boot chain` | 31 | 1.0 |
| `## 3. Kernel contract (INV-07)` | 41 | 1.5 |
| `## 4. Console driver` | 52 | 0.9 |
| `## 5. Build pipeline` | 60 | 1.4 |
| `## 6. Module duties` | 78 | 3.7 |
| `## 7. Host build (Windows-first)` | 96 | 1.4 |
| `## 8. Decided by ADR-0002` | 102 | 0.5 |
| `## 9. Decided by ADR-0006` | 110 | 0.7 |
| `## 10. Decided by ADR-0008` | 121 | 0.9 |
| `## 11. Decided by ADR-0009` | 130 | 1.0 |
| `## 12. Decided by ADR-0010` | 139 | 1.1 |
| `## 13. Decided by ADR-0012` | 147 | 1.2 |
| `## 14. Decided by ADR-0011` | 155 | 1.6 |
| `## 15. Decided by ADR-0013` | 165 | 1.6 |
| `## 16. Decided by ADR-0014` | 174 | 1.6 |
| `## 17. Decided by ADR-0015` | 183 | 2.3 |
| `## 18. Decided by ADR-0016` | 192 | 1.7 |
| `## 19. Decided by ADR-0017` | 202 | 2.0 |
| `## 20. Decided by ADR-0018` | 214 | 1.4 |
| `## 21. Decided by ADR-0019` | 224 | 1.4 |
| `## 22. Decided by ADR-0020` | 234 | 1.2 |
| `## 23. Decided by ADR-0021` | 244 | 1.6 |
| `## 24. Decided by ADR-0022` | 253 | 2.2 |
| `## 25. Decided by ADR-0026` | 263 | 1.9 |
| `## 26. Decided by ADR-0027` | 273 | 1.3 |
| `## 27. Decided by ADR-0029` | 282 | 1.4 |
| `## 28. Decided by ADR-0030` | 291 | 1.5 |
| `## 29. Decided by ADR-0033` | 300 | 0.9 |
| `## 30. Decided by ADR-0034` | 309 | 1.4 |
| `## 31. Decided by ADR-0035` | 320 | 2.1 |
| `## 32. Decided by ADR-0036` | 331 | 2.0 |
| `## 33. Static KEX loading and syscall entry` | 341 | 3.2 |
| `## 34. User string validation` | 352 | 0.6 |
| `## 35. Decided by ADR-0039` | 358 | 4.5 |
| `## 36. Decided by ADR-0041` | 367 | 4.2 |
| `## 37. Decided by ADR-0042` | 376 | 5.9 |
| `## 38. Decided by ADR-0043` | 384 | 2.5 |
| `## 39. Decided by ADR-0044` | 392 | 1.5 |
| `## 40. Capability-scoped writable file handles (P31, ADR-0045)` | 398 | 1.0 |

### `docs/testing.md` — 26 KB / 104 lines

| Section | Start line | Approx. KB |
| --- | --- | --- |
| `## 1. Strategy` | 16 | 1.3 |
| `## 2. Gates` | 36 | 0.8 |
| `## 3. Tests` | 47 | 21.8 |
| `## 4. External dependencies` | 82 | 0.3 |
| `## 5. Golden policy` | 86 | 0.4 |
| `## 6. Test data` | 90 | 0.1 |
| `## 7. Forbidden practices` | 94 | 0.2 |
| `## 8. Reporting` | 101 | 0.2 |

### `docs/operations.md` — 8 KB / 99 lines

| Section | Start line | Approx. KB |
| --- | --- | --- |
| `## 1. Environment` | 16 | 1.3 |
| `## 2. Build and test` | 31 | 4.5 |
| `## 3. Environment pitfalls` | 77 | 1.1 |
| `## 4. Temporary outputs` | 85 | 0.1 |
| `## 5. Release and rollback` | 89 | 0.3 |
| `## 6. Backup and recovery` | 96 | 0.2 |

### `docs/security-privacy.md` — 4 KB / 53 lines

| Section | Start line | Approx. KB |
| --- | --- | --- |
| `## 1. Trust boundary` | 16 | 0.7 |
| `## 2. Threat model` | 27 | 1.5 |
| `## 3. Resource limits` | 38 | 0.3 |
| `## 4. Filesystem and privacy` | 45 | 0.2 |
| `## 5. Known gaps` | 49 | 0.6 |

### `docs/traceability.md` — 22 KB / 68 lines

| Section | Start line | Approx. KB |
| --- | --- | --- |
| `## Gaps` | 65 | 7.0 |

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

### `docs/plan/roadmap.md` — 46 KB / 340 lines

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
| `## 24. Phase P24 — Disk KEX loading and Hermes `start` (complete)` | 263 | 1.6 |
| `## 25. Phase P25 — Blocking scheduler (`BLOCKED` state) and minimal handle/I/O syscalls (complete)` | 273 | 1.6 |
| `## 26. Engineering health slot — Kernel modularization and legacy cleanup (complete)` | 283 | 1.5 |
| `## 27. Phase P26 — Capability handles and per-process rights boundary (complete)` | 291 | 1.3 |
| `## 28. Phase P27 — Object metadata layer and zero-guess loader (complete)` | 301 | 1.3 |
| `## 29. Phase P28 — Userland utility migration and ring-3 piped stdin (ADR accepted / complete)` | 311 | 1.9 |
| `## 30. Phase P29 — Cross-host byte-identity and three-host CI matrix (dropped)` | 321 | 0.6 |
| `## 31. Phase P30 — Capability-scoped unidirectional IPC channels (complete)` | 325 | 0.6 |
| `## 32. Phase P31 — Capability-scoped writable file handles (complete)` | 329 | 0.6 |
| `## 33. Sequencing rules` | 333 | 0.5 |

### `docs/plan/risks.md` — 3 KB / 33 lines

| Section | Start line | Approx. KB |
| --- | --- | --- |
| `## Review rules` | 28 | 0.3 |

### `docs/process/ai-workflow.md` — 5 KB / 97 lines

| Section | Start line | Approx. KB |
| --- | --- | --- |
| `## 1. Permission tiers` | 15 | 0.5 |
| `## 2. Task lifecycle` | 23 | 2.2 |
| `## 3. Context loading matrix` | 57 | 0.8 |
| `## 4. Locator commands` | 70 | 0.2 |
| `## 5. Wrap-up actions` | 78 | 0.7 |
| `## 6. Anti-patterns` | 89 | 0.3 |

### `docs/process/task-card.md` — 5 KB / 103 lines

| Section | Start line | Approx. KB |
| --- | --- | --- |
| `## 1. Rules` | 15 | 1.2 |
| `## 2. Template` | 29 | 2.7 |
| `## 3. Relation to the handoff` | 100 | 0.3 |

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
| `## 2. Task checklist` | 23 | 0.7 |
| `## 3. Batch checklist (before committing)` | 35 | 0.7 |
| `## 4. Stage checklist` | 61 | 0.4 |
| `## 5. Six kinds of fake completion` | 68 | 0.4 |
| `## 6. Report format` | 77 | 0.3 |

### `docs/process/document-versioning.md` — 3 KB / 67 lines

| Section | Start line | Approx. KB |
| --- | --- | --- |
| `## 1. Version semantics` | 15 | 0.6 |
| `## 2. What counts as a substantive change` | 24 | 0.6 |
| `## 3. Exemptions` | 37 | 0.5 |
| `## 4. The commit lock` | 46 | 0.4 |
| `## 5. Relation to the hook` | 60 | 0.4 |
| `## 6. Review` | 64 | 0.2 |

### `docs/process/session-handoff.md` — 4 KB / 119 lines

| Section | Start line | Approx. KB |
| --- | --- | --- |
| `## 1. Why it is mandatory` | 13 | 0.3 |
| `## 2. Division of labour` | 17 | 0.9 |
| `## 3. When to write` | 30 | 0.7 |
| `## 4. Template` | 46 | 1.3 |
| `## 5. Opening protocol` | 103 | 0.5 |
| `## 6. Retention` | 114 | 0.2 |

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
grep -nE '^## ' tracking/development-log.md | tail -20
grep -n '^### ' .ai/sessions/INDEX.md
```

## 4. Maintenance

Re-run `python tools/gen_context_map.py` after changing headings; `--check` compares content only. Section headings are the navigation contract, so changing one requires regenerating this file in the same batch. Size ceilings live in `tools/check_context_budget.py`.
