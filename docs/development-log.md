---
title: Development Log
doc_id: LOG

version: 0.73
status: Accepted
owner: funnyddq
last_reviewed: 2026-12-28
category: overview
source_of_truth: true
---

# Development Log

> **Append-only.** Each batch adds an entry; old entries are never rewritten. Locate sections with `grep -n '^## '`; the current state is in [`development-status.md`](development-status.md).

## 2026-12-27 — Reject ADR-0031 cross-host byte-identity; keep per-platform determinism (Matum ADR-0040)

**Scope**: L0 documentation-only; no kernel/boot/tool/test/image changes. Follows Matum ADR-0040 (`Accepted`), which routes Linux `x64-freestanding` to ELF64/SysV (Tatum native `#` dialect, `-f elf64`) and rejects the POSIX-host MASM/COFF64 route Atalanta ADR-0031 had proposed.

- Marked [ADR-0031](adr/0031-cross-host-byte-identity-masm-tatum-win64.md) `Proposed` → `Rejected` (v0.2) with a rejection note: cross-host byte-identity is dropped, P29 is cancelled and the three-host CI matrix is removed.
- Kept deterministic-build requirement unchanged (INV-08 / NFR-01, same host + target + compiler version → byte-identical, Windows verified); NFR-04 stays `Deferred` ("cross-host byte-identity dropped; per-platform determinism covered by NFR-01").
- Updated the ADR-0043 §5 revisit trigger from "then accept ADR-0031" to "revisit only via a new ADR" (v0.4).
- Synced `docs/adr/README.md` (0.62), `docs/requirements.md` (0.55), `docs/traceability.md` (0.55), `docs/development-status.md` (0.70), `docs/plan/roadmap.md` (0.55), `docs/reference/toolchain-capabilities.md` (0.2), `docs/process/environment-reproducibility.md` (0.3), `docs/high-level-design.md` (0.45), `docs/security-privacy.md` (0.6) and regenerated `docs/context-map.md`.

**Verification**:

- `python tools/check_docs.py` OK (80 docs, 79 unique ids, 536 links, 1813 id refs, 44 requirements traced, 43 ADRs, 18 indexed).
- `python tools/doc_version.py --check` OK (12 changed documents, all bumped).
- `python tools/gen_context_map.py --check` ok.

## 2026-12-26 — Cross-developer environment portability: `env_config.py`, `doctor.py` and `.atalanta.local.example.json` (TC-049)

**Scope**: L1 host environment isolation modeled on sibling Matum (`tools/env_config.py`, `tools/doctor.py`, `.matum.local.example.json`); TC-049 (`Done`). Zero kernel/boot/image/Golden changes.

- Added `.atalanta.local.example.json` (tracked) and gitignored `.atalanta.local.json` and `/.tools/` in `.gitignore`.
- Added `tools/env_config.py` (Python 3 stdlib, `INV-05`) centralizing poison-var sanitization (`http_proxy`/`https_proxy`/`PYTHONPATH`/`PYTHONHOME` and case variants), duplicate-case env detection, and deterministic 6-level tool discovery (`cli` → `env:` → `.atalanta.local.json` → `PATH` → `.tools/bin` → sibling `../matum`/`../tatum` newest `mtime` / OS install paths).
- Added `tools/doctor.py` (`--json`, `--strict`) checking Python, local config, duplicate-case env hazards, Git `core.hooksPath`, CMake/Ninja (including VS `vswhere.exe`), `matumc`, `tatum`, `tatum-link`, and Bochs + BIOS/VGABIOS ROMs.
- Wired `env_config.py` into `tools/build_os.py` and `tools/verify.py`, synced `tools/README.md`, `docs/operations.md` (0.10 → 0.11), `docs/process/dev-test-playbook.md` (0.2 → 0.3), `docs/development-status.md` (0.67 → 0.68), `docs/development-log.md` (0.63 → 0.64) and generated indexes.

**Verification**:

- `python tools/doctor.py --strict`: 10 ok, 0 warnings, 0 failures; `python tools/doctor.py --json`: valid JSON (`"ok": true`).
- `python tools/build_os.py --build-only --check-golden`: 3/3 PASS, both Golden hashes unchanged.
- `python tools/verify.py --docs-only`: 7/7 document gates PASS.

## 2026-12-26 — Split `tools/build_os.py` into modular build/fixture/test units and parallelize fixture compilation (TC-048)

**Scope**: L1 P2 host-tooling modularization following TC-047; TC-048 (`Done`). Zero kernel/boot/image/Golden changes.

- Extracted all 22 Matum KEX fixture sources and CRC-32/IEEE directory injection helpers from `tools/build_os.py` into `tools/kex_fixtures.py` (596 lines).
- Extracted `boot_step_segments`, `run_boot29_userland_utils`, all 32 `_round_*` Bochs smoke functions and `BOOT_ROUNDS` into `tools/boot_tests.py` (1,045 lines), bound cleanly via `boot_tests.configure(...)` to avoid circular imports.
- Streamlined `tools/build_os.py` to 1,123 lines and parallelized independent KEX fixture (19 builds) and Matum kernel-unit (5 units) compilation via `ThreadPoolExecutor` while preserving deterministic anchor/link order (`INV-08`).
- Synced `tools/README.md`, `docs/development-status.md` (0.66 → 0.67), `docs/development-log.md` (0.62 → 0.63) and generated indexes.

**Verification**:

- `python tools/build_os.py --build-only --check-golden`: `3.30s` → **`2.70s`** (3/3 PASS, both Golden hashes unchanged).
- `python tools/verify.py --determinism`: 7 doc gates + CTest 6/6 + full 32-round parallel smoke 47/47 + 2x byte-identical SHA-256 all green.

## 2026-12-26 — Toolchain capabilities reference (docs/reference)

**Scope**: L0 documentation-only addition under direct owner instruction (`参照matum项目的toolchain-capabilities.md文档，根据本仓实际情况，也写一份`); record in [`SESSION-20261226-03`](../.ai/sessions/SESSION-20261226-03.md). No kernel/tool/test code or build inputs changed.

- Added `docs/reference/toolchain-capabilities.md` (`REF-TOOLCHAIN`, v0.1, `Accepted`, `source_of_truth: false`) inventorying the retained and closed toolchain paths, the default `matumc`/`tatum`/`tatum-link` chain and the unverified cross-host byte identity area (NFR-04), mirroring matum's `docs/reference/toolchain-capabilities.md`.
- Registered a new `reference` category in `docs/index.md` (§1.9, plus the §1.8 file-placement row) and taught `tests/check_docs.py` to treat `docs/reference/` as an index-registered controlled subdirectory alongside `process/` and `plan/`.
- Synced `docs/development-status.md` document counts to the measured `check_docs.py` output (0.65 → 0.66) and appended this `docs/development-log.md` entry (0.61 → 0.62).

**Verification**:

- `python tests/check_docs.py` OK (79 docs, 78 unique ids, 525 links, 1727 id refs, 44 requirements traced, 43 ADRs, 18 indexed); full pre-commit document gates green.
- No Golden image hashes changed.

## 2026-12-26 — Parallel Bochs smoke suite, tiered `tools/verify.py` and dev-test playbook (TC-047)

**Scope**: L1 build/test workflow optimization modeled on sibling Matum (`d93594e`, `90a5852`, `d083d5c`); TC-047 (`Done`). Zero kernel/boot/image/Golden changes.

- Upgraded `tools/build_os.py`: thread-safe `check()`, newest-`mtime` candidate selection in `find_exe()`, per-round isolated `round_<tag>_<port>/` subdirectories cleaned up immediately in `finally:`, on-demand `vga: extension=vbe` (`fb_console` and `--run-gui` only; other 31 nogui rounds exercise the ADR-0040 VGA 80x25 fallback), structured 32-round `BOOT_ROUNDS` registry with LPT `ThreadPoolExecutor` scheduling (`-j/--jobs N`), `--list`, `--only R1,R2`, `--fast` and per-round/total timings.
- Added `tools/verify.py` (Python 3 stdlib, cross-platform) providing unified tiered verification: `--docs-only` (T0), `--only` (T1), `--fast` (T2), full close-out (T3) and `--determinism` (T4).
- Added `docs/process/dev-test-playbook.md` (`DEV-TEST-PLAYBOOK`), registered it in `docs/index.md` (0.7 → 0.8), and synced `docs/operations.md` (0.9 → 0.10), `docs/testing.md` (0.43 → 0.44), `tools/README.md`, `docs/development-status.md` (0.64 → 0.65) and `docs/development-log.md` (0.60 → 0.61).

**Verification**:

- Serial baseline (before TC-047): `build_os.py --check-golden` = `221.95s` (47/47 PASS); full flow with `build.py -c both --test` = `227.68s`.
- Optimized (after TC-047): `build_os.py --check-golden` (`jobs=6`) = `37.37s` (**47 passed, 0 failed**, **5.94x speedup**); `build_os.py --only fb_console --check-golden` = `10.81s` (4/4 PASS); `verify.py --docs-only`, `verify.py --fast`, `verify.py --determinism` and `build.py -c both --test` all green; both Golden image hashes unchanged.

## 2026-12-25 — P26 capability rights, default-deny handles and KEX capability manifests (TC-044 / ADR-0041)

**Scope**: ADR-0041 (`Accepted`, drafted and accepted by owner in `SESSION-20261225-12`); TC-044 (`Done`) implemented and verified. See `SESSION-20261225-13` for the full record.

- Added per-process capability masks (`g_proc_caps[4]`) with `CAP_FS_READ` (`0x1`), `CAP_FS_WRITE` (`0x2`), `CAP_CONSOLE` (`0x4`) and `CAP_SPAWN` (`0x8`); effective mask = issuer grant profile (`default` `0x5`, `console` `0x4`, `none` `0x0`) intersected with the KEX manifest `requested_caps` (manifests only narrow, never widen). Hermes pid 0 holds `CAP_ALL`.
- Default-deny handle installation (`proc_handles_apply`) installs console handles `0/1/2` only under `CAP_CONSOLE` and never inherits file handles. Syscall gates return the single new code `-1` (`EPERM`) for missing classes while preserving every ADR-0039 handle-level code (`iotest` still passes all 27 cases). `open` checks `CAP_FS_READ` before resolving the path.
- KEX loader accepts `KEX_DIR_CAPABILITY` (type 7, `size >= 24`, `REQUIRED` flag allowed for type 7), intersects `requested_caps` and enforces non-zero `max_memory_bytes` against total `LOAD`+`STACK` `mem_size`, refusing violations with `start: not permitted` before any process runs.
- Added syscall 10 `getcaps` and `user/runtime.ttm` `sys_getcaps`; added Hermes `caps` (37 built-in commands, prints the three grant profiles and class names) and `start [--caps=<profile>] [-w] <path>` with stable `start: bad profile`, `start: bad option` and `start: missing path` failures.
- Added stdlib-only manifest post-processor `kex_add_capability` (CRC-32/IEEE via `zlib.crc32`) and four manifest-bearing `/bin` fixtures (`capcon.kex`, `capfs.kex`, `capnone.kex`, `capmem.kex`) seeded through the existing `fat32_format.format_fat32(kex_files)` parameter (`fat32_format.py` itself unchanged).
- Fixed BUG-012, a pre-existing `start -w` lost-wakeup race exposed by fast-exiting capability-denied children: `cmd_start` kept interrupts enabled (`cpu_sti()`) between marking the child `RUNNABLE` and entering `kernel_wait_proc`, so a child running on a PIT tick could exit and call `sched_wake(0, ...)` while thread 0 was still `RUNNABLE`. Interrupts are now masked (`cpu_cli()`) before activating the child and stay masked until `kernel_wait_proc` marks thread 0 `BLOCKED`.

**Verification**:

- TDD red: final `kex_caps` case run against isolated `HEAD:kernel/kernel.mtm` -> `booted=True`, `kex_caps` failed (`capcon: FAIL`, `capfs: FAIL`, `start: file not found` for `--caps=console`), targeted summary `1 passed, 1 failed` (`tmp/tc044_red_final.log`).
- Green: `python tools/build_os.py --check-golden` -> `45 passed, 0 failed` (27 boot rounds + build + persist + golden_image; `tmp/tc044_full_clean.log`). Both golden hashes regenerated from measured `--build-only` output (`e3ed6ddfeba32da552d11f5e889fbc5148a0be2eb36c4382092f9051c07adb90` floppy, `a63c580f1535f83fba9f0a86340c5605d3949ee2946df04e1320b4cd23cdfe25` root); `--build-only --check-golden` passed `3 passed, 0 failed` on two consecutive builds with identical hashes.
- `python tools/build.py -c both --test` and all pre-commit document gates green.
- Commit: made as one batch commit after explicit owner authorization in the follow-up turn (AGENTS.md §9).

**Open items**: see [`development-status.md`](./development-status.md).

## 2026-12-25 — VBE 1024x768x32 linear framebuffer console and full-screen Hermes TUI (TC-043 / ADR-0040)

**Scope**: ADR-0040 (`Accepted`, Red-zone `INV-07` `boot-info` extension approved by owner); TC-043 (`Done`) implemented.

- Extended `boot/loader.ttm` (16-bit real mode) to probe VBE modes (`AX=0x4F00`/`0x4F01`/`0x4F02`) for `1024x768x32bpp` direct-color linear framebuffer and write a backward-compatible 32-byte `BootFbInfo` block at `0x5700` (`magic = 0x46425631` `"FBV1"`, falling back to `magic = 0` legacy 80x25 VGA text mode when absent). Enabled `vga: extension=vbe` in `tools/build_os.py` Bochs configs.
- Added `kernel/font.ttm` (table-driven 8x16 printable ASCII bitmap font, 95 glyphs, assembled into `font.obj` and linked into `kernel.exe`).
- Upgraded `kernel/console.mtm` with a 128x48 TrueColor cell-cached framebuffer driver, 64-bit dual-pixel rectangle fill, Anthropic-inspired warm dark RGB theme (`#191815` canvas, `#22201C` elevated bars, `#D97757` terracotta accent, `#7AA2F7` paths, `#8AB878` ok, `#E0AF68` warnings/vars, `#E06C75` errors), and four-region full-screen TUI (fixed header bar, 42-row scrollable viewport with welcome card, fixed bottom input box, fixed footer bar), preserving the legacy `0xB8000` fallback and plain-text COM1 isolation.
- Added `fb_boot_init()` in `kernel/kernel.mtm` mapping the LFB supervisor-only (`NX`) at virtual `0x30000000` (`PD[384..387]`, avoiding the `0x20000000` kernel heap/VMM test window), wired Hermes live input-bar/header updates and semantic colors, and added the `fbinfo` command.

**Verification**:

- TDD red: `python tools/build_os.py` → `42 passed, 1 failed` (`fb_console`: `Unknown command: fbinfo`).
- Green: `python tools/build_os.py` (with `fb_console` checking `FB 1024x768x32`, `cols=128 rows=48`, `virt=0x30000000`, `tui=ok`, `clear`, `echo fb_clear_ok`) → all 43 build/boot checks passed; `tools/golden-images.sha256` updated for `atalanta-floppy.img` (`c8806ef16d9d7434533cfb1fb28f601f2de8d10ad60f52816dcd2cccc2b8de85`, root `663cecd2b823cdd54256a56b0a53307963435f379c6200d112a360d529e1149f` unchanged); `python tools/build_os.py --build-only --check-golden` → `3 passed, 0 failed`.
- `python tools/build.py -c both --test` and all document gates green.

**Open items**: see [`development-status.md`](development-status.md).

## 2026-12-25 — P25 Blocking scheduler, exit status and handle I/O (TC-042 / ADR-0039)

**Scope**: ADR-0039 advanced to `Accepted`; TC-042 (`Done`) implemented.

- Replaced `g_thread_used` with the three-state kernel `g_thread_state[8]` (`FREE` / `RUNNABLE` / `BLOCKED`), a 64-bit `g_ticks` counter and per-thread wait metadata (`g_thread_wait_kind`, `g_thread_wait_arg`, `g_thread_wait_result`, `g_thread_wake_pending`, `g_thread_syscall_block`).
- Added scheduler helpers `sched_pick_next`, `sched_activate` and `sched_wake` (accepting waiter `tid >= 0` so the shell thread 0 can be waited on); `timer_irq_handler` increments `g_ticks`, wakes expired sleepers and falls back to the current frame when no thread is RUNNABLE.
- Implemented ring-3 blocking (`ring3_block`, `ring3_yield`, `kernel_wait_proc`): save the syscall frame and switch when another thread is runnable, otherwise park in `sti`/`hlt`/`cli` until woken.
- Recorded `exit(status)` in `g_proc_exit_code[proc]` with a single registered waiter; `kill` wakes a waiter with exit code 255. `wait(tid)` returns `-3`, `-22` or `-16` on its documented errors.
- Added the 8-slot per-process handle table (0/1/2 console handles, 3..7 read-only FAT32 file handles; `open` rejects non-zero flags and files above 262144 bytes; `read`/`write` capped at 4096 bytes per call) and user-buffer validation via `user_page_perm`, `user_range_ok`, `user_copy_out`.
- System call table is now 0 `putstr`, 1 `exit`, 2 `open`, 3 `read`, 4 `write`, 5 `close`, 6 `wait`, 7 `getpid`, 8 `yield`, 9 `sleep`; unknown numbers return `-38`. Retired the `int 0x80` entry (`idt_set_gate_user`, `isr_syscall_stub`, `syscall_putstr`, `syscall_exit`).
- Added `user/runtime.ttm` (Tatum Win64), a Matum compilation/link step in `tools/build_os.py` and three new kernel fixtures: `fileio.kex`, `iotest.kex` and `sleep.kex`.
- Hermes `start [-w] <path> [args...]` consumes `-w`, waits for the child and prints `wait ok id=<tid> exit=<code>`.

**Verification**:

- `python tools/build_os.py --check-golden` → `43 passed, 0 failed`.
- `python tools/build_os.py --build-only --check-golden` twice → each `3 passed, 0 failed`, identical hashes (floppy `554232440f7c5f8c9673a766aeaf582112f6d737f588cebec5014405bdc23fa5`, root `663cecd2b823cdd54256a56b0a53307963435f379c6200d112a360d529e1149f`).
- `python tools/build.py -c both --test` → 6/6 Debug and 6/6 Release.
- Document gates (`check_docs --selftest`, `gen_test_docs --check`, `doc_version --check`, `gen_ai_index --check`, `gen_context_map --check`, `check_context_budget` and `--boot`) green.

**Open items**: see [`development-status.md`](development-status.md).

## 2026-12-18 — P1 Foundation (TC-001 / ADR-0001)

**Scope**: bootstrap the repository.

- Created the root governance files (`AGENTS.md`, `README.md`, contribution/security/support/community files, license, editor and formatting configuration) and the CI matrix.
- Created the C11 project: `atalanta_core` static library, `atalanta` executable, strict warnings and a CTest entry point.
- Created the controlled documentation framework: charter, glossary, requirements, technology selection, high-level design, traceability, security, operations, testing, coding style, roles, status, log, process documents, ADR-0001 and plans.
- Created the collaboration runtime: task card TC-001, session handoff, bug ledger and handoff practice index; the two indexes are generated.
- Created the gates: document framework with self-test, version lock, test-case documentation sync, `.ai` index sync, context budgets, context map sync and source formatting; all registered in CTest and in the pre-commit hook.

**TDD evidence**: the unit tests were authored before the implementations; with stub functions they failed their assertions, then passed after the implementations were filled in. Exact counts are in `.ai/sessions/SESSION-20261218-01.md`.

**Verification**: Debug and Release CTest runs green; document gates green; generated artifacts regenerate with no diff.

**Open items**: the placeholder `greet` command must be replaced in P2; sanitizer, fuzz and Golden infrastructure are deferred to P3.

## 2026-12-18 — Scaffold completion and verification

**Scope**: finish the P1 scaffold so the build, tests and every gate pass.

- Fixed the unit-test include name (`tests/unit/test.h`) so Debug and Release builds succeed.
- Corrected `test_core` expectations: `"Hello, Ada."` is 11 characters and needs 12 bytes including the NUL, so capacity 11 is rejected and capacity 12 returns 11.
- Replaced the session-handoff template example id with the non-matching placeholder `SESSION-<YYYYMMDD>-<NN>` so `check_docs.py` no longer treats it as an undefined reference.
- Added `.ai/inbox/.gitkeep`, synced `.ai/handoff-practices.md` and wrote `SESSION-20261218-02.md`.
- Verified Debug and Release CTest 9/9 and all document gates; regenerated the `.ai` indexes.

**Verification**: Debug and Release CTest both report 9/9 passed; `test_core` 7 checks and `test_opts` 21 checks with 0 failures; `check_docs.py`, `gen_test_docs.py --check`, `gen_ai_index.py --check`, `check_context_budget.py`, `gen_context_map.py --check` and `format.py --check` pass.

**Open items**: Git repository initialization and the initial commit await owner authorization; `doc_version.py --check` skips until then.

## 2026-12-18 — Re-target to the Matum+Tatum kernel (docs only)

**Scope**: re-target Atalanta from the former C11 CLI scaffold to a Matum+Tatum x86 kernel, updating documents only (B scheme) per the owner's decision. No new Session/TC cards added; no Git repository created.

