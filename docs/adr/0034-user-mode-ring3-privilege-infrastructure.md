---
title: "User mode (ring 3) — privilege-level infrastructure: TSS, user GDT segments and a syscall entry"
adr_id: ADR-0034
version: 0.2
status: Accepted
owner: funnyddq
last_reviewed: 2027-01-01
deciders: funnyddq
date: 2026-12-24
category: adr
source_of_truth: false
---

# ADR-0034 User mode (ring 3) — privilege-level infrastructure

## 1. Context

The kernel runs entirely in ring 0. Every task in the round-robin scheduler (ADR-0026) shares one identity-mapped address space and one privilege level: there is no TSS, no user-mode GDT segment, no system-call boundary, and no page marked user-accessible. ADR-0026 recorded these as explicit non-goals and left a review trigger: "revisit when user mode is introduced (a TSS with RSP0 and a per-task kernel stack become mandatory)".

Three concrete gaps block the first real privilege boundary:

1. The GDT is established by `boot/loader.ttm` and contains only DPL-0 segments (`0x08` 32-bit code, `0x10` data, `0x18` 64-bit code); its `gdt_desc` limit covers only those four entries, so there is no ring-3 code or data selector and no room for a TSS descriptor.
2. There is no TSS at all. A ring-3-to-ring-0 interrupt cannot switch to a known kernel stack without `TSS.RSP0`, so the very first interrupt delivered while CPL=3 would triple-fault. `idt_set_gate` hardcodes gate type `0x8E` (DPL=0), so no interrupt can even be raised from ring 3.
3. There is no system-call entry. Shell commands call kernel functions (`fat32_*`, `kputs`, `outb`) directly, which is impossible once a task runs at CPL=3 with IOPL=0.

This decision records the **first increment** of ADR-0032's North Star: its step 1 is "process + per-process address space", and its context states none of the foundations exist. Privilege levels are the prerequisite for that step — an isolated address space is meaningless if the "isolated" code still runs in ring 0 and can reload CR3 itself. This ADR therefore covers **only the privilege-level infrastructure** (Batch A); per-process address spaces (Batch B) and the runtime loader (Batch C) remain out of scope and are recorded as review triggers.

## 2. Decision

1. **TSS + RSP0.** Add a 104-byte TSS structure whose only populated field is `RSP0` (offset 4) and load it with `ltr`. `RSP0` holds the current ring-3 task's kernel-stack top, so any ring-3-to-ring-0 transition lands on a known kernel stack. Batch A has a single ring-3 task, so `RSP0` is set once when that task is spawned; the scheduler must update `RSP0` on every switch once more than one ring-3 task exists.

2. **Kernel-owned GDT.** Add `gdt_init()` to `kernel/kernel.mtm` (mirroring `idt_init`) and build a GDT whose first four entries are byte-identical to the loader's (`0x08`/`0x10`/`0x18`), so the running kernel keeps its current selectors with no far jump. Append: a ring-3 code segment `0x20` (RPL `0x23`, descriptor `0x0020FA0000000000`), a ring-3 data segment `0x28` (RPL `0x2B`, descriptor `0x00CFF2000000FFFF`), and a TSS system descriptor spanning `0x30`/`0x38` (type `0x9`, base = the TSS address, limit 103). `lgdt` then `ltr 0x30`. The loader's GDT is left untouched.

3. **Syscall entry via `int 0x80`.** Add a DPL-3 interrupt gate at vector `0x80` (a new `idt_set_gate_user` that writes gate type `0xEE` instead of the hardcoded `0x8E`), an `isr_syscall_stub` that saves the 15 GPRs and `iretq`'s back (same shape as `isr_irq0_stub`; software interrupts push no error code), and a `syscall_dispatch` table keyed by `rax`. The minimal surface for the demo is `putstr` (writes a NUL-terminated user string through kernel `kputs`) and `exit` (marks the task free and reclaims its stacks). The `syscall`/`sysret` MSR fast path is deferred (see §5).

4. **Ring-3 task seed.** Extend `task_seed` to seed a ring-3 frame: `cs = 0x23`, `ss = 0x2B`, `rflags = 0x202` (IF set, IOPL=0), `rip` = user entry, `rsp` = user-stack top. The existing `IrqContext` layout (`rip/cs/rflags/rsp/ss` after the 15 GPRs) already matches the 5-qword frame a ring-3-to-ring-0 interrupt pushes, so `isr_irq0_stub` and the restore path need no change.

