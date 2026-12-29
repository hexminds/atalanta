---
card_id: TC-064
title: P31 capability-scoped writable file handles
level: L2
status: Done
owner: funnyddq
created: 2026-12-29
completed: 2026-12-29
related_fr: [FR-41]
related_adr: [ADR-0045]
related_task: []
---

# TC-064 P31 Capability-Scoped Writable File Handles

## Goal

Wire `CAP_FS_WRITE` (`0x2`) into user-mode file I/O (`open` write flags `O_WRONLY`/`O_CREAT`/`O_TRUNC`/`O_APPEND`, handle kind `5` `fs_write`, `fsrw` grant profile `0x7`, bounded 2×16384-byte static write-staging pool, commit-on-`close` reusing `fat32_write_file`/`fat32_append_file`, and discard-on-`proc_teardown`) as specified in `ADR-0045` (`Proposed`).

> [!IMPORTANT]
> Implementation code must NOT be written until the owner accepts `ADR-0045` (`Proposed` → `Accepted`) and confirms this task card (`Draft` → `Confirmed`).

## Design Proposal (5 Elements)

1. **Change points and files**:
   - `docs/adr/0045-capability-scoped-writable-file-handles.md` and `docs/adr/README.md`: record the L2 decision (`Proposed`) and index it.
   - `kernel/kernel.mtm`: add `fsrw 7` to `CAP_PROFILE_TABLE` (before `none 0`), add the 2×16384-byte static write-staging pool (`g_fw_*`) with `(parent_dir_cluster, name11, mode, len, active)`, extend `open` (syscall `2`) and `handle_open` for write flags `0x1..0xF` with `CAP_FS_WRITE` checked before path resolution, add `kind = 5` dispatch in `handle_read` (`-9`), `handle_write` (staged `user_copy_in`), `close` (commit via `fat32_write_file`/`fat32_append_file`), and `proc_teardown` (discard without committing).
   - `tools/kex_fixtures.py` and `tools/build_os.py`: add `fwtest.kex` exercising create/write/overwrite/append, `CAP_FS_WRITE` refusal, direction errors, invalid flags, bad buffer, oversize write, and discard-on-unclosed-exit, seeded into `/bin` with `KEX_DIR_OBJECT` + `KEX_DIR_CAPABILITY` and anchored in `trust_anchors.ttm`.
   - `tools/boot_tests.py`: register Boot 31 `kex_file_write` round without modifying any prior boot round assertions.
   - `tools/golden-images.sha256`: regenerate from two deterministic `--build-only` builds after implementation.
   - Docs to sync at close-out: `docs/kex-executable-format.md`, `docs/high-level-design.md`, `docs/requirements.md`, `docs/traceability.md`, `docs/testing.md`, `docs/plan/roadmap.md`, `docs/development-status.md`, `.ai/STATUS.md`, `.ai/task-cards/INDEX.md`, `.ai/sessions/`.
