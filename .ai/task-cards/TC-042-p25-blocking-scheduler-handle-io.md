---
card_id: TC-042
title: P25 blocking scheduler, exit status, handle I/O syscalls and user runtime stub
level: L2
status: Done
owner: funnyddq
created: 2026-12-25
related_adr: [ADR-0039]
related_inv: [INV-01, INV-02, INV-03, INV-04, INV-05, INV-06, INV-07, INV-08]
---

# TC-042 P25 blocking scheduler, exit status, handle I/O syscalls and user runtime stub

## Goal

Implement ADR-0039: add the `FREE`/`RUNNABLE`/`BLOCKED` thread states with `wait`/`sleep`/`yield` and lost-wakeup guarding, process exit codes delivered through one registered waiter with immediate reaping, per-process 8-slot handle tables and validated syscalls 2..9 with the stable negative error table, the Atalanta-owned `user/runtime.ttm` stub linked into static KEX v2 fixtures, Hermes foreground `start -w`, and retirement of the `int 0x80` gate.

## Basis

- Specification clause: [`docs/adr/0039-blocking-scheduler-exit-status-and-handle-io-syscalls.md`](../../docs/adr/0039-blocking-scheduler-exit-status-and-handle-io-syscalls.md) (`Accepted`), [`docs/charter.md`](../../docs/charter.md) §5.
- Design section: [`docs/high-level-design.md`](../../docs/high-level-design.md) §35, [`docs/kex-executable-format.md`](../../docs/kex-executable-format.md) §4.1.
- Upstream plan item: [`docs/plan/roadmap.md`](../../docs/plan/roadmap.md) §25 P25.1.

## Change Level and Rationale

**L2**: language-visible syscall ABI, a new boot-visible Hermes command form (`start -w`), a new runtime stub and new deterministic root image fixtures, plus removal of the ring-3 `int 0x80` gate. ADR-0039 was accepted by the owner on 2026-12-25 before coding; the owner then directed immediate implementation of P25 ("急速"), which confirmed this card in the same batch.

## Design Proposal (mandatory before coding)

1. **Change points and files**:
   - `kernel/kernel.mtm`: replace `g_thread_used` with `g_thread_state` (`0 FREE`, `1 RUNNABLE`, `2 BLOCKED`) plus wait metadata (`g_thread_wait_kind/arg/result/wake_pending/syscall_block`), `g_ticks`, `g_proc_exit_code`/`g_proc_waiter`, and the per-process handle arrays (`g_handle_kind/cluster/size/pos`, `g_syscall_path`); add `sched_pick_next`/`sched_activate`/`sched_wake`, rewrite `timer_irq_handler`, add `user_page_perm`/`user_range_ok`/`user_copy_out`/`user_console_write`, `proc_handles_init`/`handle_open`/`handle_read`/`handle_write`, `ring3_block`/`ring3_yield`/`kernel_wait_proc`, and the full syscall dispatch table; update `cmd_start` (optional `-w` flag, waiter registration, `wait ok id=<tid> exit=<code>`), `cmd_ps` (`blocked`), `cmd_kill` (reclaim blocked threads, exit code 255 wake), `cmd_spawn`/`proc_teardown`/`proc_thread_count` and `kernel_main` initialization; drop `idt_set_gate_user` and the `int 0x80` externs.
   - `kernel/isr.ttm`: remove `isr_syscall_stub`, `isr_syscall_addr`, `syscall_putstr`, `syscall_exit` and their globals; keep `syscall_iret_restore` for the frame-swap path.
   - `user/runtime.ttm` (new): Tatum assembly `_start` (KEX §4.1 stack → Win64 call of Matum `main(argc, argv, envp)` → `exit(return)`) and `sys_putstr`/`sys_exit`/`sys_open`/`sys_read`/`sys_write`/`sys_close`/`sys_wait`/`sys_getpid`/`sys_yield`/`sys_sleep` wrappers mapping Win64 `RCX/RDX/R8/R9` to the syscall `RDI/RSI/RDX/R10` registers.
   - `tools/build_os.py`: add `FILEIO_SOURCE`, `IOTEST_SOURCE`, `SLEEP_SOURCE`; assemble `user/runtime.ttm` with `tatum -f win64`; compile Matum objects with `matumc --target=x64-freestanding --object-format=win64` and link with `tatum-link --target=kex --image-base=0x8000000000 -e _start`; seed `fileio.kex`, `iotest.kex` and `sleep.kex` into the deterministic root volume; add Boot 23–25 checks `kex_file_io`, `kex_blocked_sleep`, `kex_syscall_errors`.
   - `tools/golden-images.sha256`: measured floppy and root hashes after the change.
   - Documents: `docs/adr/0039…` (`Accepted`), `docs/adr/README.md`, `docs/requirements.md` (FR-35), `docs/traceability.md`, `docs/high-level-design.md` §33/§35, `docs/kex-executable-format.md` §4.1/§7.8, `docs/glossary.md`, `docs/testing.md`, `docs/plan/roadmap.md` §25, `docs/development-status.md`, `docs/development-log.md`, `.ai/task-cards/TC-042…`, `.ai/sessions/SESSION-20261225-10.md`, `.ai/handoff-practices.md`, `.ai/bug-log.md`, generated indexes.
