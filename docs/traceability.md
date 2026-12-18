---
title: Traceability
doc_id: TRACE
version: 0.2
status: Accepted
owner: funnyddq
last_reviewed: 2026-12-18
category: quality
source_of_truth: true
---

# Traceability

> This file is the **single source of truth for requirement coverage**. Every FR and NFR in [`requirements.md`](requirements.md) has a row here. `tests/check_docs.py` fails when a requirement token is missing.

| Requirement | Design | ADR | Implementation | Test | Status |
| --- | --- | --- | --- | --- | --- |
| FR-01 | [`high-level-design.md`](high-level-design.md) §5, §7 | — | `tools/` build entry, Matum sources | Deterministic-build check | Not started |
| FR-02 | [`high-level-design.md`](high-level-design.md) §2 | — | `boot/` | Boot smoke test (reaches kernel entry) | Not started |
| FR-03 | [`high-level-design.md`](high-level-design.md) §3 | — | `kernel/` entry | Boot smoke test (post-init) | Not started |
| FR-04 | [`high-level-design.md`](high-level-design.md) §4 | — | `kernel/console` | Console contract tests | Not started |
| FR-05 | [`high-level-design.md`](high-level-design.md) §3, §6 | — | `kernel/` IDT/ISR | Boot smoke test (interrupt) | Not started |
| FR-06 | [`testing.md`](testing.md) §2 | ADR-0001 | `tests/check_docs.py`, `tests/doc_version.py`, `tests/gen_test_docs.py`, `tools/` | `check_docs`, `test_docs_sync`, `doc_version_check`, `ai_index_check`, `context_budget`, `context_map_check` | Implemented |
| FR-07 | [`plan/roadmap.md`](plan/roadmap.md) | ADR-0001 | `.ai/task-cards/`, `.ai/sessions/` | `ai_index_check` | Implemented |
| NFR-01 | [`high-level-design.md`](high-level-design.md) §5 | — | `tools/` build entry | Deterministic-build check | Not started |
| NFR-02 | [`security-privacy.md`](security-privacy.md) §2 | — | `kernel/` | Code review; no I/O or external link | Not started |
| NFR-03 | [`operations.md`](operations.md) §2 | — | `tools/` build entry | Measured timing recorded in the status snapshot | Not started |
| NFR-04 | [`high-level-design.md`](high-level-design.md) §7 | — | `tools/` build entry | CI matrix | Not started |

## Gaps

The kernel FRs are unimplemented and intentionally untraced to code: no boot image exists yet. The C11 scaffold code still present in the tree is superseded and is not traced to any current requirement; it is removed with the owner's authorization (P2 exit criterion).
