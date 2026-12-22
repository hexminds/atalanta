---
card_id: TC-026
title: Kernel multitasking — preemptive round-robin among a fixed set of kernel tasks
level: L2
status: Done
owner: funnyddq
created: 2026-12-22
related_adr: [ADR-0026]
related_inv: [INV-02, INV-05, INV-08]
---

# TC-026 Kernel multitasking — preemptive round-robin among a fixed set of kernel tasks

## Goal

Add a timer-driven preemptive round-robin scheduler over a fixed table of up to 8 kernel tasks (ring 0, shared identity-mapped address space). Task 0 is the main/shell task; `spawn`, `ps` and `kill` create, list and remove built-in demo tasks (`worker`, `busy`). A CPU-bound task must no longer stall the shell. No user mode, TSS, per-task address spaces or blocking primitives.

## Basis

- Decision: [`docs/adr/0026-kernel-multitasking-round-robin.md`](../../docs/adr/0026-kernel-multitasking-round-robin.md) (`Accepted`, L2).
- Requirements: `FR-24` in [`docs/requirements.md`](../../docs/requirements.md); acceptance row in [`docs/traceability.md`](../../docs/traceability.md).
- Invariants: INV-08 (the floppy golden hash moves with the kernel bytes; the root image and its hash are unchanged), INV-05 (Python 3 standard library only), INV-02 (the golden hash is regenerated, never hand-edited).

## Change Level and Rationale

L2. This is a new runtime subsystem (timer, scheduler, task context switch) and a new user-visible console interface (`spawn`/`ps`/`kill` with stable messages). ADR-0026 must be `Accepted` and this card `Confirmed` before code.

## Design Proposal (mandatory before coding)

1. **Change points and files**:
   - `kernel/kernel.mtm`: task table + scheduler (`g_tasks[8]`, `g_cur`, `sched_pick_next`, `timer_irq_handler`), `pit_init`, `pic_init` mask 0xFD -> 0xFC, IDT gate at vector 0x20, `task_spawn`/`task_kill` and the `spawn`/`ps`/`kill` command dispatch plus `help` list.
   - `kernel/isr.ttm`: new `isr_irq0_stub` (save 15 GPRs, call scheduler, swap `rsp`, restore 15 GPRs, `iretq`) and its exported address.
   - `tools/build_os.py`: new boot check `kernel_multitask` (below) exercising `spawn`/`ps`/`kill` and preemption.
   - `tools/golden-images.sha256`: regenerate the floppy hash; root hash unchanged.
   - `docs/adr/0026-kernel-multitasking-round-robin.md` (new), `docs/adr/README.md` (index row).
   - `docs/requirements.md` (FR-24), `docs/traceability.md`, `docs/high-level-design.md` §25, `docs/testing.md`, `docs/getting-started.md`, `docs/glossary.md`, `docs/plan/roadmap.md` (P17), `docs/development-status.md`, `docs/development-log.md`, `docs/context-map.md` (regenerated).
   - `.ai/task-cards/TC-026-*.md`, `.ai/task-cards/INDEX.md` (regenerated), `.ai/sessions/SESSION-*.md`, `.ai/sessions/INDEX.md` (regenerated).

2. **Approach**: add `pit_init` (channel 0, mode 3, divisor 11932) and unmask IRQ0, wire a new IRQ0 IDT gate to `isr_irq0_stub`. `timer_irq_handler` stores the current task's `rsp`, sends EOI, advances the round-robin cursor over `RUNNABLE` slots, and returns the next task's `rsp`. `task_spawn` allocates a 4 KiB stack with `pmm_alloc_page`, pre-seeds it with 15 zero GPRs + `rip`/`cs`/`rflags`, and marks the slot `RUNNABLE`. `task_kill` frees the stack with `pmm_free_page` and marks the slot `FREE`. The timer is initialized and task 0 registered before `cpu_sti`, so no tick can fire into an empty scheduler.

3. **Compatibility and impact**: existing boot checks keep passing (their markers are unchanged); the floppy golden hash moves with the kernel bytes (INV-08). IRQ0 changes runtime timing but Bochs is deterministic and checks assert on markers, not interleaving counts. The existing keyboard IRQ1 path is untouched.

4. **Rejected alternatives and why**: cooperative-only scheduling first, APIC timer, a `TASK_EXITED` state, a TSS now, per-task shell state, and a 1000 Hz tick — all rejected in ADR-0026 §4.

5. **Verification method**: new boot check `kernel_multitask`. Start: `ps` shows only task 0 (`0 main running`). `spawn busy` -> `spawn ok id=1`; then `ps` still answers promptly (proves preemption of a spinning task) and lists `1 busy runnable`; `kill 1` -> `kill ok`. `spawn worker` -> `spawn ok id=1`; read markers `worker 0` through `worker 4` (the worker runs all five iterations); `kill 1` -> `kill ok`; final `ps` shows only task 0. Also exercise `spawn` -> `spawn: missing name`, `spawn nope` -> `spawn: bad name`, and `kill 0` -> `kill: bad id`.

