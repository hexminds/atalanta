---
card_id: TC-037
title: Kernel process/thread model (Windows NT CreateProcess/CreateThread semantics) with W^X and NX enforcement
level: L2
status: Done
owner: funnyddq
created: 2026-12-24
related_adr: [ADR-0036]
related_inv: [INV-05, INV-07, INV-08]
---

# TC-037 Kernel process/thread model with W^X and NX

## Goal

Replace the flat 8-slot task table (ADR-0026) with a Windows NT process/thread split per ADR-0036 §2.1: a process owns the address space (`CR3` + per-process page tables from ADR-0035) and a thread owns the execution context (saved GPRs, kernel stack, user stack); threads of one process share the process `CR3`, the scheduler round-robins threads and loads `CR3` only when the next thread belongs to a different process while writing `TSS.RSP0` per thread. There is no `fork`, no copy-on-write and no frame reference counting. Also land the W^X/NX prerequisites of ADR-0036 §2.5: enable `EFER.NXE` and honor the NX PTE bit so user code is `U/S + R` (executable, not writable) and user data/stack are `U/S + R/W + NX` (not executable).

## Basis

- Decision: `docs/adr/0036-ring3-batch-c-process-thread-kex-loader.md` (`Accepted`).
- Requirement: FR-31 in `docs/requirements.md` (`Not started`; added at implementation).
- Invariants: INV-05 (Matum/Tatum only, no third-party runtime), INV-07 (bootloader-to-kernel handoff unchanged), INV-08 (kernel image grows → regenerate the floppy golden hash).

## Change Level and Rationale

L2. A new process/thread object model (user-visible `spawn`/`ps`/`kill` semantics), a change to the context-switch path (`CR3`/`TSS.RSP0`) and a security boundary (W^X/NX). ADR-0036 records the design; implementation may start only after the ADR is `Accepted` and this card reaches `Confirmed`.

## Design Proposal (mandatory before coding)

1. **Change points and files**: `kernel/kernel.mtm` (replace `g_task_*` with a fixed `g_proc_*` table — `CR3`, code image, working directory — and a fixed `g_thread_*` table — saved GPRs, kernel stack, user stack, TCB placeholder; extend `vmm_map_page` flags with the NX bit; switch `CR3` per process and `TSS.RSP0` per thread in `timer_irq_handler`; rewrite `cmd_spawn`/`cmd_ps`/`cmd_kill` over the two tables with stable `table full`/`bad id`/`bad name` messages; add the `process_thread` self-test); `boot/loader.ttm` (enable `EFER.NXE`, bit 11, alongside `EFER.LME`, bit 8); `kernel/isr.ttm` (reuse `load_cr3`); `tools/build_os.py` (add the `process_thread` boot-smoke step); `tools/golden-images.sha256` + golden images (regenerated, floppy only); `docs/*` sync.
2. **Approach**: per ADR-0036 §2.1/§2.5 — two fixed tables (process + thread) with their own bounds and explicit teardown, `CR3` per process and `RSP0` per thread, W^X via `U/S + R` code and `U/S + R/W + NX` data/stack; the loader refuses any `KEX_SEG_LOAD` segment carrying both `W` and `X`.
3. **Compatibility and impact**: the round-robin scheduler and the `isr_irq0_stub` switch machinery are reused unchanged; the ring-3 `hello` task's observable output is unchanged; the boot handoff (INV-07) is intact; the kernel image and floppy golden hash change (INV-08), the root image hash is unchanged.
4. **Rejected alternatives and why**: keeping the flat 8-slot task table (cannot express "N threads share one address space" without a process object — ADR-0036 §4); `fork`/`exec` with copy-on-write (the two hardest parts of the POSIX model — ADR-0036 §4).
5. **Verification method**: red phase — add the `process_thread` self-test step first and confirm it fails before the process/thread tables exist; green phase — implement, then `spawn`/`ps`/`kill` drive processes and threads, a second thread of one process shares the process `CR3`, a CPU-bound thread does not stall the shell, and the existing `kernel_multitask`/`ring3_hello`/`per_task_pagetable` checks still pass.

## Files Allowed to Change (whitelist)

- `kernel/kernel.mtm`, `kernel/isr.ttm`, `boot/loader.ttm`
- `tools/build_os.py`, `tools/golden-images.sha256` + regenerated golden images
- `docs/requirements.md`, `docs/traceability.md`, `docs/high-level-design.md`, `docs/testing.md`, `docs/getting-started.md`, `docs/glossary.md`, `docs/plan/roadmap.md`, `docs/adr/0036-*.md`, `docs/adr/README.md`, `docs/development-status.md`, `docs/development-log.md`
- `.ai/task-cards/TC-037-*.md`, `.ai/task-cards/INDEX.md`, `.ai/sessions/SESSION-*.md`, `.ai/sessions/INDEX.md`, `docs/context-map.md` (regenerated)

## Explicitly Forbidden

