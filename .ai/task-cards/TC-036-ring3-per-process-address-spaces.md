---
card_id: TC-036
title: Ring 3 per-process address spaces (per-task page tables, CR3 and TSS.RSP0 switching)
level: L2
status: Done
owner: funnyddq
created: 2026-12-24
related_adr: [ADR-0035]
related_inv: [INV-05, INV-07, INV-08]
---

# TC-036 Ring 3 per-process address spaces

## Goal

Replace the Batch A temporary 2 MiB U/S marking with real per-process address spaces per ADR-0035 Batch B: each ring-3 task owns a private 4-level page table (shared supervisor-only kernel mapping under PML4[0], private user code/stack under PML4[1] with the U/S bit set), the scheduler loads the incoming task's CR3 and writes that task's kernel-stack top into TSS.RSP0 on every context switch, and the Batch A temporary U/S marking of the kernel image is removed so a ring-3 task cannot read or write kernel memory. No runtime loader, fork/exec, BLOCKED state or syscall/sysret fast path (deferred per ADR-0035 section 2).

## Basis

- Decision: [`docs/adr/0035-ring3-batch-b-per-process-address-spaces.md`](../../docs/adr/0035-ring3-batch-b-per-process-address-spaces.md) (`Proposed` - this card is L2, so the ADR must be `Accepted` before implementation, per AGENTS.md section 2.1).
- Requirement: FR-30 in `docs/requirements.md` (`Not started`).
- Invariants: INV-05 (Matum kernel code only, no third-party dependency), INV-07 (the bootloader-to-kernel handoff contract stays unchanged - the loader's fixed page tables at 0x90000 remain the single kernel page table), INV-08 (the kernel image grows, so the floppy golden hash must be regenerated and re-checked).

## Change Level and Rationale

L2. A new kernel capability that introduces per-task address-space isolation (a real security boundary), changes the context-switch path (CR3 + TSS.RSP0) and changes the golden image. ADR-0035 records the design; implementation may start only after the ADR is `Accepted` and this card reaches `Confirmed`.

## Design Proposal (mandatory before coding)

1. **Change points and files**: `kernel/kernel.mtm` (add `g_task_cr3[8]`, generalize `vmm_map_page`/`vmm_unmap_page`/`vmm_lookup_pte` with a `root` parameter, add `vmm_new_table`/`vmm_free_table`, remove `vmm_mark_user_2m` and clear the temporary U/S bits, load CR3 and update TSS.RSP0 in `timer_irq_handler`, extend `cmd_spawn`/`cmd_kill` with per-task tables, add the `per_task_pagetable` self-test); `kernel/isr.ttm` (add `load_cr3`); `tools/build_os.py` (add the `per_task_pagetable` boot-smoke step); `tools/golden-images.sha256` and the golden images (regenerated, floppy only); `docs/requirements.md` + `docs/traceability.md` (FR-30 status), `docs/high-level-design.md` (new §31), `docs/testing.md`, `docs/getting-started.md`, `docs/glossary.md`, `docs/plan/roadmap.md`, `docs/adr/0035-*.md` + `docs/adr/README.md`, `docs/development-status.md` + `docs/development-log.md`; `.ai` card/session/index; `docs/context-map.md` (regenerated).
2. **Approach**: per ADR-0035 section 2 - each ring-3 task gets a fresh 4 KiB PML4 from the PMM whose PML4[0] = 0x91003 (the shared kernel identity map and heap, supervisor-only) and whose PML4[1] points to a fresh per-task PDPT/PD with the U/S bit set, mapping only that task's 4 KiB user code (0x8000000000) and user stack (0x8000001000); kernel tasks keep CR3 = 0x90000 (the loader's table). The ring-3 demo program becomes a built-in machine-code blob (the `putstr`/`exit` `int 0x80` sequence with its message embedded) copied into the user-code frame. `vmm_new_table` wires PML4[0]/PML4[1] and `vmm_free_table` releases the three frames; `vmm_map_page`/`vmm_unmap_page`/`vmm_lookup_pte` walk any `root`. `timer_irq_handler` loads CR3 = `g_task_cr3[next]` and, when the next task is ring-3, writes `TSS.RSP0 = g_task_stack[next] + 4096`; `syscall_dispatch`'s `exit` path loads CR3 = 0x90000.
3. **Compatibility and impact**: the existing 8-slot scheduler and the `IrqContext`/`isr_irq0_stub` switch machinery are reused unchanged (only the CR3/RSP0 writes and the per-task table lifecycle are new); the boot handoff (INV-07) is intact (the loader's tables stay the kernel table); the ring-3 `hello` task's observable output is unchanged (still prints `hello from ring 3`); the kernel image and floppy golden hash change (INV-08), the root image hash is unchanged.
4. **Rejected alternatives and why**: replicating the full kernel page table into each task (permanent desync bug class - ADR-0035 §4); a high-half kernel (too large for one increment, redefines the boot handoff - ADR-0035 §4); keeping the shared 2 MiB U/S marking (no real isolation, contradicts ADR-0034 §5 - ADR-0035 §4); 2 MiB user pages in the per-task table (over-broad exposure - ADR-0035 §4).
5. **Verification method**: red-phase - add the `per_task_pagetable` self-test boot-smoke step first and confirm it fails (the isolation marker never appears before the per-task table machinery exists); green-phase - implement, then the step passes, `spawn hello` still prints `hello from ring 3` and `ps` shows the `hello` task gone, all prior checks still pass, and `--check-golden` passes after regenerating the floppy golden image; run the full document gates.

## Files Allowed to Change (whitelist)

- `kernel/kernel.mtm`, `kernel/isr.ttm`
- `tools/build_os.py`, `tools/golden-images.sha256` + regenerated golden images
- `docs/requirements.md`, `docs/traceability.md`, `docs/high-level-design.md`, `docs/testing.md`, `docs/getting-started.md`, `docs/glossary.md`, `docs/plan/roadmap.md`, `docs/adr/0035-*.md`, `docs/adr/README.md`, `docs/development-status.md`, `docs/development-log.md`
- `.ai/task-cards/TC-036-*.md`, `.ai/task-cards/INDEX.md`, `.ai/sessions/SESSION-*.md`, `.ai/sessions/INDEX.md`, `docs/context-map.md` (regenerated)

## Explicitly Forbidden

- Any third-party dependency (INV-05); the change is Matum kernel code plus Python 3 standard-library gates
- Changing the bootloader-to-kernel handoff contract (INV-07)
- Hand-editing generated artifacts (INV-02)
- A runtime loader, fork/exec, a BLOCKED state, the syscall/sysret fast path, or any capability/sandbox (ADR-0035 section 2 non-goals)

## Test Plan

- Red-phase command and expected failure: `python tools/build_os.py --build-only` succeeds, but the boot smoke test fails at the new `per_task_pagetable` self-test step (the isolation marker never appears).
- Module/self-test: the `per_task_pagetable` self-test checks that a per-task table maps the kernel supervisor-only (U/S clear at PML4[0]/PDPT/PD) and only the owner's code/stack user-accessible (U/S set at PML4[1]/PDPT/PD/PTE); the existing `kernel_multitask` and `ring3_hello` checks must still pass.
- Boot smoke test: `python tools/build_os.py` drives `spawn hello` over COM1 and asserts the transcript; `python tools/build_os.py --check-golden` after regenerating the floppy golden image.

## Acceptance

- [x] ADR-0035 `Accepted`
- [x] Red-phase test fails first, then passes after implementation
- [x] `spawn hello` prints `hello from ring 3`, then `ps` shows the `hello` task gone; prior checks unchanged
- [x] Per-task table maps the kernel supervisor-only and only the owner's code/stack user-accessible (`per_task_pagetable` self-test)
- [x] Floppy golden image regenerated and `--check-golden` passes (INV-08)
- [x] Verification row from AGENTS.md section 2.2 applied; document gates green

## Documents to Sync

- [x] `docs/requirements.md` (FR-30 to `Implemented`) + `docs/traceability.md`
- [x] `docs/high-level-design.md` (new §31), `docs/testing.md`, `docs/getting-started.md`, `docs/glossary.md`, `docs/plan/roadmap.md`
- [x] `docs/adr/0035-ring3-batch-b-per-process-address-spaces.md` (`Accepted`), `docs/adr/README.md`
- [x] `docs/development-status.md`, `docs/development-log.md`
- [x] Generated artifacts regenerated (`.ai` indexes, `docs/context-map.md`)

## Actual Changes / Deviations (fill in when done)

Implemented per the design proposal with no material deviations:

- `kernel/kernel.mtm`: added `g_task_cr3[8]`, `vmm_new_table`/`vmm_free_table`; generalized `vmm_map_page`/`vmm_unmap_page`/`vmm_lookup_pte` with a `root` (CR3) parameter (no longer hardcoding `0x90000`/`0x91000`/`0x92000`); removed `vmm_mark_user_2m` and cleared the temporary `U/S` bits on `PML4[0]`/`PDPT[0]`/the affected `PD` entries; `timer_irq_handler` loads `CR3 = g_task_cr3[next]` and writes `TSS.RSP0 = g_task_stack[next] + 4096` when the incoming task is ring 3; `syscall_dispatch`'s `exit` path loads `CR3 = 0x90000`; `cmd_spawn` allocates a private `PML4`/`PDPT`/`PD` for `hello`, maps 4 KiB user code (`0x8000000000`) and user stack (`0x8000001000`) with `U/S` set, and copies the built-in machine-code blob; `cmd_kill` releases the per-task table frames.
- `kernel/isr.ttm`: added the `load_cr3` assembly helper.
- `tools/build_os.py`: added the Boot 20 `per_task_pagetable` self-test; `ring3_hello` and `kernel_multitask` unchanged.
- `tools/golden-images.sha256`: regenerated the `atalanta-floppy.img` hash (INV-08); the root image hash is unchanged.
- Documents and generated artifacts synchronized per the checklist above.