## Files Allowed to Change (whitelist)

- `kernel/kernel.mtm`, `kernel/isr.ttm`
- `tools/build_os.py`, `tools/golden-images.sha256` (regenerated floppy hash)
- `docs/adr/0026-kernel-multitasking-round-robin.md` (new), `docs/adr/README.md`
- `docs/requirements.md`, `docs/traceability.md`, `docs/high-level-design.md`, `docs/testing.md`, `docs/getting-started.md`, `docs/glossary.md`, `docs/plan/roadmap.md`, `docs/development-status.md`, `docs/development-log.md`, `docs/context-map.md` (regenerated)
- `.ai/task-cards/TC-026-*.md`, `.ai/task-cards/INDEX.md` (regenerated), `.ai/sessions/SESSION-*.md`, `.ai/sessions/INDEX.md` (regenerated)

## Explicitly Forbidden

- Adding user mode, system calls, a TSS/IOPB, or per-task address spaces
- Adding blocking/synchronization primitives or a `BLOCKED` state
- Changing the prompt, the existing command set/messages, or the keyboard IRQ1 path
- Letting `kill` target task 0, or letting a task return from its entry function
- Adding third-party runtime or script dependencies (INV-05)
- Hand-editing generated artifacts (INV-02)
- Writing implementation code before ADR-0026 is `Accepted` and this card is `Confirmed`

## Test Plan

- New test: `tools/build_os.py` boot check `kernel_multitask` (sequence above). Existing 30 checks unchanged and still green.
- Red-phase command and expected failure: run the new check against the current kernel -> `spawn` is an unknown command, so the `spawn ok id=1` marker is absent and the check fails.
- Failure paths: `spawn` -> `spawn: missing name`; `spawn nope` -> `spawn: bad name`; `kill 0` -> `kill: bad id`; 8th spawn -> `spawn: table full` (covered once the table fills).

## Acceptance

- [x] Red phase observed and recorded
- [x] Green phase observed and recorded
- [x] Verification row from AGENTS.md §2.2 applied
- [x] Generated artifacts regenerated and checked
- [x] Controlled documents bumped once
- [x] Commit message carries a type prefix and an anchor
- [x] No new compiler warnings

## Documents to Sync

- [x] docs/requirements.md (FR-24), docs/traceability.md
- [x] docs/high-level-design.md §25, docs/testing.md, docs/getting-started.md, docs/glossary.md, docs/plan/roadmap.md (P17)
- [x] docs/development-status.md, docs/development-log.md, docs/context-map.md (regenerated)
- [x] docs/adr/0026-kernel-multitasking-round-robin.md (`Accepted`), docs/adr/README.md
- [x] `.ai` card/index/session

## Actual Changes / Deviations (fill in when done)

- `kernel/kernel.mtm`: `pit_init` (8253 PIT channel 0, mode 3, divisor 11932, ~100 Hz), `pic_init` IRQ0 unmask (mask `0xFD` → `0xFC`) + IDT gate at vector `0x20`, the `TaskSlot` table (8 slots, `FREE`/`RUNNABLE`), `timer_irq_handler` (store current `rsp`, EOI, round-robin, return next `rsp` in `rax`), `task_spawn`/`task_kill` (4 KiB stack via `pmm_alloc_page`/`pmm_free_page`), `cmd_spawn`/`cmd_ps`/`cmd_kill` and the `task_worker`/`task_busy` demo tasks.
- `kernel/isr.ttm`: `isr_irq0_stub` saves 15 GPRs, calls `timer_irq_handler`, swaps `rsp` from `rax`, restores 15 GPRs, `iretq`.
- `tools/build_os.py`: new Boot 16 `kernel_multitask` check (`ps`/`spawn busy`/`kill 1`/`spawn worker` + `worker 0`..`worker 4`/negatives/final `ps`).
- `tools/golden-images.sha256`: floppy hash regenerated (`9260dcd7…667ce9c`); root hash unchanged.
- Deviation from the design proposal: the seeded initial frame gained `rsp`/`ss` (BUG-005) — the 5-qword `iretq` frame (`rip`/`cs`/`rflags`/`rsp`/`ss`) instead of the originally proposed 3 qwords (`rip`/`cs`/`rflags`), because long-mode `iretq` always pops five qwords even on a same-privilege return.
- Also fixed worker output atomicity (`cli()`/`sti()` around each `worker N` line) and removed the temporary `0xE9` vector debug print from `isr_common_stub`.
- Documents synced: ADR-0026 (0.3, `Accepted`), requirements FR-24 `Implemented`, traceability FR-24 `Implemented` + gaps note, ADR index, HLD §25, testing, getting-started, glossary, roadmap P17 `done`, development-status, development-log, and this card; `.ai` indexes and `docs/context-map.md` regenerated; BUG-005 recorded.