- Any third-party dependency (INV-05); the change is Matum/Tatum kernel code plus Python 3 standard-library gates
- Changing the bootloader-to-kernel handoff contract (INV-07)
- Hand-editing generated artifacts (INV-02)
- `fork`/`exec` with copy-on-write, dynamic linking/shared libraries, TLS segments, capability/sandbox (ADR-0036 §2.8 non-goals)

## Test Plan

- Tests added/modified: `tools/build_os.py` — the `process_thread` boot-smoke step; the existing `kernel_multitask`/`ring3_hello`/`per_task_pagetable` checks stay unchanged.
- Red-phase command and expected failure: `python tools/build_os.py` — the new `process_thread` step fails (no process/thread tables exist yet).
- Failure paths: `spawn`/`ps`/`kill` `table full` and `bad id`/`bad name` negative cases; a `W`-and-`X` segment is refused.

## Acceptance

- [x] ADR-0036 `Accepted` and this card `Confirmed`
- [x] Red phase observed and recorded
- [x] Green phase observed and recorded; `process_thread` passes; prior checks unchanged
- [x] W^X/NX enforced (code `U/S + R`, data/stack `U/S + R/W + NX`)
- [x] Floppy golden image regenerated and `--check-golden` passes (INV-08)
- [x] Verification row from AGENTS.md §2.2 applied; document gates green
- [x] No new compiler warnings

## Documents to Sync

- [x] `docs/requirements.md` (FR-31) + `docs/traceability.md`
- [x] `docs/high-level-design.md` (new §32), `docs/testing.md`, `docs/getting-started.md`, `docs/glossary.md` (add `process`/`thread`), `docs/plan/roadmap.md`
- [x] `docs/adr/0036-*.md` (`Accepted`), `docs/adr/README.md`
- [x] `docs/development-status.md`, `docs/development-log.md`
- [x] Generated artifacts regenerated (`.ai` indexes, `docs/context-map.md`)

## Actual Changes / Deviations

| File | Change | Related |
| --- | --- | --- |
| `kernel/kernel.mtm` | Replaced the flat `g_task_*` table with a fixed 4-slot process table (`g_proc_used`/`g_proc_cr3`/`g_proc_code`/`g_proc_cwd`/`g_proc_name`) and a fixed 8-slot thread table (`g_thread_used`/`g_thread_rsp`/`g_thread_stack`/`g_thread_ustack`/`g_thread_proc`/`g_thread_name`) plus `g_cur_cr3`; added `proc_thread_count`/`proc_teardown`; `timer_irq_handler` round-robins threads and loads `CR3` (through `load_cr3`) only when the next thread belongs to a different process, writing `TSS.RSP0` per thread; `cmd_spawn` distinguishes kernel threads (`busy`/`worker`, process 0) from a ring-3 process + primary thread (`hello`, private table + code image) with a `spawn: process table full` path; `cmd_kill`/`syscall_dispatch` free a thread's stacks and call `proc_teardown` when the thread was the last of its process; `proctest_self_test` maps code `U/S + R` (NX clear) and stack `U/S + R/W + NX` and asserts ownership, thread counting and last-thread teardown | ADR-0036 §2.1/§2.5 |
| `boot/loader.ttm` | Enabled `EFER.NXE` (bit 11) alongside `EFER.LME` (bit 8) — the hardware prerequisite for the NX PTE bit | ADR-0036 §2.5 |
| `tools/build_os.py` | Added the Boot 21 `process_thread` self-test (`proctest` -> `process/thread: OK`) | TC-037 |
| `tools/golden-images.sha256` | Regenerated the `atalanta-floppy.img` hash (INV-08); the root image hash is unchanged | INV-08 |
| `docs/requirements.md` | Added FR-31 (`Not started` -> `Implemented`); version 0.44 -> 0.45 | FR-31 |
| `docs/traceability.md` | Added the FR-31 row and tracking note; version 0.44 -> 0.45 | FR-31 |
| `docs/high-level-design.md` | Added the process/thread model component row and section 32 ADR-0036 (process/thread split + W^X/NX); version 0.33 -> 0.34 | ADR-0036 |
| `docs/testing.md` | Added the process/thread model test row and bumped the build-check counts; version 0.33 -> 0.34 | TC-037 |
| `docs/getting-started.md` | Updated the `spawn hello` walkthrough to describe the process/thread split; version 0.15 -> 0.16 | TC-037 |
| `docs/glossary.md` | Added `process`/`thread`/`NX`/`W^X` and updated the `task`/`task table`/`scheduler`/`context switch`/`per-task address space`/`spawn`/`ps`/`kill` entries; version 0.28 -> 0.29 | ADR-0036 |
| `docs/plan/roadmap.md` | Marked P23.1 done (P23.2 KEX loader remains planned); version 0.40 -> 0.41 | TC-037 |
| `docs/development-status.md` | P23.1 snapshot; version 0.48 -> 0.49 | TC-037 |
| `docs/development-log.md` | Appended the TC-037 entry; version 0.46 -> 0.47 | TC-037 |
| `.ai/task-cards/INDEX.md`, `.ai/sessions/INDEX.md`, `docs/context-map.md` | Regenerated | Generated |