5. **User-accessible pages.** The identity map `PD[0..7]` is supervisor-only (`0x83`). For this increment, mark the 2 MiB page(s) containing the user code (the kernel image at 1 MiB, in `PD[0]`) and the user stack (a PMM frame) with the `U/S` bit (`0x87`). **This is explicitly temporary** and is not a security boundary; it is replaced by per-process page tables with `U/S` set only on user regions in Batch B.

6. **Two stacks per ring-3 task.** A ring-3 task allocates two 4 KiB frames from `pmm_alloc_page`: a kernel stack (its top written to `TSS.RSP0`) and a user stack (its top written to the seeded `rsp`). The demo `spawn` path is extended accordingly.

7. **`hello` task.** A built-in ring-3 entry `task_hello` issues `int 0x80` with `putstr` to print `hello from ring 3` and then `exit`. It must not call `kputs` or `outb` directly (CPL=3 with IOPL=0 faults on port I/O and cannot reach kernel functions).

8. **Non-goals (this increment).** No per-process address space or CR3 switch (Batch B). No runtime loader, `fork` or `exec` (Batch C). No `BLOCKED` state or blocking synchronization (a separate increment per ADR-0026 §5). No `syscall`/`sysret` MSR fast path. No capability or sandbox (ADR-0032).

## 3. Consequences

Positive:

- The kernel gains its first real privilege boundary: code at CPL=3 cannot touch kernel memory (once Batch B makes that mapping supervisor-only) and cannot perform port I/O.
- The existing context-switch machinery (`IrqContext`, `isr_irq0_stub`) is reused unchanged; only the seed values and the TSS/GDT/syscall plumbing are new.
- Establishes the TSS and syscall plumbing that ADR-0032 step 1 (process + per-process address space) requires, in a small reviewable batch.

Negative and accepted trade-offs:

- The temporary "mark whole 2 MiB pages `U/S`" approach exposes low memory to the demo user task and is **not** isolation; it is reverted/refined in Batch B. It must not be mistaken for a security boundary.
- The kernel binary grows (TSS, GDT, `gdt_init`, syscall gate, stub, `task_hello`, `spawn` change), so the floppy golden hash moves (INV-08); the root image and its hash are unchanged.
- `int 0x80` is slower than the `syscall`/`sysret` fast path; accepted for a first boundary where syscall frequency is negligible.
- ADR-0026's non-goal "no TSS (same-privilege interrupts do not switch stacks)" is superseded by this decision; its kernel-task model remains otherwise valid.

Obligations created by this decision:

- Add FR-29 in `../requirements.md` and its acceptance row in `../traceability.md`; update `../high-level-design.md`, `../testing.md`, `../getting-started.md`, `../glossary.md`, `../plan/roadmap.md`, `../development-status.md` and `../../tracking/development-log.md`; regenerate `../context-map.md`.
- Register this ADR in `README.md`; regenerate `tools/golden-images.sha256` (floppy only).

## 4. Alternatives considered

| Alternative | Why it was rejected |
| --- | --- |
| `syscall`/`sysret` MSR fast path now | Requires MSR setup (`IA32_EFER.SCE`, `IA32_STAR`, `IA32_LSTAR`, `IA32_FMASK`), `swapgs`, and saving `rcx`/`r11` in new assembly; `int 0x80` reuses the existing IDT/stub shape and suffices for a first boundary. Deferred to §5. |
| Add ring-3 segments to the loader GDT in `boot/loader.ttm` | The loader GDT lives in the `0x7E00` boot area with a four-entry limit; patching it couples the kernel to loader layout. A kernel-owned GDT (mirroring `idt_init`) keeps the loader unchanged. |
| Skip ring 3 and go straight to per-process address spaces | Address-space isolation without a privilege boundary is incoherent: an isolated-but-ring-0 task can reload CR3 itself. Ring 3 must come first; ADR-0032's step ordering agrees. |
| Full process model (fork/exec, per-process CR3, BLOCKED) in one batch | Too large for one reviewable increment and violates the repo's small-batch ADR discipline; split into A (privilege), B (address space), C (loader). |
| Map user code/stack with 4 KiB `U/S` pages instead of marking 2 MiB pages `U/S` | Cleaner isolation but adds VMM work now; Batch B forces the 4 KiB path anyway, so the temporary 2 MiB marking is accepted for the demo. |

## 5. Review triggers

- Revisit when per-process address spaces land (Batch B): the temporary 2 MiB `U/S` marking is replaced by per-process page tables with `U/S` set only on user regions, and CR3 switching is added to the scheduler.
- Revisit when a second ring-3 task or a measurable syscall frequency justifies the `syscall`/`sysret` MSR fast path and per-task `RSP0` updates in the scheduler.
- Revisit when a ring-3 task must block on I/O or a lock (add a `BLOCKED` state and wakeups, per ADR-0026 §5).