2. **Approach**: one authoritative thread-state array; blocked ring-3 threads save their syscall entry frame and return the next thread's frame through the existing `syscall_fast_switch`/`syscall_iret_restore` path, or park in a `cpu_sti(); cpu_hlt(); cpu_cli();` loop while interrupts are still masked on syscall entry. `sched_wake(tid, result)` (accepting `tid >= 0` so the shell waiter works) flips state and patches the saved frame's RAX only for syscall waiters; parked kernel-mode waiters poll `wake_pending`/`wait_result`. Exit delivers the code to the single registered `g_proc_waiter[proc]` and reaps immediately, no zombie state. User memory is validated in full with `user_page_perm` (`mask 5` readable, `mask 7` writable, P|US|RW at every level) before any copy or emit; I/O walks the FAT32 cluster chain per call with the shared `g_ata_buf` and the n≤4096 cap. The user runtime is a separate Atalanta-owned Tatum object so Matum needs no compiler change.
3. **Compatibility and impact**: existing syscalls 0 (`putstr`) and 1 (`exit`) keep their validation and 0..255 exit-code semantics upgraded from "ignore status"; async `start` and `spawn` behavior is unchanged; new Hermes `start -w` leaves all prior messages identical and adds only `wait ok id=<tid> exit=<code>`. `int 0x80` is removed (ring-3 code must use `syscall`; all in-tree KEX fixtures already do). Process/thread tables stay 4/8 slots and 4 KiB stacks; both golden images change because kernel code and `/bin` fixtures change.
4. **Rejected alternatives and why**: dedicated idle thread (consumes a slot and changes ids), POSIX zombies/multiple waiters (conflicts with async `start` and fixed process slots), writable file handles (needs FAT32 directory update state), extending Matum `--user-program` (cross-repo change), on-the-fly partial buffer validation (violates ADR-0037 no-side-effect rule), keeping `int 0x80` (all code uses `syscall`).
5. **Verification method**: new boot fixtures with expected values from ADR-0039: `fileio.kex` exits with the measured content length (22 bytes), `iotest.kex` checks 27 documented negative/positive syscall results and exits 0, `sleep.kex` blocks in `sleep(60000)` and is observable as `blocked` and reclaimable by `kill`. `--check-golden` must stay green for all prior checks; both hashes regenerated from measured `--build-only` output; CTest 6/6 in Debug and Release; document gates green.

## Files Allowed to Change (whitelist)

- `kernel/kernel.mtm`, `kernel/isr.ttm`, `user/runtime.ttm` (new)
- `tools/build_os.py`, `tools/golden-images.sha256`
- `docs/adr/0039-blocking-scheduler-exit-status-and-handle-io-syscalls.md`, `docs/adr/README.md`, `docs/requirements.md`, `docs/traceability.md`, `docs/high-level-design.md`, `docs/kex-executable-format.md`, `docs/glossary.md`, `docs/testing.md`, `docs/plan/roadmap.md`, `docs/development-status.md`, `docs/development-log.md`
- `.ai/task-cards/TC-042-*.md`, `.ai/sessions/SESSION-20261225-10.md`, `.ai/handoff-practices.md`, `.ai/bug-log.md`
- Generated `.ai/task-cards/INDEX.md`, `.ai/sessions/INDEX.md`, `docs/context-map.md`