2. **Approach**: reuse the existing 8-slot per-process handle table (`g_handle_kind` value `5` = `fs_write`; `g_handle_cluster` stores staging slot `0..1`, `g_handle_pos` stores open flags, `g_handle_size` stores staged byte length), `cap_check`, `user_range_ok`, `user_copy_in`, `vfs_split_path`, `fat32_to_83` (or existing short-name helper), `fat32_write_file`, and `fat32_append_file`. Commit happens atomically on `close(fd)`; `proc_teardown(pid)` releases the staging slot without writing so crashed processes never corrupt existing files. Error code `-28` (`ENOSPC`) joins the negative error table.
3. **Compatibility and impact**: existing grant profiles (`default` `0x5`, `console` `0x4`, `ipc` `0x15`, `none` `0x0`), existing syscalls `0..12`, bootloader, INV-07 handoff contract, and all 33 existing boot rounds remain behaviorally unchanged (`fsrw 7` placed before `none 0` so Boot 27's `caps` expect trigger stays intact). Both Golden image hashes will change because `kernel.exe` and `/bin` fixtures change.
4. **Rejected alternatives and why**:
   - **Direct sector writes inside `sys_write`**: duplicates FAT32 cluster-chain logic and risks corrupting files when a process exits or panics mid-write.
   - **Adding `CAP_FS_WRITE` to `default` profile**: weakens least-privilege for all existing userland binaries.
   - **Dynamic `kmalloc` write buffers**: unnecessary fragmentation and failure paths for a 4-process kernel compared to 2×16 KiB static storage.
5. **Verification method**:
   - Failing test first: add Boot 31 `kex_file_write` before implementing `kind = 5` / write flags and confirm `python tools/verify.py --only kex_file_write` fails as expected.
   - After implementation: `python tools/verify.py --only kex_file_write` passes (verifies `CAP_FS_WRITE` `-1` under `default`/`console`, create/write/readback, overwrite/truncate, append, `-9` read on write handle & write on read handle, `-14` bad buffer, `-22` invalid flags, `-27` oversize write, and discard-on-unclosed-exit).
   - Full close-out: `python tools/verify.py --determinism` (T4: doc gates + CTest + all 34 Bochs rounds + Golden + 2× SHA-256 byte-identity).

## Files Allowed to Change (Whitelist)

- `docs/adr/0045-capability-scoped-writable-file-handles.md`
- `docs/adr/README.md`
- `kernel/kernel.mtm`
- `tools/kex_fixtures.py`
- `tools/build_os.py`
- `tools/boot_tests.py`
- `tools/golden-images.sha256`
- `docs/kex-executable-format.md`
- `docs/high-level-design.md`
- `docs/requirements.md`
- `docs/traceability.md`
- `docs/testing.md`
- `docs/plan/roadmap.md`
- `docs/development-status.md`
- `.ai/task-cards/TC-064-p31-capability-scoped-writable-file-handles.md`
- `.ai/task-cards/INDEX.md`
- `.ai/STATUS.md`
- `.ai/sessions/`

## Acceptance

- [x] `ADR-0045` is `Accepted` by the owner and `TC-064` is `Confirmed` before implementation begins
- [x] `CAP_FS_WRITE` (`0x2`) is enforced before path resolution on write `open` and on `write` for handle kind `5`, returning `-1` under `default`/`console`/`ipc`/`none`
- [x] `close(fd)` commits via `fat32_write_file`/`fat32_append_file` and `proc_teardown` discards uncommitted staging slots cleanly
- [x] Boot 31 `kex_file_write` passes alongside all 33 prior boot rounds with `--check-golden`
- [x] `python tools/verify.py --determinism` exits 0

## Actual Changes / Deviations (fill in when done)

- `docs/adr/0045-capability-scoped-writable-file-handles.md` (0.1 `Proposed` -> 0.2 `Accepted`), `docs/adr/README.md` (0.63 -> 0.64).
- `kernel/kernel.mtm`: added `fsrw 7` (before `none 0`), 2×16384-byte static write-staging pool (`g_fw_*`), `fw_open`/`fw_write`/`fw_close_handle`/`fw_discard_handle`, handle kind `5`, `CAP_FS_WRITE` check before path resolution in `open`, `read`/`write` directional checks (`-9`), `close` commit via `fat32_write_file`/`fat32_append_file`, and `proc_teardown` discard.
- `tools/kex_fixtures.py`, `tools/build_os.py`, `tools/boot_tests.py`: added `fwtest.kex` (25 `/bin` seeds, 20 trust anchors) and Boot 31 `kex_file_write` (34 registered boot rounds).
- `tools/golden-images.sha256`: regenerated (`atalanta-floppy.img` = `c89f17a1ceafa47a71b8126138d77df0c363110c9112e1fbdd2f073c57e7f117`, `atalanta-root.img` = `dab02f4406e91d9c5f63f2d5cc0a08faa9a58e6e24cf75c751f469dac7ab27b6`; `kernel.exe` = `420352` bytes).
- Synced `docs/requirements.md` (0.57, `FR-41`), `docs/traceability.md` (0.57), `docs/kex-executable-format.md` (0.8), `docs/testing.md` (0.47), `docs/plan/roadmap.md` (0.57, §32), `docs/high-level-design.md` (0.47, §40).
- Deviations: (1) Checked `fat32_find` for `EISDIR` (`-21`) before `lfn_needs_long()` (`-22`) in `fw_open` so lowercase existing directories like `/bin` return `-21`; (2) used `flags >= cast(u64, 16)` instead of `0xFFFFFFFFFFFFFFF0` bitmask to avoid Matum literal truncation; (3) shrunk `fwtest.kex` stack buffer from `u8[4096]` to `u8[2048]` (8×2048 = 16384) to fit the 1-page 4 KiB user stack; (4) updated `IOTEST_SOURCE` invalid-flags case from `1` (`O_WRONLY`, now `-1` without `CAP_FS_WRITE` per `ADR-0045`) to `16` (`-22` `EINVAL`).
