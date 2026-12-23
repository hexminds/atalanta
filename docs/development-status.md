---
title: Current Development Status
doc_id: STATUS
version: 0.40
status: Accepted
owner: funnyddq
last_reviewed: 2026-12-23
category: overview
source_of_truth: true
---

# Current Development Status

> **Snapshot date: 2026-12-23.** This file is a snapshot of current state and is rewritten in full after each batch. History lives in [`development-log.md`](./development-log.md) (append-only; locate with `grep -n '^## '`); navigation is in [`context-map.md`](./context-map.md); the document map is maintained only in [`index.md`](./index.md). **Session-start reading**: `python tools/check_context_budget.py --boot` → all of this file → the latest record under `.ai/sessions/` → `context-map.md` to locate sections → read 1–3 sections.

## Current phase: P19 complete — Shell variable-name Tab completion (ADR-0030 `Accepted` / TC-030 `Done`); P18 shell Tab completion of directory/file names (ADR-0027 `Accepted` / TC-027 `Done`) and command names (ADR-0029 `Accepted` / TC-029 `Done`); P16 shell-variable assignment extended with a variable reference (ADR-0028 `Accepted` / TC-028 `Done`)

- **Completed**: P1 (TC-001 / ADR-0001); P2 boot chain, kernel entry, console and deterministic image (TC-002 / ADR-0002); NFR-04 Windows host CI build + byte-compare (TC-003 / ADR-0003); P3 boot-time panic report protocol (TC-004 / ADR-0004); P3 documentation site (TC-005 / ADR-0005); P4 floppy boot + full-disk FAT32 root at `/` (TC-006 / ADR-0006); P3 Golden image comparison (TC-007 / ADR-0007); P4 shell output redirection + minimal FAT32 write (TC-008 / ADR-0008); P3 runtime guards as sanitizer equivalents (TC-009 / ADR-0009); P5.1 FAT32 in-place overwrite through `>` redirection (TC-010 / ADR-0010); P6.1 persistent FAT32 root disk for interactive runs (TC-012 / ADR-0012); P5.2 interactive debugger monitor over COM1 (TC-011 / ADR-0011); P7.1 FAT32 append through `>>` redirection (TC-013 / ADR-0013); P8.1 FAT32 delete through the `rm` command (TC-014 / ADR-0014); P9.1 writable multi-cluster files through `>`/`>>` (TC-015 / ADR-0015); P10 FAT32 subdirectories through `mkdir`/`cd`/`rmdir` (TC-016 / ADR-0016); P11 FAT32 VFAT long file names through read/write/delete (TC-017 / ADR-0017); P12 shell `|` pipeline (TC-018 / ADR-0018); P13 shell chained `|` pipeline and `|` + `>`/`>>` composition (TC-019 / ADR-0019); P14 shell stdin consumers `wc`/`head`/`tail` (TC-020 / ADR-0020); P15 shell pipeline completion — non-final `>`/`>>` redirection plus a streaming stdin abstraction (TC-021 / ADR-0021); P16 Hermes shell variables, `$env:` namespace and PowerShell-style prompt — `pwd`/`exit` commands, `$name = value`/`$PWD`, a read-only three-entry `$env:` namespace, and a `root@hermes: <path> #` prompt with a `/home/root` default working directory (TC-022 / ADR-0022; the marker was changed from `Hermes ` to `root ` by ADR-0023 / TC-023, then to `root@hermes: <path> #` with `/home/root` by ADR-0024 / TC-024; the assignment value was narrowed to double-quoted strings or bare decimal literals by ADR-0025 / TC-025, then extended to accept a `$name` variable reference by ADR-0028 / TC-028); P17 kernel multitasking — an 8253 PIT 100 Hz timer driving a preemptive round-robin scheduler over a fixed 8-slot kernel-task table with a 15-GPR save/restore context switch, plus `spawn`/`ps`/`kill` to create, list and remove the `worker`/`busy` demo tasks (TC-026 / ADR-0026); P18 shell Tab completion — pressing Tab completes directory and file names through the `vfs_list` VFAT-LFN/8.3 walk (single-match completion with a trailing `/` for directories, common-prefix extension, candidate listing) plus three cross-sector FAT32 directory-entry fixes (TC-027 / ADR-0027, BUG-006). Command-name Tab completion landed as a continuation — pressing Tab at the start of a line completes a built-in command name from the single static space-separated list shared with `help` (TC-029 / ADR-0029). Variable-name Tab completion landed as a further continuation — pressing Tab on a `$`-prefixed token completes `$PWD`/`$env:OS`/`$env:ARCH`/`$env:SHELL` and the ≤16 `$name` user variables from `g_var_name` (TC-030 / ADR-0030).
- **Planned**: none — case-insensitive matching, NFR-04 cross-host byte-identity and compiler-emitted instrumentation remain deferred below.
- **Deferred**: NFR-04 cross-host byte-identity — Linux/macOS hosts wait on the Matum `x64-freestanding` port; compiler-emitted sanitizer instrumentation, stack canary and fuzz targets (ADR-0009 §2.5, roadmap P3); blocking/synchronization primitives, user mode, a TSS and per-task address spaces (out of P17 scope; revisit per ADR-0026 §5); case-insensitive matching (out of P18/P19 scope; revisit per ADR-0027 §5, ADR-0029 §4, ADR-0030 §4).

