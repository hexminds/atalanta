---
title: Blocking scheduler, exit status and handle I/O syscalls
adr_id: ADR-0039
version: 0.4
status: Accepted
owner: funnyddq
last_reviewed: 2027-01-01
deciders: funnyddq
date: 2026-12-25
category: adr
source_of_truth: false
---

# ADR-0039 Blocking scheduler, exit status and handle I/O syscalls

## 1. Context

ADR-0036 through ADR-0038 and TC-037/TC-038/TC-040 built the Windows-style process/thread tables, the per-process address spaces, the static KEX v2 loader and the Hermes `start <path> [args...]` command (ADR-0038). However:

- The thread table (`g_thread_used[8]`) has only used/unused entries. The 100 Hz PIT scheduler (`timer_irq_handler`) round-robins every used thread; there is no tick counter, no `BLOCKED` state, no way to suspend a thread without freeing it, and no behaviour defined for "no thread is runnable".
- Syscalls are limited to number 0 (`putstr`, ADR-0037 validation) and number 1 (`exit`, which ignores any status argument and tears the thread/process down immediately). There is no exit code, so `start` cannot report how a child ended.
- `start` is asynchronous: without waiting, child output interleaves with the next Hermes prompt and the exit result is unobservable. The `int 0x80` transition gate from ADR-0034 still exists even though all user code runs through `syscall`/`sysret`; ADR-0038 §2.5 deferred its retirement to P25.
- User KEX programs have no file or console output syscalls beyond `putstr`; `spawn`/`start` exist only in the Hermes shell (ring 0). The handle table and validated buffer I/O planned for P25 do not exist.

A Matum language constraint affects the user side of the ABI: `matumc --format=kex` implies `--user-program`, which injects only `sys_putstr` and `sys_exit`, forbids external symbols and inline assembly, and rejects any other runtime wrapper. New syscalls therefore need a runtime path that does not require a Matum compiler change. A drafting probe confirmed that compiling a Matum program with `--target=x64-freestanding --object-format=win64` (object mode, which allows `extern function` declarations), assembling an Atalanta-owned runtime stub with `tatum -f win64`, and linking both with `tatum-link --target=kex --image-base=0x8000000000 -e _start` produces a static KEX v2 image (header flags `0x32`, W^X segments) accepted by `kex_validate`. This keeps Matum as the only userland source language and needs no Matum repository change.

## 2. Decision

### 2.1 Thread states and scheduler core

Replace `g_thread_used` with a single authoritative per-thread state `g_thread_state[8]`: `FREE = 0`, `RUNNABLE = 1`, `BLOCKED = 2`. A blocked thread keeps its slot, kernel stack, user stack and process mapping; it is simply not selected. `ps` prints the existing two labels plus `blocked` for a blocked thread (`<tid> <name> running|runnable|blocked`).

Add per-thread wait metadata: `g_thread_wait_kind[8]` (`0 = none`, `1 = wait for process`, `2 = sleep until tick`), `g_thread_wait_arg[8]` (target pid or wake tick), `g_thread_wait_result[8]`, `g_thread_wake_pending[8]`, and `g_thread_syscall_block[8]` (marks a switched-away ring-3 waiter whose saved context is a syscall entry frame). Add a 64-bit tick counter `g_ticks` incremented once per PIT tick.

Scheduler rules:

