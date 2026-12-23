---
card_id: TC-033
title: Kernel heap allocator (kmalloc/kfree)
level: L2
status: Done
owner: funnyddq
created: 2026-12-23
related_adr: [ADR-0033]
related_inv: [INV-04, INV-05, INV-06, INV-08]
---

# TC-033 Kernel heap allocator (kmalloc/kfree)

## Goal

Add a general-purpose kernel heap to `kernel/kernel.mtm`: `heap_init()`, `kmalloc(size)` and `kfree(ptr)` backed by the physical memory manager, with a deterministic `heap` self-test shell command, so future subsystems can allocate and free variable-sized memory. No process/user-space or POSIX surface is added (charter non-goals).

## Basis

- Decision: [`docs/adr/0033-kernel-heap-allocator.md`](../../docs/adr/0033-kernel-heap-allocator.md) (`Proposed` - this card is L2, so the ADR must be `Accepted` before implementation, per AGENTS.md section 2.1).
- Invariants: INV-05 (Matum kernel code only, no third-party dependency), INV-06 (a double-free or corrupted-magic free panics with a stable code), INV-08 (the kernel image changes, so golden hashes must be regenerated and re-checked), INV-04 (first-fit address order and coalescing are documented and tested).

## Change Level and Rationale

L2. A new kernel capability that introduces a new internal API (`kmalloc`/`kfree`) and a user-visible `heap` self-test command, and changes the golden image. ADR-0033 records the design; implementation may start only after the ADR is `Accepted` and this card reaches `Confirmed`.

## Design Proposal (mandatory before coding)

1. **Change points and files**: `kernel/kernel.mtm` (add `heap_init`, `kmalloc`, `kfree`, `heap_self_test`, and register the `heap` command); `tools/build_os.py` (add the `heap` boot-smoke step); `tools/golden-images.sha256` and the golden images (regenerated); `docs/requirements.md` + `docs/traceability.md` (new functional requirement); `docs/high-level-design.md`; `docs/adr/0033-*.md` + `docs/adr/README.md`; `docs/development-status.md` + `docs/development-log.md`; `.ai` card/session/index; `docs/context-map.md` (regenerated).
2. **Approach**: boundary-tag first-fit free list per ADR-0033 - 16-byte alignment, 16-byte header (`size` with low-bit used/free flag, `magic` `0x48454150`, `next` link) plus an 8-byte size footer, address-ordered free list, immediate coalescing on free. The arena is a reserved kernel-heap region grown in 4 KiB PMM frames via `vmm_map_page`; `kmalloc` returns null on exhaustion; `kfree(NULL)` is a no-op; a bad/double free trips the guard panic (INV-06). `heap_init` is called in `kernel_main` after PMM/VMM init.
3. **Compatibility and impact**: the boot contract (`kernel_main` handoff) and existing commands are unchanged; existing static buffers are not forced to migrate; the kernel image and golden hashes change (expected, INV-08).
4. **Rejected alternatives and why**: bump/linear allocator (cannot free, so not general-purpose); buddy allocator (more code and internal fragmentation for arbitrary sizes); slab allocator (premature without per-type caches); staying with static buffers (already constraining and cannot scale).
5. **Verification method**: red-phase - add the `heap` boot-smoke step first and confirm the smoke test fails (`heap` is not yet a command); green-phase - implement, then the step passes, the `heap` self-test transcript is deterministic (INV-04/INV-08), and `--check-golden` passes after regenerating the golden images; run the full document gates.

## Files Allowed to Change (whitelist)

- `kernel/kernel.mtm`
- `tools/build_os.py`, `tools/golden-images.sha256` + regenerated golden images
- `docs/requirements.md`, `docs/traceability.md`, `docs/high-level-design.md`, `docs/adr/0033-*.md`, `docs/adr/README.md`, `docs/development-status.md`, `docs/development-log.md`
- `.ai/task-cards/TC-033-*.md`, `.ai/task-cards/INDEX.md`, `.ai/sessions/SESSION-*.md`, `.ai/sessions/INDEX.md`, `docs/context-map.md` (regenerated)

## Explicitly Forbidden

- Any third-party dependency (INV-05); the change is Matum kernel code plus Python 3 standard-library gates
- Changing the bootloader->kernel handoff contract (INV-07)
- Hand-editing generated artifacts (INV-02)
- Adding a process/user-space model, system calls, or POSIX/libc compatibility (charter non-goals)

## Test Plan

- Red-phase command and expected failure: `python tools/build_os.py --build-only` succeeds, but the boot smoke test fails at the new `heap` step (`heap` is not a known command, so the expected transcript marker never appears).
- Module/self-test: `heap_self_test` drives alloc of several sizes, free with coalescing (adjacent merges), 16-byte alignment, out-of-memory (returns null), `kfree(NULL)` no-op, and the double-free guard panic (INV-06).
- Boot smoke test: `python tools/build_os.py` drives `heap` over COM1 and asserts the fixed transcript; `python tools/build_os.py --check-golden` after regenerating the golden images.

## Acceptance

- [x] ADR-0033 `Accepted`
- [x] Red-phase test fails first, then passes after implementation
- [x] `heap` self-test transcript is deterministic; golden images regenerated and `--check-golden` passes (INV-08)
- [x] Double-free/corrupted-magic free panics with a stable code (INV-06)
- [x] Verification row from AGENTS.md section 2.2 applied; document gates green

## Documents to Sync

- [x] `docs/requirements.md` (new functional requirement) + `docs/traceability.md`
- [x] `docs/high-level-design.md`
- [x] `docs/adr/0033-kernel-heap-allocator.md` (`Accepted`), `docs/adr/README.md`
- [x] `docs/development-status.md`, `docs/development-log.md`
- [x] Generated artifacts regenerated (`.ai` indexes, `docs/context-map.md`)

## Actual Changes / Deviations (fill in when done)

Implemented per the design proposal with no deviations:

- `kernel/kernel.mtm`: added `heap_init`/`kmalloc`/`kfree`/`heap_self_test` and registered the `heap` command (first-fit boundary-tag free list, 16-byte alignment, 16-byte header + 8-byte footer, immediate coalescing, 4 KiB PMM-backed arena growth, `kmalloc` returns null on OOM, double-free/corrupted-magic guard panic `code=144`). One fix beyond the proposal: the 16-byte alignment mask was switched from a sign-overflowing hex literal to `~cast(u64, N)` so the `&` operation stays unsigned.
- `tools/build_os.py`: added the Boot 18 `heap_self_test` check.
- `tools/golden-images.sha256`: regenerated the `atalanta-floppy.img` hash (INV-08).
- Documents and generated artifacts synchronized per the checklist below.
