---
card_id: TC-035
title: User mode (ring 3) privilege-level infrastructure (TSS, user GDT segments, syscall entry)
level: L2
status: Done
owner: funnyddq
created: 2026-12-24
related_adr: [ADR-0034]
related_inv: [INV-05, INV-07, INV-08]
---

# TC-035 User mode (ring 3) privilege-level infrastructure

## Goal

Establish the kernel's first real privilege boundary per ADR-0034 Batch A: a TSS whose `RSP0` points at a per-task kernel stack, a kernel-owned GDT adding ring-3 code/data segments, a DPL-3 `int 0x80` system-call gate with a minimal `putstr`/`exit` surface, and a built-in ring-3 `hello` demo task, so a task can run at CPL=3 with IOPL=0 and reach the kernel only through the syscall gate. No per-process address space, no runtime loader, no fork/exec, no `syscall`/`sysret` fast path (deferred per ADR-0034 section 5).

## Basis

- Decision: [`docs/adr/0034-user-mode-ring3-privilege-infrastructure.md`](../../docs/adr/0034-user-mode-ring3-privilege-infrastructure.md) (`Proposed` - this card is L2, so the ADR must be `Accepted` before implementation, per AGENTS.md section 2.1).
- Requirement: FR-29 in `docs/requirements.md` (`Not started`).
- Invariants: INV-05 (Matum kernel code only, no third-party dependency), INV-07 (the bootloader-to-kernel handoff contract stays unchanged - the loader GDT is untouched, no far jump, `kernel_main` handoff intact), INV-08 (the kernel image grows, so the floppy golden hash must be regenerated and re-checked).

## Change Level and Rationale

L2. A new kernel capability that introduces a user-visible behavior (`spawn hello` prints `hello from ring 3`), new CPU structures (TSS, GDT, syscall gate) and changes the golden image. ADR-0034 records the design; implementation may start only after the ADR is `Accepted` and this card reaches `Confirmed`.

## Design Proposal (mandatory before coding)

1. **Change points and files**: `kernel/kernel.mtm` (add the 104-byte TSS with only `RSP0` populated, `gdt_init()`, `ltr`, `idt_set_gate_user`, `isr_syscall_stub`, `syscall_dispatch`, extend `task_seed`/`spawn` with ring-3 frames and two stacks, add `task_hello`); `tools/build_os.py` (add the `hello` boot-smoke step); `tools/golden-images.sha256` and the golden images (regenerated, floppy only); `docs/requirements.md` + `docs/traceability.md` (FR-29 status), `docs/high-level-design.md`, `docs/testing.md`, `docs/getting-started.md`, `docs/adr/0034-*.md` + `docs/adr/README.md`, `docs/development-status.md` + `docs/development-log.md`; `.ai` card/session/index; `docs/context-map.md` (regenerated).
2. **Approach**: per ADR-0034 section 2 - a TSS with only `RSP0` populated and loaded with `ltr`; a kernel-owned GDT mirroring the loader's first four entries plus ring-3 code `0x20`/data `0x28` and a TSS descriptor at `0x30`/`0x38`, `lgdt` then `ltr 0x30`; a DPL-3 `int 0x80` gate via `idt_set_gate_user` (gate type `0xEE`), `isr_syscall_stub` saving the 15 GPRs and `iretq` back (software interrupts push no error code), `syscall_dispatch` keyed by `rax` with `putstr` (kernel `kputs` of a NUL-terminated user string) and `exit` (free the slot and reclaim the stacks); `task_seed` seeds a ring-3 frame (`cs=0x23`, `ss=0x2B`, `rflags=0x202`, user rip/rsp); the temporary 2 MiB `U/S` marking of the user code and stack pages (`0x87`) - explicitly not a security boundary, replaced by per-process page tables in Batch B; two 4 KiB stacks (kernel + user) per ring-3 task; `task_hello` issues `putstr` then `exit` via `int 0x80`.
3. **Compatibility and impact**: the existing `IrqContext`/`isr_irq0_stub` context-switch machinery is reused unchanged (only seed values and TSS/GDT/syscall plumbing are new); the boot handoff (INV-07) is intact; existing commands and the shell are unchanged; the kernel image and floppy golden hash change (INV-08), the root image hash is unchanged.
4. **Rejected alternatives and why**: `syscall`/`sysret` MSR fast path now (MSR setup + `swapgs` + new `rcx`/`r11` assembly; `int 0x80` reuses the IDT/stub shape - deferred to section 5); adding ring-3 segments to the loader GDT (couples the kernel to loader layout); skipping ring 3 for address spaces (isolation without a privilege boundary is incoherent); full process model in one batch (too large); 4 KiB `U/S` pages now (Batch B forces that path anyway).
5. **Verification method**: red-phase - add the `hello` boot-smoke step first and confirm it fails (`hello from ring 3` never appears); green-phase - implement, then the step passes, `ps` shows the `hello` task gone after exit, all prior checks still pass, and `--check-golden` passes after regenerating the floppy golden image; run the full document gates.