- `sched_pick_next(from)` scans thread ids round-robin starting after `from` and returns the first `RUNNABLE` thread, or `-1`.
- `timer_irq_handler` sends EOI, increments `g_ticks`, wakes `BLOCKED` sleepers whose deadline is `<= g_ticks` (result 0), always stores the interrupted `frame` in `g_thread_rsp[g_cur_thread]`, then picks the next `RUNNABLE` thread. If none exists, it returns the interrupted `frame` (the current thread is a kernel-mode waiter idling in the kernel `sti`/`hlt` loop described below). A switch updates `g_cur_thread`, reloads `CR3` only when the next thread belongs to another process, and writes `TSS.RSP0` plus `syscall_set_stack` when the target has a user stack, exactly as today. A thread that is not `RUNNABLE` is never resumed by selection.
- **Ring-3 blocking.** A blocking syscall stores its syscall entry frame (`IrqContext` on the thread's kernel stack) as its resume context and returns the next runnable thread's saved frame from `syscall_dispatch`, reusing the frame swap the fast path already performs for `exit`. If no other thread is runnable, the thread parks in place: a kernel loop with interrupts enabled (`cpu_sti(); cpu_hlt(); cpu_cli();`) that re-checks its wake condition. `sched_wake(tid, result)` stores the result, sets `wake_pending`, and if `g_thread_syscall_block[tid]` is set writes the result into the saved frame's `RAX` and clears the marker so the resumed frame returns to user mode with the syscall result; if the thread is parked in the idle loop, the loop leaves when its state is `RUNNABLE` and the dispatcher writes the result into the live frame. If a timer tick switches away from a parked blocked thread, the tick's saved kernel frame becomes its resume context and `syscall_block` is cleared, so a later wake does not overwrite a kernel-mode frame.
- **Kernel-mode blocking (Hermes).** The shell thread (thread 0, kernel context) marks itself `BLOCKED`, registers for the wake, and parks in the same `sti`/`hlt` loop. Its resumable context is the kernel-mode interrupt frame captured by the timer while it idles; waking only flips state and sets `wake_pending`/`result`, and the loop returns the result when it resumes. No result is ever written into a kernel-mode frame.
- **Lost wakeups.** Every park point re-checks `wake_pending` and its wait condition under `cpu_cli()` before entering the loop; a wake that happens before the waiter parks sets `wake_pending` and the waiter consumes it immediately instead of blocking. State transitions and saved-frame writes run with interrupts masked (syscall entry already masks them; kernel wait paths use `cpu_cli`/`cpu_sti`).
- **`yield()`.** If another `RUNNABLE` thread exists, switch to the next one immediately (the current thread's syscall entry frame is saved as its resume context with result 0); otherwise return 0 without blocking.
- **`sleep(ms)`.** One-shot: `ms <= 0` returns 0; otherwise the deadline is `g_ticks + ceil(ms / 10)` (100 Hz) and the thread blocks until woken by the tick scan with result 0. No signals or early wake.

### 2.2 Exit status, wait and Hermes foreground `start`

- Syscall 1 becomes `exit(status)`: the low 8 bits of `status` are stored as the process exit code (`0..255`). `kill` uses the same exit path with code `255` for a user process.
- The process table gains `g_proc_exit_code[4]` and a single waiter slot `g_proc_waiter[4]` (`-1` when none, otherwise the waiting thread id). There is **no zombie state**: on exit the process delivers its code to the registered waiter (setting that waiter's `wait_result` and `wake_pending`, then waking it if blocked) and reaps its address space, page tables, kernel stack and user stack immediately, as today. If no waiter is registered, the code is discarded and the process is reaped immediately (asynchronous `start` semantics). One waiter per process; a second wait on the same live target fails with `-16` (EBUSY).
- Syscall 6 `wait(tid)` waits for the process owning thread `tid` to exit and returns its exit code `0..255`. Valid only for a live thread `1..7` that is not the caller and belongs to a user process (`g_thread_proc[tid] != 0`); otherwise `-3` (ESRCH) for a free thread, `-22` (EINVAL) for self or a kernel-process thread, `-16` (EBUSY) when that process already has a waiter. P25 has no ownership/parent check beyond liveness; capability handles in P26 add rights.
- Hermes `start` keeps its syntax and asynchronous behaviour. It gains an optional leading `-w` flag: `start -w <path> [args...]` is foreground: `-w` is consumed as a flag, never passed to `argv` (`argv[0]` stays `<path>`), and the existing 16-argument cap and all `start: ...` error messages are unchanged (a bare `start -w` reports `start: missing path`). Before making the child thread `RUNNABLE`, the shell registers itself (`tid 0`) as the child's waiter, then emits `start ok id=<tid>\n` under `cpu_cli()`/`cpu_sti()` as today so child output cannot precede it; it then blocks until the child exits and emits `wait ok id=<tid> exit=<code>\n` atomically under `cpu_cli()`/`cpu_sti()` before the next prompt. No child output can interleave with the prompt. `start` without `-w` registers no waiter, so the exit code is discarded and the process is reaped immediately as before.
- No zombie/exit-status retention without a registered waiter, no wait-any/wait-timeout/multiple waiters, no standalone Hermes `wait` command, no signals or Ctrl-C.

### 2.3 Per-process handle table

Each user process (`pid 1..3`) owns a fixed 8-entry handle table (`g_handle_kind[4 * 8]`, kind `0 = free`, `1 = console`, `2 = file`; plus `first_cluster`, `size`, `pos` as 32-bit fields per entry). Process 0 (kernel/shell) has no table.

- Handles `0 = stdin`, `1 = stdout`, `2 = stderr` are installed as console handles when the user process/primary thread is created and are permanent in P25: `close` on them returns `-9` (EBADF), `write` on 1 and 2 emits bytes through `kputc` (so it shares the shell's existing capture/redirection path and 16 KiB capture limit), `write` on 0 returns `-9`, `read` on 0 returns `-38` (ENOSYS), `read` on 1/2 returns `-9`.
- Dynamic file handles use the lowest free slot in `3..7`; running out returns `-24` (EMFILE).
- `open(path, flags)`: `path` is copied from the caller with ADR-0037 `user_string_copy` semantics (NUL-terminated, at most 4096 bytes including NUL, `-14` invalid page, `-36` no NUL) and resolved against the process's `g_proc_cwd` through the existing VFS path walk. `flags` must be `0` (read-only); any other value returns `-22` (EINVAL). The target must be a regular file: missing path `-2` (ENOENT), directory `-21` (EISDIR), size above `262144` bytes `-27` (EFBIG); a zero-length regular file is allowed and reads as EOF. On success the entry records `first_cluster`, `size` and `pos = 0`, and the fd is returned.
- `read(fd, buf, len)`: `0 <= len <= 4096` else `-22`; invalid/free fd `-9`; console `fd 0` returns `-38` (ENOSYS); only file handles are readable. The complete user buffer range `[buf, buf + len)` is validated first as user-writable pages (ADR-0037 walk with the PTE `R/W` bit required, overflow rejected) — failure returns `-14` with no bytes copied. Then `n = min(len, size - pos)` bytes are copied from the FAT32 cluster chain starting at `first_cluster` (walking `fat32_next_cluster` from the start cluster to the offset; no per-handle cache or heap buffer), `pos` advances by `n`, and `n` is returned (`0` at EOF). A corrupt cluster chain is a kernel integrity failure reported through `panic_storage` (`0x81`, FAT32) as today.
- `write(fd, buf, len)`: `0 <= len <= 4096` else `-22`; only console `fd 1`/`2` are writable (`fd 0` and file handles return `-9`). The complete buffer range is validated first as user-readable pages — failure returns `-14` and emits nothing. Then the bytes are emitted with `kputc` and `len` is returned.
- `close(fd)`: only an open file handle owned by the caller is closable; it clears the entry and returns 0. Standard handles, double close, free or out-of-range fds return `-9`.
- `getpid()` returns the caller's process id (`1..3`).

### 2.4 Syscall ABI, numbering and error codes

The register convention is unchanged from ADR-0036 and KEX §4.1: `RAX` = syscall number, arguments in `RDI`, `RSI`, `RDX`, `R10` (fourth), `R8`, `R9`; result in `RAX`; a negative result is an error; `RCX`/`R11` are clobbered by `syscall`; interrupts are masked on entry. Numbering (contiguous from the existing two):

| nr | name | signature | result |
| --- | --- | --- | --- |
| 0 | `putstr` | `(s)` | 0 or `-14`/`-36` (unchanged) |
| 1 | `exit` | `(status)` | does not return; exit code `status & 0xFF` |
| 2 | `open` | `(path, flags)` | fd or negative |
| 3 | `read` | `(fd, buf, len)` | bytes read or negative |
| 4 | `write` | `(fd, buf, len)` | bytes written or negative |
| 5 | `close` | `(fd)` | 0 or negative |
| 6 | `wait` | `(tid)` | exit code `0..255` or negative |
| 7 | `getpid` | `()` | pid `1..3` |
| 8 | `yield` | `()` | 0 |
| 9 | `sleep` | `(ms)` | 0 or negative |

Unknown syscall numbers return `-38` (ENOSYS) instead of leaving `RAX` untouched. Stable error values (negative `i64` in `RAX`):

| value | name | used for |
| --- | --- | --- |
| `-2` | ENOENT | `open`: path not found |
| `-3` | ESRCH | `wait`: target thread does not exist |
| `-9` | EBADF | invalid/free handle, handle not usable for the operation, or standard handle passed to `close` |
| `-12` | ENOMEM | kernel allocation failure |
| `-14` | EFAULT | invalid/unmapped/kernel or insufficiently permitted user buffer or string (ADR-0037) |
| `-16` | EBUSY | `wait`: target process already has a waiter |
| `-21` | EISDIR | `open`: target is a directory |
| `-22` | EINVAL | invalid argument: bad flags, length outside `0..4096`, waiting on self or a kernel thread |
| `-24` | EMFILE | per-process handle table full |
| `-27` | EFBIG | `open`: regular file larger than 262144 bytes |
| `-36` | ENAMETOOLONG | string without NUL within 4096 bytes (ADR-0037) |
| `-38` | ENOSYS | unknown syscall number or unsupported operation (console stdin read) |

Every user pointer is checked with the existing ADR-0037 page-permission walk over the permitted user range `0x8000000000..0x8040000000` at every paging level; reads of user buffers require user-accessible pages, writes require user-writable (`R/W`) pages, arithmetic overflow is rejected as `-14`, and the full range is validated before any visible side effect so failures emit/copy nothing. Syscalls execute with interrupts masked on this single-core kernel, so a mapping cannot change between validation and use (the ADR-0037 property).

### 2.5 Atalanta-owned user runtime stub and P25 KEX fixtures

Add `user/runtime.ttm`, an Atalanta-owned Tatum assembly runtime linked into P25 user programs:

- `_start` reads the initial user stack per KEX §4.1 (`argc` at `[rsp]`, `argv` at `rsp + 8`, `envp` after the `argv` NULL terminator), aligns the stack, calls the Matum `main(argc, argv, envp)` with the Win64 ABI (Win64 shadow space), and passes `main`'s return value to `sys_exit`; it never returns.
- One wrapper per syscall (`sys_putstr`, `sys_exit`, `sys_open`, `sys_read`, `sys_write`, `sys_close`, `sys_wait`, `sys_getpid`, `sys_yield`, `sys_sleep`) maps Win64 argument registers `RCX`/`RDX`/`R8`/`R9` to the syscall ABI `RDI`/`RSI`/`RDX`/`R10`, sets `RAX` to the number, executes `syscall`, preserves Win64 callee-saved `RDI`/`RSI` and returns the result in `RAX`.
- User programs compile as Matum freestanding Win64 objects (`matumc --target=x64-freestanding --object-format=win64`, source declares the wrappers `extern function` and `export unsafe function main(argc, argv, envp): i32`), `user/runtime.ttm` is assembled by `tatum -f win64`, and `tatum-link --target=kex --image-base=0x8000000000 -e _start` links both into a static KEX v2 image. No Matum compiler change is required; `hello.kex`/`args.kex` stay on the existing compiler `--format=kex` path so prior checks are unchanged.
- Two new deterministic fixtures are seeded into `/bin` on `atalanta-root.img`: `/bin/fileio.kex` opens `/HELLO.TXT`, reads it into a 64-byte stack buffer, closes it, writes the read bytes to fd 1, and exits with the byte count (`23` for the current `Hello Atalanta FAT32!\n` fixture); `/bin/sleep.kex` calls `sleep` with a long timeout (used to observe a `blocked` thread in `ps` and to verify that `kill` reclaims a blocked thread).

### 2.6 Retire the `int 0x80` transition gate

ADR-0038 §2.5 deferred retirement of the transition gate to P25. All user runtime stubs emit `syscall`, so remove the DPL-3 `int 0x80` IDT gate (`idt_set_gate_user` at vector `0x80`), the `isr_syscall_stub`/`isr_syscall_addr` entry and the `syscall_putstr`/`syscall_exit` `int 0x80` thunks from `kernel/isr.ttm`. `syscall_dispatch` remains the single dispatcher called by `syscall_fast_dispatch`. Design documents that describe ADR-0037's dual entry path are updated to the single `syscall`/`sysret` path; `putstr_validation` continues to drive `syscall_dispatch` with synthetic frames. A ring-3 `int 0x80` now faults instead of entering the kernel.

### 2.7 Non-goals (this increment)

- No process-creation syscall and no handle inheritance; `wait` has no parent/child ownership check beyond liveness (P26 capability handles add rights masks and default-deny inheritance).
- No zombie state, exit-status retention without a waiter, wait-any, timeouts or multiple waiters; no signals, Ctrl-C or job control.
- No writable file handles, file writes through `write`, directory handles, `seek`/`dup`, or console stdin `read` (fd 0 read is `-38`).
- No user threads (`CreateThread` syscall absent), no TLS/TCB, no dynamic linking or relocation.
- No per-handle sector cache or heap-backed file buffer; reads re-walk the cluster chain.
- No Hermes `wait` command; foreground wait is only `start -w`.
- No scheduling policy change beyond round-robin over `RUNNABLE` threads (no priorities, no time slices per state).

## 3. Consequences

Positive:

- Hermes can run a disk KEX in the foreground without interleaved prompt output and collect its exact exit code (`wait ok id=<tid> exit=<code>`), while asynchronous `start` keeps ADR-0038's behaviour and existing checks.
- User programs gain validated file-read and console-write capabilities plus `getpid`, `yield`, `sleep` and `wait` through one small, documented syscall table and error contract.
- The scheduler remains a small extension of the existing frame-swap design: one state array, one tick counter and a `wake_pending` guard; no ABI struct or slot count changes.
- Retiring `int 0x80` leaves one syscall entry path and removes the transition stubs without changing the fast path.
- No Matum compiler change is needed; the user runtime is Atalanta-owned and deterministic like the kernel ISR assembly.

Negative and accepted trade-offs:

- A ring-3 syscall that blocks with no other runnable thread, or a kernel wait, parks with interrupts enabled in an `sti`/`hlt` loop; all state transitions and wake deliveries must respect CLI/STI and `wake_pending` invariants, or a lost wakeup/hang results. This is only safe on the single-core non-preemptible kernel assumed so far.
- Blocked threads keep their slots (thread table still fixed at 8, process table at 4); a long-sleeping process consumes a process/thread slot until it exits or is killed.
- One waiter per process and no zombie means an exit status is lost if no waiter was registered before exit; `wait(tid)` cannot reap a thread that has already exited, and `start -w` must register before activation.
- The handle table is fixed at 8 slots (5 dynamic files) and read-only; `open` rejects files over 262144 bytes (reusing the ADR-0038 bound), `read`/`write` are capped at 4096 bytes per call, and reads re-walk FAT32 chains.
- Syscall `write` to fds 1/2 goes through `kputc`, so it shares the shell's global capture buffer (16 KiB limit) and cannot bypass redirection; asynchronous child output can still interleave with the prompt.
- Removing `int 0x80` changes the ring-3 ABI surface; no in-tree user program uses it (all use `syscall`), but any external legacy binary would fault.
- Both golden images change (kernel code and `/bin` fixtures), so both hashes in `tools/golden-images.sha256` must be regenerated at implementation.

Obligations created by this decision (discharged at implementation):

- Added FR-35 to [`../requirements.md`](../requirements.md) and [`../traceability.md`](../traceability.md) at implementation.
- Update [`../high-level-design.md`](../high-level-design.md) (scheduler states, exit/wait, handle table, syscall table, runtime stub), [`../kex-executable-format.md`](../kex-executable-format.md) (§4.1 syscall table/runtime), [`../testing.md`](../testing.md) (new checks and counts), [`../glossary.md`](../glossary.md), [`../plan/roadmap.md`](../plan/roadmap.md) (P25 complete), [`../development-status.md`](../development-status.md) and [`../../tracking/development-log.md`](../../tracking/development-log.md); mark ADR-0039 `Accepted` and the P25 task card `Confirmed`/`Done` per process.
- Add boot smoke checks for `start -w /bin/fileio.kex` (file read, console write, `wait ok ... exit=23`, cleanup) and blocked/`sleep`/`yield`/`kill` behaviour, plus kernel self-tests for every negative syscall path (invalid handles, kernel/unmapped/read-only buffers, bad lengths/flags, unknown syscall), and update existing `ps`/count expectations where needed.
- Regenerate both golden hashes, the generated indexes, `tracking/task-cards/INDEX.md`, `.ai/sessions/INDEX.md` and `docs/context-map.md`.

## 4. Alternatives considered

| Alternative | Why it was rejected |
| --- | --- |
| POSIX-style zombies with `waitpid(-1)` and parent tracking | Needs parent/child state and zombie slots that shrink an already 4-slot process table, and clashes with asynchronous `start`; a single registered waiter with immediate reaping is smaller and preserves ADR-0038 semantics. |
| Make `start` wait by default | Breaks ADR-0038's asynchronous `CreateProcess` contract and the existing `start /bin/...` smoke checks; the `-w` flag adds waiting without changing default behaviour. |
| Model `wait` on typed process handles / `WaitForSingleObject` | Process handles and rights masks are exactly P26's capability-handle scope; a tid-based wait plus a single waiter slot is the minimal P25 step. |
| Add a dedicated idle thread (occupying one of the 8 thread slots) | Changes thread ids/counts and `ps`, costs a slot, and adds a fake task; the in-place `sti`/`hlt` park plus timer-frame capture needs no new slot. |
| Extend Matum `--user-program` with new `sys_*` wrappers | Requires a cross-repository Matum change and compiler release coupling; the Atalanta-owned `user/runtime.ttm` object linked with `tatum-link` was verified during drafting to produce a valid static KEX without touching Matum. |
| Writable file handles and `open` flags with create/truncate in P25 | Needs FAT32 directory-update and file-write state inside open handles; P25 limits `open` to read-only and `write` to console fds 1/2. |
| Validate user buffers on the fly and return partial counts | Violates ADR-0037's no-visible-side-effect rule (`write` must emit nothing, `read` must copy nothing on error) and can leak partial output. |
| Keep `int 0x80` as well as `syscall` | Already deferred once by ADR-0038; all user code uses `syscall`, so keeping dead transition gates only adds duplicate entry paths to maintain and test. |

## 5. Review triggers

- Revisit when P26 lands capability handles: replace or wrap tid-based `wait` with typed process handles and rights, and decide writable file handles, handle inheritance and ownership checks.
- Revisit when a process-creation or `CreateThread` syscall lands: waiter queues for multiple threads and users, multi-thread process exit semantics, and zombie/status retention policies.
- Revisit when multiple CPUs, kernel preemption or interrupt-context scheduling lands: CLI/STI-based blocking invariants and frame ownership would need locking.
- Revisit when IPC, pipes or console stdin input for user processes is wanted: fd 0 read currently `-ENOSYS`, and the shell's streaming stdin abstraction may need to become handle-backed.
- Revisit when files larger than 262144 bytes or demand paging arrive: `open`/`read` size caps and cluster re-walk costs would change.
- Revisit if any userland binary or test requires `int 0x80` compatibility (none exists in the tree).


## 6. Implementation notes (2026-12-25)

Implemented as TC-042 (`Done`) with `user/runtime.ttm`, the P25 fixtures `/bin/fileio.kex`, `/bin/iotest.kex` and `/bin/sleep.kex` seeded into `atalanta-root.img`, and boot checks `kex_file_io`, `kex_blocked_sleep` and `kex_syscall_errors`.

- The measured exit code of `fileio.kex` is `22` (the 22 bytes of `Hello Atalanta FAT32!\n`), not the `23` estimated during drafting; the check asserts `wait ok id=1 exit=22`.
- One additional fixture `iotest.kex` drives 27 positive and negative syscall cases (bad/free/out-of-range fds, kernel/unmapped/read-only buffers, bad lengths/flags, self/free wait targets, `getpid`/`yield`/`sleep(0)`, close semantics) and exits `0` on success; Boot 25 asserts `iotest: OK` and `wait ok id=1 exit=0`.
- Matum's C11 frontend passes a string literal to an `extern` function as a two-slot `String {ptr, len}` pair; P25 fixtures bind literals to a `pointer(u8)` local before calling `sys_*` wrappers so the Win64 register layout matches the runtime stubs.
- `g_proc_waiter[proc] = 0` makes thread 0 (the Hermes shell) a valid waiter, so `sched_wake` accepts `tid >= 0` while timer sleep-wakeup scanning still starts at thread 1.
- Both golden hashes were regenerated: floppy `554232440f7c5f8c9673a766aeaf582112f6d737f588cebec5014405bdc23fa5`, root `663cecd2b823cdd54256a56b0a53307963435f379c6200d112a360d529e1149f`.
- P28 (ADR-0043, TC-046 `Done`) refines §2.3 for piped stdin only: `kex_load_process` snapshots `g_stdin_active`/`g_stdin_len` into per-process `g_proc_stdin_has`/`g_proc_stdin_len`/`g_proc_stdin_pos`, and `handle_read` fd 0 returns `-38` only when `has == 0`, otherwise `0` at EOF or copies the snapshot with `CAP_CONSOLE`; non-piped fd 0 still returns `-38` and `iotest` passes. Boot 29 `userland_utils` covers this plus the ring-3 `wc`/`head`/`tail` migration, and both Golden hashes are now floppy `133c8ba55e7cb95cc6ca715ce7221c8e0e54ba83e8acba5407b3290217039c9e` and root `566ca8594e9400114f6c06d7a6bc73fcf14503cd1ddc24155dddff85274e02f5`.
