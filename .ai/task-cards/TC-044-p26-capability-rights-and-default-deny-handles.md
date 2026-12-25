---
card_id: TC-044
title: Capability rights masks, default-deny handle inheritance and KEX capability manifest enforcement
level: L2
status: Done
owner: funnyddq
created: 2026-12-25
related_adr: [ADR-0041]
related_inv: [INV-01, INV-02, INV-03, INV-05, INV-07, INV-08]
---

# TC-044 Capability rights masks, default-deny handle inheritance and KEX capability manifest enforcement

## Goal

After owner approval of ADR-0041 and confirmation of this card, give every user process an explicit capability mask, install its handles default-deny, enforce the KEX v2 `KEX_DIR_CAPABILITY` manifest as a load-time restriction, and expose the effective mask to the operator and to the program itself.

## Basis

- Specification: ADR-0032 (North Star) step 4 "Capability + sandbox", ADR-0039 §2.3 (per-process handle table and the syscall error table) and [`docs/kex-executable-format.md`](../../docs/kex-executable-format.md) §3.3 (`KEX_DIR_CAPABILITY` and `KexCapability`).
- Decision: ADR-0041 (`Accepted`; owner accepted on 2026-12-25).
- Upstream plan item: [`docs/plan/roadmap.md`](../../docs/plan/roadmap.md) §27, task group P26.1.
- Related invariants: INV-01, INV-02, INV-03, INV-05, INV-07 and INV-08.

## Change Level and Rationale

L2 because the change adds a user-visible syscall (`getcaps`, number 10), a new built-in shell command (`caps`, 37 commands), a new `start` option (`--caps=<profile>`) with two new stable failure messages (`start: bad profile`, `start: bad option`, `start: not permitted`), a new kernel error code (`-1`), and a new on-disk contract (the KEX capability manifest) that changes what the loader accepts and what the loader refuses.

## Design Proposal (mandatory before coding)

1. **Change points and files**:
   - `kernel/kernel.mtm`: adds the four capability class constants, the `g_proc_caps[4]` per-process mask and the grant profile table; replaces `proc_handles_init` with `proc_handles_apply(pid, mask)` (console handles installed only under `CAP_CONSOLE`, file handles never inherited); adds `kex_caps_read` (manifest parse) and `kex_load_process` computes and stores the effective mask; adds the capability gate to the syscall path, syscall 10 `getcaps`, the `--caps=<profile>` parsing in `cmd_start` and the `caps` command.
   - `user/runtime.ttm`: adds the `sys_getcaps` wrapper (no change to the existing wrappers).
   - `tools/build_os.py`: adds the `kex_add_capability` manifest post-processor (directory entry, 24-byte payload, `dir_count`, recomputed `header_crc32`), the three manifest-bearing fixture sources, their seeding and the `kex_caps` boot smoke check.
   - `tools/fat32_format.py`: seeds the new `/bin/*.kex` fixtures next to the existing ones.
   - `tools/golden-images.sha256`: regenerated for both images.
   - `docs/kex-executable-format.md`: §3.3 gains the concrete Atalanta bit encoding of `requested_caps` and the manifest validation rules.
   - `docs/requirements.md` (new P26 functional requirement, numbered at implementation), `docs/traceability.md`, `docs/high-level-design.md`, `docs/testing.md`, `docs/plan/roadmap.md` §27, `docs/development-status.md`, `docs/development-log.md`, `docs/adr/0041-capability-rights-and-default-deny-handle-inheritance.md` and `docs/adr/README.md`: synchronized in the same batch.
   - Generated `.ai/task-cards/INDEX.md`, `.ai/sessions/INDEX.md` and `docs/context-map.md`: regenerated through their generators.