## Status highlights

- **Target**: a small x86-64 long-mode kernel in Matum, assembled/linked by Tatum, producing deterministic images ([`charter.md`](./charter.md), [`high-level-design.md`](./high-level-design.md)).
- **Boot chain**: boot floppy `boot sector → Stage2 loader → PE64 kernel`; the MBR loads the PE64 kernel from LBA 5 by a sector count patched into the boot sector from the kernel's actual size (ADR-0002 0.4); the loader builds a 4-level identity map and calls `kernel_main` via the Win64 ABI (ADR-0002). The data medium is a separate full-disk FAT32 volume on `ata0-master` (ADR-0006).
- **Kernel**: VGA/COM1 console, PIC+IDT with `#UD`/`#PF`/`#DB`/`#BP` dispatch, bitmap PMM, 4-level VMM, PS/2 + serial input, shell CLI, ATA PIO block driver, FAT32 driver (read + single-cluster create, in-place overwrite, append, delete, multi-cluster create/overwrite/append up to four clusters, subdirectories through component-wise path resolution, and VFAT long file names with UTF-8/UTF-16LE conversion and generated short aliases), single-mount VFS at `/` with `ls`/`cat` and `>`/`>>` redirection plus the `rm`, `emit`, `mkdir`, `cd` and `rmdir` commands, the chained `|` pipeline (single-stage and multi-stage, plus `|` composed with `>`/`>>`) with bare `cat` plus the `wc`/`head`/`tail` stdin consumers (`g_stdin_buf` double-buffer hand-off plus `g_stdin_active`/`g_stdin_len`), non-final `>`/`>>` redirection with an empty-stdin hand-off and a shared `stdin_getc()` streaming reader over a buffer-or-file source (ADR-0021), the Hermes shell with a UNIX-style `root@hermes: <path> #` prompt, PowerShell-style shell variables (`$name = "value"`, `$name = 1` or `$name = $other`/`$PWD`, `shell_preprocess()` expansion into `g_cmd2`, a fixed 16-entry table) and a read-only `$env:` namespace (`OS`/`ARCH`/`SHELL`) plus `pwd`/`exit` commands (ADR-0022), an 8253 PIT 100 Hz timer driving a preemptive round-robin scheduler over a fixed 8-slot task table with a 15-GPR save/restore context switch plus `spawn`/`ps`/`kill` and the `worker`/`busy` demo tasks (ADR-0026), line-editor Tab completion of directory/file names, built-in command names and `$`-prefixed variable names (ADR-0027, ADR-0029, ADR-0030), `guard(cond, desc)` runtime invariant checks (ADR-0009), and the COM1 interactive debugger monitor (ADR-0011) ([`kernel/kernel.mtm`](../kernel/kernel.mtm)).
- **Build**: two deterministic images — `atalanta-floppy.img` (1.44 MiB boot floppy) and `atalanta-root.img` (64 MiB full-disk FAT32 with `HELLO.TXT` + two-cluster `BIG.TXT` + long-named `LongFileName.TXT` + the pre-seeded `/etc`, `/etc/ok.txt`, `/home` and `/home/root` fixtures, Python-stdlib formatter) ([`tools/build_os.py`](../tools/build_os.py), [`tools/fat32_format.py`](../tools/fat32_format.py)). The interactive launcher boots from per-launch copies under `dist/`; with `--persist` (used by `run.bat`) the FAT32 root disk is `dist/atalanta-persist-root.img`, created on first use and kept across launches (ADR-0012).
- **Tests**: 6 CTest document gates plus the `tools/build_os.py` boot smoke test (Bochs, `0xE9` + COM1, 31 checks: 1 build + 1 `persist_disk` launcher check + 29 boot, including `interactive_debugger`, `fat32_overwrite`, `fat32_append`, `fat32_delete`, `fat32_multicluster`, `fat32_subdir`, `fat32_lfn_read`, `fat32_lfn_write`, `fat32_lfn_delete`, `shell_pipeline`, `stdin_consumers`, `pipeline_redirect`, `shell_vars`, `shell_var_table_full`, `shell_relative_cd_no_double_slash`, `kernel_multitask`, `shell_tab_complete` and `sanity_guard`); `--check-golden` adds an opt-in `golden_image` check against the sha256 manifest (32 checks total); `--build-only --check-golden` runs 3 checks.
- **Documents**: ADR-0001–0030 Accepted; FR-01–FR-27 implemented; NFR-01–NFR-03 implemented; NFR-04 Windows host done, cross-host deferred.

