---
card_id: TC-040
title: Load static KEX executables from FAT32 and run them via Hermes start
level: L2
status: Done
owner: funnyddq
created: 2026-12-25
related_adr: [ADR-0038]
related_inv: [INV-01, INV-02, INV-05, INV-07, INV-08]
---

# TC-040 Load static KEX executables from FAT32 and run them via Hermes start

## Goal

After owner approval of ADR-0038 and confirmation of this card, seed static Matum/Tatum KEX binaries (`/bin/hello.kex`, `/bin/args.kex`) into `atalanta-root.img`, load KEX executables from FAT32 via a bounded heap-backed VFS reader, populate real `argc`/`argv` on the initial user stack, and run them from Hermes with `start <path> [args...]`.

## Basis

- Specification: ADR-0036 (Windows-style process/thread model, static KEX v2 loader, `crt0` ABI, `syscall`/`sysret`) and [`docs/kex-executable-format.md`](../../docs/kex-executable-format.md) §4.4.
- Decision: ADR-0038 (`Accepted`, owner-approved on 2026-12-25).
- Related invariants: INV-01, INV-02, INV-05, INV-07 and INV-08.

## Change Level and Rationale

L2 because `start <path> [args...]` introduces a new user-visible Hermes command and error contract, extends the `crt0` initial stack population with real `argc`/`argv`, and adds `/bin/*.kex` fixtures to `atalanta-root.img`.

## Design Proposal (mandatory before coding)

1. **Change points and files**: `tools/build_os.py` compiles `hello.mtm` and `args.mtm` into static KEX v2 binaries, passes them to `tools/fat32_format.py`, and adds the `kex_disk_exec` boot-smoke check. `tools/fat32_format.py` seeds a deterministic `/bin` directory holding `/bin/hello.kex` and `/bin/args.kex`. `kernel/kernel.mtm` adds `vfs_read_file_alloc`, extends `kex_load_process` to write `argc`/`argv` strings and pointer tables onto the user stack top page, and adds `start` to `shell_command_names()` and `cmd_start` to `shell_exec_body`. `tools/golden-images.sha256` is regenerated for both images. `docs/requirements.md`, `docs/traceability.md`, `docs/high-level-design.md`, `docs/testing.md`, `docs/plan/roadmap.md`, `docs/development-status.md`, `docs/development-log.md` and `docs/adr/0038-disk-kex-loading-and-hermes-exec.md` are synchronized, and generated indexes are regenerated.
2. **Approach**: Reuse `vfs_resolve_path`, `fat32_next_cluster`, `kmalloc`/`kfree`, `kex_validate`, `kex_load_process` and `thread_seed_user`. `vfs_read_file_alloc` validates that the target is a regular file with `0 < size <= 262144`, allocates a temporary heap buffer, reads the full cluster chain, and hands it to `kex_load_process`. `kex_load_process` copies up to 16 NUL-terminated argument strings into the top of the user stack page, aligns the pointer table to 16 bytes, and writes `[argc, argv[0..argc-1], 0, 0, auxv..., 0, 0]` below it, setting `g_proc_initial_rsp[pid]` to the aligned `argc` address. `cmd_start` frees the temporary heap buffer on every path and emits `start ok id=<tid>\n` atomically under `cli`/`sti`.
3. **Compatibility and impact**: Existing `spawn hello`, `kex_validation`, `kex_load`, `putstr_validation` and all 38 boot checks remain intact; `int 0x80` is untouched. `shell_command_names()` gains `start` (affecting `help` output and command Tab completion; `sp`/`st` prefixes keep `spawn`/`start` distinct). Both `atalanta-floppy.img` and `atalanta-root.img` bytes change, so both Golden hashes in `tools/golden-images.sha256` must be regenerated. The bootloader-to-kernel handoff (INV-07) is untouched.
4. **Rejected alternatives and why**: Reusing `g_capture_buf` (16 KiB) would cap executables at 16 KiB and couple the loader to shell redirection. Overloading `spawn` with file paths would conflate built-in kernel demo tasks (`busy`/`worker`) with disk executables and break `spawn: bad name` semantics. Keeping the verb `exec` would imply a POSIX `execve` replacement of Hermes, contradicting ADR-0036's Windows NT `CreateProcess` model. Retiring `int 0x80` in the same batch would churn ADR-0037's dual-path `putstr_validation` test.
5. **Verification method**: Add a failing `kex_disk_exec` boot-smoke check first (TDD red run) that executes `start /bin/hello.kex` (asserts `start ok id=` and `hello from ring 3`), `start /bin/args.kex alpha beta` (asserts `argc=3 argv: /bin/args.kex alpha beta`), `start /bin/missing.kex` (`start: file not found`), `start /bin` (`start: not a file`), `start /HELLO.TXT` (`start: invalid image`), a 17-argument line (`start: too many arguments`), and `start` (`start: missing path`), then confirms `ps` shows the exited processes reclaimed. Expected values derive from ADR-0038 and KEX v2 §4.4.