2. **Approach**: Reuse `kex_validate`, `kex_load_process`, `kex_read`, `vfs_read_file_alloc`, `proc_handles_init`'s slot layout and the existing syscall dispatcher. The effective mask is computed once at process creation as `profile_mask AND manifest.requested_caps` (ADR-0041 §2.3) and stored in `g_proc_caps[pid]` by `kex_load_process`, which also installs the handles conditionally; the callers stop calling `proc_handles_init` and instead pass the profile mask. The syscall path keeps its existing handle checks first (so the `iotest` fixture's codes stay valid) and adds one capability check per syscall class, returning `-1` (EPERM) when the class is missing. The manifest is parsed from the directory table before the image buffer is released; the build-side injector writes the directory entry and the payload into the free area after the directory table and recomputes the header CRC with `zlib.crc32`.
3. **Compatibility and impact**: The 43 existing build and boot checks stay green; `iotest.kex` keeps its 27 expectations because the `default` profile grants `CAP_FS_READ | CAP_CONSOLE` and handle-level denials keep their codes. The syscall table grows by one number (10 `getcaps`); unknown numbers still return `-38`. `shell_command_names()` gains `caps` (37 commands; the list holds 36 today), which changes `help` output and the ADR-0029 command-name Tab completion. `start` gains an optional `--caps=<profile>`; `start <path>` and `start -w <path>` keep their syntax and the `default` profile. `spawn hello` keeps working because the embedded image carries no manifest. Both `atalanta-floppy.img` and `atalanta-root.img` change (kernel and new fixtures), so both Golden hashes in `tools/golden-images.sha256` must be regenerated. The bootloader, the boot and handoff contract (INV-07) and the COM1 console output contract are untouched.
4. **Rejected alternatives and why**: A per-process "restricted" boolean cannot express "console but no file read" and would need a new branch per right; letting the manifest grant authority would let the image widen its own authority, the trust inversion ADR-0032 rejects; prompting the operator per launch reintroduces prompt fatigue and a TOCTOU window; encoding the capability set in the file name reintroduces name-based typing; enforcing the manifest in the shell instead of the kernel leaves the shell as the only security boundary; keeping the full class set for every process hides the issuer's grant.
5. **Verification method**: Add the failing `kex_caps` boot smoke check first (TDD red run) and then make it pass. The check launches `/bin/capcon.kex` (manifest `CAP_CONSOLE` only; expects `open` to return `-1`, prints `capcon: denied`, exit 0), `/bin/capfs.kex` (manifest `CAP_CONSOLE | CAP_FS_READ`; expects `getcaps` to return `0x5`, reads `/HELLO.TXT` and prints `capfs: read ok`, exit 0), `start --caps=console /bin/capfs.kex` (trust-root ceiling: the effective mask is `0x4`, the `open` is refused, prints `capfs: denied`) and `/bin/capnone.kex` (manifest empty; expects `getcaps` to return `0`, `putstr` to return `-1`, exit code 7 observed through `wait ok id=<tid> exit=7`). The expected values come from ADR-0041 §2.1/§2.3/§2.5 and from the KEX v2 §3.3 record layout.

## Files Allowed to Change (whitelist)

- `kernel/kernel.mtm`
- `user/runtime.ttm`
- `tools/build_os.py`, `tools/fat32_format.py`, `tools/golden-images.sha256`
- `docs/adr/0041-capability-rights-and-default-deny-handle-inheritance.md`, `docs/adr/README.md`
- `docs/kex-executable-format.md`, `docs/requirements.md`, `docs/traceability.md`, `docs/high-level-design.md`, `docs/testing.md`
- `docs/plan/roadmap.md`, `docs/development-status.md`, `docs/development-log.md`
- `.ai/task-cards/TC-044-p26-capability-rights-and-default-deny-handles.md`, `.ai/sessions/SESSION-*.md`, `.ai/handoff-practices.md`, `.ai/bug-log.md`
- Generated `.ai/task-cards/INDEX.md`, `.ai/sessions/INDEX.md`, `docs/context-map.md` via their generators

## Explicitly Forbidden

- Writing implementation code before ADR-0041 is `Accepted` and this card is `Confirmed`.
- Changing the ADR-0039 stable error table or any existing handle-level error code; the only new code is `-1`.
- Modifying `boot/mbr.ttm`, `boot/loader.ttm`, `kernel/isr.ttm` or the boot and handoff contract (INV-07).
- Hand-editing generated artifacts or the Golden sha256 values.
- Introducing any non-stdlib Python dependency or any third-party kernel runtime.
- Repurposing `KexCapability.reserved` or changing the KEX v2 record layout.

## Test Plan

- Add the failing `kex_caps` boot smoke case before implementing the capability layer (record the red command and the failure count).
- Implement the kernel capability layer, the runtime wrapper, the build-side manifest injector and the three fixtures.
- Run `python tools/build_os.py --check-golden` (all checks plus `golden_image`) and `python tools/build_os.py --build-only --check-golden` (3 checks) and confirm the hashes are stable across repeated builds.
- Run `python tools/build.py -c both --test` and confirm 6 of 6 CTest document gates pass in Debug and Release.
- Negative paths covered: undeclared class refused with `-1`; unknown profile (`start: bad profile`); unknown option (`start: bad option`); manifest exceeding `max_memory_bytes` refused with `start: not permitted`; a profile-narrowed launch that still tries to read a file.

## Acceptance

- [x] ADR-0041 accepted and TC-044 confirmed by the owner
- [x] Red phase observed and recorded
- [x] Green phase observed and recorded
- [x] Verification row from AGENTS.md §2.2 applied (kernel code: failing test first, module tests, boot smoke test)
- [x] Generated artifacts regenerated and checked
- [x] Controlled documents bumped once
- [x] Commit message carries a type prefix and an anchor (`feat(kernel): TC-044 P26 capability rights and default-deny handles`, committed after explicit owner authorization per AGENTS.md §9)
- [x] No new compiler warnings

## Documents to Sync

- [x] `docs/requirements.md` (new P26 functional requirement) and `docs/traceability.md`
- [x] `docs/kex-executable-format.md` §3.3 and `docs/high-level-design.md`
- [x] `docs/testing.md`, `docs/plan/roadmap.md` §27, `docs/development-status.md` and `docs/development-log.md`

## Actual Changes / Deviations (fill in when done)

Owner approved on 2026-12-25: ADR-0041 is `Accepted` and TC-044 is `Confirmed`. Implementation starts in the same batch with the `kex_caps` boot smoke case written first (red phase).