## Next steps (recommended order)

1. Port Matum's `x64-freestanding` target to Linux/macOS to un-defer NFR-04's cross-host byte-identity.
2. Revisit compiler-emitted instrumentation (stack canary / bounds checks) and fuzz targets when Matum gains an instrumentation pass or a parser surface grows (ADR-0009 §5).
3. Revisit case-insensitive completion matching when the completion UX calls for it (deferred per ADR-0027 §5, ADR-0029 §4, ADR-0030 §4).

## Open items and known issues

| Item | Current state | Where it goes |
| --- | --- | --- |
| NFR-04 cross-host CI matrix | Windows host build + byte-compare implemented; Linux/macOS deferred on the Matum `x64-freestanding` port | [`.github/workflows/ci.yml`](../.github/workflows/ci.yml), [`traceability.md`](./traceability.md) NFR-04 |
| Persistent root disk staleness | Accepted trade-off of ADR-0012 (RISK-09): the persistent image outlives fixture changes; delete `atalanta-persist-root.img` to reformat, size mismatch is rejected with a clear message | [`adr/0012-persistent-root-disk.md`](./adr/0012-persistent-root-disk.md) §3/§5, [`operations.md`](./operations.md) §3 |
| Compiler instrumentation and stack canary | Not supported by Matum's `x64-freestanding` target; the manual `guard` primitive is the current sanitizer equivalent | [`adr/0009-kernel-runtime-guards.md`](./adr/0009-kernel-runtime-guards.md) §2.5, §5 |
| Debugger monitor trust boundary | The COM1 monitor has no authentication; it is a trusted developer channel, not a security boundary | [`security-privacy.md`](./security-privacy.md) §5, [`adr/0011-interactive-debugger.md`](./adr/0011-interactive-debugger.md) |
| Kernel multitasking limits | Fixed 8-slot task table with 4 KiB per-task stacks; no blocking/synchronization primitives, no user mode/TSS, no per-task address spaces — the deliberate P17 scope | [`adr/0026-kernel-multitasking-round-robin.md`](./adr/0026-kernel-multitasking-round-robin.md) §3/§5 |
| Shell Tab completion limits | Fixed 32-entry match table and a 120-byte command buffer; no case-insensitive matching (variable-name completion is implemented per ADR-0030; case-insensitive matching remains deferred) — the deliberate P18/P19 scope | [`adr/0027-shell-tab-completion.md`](./adr/0027-shell-tab-completion.md) §3/§5, [`adr/0029-shell-command-name-completion.md`](./adr/0029-shell-command-name-completion.md) §4, [`adr/0030-shell-variable-name-completion.md`](./adr/0030-shell-variable-name-completion.md) §4 |

## Key numbers (measured 2026-12-23)

| Metric | Value |
| --- | --- |
| CTest cases registered | 6 (document gates) |
| Boot smoke checks | 31 (`build_os.py`: 1 build + 1 `persist_disk` + 29 boot); 32 with `--check-golden` (`golden_image`); 3 with `--build-only --check-golden` |
| Requirements | 27 FR + 4 NFR (FR-01–FR-27 implemented; NFR-01–NFR-03 implemented; NFR-04 Windows done, cross-host deferred) |
| ADRs | 30 (30 Accepted) |
| Task cards | 30 (30 Done) |
| Controlled documents | re-measured by `check_docs.py` after this batch |
| `AGENTS.md` size | within the 16 KB ceiling (`tools/check_context_budget.py`) |

## Document map and maintenance

- The map is maintained only in [`index.md`](./index.md) §1; navigation is in [`context-map.md`](./context-map.md).
- This file is rewritten in full after each batch and keeps only current facts.
- Size ceilings: status ≤ 24 KB, one handoff ≤ 8 KB, one card ≤ 24 KB, `AGENTS.md` ≤ 16 KB.
