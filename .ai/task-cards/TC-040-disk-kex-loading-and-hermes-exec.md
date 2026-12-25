---
card_id: TC-040
title: Load static KEX executables from FAT32 and run them via Hermes exec
level: L2
status: Draft
owner: funnyddq
created: 2026-12-25
related_adr: [ADR-0038]
related_inv: [INV-01, INV-02, INV-05, INV-07, INV-08]
---

# TC-040 Load static KEX executables from FAT32 and run them via Hermes exec

## Goal

After owner approval of ADR-0038 and confirmation of this card, seed static Matum/Tatum KEX binaries (`/bin/hello.kex`, `/bin/args.kex`) into `atalanta-root.img`, load KEX executables from FAT32 via a bounded heap-backed VFS reader, populate real `argc`/`argv` on the initial user stack, and run them from Hermes with `exec <path> [args...]`.

## Basis

- Specification: ADR-0036 (Windows-style process/thread model, static KEX v2 loader, `crt0` ABI, `syscall`/`sysret`) and [`docs/kex-executable-format.md`](../../docs/kex-executable-format.md) §4.4.
- Decision: ADR-0038 (`Proposed`, pending owner acceptance).
- Related invariants: INV-01, INV-02, INV-05, INV-07 and INV-08.

## Change Level and Rationale

L2 because `exec <path> [args...]` introduces a new user-visible Hermes command and error contract, extends the `crt0` initial stack population with real `argc`/`argv`, and adds `/bin/*.kex` fixtures to `atalanta-root.img`.

## Design Proposal (mandatory before coding)

1. **Change points and files**: `tools/build_os.py` compiles `hello.mtm` and `args.mtm` into static KEX v2 binaries, passes them to `tools/fat32_format.py`, and adds the `kex_disk_exec` boot-smoke check. `tools/fat32_format.py` seeds a deterministic `/bin` directory holding `/bin/hello.kex` and `/bin/args.kex`. `kernel/kernel.mtm` adds `vfs_read_file_alloc`, extends `kex_load_process` to write `argc`/`argv` strings and pointer tables onto the user stack top page, and adds `cmd_exec` to `shell_command_names()` and `shell_exec_body`. `tools/golden-images.sha256` is regenerated for both images. `docs/requirements.md`, `docs/traceability.md`, `docs/high-level-design.md`, `docs/testing.md`, `docs/plan/roadmap.md`, `docs/development-status.md`, `docs/development-log.md` and `docs/adr/0038-disk-kex-loading-and-hermes-exec.md` are synchronized, and generated indexes are regenerated.
2. **Approach**: Reuse `vfs_resolve_path`, `fat32_next_cluster`, `kmalloc`/`kfree`, `kex_validate`, `kex_load_process` and `thread_seed_user`. `vfs_read_file_alloc` validates that the target is a regular file with `0 < size <= 262144`, allocates a temporary heap buffer, reads the full cluster chain, and hands it to `kex_load_process`. `kex_load_process` copies up to 16 NUL-terminated argument strings into the top of the user stack page, aligns the pointer table to 16 bytes, and writes `[argc, argv[0..argc-1], 0, 0, auxv..., 0, 0]` below it, setting `g_proc_initial_rsp[pid]` to the aligned `argc` address. `cmd_exec` frees the temporary heap buffer on every path and emits `exec ok id=<tid>\n` atomically under `cli`/`sti`.
3. **Compatibility and impact**: Existing `spawn hello`, `kex_validation`, `kex_load`, `putstr_validation` and all 38 boot checks remain intact; `int 0x80` is untouched. `shell_command_names()` gains `exec` (affecting `help` output and command Tab completion; verify `shell_tab_complete` has no prefix collision with `exit` other than expected `ex` prefix). Both `atalanta-floppy.img` and `atalanta-root.img` bytes change, so both Golden hashes in `tools/golden-images.sha256` must be regenerated. The bootloader-to-kernel handoff (INV-07) is untouched.
4. **Rejected alternatives and why**: Reusing `g_capture_buf` (16 KiB) would cap executables at 16 KiB and couple the loader to shell redirection. Overloading `spawn` with file paths would conflate built-in kernel demo tasks (`busy`/`worker`) with disk executables and break `spawn: bad name` semantics. Retiring `int 0x80` in the same batch would churn ADR-0037's dual-path `putstr_validation` test.
5. **Verification method**: Add a failing `kex_disk_exec` boot-smoke check first (TDD red run) that executes `exec /bin/hello.kex` (asserts `exec ok id=` and `hello from ring 3`), `exec /bin/args.kex alpha beta` (asserts the program prints `argc` and both arguments via `sys_putstr`), `exec /bin/missing.kex` (`exec: file not found`), `exec /bin` (`exec: not a file`), `exec /HELLO.TXT` (`exec: invalid image`), and `exec` (`exec: missing path`), then confirms `ps` shows the exited processes reclaimed and `heap` still passes with zero leaked heap blocks. Expected values derive from ADR-0038 and KEX v2 §4.4.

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

- Add the failing `kex_disk_exec` boot-smoke case before implementing `cmd_exec` (record red command and failure count).
- Implement disk KEX seeding, `vfs_read_file_alloc`, `argc`/`argv` stack setup and `cmd_exec`.
- Run `python tools/build_os.py --update-golden` then `python tools/build_os.py --check-golden` (verify all checks pass and repeated builds are byte-identical).
- Run `python tools/build.py -c both --test` (verify 6/6 CTest document gates pass in Debug and Release).

## Acceptance

- [ ] ADR-0038 accepted and TC-040 confirmed by the owner
- [ ] Red and green test evidence recorded
- [ ] `kex_disk_exec` and all prior boot smoke checks pass with `--check-golden`
- [ ] Both Golden hashes and generated indexes regenerated and verified
- [ ] Controlled documents synchronized and version-bumped

## Documents to Sync

- [ ] `docs/requirements.md` (new P24 functional requirement) and `docs/traceability.md`
- [ ] `docs/high-level-design.md` and `docs/testing.md`
- [ ] `docs/plan/roadmap.md`, `docs/development-status.md` and `docs/development-log.md`

## Actual Changes / Deviations (fill in when done)

Pending owner acceptance of ADR-0038 and confirmation of TC-040. No implementation code has been written.