## Files Allowed to Change (whitelist)

- `kernel/kernel.mtm`
- `tools/build_os.py`, `tools/fat32_format.py`, `tools/golden-images.sha256`
- `docs/adr/0038-disk-kex-loading-and-hermes-exec.md`, `docs/adr/README.md`
- `docs/requirements.md`, `docs/traceability.md`, `docs/high-level-design.md`, `docs/testing.md`, `docs/plan/roadmap.md`, `docs/development-status.md`, `docs/development-log.md`
- `.ai/task-cards/TC-040-disk-kex-loading-and-hermes-exec.md`, `.ai/sessions/SESSION-*.md`, `.ai/handoff-practices.md`, `.ai/bug-log.md`
- Generated `.ai/task-cards/INDEX.md`, `.ai/sessions/INDEX.md`, `docs/context-map.md` via their generators

## Explicitly Forbidden

- Writing implementation code before ADR-0038 is `Accepted` and TC-040 is `Confirmed`.
- Modifying `boot/mbr.ttm`, `boot/loader.ttm`, `kernel/isr.ttm`, or the `int 0x80` transition gate.
- Hand-editing generated artifacts or Golden sha256 values.
- Introducing any non-stdlib Python dependency or third-party kernel runtime.

## Test Plan

- Add the failing `kex_disk_exec` boot-smoke case before implementing `cmd_start` (record red command and failure count).
- Implement disk KEX seeding, `vfs_read_file_alloc`, `argc`/`argv` stack setup and `cmd_start`.
- Run `python tools/build_os.py --update-golden` then `python tools/build_os.py --check-golden` (verify all checks pass and repeated builds are byte-identical).
- Run `python tools/build.py -c both --test` (verify 6/6 CTest document gates pass in Debug and Release).

## Acceptance

- [x] ADR-0038 accepted and TC-040 confirmed by the owner
- [x] Red and green test evidence recorded
- [x] `kex_disk_exec` and all prior boot smoke checks pass with `--check-golden`
- [x] Both Golden hashes and generated indexes regenerated and verified
- [x] Controlled documents synchronized and version-bumped

## Documents to Sync

- [x] `docs/requirements.md` (new P24 functional requirement) and `docs/traceability.md`
- [x] `docs/high-level-design.md` and `docs/testing.md`
- [x] `docs/plan/roadmap.md`, `docs/development-status.md` and `docs/development-log.md`

## Actual Changes / Deviations (fill in when done)

Owner approved on 2026-12-25: ADR-0038 is `Accepted`, TC-040 is `Confirmed`, command renamed `exec` to `start` (Windows-style asynchronous CreateProcess) and roadmap §24 aligned to the 256 KiB bound with `int 0x80` retained.

Implemented in the same batch: `tools/fat32_format.py` seeds `/bin/hello.kex`, `/bin/args.kex` and the 262145-byte `/bin/TOOLARGE.BIN` rejection fixture deterministically from cluster 12 (root gains the `/bin` directory entry); `tools/build_os.py` compiles both KEX fixtures at build time and adds Boot 22 `kex_disk_exec` (also updating the `ls / | wc` expectation to `6 6 48` because the root image gained `/bin`); `kernel/kernel.mtm` adds `vfs_read_file_alloc`, the `argc`/`argv` initial stack setup in `kex_load_process` (strings plus pointer table within the top 4 KiB user stack page, up to 16 argument words including `argv[0]`), `cmd_start` and the `start` command name; `tools/golden-images.sha256` carries the measured hashes `d6b6d2a8afec99d08d95d51a798c2477bf26ab13cfa7e3a3700f5f3ce8b88d00` (floppy) and `3bc5371202cefe1833af0813301e3a3c995db698b7340b7966a4e9a9991e0b5b` (root).

Deviation: the Test Plan names `python tools/build_os.py --update-golden`, but `tools/build_os.py` has no such flag (it only implements `--check-golden`); the measured hashes were written to `tools/golden-images.sha256` directly and verified with `python tools/build_os.py --check-golden`. Also, the new `/bin` directory changes the root listing used by the existing Boot 11 `stdin_consumers` check (`ls / | wc` now prints `6 6 48`), so that assertion and FR-21/spec text were updated in the same batch. TDD evidence: red `python tools/build_os.py` reported `38 passed, 1 failed` (`[FAIL] kex_disk_exec`, `Unknown command: start ...`); green `python tools/build_os.py --check-golden` reported `40 passed, 0 failed` (default `39 passed, 0 failed`) and `--build-only --check-golden` reported `3 passed, 0 failed`; `python tools/build.py -c both --test` reported 6 of 6 CTest gates passed in Debug and Release. Both hashes reproduced across repeated builds. Documents FR-34 (requirements/traceability), high-level-design §33, testing, roadmap §24, status and log are synchronized and version-bumped; generated indexes regenerated.