- Rewrote charter, requirements, high-level design, technology selection, glossary, roadmap, operations, testing, traceability, security-privacy and coding style to the kernel target.
- Updated the root and process documents (README, SECURITY, SUPPORT, index, AGENTS, process/*) to remove C11/CLI/greet content.
- Updated the existing card TC-001 and sessions SESSION-01/02 to reflect the kernel target; the temporary C11 scaffold is now superseded.
- Kept the append-only entries above intact; C11 scaffold removal, Git initialization and new task cards remain deferred pending owner approval.

**Verification**: documentation gates re-run; generated indexes regenerated.

## 2026-12-18 — P2 first bootable kernel (TC-002 / ADR-0002)

**Scope**: implement the first bootable kernel per ADR-0002.

- Accepted ADR-0002, which fixes the boot image format, the long-mode handoff, the Tatum-assembly bootloader and the Bochs verification harness.
- Migrated the x64 boot chain and kernel from the sibling Matum repository and converted the assembly to the Tatum `lang` frontend (`boot/mbr.ttm`, `boot/loader.ttm`, `kernel/isr.ttm`).
- Implemented the kernel (`kernel/kernel.mtm`): VGA/COM1 console, PIC+IDT with `#UD`/`#PF` dispatch, bitmap PMM, 4-level VMM, PS/2 + serial input and a shell CLI.
- Built the deterministic pipeline in `tools/build_os.py`: `mbr.bin` + `loader.bin` + PE64 kernel → 10 MiB flat image, with the Bochs boot smoke test.
- Removed the superseded C11 scaffold and its unit tests; CTest now registers 6 document gates.

**Verification**: `python tools/build_os.py` reports 8 passed / 0 failed (build + long-mode banner, shell CLI, PMM stats, `#UD`, `#PF`, PMM self-test, VMM self-test).

**Open items**: NFR-04 (three-OS CI matrix) is not yet implemented; P3 hardening is next.

## 2026-12-18 — P2 tracking reconciliation (SESSION-20261218-03)

**Scope**: reconcile the tracking documents with the already-committed P2 boot kernel.

- Recorded the P2 boot work as TC-002 and this session as SESSION-20261218-03 (FR-07).
- Rewrote `development-status.md` (P2 complete, 2 ADRs, kernel FRs implemented), marked P2 complete in the roadmap, and fixed the stale C11-scaffold and "kernel not implemented" notes in `.ai/bug-log.md`.
- Regenerated the `.ai` indexes and the context map.

**Verification**: document gates re-run and the `.ai` indexes regenerate with no diff.

## 2026-12-18 — Windows host CI build (TC-003 / ADR-0003)

**Scope**: land an honest, reachable CI subset for the deterministic build (NFR-04 phase 1).

- Accepted ADR-0003: re-scoped INV-08 from three-host byte-identity to byte-identity across repeated builds, deferred the cross-host goal to NFR-04, and kept the Linux/macOS host support for later.
- Added `--out DIR` and a sha256 image report to `tools/build_os.py`; every build now packs the image once and prints its hash.
- Added a `build-image` job to the CI on `windows-latest`: clone sibling `matum`/`tatum`, build the toolchain, build the image twice, and assert the two images are byte-identical.
- Updated charter, requirements, traceability, roadmap, status, operations, high-level design and security-privacy to the Windows-first host scope.

**Verification**: two local `--build-only --out` runs produced the same sha256 (`57ce543e…`); document gates re-run; `.ai` index and context map regenerated.

## 2026-12-18 — ADR-0003 drift reconciliation

**Scope**: close the documentation drifts left behind by the Windows-host batch.

- `AGENTS.md` §3 INV-08 quick reference still said "byte-identical image on Windows / Linux / macOS"; updated to the ADR-0003 wording.
- `docs/charter.md` §2 "What we do" status column still showed the boot chain / kernel / console / deterministic-image rows as `Not started`; marked them `Implemented`, and the first row now reads "Windows host (Linux/macOS deferred)".
- `.ai/bug-log.md` NFR-04 limitation still said "in progress"; updated to "deferred, Windows host done".

**Verification**: `doc_version.py --check` (2 documents bumped), `check_docs.py` and `check_context_budget.py` all pass.

## 2026-12-18 — P3 boot-time panic protocol (TC-004 / ADR-0004)

**Scope**: implement the stable boot-time panic report protocol per ADR-0004.

- Rewrote `kernel/kernel.mtm` `isr_dispatch` to emit the ADR-0004 protocol: a `PANIC code=<vec> desc=<name>` first line with a table-driven vector→description map (`g_panic_desc`/`panic_desc_init`, INV-03), the full 15-GPR dump, `vec`/`err`/`rip`/`cs`/`rflags`, and `cr2` for `#PF`.
- Updated the Boot 2/3 smoke assertions in `tools/build_os.py` to the new fields (`code=6 desc=#UD`, `code=14 desc=#PF cr2=0xDEADBEEF`) and moved Boot 2's read marker to `desc=#UD` so the whole protocol line is captured.
- Enlarged the MBR kernel load window 64→128 sectors (32 KiB→64 KiB) in `boot/mbr.ttm` because the PE64 kernel outgrew 32 KiB, and bumped ADR-0002 to 0.2 to match the boot contract.
- Documented the protocol in `testing.md` (panic contract tests) and `high-level-design.md` (kernel contract).

**Verification**: `python tools/build_os.py` reports 8 passed / 0 failed, with Boot 2/3 asserting the new panic fields.

## 2026-12-18 — P3 documentation site (TC-005 / ADR-0005)

**Scope**: add a VitePress documentation site as an optional derived view of `docs/**`, plus a compile/Bochs/boot getting-started guide.

- Accepted ADR-0005 (L3): VitePress renders `docs/**` as a derived view, build-isolated from the kernel build and the Python gates; INV-05 and non-goal #4 are narrowed to admit the Node.js documentation-site tool as the sole exception.
- Created `package.json` (`docs:dev` / `docs:build` / `docs:preview`) and `docs/.vitepress/config.mjs` (nav + sidebar over the baseline, design, quality, ADR, plan/process and status documents).
- Added `docs/getting-started.md`: prerequisites, the `tools/build_os.py` build commands, the boot smoke test, an interactive Bochs `bochsrc` (geometry `cylinders=20, heads=16, spt=63`) and troubleshooting pointers to `operations.md`.
- Registered the guide in `docs/index.md` §1.1 and the site directory in §1.8; marked the P3 "Documentation site" item done in `roadmap.md`; narrowed INV-05 and non-goal #4 in `charter.md` and added the generator row to `technology-selection.md`.
- Ignored `node_modules/`, `docs/.vitepress/dist/` and `docs/.vitepress/cache/` in `.gitignore`.

**Verification**: `npm run docs:build` completes; the document gates stay green.

## 2026-12-18 — P4 filesystem: floppy boot + full-disk FAT32 root (TC-006 / ADR-0006)

**Scope**: implement the floppy-boot + full-disk FAT32 root layout per ADR-0006.

- Accepted ADR-0006 (L2): boot a raw 1.44 MiB floppy and mount a separate full-disk FAT32 data disk (superfloppy, no MBR) at `/`; ATA PIO block driver, read-only FAT32 driver and a single-mount VFS; the INV-07 handoff is unchanged.
- Rewrote `boot/mbr.ttm` from LBA extended reads (`AH=0x42`) to floppy CHS reads (`int 0x13 AH=0x02`, one sector per call, C=80/H=2/S=18), including the `ES:BX` destination-buffer fix that the BIOS read API requires.
- Added the ATA PIO LBA28 polled block driver, the read-only FAT32 parser (little-endian BPB/FAT/cluster walk) and the single-mount VFS to `kernel/kernel.mtm` (Matum has no cross-file import, so all storage layers live in the one kernel file); added `ls` and `cat` shell commands and the `Mounted read-only FAT32 volume at /` message.
- Added `tools/fat32_format.py`, a deterministic Python-stdlib 64 MiB FAT32 formatter (fixed geometry and a pre-seeded `HELLO.TXT`), and extended `tools/build_os.py` to pack two images (`atalanta.img` floppy + `root.img` FAT32), boot Bochs with `floppya` + `ata0-master` (`boot: floppy`) and run a per-boot `root.img` copy to avoid the Bochs image-lock panic.

**Verification**: `python tools/build_os.py` reports 11 passed / 0 failed — the existing 8 checks plus `fat32_mount` (volume mounted at `/`), `fat32_list` (`ls` lists `HELLO.TXT`) and `fat32_cat` (`cat /HELLO.TXT` returns `Hello Atalanta FAT32!` and a missing file returns `cat: file not found`).

## 2026-12-18 — P4 shell output redirection + minimal FAT32 write (TC-008 / ADR-0008)

**Scope**: add `echo <text> > /NAME` — stdout capture plus the smallest FAT32 write path.

- Accepted ADR-0008 (L2): capture a command's stdout into a 4096-byte buffer and create a single-cluster file on the FAT32 volume; overwrite/delete/LFN/subdirectories/multi-cluster/append/`|` stay deferred.
- Added the `outw` port primitive to `kernel/isr.ttm` and `ata_write_sector` (ATA `WRITE SECTORS` `0x30`, LBA28, 16-bit data) to `kernel/kernel.mtm`.
- Added the FAT32 minimal create path in `kernel/kernel.mtm`: `fat32_alloc_cluster`, `fat32_write_fat_entry` (both FAT copies, top-4 entry bits preserved), `fat32_find_free_dir_entry`, `fat32_write_dir_entry` and `fat32_create_file` (single cluster, 8.3 entry, attr `0x20`).
- Made `kputc` capture-aware (`g_capture`/`g_capture_buf`/`g_capture_len`) and cleared capture at the top of `isr_dispatch`; split `shell_exec` into `shell_exec_body` plus `>` redirection parsing.
- Extended `tools/build_os.py` with the write steps (`echo hello-write > /WRITE.TXT`, `ls /`, `cat /WRITE.TXT`, `echo again > /WRITE.TXT`) and a `fat32_write` check.
- Updated `requirements.md` (FR-10), `traceability.md`, `high-level-design.md` §1/§6/§10, `glossary.md`, `roadmap.md` and `testing.md`.

**Verification**: `python tools/build_os.py` reports 12 passed / 0 failed — the existing 11 checks plus `fat32_write` (`write ok`, `WRITE.TXT` listed, `cat` returns `hello-write`, and a second redirect returns `write: file exists`); the document gates re-run.


## 2026-12-18 — P3 Golden image comparison (TC-007 / ADR-0007)

**Scope**: add a checked-in sha256 manifest plus a `--check-golden` gate per ADR-0007.

- Accepted ADR-0007 (L2): the Golden policy is a checked-in sha256 manifest (`tools/golden-images.sha256`), not full image blobs; `build_os.py --check-golden` asserts the freshly built images against the manifest; the CI `build-image` job checks the manifest on pass 1 and byte-compares both images across two passes.
- Added `check_golden()` to `tools/build_os.py`: parses the manifest and fails on a missing manifest, an unknown image name, a missing image or a hash mismatch; wired `--check-golden` and a `golden_image` check.
- Fixed the `--build-only` / no-Bochs branches to return the failure count as the exit code so a golden failure is visible to the caller.
- Wrote `tools/golden-images.sha256` with the measured sha256 of both images; updated the CI `build-image` job to check the manifest on pass 1 and byte-compare `atalanta-floppy.img` + `atalanta-root.img` across the two passes (removing the stale `atalanta.img` reference).

**Verification**: TDD red phase — an intentionally wrong root hash reported `[FAIL] golden_image` and exited 1; green phase — the measured hashes report `[PASS] golden_image` and `build_os: 2 passed, 0 failed` with exit 0; the three failure paths (missing manifest / unknown image / mismatch) each fail and the green path passes. Full smoke remains 12 passed / 0 failed; document gates re-run.

## 2026-12-19 — P3 kernel runtime guards (TC-009 / ADR-0009)

**Scope**: add the `guard(cond, desc)` primitive, three guarded invariants and the `santest`/`sanity_guard` test hook per ADR-0009.

- Added `guard(cond, desc)` in `kernel/kernel.mtm`: when `cond == 0` it prints `PANIC code=144 desc=<desc>` (stable code `0x90`) and halts via `cpu_halt_loop`, reusing the existing console helpers (INV-05/INV-06).
- Guarded three invariants without changing existing truncation behavior: `g_cmd_len < 128` before appending a shell command byte, `f < g_pmm_total_frames` after the wrap in `pmm_alloc_page`, and `ent_off + 32 <= 512` in `fat32_find_free_dir_entry`.
- Added the `santest` shell command (`guard(0, "santest")`) and listed it in `help`.
- Extended `tools/build_os.py` with Boot 7 (`santest`) and the `sanity_guard` check asserting `PANIC code=144 desc=santest`; the existing 12 checks run first unchanged.
- Regenerated `tools/golden-images.sha256`: `atalanta-floppy.img` `310d31d8…` → `6a972e26…`; `atalanta-root.img` unchanged.
- Updated `docs/testing.md`, `docs/high-level-design.md` (contract + §11), `docs/glossary.md` (Guard), `docs/plan/roadmap.md` (P3 sanitizer equivalents Done), `docs/development-status.md` and `.ai` records.

**Verification**: TDD red phase — with the `sanity_guard` expectation seeded to `desc=santest_red`, `python tools/build_os.py` reported `build_os: 12 passed, 1 failed` (`[FAIL] sanity_guard`) while COM1 showed `PANIC code=144 desc=santest`; green phase — corrected expectation, `python tools/build_os.py --check-golden` reported `14 passed, 0 failed` (`build_image`, `golden_image`, 12 boot checks including `sanity_guard`), exit 0; the floppy hash was identical across two builds. Document gates re-run.

## 2026-12-19 — P5 planning: FAT32 overwrite + interactive debugger (ADR-0010, ADR-0011 / TC-010, TC-011)

**Scope**: plan phase P5 before any code: two ADRs (Proposed) and two task cards (Draft); no implementation is authorized until each ADR is Accepted and its card Confirmed.

- Proposed ADR-0010 (L2, TC-010): `>` overwrites an existing single-cluster 8.3 file in place (same cluster, zero-padded tail, directory-entry size updated); `fat32_write_file` returns result codes mapped to `write ok`, `write: file too large`, `write: not a file`, `write: no space` (`write: file exists` retired); a deterministic two-cluster `BIG.TXT` fixture in `tools/fat32_format.py` covers multi-cluster read and overwrite rejection.
- Proposed ADR-0011 (L2, TC-011): COM1 interactive debugger monitor entered by `#BP`/`#DB` and the shell `dbg` command (`trigger_int3`): `DEBUG stop=<entry|bp|step> rip=0x<hex>` + `dbg> ` contract, commands `regs`/`x`/`w`/`bp`/`bc`/`bl`/`si`/`c`/`help`/`halt`, 0xCC software breakpoints in a fixed 8-entry table, TF single-step, and a 16 MiB identity-mapped memory window; the panic path and the 12 existing boot checks stay unchanged.
- Added FR-11 and FR-12 (`Not started`) with traceability rows, the P5 phase to `roadmap.md`, glossary terms (`Overwrite`, `Multi-cluster file`, `Debugger monitor`, `Debugger stop`, `Breakpoint`, `Single-step`), `RISK-08`, and regenerated the `.ai` indexes and `context-map.md`.

**Verification**: planning batch (documentation only; no kernel, tool or test change): `check_docs.py --selftest`, `gen_test_docs.py --check`, `doc_version.py --check`, `gen_ai_index.py --check`, `check_context_budget.py`, `gen_context_map.py --check` all green; build and boot smoke test not re-run (no code or test changed).

## 2026-12-19 — P5.1 FAT32 in-place overwrite (TC-010 / ADR-0010)

**Scope**: accept ADR-0010 / ADR-0011 and confirm TC-010 / TC-011; implement P5.1 (in-place single-cluster overwrite through `>` redirection) with the two-cluster `BIG.TXT` fixture.

- Accepted ADR-0010 and ADR-0011; confirmed TC-010 and TC-011 (P5.2 implementation still pending).
- `kernel/kernel.mtm`: `fat32_find` records the matched directory entry (`g_fat32_found`, `g_fat32_found_lba`, `g_fat32_found_off`, `g_fat32_found_attr`); replaced `fat32_create_file` with `fat32_create_new` (create-only helper) and `fat32_write_file` (create-or-overwrite dispatch returning `0` created / `1` overwritten / `2` too large / `3` not a file / `4` no space); overwrite rewrites the existing cluster zero-padded and updates only the directory-entry size field (no FAT write); the shell maps result codes to `write ok`, `write: file too large`, `write: not a file`, `write: no space` (`write: file exists` retired).
- `tools/fat32_format.py`: seeded deterministic two-cluster `BIG.TXT` (clusters 4 -> 5, 5000 bytes, `BIGSTART:` ... `:BIGEND`), updated the FSInfo free count / next-free hint and the root entries.
- `tools/build_os.py`: Boot 6 now covers `cat /BIG.TXT` (multi-cluster read), create + two overwrites of `/WRITE.TXT` (shorter then longer, entry listed once), overwrite of `/HELLO.TXT`, rejected overwrite of `/BIG.TXT` with bytes verified unchanged, and a `fat32_overwrite` check; `fat32_list` / `fat32_cat` / `fat32_write` updated accordingly.
- `tools/golden-images.sha256`: regenerated both hashes — floppy `6a972e26…` -> `d53206f1…` (kernel write path), root `dca29755…` -> `9c99c1af…` (`BIG.TXT` fixture).
- Synced `requirements.md` (FR-11 Implemented), `traceability.md`, `high-level-design.md` §1/§6/§12, `glossary.md`, `testing.md` §3, `roadmap.md` (P5.1 done), `development-status.md`, `.ai` card/index and handoff.

**Verification**: TDD red phase — with the new fixture and Boot 6 expectations in place but the old kernel, `python tools/build_os.py` reported `13 passed, 1 failed` (`[FAIL] fat32_overwrite`, exit 1) while `[PASS] fat32_cat` confirmed multi-cluster read; green phase — after the kernel change, `python tools/build_os.py` reported `14 passed, 0 failed`, and `python tools/build_os.py --check-golden` reported `15 passed, 0 failed` (exit 0). Determinism: a second `--build-only --check-golden` run reproduced both hashes. Document gates re-run green.

## 2026-12-19 — Persistent FAT32 root disk for interactive runs (TC-012 / ADR-0012)

**Scope**: keep the FAT32 root disk across `--run-gui` launches through an opt-in `--persist` flag (ADR-0012 / FR-13), enabled by `run.bat`.

- Added ADR-0012 (Accepted on the owner's instruction in the same session) and TC-012 (Confirmed -> Done); added FR-13 with its traceability row, roadmap phase P6 / P6.1, RISK-09 and the glossary term `Persistent root disk`.
- `tools/build_os.py`: added `PERSIST_ROOT_NAME = "atalanta-persist-root.img"`, `prepare_gui_disks` / `cleanup_gui_disks` and `run_gui(..., persist=False)`; `--persist` requires `--run-gui` (otherwise `[error] --persist requires --run-gui`, exit 2); the first persistent launch copies the freshly built root template to `<out_dir>/atalanta-persist-root.img`, later launches validate the size (67108864 bytes) and reuse it untouched; cleanup removes only the floppy copy and keeps the persistent root disk; a wrong-size disk prints `[error] persistent root disk ... delete it to reformat`, exits 2 and stays unchanged; a new non-Bochs `persist_disk` check runs before the `--build-only` / smoke branches.
- `run.bat`: passes `--run-gui --persist`.
- Synced `operations.md` §2/§3, `getting-started.md` §2/§4, `testing.md` §3, `high-level-design.md` §5/§13, `glossary.md`, `plan/roadmap.md` (P6), `plan/risks.md` (RISK-09), `development-status.md`; `tools/golden-images.sha256` unchanged.

**Verification**: TDD red phase — check plus stub helpers keeping the old ephemeral copies: `python tools/build_os.py` reported `14 passed, 1 failed` (`[FAIL] persist_disk (persist: first run did not create the persistent disk)`, exit 1). Green phase — real helpers: `python tools/build_os.py` reported `15 passed, 0 failed` (exit 0); `python tools/build_os.py --check-golden` reported `16 passed, 0 failed` (exit 0); `python tools/build_os.py --build-only --check-golden` reported `3 passed, 0 failed` (exit 0). Failure paths: `python tools/build_os.py --persist` printed `[error] --persist requires --run-gui` (exit 2); a wrong-size persistent disk made `run_gui` report `[error] persistent root disk <path> has size 6, expected 4096; delete it to reformat`, return 2 and leave the file untouched. Document gates re-run green.

## 2026-12-19 — P5.2 interactive debugger monitor over COM1 (TC-011 / ADR-0011)

**Scope**: implement the COM1 interactive debugger monitor per ADR-0011 / FR-12 (`dbg` stop, `#BP`/`#DB` stops, registers/memory/software breakpoints/single-step/continue), without changing the panic protocol or the existing boot checks.

- `kernel/isr.ttm`: added and exported `trigger_int3` (`int3; ret`).
- `kernel/kernel.mtm`: added the debugger globals (`g_dbg_frame`, `g_dbg_at_bp`, `g_dbg_stepping`, 8-entry `g_dbg_bp_addr`/`g_dbg_bp_byte`/`g_dbg_bp_active`, `g_dbg_line[128]`/`g_dbg_len`) and the monitor (hex parsing, `regs`/`x`/`w`/`bp`/`bc`/`bl`/`si`/`c`/`help`/`halt`, range-checked reads/writes within the 16 MiB identity map `[0x00000000, 0x01000000)`, `OK`/`ERR <reason>` replies); `isr_dispatch` branches vectors 1 (`#DB`, clears TF) and 3 (`#BP`, matches `rip - 1` against the breakpoint table) into the monitor instead of the panic path; added the `dbg` shell command and appended it to `help`.
- `tools/build_os.py`: added Boot 8 (the `dbg` round over COM1) and the `interactive_debugger` check.
- **Deviation (recorded)**: the debugger grew the PE64 kernel from 62976 to 80896 bytes, exceeding the 128-sector (64 KiB) MBR load window and causing a `#GP` triple-fault reset. On the owner's direction the fixed sector-count cap was removed entirely rather than widened again: `boot/mbr.ttm` now reads the kernel by a sector count patched into the boot sector at offset `0x1FC` (`kernel_sectors`), `tools/build_os.py` writes that count from the kernel's actual byte size, and ADR-0002 was bumped to 0.4 — outside the card whitelist, but the owner explicitly asked not to limit the kernel size.
- `tools/golden-images.sha256`: floppy hash `d53206f1…` -> `a30ed59e…` (kernel bytes changed, then the MBR sector count was made dynamic); root image unchanged.
- Synced `requirements.md` (FR-12 Implemented), `traceability.md`, `high-level-design.md` §1/§3/§6/§14, `testing.md` §3, `security-privacy.md` §5, `plan/roadmap.md` (P5.2 done), `development-status.md`, the `.ai` card/index and the session handoff.

**Verification**: TDD red phase — Boot 8 plus the `interactive_debugger` check with a seeded wrong marker failed before the kernel change (per the card's plan). Green phase — `python tools/build_os.py --check-golden` reported `17 passed, 0 failed` (exit 0), including `interactive_debugger` and `golden_image`; the default flow is `16 passed, 0 failed` (1 build + 1 `persist_disk` + 14 boot) and `--build-only --check-golden` stays `3 passed, 0 failed`. Determinism: the floppy hash reproduces across a second `--build-only` run. Document gates re-run green.

## 2026-12-19 — FAT32 append through `>>` redirection (TC-013 / ADR-0013)

**Scope**: append a command's captured stdout to the end of an existing single-cluster 8.3 file through `>>` per ADR-0013 / FR-14, without cluster allocation or FAT writes; `>` create/overwrite stays unchanged.

- `kernel/kernel.mtm`: added `fat32_append_file(name11, content, size)` — `fat32_find` first (absent name -> 4), reject non-file entries (`attr & 0x18` -> 3), reject multi-cluster chains and appends that would exceed one cluster (`fat32_next_cluster` -> 2), then overlay `content` at byte offset `g_fat32_file_size` sector by sector (read sector, copy only the overlapping append bytes, write back; prior bytes untouched, no zero-padding) and update only the directory-entry size field (offset +28) through one read-modify-write of the entry sector — the cluster number and its end-of-chain FAT entry stay unchanged, so no FAT write and no allocation. Added the `>>` branch to `shell_exec` (detect two consecutive `>` bytes, skip the second during path parsing) mapping the result code to `append ok` / `append: no such file` / `append: file too large` / `append: not a file`.
- `tools/build_os.py`: appended the append round to Boot 6 (after the `DONE.TXT` step): `echo -more >> /WRITE.TXT` + `cat`, `echo -tail >> /HELLO.TXT` + `cat`, `echo x >> /MISSING.TXT`, `echo x >> /BIG.TXT` + `cat`; added the `fat32_append` check asserting `append ok`, both `cat` outputs (original+appended) and the two rejection messages.
- `tools/golden-images.sha256`: floppy hash `ad0b98cd…` -> `3a50f01b…` (kernel bytes changed); root image unchanged (INV-08).
- Synced `requirements.md` (FR-14 Implemented), `traceability.md`, `high-level-design.md` §15, `testing.md` §3, `plan/roadmap.md` (P7 done), `development-status.md` and the `.ai` card/index; no glossary change (the `Append` entry already exists).

**Verification**: TDD red phase — the `fat32_append` check against the pre-kernel-change build failed (`[FAIL] fat32_append`, 16 passed / 1 failed, exit 1). Green phase — `python tools/build_os.py` reported `17 passed, 0 failed` (1 build + 1 `persist_disk` + 15 boot); `python tools/build_os.py --check-golden` reported `18 passed, 0 failed` including `fat32_append` and `golden_image`; `--build-only --check-golden` stays `3 passed, 0 failed`. Determinism: the floppy hash reproduces across a second `--build-only` run; the root hash is unchanged. Document gates re-run green.

## 2026-12-19 — FAT32 delete through the `rm` command (TC-014 / ADR-0014)

**Scope**: delete an existing single-cluster or multi-cluster 8.3 regular file through the `rm` shell command per ADR-0014 / FR-15, freeing its whole cluster chain in both FAT copies and tagging its directory entry free; `>`/`>>`/`ls`/`cat` stay unchanged.

- `kernel/kernel.mtm`: added `fat32_delete_file(name11) -> i32` (`0` deleted, `1` no such file, `2` not a regular file) — `fat32_find` first (absent name -> 1, no write), reject a non-regular entry (first cluster below 2 or `g_fat32_found_attr & 0x18` -> 2) before any write, then free the whole cluster chain in a loop (`next = fat32_next_cluster(cur)`, `fat32_write_fat_entry(cur, 0)`, `cur = next` while `2 <= cur < 0x0FFFFFF8`), and tag the matched directory entry free by setting its first byte to `0xE5` through one read-modify-write of the entry sector. The FSInfo free-count/next-free are left untouched (the kernel allocates by linear FAT scan and never reads FSInfo). Added the `rm` branch to `shell_exec` mapping the result code to `rm ok` / `rm: no such file` / `rm: not a file` and printing `rm: missing path` when no path follows; `help` now lists `rm`.
- `tools/build_os.py`: appended the delete round to Boot 6 (after the append round): `rm /WRITE.TXT` + `cat`, `rm /BIG.TXT` + `cat`, `rm /MISSING.TXT`, `echo reuse-after-delete > /REUSED.TXT` + `cat`; added the `fat32_delete` check asserting `rm ok` (twice), `cat: file not found` (twice), `rm: no such file` and the `reuse-after-delete` read-back.
- `tools/golden-images.sha256`: floppy hash `3a50f01b…` -> `b61e4f37…` (kernel bytes changed); root image unchanged (INV-08).
- Synced `requirements.md` (FR-15 Implemented), `traceability.md`, `high-level-design.md` §16, `testing.md` §3, `glossary.md` (added `Delete`), `plan/roadmap.md` (P8 done), `development-status.md` and the `.ai` card/index.

**Verification**: TDD red phase — the `fat32_delete` check against the pre-kernel-change build failed (`[FAIL] fat32_delete`, 17 passed / 1 failed, exit 1). Green phase — `python tools/build_os.py` reported `18 passed, 0 failed` (1 build + 1 `persist_disk` + 16 boot); `python tools/build_os.py --check-golden` reported `19 passed, 0 failed` including `fat32_delete` and `golden_image`; `--build-only --check-golden` stays `3 passed, 0 failed`. Determinism: the floppy hash reproduces across a second `--build-only` run; the root hash is unchanged. Document gates re-run green.

## 2026-12-20 — Writable multi-cluster 8.3 files through `>`/`>>` (TC-015 / ADR-0015)

**Scope**: create, overwrite and append a regular 8.3 file up to four clusters (16384 bytes) through `>`/`>>` per ADR-0015 / FR-16, growing or shrinking an existing cluster chain in place; long file names, subdirectories and the `|` pipeline stay deferred.

- `kernel/kernel.mtm`: grew `g_capture_buf` to `u8[16384]` and capped redirected capture at `MAX_CAPTURE` (16384 = four clusters). Added the `emit <n>` shell command to the shell dispatch and `help` — it prints exactly `n` bytes (`0..65535`) of the repeating 16-byte `0123456789ABCDEF` pattern with no trailing newline, and prints `emit: bad count` on a missing or non-numeric count. Generalized `fat32_write_file` (return codes `0` created, `1` overwritten, `2` too large, `3` not a regular file, `4` no space) and `fat32_append_file` (return codes `0` ok, `2` too large, `3` not a regular file, `4` no such file, `5` no space) to multi-cluster chains: allocate + link + zero-pad the tail when growing, free the excess tail when shrinking, and free a newly-allocated chain when allocation fails; the `5` code maps to `append: no space`.
- `tools/build_os.py`: extended Boot 6 with the multi-cluster round (`emit 5000 > /MULTI.TXT` + `cat`, `echo tiny > /BIG.TXT` + `cat`, `emit 16000 > /BIG.TXT` + `cat`, `emit 500 >> /BIG.TXT` rejected with `append: file too large`, `emit 3200 >> /MULTI.TXT` + `cat`) and added the `fat32_multicluster` check asserting the full 5000-, 16000- and 8200-byte `emit` payloads plus the reject message.
- `tools/golden-images.sha256`: floppy hash `b61e4f37…` -> `d944b68d…` (kernel bytes changed); root image unchanged (INV-08).
- Synced `requirements.md` (FR-16 Implemented), `traceability.md`, `high-level-design.md` §17, `testing.md` §3, `glossary.md` (added `emit`, `Multi-cluster write`, `Multi-cluster file`), `plan/roadmap.md` (P9 done), `development-status.md` and the `.ai` card/index.

**Verification**: TDD red phase — the `fat32_multicluster` check against the pre-kernel-change build fails (`[FAIL] fat32_multicluster`, 18 passed / 1 failed, exit 1), per the card's Test Plan. Green phase — `python tools/build_os.py` reports `19 passed, 0 failed` (1 build + 1 `persist_disk` + 17 boot); `python tools/build_os.py --check-golden` reports `20 passed, 0 failed` including `fat32_multicluster` and `golden_image`; `--build-only --check-golden` stays `3 passed, 0 failed`. Determinism: the floppy hash `d944b68d…` reproduces across a second `--build-only` run; the root hash `9c99c1af…` is unchanged. Document gates re-run green.

## 2026-12-20 — FAT32 subdirectories through `mkdir`/`cd`/`rmdir` (TC-016 / ADR-0016)

**Scope**: add a FAT32 directory tree with a kernel-global current directory per ADR-0016 / FR-17; long file names and the `|` pipeline stay deferred.

- `kernel/kernel.mtm`: added `g_cwd_cluster: u32` (initialized to `g_fat32_root_cluster`), generalized `fat32_find`/`vfs_list`/`fat32_find_free_dir_entry` and the delete/write/append entry location to take a `dir_cluster` (via a new `fat32_find_in(dir_cluster, name)`), added `vfs_resolve_path(path, want_dir)`/`vfs_split_path` that split on `/` and walk `.`/`..`/8.3 components, and added `fat32_mkdir`/`fat32_rmdir` plus the `mkdir`/`cd`/`rmdir` shell commands. `mkdir /SUB` prints `mkdir ok` (rejections `mkdir: already exists`/`mkdir: no space`/`mkdir: no such directory`/`mkdir: missing path`); `cd` sets `g_cwd_cluster` silently (`cd: no such directory` on failure); `rmdir` prints `rmdir ok` (rejections `rmdir: not empty`/`rmdir: no such directory`/`rmdir: not a directory`/`rmdir: missing path`/`rmdir: cannot remove`). `ls`/`cat`/`rm`/`>`/`>>` resolve nested absolute and relative paths; `rm` on a directory stays `rm: not a file`.
- `tools/build_os.py`: extended Boot 6 with the subdirectory round and added the `fat32_subdir` check (the existing `fat32_*` checks stay unchanged).
- `tools/golden-images.sha256`: floppy hash regenerated (kernel bytes changed); root image unchanged (INV-02/INV-08).
- Synced `requirements.md`/`traceability.md` (FR-17 Implemented), `high-level-design.md` §6/§18, `testing.md` §3, `glossary.md` (added `Directory`/`Current directory`/`mkdir`/`cd`/`rmdir`), `plan/roadmap.md` (P10 done), `development-status.md`, the ADR index and the `.ai` card/index.

**Verification**: TDD red phase — `python tools/build_os.py` fails with `[FAIL] fat32_subdir` (the shell answers `Unknown command: mkdir /SUB`) while the existing checks pass, per the card's Test Plan. Green phase — `python tools/build_os.py` reports `20 passed, 0 failed` (1 build + 1 `persist_disk` + 18 boot); `python tools/build_os.py --check-golden` reports `21 passed, 0 failed` including `fat32_subdir` and `golden_image`; `--build-only --check-golden` stays `3 passed, 0 failed`. Determinism: the floppy hash reproduces across a second `--build-only` run; the root hash is unchanged. Document gates re-run green.

## 2026-12-20 — FAT32 VFAT long file names (TC-017 / ADR-0017)

**Scope**: add VFAT long-file-name read/write/delete with UTF-8 names in the kernel, UTF-16LE on disk, case-sensitive matching and a generated 8.3 short alias per ADR-0017 / FR-18; the `|` pipeline stays deferred.

- `kernel/kernel.mtm`: added LFN read (assembling the `0x0F` entries preceding each short entry — sequence byte with bit `0x40` marking the last entry stored first, 13 UTF-16LE code units per entry and the checksum at offset 13 — and accepting the assembled name only when its checksum matches the following short entry, else falling back to 8.3), LFN write (`>`/`>>`/`mkdir` write the LFN entries, a generated short alias and the checksum), UTF-8 <-> UTF-16LE conversion at the directory-entry boundary, case-sensitive byte-wise long-name matching, and an LFN-aware delete that frees the preceding LFN entries together with the short entry; `fat32_find_free_dir_entry` locates N+1 contiguous free entries (N LFN + 1 short). A name that already fits 8.3 is written as before (short entry only).
- `tools/fat32_format.py`: seeded the long-named fixture `LongFileName.TXT` (alias `LONGFI~1.TXT`) using the same alias/checksum rules as the kernel, so the read path is verified against a reference implementation.
- `tools/build_os.py`: added Boot 9 and the `fat32_lfn_read`/`fat32_lfn_write`/`fat32_lfn_delete` checks (list the long name, read it via both the long name and the 8.3 alias, create a long-named file at runtime, read it back via both names, then delete both files).
- `tools/golden-images.sha256`: floppy hash `d5e25e1a…` -> `4ba91dd0…` (kernel bytes changed); root hash `9c99c1af…` -> `1bde180c…` (long-named fixture added).
- Synced `requirements.md`/`traceability.md` (FR-18 Implemented), `high-level-design.md` §6/§19, `testing.md` §3, `glossary.md` (added `LFN`/`UTF-16LE`/`short alias`), `plan/roadmap.md` (P11 done), `development-status.md`, the ADR index and the `.ai` card/index.

**Verification**: TDD red phase — the three `fat32_lfn_*` checks against the pre-kernel-change build fail while the existing checks pass, per the card's Test Plan. Green phase — `python tools/build_os.py` reports `23 passed, 0 failed` (1 build + 1 `persist_disk` + 21 boot); `python tools/build_os.py --check-golden` reports `24 passed, 0 failed` including `fat32_lfn_read`/`fat32_lfn_write`/`fat32_lfn_delete` and `golden_image`; `--build-only --check-golden` stays `3 passed, 0 failed`. Determinism: both hashes reproduce across a second `--build-only` run. Document gates re-run green.

## 2026-12-20 — P12 planning: shell `|` pipeline (ADR-0018 / TC-018)

**Scope**: plan phase P12 before any code: one ADR (Proposed) and one task card (Draft); no implementation is authorized until the ADR is Accepted and the card Confirmed.

- Proposed ADR-0018 (L2, TC-018): a single-stage `|` operator that feeds one command's captured stdout to a second command's stdin, with bare `cat` as the sole stdin consumer; the left command's `g_capture_buf` is promoted to stdin via `g_stdin_active`/`g_stdin_len` (single-buffer reuse), chained `|` and `|` mixed with `>`/`>>` are rejected with `pipeline: unsupported`, and an empty side prints `pipeline: missing command`.
- Added FR-19 (`Not started`) with its traceability row, the P12 phase to `roadmap.md`, glossary terms (`pipe`/`stdin`), and regenerated the `.ai` indexes and `context-map.md`.

**Verification**: planning batch (documentation only; no kernel, tool or test change): `check_docs.py --selftest`, `gen_test_docs.py --check`, `doc_version.py --check`, `gen_ai_index.py --check`, `check_context_budget.py`, `gen_context_map.py --check` all green; build and boot smoke test not re-run (no code or test changed).

## 2026-12-21 — P12 implementation: shell `|` pipeline (ADR-0018 / TC-018)

**Scope**: implement P12 — a single-stage `|` operator that feeds one command's captured stdout to a second command's stdin, with bare `cat` as the sole stdin consumer (ADR-0018 §2).

- `kernel/kernel.mtm`: `shell_exec` now scans the trimmed line for `|` (124) and `>` (62); both present or more than one `|` prints `pipeline: unsupported`, an empty side prints `pipeline: missing command`; otherwise the `|` splits the line, the left command runs with `g_capture = 1`, its `g_capture_buf` is promoted to stdin via the new `g_stdin_active`/`g_stdin_len` globals (single-buffer reuse), the right command runs with `g_capture = 0`, and `g_stdin_active` is reset after. `cmd_cat` with no path echoes `g_capture_buf[0..g_stdin_len)` when `g_stdin_active != 0` and keeps printing `cat: missing path` otherwise.
- `tools/build_os.py`: added Boot 10 (the pipeline round) and the `shell_pipeline` check — `echo hello | cat` prints `hello`, `emit 5000 | cat` prints the pattern, `ls / | cat` prints the root listing, bare `cat` prints `cat: missing path`, chained `echo a | cat | cat` and mixed `echo a | cat > /P.TXT` print `pipeline: unsupported` (twice), `| cat` and `echo a |` print `pipeline: missing command` (twice).
- `tools/golden-images.sha256`: regenerated the floppy hash only (`4ba91dd0…` -> `ab805215…`); the root hash is unchanged (no new fixture).
- Moved `FR-19` to `Implemented` and `ADR-0018` to `Accepted`, updated the design/testing/roadmap/status/log documents, and marked `TC-018` Done.

**Verification**: TDD red phase — the `shell_pipeline` check against the pre-kernel-change build fails while the existing checks pass, per the card's Test Plan. Green phase — `python tools/build_os.py` reports `24 passed, 0 failed` (1 build + 1 `persist_disk` + 22 boot); `python tools/build_os.py --check-golden` reports `25 passed, 0 failed` including `shell_pipeline` and `golden_image`; `--build-only --check-golden` stays `3 passed, 0 failed`. Determinism: both hashes reproduce across a second `--build-only` run. Document gates re-run green.

## 2026-12-21 — P13 planning: shell chained `|` pipeline with `>`/`>>` composition (ADR-0019 / TC-019)

**Scope**: plan P13 — a chained `|` operator that composes any number of stages left-to-right, plus `|` composed with `>`/`>>` on the final command (POSIX semantics). Per the owner's three decisions: chained `|` is supported; `|` + `>`/`>>` follows POSIX (the redirection binds to the final command); no explicit stage limit. `cat` stays the sole stdin consumer; `>`/`>>` in a non-final stage, `wc`/`head`/`tail` and a streaming stdin abstraction remain deferred.

- `docs/adr/0019-shell-chained-pipeline.md`: new ADR (Proposed, L2) — double-buffer hand-off (`g_stdin_buf` added, `kputc` still captures into `g_capture_buf`, `cmd_cat` echoes `g_stdin_buf`), stable `pipeline: unsupported`/`pipeline: missing command` messages, no explicit stage limit.
- `.ai/task-cards/TC-019-shell-chained-pipeline.md`: new card (Draft, L2) with the five-element design proposal and the extended `shell_pipeline` check contract.
- `docs/adr/README.md`: added the ADR-0019 index row (`Proposed`).
- `docs/plan/roadmap.md`: added Phase P13 (planned) and renumbered the sequencing rules to §14.
- `docs/requirements.md`: added `FR-20` (`Not started`). `docs/traceability.md`: added the `FR-20` row and a Gaps note (ADR-0019 `Proposed`, TC-019 `Draft`).
- `docs/development-status.md`: snapshot rewritten to P13 planned (planned/deferred lists, documents, next steps, open items, key numbers: 19 ADRs / 19 cards / 20 FR).
- `.ai/sessions/SESSION-20261221-02.md`: this planning session record.

**Verification**: no code was written (planning gate only); the ADR is `Proposed` and the card `Draft`. Document gates re-run green after index and context-map regeneration. Implementation starts only after the owner accepts ADR-0019 and confirms TC-019.

## 2026-12-21 — P13 implementation: shell chained `|` pipeline with `>`/`>>` composition (ADR-0019 / TC-019)

**Scope**: implement P13 — a chained `|` operator that composes any number of stages left-to-right, plus `|` composed with `>`/`>>` on the final command (POSIX semantics), with bare `cat` as the sole stdin consumer (ADR-0019 §2).

- `kernel/kernel.mtm`: `shell_exec` now splits the trimmed line on `|` (124) into N stages run left-to-right; an empty stage prints `pipeline: missing command` and a `>` (62) in any non-final stage prints `pipeline: unsupported`; `>`/`>>` is recognized only in the final stage. Every non-final stage runs with `g_capture = 1` and, between stages, its `g_capture_buf[0..g_capture_len)` is copied into the new `g_stdin_buf[16384]` (double-buffer hand-off, since a middle stage must read stdin while capturing its own stdout) with `g_stdin_len`/`g_stdin_active` set; the final stage runs with `g_capture = 0` (console) or, with `>`/`>>`, with `g_capture = 1` into `g_capture_buf` and the existing `fat32_write_file`/`fat32_append_file` path; `g_stdin_active` is reset after the chain. `cmd_cat` with no path echoes `g_stdin_buf[0..g_stdin_len)` when `g_stdin_active != 0`, else keeps printing `cat: missing path`. `kputc` still captures only into `g_capture_buf`, so the `>`/`>>` write path and its messages are untouched.
- `tools/build_os.py`: extended the Boot 10 `shell_pipeline` check with the chained and composition cases — `echo hello | cat | cat` prints `hello`, `ls / | cat | cat` prints the root listing, `echo hi | cat > /PIPE.TXT` prints `write ok` (then `cat /PIPE.TXT` returns `hi`), `emit 1000 | cat >> /PIPE.TXT` prints `append ok`, `echo a | b > c | d` prints `pipeline: unsupported`, and `echo a | | cat` prints `pipeline: missing command`; the single-stage cases (`echo hello | cat`, `emit 5000 | cat`, `ls / | cat`) stay, and the two old "unsupported" assertions (`a | b | c`, `a | b > c`) were removed because both are now supported.
- `tools/golden-images.sha256`: regenerated the floppy hash only (`ab805215…` -> `bfdda4b0…`); the root hash is unchanged (no new fixture).
- Moved `FR-20` to `Implemented` and `ADR-0019` to `Accepted`, updated the design/testing/roadmap/status/log documents, and marked `TC-019` Done.

**Verification**: TDD red phase — the extended `shell_pipeline` check against the pre-kernel-change build fails (`echo hello | cat | cat` and `echo hi | cat > /PIPE.TXT` still print `pipeline: unsupported`) while the existing checks pass, per the card's Test Plan. Green phase — `python tools/build_os.py` reports `24 passed, 0 failed` (1 build + 1 `persist_disk` + 22 boot); `python tools/build_os.py --check-golden` reports `25 passed, 0 failed` including `shell_pipeline` and `golden_image`; `--build-only --check-golden` stays `3 passed, 0 failed`. Determinism: both hashes reproduce across a second `--build-only` run. Document gates re-run green.

## P14 planning — shell stdin consumers `wc`/`head`/`tail` (2026-12-21, session `.ai/sessions/SESSION-20261221-04.md`)

Planning batch only; no implementation code was written. Goal: lay the P14 groundwork for the additional stdin consumers `wc`/`head`/`tail` under the existing chained `|` pipeline.

**Documents added**:

- `docs/adr/0020-shell-stdin-consumers.md` (version 0.1, `Proposed`): records the decision to add `wc`/`head`/`tail` as stdin consumers that read either an optional file path or the piped `g_stdin_buf`, with fixed stable messages (`wc: missing input`, `head: missing input`, `tail: missing input`) when there is neither a path nor a pipe; scopes out `>`/`>>` in a non-final stage and a general streaming stdin abstraction (ADR-0019 §5), and reuses the existing `g_stdin_buf`/`g_capture_buf` rather than adding new globals.
- `.ai/task-cards/TC-020-shell-stdin-consumers.md` (`Draft`): defines the acceptance criteria, the file whitelist (`kernel/kernel.mtm`, `tools/build_os.py`, `tools/golden-images.sha256`), the explicit non-goals (no changes to the existing redirection path or its messages), and the `stdin_consumers` boot-smoke test plan (red/green phases).

**Documents synchronized**:

- `docs/adr/README.md` (0.27 -> 0.28): added the ADR-0020 row (`Proposed`).
- `docs/plan/roadmap.md` (0.23 -> 0.24): added the P14 stage (`planned`) with its task group, acceptance criteria and exit conditions.
- `docs/requirements.md` (0.23 -> 0.24): added FR-21 (`Not started`) with acceptance criteria.
- `docs/traceability.md` (0.23 -> 0.24): added the FR-21 row (design §1/§6/§21, ADR-0020, `cmd_wc`/`cmd_head`/`cmd_tail`, `stdin_consumers` check, `Not started`) and the planned gap note.
- `docs/glossary.md` (0.16 -> 0.17): added `wc`/`head`/`tail` entries and updated the `stdin`/`pipe` entries to reference the new consumers and ADR-0020.
- `docs/development-status.md` (0.26 -> 0.27): rewritten to the P14-planned snapshot (phase line, `Planned` bullet, deferred list, next steps, open items, key numbers: 21 FR, 20 ADRs, 20 task cards).
- `docs/development-log.md` (0.24 -> 0.25): this entry.

**Verification**: the six document gates (`check_docs`, `doc_version`, `gen_ai_index`, `gen_context_map`, `check_context_budget`) re-run green; no boot-smoke or golden-image check was run because no code changed (planning only). Implementation starts only after the owner accepts ADR-0020 and confirms TC-020.

## 2026-12-21 — P14 implementation: shell stdin consumers `wc`/`head`/`tail` (ADR-0020 / TC-020)

**Scope**: implement P14 — three stdin consumers `wc`/`head`/`tail` that each read an optional file path or (with no path) the piped `g_stdin_buf`, with `wc` counting lines/words/bytes and `head`/`tail` printing the first/last 10 lines (ADR-0020 §2).

- `kernel/kernel.mtm`: added `cmd_wc`, `cmd_head` and `cmd_tail` plus one decimal formatter, and registered the three commands in the shell command table. Each parses an optional path: with a path it walks the FAT32 cluster chain (the same read as `cmd_cat`, bounded by 16384 bytes) — `wc`/`head` stream cluster by cluster and `tail` buffers the whole input into the reused `g_stdin_buf` (no piped stdin is consumed when a path is present); with no path and `g_stdin_active != 0` it reads `g_stdin_buf[0..g_stdin_len)`; with no path and no pipe it prints `<cmd>: missing input`; a missing or non-regular path prints `<cmd>: file not found`. `wc` prints `<lines> <words> <bytes>\n` (decimal, single spaces) with a whitespace-split word rule (space/tab/newline); `head`/`tail` print the first/last 10 lines verbatim (no flags). `kputc`, `g_capture_buf`, `g_stdin_buf`, `cmd_cat` and the `>`/`>>` write path are unchanged, so the three commands compose with `|` and `>`/`>>` for free.
- `tools/build_os.py`: added the Boot 11 `stdin_consumers` check — `wc /HELLO.TXT` prints `1 3 22`, `wc /BIG.TXT` prints `0 1 5000`, `head /HELLO.TXT` and `tail /HELLO.TXT` print `Hello Atalanta FAT32!`, `echo hello world | wc` prints `1 2 12`, `echo hello | head` and `echo hello | tail` print `hello`, `ls / | wc` prints `3 3 35`, bare `wc`/`head`/`tail` print `<cmd>: missing input`, and `wc /MISSING.TXT` prints `wc: file not found`.
- `tools/golden-images.sha256`: regenerated the floppy hash only (`bfdda4b0…` -> `568021f5…`); the root hash is unchanged (no new fixture).
- Moved `FR-21` to `Implemented` and `ADR-0020` to `Accepted`, added `docs/high-level-design.md` §22, updated the design/testing/roadmap/status/log documents, and marked `TC-020` Done.

**Verification**: TDD red phase — the new `stdin_consumers` check against the pre-kernel-change build fails (`wc`/`head`/`tail` print `unknown command`) while the existing checks pass, per the card's Test Plan. Green phase — `python tools/build_os.py` reports `25 passed, 0 failed` (1 build + 1 `persist_disk` + 23 boot); `python tools/build_os.py --check-golden` reports `26 passed, 0 failed` including `stdin_consumers` and `golden_image`; `--build-only --check-golden` stays `3 passed, 0 failed`. Determinism: both hashes reproduce across a second `--build-only` run. Document gates re-run green.

## 2026-12-21 — P15 planning: shell pipeline completion + BUG-003 record (session `.ai/sessions/SESSION-20261221-06.md`)

Planning batch only; no implementation code was written. Goal: after the owner's decision to continue from ADR-0019 §5 (rather than wait on the Matum Linux/macOS port, which unblocks only NFR-04) and to plan both pipeline-extension items together, lay the P15 groundwork — non-final `>`/`>>` redirection plus a general streaming stdin abstraction — and complete the missing bug record for the HEAD commit 90bcfec.

**Documents added**:

- `docs/adr/0021-shell-pipeline-completion.md` (version 0.1, `Proposed`, L2): records the decision to retire `pipeline: unsupported` and honor `>`/`>>` in a non-final stage with POSIX semantics (`a > f | b` redirects the stage's stdout to `f` and feeds empty stdin to `b`; `a >> f | b` appends) by reusing the existing `shell_exec_one()` redirection path plus `g_stdin_len = 0; g_stdin_active = 1`; and to introduce a single `stdin_getc()` streaming stdin source (none/buffer/file) that `cat`/`wc`/`head`/`tail` share with unchanged output. Rejects a true concurrent streaming model (single-threaded kernel).
- `.ai/task-cards/TC-021-shell-pipeline-completion.md` (`Draft`, L2): the five-element design proposal, file whitelist, non-goals, and the `pipeline_redirect` boot-smoke test plan (red/green phases).
- `.ai/bug-log.md` BUG-003: retroactive record of the LFN `mkdir` defect already fixed in HEAD 90bcfec — `fat32_mkdir` encoded the name to UTF-16 (`g_lfn_units`/`g_lfn_utf16`) before the alias/lookup scans reset that state, so the LFN entries were written with a cleared unit count and only the 8.3 alias survived; fixed by rebuilding the LFN units after the scans, matching `fat32_write_file`.

**Documents synchronized**:

- `docs/adr/README.md`: added the ADR-0021 row (`Proposed`).
- `docs/plan/roadmap.md`: added the P15 phase (`planned`) with its task group, acceptance criteria and exit conditions; sequencing rules renumbered to §16.
- `docs/requirements.md`: added FR-22 (`Not started`) and amended FR-20 to drop the non-final-rejection clause (now composed per FR-22).
- `docs/traceability.md`: added the FR-22 row (`Not started`) and the planned gap note; noted the FR-20 amendment.
- `docs/glossary.md`: added the `streaming stdin` term and updated `stdin`/`pipe` to reference ADR-0021.
- `docs/development-status.md`: snapshot rewritten to P15-planned (phase line, `Planned`/`Deferred` lists, documents, next steps, open items, key numbers: 22 FR, 21 ADRs, 21 task cards).
- `docs/development-log.md`: this entry.

**Verification**: the document gates (`check_docs.py`, `doc_version.py`, `gen_ai_index.py`, `gen_context_map.py`, `check_context_budget.py`) re-run green; no boot-smoke or golden-image check was run because no code changed (planning only). Implementation starts only after the owner accepts ADR-0021 and confirms TC-021.

## 2026-12-21 — P15 implementation: shell pipeline completion (ADR-0021 / TC-021)

**Scope**: implement P15 — non-final `>`/`>>` redirection plus the streaming stdin abstraction (ADR-0021 §2). After the owner accepted ADR-0021 and confirmed TC-021, the shell now honors `>`/`>>` in a non-final pipeline stage with POSIX semantics (`a > f | b` writes `a`'s stdout to `f` and feeds empty stdin to `b`), retires `pipeline: unsupported`, and routes `cat`/`wc`/`head`/`tail` through one `stdin_getc()` byte-reader.

- `kernel/kernel.mtm`: added the streaming stdin state (`g_stdin_src`/`g_stdin_pos`/`g_stdin_fclu`/`g_stdin_frem`/`g_stdin_fsec`/`g_stdin_foff`) and three shared helpers — `stdin_open_buffer()`, `stdin_open_file()` and `stdin_getc()` (returns the next byte 0..255 or `-1` at EOF from the none/buffer/file source selector; the file source walks the FAT32 cluster chain through `g_ata_buf` with no second full-size buffer). Refactored `cmd_cat`/`cmd_wc`/`cmd_head`/`cmd_tail` to the single streaming read path and removed the now-redundant `wc_scan`/`head_emit` helpers. Removed the non-final `>` rejection from `shell_exec`; a non-final stage carrying `>`/`>>` now runs `shell_exec_one()` (capture + `fat32_write_file`/`fat32_append_file`) and then sets `g_stdin_len = 0; g_stdin_active = 1` so the next stage reads EOF. Output for every existing `shell_pipeline`/`stdin_consumers` case is unchanged.
- `tools/build_os.py`: added the Boot 12 `pipeline_redirect` check — `echo saved > /FILE.TXT | wc` prints `write ok` then `0 0 0` with a follow-up `cat /FILE.TXT` returning `saved`, `echo x >> /FILE.TXT | wc` prints `append ok` then `0 0 0`, and `echo a | wc > /COUNT.TXT | head` prints `write ok` with a follow-up `cat /COUNT.TXT` returning `1 1 2`; it also asserts the retired `pipeline: unsupported` is absent on a `echo a | b > c | d`-style line while an empty stage still prints `pipeline: missing command`. Removed the retired `pipeline: unsupported` case from the Boot 10 `shell_pipeline` check.
- `tools/golden-images.sha256`: regenerated the floppy hash only (`24b0a68c…`); the root hash is unchanged (no new fixture).
- Moved `FR-22` to `Implemented`, `ADR-0021` to `Accepted` and `TC-021` to `Done`; added `docs/high-level-design.md` §23; updated `docs/adr/README.md`, `docs/testing.md`, `docs/plan/roadmap.md` (P15 `done`), `docs/requirements.md`, `docs/traceability.md`, `docs/development-status.md` and this log.

**Verification**: TDD red phase — the new `pipeline_redirect` check against the pre-kernel-change build fails while the existing checks pass, per the card's Test Plan. Green phase — `python tools/build_os.py` reports `26 passed, 0 failed` (1 build + 1 `persist_disk` + 24 boot); `python tools/build_os.py --check-golden` reports `27 passed, 0 failed` including `pipeline_redirect` and `golden_image`; `--build-only --check-golden` stays `3 passed, 0 failed`. Determinism: both hashes reproduce across a second `--build-only` run. Document gates re-run green.

## 2026-12-21 — P16 implementation: Hermes shell variables, `$env:` and prompt (ADR-0022 / TC-022)

**Scope**: implement P16 — rename the shell to Hermes with a PowerShell-style prompt carrying the working directory, add PowerShell-style shell variables (`$name = value`, `$PWD`) and a read-only `$env:` namespace, and add `pwd`/`exit` commands (ADR-0022 §2). After the owner accepted ADR-0022 and confirmed TC-022, the shell now prints `Hermes /> ` at root and `Hermes /SUB> ` after `cd /SUB`, expands `$name`/`$env:NAME` before dispatch, and resolves `$env:OS`/`$env:ARCH`/`$env:SHELL` from the kernel's own boot identity.

- `kernel/kernel.mtm`: added the expansion buffer `g_cmd2: u8[128]` and the globals `g_cwd_path: u8[128]`/`g_var_count: i32`/`g_var_name: u8[256]` (16 × 16)/`g_var_value: u8[1024]` (16 × 64). `fat32_mount` initializes `g_cwd_path` to `/` and `cmd_cd` calls `cwd_apply()` after a successful cluster change. Added `shell_is_name_start`/`shell_is_name_byte`, `cwd_apply` (absolute reset, skip `.`/empty, pop on `..`, append a component), `env_lookup` (returns the static string for `OS`/`ARCH`/`SHELL`, else null), `var_find`, `shell_assign`, `shell_expand` and `shell_preprocess`. `shell_exec()` calls `shell_preprocess()` at the top: a `$name = value` assignment stores a user variable (silent), `$PWD`/`$env:*` are read-only (`set: read-only`), a 17th distinct variable prints `var: table full`, an undefined variable or unknown `$env:` name prints `var: not found` and the line is not executed, and a lone `$` stays literal. Added the `pwd` (prints `g_cwd_path`) and `exit` (prints `System halted.` then halts) commands and listed `pwd exit` in `help`. Replaced the static `matum> ` prompt with `Hermes ` + `g_cwd_path` + `> `.
- `tools/build_os.py`: replaced all seven `matum> ` prompt markers with the path-specific Hermes prompt, and added two checks — Boot 13 `shell_vars` (assignment/expansion/`$PWD`/`$env:OS`/`$env:ARCH`/`$env:SHELL`/`pwd`/read-only/undefined cases and the final `exit` halt assertion) and Boot 14 `shell_var_table_full` (a 17th distinct variable prints `var: table full`).
- `tools/golden-images.sha256`: regenerated the floppy hash only (`24b0a68c…` -> `13d7fa7b…`); the root hash is unchanged (no new fixture).
- Moved `FR-23` to `Implemented`, `ADR-0022` to `Accepted` and `TC-022` to `Done`; added `docs/high-level-design.md` §24; updated `docs/adr/README.md`, `docs/testing.md`, `docs/getting-started.md`, `docs/glossary.md` (`Hermes`/`prompt`/`shell variable`/`environment variable`), `docs/plan/roadmap.md` (P16 `done`), `docs/requirements.md`, `docs/traceability.md`, `docs/development-status.md` and this log.

**Verification**: TDD red phase — the new `shell_vars`/`shell_var_table_full` checks against the pre-kernel-change build fail (the old `matum> ` prompt appears and `pwd`/`exit`/`$x = hello`/`echo $x`/`echo $env:OS` report `Unknown command`) while the existing checks fail on the prompt marker, per the card's Test Plan. Green phase — `python tools/build_os.py` reports `28 passed, 0 failed` (1 build + 1 `persist_disk` + 26 boot); `python tools/build_os.py --check-golden` reports `29 passed, 0 failed` including `shell_vars`, `shell_var_table_full` and `golden_image`; `--build-only --check-golden` stays `3 passed, 0 failed`. Determinism: both hashes reproduce across a second `--build-only` run. Document gates re-run green.


## 2026-12-21 — Prompt shows `root`, not `Hermes` (ADR-0023 / TC-023) + BUG-004 `//etc` double-slash fix

**Scope**: change the shell prompt marker from the shell name to the interactive user — `root /> ` at root and `root /SUB> ` after `cd /SUB` (ADR-0023 §2) — while the shell stays named Hermes (`$env:SHELL` still returns `Hermes`, the boot banner and `info` stay `Matum x64 OS`). The batch also records the BUG-004 double-slash fix and its Boot 15 regression check, which share this batch's test markers.

- `kernel/kernel.mtm`: `shell_loop` now prints `root ` + `g_cwd_path` + `> ` (the `Hermes ` prefix was replaced); the shell name, `$env:SHELL` value and OS banner are unchanged. The BUG-004 fix to `cwd_apply` — skip the `/` separator when the string mirror is the bare root `"/"` (len == 1), so `cd etc` yields `/etc` not `//etc` — landed in HEAD 671d7df together with the Boot 15 check.
- `tools/build_os.py`: replaced every `Hermes ...> ` prompt marker with the `root ...> ` form (`root /> `, `root /SUB> `, `root /hello> `, `root /etc> `); Boot 15 `shell_relative_cd_no_double_slash` (from 671d7df) covers relative `cd`, the `..` clamp at the root, and a write/read round-trip (`echo hi > ok.txt` then `cat /etc/ok.txt`). The default pass count is 29 (1 build + 1 `persist_disk` + 27 boot) and `--check-golden` is 30.
- `tools/golden-images.sha256`: floppy hash regenerated to `0073c123…` (the root hash is unchanged; no new fixture) — the floppy hash moves with the kernel bytes from both the BUG-004 fix and the prompt change (INV-08).
- Added `docs/adr/0023-prompt-root-user.md` (`Accepted`) and the amendment note at the top of `docs/adr/0022-shell-variables-hermes-prompt.md`; registered ADR-0023 in `docs/adr/README.md`; amended FR-02's boot marker and FR-23's acceptance markers (`root /> ` / `root /SUB> `) in `docs/requirements.md` and `docs/traceability.md`; updated `docs/high-level-design.md` §24, `docs/testing.md`, `docs/getting-started.md`, `docs/glossary.md`, `docs/plan/roadmap.md` (P16) and `docs/development-status.md`; recorded BUG-004 in `.ai/bug-log.md`; and added this entry.
- `.ai/task-cards/TC-023-prompt-root-user.md` (`Done`), `.ai/sessions/SESSION-20261221-09.md`, `.ai/task-cards/INDEX.md` and `.ai/sessions/INDEX.md` (regenerated), `docs/context-map.md` (regenerated).

**Verification**: the full boot-smoke suite passes — `python tools/build_os.py` reports `29 passed, 0 failed` (1 build + 1 `persist_disk` + 27 boot, including `shell_relative_cd_no_double_slash`); `python tools/build_os.py --check-golden` reports `30 passed, 0 failed` including `golden_image`; `--build-only --check-golden` stays `3 passed, 0 failed`. The persistent-disk cross-boot round-trip (`echo hi > /etc/ok.txt` on one boot, `cat /etc/ok.txt` on the next) confirms the FAT32 write/read chain (BUG-004 was display-only; the resolved cluster was always correct). Document gates (`check_docs.py`, `doc_version.py --check`, `gen_ai_index.py --check`, `gen_context_map.py --check`, `check_context_budget.py`) re-run green.

## 2026-12-21 — Prompt shows `root@hermes` with a `#` terminator and a `/home/root` default working directory (ADR-0024 / TC-024)

**Scope**: change the shell prompt marker to a conventional UNIX-style root prompt — `root@hermes: ` + path + ` #` (`root@hermes: /home/root #` at boot, `root@hermes: /SUB #` after `cd /SUB`) — and move the default working directory from `/` to `/home/root` (ADR-0024 §2). The batch also corrects the stale boot banner (`Mounted read-only FAT32 volume at /` -> `Mounted FAT32 volume at / (read-write)`) and pre-seeds `/etc`, `/etc/ok.txt` (content `ok`), `/home` and `/home/root` in the root image so `cat /etc/ok.txt` works out of the box.

- `kernel/kernel.mtm`: `shell_loop` now prints `root@hermes: ` + `g_cwd_path` + ` #`; `fat32_mount()` prints `Mounted FAT32 volume at / (read-write)` and then initializes the default working directory by resolving `/home/root` into `g_cwd_cluster` and applying it to `g_cwd_path` (so `pwd`/`echo $PWD` print `/home/root` at boot); the `cwd_apply()` root-separator fix (BUG-004) is retained.
- `tools/fat32_format.py`: pre-seeds the fixtures — `/etc` (directory, cluster 7), `/etc/ok.txt` (file, cluster 8, content `ok`, 8.3 alias `OK.TXT`), `/home` (directory, cluster 9) and `/home/root` (directory, cluster 10, empty) — and updates the FSInfo free count and next-free hint.
- `tools/build_os.py`: every `root ...> ` prompt marker moved to the `root@hermes: ... #` form; the boot anchor becomes `root@hermes: /home/root #`; Boot 15 now anchors with `cd /`, reads the pre-seeded `/etc/ok.txt` and drops the runtime `mkdir /etc` + `echo hi > ok.txt` steps; `ls / | wc` now prints `5 5 44` (two new directories); `pwd`/`echo $PWD` at boot print `/home/root`.
- `tools/golden-images.sha256`: both hashes regenerated — the floppy hash with the kernel bytes (prompt + default working directory + mount message) and the root hash with the new fixtures (INV-08).
- Added `docs/adr/0024-prompt-root-at-hermes-default-cwd.md` (`Accepted`) and amendment notes at the top of `docs/adr/0022-shell-variables-hermes-prompt.md` and `docs/adr/0023-prompt-root-user.md`; registered ADR-0024 in `docs/adr/README.md`; amended FR-02's boot marker and FR-23's acceptance markers (`root@hermes: /home/root #` / `root@hermes: /SUB #`) and FR-21's `ls / | wc` expectation (`5 5 44`) in `docs/requirements.md` and `docs/traceability.md`; updated `docs/high-level-design.md` §24, `docs/testing.md`, `docs/getting-started.md`, `docs/glossary.md`, `docs/plan/roadmap.md` (P14/P16) and `docs/development-status.md`; and added this entry.
- `.ai/task-cards/TC-024-prompt-root-at-hermes-default-cwd.md` (`Done`), `.ai/sessions/SESSION-20261221-10.md`, `.ai/task-cards/INDEX.md` and `.ai/sessions/INDEX.md` (regenerated), `docs/context-map.md` (regenerated).

**Verification**: the full boot-smoke suite passes — `python tools/build_os.py` reports `29 passed, 0 failed` (1 build + 1 `persist_disk` + 27 boot, including `shell_relative_cd_no_double_slash`); `python tools/build_os.py --check-golden` reports `30 passed, 0 failed` including `golden_image`; `--build-only --check-golden` stays `3 passed, 0 failed`. The pre-seeded `/etc/ok.txt` reads back `ok` out of the box. Document gates (`check_docs.py`, `doc_version.py --check`, `gen_ai_index.py --check`, `gen_context_map.py --check`, `check_context_budget.py`) re-run green.

## 2026-12-22 — Shell variable assignment requires double-quoted strings (ADR-0025 / TC-025)

**Scope**: amend ADR-0022 Decision 2 point 1 so a user-variable assignment value is either a double-quoted string (`$a = "OK"`, empty allowed, no escapes) or a bare non-empty decimal literal (`$a = 1`); any other right-hand side prints `set: expected quoted value` and does not assign. The `$PWD`/`$env:` read-only checks, `$name` expansion, the prompt, `pwd`/`exit` and the fixed 16-slot table are unchanged.

- `kernel/kernel.mtm`: `shell_assign` replaces the "value = rest of line" step with a right-hand-side classifier — a leading `"` scans for the next `"` (value = the bytes in between, empty allowed, trailing spaces only), a non-quote run must be non-empty ASCII decimal digits (numeric literal), and anything else prints `set: expected quoted value`; the `$PWD`/`$env:` read-only checks still run first, and the existing `var_find`/table-store path is unchanged.
- `tools/build_os.py`: Boot 13 `shell_vars` moves `$x = hello` -> `$x = "hello"`, adds `$n = 42` (echo `42`) and `$e = ""` (silent), and adds the negatives `$bad = OK` / `$u = "oops` (each `set: expected quoted value`, asserted count 2); Boot 14 `shell_var_table_full` moves `$v{i} = x` -> `$v{i} = "x"` and `$v16 = x` -> `$v16 = "x"`.
- `tools/golden-images.sha256`: floppy hash regenerated to `df976451…ccc2b7` (the root hash is unchanged; no new fixture) — the floppy hash moves with the kernel bytes from the new parser (INV-08).
- Added `docs/adr/0025-shell-assignment-quoted-strings.md` (`Accepted`) and the amendment note at the top of `docs/adr/0022-shell-variables-hermes-prompt.md`; registered ADR-0025 in `docs/adr/README.md`; amended FR-23's description and acceptance markers (quoted/numeric values, `set: expected quoted value`) in `docs/requirements.md` and the decision column in `docs/traceability.md`; updated `docs/high-level-design.md` §24, `docs/testing.md`, `docs/getting-started.md`, `docs/glossary.md`, `docs/plan/roadmap.md` (P16) and `docs/development-status.md`; and added this entry.
- `.ai/task-cards/TC-025-shell-assignment-quoted-strings.md` (`Done`), `.ai/sessions/SESSION-20261222-01.md`, `.ai/task-cards/INDEX.md` and `.ai/sessions/INDEX.md` (regenerated), `docs/context-map.md` (regenerated).

**Verification**: the full boot-smoke suite passes — `python tools/build_os.py` reports `29 passed, 0 failed` (1 build + 1 `persist_disk` + 27 boot, including `shell_vars` and `shell_var_table_full`); `python tools/build_os.py --check-golden` reports `30 passed, 0 failed` including `golden_image`; `--build-only --check-golden` stays `3 passed, 0 failed`. Document gates (`check_docs.py`, `doc_version.py --check`, `gen_ai_index.py --check`, `gen_context_map.py --check`, `check_context_budget.py`) re-run green.

## 2026-12-22 — Kernel multitasking: PIT + round-robin scheduler + context switch + `spawn`/`ps`/`kill` (ADR-0026 / TC-026)

**Scope**: implement P17 per ADR-0026 — a fixed 8-slot kernel-task table with an 8253 PIT channel-0 100 Hz timer driving a preemptive round-robin scheduler, a 15-GPR save/restore context switch, and the `spawn`/`ps`/`kill` shell commands over the `worker`/`busy` demo tasks. User mode, a TSS, per-task address spaces and blocking/synchronization stay out of scope.

- `kernel/kernel.mtm`: `pit_init` programs the 8253 PIT channel 0 (mode 3, divisor 11932, ~100 Hz); `pic_init` unmasks IRQ0 (mask `0xFD` → `0xFC`) with a new IDT gate at vector `0x20`; the `TaskSlot` table (8 slots, `FREE`/`RUNNABLE` states) holds each task's `rsp` and its 4 KiB stack base; `timer_irq_handler` saves the current task's `rsp`, sends the EOI, round-robins to the next `RUNNABLE` slot and returns the next `rsp` in `rax`; `task_spawn` allocates a 4 KiB stack from `pmm_alloc_page`, pre-seeds 15 zero GPRs plus the full 5-qword `iretq` frame (`rip`/`cs`/`rflags`/`rsp`/`ss` — see BUG-005), and marks the slot runnable; `task_kill` frees the stack and marks the slot free; `cmd_spawn`/`cmd_ps`/`cmd_kill` plus the `task_worker` (prints `worker N` five times) and `task_busy` (spins forever) demo tasks.
- `kernel/isr.ttm`: `isr_irq0_stub` saves the 15 GPRs, calls `timer_irq_handler`, swaps `rsp` from the returned `rax`, restores the 15 GPRs and `iretq`.
- `tools/build_os.py`: new Boot 16 `kernel_multitask` check — `ps` shows `0 main running`; `spawn busy` prints `spawn ok id=1` and the shell still answers; `kill 1` prints `kill ok`; `spawn worker` prints `spawn ok id=1` then `worker 0`..`worker 4`; the negatives `spawn` (`spawn: missing name`), `spawn nope` (`spawn: bad name`) and `kill 0` (`kill: bad id`); a final `ps` shows only task 0.
- `tools/golden-images.sha256`: floppy hash regenerated to `9260dcd7…667ce9c` (the root hash is unchanged; no new fixture) — the floppy hash moves with the kernel bytes (INV-08).
- Fixed the worker output atomicity (each `worker N` line is wrapped in `cli()`/`sti()` so a preemption cannot interleave it) and removed the temporary `0xE9` vector debug print from `isr_common_stub`.
- Document sync: `docs/adr/0026-kernel-multitasking-round-robin.md` (0.3, `Accepted`, 5-qword `iretq` context-switch detail), `docs/requirements.md` (FR-24 `Implemented`), `docs/traceability.md` (FR-24 `Implemented` + gaps note), `docs/adr/README.md` (ADR-0026 `Accepted`), `docs/high-level-design.md` (new §25), `docs/testing.md` (Boot 16, counts 30/31), `docs/getting-started.md` (`spawn`/`ps`/`kill`), `docs/glossary.md` (task/scheduler/context-switch/PIT/preemption terms), `docs/plan/roadmap.md` (P17 `done`), `docs/development-status.md` (P17 complete; 26 ADRs/26 cards) and this entry.
- `.ai/task-cards/TC-026-kernel-multitasking-round-robin.md` (`Done`), `.ai/bug-log.md` BUG-005, `.ai/sessions/SESSION-20261222-02.md`, `.ai/task-cards/INDEX.md` and `.ai/sessions/INDEX.md` (regenerated), `docs/context-map.md` (regenerated).

**Verification**: the full boot-smoke suite passes — `python tools/build_os.py` reports `30 passed, 0 failed` (1 build + 1 `persist_disk` + 28 boot, including `kernel_multitask`); `python tools/build_os.py --check-golden` reports `31 passed, 0 failed` including `golden_image`; `--build-only --check-golden` stays `3 passed, 0 failed`. Document gates (`check_docs.py`, `doc_version.py --check`, `gen_ai_index.py --check`, `gen_context_map.py --check`, `check_context_budget.py`) re-run green.

## 2026-12-22 — Shell Tab completion of directory and file names (ADR-0027 / TC-027)

**Scope**: implement P18 per ADR-0027 — line-editor Tab completion of directory and file names, plus the three cross-sector FAT32 directory-entry defects the new check exposed (BUG-006). Command-name completion, variable-name completion and case-insensitive matching stay out of scope.

- `kernel/kernel.mtm`: `scancode_to_ascii` maps the Tab scancode 0x0F to ASCII 9; `shell_loop` dispatches ASCII 9 to `shell_tab_complete`, which extracts the last whitespace-delimited token, splits it at its final `/` into a directory (resolved with `vfs_resolve_path`, or the current directory when the token has no `/`) and a name prefix, then walks that directory with the same VFAT-LFN/8.3 logic as `vfs_list` (checksum-verified LFN assembly, UTF-16LE-to-UTF-8 decode, 8.3 fallback via `fat32_short_name_copy`). A single match is completed in place (directories gain a trailing `/`); multiple matches extend the longest common prefix; with no further prefix the candidates are listed one per line and the prompt plus the unmodified line are redrawn. Matches are capped at 32 in fixed flat tables (`g_comp_names` 4096 bytes at a 128-byte stride, `g_comp_len`/`g_comp_is_dir`/`g_comp_count`); completion never overflows the 120-byte command buffer. New helpers `fat32_short_name_copy`, `shell_complete_collect`, `shell_prompt` and `shell_tab_complete`.
- Cross-sector FAT32 fixes (BUG-006): `fat32_find_free_dir_entry` reset its consecutive-free counter at each sector boundary, so it could not find a free run spanning a sector boundary and left a mid-directory `0x00` terminator that hid everything after the hole (dynamically created `foobar1.txt`/`foobar2.txt` were invisible to `ls`/completion); `lfn_write_entries` and `fat32_create_new` also computed wrong per-entry LBA/offset for entries straddling a sector. All three were rewritten to keep a cross-sector/cross-cluster consecutive-free run and to advance the per-entry LBA/offset by the 32-byte entry stride.
- `tools/build_os.py`: new Boot 17 `shell_tab_complete` check — `cat /HEL<Tab>` completes to `cat /HELLO.TXT` (`Hello Atalanta FAT32!`), `cd /ho<Tab>` completes to `cd /home/` (prompt `root@hermes: /home #`), `ls /aa<Tab><Tab>` lists both `aa1.txt`/`aa2.txt`, and `ls /foo<Tab>` extends the common prefix to `ls /foobar` after creating `foobar1.txt`/`foobar2.txt`; the serial-failure dump was widened 800 -> 8000 bytes.
- `tools/golden-images.sha256`: floppy hash regenerated (`9260dcd7…` -> `1f5af978…`); the root hash is unchanged (`34f54292…`) — the floppy hash moves with the kernel bytes (INV-08).
- Document sync: `docs/adr/0027-shell-tab-completion.md` (0.1, `Accepted`), `docs/requirements.md` (FR-25 `Implemented`), `docs/traceability.md` (FR-25 `Implemented` + gaps note), `docs/adr/README.md` (ADR-0027 `Accepted`), `docs/high-level-design.md` (new §26), `docs/testing.md` (Boot 17, counts 31/32), `docs/getting-started.md` (Tab key), `docs/glossary.md` (Tab completion term), `docs/plan/roadmap.md` (P18 `done`), `docs/development-status.md` (P18 complete; 27 ADRs/27 cards) and this entry.
- `.ai/task-cards/TC-027-shell-tab-completion.md` (`Done`), `.ai/bug-log.md` BUG-006, `.ai/sessions/SESSION-20261222-03.md`, `.ai/task-cards/INDEX.md` and `.ai/sessions/INDEX.md` (regenerated), `docs/context-map.md` (regenerated).

**Verification**: the full boot-smoke suite passes — `python tools/build_os.py` reports `31 passed, 0 failed` (1 build + 1 `persist_disk` + 29 boot, including `shell_tab_complete`); `python tools/build_os.py --check-golden` reports `32 passed, 0 failed` including `golden_image`; `--build-only --check-golden` stays `3 passed, 0 failed`. Document gates (`check_docs.py`, `doc_version.py --check`, `gen_ai_index.py --check`, `gen_context_map.py --check`, `check_context_budget.py`) re-run green.

## 2026-12-22 — Shell Tab completion for slash-less names (BUG-007)

**Scope**: follow-up L0 fix — Tab completion ignored any path with no `/` (e.g. at the root, `cat HEL<Tab>` did nothing) because `shell_tab_complete` derived the name prefix from a `-1`-initialised `last_slash`. No scope change: command-name/variable-name completion and case-insensitive matching stay out of scope.

- `kernel/kernel.mtm`: in `shell_tab_complete`, `name_start` is now initialised to `ws` (the offset just after the last space) and only advanced to `last_slash + 1` when a slash is present, so a slash-less token resolves against the current directory with the correct name prefix.
- `tools/build_os.py`: Boot 17 `shell_tab_complete` gained a no-slash case — `cd /` then `cat HEL<Tab>` completes to `cat HELLO.TXT` and prints `Hello Atalanta FAT32!`; the check now also asserts `"cat HELLO.TXT"` in the serial dump.
- `tools/golden-images.sha256`: floppy hash regenerated (`1f5af978…` -> `bac7ca35…`); the root hash is unchanged (`34f54292…`).
- Document sync: `docs/testing.md` (Boot 17 description gains the no-slash case; version 0.27 -> 0.28), this entry (version 0.34 -> 0.35), `.ai/bug-log.md` BUG-007, `.ai/sessions/SESSION-20261222-04.md`, `.ai/sessions/INDEX.md` (regenerated).

**Verification**: `python tools/build_os.py` -> `31 passed, 0 failed` (including `shell_tab_complete` with the new no-slash case). Document gates re-run green.

## 2026-12-22 — Shell variable assignment accepts a variable reference (ADR-0028 / TC-028)

**Scope**: L2 follow-on to P16 — the assignment right-hand side gains a third legal form, a `$`-prefixed variable reference (`$b = $a`, `$b = $PWD`, `$b = $env:OS`), resolved exactly like `shell_expand` and copied verbatim. `$b = $a` was previously rejected with `set: expected quoted value`; it now works.

- `kernel/kernel.mtm`: `shell_assign` gains a `$`-prefixed right-hand-side branch that scans the reference name, resolves `$env:NAME` via `env_lookup`, `$PWD` via `g_cwd_path`, and otherwise `var_find` in the 16-slot user table; the value is copied verbatim through a `vsrc` source pointer (command buffer / environment table / CWD path / variable table) and measured with `str_len_raw`. An undefined reference prints `var: not found` and assigns nothing; trailing junk after the reference still prints `set: expected quoted value`.
- `tools/build_os.py`: Boot 13 `shell_vars` gains `$b = $x`/`echo $b` (`hello`), `$c = $n`/`echo $c` (`42`), `$d = $PWD`/`echo $d` (`/home/root`), `$os = $env:OS`/`echo $os` (`Matum x64 OS`) and `$miss = $nope` (`var: not found`); the `var: not found` count moves 2 -> 3.
- `tools/golden-images.sha256`: floppy hash regenerated (`bac7ca35…` -> `95285b13…`); the root hash is unchanged (`34f54292…`).
- Document sync: `docs/adr/0028-shell-assignment-variable-reference.md` (0.1, `Accepted`), amendment notes in `0022`/`0025`, `docs/adr/README.md` index row, FR-23 (requirements + traceability), `high-level-design.md` §24, `testing.md`, `getting-started.md`, `glossary.md`, `plan/roadmap.md` P16, `development-status.md` (28 ADRs/28 cards), this entry, `context-map.md` (regenerated), `.ai/task-cards/TC-028-*.md` (new) and `.ai/sessions/SESSION-20261222-05.md` plus the two regenerated `.ai` indexes.

**Verification**: `python tools/build_os.py` -> `31 passed, 0 failed` (including `shell_vars` with the reference cases). Document gates re-run green.
## 2026-12-22 — Atomic spawn confirmation output (BUG-008)

**Scope**: follow-up L0 fix — the Boot 16 `kernel_multitask` check failed intermittently on a first-round build because `cmd_spawn` printed `spawn ok id=<id>\n` as three separate calls with interrupts enabled after marking the new task runnable; a 100 Hz PIT tick could preempt the shell mid-line and interleave the worker's first output, so the marker assertions (`spawn ok id=1` / `worker 0..4`) failed nondeterministically. No scope change.

- `kernel/kernel.mtm`: `cmd_spawn` now wraps the `spawn ok id=<id>\n` confirmation in `cpu_cli()`/`cpu_sti()` so it is emitted atomically, matching the idiom `task_worker` already uses for its own output.
- `tools/golden-images.sha256`: floppy hash regenerated (`95285b13…` -> `92a22883…`); the root hash is unchanged (`34f54292…`).
- Document sync: this entry (version 0.36 -> 0.37), `.ai/bug-log.md` BUG-008, `.ai/sessions/SESSION-20261222-06.md`, `.ai/sessions/INDEX.md` (regenerated), `.ai/handoff-practices.md` (new atomic-console-output pitfall).

**Verification**: `python tools/build_os.py --check-golden` -> `32 passed, 0 failed` (including `kernel_multitask` and `golden_image`) across repeated runs; the floppy hash reproduces across a second build. Document gates re-run green.

## 2026-12-22 — Shell command-name Tab completion (ADR-0029 / TC-029)

**Scope**: L2 follow-on to P18 — Tab completion now completes a built-in command name when the cursor is on the first whitespace-delimited token of the line (ADR-0029 §2). Variable-name completion and case-insensitive matching stay out of scope.

- `kernel/kernel.mtm`: added `shell_command_names()` (the single static space-separated command list) and `shell_command_collect()` (populates the existing `g_comp_names`/`g_comp_len`/`g_comp_is_dir`/`g_comp_count` tables from that list, with `g_comp_is_dir[i] = 0` so commands gain no trailing `/`); refactored `help` to print `shell_command_names()` so the completion list and the help list share one source of truth. `shell_tab_complete` gained a command-position branch — when the token under the cursor is the first whitespace-delimited token (`ws == 0`) and contains no `/`, it completes a command name; otherwise it falls through to the existing directory/file completion path unchanged (single match, common-prefix extension, candidate listing, 32-entry cap, no buffer overflow).
- `tools/build_os.py`: Boot 17 `shell_tab_complete` gained the command cases — `hel<Tab>` completes to `help` (Enter prints `Commands: help clear`), `in<Tab>` completes to `info` (Enter prints `Matum x64 OS | Long Mode`), and `s<Tab><Tab>` lists the `santest`/`spawn` candidates (Enter on the uncompleted `s` prints `Unknown command: s`).
- `tools/golden-images.sha256`: floppy hash regenerated (`92a22883…` -> `1b4c8cad…`); the root hash is unchanged (`34f54292…`) — the floppy hash moves with the kernel bytes (INV-08).
- Document sync: `docs/adr/0029-shell-command-name-completion.md` (0.1, `Accepted`), `docs/adr/README.md` index row, FR-26 `Implemented` in `docs/requirements.md`/`docs/traceability.md`, `docs/high-level-design.md` §27, `docs/testing.md` (Boot 17 command cases), `docs/getting-started.md` (Tab key), `docs/glossary.md` (Tab completion term), `docs/plan/roadmap.md` P18, `docs/development-status.md` (29 ADRs/29 cards), this entry, `context-map.md` (regenerated), `.ai/task-cards/TC-029-shell-command-name-completion.md` (`Done`), and the two regenerated `.ai` indexes.

**Verification**: `python tools/build_os.py --check-golden` -> `32 passed, 0 failed` (including `shell_tab_complete` with the command-name cases and `golden_image`); the floppy hash reproduces across a second build and the root hash is unchanged. Document gates re-run green.

## 2026-12-23 — P19 planning: shell variable-name Tab completion (session `.ai/sessions/SESSION-20261223-01.md`)

Planning batch only; no implementation code was written. Goal: lay the P19 groundwork per ADR-0027 §5 / ADR-0029 §4 — variable-name Tab completion, the remaining deferred P18 item — as ADR-0030 `Proposed`, TC-030 `Draft` and the supporting document sync, awaiting the owner's acceptance/confirmation before any kernel or test code.

**Documents added**:

- `docs/adr/0030-shell-variable-name-completion.md` (version 0.1, `Proposed`, L2): records the decision that on Tab, when the current name component begins with `$`, `shell_tab_complete` calls a new `shell_var_collect` before the command-position and directory/file branches; the collector fills the existing fixed completion tables with `$PWD` (via `g_cwd_path`), `$env:OS`/`$env:ARCH`/`$env:SHELL` (via `env_lookup`) and the ≤16 `$name` user variables from `g_var_name`, with case-sensitive byte-wise matching identical to `var_find`/`env_lookup`/`shell_expand` and the shared single-match/common-prefix/candidate-list paths unchanged. Rejects completing variable values, reusing the directory walk, a generic dictionary framework and case-insensitive matching.
- `.ai/task-cards/TC-030-shell-variable-name-completion.md` (`Draft`, L2): the five-element design proposal, file whitelist, non-goals, and the `shell_tab_complete` variable-case boot-smoke test plan (red/green phases).

**Documents synchronized**:

- `docs/adr/README.md`: added the ADR-0030 row (`Proposed`).
- `docs/plan/roadmap.md`: added the P19 phase (`planned`) with its task group, acceptance criteria and exit conditions; sequencing rules renumbered to §20.
- `docs/requirements.md`: added FR-27 (`Not started`).
- `docs/traceability.md`: added the FR-27 row (`Not started`) and the planned gap note.
- `docs/glossary.md`: extended the Tab completion term with variable-name completion (ADR-0030).
- `docs/development-status.md`: snapshot updated to P19-planned (phase line, `Planned`/`Deferred` lists, documents, next steps, open items, key numbers: 27 FR, 30 ADRs, 30 task cards).
- `docs/development-log.md`: this entry.
- `.ai/sessions/SESSION-20261223-01.md` (new), `.ai/task-cards/INDEX.md` and `.ai/sessions/INDEX.md` (regenerated), `docs/context-map.md` (regenerated).

**Verification**: the document gates (`check_docs.py`, `doc_version.py --check`, `gen_ai_index.py --check`, `gen_context_map.py --check`, `check_context_budget.py`) re-run green; no boot-smoke or golden-image check was run because no code changed (planning only). Implementation starts only after the owner accepts ADR-0030 and confirms TC-030.

## 2026-12-23 — P19 implementation: shell variable-name Tab completion (ADR-0030 / TC-030)

Implementation batch for P19, after the owner accepted ADR-0030 and confirmed TC-030. Red phase first: `tools/build_os.py` Boot 17 `shell_tab_complete` gained the five variable cases (which fail against the pre-P19 kernel), then the kernel change landed green.

**Code and test changes**:

- `kernel/kernel.mtm`: added `shell_var_collect(prefix, prefix_len)`, which fills the existing fixed completion tables with `$PWD` (via `g_cwd_path`), `$env:OS`/`$env:ARCH`/`$env:SHELL` (via `env_lookup`) and the ≤16 `$name` user variables from `g_var_name`, storing each candidate with a leading `$` and `g_comp_is_dir = 0`, with case-sensitive byte-wise matching identical to `var_find`/`env_lookup`/`shell_expand` and the shared 32-entry/120-byte caps. `shell_tab_complete` gained a first branch: when `name_n >= 1` and `g_cmd[name_start] == '$'` (36), it calls `shell_var_collect` and returns, leaving the command-position and directory/file branches untouched.
- `tools/build_os.py`: Boot 17 `shell_tab_complete` extended with `$color = "red"` and `$count = "7"` (silent), `echo $P<Tab>` → `echo $PWD`, `echo $env:O<Tab>` → `echo $env:OS`, `echo $colo<Tab>` → `echo $color`, and `echo $c<Tab><Tab>` (extends `$c` to `$co`, lists `$color`/`$count`); the existing command-name and directory/file cases unchanged.
- `tools/golden-images.sha256`: floppy hash regenerated (root hash unchanged; INV-08).

**Documents synchronized**: ADR-0030 `Accepted`; TC-030 `Done` (acceptance and document-sync checkboxes ticked, actual changes recorded) and TC-029 finalized to `Done`; `docs/requirements.md` FR-27 → `Implemented`; `docs/traceability.md` FR-27 row + Gaps note; `docs/plan/roadmap.md` P19 → `done`; `docs/high-level-design.md` §28; `docs/testing.md` Boot 17 row + boot-smoke round; `docs/getting-started.md` Tab completion description; `docs/development-status.md` snapshot (phase line, planned list → none, documents, key numbers: 30 ADRs Accepted, 30 task cards Done); this entry; `.ai/task-cards/INDEX.md`/`.ai/sessions/INDEX.md` and `docs/context-map.md` regenerated.

**Verification**: `python tools/build_os.py --check-golden` → 32 checks passed (0 failed), including `golden_image` and the extended `shell_tab_complete`; the document gates (`check_docs.py`, `doc_version.py --check`, `gen_ai_index.py --check`, `gen_context_map.py --check`, `check_context_budget.py`) re-run green.

## 2026-12-23 — Auto-configure cross-platform git hooks and CI parity (TC-032)

**Scope**: developer-experience tooling improvement modeled on Tatum `TC-412` (`e1f62014`) so fresh clones on Windows, Linux, and macOS activate `.githooks/pre-commit` automatically without external dependencies (`INV-05`, `INV-08`).

- `CMakeLists.txt`: added `ATALANTA_INSTALL_GIT_HOOKS` (default `ON`) to set local `core.hooksPath = .githooks` during configure when `.git` exists (including `git worktree` checkouts), `CI` is unset, `Git` is found, and `core.hooksPath` is currently unset; custom settings are preserved and existing `.githooks` stays silent.
- `tools/setup_hooks.py` (new): added a Python 3 standard-library bootstrap/verification script (`--check`, `--force`, `--repo`) for doc-only and `tools/build_os.py`-only workflows.
- `.github/workflows/ci.yml`: added `python tools/check_context_budget.py --boot` to the `gates` job for parity with `.githooks/pre-commit`.
- Synchronized `docs/operations.md`, `CONTRIBUTING.md`, `tools/README.md`, `docs/development-status.md`, this entry, `TC-032` (`Done`), `SESSION-20261223-02`, and regenerated `.ai/task-cards/INDEX.md`, `.ai/sessions/INDEX.md`, and `docs/context-map.md`.

**Verification**: 6/6 isolated temp git repo + `git worktree` cases passed (unset → `.githooks`, custom preserved, `-DATALANTA_INSTALL_GIT_HOOKS=OFF` skipped, `CI=true` skipped, worktree `.git` file, `setup_hooks.py` `--check`/default/warn/`--force`); main-repo `cmake` + `ctest` passed 6/6 document gates; all pre-commit gates (`check_docs.py`, `gen_test_docs.py --check`, `doc_version.py --check`, `gen_ai_index.py --check`, `check_context_budget.py`, `check_context_budget.py --boot`, `gen_context_map.py --check`) passed.

## 2026-12-23 — Linux build-driver toolchain resolution finalized (ADR-0031 / TC-031)

Wrap-up batch for TC-031, whose `tools/build_os.py` change landed earlier in `93f567a` (`feat(build): resolve Linux suffix-less toolchain paths`). No new kernel/imaging code; this batch finalizes the card and its evidence, leaving ADR-0031 `Proposed` and NFR-04 `Deferred` (end-to-end Linux build still blocked on the Matum `x64-freestanding` port, ADR-0031 phasing B).

**Changes**:

- `tools/build_os.py` (landed in `93f567a`): the `MATUMC`, `TATUM` and `TATUM_LINK` `find_exe` candidate lists gained the extension-less Linux/macOS sibling paths (`../matum/build/matumc`, `../matum/build-release/matumc`, `../tatum/build-release/bin/Release/tatum` and `tatum-link`, `../tatum/build/bin/Debug/tatum` and `tatum-link`) appended after the `.exe` entries, so Windows still resolves the `.exe` entries first (INV-08) and Linux/macOS resolve the suffix-less entries; no control-flow change and no new dependency (INV-05).

**Documents synchronized**: TC-031 `Draft` → `Done` (acceptance and document-sync boxes ticked, actual changes recorded); `docs/development-status.md` snapshot (Planned line, open-item row and key numbers now 32 task cards `Done`); this entry; `.ai/task-cards/INDEX.md`/`.ai/sessions/INDEX.md` and `docs/context-map.md` regenerated. ADR-0031 stays `Proposed` (owner acceptance and Matum M1-M3 still pending) and NFR-04 stays `Deferred`.

**Verification**: `python tools/build_os.py --check-golden` → 32 checks passed (0 failed), including `golden_image` (root hash unchanged; INV-08); the document gates (`check_docs.py`, `gen_test_docs.py --check`, `doc_version.py --check`, `gen_ai_index.py --check`, `check_context_budget.py`, `check_context_budget.py --boot`, `gen_context_map.py --check`) re-run green. End-to-end Linux build remains deferred to Matum M1-M3 (ADR-0031 phasing B).
## 2026-12-23 — Kernel heap allocator (ADR-0033 / TC-033)

**Scope**: implement the P20 general-purpose kernel heap per ADR-0033 — `heap_init()`, `kmalloc(size)` and `kfree(ptr)` plus a deterministic `heap` self-test shell command, backed by the PMM with a first-fit boundary-tag free list.

- `kernel/kernel.mtm`: added `heap_init`, `kmalloc`, `kfree` and `heap_self_test` and registered the `heap` command. The allocator is a first-fit free list in ascending address order (INV-04) with 16-byte alignment, a 16-byte header (a size with a low-bit used/free flag, a magic guard word `0x48454150` and a `next` link) plus an 8-byte mirrored size footer, immediate forward/backward coalescing on free, and on-demand 4 KiB arena growth mapped with `vmm_map_page`. `kmalloc` returns null on PMM exhaustion; `kfree(NULL)` is a no-op; a double free or a corrupted magic trips the guard panic `PANIC code=144 desc=kfree: double free` (INV-06, ADR-0009). Fixed the alignment-mask constant to use `~cast(u64, N)` instead of a sign-overflowing hex literal, and removed the temporary debug output.
- `tools/build_os.py`: added the Boot 18 `heap_self_test` check (drives `heap` over COM1 and asserts the deterministic transcript plus the double-free panic).
- `tools/golden-images.sha256`: regenerated the `atalanta-floppy.img` hash (INV-08).

**Documents synchronized**: `docs/requirements.md` (FR-28, version 0.39 → 0.40); `docs/traceability.md` (FR-28 row and tracking note, version 0.39 → 0.40); `docs/high-level-design.md` (§29 ADR-0033 plus component rows, version 0.30 → 0.31); `docs/adr/0033-kernel-heap-allocator.md` (`Accepted`); `docs/development-status.md` (P20 snapshot, version 0.43 → 0.44); this entry; `TC-033` (`Done`); `SESSION-20261223-05`; and regenerated `.ai/task-cards/INDEX.md`, `.ai/sessions/INDEX.md` and `docs/context-map.md`.

**TDD evidence**: the Boot 18 `heap_self_test` step was added first (red: `heap` is not yet a command, so the transcript marker never appears) and passed after implementation (green), matching the card's red/green plan.

**Verification**: `python tools/build_os.py --check-golden` → 33 checks passed (0 failed), including `heap_self_test` and `golden_image`; the document gates (`check_docs.py`, `gen_test_docs.py --check`, `doc_version.py --check`, `gen_ai_index.py --check`, `check_context_budget.py`, `check_context_budget.py --boot`, `gen_context_map.py --check`) re-run green.

## 2026-12-23 — Replace build.sh with cross-platform Python build entry (TC-034)

**Scope**: unify Atalanta's CMake/CTest build helper with Tatum `TC-415` (`f7f2bf7c`) by replacing the legacy POSIX `tools/build.sh` with a Python 3 standard-library `tools/build.py` driving the Ninja single-config presets in `CMakePresets.json` (`INV-05`, `INV-08`).

- `tools/build.py` (new): added cross-platform Python 3 stdlib entry point (`-c/--config debug|release|both`, `-t/--target`, `-j/--jobs`, `-d/--dir`, `--test`) that clears proxy/`PYTHONPATH` variables, auto-locates `cmake`/`ctest`/`ninja` (including Visual Studio bundled tools via `vswhere.exe` on Windows), and drives `build/debug` and `build/release` Ninja presets.
- `tools/build.sh` (deleted): removed legacy POSIX shell helper superseded by `tools/build.py`.
- Synchronized `docs/operations.md` (0.8 → 0.9), `docs/index.md` (0.4 → 0.5), `CONTRIBUTING.md`, `tools/README.md`, `docs/development-status.md` (0.44 → 0.45), this entry (0.43 → 0.44), `TC-034` (`Done`), `SESSION-20261223-06`, and regenerated `.ai/task-cards/INDEX.md`, `.ai/sessions/INDEX.md`, and `docs/context-map.md`.

**Verification**: `python tools/build.py -c both --test` passed 6/6 CTest document gates on both `debug` (`build/debug`) and `release` (`build/release`); negative CLI check (`-c both -d ...`) exited 2; all pre-commit gates (`check_docs.py --selftest`, `gen_test_docs.py --check`, `doc_version.py --check`, `gen_ai_index.py --check`, `check_context_budget.py`, `check_context_budget.py --boot`, `gen_context_map.py --check`) passed.

## 2026-12-24 — Ring-3 user-mode privilege infrastructure (ADR-0034 / TC-035)

**Scope**: implement the P21 ring-3 privilege boundary per ADR-0034 — a TSS whose `RSP0` points at a per-task kernel stack, a kernel-owned GDT adding ring-3 code/data segments, a DPL-3 `int 0x80` system-call gate with a minimal `putstr`/`exit` surface, and the built-in ring-3 `hello` demo task.

- `kernel/kernel.mtm`: added `g_tss`/`g_task_ustack`, `gdt_init`, `idt_set_gate_user`, `syscall_dispatch`, `vmm_mark_user_2m`, `task_hello` and `task_seed_user`, and extended `cmd_spawn`/`cmd_kill`/`kernel_main`. `gdt_init` builds a kernel-owned GDT (kernel code/data `0x08`/`0x10`, long-mode code `0x18`, ring-3 code `0x20`/data `0x28`, TSS descriptor `0x30`), loads it with `lgdt` and `ltr 0x30`; `idt_set_gate_user` installs a DPL-3 gate (type `0xEE`) at vector `0x80`; `syscall_dispatch` keys on `rax` (`0` = `putstr(RDI)` via `kputs`, `1` = `exit` freeing the slot plus its kernel + user stacks); `task_seed_user` seeds a ring-3 frame (`cs=0x23`, `ss=0x2B`, `rflags=0x202`, user `rip`/`rsp`); `cmd_spawn` allocates a second 4 KiB user stack and points `TSS.RSP0` at the kernel-stack top for `hello`; `vmm_mark_user_2m` sets the 2 MiB `U/S` PDE bit for the user code/stack pages.
- `kernel/isr.ttm`: added `lgdt_load`/`ltr_load`, `isr_syscall_stub`/`isr_syscall_addr`, and the `syscall_putstr`/`syscall_exit` ring-3 thunks. `isr_syscall_stub` saves 15 GPRs, passes the frame pointer (RCX) to `syscall_dispatch`, swaps RSP to the returned frame and `iretq`s back; `syscall_putstr`/`syscall_exit` bridge the Win64 RCX-first calling convention to the RDI-first `int 0x80` ABI.
- `tools/build_os.py`: added the Boot 19 `ring3_hello` check (`spawn hello` → `spawn ok id=1`, reads `hello from ring 3`, `ps` lists only `0 main running`, `halt`); restored the `--frontend=lang` argument on the `mbr`/`loader`/`isr` Tatum calls.
- `tools/golden-images.sha256`: regenerated the `atalanta-floppy.img` hash (INV-08); the root image hash is unchanged.

**Documents synchronized**: `docs/requirements.md` (FR-29, version 0.41 → 0.42); `docs/traceability.md` (FR-29 row and tracking note, version 0.41 → 0.42); `docs/high-level-design.md` (§30 ADR-0034 plus component rows, version 0.31 → 0.32); `docs/testing.md` (Ring-3 user mode test row plus counts, version 0.31 → 0.32); `docs/getting-started.md` (`spawn hello` command, version 0.13 → 0.14); `docs/development-status.md` (P21 snapshot, version 0.45 → 0.46); this entry; `TC-035` (`Done`); `SESSION-20261224-01`; and regenerated `.ai/task-cards/INDEX.md`, `.ai/sessions/INDEX.md` and `docs/context-map.md`.

**TDD evidence**: the Boot 19 `ring3_hello` step was added first (red: `spawn hello` never prints `hello from ring 3`) and passed after implementation (green), matching the card's red/green plan.

**Verification**: `spawn hello` prints `hello from ring 3` through the `int 0x80` `putstr` syscall, then `ps` shows the `hello` task gone; the document gates (`check_docs.py`, `gen_test_docs.py --check`, `doc_version.py --check`, `gen_ai_index.py --check`, `check_context_budget.py`, `check_context_budget.py --boot`, `gen_context_map.py --check`) re-run green.

## 2026-12-24 — Ring-3 per-process address spaces (ADR-0035 / TC-036)

**Scope**: implement the P22 Batch B per-process address-space isolation per ADR-0035 — per-task page tables sharing a supervisor-only kernel mapping under `PML4[0]` and mapping only the task's own `U/S` user code/stack under `PML4[1]`, `CR3` + `TSS.RSP0` switching in the scheduler, and removal of the Batch A temporary 2 MiB `U/S` marking.

- `kernel/kernel.mtm`: added `g_task_cr3[8]`, `vmm_new_table`/`vmm_free_table` and `load_cr3` wiring; generalized `vmm_map_page`/`vmm_unmap_page`/`vmm_lookup_pte` with a `root` (CR3) parameter so they no longer hardcode the loader's `0x90000`/`0x91000`/`0x92000`; removed `vmm_mark_user_2m` and cleared the temporary `U/S` bits on `PML4[0]`/`PDPT[0]`/the affected `PD` entries so the shared kernel tables are supervisor-only again; `timer_irq_handler` loads `CR3 = g_task_cr3[next]` and, when the incoming task is ring 3, writes `TSS.RSP0 = g_task_stack[next] + 4096`; `syscall_dispatch`'s `exit` path loads `CR3 = 0x90000`; `cmd_spawn` allocates a private `PML4`/`PDPT`/`PD` for `hello`, maps its 4 KiB user code (`0x8000000000`) and user stack (`0x8000001000`) with `U/S` set, and copies the built-in machine-code blob; `cmd_kill` releases the per-task table frames.
- `kernel/isr.ttm`: added the `load_cr3` assembly helper (mirroring `lgdt_load`/`ltr_load`).
- `tools/build_os.py`: added the Boot 20 `per_task_pagetable` self-test (asserts the per-task table maps the kernel supervisor-only and only the owner's code/stack user-accessible), while `ring3_hello` and `kernel_multitask` stay unchanged.
- `tools/golden-images.sha256`: regenerated the `atalanta-floppy.img` hash (INV-08); the root image hash is unchanged.

**Documents synchronized**: `docs/requirements.md` (FR-30, version 0.43 → 0.44); `docs/traceability.md` (FR-30 row and tracking note, version 0.43 → 0.44); `docs/high-level-design.md` (§31 ADR-0035 plus component rows, version 0.32 → 0.33); `docs/testing.md` (Ring-3 per-process address spaces test row plus counts, version 0.32 → 0.33); `docs/getting-started.md` (`spawn hello` per-task address space, version 0.14 → 0.15); `docs/glossary.md` (`task`/`context switch`/`per-task address space` entries, version 0.27 → 0.28); `docs/plan/roadmap.md` (P20/P21/P22 sections, version 0.38 → 0.39); `docs/development-status.md` (P22 snapshot, version 0.46 → 0.47); this entry; `TC-036` (`Done`); `SESSION-20261224-02`; and regenerated `.ai/task-cards/INDEX.md`, `.ai/sessions/INDEX.md` and `docs/context-map.md`.

**TDD evidence**: the Boot 20 `per_task_pagetable` step was added first (red: the isolation marker never appears before the per-task table machinery exists) and passed after implementation (green), matching the card's red/green plan.

**Verification**: `python tools/build_os.py` → 34 checks passed (0 failed) including `per_task_pagetable`, `ring3_hello` and `kernel_multitask`; `python tools/build_os.py --check-golden` after regenerating the floppy golden image; the document gates (`check_docs.py`, `gen_test_docs.py --check`, `doc_version.py --check`, `gen_ai_index.py --check`, `check_context_budget.py`, `check_context_budget.py --boot`, `gen_context_map.py --check`) re-run green.

## 2026-12-24 — Windows-style process/thread model with W^X/NX (ADR-0036 / TC-037)

**Scope**: implement the P23.1 Windows NT process/thread split per ADR-0036 §2.1/§2.5 — replace the flat 8-slot task table with a fixed process table plus a fixed thread table using `CreateProcess`/`CreateThread` semantics (no `fork`, no copy-on-write, no frame reference counting), switch `CR3` per process / `TSS.RSP0` per thread in the scheduler, and enforce W^X/NX (`EFER.NXE` plus the NX PTE bit).

- `kernel/kernel.mtm`: replaced the flat `g_task_*` table with a fixed 4-slot process table (`g_proc_used`/`g_proc_cr3`/`g_proc_code`/`g_proc_cwd`/`g_proc_name`) and a fixed 8-slot thread table (`g_thread_used`/`g_thread_rsp`/`g_thread_stack`/`g_thread_ustack`/`g_thread_proc`/`g_thread_name`) plus `g_cur_cr3`; added `proc_thread_count`/`proc_teardown`; `timer_irq_handler` round-robins threads and loads `CR3` (through `load_cr3`) only when the next thread belongs to a different process, writing `TSS.RSP0` per thread; `cmd_spawn` distinguishes kernel threads (`busy`/`worker`, process 0) from a ring-3 process + primary thread (`hello`, private page table + code image) with a `spawn: process table full` path; `cmd_kill`/`syscall_dispatch` free a thread's stacks and call `proc_teardown` when the thread was the last of its process; `proctest_self_test` maps code `U/S + R` (NX clear) and stack `U/S + R/W + NX` and asserts ownership, thread counting and last-thread teardown. During bring-up, two NX-bit constants written as `cast(u64, 0x8000000000000000)` were saturated by the compiler to `0x7FFFFFFFFFFFFFFF`, causing a `#GP`; they are now `cast(u64, 1) << cast(u64, 63)`, and the self-test frees its partially-registered resources before asserting.
- `boot/loader.ttm`: enabled `EFER.NXE` (bit 11) alongside `EFER.LME` (bit 8) — the hardware prerequisite for the NX PTE bit.
- `tools/build_os.py`: added the Boot 21 `process_thread` self-test (`proctest` → `process/thread: OK`).
- `tools/golden-images.sha256`: regenerated the `atalanta-floppy.img` hash (INV-08); the root image hash is unchanged.

**Documents synchronized**: `docs/requirements.md` (FR-31, version 0.44 → 0.45); `docs/traceability.md` (FR-31 row and tracking note, version 0.44 → 0.45); `docs/high-level-design.md` (§32 ADR-0036 plus the process/thread model component row, version 0.33 → 0.34); `docs/testing.md` (process/thread model test row plus counts, version 0.33 → 0.34); `docs/getting-started.md` (`spawn` process/thread semantics, version 0.15 → 0.16); `docs/glossary.md` (`process`/`thread`/`NX`/`W^X` entries plus updated task/scheduler/context-switch/`spawn`/`ps`/`kill` entries, version 0.28 → 0.29); `docs/plan/roadmap.md` (P23.1 done, P23.2 remains planned, version 0.40 → 0.41); `docs/development-status.md` (P23.1 snapshot, version 0.48 → 0.49); this entry; `TC-037` (`Done`); `SESSION-20261224-03`; and regenerated `.ai/task-cards/INDEX.md`, `.ai/sessions/INDEX.md` and `docs/context-map.md`.

**TDD evidence**: the Boot 21 `process_thread` step was added first (red: the `proctest` command does not exist before the process/thread tables are implemented) and passed after implementation (green), matching the card's red/green plan.

**Verification**: `python tools/build_os.py` → 35 checks passed (0 failed) including `process_thread`, `ring3_hello`, `kernel_multitask` and `per_task_pagetable`; `python tools/build_os.py --check-golden` after regenerating the floppy golden image; the document gates (`check_docs.py`, `gen_test_docs.py --check`, `doc_version.py --check`, `gen_ai_index.py --check`, `check_context_budget.py`, `check_context_budget.py --boot`, `gen_context_map.py --check`) re-run green.

## 2026-12-25 — KEX validation and address-space loading (TC-038, in progress)

The owner approved the 72-byte header and a dedicated ABI flag. KEX-FORMAT now specifies bit 5, CRC-32/IEEE and the static entry ABI. The kernel validates the load view and maps synthetic images with owned frames, W^X/NX, zero-fill and an initial stack. The existing hello remains in use until Tatum emits KEX and the syscall fast path is integrated.

The new `kex_validation` check failed before implementation (35 passed, 1 failed) and passed afterward (36 passed, 0 failed). The floppy hash was regenerated from the built image; the root hash is unchanged.

## 2026-12-25 — Static KEX execution and syscall fast path (TC-038)

Built the hello program with Matum and Tatum, embedded the resulting KEX in the kernel object, and integrated the loader with spawn. The kernel enters crt0 and returns through SYSRET for putstr; exit switches to the saved scheduler frame. The interrupt gate remains available during transition.

The integration red run had 36 passed and 1 failed; the green run had 37 passed and 0 failed. The linked-image self-test checks RX/R/RW permissions, BSS zero-fill and stack NX. The floppy hash was regenerated. TC-038's reference to an unstarted FR-31 conflicts with the existing implemented process/thread requirement and ADR-0036's obligation to add a new FR. The owner continued with the recommended new requirement identifier. FR-32 now covers the KEX and syscall increment; FR-31 retains the process/thread definition.

The requirement, traceability, design, glossary, roadmap and getting-started documents are synchronized. The golden check passed 38 checks with 0 failures, and Debug and Release each passed 6 CTest cases.

## 2026-12-25 — User pointer validation decision pending (TC-039)

The security document still states that the kernel has no privilege boundary, in conflict with the accepted ring-3 decisions. Review stopped before implementation. ADR-0037 and TC-039 record the proposed validation contract and await owner review. See SESSION-20261225-05.

## 2026-12-25 — User string validation (TC-039)

The owner accepted ADR-0037 and confirmed TC-039. The kernel checks user permissions at every paging level and copies at most 4096 bytes before output. Invalid addresses return -14 and missing terminators return -36 without output. FR-33 and the security boundary description are synchronized.

The red boot run had 37 passed and 1 failed at `putstr_validation`. The final Golden run passed 39 checks, and Debug and Release each passed 6 CTest cases. The floppy Golden was regenerated. See SESSION-20261225-06.

## 2026-12-25 — P24: Disk KEX loading and Hermes `start` (ADR-0038 / TC-040)

**Scope**: implement ADR-0038 / TC-040 — seed static KEX v2 executables into `atalanta-root.img`, load them through a bounded heap-backed VFS read, populate real `argc`/`argv` on the `crt0` initial stack, and expose the Windows-style asynchronous `start <path> [args...]` command in Hermes while keeping `int 0x80`.

- `tools/fat32_format.py`: added a deterministic `/bin` directory (cluster 11) seeded with `/bin/hello.kex`, `/bin/args.kex` and the 262145-byte rejection fixture `/bin/TOOLARGE.BIN`; the formatter now accepts ordered `(name, payload)` pairs and assigns cluster chains from cluster 12 with matching FAT entries, FSInfo counts and root entry.
- `tools/build_os.py`: compiles `hello` and a new `args` Matum program to static KEX v2 (`compile_user_kex`) and seeds them into the root image; added Boot 22 `kex_disk_exec` asserting `start /bin/hello.kex`, `start /bin/args.kex alpha beta` (`argc=3 argv: /bin/args.kex alpha beta`), the `start: missing path`/`file not found`/`not a file`/`file too large`/`invalid image`/`too many arguments` rejection paths, and `ps` reclamation; updated the Boot 11 `ls / | wc` expectation from `5 5 44` to `6 6 48` because `/bin` is now in the root.
- `kernel/kernel.mtm`: added `vfs_read_file_alloc` (regular file 1..262144 bytes, `kmalloc` buffer, cluster-chain read, stable status), extended `kex_load_process` with NUL-terminated argument strings and a 16-byte-aligned `[argc, argv..., 0, 0, auxv..., 0, 0]` initial stack on the top user stack page, and added `cmd_start` plus the `start` command name (packed `g_start_args[128]`, up to 16 argument words, `start ok id=<tid>` emitted atomically under `cpu_cli`/`cpu_sti`).
- `tools/golden-images.sha256`: updated both hashes (`d6b6d2a8…` floppy, `3bc53712…` root). Deviation: `tools/build_os.py` has no `--update-golden` flag; the measured hashes were written to the manifest and verified with `--check-golden`.
- Synced `docs/adr/0038-disk-kex-loading-and-hermes-exec.md` (renamed from `exec` to `start`, `Accepted`), `docs/adr/README.md`, `docs/plan/roadmap.md` (§24 aligned to ADR-0038 and marked complete), `docs/requirements.md` (FR-34), `docs/traceability.md`, `docs/high-level-design.md` §33, `docs/testing.md`, `docs/development-status.md`, `TC-040` (`Done`) and this log.

**Verification**: TDD red phase — with the new `kex_disk_exec` check and pre-change kernel, `python tools/build_os.py` reported `38 passed, 1 failed` (`[FAIL] kex_disk_exec`; `Unknown command: start ...`). Green phase — `python tools/build_os.py --check-golden` reported `40 passed, 0 failed` (default `39 passed, 0 failed`: 1 build + 1 `persist_disk` + 37 boot), including `kex_disk_exec` and `golden_image`; `--build-only --check-golden` stays `3 passed, 0 failed`. Determinism: repeated builds reproduce `d6b6d2a8afec99d08d95d51a798c2477bf26ab13cfa7e3a3700f5f3ce8b88d00` (floppy) and `3bc5371202cefe1833af0813301e3a3c995db698b7340b7966a4e9a9991e0b5b` (root). Document gates re-run green.

## 2026-12-25 — E1: Kernel module split and legacy cleanup (TC-041 / L1)

**Scope**: begin the E1 engineering-health slot between P24 and P25 by proving a multi-object Matum/Tatum kernel build and closing RISK-03, with no runtime behavior change.

- `kernel/console.mtm` (new): COM1 serial + VGA text driver (`serial_init`/`serial_putc`/`serial_has_rx`/`serial_getc`/`vga_clear`/`vga_putc` exported; `vga_set_cursor`/`vga_scroll` local) and `g_vga_row`/`g_vga_col`, moved verbatim from `kernel/kernel.mtm`.
- `kernel/heap.mtm` (new): boundary-tag heap allocator (`heap_init`/`kmalloc`/`kfree`/`heap_self_test` exported) and `g_heap_*`, moved verbatim; calls exported `pmm_alloc_page`/`pmm_free_page`/`vmm_map_page`/`guard`/`kputs`.
- `kernel/ata.mtm` (new): ATA PIO driver (`ata_read_sector`/`ata_write_sector` exported), moved verbatim; calls exported `inb`/`inw`/`outb`/`outw`/`panic_storage`; `g_ata_buf` stays in the core as the FAT32/VFS sector buffer.
- `kernel/kernel.mtm`: now 5,655 lines; removed the moved code/globals, added `extern function` declarations for the extracted entry points, and marked `kputs`/`pmm_alloc_page`/`pmm_free_page`/`vmm_map_page`/`guard`/`panic_storage` as `export unsafe function`.
- `tools/build_os.py`: compiles `kernel.mtm`, `console.mtm`, `heap.mtm`, `ata.mtm` separately with unique `atalanta_<unit>.asm/.obj` scratch paths inside `MATUMC_DIR`, copies each object back, cleans up scratch files, and links `kernel.obj console.obj heap.obj ata.obj isr.obj hello_kex.obj` in fixed order; build driver interface unchanged.
- `tools/golden-images.sha256`: floppy hash regenerated (`d6b6d2a8…` → `54e15d30d1ea933d1265f62e431cb1f1ed347280f1b640e7bfb878b2254af4b5`); root hash unchanged (`3bc53712…`) after measurement.
- Removed the empty legacy `src/` and `include/atalanta/` directories (`git ls-files src include` was empty) and closed RISK-03.
- Synchronized `docs/high-level-design.md` §6/§7 (multi-object kernel build, module ownership), `docs/plan/roadmap.md` §26 (E1 complete), `docs/plan/risks.md` (RISK-03 `Closed`), `docs/development-status.md` (0.55), this log (0.52), `TC-041` (`Done`) and `SESSION-20261225-08`.

**Verification**: baseline at `fdf4c16` was `python tools/build_os.py --check-golden` = `40 passed, 0 failed`. After the split, with the old manifest, the full run reported `39 passed, 1 failed` (all 37 boot checks incl. `kex_disk_exec`, `build_image`, `persist_disk` passed; `golden_image` failed on the measured floppy mismatch `manifest=d6b6d2a8… actual=54e15d30…`), and `--build-only --check-golden` reported `2 passed, 1 failed` — confirming the Golden gate observes the link-layout change. After writing the measured floppy hash, `python tools/build_os.py --check-golden` = `40 passed, 0 failed`; `python tools/build_os.py --build-only --check-golden` = `3 passed, 0 failed` on two consecutive runs with identical hashes (deterministic, INV-08); root image unchanged. Legacy directory absence verified (`test ! -e src && test ! -e include`). Document gates re-run green.

## 2026-12-25 — P25 ADR drafted: blocking scheduler, exit status and handle I/O syscalls (ADR-0039, Proposed)

**Scope**: draft ADR-0039 (`Proposed`) for roadmap phase P25 before implementation: `BLOCKED` thread state with `wait`/`sleep`/`yield`, process exit codes and Hermes foreground `start -w`, per-process handle table with validated `open`/`read`/`write`/`close`/`wait`/`getpid` syscalls, an Atalanta-owned user runtime stub, and retirement of the `int 0x80` transition gate.

- New `docs/adr/0039-blocking-scheduler-exit-status-and-handle-io-syscalls.md` (`Proposed`): defines `g_thread_state` (`FREE`/`RUNNABLE`/`BLOCKED`), `g_ticks`, wait metadata and lost-wakeup guarding; syscall-frame blocking plus in-place `sti`/`hlt` parking for kernel-mode waits; exit code `status & 0xFF` delivered through a single registered process waiter with immediate reaping (no zombie slots); Hermes `start [-w] <path> [args...]` with atomic `wait ok id=<tid> exit=<code>`; 8-entry per-process handle table (`0/1/2` console, `3..7` read-only FAT32 files), syscall numbers 2..9 and the stable error table (`-2`, `-3`, `-9`, `-12`, `-14`, `-16`, `-21`, `-22`, `-24`, `-27`, `-36`, `-38`); `user/runtime.ttm` linked as a Win64 object with `tatum-link --target=kex`; `int 0x80` removal; non-goals, consequences, alternatives and review triggers.
- Registered ADR-0039 in `docs/adr/README.md` (0.53 -> 0.54), updated `docs/plan/roadmap.md` §25 task row to ADR-0039 `Proposed` / TC TBD (0.45 -> 0.46), synced `docs/development-status.md` (0.55 -> 0.56: planned line, document counts, key numbers, next steps), regenerated `docs/context-map.md` and the `.ai` indexes.
- No kernel, tool, test or generated image code was changed; implementation stays blocked on owner acceptance of ADR-0039 and confirmation of the P25 task card.

**Verification**: `python tests/check_docs.py --selftest` = OK (73 docs, 72 unique ids, 472 links, 1,494 id refs, 39 requirements traced, 39 ADRs, 18 indexed); `python tests/gen_test_docs.py --check` = OK (6 registered cases); `python tests/doc_version.py --check` = OK (3 changed docs bumped); `python tools/gen_ai_index.py --check` and `python tools/gen_context_map.py --check` = OK; `python tools/check_context_budget.py` = OK; `--boot` startup ~9,069 tokens / 20,000 cap; `git diff --check` clean. Drafting feasibility probe (temporary, cleaned): Matum object-mode compile + `tatum -f win64` runtime object + `tatum-link --target=kex --image-base=0x8000000000 -e _start` produced a 4,360-byte KEX v2 with flags `0x32` accepted by the kernel's static loader contract.

## 2026-12-25 — P26 ADR drafted: capability rights masks and default-deny handle inheritance (ADR-0041, Proposed)

**Scope**: draft ADR-0041 (`Proposed`) and TC-044 (`Draft`) for roadmap phase P26 before implementation: a per-process capability mask, default-deny handle installation, KEX v2 `KEX_DIR_CAPABILITY` enforcement and a trust root that issues grants.

- New `docs/adr/0041-capability-rights-and-default-deny-handle-inheritance.md` (`Proposed`): four capability classes (`CAP_FS_READ` `0x1`, `CAP_FS_WRITE` `0x2`, `CAP_CONSOLE` `0x4`, `CAP_SPAWN` `0x8`), the per-process effective mask `g_proc_caps[pid]`, issuance as `profile_mask AND manifest.requested_caps` (a manifest is a restriction, never a grant), the trust root (the Hermes shell process) and three grant profiles (`default` `0x5`, `console` `0x4`, `none` `0x0`), default-deny handle installation (console trio only under `CAP_CONSOLE`, no file-handle inheritance), the syscall-to-class mapping table, the single new error code `-1` (EPERM) that leaves the ADR-0039 error table untouched, manifest parsing and `max_memory_bytes` enforcement, the build-time manifest injector, the `getcaps` syscall (10) and the `caps` shell command, `start [--caps=<profile>] [-w] <path>`, non-goals, consequences, alternatives and review triggers.
- New `.ai/task-cards/TC-044-p26-capability-rights-and-default-deny-handles.md` (`Draft`): the five-element design proposal, the file whitelist, the forbidden scope, the test plan (the `kex_caps` boot smoke case with the red/green commands), the acceptance checklist and the document-sync list.
- Registered ADR-0041 in `docs/adr/README.md` (0.56 -> 0.57), updated `docs/plan/roadmap.md` §27 to ADR-0041 `Proposed` / TC-044 `Draft` (0.47 -> 0.48), synced `docs/development-status.md` (0.58 -> 0.59: phase line, planned line, next steps, document counts, key numbers) and this log (0.55 -> 0.56), and regenerated `docs/context-map.md` and the `.ai` indexes.
- No kernel, tool, test or generated image code was changed; implementation stays blocked on owner acceptance of ADR-0041 and confirmation of TC-044.

**Verification**: `python tools/build_os.py --build-only` = 2 passed, 0 failed with the measured hashes `c8806ef16d9d7434533cfb1fb28f601f2de8d10ad60f52816dcd2cccc2b8de85` (floppy) and `663cecd2b823cdd54256a56b0a53307963435f379c6200d112a360d529e1149f` (root), equal to the committed Golden manifest; `python tests/check_docs.py --selftest` = OK; `python tests/doc_version.py --check` = OK; `python tests/gen_test_docs.py --check` = OK; `python tools/gen_ai_index.py --check` and `python tools/gen_context_map.py --check` = OK; `python tools/check_context_budget.py --boot` = ~7,460 tokens / 20,000 cap. Feasibility probe (temporary, outside the repository): a `matumc`-produced static KEX v2 (flags `0x32`) has an empty directory table at offset 120 and free bytes up to 4096, a `tatum-link`-produced one has its directory table at offset 168, and `zlib.crc32` over the first 72 header bytes with bytes 68..71 cleared reproduces the stored `header_crc32` of both — so a manifest can be appended at build time without a Matum or Tatum change.

## 2026-12-25 — P27 ADR drafted: object metadata, trust anchor and zero-guess dual-runtime loader (ADR-0042, Proposed)

**Scope**: draft ADR-0042 (`Proposed`) and TC-045 (`Draft`) for roadmap phase P27 (ADR-0032 Steps 3 & 5, NFR-05) before implementation; no kernel, tool, test or image code changed.

- New `docs/adr/0042-object-metadata-trust-anchor-and-zero-guess-loader.md` (`Proposed`), reflecting three owner-selected directions on 2026-12-25: embedded `KEX_DIR_OBJECT` (type 11) 32-byte `KexObjectMeta` record (`object_kind`/`trust_state`/`exec_policy`/`interpreter_id`), a kernel-resident SHA-256 digest trust-anchor table (digests computed with `hashlib.sha256` over the final fixture bytes after all directory injections, pure Matum `kernel/sha256.mtm` in the kernel, `effective_trust = min(anchor_trust, manifest.trust_state)`), and dual-runtime dispatch to `EXEC_NATIVE_KEX` (native `kex_load_process`, caller `CAP_SPAWN` check) or `EXEC_HERMES_SCRIPT` (`INTERP_HERMES_V1` script runner over `KEX_DIR_RESOURCES` payload with full pre-validation before side effects and shell state save/restore). Defines `start: not permitted` side-effect-free policy refusal, `script ok` script completion, `#!` lines treated only as comments, ten `/bin` fixtures for positive/negative evidence, build pipeline reordering and explicit non-goals.
- New `.ai/task-cards/TC-045-p27-object-metadata-and-zero-guess-loader.md` (`Draft`): five-element design proposal, file whitelist, forbidden scope, Boot 28 `kex_objects` TDD red/green plan and acceptance checklist.
- Registered ADR-0042 in `docs/adr/README.md`, updated `docs/plan/roadmap.md` §28 to ADR-0042 `Proposed` / TC-045 `Draft` (level L2), synced `docs/development-status.md` (planned line, next steps, North Star row, ADR/task-card counts) and appended this log; regenerated `docs/context-map.md` and the `.ai` indexes.
- Implementation remains blocked until owner marks ADR-0042 `Accepted` and confirms TC-045 (`status: Confirmed`).

## 2026-12-25 — P27 implemented: object metadata, kernel SHA-256 trust anchor and zero-guess dual-runtime loader (ADR-0042, TC-045)

**Scope**: owner accepted ADR-0042 (`Accepted`, v0.2) and confirmed TC-045 (`Confirmed`) on 2026-12-25, authorizing implementation of P27 (ADR-0032 Steps 3 and 5, NFR-05) and new `FR-38`.

- Kernel: `kernel/sha256.mtm` (new pure Matum FIPS-180-4 `sha256_digest` and `sha256_self_test` for `""`, `"abc"` and the 56-byte two-block vector, all constants in locals and native wrapping `u32` arithmetic) linked into `kernel.exe` and gated through `kextest` (`kex validation: OK`); `kernel/kernel.mtm` extends `kex_validate` for `KEX_DIR_OBJECT` (type 11, `REQUIRED` flag allowed for types 7 and 11 only, `size >= 32`), adds `obj_init()` (`g_obj_table` rows `(2,1,0,1)` and `(3,2,1,2)`, forbidden command string table), `kex_object_read` (unique type 11, zero reserved fields), `trust_anchor_lookup` (stride 36), `kex_script_resource_read` (unique type 9, flags 0, `1..4096` bytes), `kex_object_admit` (`effective_trust = min(anchor_trust, trust_state) >= 1` with `trust_state <= 2`, caller `CAP_SPAWN` check on native action) and `script_exec` (full pre-validation before line 1 — no NUL, `<= 32` command lines, `<= 119` trimmed bytes, `#!`/`#` comments, per-`|` stage first-token check against `start spawn kill halt reboot exit dbg` — then shell state save/restore around `shell_exec()` and `script ok`). `cmd_start` dispatches after `kex_validate` and before any slot/page allocation (`start: not permitted` policy refusal, `start: invalid image` for malformed type 11 or non-KEX).
- Build: `tools/build_os.py` adds `kex_inject_dirs` (single non-overlapping multi-directory append + one `dir_count`/`header_crc32` update; `kex_add_capability` kept as a byte-identical wrapper), reorders fixture compilation/injection before kernel unit compilation, hashes final fixture bytes with `hashlib.sha256` into a sorted Tatum `trust_anchors.obj` (`trust_anchor_table`/`trust_anchor_count`), injects object metadata into the 9 existing disk fixtures and embedded `hello.kex` (capability fixtures get type 7 + type 11 in one call), seeds ten new `/bin` fixtures via unchanged `format_fat32(kex_files)` (19 `/bin` seeds total) and adds Boot 28 `kex_objects` with unique expanded `$env:OS-<tag>` markers. `tools/fat32_format.py` unchanged; both Golden hashes regenerated from two consecutive byte-identical `--build-only` builds.
- TDD red and green: pre-implementation `kernel.mtm` build booted cleanly but `kex_objects` failed (`start ok` = 9, `wait ok` = 2, `start: not permitted` = 0, `script ok` = 0, script/negative native markers executed, log `tmp/tc045_red.log`); after implementation targeted Boot 28 passed all assertions including `kextest` (`tmp/tc045_green2.log`).
- Documents and requirements: `FR-38` added as `Implemented` and `NFR-05` moved to `Implemented` in `docs/requirements.md` and `docs/traceability.md` (steps 3, 4 and 5 of ADR-0032 now implemented; ADR-0032 itself stays `Proposed`); `docs/kex-executable-format.md` (`KEX_DIR_OBJECT`, §3.4, §4 admission, §4.1 syscall note), `docs/high-level-design.md` (§37), `docs/testing.md` (28 rounds, `kex_objects` row, 45/46/3 check counts), `docs/plan/roadmap.md` §28 and `docs/development-status.md` synchronized. Git commit intentionally not performed without explicit owner authorization per AGENTS.md §9.

## 2026-12-26 — P28 ADR drafted: userland utility migration and ring-3 piped stdin (ADR-0043 `Proposed`, TC-046 `Draft`)

**Scope**: continue development after P27 (TC-045 / ADR-0042) by drafting the L2 decision and task card for the unblocked userland-migration half of roadmap §29; strictly documentation and `.ai` metadata, no kernel, tool, test or image code changed.

- New `docs/adr/0043-userland-utility-migration-and-piped-stdin.md` (`Proposed`, v0.1): moves `wc`/`head`/`tail` logic from ring-0 `cmd_wc`/`cmd_head`/`cmd_tail` into native KEX programs `/bin/wc.kex`, `/bin/head.kex`, `/bin/tail.kex` (linked with unchanged `user/runtime.ttm` via `compile_runtime_kex`, `sys_write`-only output, read/write slices of at most 4096 bytes, `tail` 16384-byte buffer in module-level `.bss`), keeps the 3 names as thin built-in forwarders (37 built-ins unchanged) calling a factored `start_launch(..., wait_flag=1, quiet=1)` helper that suppresses only `start ok`/`wait ok` banners, and adds piped fd 0 `sys_read` via per-process `g_proc_stdin_has`/`g_proc_stdin_len`/`g_proc_stdin_pos` snapshot descriptors over `g_stdin_buf` (`-38` only when `has == 0`, `0` at EOF for empty pipes, `CAP_CONSOLE` class, `-22`/`-9`/`-14` checks preserved). Three new `KEX_DIR_CAPABILITY` (`0x5`) + `KEX_DIR_OBJECT` native fixtures join `trust2_names` and `P27_DISK_FILES` (19 -> 22 `/bin` seeds), a new Boot 29 `userland_utils` proves ring-3 execution and cross-process stdin hygiene without breaking `iotest`, and non-goals/rejected alternatives/review triggers are recorded.
- New `.ai/task-cards/TC-046-p28-userland-utility-migration.md` (`Draft`, L2): five-element design proposal, whitelist (excludes `boot/*`, `user/runtime.ttm`, `tools/fat32_format.py` and syscall numbers 0..10), TDD red plan (piped `/bin/wc.kex` gets `-38` on pre-P28 kernel) and green/smoke acceptance criteria. Future FR ID deliberately not named per `check_docs.py` undefined-reference rule.
- Split old roadmap §29 (0.51 -> 0.52): new §29 P28 is userland utility migration (ADR-0043 `Proposed` / TC-046 `Draft`, L2); new §30 P29 holds external-trigger cross-host byte-identity / three-host CI matrix / NFR-04 (ADR-0031 `Proposed`); Sequencing rules renumbered §31. Field check in sibling `../matum/src/platform/linux/platform_linux.c` confirmed Linux `platform_codegen_target()` still returns `CODEGEN_GAS` and freestanding assembly still uses GAS, so Matum M1–M3 have not landed and NFR-04 stays `Deferred`. Dropped stale "case-insensitive Tab completion" bundle item because ADR-0017/0027/0029 rejected case folding.
- Registered ADR-0043 in `docs/adr/README.md` (0.59 -> 0.60), bumped `docs/development-status.md` (0.62 -> 0.63) and appended this log; appended ring-3 buffer/slice and empty-pipe `has` semantics pitfalls to `.ai/handoff-practices.md` (§13); regenerated `.ai` indexes and `docs/context-map.md`. No Git commit performed (no explicit commit instruction in this round per AGENTS.md §9).

## 2026-12-26 — P28 implemented: ring-3 wc/head/tail and piped fd 0 sys_read (ADR-0043 `Accepted` v0.3, TC-046 `Done`)

**Scope**: implement the accepted P28 increment after the drafting round. No `boot/*`, `user/runtime.ttm`, `tools/fat32_format.py`, syscall numbers 0..10 or INV-07 handoff ABI changes.

- `kernel/kernel.mtm`: add `g_proc_stdin_has`/`g_proc_stdin_len`/`g_proc_stdin_pos` (4 entries) and snapshot them in `kex_load_process`, reset them in `proc_teardown`, and serve fd 0 in `handle_read` from the snapshot (`-38` only when `has == 0`, `0` at EOF for an empty pipe, `CAP_CONSOLE` class, existing `-22`/`-9`/`-14` checks preserved). Factor `cmd_start`'s launch body into `start_launch(path_ptr, path_len, argc, wait_flag, quiet)` using the global `g_start_grant`, grow `g_start_args` to `u8[256]`, and add `cmd_fwd_utility` plus ring-3 `cmd_wc`/`cmd_head`/`cmd_tail` forwarders. Delete the old ring-0 scanners and `g_wc_*`/`g_head_lines`; `cmd_fwd_utility` packs `/bin/<util>.kex` as `argv[0]` and the entire trimmed tail as one `argv[1]` (no space splitting). Also fix `kex_validate` so a zero-file-size BSS segment is allowed and `file == 0` with an off-EOF offset is valid.
- `tools/build_os.py`: add `WC_SOURCE`/`HEAD_SOURCE`/`TAIL_SOURCE`, compile them with unchanged `user/runtime.ttm`, inject type 7 (`0x5`, unlimited memory) and type 11 native metadata in one `kex_inject_dirs` call per file, add `"wc"`/`"head"`/`"tail"` to `trust2_names`, extend `P27_DISK_FILES` from 19 to 22 `/bin` seeds, and add Boot 29 `userland_utils` with 19 unique `$env:OS-<tag>` markers. Also fix `--help`/`-h` to print usage and exit 0, and enable line-buffered stdout so long builds no longer look blocked when piped.
- `tools/golden-images.sha256`: regenerate from two consecutive byte-identical `--build-only` builds; floppy `133c8ba55e7cb95cc6ca715ce7221c8e0e54ba83e8acba5407b3290217039c9e`, root `566ca8594e9400114f6c06d7a6bc73fcf14503cd1ddc24155dddff85274e02f5`; `kernel.exe` `397312` bytes; `trust_anchors.obj` 17 anchors.
- Verification: red phase `tmp/tc046_red.log`/`tc046_red_detail.log` with HEAD `kernel.mtm` fails Boot 29 (`direct_ok=False`, `totals_ok=False`, `start: invalid image` for direct `/bin/wc.kex`); green phase `tmp/tc046_green.log` passes `userland_utils` (`passed=1, failed=0`); full `--check-golden` is `47 passed, 0 failed`; two `--build-only --check-golden` runs are `3 passed, 0 failed` each with identical hashes. `python tmp/run_tc046_boot29.py green` and the full suite were run after the final code state.
- Documents/close-out: add FR-39 and traceability row, `high-level-design.md` §38 plus §35 fd 0 update, `kex-executable-format.md` §4.1 piped note, `testing.md` Boot 29 and 46/47/3 counts, `plan/roadmap.md` P28 complete/P29 external trigger, `development-status.md` and this log, ADR-0043 §6 and ADR-0039 §6 cross-reference, TC-046 acceptance/Actual Changes, bug records, handoff pitfalls, `SESSION-20261226-02`, and regenerate `.ai` indexes/`docs/context-map.md`. No implementation deviation from ADR-0043 §2; the only tooling change beyond P28 is the `--help`/line-buffering fix. Git commit executed after owner authorization (`提交`) and all pre-commit gates pass.

## 2026-12-26 — Tri-repo engineering governance alignment (TC-050)

**Scope**: fulfill cross-repo handoff ticket `.ai/inbox/MATUM-TRI-REPO-GOVERNANCE-20261226.md` (`matum/docs/plan/tri-repo-governance-baseline.md` v0.1, owner-approved 2026-12-26) while preserving Atalanta's parallel Bochs boot smoke suite, `--boot` context budget gate and `--determinism` byte-identity verification.

- Gate consolidation: moved `tests/check_docs.py`, `tests/doc_version.py` and `tests/gen_test_docs.py` into `tools/` and synchronized `.githooks/pre-commit`, `.github/workflows/ci.yml`, `tests/CMakeLists.txt`, `tests/test-cases.cmake`, `tools/verify.py`, generated `docs/test-cases.md` and active documentation references.
- Pure Python root entry: removed root `run.bat` (interactive persistent GUI launch remains `python tools/build_os.py --run-gui --persist`) and updated active documentation references.
- AI collaboration red line: added the cross-repo read-only and `.ai/inbox/` 5-section handoff prohibition to `AGENTS.md` §8 (within the 16 KB context-budget cap).
- Cross-platform audio cues: added `tools/notify.py` (`--type done|attention|fail`, `--dry-run`, `--strict`, Python 3 stdlib only, BEL fallback) and documented it in `tools/README.md` and `docs/process/notification-protocol.md`.
- Upstream toolchain capability probes: extended `tools/env_config.py` with deterministic `release`-before-`debug` sibling fallback order (`build/release|debug/bin` included), `probe_tatum_capabilities` (flat-bin + COFF64 long-symbol binary offset) and `probe_matumc_freestanding` (`--target=x64-freestanding`), wired into `tools/doctor.py`.

## 2026-12-27 — Docs sync: task-card and link counts in development status (TC-053)

**Scope**: L0 document-wording correction after measuring `.ai/task-cards/` and `docs/` with the standard gates; no code, tests, generated artifact contract, requirements, ADRs or traceability rows changed.

- Measured drift: `docs/development-status.md` v0.70 recorded `50 task cards` (`TC-001`–`TC-050`) and `535 links`, while scanning `.ai/task-cards/TC-*.md` front matter found 52 existing cards (TC-051 and TC-052 already `Done`) and `tools/check_docs.py` reported `80 docs, 79 unique ids, 536 links, 1813 id refs, 44 requirements traced, 43 ADRs, 18 indexed`; ADR counts (43 numbered: 41 `Accepted`, 1 `Proposed` ADR-0032, 1 `Rejected` ADR-0031) and requirement counts were already correct.
- `docs/development-status.md` (`0.70 -> 0.71`): the Documents bullet and the Key numbers task-card bullet now record 53 task cards (`TC-001`–`TC-053`, all `Done`, including this card) and 536 links; no other statement changed.
- New `.ai/task-cards/TC-053-sync-status-counts.md` (L0, `Done`) with whitelist and verification; new handoff record `.ai/sessions/SESSION-20261227-01.md`; regenerated `.ai/task-cards/INDEX.md`, `.ai/sessions/INDEX.md` and `docs/context-map.md` via `tools/gen_ai_index.py` and `tools/gen_context_map.py`.
- Verification: `python tools/check_docs.py` -> `80 docs, 79 unique ids, 536 links, 44 requirements traced, 43 ADRs, 18 indexed`; `python tools/verify.py --docs-only` -> 7/7 gates PASS; commit gated by `.githooks/pre-commit` and `.githooks/commit-msg`.

## 2026-12-27 — Lower CMake minimum to 3.21 and align CMakePresets schema to version 3 (TC-054)

**Scope**: L1 build/dev-tooling configuration change; no `kernel/`, `boot/`, `user/`, `tools/` or `tests/` change, no image or Golden impact.

- `CMakeLists.txt`: `cmake_minimum_required(VERSION 3.23)` -> `cmake_minimum_required(VERSION 3.21)`.
- `CMakePresets.json`: top-level `"version": 6` -> `3`; `cmakeMinimumRequired` `3.23.0` -> `3.21.0` (`major 3`, `minor 21`, `patch 0`). All fields in use (`hidden`, `inherits`, `generator`, `binaryDir`, `cacheVariables`, `buildPresets`/`configurePreset`) are valid under schema v3, so preset names, generator, binary directories and the 6 CTest cases are unchanged.
- `docs/operations.md` (`0.13 -> 0.14`): added CMake (minimum 3.21, presets schema version 3) and Ninja rows to the §1 environment table; the repository had no written CMake floor before.
- New `.ai/task-cards/TC-054-cmake-minimum-3-21-and-presets-v3.md` (L1) and `.ai/sessions/SESSION-20261227-02.md`; `docs/development-status.md` (`0.71 -> 0.72`) task-card counters 53 -> 54; regenerated `.ai/task-cards/INDEX.md` and `docs/context-map.md`.
- Verification: `cmake --list-presets` lists `debug` and `release`; clean Debug and Release configure/build/CTest through `python tools/build.py -c both --test` (6/6 passed in each configuration); `python tools/verify.py --docs-only` -> 7/7 gates PASS.

## 2026-12-28 — Project status snapshot refreshed with measured values (TC-055)

**Scope**: L0 documentation refresh of `docs/development-status.md` after the engineering-health rounds that closed after P28; no code, tool, test, image, requirement, ADR or traceability change.

- Measured drift: the status snapshot (v0.72) still described the tree as if P28 were the latest work — it did not mention TC-047 … TC-054, recorded `29 boot rounds` where `tools/boot_tests.py` registers 32 rounds (the in-source labels only reach Boot 29), and kept a half-written question in the `kex` limits row (`max_threads` validated only (`> 0` rejected by `kex_caps_read`? no, …)). Re-measured on 2026-12-28: `python tools/check_docs.py` → `80 docs, 79 unique ids, 536 links, 1820 id refs, 44 requirements traced, 43 ADRs, 18 indexed`; 55 task cards (`TC-001`–`TC-055`), all `Done`; 43 numbered ADRs (41 `Accepted`, 1 `Proposed` ADR-0032, 1 `Rejected` ADR-0031); `python tools/build_os.py --list` → 32 rounds; `python tools/build_os.py --check-golden` → `47 passed, 0 failed` in 34.29 s; `python tools/build_os.py --build-only --check-golden` → `3 passed, 0 failed` with unchanged hashes (floppy `133c8ba5…`, root `566ca859…`); `kernel.exe` 397312 bytes; `trust_anchors.obj` 17 anchors; 22 `/bin` seeds.
- `docs/development-status.md` (`0.72 -> 0.73`): the "Implementation plan" bullet now lists the closed engineering rounds and states that the next product increment is undecided; "Documents" records 55 task cards; "Verification and CI" records the 2026-12-28 smoke measurement (32 rounds, 47 checks, 34.29 s); the open-items table gains the engineering-baseline row and the `kex` limits row drops the unresolved parenthetical; "Next steps" gains the undecided-increment item; "Key numbers" records 55 cards and the 32-round registry with its Boot 1 … Boot 29 labels.
- New `.ai/task-cards/TC-055-refresh-project-status-snapshot.md` (L0, `Done`) with the five-element proposal and whitelist; new handoff record `.ai/sessions/SESSION-20261228-01.md`; appended two round-number pitfalls to `.ai/handoff-practices.md` (§15); regenerated `.ai/task-cards/INDEX.md`, `.ai/sessions/INDEX.md` and `docs/context-map.md` via `tools/gen_ai_index.py` and `tools/gen_context_map.py`.
- Verification: `python tools/verify.py --docs-only` → 7/7 gates PASS; `python tools/build.py -c both --test` → 6/6 CTest document gates in Debug and 6/6 in Release.

## 2026-12-28 — Sync Python 3.10 minimum-version documentation (TC-056, TC-057, TC-058)

**Scope**: L0 documentation sync following TC-056 (hook probes and `tools/doctor.py` floor raised to Python 3.10+) and TC-057 (Python 3.10+ startup gate in `tools/env_config.py` and all `tools/*.py` entry points); no kernel, boot, image, test, Golden or contract change.

- Updated the environment requirement rows in `docs/operations.md` (0.14 → 0.15) and `docs/getting-started.md` (0.19 → 0.20) from Python 3.9 to 3.10; updated `docs/process/environment-reproducibility.md` (0.3 → 0.4) from `Python 3.9+` / `Python >= 3.9` to `3.10`; added the 3.10+ requirement to `tools/README.md`.
- Fixed the stale comment and remediation string in `tools/doctor.py` (`Python >= 3.9` / `Install Python 3.9+` → `3.10+`).
- Added `.ai/task-cards/TC-058-python-310-docs-sync.md` (L0, `Done`), updated `docs/development-status.md` (0.73 → 0.75) with TC-056/TC-057/TC-058 and 58 task cards, recorded `.ai/handoff-practices.md` §16, wrote `.ai/sessions/SESSION-20261228-02.md` and regenerated `.ai/task-cards/INDEX.md`, `.ai/sessions/INDEX.md` and `docs/context-map.md`.
- Merged upstream `643136f` (TC-057 startup gate in `tools/env_config.py` and all `tools/*.py` entries); the only conflict was the generated `.ai/task-cards/INDEX.md`, resolved by renumbering the documentation-sync card to TC-058 and regenerating the index (INV-02).

**Verification**:

- `python tools/verify.py --docs-only` → 7/7 gates PASS.
- `python tools/doctor.py` → `python` row OK on Python 3.10+.
- `python tools/check_docs.py` → 80 docs, 79 unique ids, 536 links, 44 requirements traced, 43 ADRs, 18 indexed.

## 2026-12-28 — Tri-repo closeout optimization: `--gates-only` and `.verify_stamp.json` (TC-060)

**Scope**: L1 tooling and process closeout alignment (synced with `matum TC-0197` and `tatum TC-472`); no kernel, boot, image, test or Golden contract change.

- Updated `tools/verify.py` with `--gates-only`, `--force`, and deterministic `.verify_stamp.json` code-fingerprint caching (covering `HEAD`, `sys.platform`, non-doc modified/untracked files, and upstream `matumc`/`tatum`/`tatum-link` metadata); ignored `/.verify_stamp.json` in `.gitignore`.
- Documented the two-phase closeout workflow in `AGENTS.md` (0.6 → 0.7) and `docs/process/dev-test-playbook.md` (0.5 → 0.6); updated `docs/development-status.md` (59 task cards) and regenerated `.ai/*/INDEX.md` and `docs/context-map.md`.

**Verification**:

- `python tools/verify.py` (T3) → 7/7 doc gates, 6/6 CTest, 47/47 Bochs/Golden PASS in 50.07s; wrote `.verify_stamp.json`.
- Post-Handoff `python tools/verify.py` → 7/7 doc gates + `[SKIP]` stamp reuse PASS (~3.3s); `python tools/verify.py --gates-only` → 7/7 gates PASS.