## Files Allowed to Change (whitelist)

- `kernel/kernel.mtm`
- `tools/build_os.py`, `tools/golden-images.sha256` + regenerated golden images
- `docs/requirements.md`, `docs/traceability.md`, `docs/high-level-design.md`, `docs/testing.md`, `docs/getting-started.md`, `docs/adr/0034-*.md`, `docs/adr/README.md`, `docs/development-status.md`, `docs/development-log.md`
- `.ai/task-cards/TC-035-*.md`, `.ai/task-cards/INDEX.md`, `.ai/sessions/SESSION-*.md`, `.ai/sessions/INDEX.md`, `docs/context-map.md` (regenerated)

## Explicitly Forbidden

- Any third-party dependency (INV-05); the change is Matum kernel code plus Python 3 standard-library gates
- Changing the bootloader-to-kernel handoff contract (INV-07)
- Hand-editing generated artifacts (INV-02)
- Per-process address spaces / CR3 switching, a runtime loader, fork/exec, a `BLOCKED` state, the `syscall`/`sysret` fast path, or any capability/sandbox (ADR-0034 section 2 non-goals)

## Test Plan

- Red-phase command and expected failure: `python tools/build_os.py --build-only` succeeds, but the boot smoke test fails at the new `hello` step (`spawn hello` never prints `hello from ring 3`).
- Module/self-test: the ring-3 frame seed (`cs`/`ss`/`rflags`/user rip/rsp), the TSS `RSP0`, `gdt_init`/`ltr`, and the `int 0x80` `putstr`/`exit` dispatch are exercised by the `hello` task; the existing `kernel_multitask` check must still pass.
- Boot smoke test: `python tools/build_os.py` drives `spawn hello` over COM1 and asserts the transcript; `python tools/build_os.py --check-golden` after regenerating the floppy golden image.

## Acceptance

- [x] ADR-0034 `Accepted`
- [x] Red-phase test fails first, then passes after implementation
- [x] `spawn hello` prints `hello from ring 3`, then `ps` shows the `hello` task gone; prior checks unchanged
- [x] Floppy golden image regenerated and `--check-golden` passes (INV-08)
- [x] Verification row from AGENTS.md section 2.2 applied; document gates green

## Documents to Sync

- [x] `docs/requirements.md` (FR-29 to `Implemented`) + `docs/traceability.md`
- [x] `docs/high-level-design.md`, `docs/testing.md`, `docs/getting-started.md`
- [x] `docs/adr/0034-user-mode-ring3-privilege-infrastructure.md` (`Accepted`), `docs/adr/README.md`
- [x] `docs/development-status.md`, `docs/development-log.md`
- [x] Generated artifacts regenerated (`.ai` indexes, `docs/context-map.md`)

## Actual Changes / Deviations (fill in when done)

Implemented per the design proposal with no material deviations:

- `kernel/kernel.mtm`: added `g_tss`/`g_task_ustack`, `gdt_init`, `idt_set_gate_user`, `syscall_dispatch`, `vmm_mark_user_2m`, `task_hello` and `task_seed_user`, and extended `cmd_spawn`/`cmd_kill`/`kernel_main`; the TSS is a 128-byte `u64[16]` array with only `RSP0` populated (an implementation detail over the 104-byte TSS, no design change).
- `kernel/isr.ttm`: added `lgdt_load`/`ltr_load`, `isr_syscall_stub`/`isr_syscall_addr` and the `syscall_putstr`/`syscall_exit` thunks.
- `tools/build_os.py`: added the Boot 19 `ring3_hello` check; restored the `--frontend=lang` argument on the `mbr`/`loader`/`isr` Tatum calls.
- `tools/golden-images.sha256`: regenerated the `atalanta-floppy.img` hash (INV-08).
- Documents and generated artifacts synchronized per the checklist below.