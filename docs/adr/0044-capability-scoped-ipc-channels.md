---
title: Capability-scoped unidirectional IPC channels
adr_id: ADR-0044
version: 0.2
status: Accepted
owner: funnyddq
last_reviewed: 2026-12-29
deciders: funnyddq
date: 2026-12-29
category: adr
source_of_truth: false
---

# ADR-0044 Capability-scoped unidirectional IPC channels

## 1. Context

ADR-0041 (P26) gave every user process a 64-bit capability mask (`g_proc_caps[pid]`) and conditional handle installation, and ADR-0042 (P27) completed the object metadata layer, kernel SHA-256 trust anchor and zero-guess dual-runtime loader (NFR-05 `Implemented`). ADR-0043 (P28) added a per-process piped-stdin snapshot for shell pipelines, which is strictly one-shot and owned by Hermes.

User processes still have no general inter-process communication mechanism: they can only read FAT32 files (under `CAP_FS_READ`) and write to the console (under `CAP_CONSOLE`). There is no way for two ring-3 processes to exchange bytes directly without going through the filesystem or shell, and no capability boundary governing cross-process communication. The ADR-0032 North Star explicitly leaves capability-scoped IPC as an open follow-on increment requiring its own L2 ADR.

This ADR proposes the smallest concrete design that is genuinely capability-scoped, inter-process, deterministic and verifiable within Atalanta's 4-process single-core kernel.

## 2. Decision

### 2.1 New capability class (`CAP_IPC`) and grant profile

Add one capability bit to `g_proc_caps` in `kernel/kernel.mtm`:

| Class | Bit | Meaning |
| --- | --- | --- |
| `CAP_IPC` | `0x0000000000000010` | Create IPC channels, transfer IPC endpoint handles and read/write IPC handles |

Update `CAP_ALL` to `0x000000000000001F` (so Hermes pid 0 holds `CAP_IPC`).

To preserve backward compatibility with all existing boot checks, `caps` output and default-deny expectations:

- Existing grant profiles `default` (`0x5`), `console` (`0x4`) and `none` (`0x0`) remain **unchanged** and do **not** include `CAP_IPC`.
- Add a new grant profile `ipc` with mask `0x0000000000000015` (`CAP_FS_READ | CAP_CONSOLE | CAP_IPC`).
- An image's `KEX_DIR_CAPABILITY` manifest continues to intersect (never widen) the grant profile per ADR-0041 §2.3.

### 2.2 Handle kinds and bounded kernel channel pool

Extend the per-process 8-slot handle table (`g_handle_kind[32]`, ADR-0039 §2.3) with two new directional kinds:

| Kind | Meaning | Permitted I/O |
| --- | --- | --- |
| `3` | IPC receive endpoint (`ipc_recv`) | `read` and `close` only (`write` returns `-9`) |
| `4` | IPC send endpoint (`ipc_send`) | `write` and `close` only (`read` returns `-9`) |

`g_handle_cluster[idx]` stores the channel index `0..3` for kinds `3` and `4` (no extra per-handle array needed).

Add a fixed kernel pool of **4** unidirectional FIFO ring-buffer channels (256 bytes each, 1 KiB total static storage, zero dynamic heap allocation, deterministic under INV-08):

- `g_ipc_active[4]` (`0` free, `1` allocated)
- `g_ipc_buf[1024]` (`chan * 256 + offset`)
- `g_ipc_head[4]`, `g_ipc_tail[4]`, `g_ipc_len[4]`
- `g_ipc_readers[4]`, `g_ipc_writers[4]` (reference counts of open `kind=3` and `kind=4` handles across all processes)

A channel has **no global name and no numeric lookup syscall**: the only way to access a channel is to possess an open handle to one of its endpoints (capability-addressed, no ambient authority).

### 2.3 New syscalls (11 and 12) and reused I/O syscalls (3, 4, 5)

Reuse existing `read` (3), `write` (4) and `close` (5) for IPC handles, and add two minimal syscalls:

| Syscall | Signature | Required cap | Behavior and errors |
| --- | --- | --- | --- |
| `11` `ipc_create` | `ipc_create(out_fds: pointer(i32)) -> i64` | `CAP_IPC` | Allocates a free channel and installs `recv_fd` (`kind=3`) and `send_fd` (`kind=4`) into two free slots of the caller's handle table, writing `[recv_fd, send_fd]` (8 bytes) to validated user buffer `out_fds`. Errors: `-1` missing `CAP_IPC`, `-14` invalid/unmapped/kernel `out_fds`, `-24` fewer than 2 free handle slots, `-12` no free channel in pool. |
| `12` `ipc_grant` | `ipc_grant(target_tid: u64, fd: u64) -> i64` | `CAP_IPC` (caller **and** target) | Copies an open IPC endpoint (`kind=3` or `4`) from caller's `fd` into a free handle slot in the process owning live thread `target_tid`, incrementing `readers` or `writers`, and returns the new target fd number (`0..7`). Errors: `-1` caller or target lacks `CAP_IPC`, `-3` invalid/dead `target_tid`, `-9` invalid or non-IPC `fd` (file/console handles cannot be granted), `-22` target is kernel pid 0 or caller itself, `-24` target handle table full. |
| `3` `read` (extended) | `read(fd, buf, len) -> i64` | `CAP_IPC` | For `kind=3`: returns `-1` without `CAP_IPC`; validates user buffer (`-14`); if `len == 0` returns `0`; if channel has bytes, copies `min(len, g_ipc_len)` bytes into user memory and returns byte count; if empty and `writers == 0`, returns `0` (EOF); if empty and `writers > 0`, returns **`-11` (`EAGAIN`)** (non-blocking v1). For `kind=4`: returns `-9`. |
| `4` `write` (extended) | `write(fd, buf, len) -> i64` | `CAP_IPC` | For `kind=4`: returns `-1` without `CAP_IPC`; validates user buffer (`-14`); if `len == 0` returns `0`; if `readers == 0`, returns **`-32` (`EPIPE`)**; if buffer full, returns **`-11` (`EAGAIN`)**; otherwise copies `min(len, 256 - g_ipc_len)` bytes into ring buffer and returns byte count. For `kind=3`: returns `-9`. |
| `5` `close` (extended) | `close(fd) -> i64` | none | For `kind=3` or `4`: clears the handle slot, decrements `readers` or `writers`, and frees the channel (`g_ipc_active[c] = 0`) when both counts reach `0`. |