## Explicitly Forbidden

- Changing INV-01..INV-08, boot/handoff contract, existing `start:`/`spawn:`/`kill:` messages or panic codes.
- Hand-editing golden hashes without measuring them; weakening assertions.
- Adding non-stdlib Python dependencies or third-party code; changing the Matum repository.

## Test Plan

- `python tools/build_os.py --check-golden`: expect `43 passed, 0 failed` (1 build + 1 persist_disk + 40 boot checks + `golden_image`), covering `kex_file_io`, `kex_blocked_sleep`, `kex_syscall_errors` and all prior 40 checks.
- `python tools/build_os.py --build-only --check-golden` twice: expect `3 passed, 0 failed` with identical hashes (INV-08).
- `python tools/build.py -c both --test`: 6/6 CTest document gates in Debug and Release.
- Document gates: `check_docs.py --selftest`, `gen_test_docs.py --check`, `doc_version.py --check`, `gen_ai_index.py --check`, `gen_context_map.py --check`, `check_context_budget.py` (+ `--boot`), `git diff --check`.

## Acceptance

- [x] ADR-0039 Accepted; owner approved immediate P25 implementation (TC-042 Confirmed) in the same batch
- [x] All ADR-0039 §2.1–§2.6 decisions implemented (`BLOCKED` state, exit status/wait, handles, syscall table/errors, runtime stub, `int 0x80` retired)
- [x] Boot checks `kex_file_io`, `kex_blocked_sleep`, `kex_syscall_errors` green; prior checks unchanged and green (`--check-golden` 43/0)
- [x] Deterministic rebuilds identical; golden manifest matches measured hashes
- [x] CTest 6/6 both configurations; all document gates green
- [x] Controlled documents bumped and synchronized; indexes regenerated

## Documents to Sync

- [x] `docs/adr/0039…` (`Accepted`) and `docs/adr/README.md`
- [x] `docs/requirements.md` / `docs/traceability.md` FR-35
- [x] `docs/high-level-design.md` §33/§35, `docs/kex-executable-format.md` §4.1/§7.8, `docs/glossary.md`
- [x] `docs/testing.md`, `docs/plan/roadmap.md` §25, `docs/development-status.md`, `docs/development-log.md`
- [x] `.ai` handoff, practices, bug log and generated indexes

## Actual Changes / Deviations (fill in when done)

Owner accepted ADR-0039 and directed immediate P25 implementation on 2026-12-25. Implemented all items above. Measured verification: `python tools/build_os.py --check-golden` = `43 passed, 0 failed`; `python tools/build_os.py --build-only --check-golden` twice = `3 passed, 0 failed` with floppy `554232440f7c5f8c9673a766aeaf582112f6d737f588cebec5014405bdc23fa5` and root `663cecd2b823cdd54256a56b0a53307963435f379c6200d112a360d529e1149f`; `python tools/build.py -c both --test` = 6/6 in Debug and Release.

Deviations: (1) `fileio.kex` exits with `22` (measured length of `Hello Atalanta FAT32!\n`) rather than the `23` estimated in ADR-0039; ADR-0039 §6 records the actual value. (2) Added `iotest.kex` as a diagnostic fixture covering the 27 negative/positive error paths required by ADR-0039's obligations; not separately named in the draft. (3) Matum C object-mode string literals passed directly to `extern` functions expand to a two-slot `String {ptr,len}` pair, so fixtures bind literals to `pointer(u8)` locals before calling `sys_*`; recorded in handoff practices and ADR-0039 §6. (4) During bring-up `sched_wake` initially rejected `tid == 0`, hanging `start -w`; fixed to `tid < 0` and covered by `kex_file_io`. No other deviations.
