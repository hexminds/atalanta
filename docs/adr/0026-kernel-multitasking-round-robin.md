---
title: Kernel multitasking — preemptive round-robin among a fixed set of kernel tasks
adr_id: ADR-0026
version: 0.4
status: Accepted
owner: funnyddq
last_reviewed: 2027-01-01
deciders: funnyddq
date: 2026-12-22
category: adr
source_of_truth: false
---

# ADR-0026 Kernel multitasking — preemptive round-robin among a fixed set of kernel tasks

## 1. Context

The kernel today is a single execution context: one boot stack, one set of global shell/VFS state, no task or scheduler, and no timer. The 8259 PIC unmasks only IRQ1 (keyboard); the 8253 PIT channel 0 (IRQ0) is never programmed and stays masked, so there is no periodic interrupt and no preemption. The interrupt stubs in `isr.ttm` save the 15 general-purpose registers (r15..rax) around a C handler and `iretq`; there is no TSS, no task context, and no user mode.

The owner selected "kernel multitasking" as phase P17. The goal of this phase is to make the kernel run several tasks concurrently, preempted by a timer, without introducing user mode or per-task address spaces (both remain out of scope per the project charter).

## 2. Decision

1. **Model — preemptive round-robin among kernel tasks.** The scheduler manages a fixed table of at most 8 tasks. Task 0 is the main/shell task and always exists. Additional tasks are built-in kernel functions created on demand through a shell command. All tasks run in ring 0 and share the existing identity-mapped address space; there is no user mode, no system-call boundary, and no per-task address space in this phase.
2. **Tick — 8253 PIT channel 0.** The PIT is programmed in mode 3 (square wave) with a divisor of 11932 for roughly 100 Hz. IRQ0 is unmasked (`pic_init` master mask 0xFD -> 0xFC) and a new IDT gate at vector 0x20 dispatches to a new `isr_irq0_stub`. Each tick preempts the running task and advances the round-robin cursor to the next runnable task.
3. **Task table and stacks.** Each task slot holds an id, a name, a saved `rsp`, and a state (`FREE` or `RUNNABLE`). A spawned task gets one 4 KiB stack from `pmm_alloc_page` (identity-mapped low memory, so no extra mapping is needed). Task 0 keeps the existing boot stack; its `rsp` is captured lazily on the first tick that switches away from it.
4. **Context switch — save-on-stack plus swap RSP.** `isr_irq0_stub` saves the 15 GPRs, calls the scheduler (which stores the current task's `rsp`, picks the next `RUNNABLE` task round-robin, and returns that task's `rsp` in `rax`), moves `rsp` to `rax`, restores the 15 GPRs, and `iretq`. A freshly spawned task's stack is pre-seeded with 15 zero GPRs followed by the full 64-bit `iretq` frame — `rip` (the task function), `cs` (0x18), `rflags` (0x202, interrupts enabled), `rsp` (the top of the new stack) and `ss` (0x10) — because in 64-bit mode `iretq` always pops five qwords from the interrupt stack frame even at the same privilege level; omitting `rsp`/`ss` would make `iretq` load a bogus `rsp` and fault.
5. **Shell surface.** Three new commands are added to the shell, with these stable messages: `spawn <name>` prints `spawn ok id=<n>`, `spawn: missing name`, `spawn: bad name` or `spawn: table full`; `ps` prints one line per non-free slot as `<id> <name> <running|runnable>`; `kill <id>` prints `kill ok` or `kill: bad id` and frees the slot (reclaiming its stack page). The built-in demo tasks are `worker` (prints `worker <n>` for n = 0..4, then idles) and `busy` (spins silently forever). The `help` command list is extended.
6. **Shell state stays global.** The existing global shell/VFS/screen state is not made per-task. Only task 0 runs the shell loop; spawned tasks are built-in functions that never touch shell, VFS or screen state, so the globals need no protection in this phase.
7. **Non-goals.** No TSS or IOPB (a same-privilege interrupt uses the current stack, so ring-0-to-ring-0 switching needs no TSS). No user mode or syscalls. No per-task address spaces or MMU context switching. No blocking or synchronization primitives (there is no `BLOCKED` state). No task priorities or multiple queues. No `fork`/`exec`. A task cannot return from its entry function; a finishing demo task idles in place and is removed by `kill`.

## 3. Consequences

Positive:

- The kernel gains genuine preemptive multitasking: a CPU-bound task no longer stalls the shell, and several tasks make observable progress concurrently.
- The timer and task machinery are small and self-contained, and the context switch reuses the existing 15-GPR save/restore shape already used by the keyboard stub.

Negative and accepted trade-offs:

- The kernel binary grows (PIT, task table, scheduler, IRQ0 stub, three shell commands), so the floppy golden hash moves (INV-08); the root image and its hash are unchanged (no new fixture).
- IRQ0 changes runtime timing. Bochs execution is deterministic and boot checks assert on output markers rather than exact interleaving counts, so determinism is preserved; the golden hashes only cover build-time image bytes and are unaffected by runtime scheduling.
- The fixed 8-slot table and 4 KiB per-task stacks are hard limits; the `spawn: table full` path makes the table limit visible. Task 0 is permanent and cannot be killed.
- The global shell/VFS state is shared by design; only the single shell task touches it, which is documented as a phase-1 limitation.

Obligations created by this decision:

- Add FR-24 in `../requirements.md` and its acceptance row in `../traceability.md`; update `../high-level-design.md` (new §25), `../testing.md`, `../getting-started.md`, `../glossary.md`, `../plan/roadmap.md` P17, `../development-status.md` and `../../tracking/development-log.md`; regenerate `../context-map.md`.
- Register this ADR in `README.md`; regenerate `tools/golden-images.sha256` (floppy only).

## 4. Alternatives considered

| Alternative | Why it was rejected |
| --- | --- |
| Cooperative-only scheduling first (no PIT), with a `yield` built-in | Rejected: without preemption a busy task still hangs the shell, which is the observable defect multitasking is meant to remove; the PIT and IRQ0 stub are small. |
| Program the local APIC timer instead of the PIT | Rejected: the 8253 PIT is already present, needs no APIC discovery, and Bochs models it deterministically; the APIC is deferred. |
| A `TASK_EXITED` state and tasks that return from their entry function | Rejected: returning through the pre-seeded `iretq` frame has no valid return address, so phase 1 keeps the simpler `FREE`/`RUNNABLE` model and removes tasks via `kill`. |
| A TSS with RSP0 now | Rejected: same-privilege interrupts do not switch stacks, so a TSS is unnecessary until user mode is added. |
| Make the shell/VFS globals per-task | Rejected for phase 1: only the shell task touches them, so per-task copies add cost with no benefit until more than one task runs user-like code. |
| A higher tick rate (e.g. 1000 Hz) | Rejected: 100 Hz is enough to keep the shell responsive and keeps the demo output easy to read. |

## 5. Review triggers

- Revisit when user mode is introduced (a TSS with RSP0 and a per-task kernel stack become mandatory), when a task needs to block on I/O or a lock (add a `BLOCKED` state and wakeups), when tasks need their own address spaces (add MMU context switching), or when the fixed table and stack sizes become limiting.
