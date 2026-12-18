---
title: Current Development Status
doc_id: STATUS
version: 0.3
status: Accepted
owner: funnyddq
last_reviewed: 2026-12-18
category: overview
source_of_truth: true
---

# Current Development Status

> **Snapshot date: 2026-12-18.** This file is a snapshot of current state and is rewritten in full after each batch. History lives in [`development-log.md`](./development-log.md) (append-only; locate with `grep -n '^## '`); navigation is in [`context-map.md`](./context-map.md); the document map is maintained only in [`index.md`](./index.md). **Session-start reading**: `python tools/check_context_budget.py --boot` → all of this file → the latest record under `.ai/sessions/` → `context-map.md` to locate sections → read 1–3 sections.

## Current phase: P1 Foundation complete; P2 first bootable kernel not started

- **Completed**: P1.1 documentation framework and gates, P1.2 `.ai` collaboration runtime, P1.3 CI matrix (TC-001 / ADR-0001).
- **Not started**: P2 first bootable kernel. The first kernel ADR (boot image format, protected vs. long mode, bootloader language) is not yet approved.
- **Superseded**: the C11 CLI scaffold (build, `atalanta` executable, `test_core`/`test_opts`) is still present in the tree but is no longer traced to any requirement; its removal awaits owner authorization ([`plan/roadmap.md`](./plan/roadmap.md) P2 exit criteria).

| Date | Card | Content |
| --- | --- | --- |
| 2026-12-18 | TC-001 / ADR-0001 | Bootstrapped the repository: documentation framework, gates, `.ai` runtime, CI matrix and a C11 scaffold. |
| 2026-12-18 | TC-001 | Completed and verified the scaffold. |
| 2026-12-18 | — | Repurposed all controlled documents from the C11 CLI target to the Matum+Tatum kernel target (B scheme, docs only). |

## Status highlights

- **Target**: a small x86 kernel written in Matum, assembled and linked by Tatum, producing a deterministic `atalanta.img` ([`charter.md`](./charter.md)).
- **Language/toolchain**: Matum + Tatum, host scripts in the Python 3 standard library only ([`technology-selection.md`](./technology-selection.md)).
- **Tests**: document gates are registered as CTest cases; kernel tests (console contract, boot smoke, deterministic build) are P2 and not yet written.
- **Documents**: repurposed to the kernel target; ADR-0001 remains the only decision.
- **Collaboration**: cards and handoffs under `.ai/`, indexes generated.

## Next steps (recommended order)

1. Approve the first kernel ADR fixing the open items in [`high-level-design.md`](./high-level-design.md) §8.
2. Authorize removal of the superseded C11 scaffold, then create a `Confirmed` task card for P2.
3. Implement the bootloader, kernel entry and console with tests (P2.1–P2.4).
4. Authorize Git repository initialization and the first commit.

## Open items and known issues

| Item | Current state | Where it goes |
| --- | --- | --- |
| Superseded C11 scaffold | Present but not traced; removal awaits owner authorization | [`plan/roadmap.md`](./plan/roadmap.md) P2 exit criteria |
| First kernel ADR | Not yet written: boot format, mode, bootloader language | [`high-level-design.md`](./high-level-design.md) §8 |
| Boot smoke test | Not written; QEMU is test-only and absent runs SKIP 77 | [`testing.md`](./testing.md) §3, §4 |
| Deterministic build | Not implemented | [`operations.md`](./operations.md) §2 |
| Git repository | Not initialized; owner deferred initialization on 2026-12-18; `doc_version.py --check` reports skipped | Owner decision when to initialize and enable `.githooks` |

## Key numbers (measured 2026-12-18)

| Metric | Value |
| --- | --- |
| CTest cases registered | 9 (document gates plus the superseded `test_core`/`test_opts`) |
| Requirements | 7 FR + 4 NFR (FR-06/FR-07 implemented; kernel FRs not started) |
| ADRs | 1 |
| Controlled documents | re-measured by `check_docs.py` after this batch |
| `AGENTS.md` size | within the 16 KB ceiling (`tools/check_context_budget.py`) |

## Document map and maintenance

- The map is maintained only in [`index.md`](./index.md) §1; navigation is in [`context-map.md`](./context-map.md).
- This file is rewritten in full after each batch and keeps only current facts.
- Size ceilings: status ≤ 24 KB, one handoff ≤ 8 KB, one card ≤ 24 KB, `AGENTS.md` ≤ 16 KB.
