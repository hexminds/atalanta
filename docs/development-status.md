---
title: Current Development Status
doc_id: STATUS
version: 0.5
status: Accepted
owner: funnyddq
last_reviewed: 2026-12-18
category: overview
source_of_truth: true
---

# Current Development Status

> **Snapshot date: 2026-12-18.** This file is a snapshot of current state and is rewritten in full after each batch. History lives in [`development-log.md`](./development-log.md) (append-only; locate with `grep -n '^## '`); navigation is in [`context-map.md`](./context-map.md); the document map is maintained only in [`index.md`](./index.md). **Session-start reading**: `python tools/check_context_budget.py --boot` → all of this file → the latest record under `.ai/sessions/` → `context-map.md` to locate sections → read 1–3 sections.

## Current phase: P2 first bootable kernel complete; P3 hardening next

- **Completed**: P1 (TC-001 / ADR-0001); P2 boot chain, kernel entry, console and deterministic image (TC-002 / ADR-0002).
- **In progress**: NFR-04 — the three-OS CI matrix does not yet build and compare the kernel image.
- **Not started**: P3 hardening (boot-time debugger, Golden image, sanitizers, documentation site).

| Date | Card | Content |
| --- | --- | --- |
| 2026-12-18 | TC-001 / ADR-0001 | Bootstrapped the repository: documentation framework, gates, `.ai` runtime, CI matrix. |
| 2026-12-18 | TC-002 / ADR-0002 | First bootable kernel: `MBR → Stage2 → PE64` boot chain, long-mode kernel, console, PMM/VMM, deterministic image, Bochs boot smoke test. |

## Status highlights

- **Target**: a small x86-64 long-mode kernel in Matum, assembled/linked by Tatum, producing a deterministic `atalanta.img` ([`charter.md`](./charter.md), [`high-level-design.md`](./high-level-design.md)).
- **Boot chain**: `MBR → Stage2 loader → PE64 kernel`; the loader builds a 4-level identity map and calls `kernel_main` via the Win64 ABI (ADR-0002).
- **Kernel**: VGA/COM1 console, PIC+IDT with `#UD`/`#PF` dispatch, bitmap PMM, 4-level VMM, PS/2 + serial input, shell CLI ([`kernel/kernel.mtm`](../kernel/kernel.mtm)).
- **Tests**: 6 CTest document gates plus the `tools/build_os.py` boot smoke test (Bochs, `0xE9` + COM1, 8 checks). The C11 scaffold and its unit tests are removed.
- **Documents**: ADR-0001 and ADR-0002 Accepted; FR-01–FR-07 and NFR-01–NFR-03 implemented; NFR-04 in progress.

## Next steps (recommended order)

1. Create a task card and implement NFR-04: the CI matrix builds and compares the image on Windows, Linux and macOS.
2. Start P3 hardening: boot-time debugger protocol, Golden image comparison, sanitizer equivalents, documentation site.
3. Commit only with owner authorization ([`AGENTS.md`](../AGENTS.md) §9).

## Open items and known issues

| Item | Current state | Where it goes |
| --- | --- | --- |
| NFR-04 CI matrix | Builds the document gates only; does not build/compare the kernel image | [`.github/workflows/ci.yml`](../.github/workflows/ci.yml), [`traceability.md`](./traceability.md) NFR-04 |
| P3 hardening | Not started | [`plan/roadmap.md`](./plan/roadmap.md) P3 |

## Key numbers (measured 2026-12-18)

| Metric | Value |
| --- | --- |
| CTest cases registered | 6 (document gates) |
| Boot smoke checks | 8 (`build_os.py`: build + 7 boot checks) |
| Requirements | 7 FR + 4 NFR (FR-01–FR-07 and NFR-01–NFR-03 implemented; NFR-04 in progress) |
| ADRs | 2 |
| Controlled documents | re-measured by `check_docs.py` after this batch |
| `AGENTS.md` size | within the 16 KB ceiling (`tools/check_context_budget.py`) |

## Document map and maintenance

- The map is maintained only in [`index.md`](./index.md) §1; navigation is in [`context-map.md`](./context-map.md).
- This file is rewritten in full after each batch and keeps only current facts.
- Size ceilings: status ≤ 24 KB, one handoff ≤ 8 KB, one card ≤ 24 KB, `AGENTS.md` ≤ 16 KB.