`proc_teardown(pid)` must also close any open `kind=3` or `4` handles held by the exiting process so channel slots and EOF notifications are never leaked.

Two new negative error codes join the ADR-0039/ADR-0041 table: **`-11` (`EAGAIN`)** and **`-32` (`EPIPE`)**. All existing error codes remain unchanged.

### 2.4 Non-blocking semantics in v1

IPC `read`/`write` are non-blocking in v1 (returning `-11` when empty-with-writers or full-with-readers). This guarantees zero deadlock risk on the single-core scheduler and requires no new `BLOCKED` wait kind; user programs coordinate with `yield()` or `sleep()` (syscalls 8/9).

### 2.5 Non-goals (this increment)

- No named IPC endpoints or global service registry (ambient authority is explicitly rejected).
- No blocking `read`/`write` or poll/select multiplexer (deferred until a concrete multi-client workload requires it).
- No granting of file or console handles through `ipc_grant` (`kind=1/2` stay non-transferable).
- No Hermes shell syntax change for IPC channels (existing `|` pipelines stay on ADR-0043 snapshots).
- No change to `boot/`, `kernel/isr.ttm`, the INV-07 handoff contract, or existing syscall numbers `0..10`.

## 3. Consequences

Positive:

- Processes gain genuine capability-scoped, directional byte-stream communication with zero ambient lookup.
- Default-deny holds on both sides: processes without `CAP_IPC` cannot create channels, cannot receive granted endpoints, and cannot read/write IPC handles (`-1`).
- Existing `default`/`console`/`none` profiles and all existing boot rounds remain completely unaffected.
- Memory usage is strictly bounded (4 channels × 256 bytes = 1 KiB static storage), preserving determinism (INV-08).

Negative and accepted trade-offs:

- Non-blocking `-11` (`EAGAIN`) requires user-space retry loops with `yield()`/`sleep()` rather than kernel-assisted blocking wakeups.
- Fixed limits (4 channels, 256 bytes per channel, 8 handles per process) constrain throughput and concurrency, matching the current 4-process kernel scale.
- `ipc_grant` targets a live `tid` rather than passing handles at `spawn` time because Atalanta has no user-mode `spawn` syscall yet.

Obligations created by this decision (discharged at implementation in TC-063):

- Update [`../kex-executable-format.md`](../kex-executable-format.md) §4.1 (syscalls 11 and 12, `-11`/`-32` errors) and [`../high-level-design.md`](../high-level-design.md) (handle kinds 3/4, `CAP_IPC`, `ipc` profile, channel pool).
- Add a new FR in [`../requirements.md`](../requirements.md) and [`../traceability.md`](../traceability.md).
- Add `ipc_create` and `ipc_grant` stubs to `user/runtime.ttm` and a new KEX test fixture plus boot smoke round (`ipc_caps`) verifying: creation, directional enforcement, EOF/EPIPE on close, EAGAIN on empty/full, `CAP_IPC` denial on default/console profiles, and cross-process grant between two `ipc`-profile processes (or refusal when target lacks `CAP_IPC`).
- Regenerate `tools/golden-images.sha256` from deterministic builds and update `docs/testing.md` and `docs/plan/roadmap.md`.

## 4. Alternatives considered

| Alternative | Why it was rejected |
| --- | --- |
| Global named IPC mailboxes (`open_channel("name")`) | Introduces ambient authority where any process guessing a name can attach; contradicts ADR-0032/ADR-0041 capability principles. |
| Blocking `read`/`write` with new `BLOCKED` wait kinds | Adds deadlock edge cases (e.g. single-thread full write or self-read) and scheduler wakeup complexity before v1 proves the handle/cap contract. |
| Grant `CAP_IPC` in the existing `default` profile | Weakens least-privilege for every existing program and alters the established `caps` output contract verified by prior boot rounds. |
| Reuse `kmalloc` for dynamic channel buffers | Unnecessary dynamic allocation and fragmentation risk for a 4-process kernel when 1 KiB static storage is simpler and strictly bounded. |

## 5. Review triggers

- Revisit if a multi-process workload needs blocking `read`/`write` or readiness polling (`poll`/`select`): add `BLOCKED` wait kinds for channel readable/writable wakeups.
- Revisit when a user-mode `spawn` syscall lands: allow passing IPC endpoint handles declaratively at child creation instead of only via `ipc_grant(target_tid, fd)`.
- Revisit if message-boundary or fd-passing-over-channel semantics are needed beyond raw byte streams.
