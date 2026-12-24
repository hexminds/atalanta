---
card_id: TC-037
title: Kernel process/thread model (Windows NT CreateProcess/CreateThread semantics) with W^X and NX enforcement
level: L2
status: Confirmed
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

- [ ] ADR-0036 `Accepted` and this card `Confirmed`
- [ ] Red phase observed and recorded
- [ ] Green phase observed and recorded; `process_thread` passes; prior checks unchanged
- [ ] W^X/NX enforced (code `U/S + R`, data/stack `U/S + R/W + NX`)
- [ ] Floppy golden image regenerated and `--check-golden` passes (INV-08)
- [ ] Verification row from AGENTS.md §2.2 applied; document gates green
- [ ] No new compiler warnings

## Documents to Sync

- [ ] `docs/requirements.md` (FR-31) + `docs/traceability.md`
- [ ] `docs/high-level-design.md` (new §32), `docs/testing.md`, `docs/getting-started.md`, `docs/glossary.md` (add `process`/`thread`), `docs/plan/roadmap.md`
- [ ] `docs/adr/0036-*.md` (`Accepted`), `docs/adr/README.md`
- [ ] `docs/development-status.md`, `docs/development-log.md`
- [ ] Generated artifacts regenerated (`.ai` indexes, `docs/context-map.md`)

## Actual Changes / Deviations (fill in when done)

Not yet implemented (card `Confirmed`; implementation pending).