Implementation summary (handed over uncommitted from an interrupted session, completed and verified here):
- `kernel/kernel.mtm`: four capability classes (`CAP_FS_READ`/`CAP_FS_WRITE`/`CAP_CONSOLE`/`CAP_SPAWN`), `g_proc_caps[4]`, `cap_init` (Matum module globals are uninitialized `.data?` storage, so class constants and string tables are filled at boot), `cap_check`, `cap_profile_mask`, `proc_handles_apply` (console trio only with `CAP_CONSOLE`, no file handle inheritance), syscall gates returning `-1` (EPERM) while keeping ADR-0039 handle codes (`iotest` still passes), syscall 10 `getcaps`, `kex_validate` type-7 manifest acceptance (`size >= 24`, `REQUIRED` allowed for type 7), `kex_caps_read` and `kex_loadable_bytes` `max_memory_bytes` enforcement (return code 2 -> `start: not permitted`), `start` option parsing for `-w` and `--caps=<profile>` plus `caps` command (37 built-ins). Hermes process 0 holds `CAP_ALL`; `spawn hello` uses the `default` profile (`0x5`).
- `user/runtime.ttm`: `sys_getcaps` wrapper (syscall 10).
- `tools/build_os.py`: `kex_add_capability`/`inject_capability` stdlib post-processor (`struct` + `zlib.crc32`), four `/bin` fixtures (`capcon` `0x4`, `capfs` `0x5`, `capnone` `0x0`, `capmem` `0x5` with `max_memory_bytes=16`) and Boot 27 `kex_caps`.
- Deviations from the proposal (all within the card whitelist and ADR-0041):
  1. `tools/fat32_format.py` is unchanged: `format_fat32(kex_files)` already seeds arbitrary `/bin` payloads, so the new fixtures are passed through that existing parameter in `tools/build_os.py`.
  2. `start --caps=` (empty profile name) returns `start: bad profile` (`tlen >= 7` fix) alongside `start --caps=bogus`.
  3. Fixture assertions were tightened during handover review: `capfs` actually invokes `sys_open` in both profiles (verifying `-1` when `FS_READ` is absent and `getcaps == 0x5` plus a 22-byte `/HELLO.TXT` read when present, with a distinct `capfs: FAIL` on unexpected success); `capnone` also verifies `write(1, ...)` returns `-9` (console handles not installed); `kex_caps` asserts exact contiguous transcripts (using `\r\n` after `sys_putstr` lines, which go through `kputs`), `caps` full three-line output, `bad profile`, `bad option` and `missing path` cases. Precise markers avoid the cumulative `serial_out` early-return pitfall.
  4. Exposed and fixed a pre-existing `start -w` lost-wakeup race (recorded as BUG-012 in `.ai/bug-log.md`): `cmd_start` previously ran `cpu_sti()` between setting the child `RUNNABLE` and `kernel_wait_proc`'s `cpu_cli()`, allowing a fast-exiting child to be scheduled on the shell's stack and call `sched_wake(0, ...)` while thread 0 was still `RUNNABLE` (wake dropped, shell blocked forever). `cpu_cli()` now precedes `g_thread_state[tid] = 1` and interrupts stay masked until inside `kernel_wait_proc`.
- TDD red (measured): running the final `kex_caps` case against `HEAD:kernel/kernel.mtm` (with `sys_getcaps` present in `user/runtime.ttm` so fixtures link) in an isolated temp root -> `booted=True`, `kex_caps` `[FAIL]` (`capcon: FAIL`, `capfs: FAIL`, `--caps=console` treated as a file path -> `start: file not found`), targeted summary `1 passed, 1 failed` (script `tmp/run_tc044_red.py`, log `tmp/tc044_red_final.log`).
- Green (measured): `python tools/build_os.py --check-golden` run alone on the final code -> `45 passed, 0 failed` (`tmp/tc044_full_clean.log`); `python tools/build_os.py --build-only --check-golden` -> `3 passed, 0 failed` on two consecutive independent builds with byte-identical hashes (`e3ed6ddfeba32da552d11f5e889fbc5148a0be2eb36c4382092f9051c07adb90` floppy, `a63c580f1535f83fba9f0a86340c5605d3949ee2946df04e1320b4cd23cdfe25` root). `tools/golden-images.sha256` updated from measured `--build-only` hashes (no `--update-golden` flag exists).
- Environment note: runs executed concurrently with external host disk load (~130% disk busy from other processes) produced intermittent 8-second Bochs prompt timeouts (`serial=''`) on both HEAD and TC-044 kernels; the final `--check-golden` green run was executed alone with host disk busy at ~1–2%.
- Document versions bumped once via `python tests/doc_version.py --bump`: `requirements.md` 0.50 -> 0.51, `traceability.md` 0.50 -> 0.51, `kex-executable-format.md` 0.3 -> 0.4, `high-level-design.md` 0.40 -> 0.41, `testing.md` 0.40 -> 0.41, `plan/roadmap.md` 0.49 -> 0.50, `development-status.md` 0.60 -> 0.61, `development-log.md` 0.56 -> 0.57.
