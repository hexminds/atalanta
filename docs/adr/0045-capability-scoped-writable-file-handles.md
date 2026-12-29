---
title: Capability-scoped writable file handles
adr_id: ADR-0045
version: 0.2
status: Accepted
owner: funnyddq
last_reviewed: 2026-12-29
deciders: funnyddq
date: 2026-12-29
category: adr
source_of_truth: false
---

# ADR-0045 Capability-scoped writable file handles

## 1. Context

ADR-0041 (P26) introduced the per-process 64-bit capability mask (`g_proc_caps[pid]`) and declared `CAP_FS_WRITE` (`0x2`), while ADR-0039 (P25) only wired `open` (syscall 2) for read-only FAT32 files (`flags == 0`, handle `kind = 2`). Today, `CAP_FS_WRITE` is initialized in `cap_init()` but has no syscall enforcement and no writable file handle kind; ring-3 programs cannot create, overwrite, or append files on the FAT32 root volume.

Meanwhile, the kernel already contains bounded, deterministic FAT32 write/append/multi-cluster helpers (`fat32_write_file`, `fat32_append_file`, up to 16384 bytes = 4 clusters) and validated user-buffer helpers (`user_range_ok`, `user_copy_in`). ADR-0044 (P30) completed `CAP_IPC` (`0x10`) using the same 8-slot per-process handle table (`kind = 3/4`). This ADR proposes the smallest concrete design to wire `CAP_FS_WRITE` (`0x2`) into user-mode file I/O without breaking any existing grant profile, syscall number, or boot test.

## 2. Decision

Wire `CAP_FS_WRITE` (`0x2`) into syscalls `2` (`open`), `4` (`write`), and `5` (`close`) using a new handle kind `5` (`fs_write`), a bounded per-handle write buffer strategy reusing `fat32_write_file`/`fat32_append_file`, and a new grant profile `fsrw` (`0x7`).

### 2.1 Grant profile (`fsrw`) and compatibility

Keep all existing grant profiles unchanged so no existing program gains write authority and no existing boot round changes behavior:

- `default` (`0x5`), `console` (`0x4`), `ipc` (`0x15`), and `none` (`0x0`) remain unchanged and do **not** include `CAP_FS_WRITE`.
- Add `fsrw` with mask `0x0000000000000007` (`CAP_FS_READ | CAP_FS_WRITE | CAP_CONSOLE`).
- Place `fsrw 7` before `none 0` in `CAP_PROFILE_TABLE` so Boot 27's `caps` expect trigger (`profile none ...`) continues to match.
- An image's `KEX_DIR_CAPABILITY` manifest continues to intersect (never widen) the grant profile per ADR-0041 §2.3.

### 2.2 Handle kind and bounded write staging

Extend the per-process 8-slot handle table (`g_handle_kind[32]`) with one new kind:

| Kind | Meaning | Permitted I/O |
| --- | --- | --- |
| `5` | Writable FAT32 file (`fs_write`) | `write` and `close` only (`read` returns `-9`) |

Because Atalanta is single-core and the existing FAT32 write path (`fat32_write_file` / `fat32_append_file`) already operates on whole up-to-4-cluster (16384-byte) buffers with 8.3 short-name entries, v1 keeps file-write state strictly bounded and deterministic with a single **kernel write-handle staging slot** (or small fixed pool of **2** write handles × 16384 bytes = 32 KiB static storage; only 2 concurrent `kind = 5` handles allowed system-wide to bound RAM usage):

- On `open` with write flags, allocate one free write-staging slot (returning `-12` if all 2 staging slots are occupied) and store the slot index in `g_handle_cluster[idx]`, the open mode (`O_TRUNC` vs `O_APPEND`) in `g_handle_pos[idx]`, and the buffered byte length in `g_handle_size[idx]`.
- Store the resolved `(parent_dir_cluster, name11[11])` per staging slot so `close` (and `proc_teardown`) commits deterministically without re-walking the path or holding a mutable CWD dependency.
- Commit to FAT32 on `close(fd)` (or discard cleanly without writing if `proc_teardown` terminates an unclosed handle — explicit choice to prevent half-written files on crashed processes).
- Wait: to keep the contract explicit, `close(fd)` commits via `fat32_write_file` (create/truncate) or `fat32_append_file` (append), frees the staging slot, and returns `0` on success or a negative error code (`-27` file too large, `-28` no space, `-2` missing file on append without create). `proc_teardown(pid)` releases the staging slot **without** committing uncommitted data so a crashed process never corrupts an existing file.

### 2.3 Open flags (`syscall 2`) and capability checks

Extend `open(path, flags)` (syscall `2`) to accept the following flag bits (all other bits return `-22` `EINVAL`):

| Flag | Value | Meaning |
| --- | --- | --- |
| `O_RDONLY` | `0x0` | Existing read-only open (requires `CAP_FS_READ`, returns `kind = 2`) |
| `O_WRONLY` | `0x1` | Write-only open (requires `CAP_FS_WRITE`, returns `kind = 5`) |
| `O_CREAT` | `0x2` | With `O_WRONLY`, allow creating a new 8.3 file if missing |
| `O_TRUNC` | `0x4` | With `O_WRONLY`, overwrite/truncate an existing file (or create if `O_CREAT` is set) |
| `O_APPEND` | `0x8` | With `O_WRONLY`, append buffered bytes to an existing file on `close` |

Validation rules on `syscall 2`:

- If `flags == 0`: exact existing behavior (`CAP_FS_READ` checked before path resolution, returns `-1` if missing).
- If `(flags & 0x1) == 0` and `flags != 0`: return `-22` (`EINVAL`).
- If `(flags & ~0xF) != 0`: return `-22` (`EINVAL`).
- If both `O_TRUNC` (`0x4`) and `O_APPEND` (`0x8`) are set: return `-22` (`EINVAL`).
- If `(flags & 0x1) != 0`: check `CAP_FS_WRITE` **before** path resolution (returning `-1` `EPERM` if missing).
- Reject directories (`-21` `EISDIR`), missing files when `O_CREAT` is clear or `O_APPEND` is set (`-2` `ENOENT`), non-8.3 names in v1 (`-22` `EINVAL`), and full per-process handle table (`-24` `EMFILE`) or full staging pool (`-12` `ENOMEM`).
- `user_range_ok` / path-length validation (`-14`, `-36`) remain unchanged.

### 2.4 `read` (`3`), `write` (`4`), and `close` (`5`) extensions

- `read(fd, buf, len)` on `kind = 5`: returns `-9` (`EBADF`, write-only handle).
- `write(fd, buf, len)` on `kind = 2`: returns `-9` (`EBADF`, read-only handle).
- `write(fd, buf, len)` on `kind = 5`: requires `CAP_FS_WRITE` (`-1`), checks `len <= 4096` (`-22`), validates readable user buffer (`user_range_ok(..., 5)`, `-14`), rejects if `buffered + len > 16384` (`-27` `EFBIG`), copies bytes into the staging slot via `user_copy_in`, advances `g_handle_size[idx]`, and returns `len`.
- `close(fd)` on `kind = 5`: commits staged bytes using `fat32_write_file` (when `O_APPEND` is clear) or `fat32_append_file` (when `O_APPEND` is set), clears the handle slot and staging slot, and returns `0` (or `-27` / `-28` / `-2` on FAT32 failure).

One new negative error code joins the ADR-0039/ADR-0041/ADR-0044 table: **`-28` (`ENOSPC`)**. All existing error codes remain unchanged.

### 2.5 Non-goals (this increment)

- No combined `O_RDWR` read+write handle mode.
- No LFN creation through `open` in v1 (reuses existing 8.3 `fat32_write_file`/`fat32_append_file`; LFN creation remains in the shell path or a future ADR).
- No files larger than 16384 bytes (4 clusters) through user-mode writes.
- No `unlink`/`rename`/`mkdir` syscalls in this increment.
- No change to `boot/`, `kernel/isr.ttm`, the INV-07 handoff contract, or existing syscall numbers `0..12`.

## 3. Consequences

Positive:

- Closes the I/O gap for `CAP_FS_WRITE` (`0x2`): ring-3 programs granted `fsrw` can create, overwrite, and append FAT32 files safely within strict size and capability bounds.
- Default-deny holds for all existing profiles (`default`, `console`, `ipc`, `none`), leaving all 33 existing boot rounds behaviorally unchanged.
- Commit-on-`close` and discard-on-`proc_teardown` ensure crashed user processes cannot leave half-written or corrupt FAT32 files.
- Reuses existing `fat32_write_file`/`fat32_append_file` helpers and adds zero dynamic heap allocation, preserving determinism (INV-08).

Negative and accepted trade-offs:

- Staging pool uses 32 KiB static `.bss` storage (2 slots × 16384 bytes) and limits concurrent open write handles to 2 system-wide.
- Changes are visible on disk only after `close(fd)`, not immediately after `write(fd, ...)`.
- Write-only 8.3 files capped at 16384 bytes match the existing kernel FAT32 write ceiling.

Obligations created by this decision (discharged at implementation in TC-064):

- Update `docs/kex-executable-format.md` §4.1 (open flags, `-28` `ENOSPC`), `docs/high-level-design.md` (handle kind `5`, `fsrw` profile, write staging pool).
- Add a new FR in `docs/requirements.md` and `docs/traceability.md`.
- Add test fixtures (`fwtest.kex`) and Boot 31 round (`kex_file_write`) verifying default-deny under `default`/`console`, create/write/readback, truncate/overwrite, append, `-9` directional errors, `-14` bad buffer, `-22` invalid flags, `-27` oversize, and discard-on-exit-without-close.
- Regenerate `tools/golden-images.sha256` from deterministic builds and update `docs/testing.md` and `docs/plan/roadmap.md`.

## 4. Alternatives considered

| Alternative | Why it was rejected |
| --- | --- |
| Direct sector writes inside `sys_write` | Duplicates cluster allocation and chain-extension logic already in `fat32_write_file`/`fat32_append_file`, and risks leaving corrupt partial FAT chains if a process panics or exits mid-write. |
| Add `CAP_FS_WRITE` to the existing `default` profile | Violates least-privilege for all existing binaries (including `wc`/`head`/`tail` and `fileio`) and breaks existing `caps` output expectations. |
| Dynamic `kmalloc` buffer per open write handle | Introduces fragmentation and failure paths unnecessary for a 4-process kernel when a 2×16 KiB static staging pool is strictly bounded and deterministic. |

## 5. Review triggers

- Revisit if user programs require `O_RDWR`, `unlink`/`mkdir` syscalls, LFN creation via `open`, or streaming writes larger than 16384 bytes.
- Revisit if concurrent writer demand exceeds 2 open write handles system-wide.
