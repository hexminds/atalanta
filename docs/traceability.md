---
title: Traceability
doc_id: TRACE
version: 0.31
status: Accepted
owner: funnyddq
last_reviewed: 2026-12-22
category: quality
source_of_truth: true
---

# Traceability

> This file is the **single source of truth for requirement coverage**. Every FR and NFR in [`requirements.md`](requirements.md) has a row here. `tests/check_docs.py` fails when a requirement token is missing.

| Requirement | Design | ADR | Implementation | Test | Status |
| --- | --- | --- | --- | --- | --- |
| FR-01 | [`high-level-design.md`](high-level-design.md) §5, §7 | ADR-0002 | `tools/build_os.py`, `boot/`, `kernel/` | `build_os.py` (deterministic image) | Implemented |
| FR-02 | [`high-level-design.md`](high-level-design.md) §2 | ADR-0002 | `boot/mbr.ttm`, `boot/loader.ttm` | Boot smoke test (reaches kernel entry, `root@hermes: /home/root #` prompt) | Implemented |
| FR-03 | [`high-level-design.md`](high-level-design.md) §3 | ADR-0002 | `kernel/kernel.mtm`, `kernel/isr.ttm` | Boot smoke test (post-init) | Implemented |
| FR-04 | [`high-level-design.md`](high-level-design.md) §4 | ADR-0002 | `kernel/kernel.mtm` (VGA console) | Boot smoke test CLI `clear`/`echo` | Implemented |
| FR-05 | [`high-level-design.md`](high-level-design.md) §3, §6 | ADR-0002 | `kernel/kernel.mtm`, `kernel/isr.ttm` (IDT/ISR) | Boot smoke test `#UD`/`#PF` | Implemented |
| FR-06 | [`testing.md`](testing.md) §2 | ADR-0001 | `tests/check_docs.py`, `tests/doc_version.py`, `tests/gen_test_docs.py`, `tools/` | `check_docs`, `test_docs_sync`, `doc_version_check`, `ai_index_check`, `context_budget`, `context_map_check` | Implemented |
| FR-07 | [`plan/roadmap.md`](plan/roadmap.md) | ADR-0001 | `.ai/task-cards/`, `.ai/sessions/` | `ai_index_check` | Implemented |
| FR-08 | [`high-level-design.md`](high-level-design.md) §6 (block device module) | ADR-0006 | `kernel/kernel.mtm` (ATA PIO block driver) | Boot smoke test (`fat32_mount`) | Implemented |
| FR-09 | [`high-level-design.md`](high-level-design.md) §6 (FAT32 and VFS modules) | ADR-0006 | `kernel/kernel.mtm` (FAT32 + VFS, `ls`/`cat`) | Boot smoke test (`fat32_list`, `fat32_cat`) | Implemented |
| FR-10 | [`high-level-design.md`](high-level-design.md) §1, §6, §10 (FAT32 write and shell redirection) | ADR-0008 | `kernel/kernel.mtm` (ATA write, FAT32 create, `>` redirection) | Boot smoke test (`fat32_write`) | Implemented |
| FR-11 | [`high-level-design.md`](high-level-design.md) §1, §6, §12 (FAT32 driver / VFS overwrite) | ADR-0010 | `kernel/kernel.mtm` (`fat32_write_file`, `fat32_create_new`, shell `>` redirection) | Boot smoke test (`fat32_cat` with `BIG.TXT`, `fat32_write`, `fat32_overwrite`) | Implemented |
| FR-12 | [`high-level-design.md`](high-level-design.md) §3, §6 (debugger monitor duty) | ADR-0011 | `kernel/kernel.mtm` (debugger monitor, `dbg` shell command), `kernel/isr.ttm` (`trigger_int3`), `tools/build_os.py` (Boot 8) | Boot smoke test (`interactive_debugger`) | Implemented |
| FR-13 | [`operations.md`](operations.md) §2, [`high-level-design.md`](high-level-design.md) §5, §13 | ADR-0012 | `tools/build_os.py` (`--persist`, `prepare_gui_disks`, `cleanup_gui_disks`), `run.bat` | Build check (`persist_disk`) | Implemented |
| FR-14 | [`high-level-design.md`](high-level-design.md) §1, §6, §15 (FAT32 driver / VFS append, shell `>>`) | ADR-0013 | `kernel/kernel.mtm` (`fat32_append_file`, shell `>>` redirection) | Boot smoke test (`fat32_append`) | Implemented |
| FR-15 | [`high-level-design.md`](high-level-design.md) §1, §6, §16 (FAT32 driver / VFS delete, shell `rm`) | ADR-0014 | `kernel/kernel.mtm` (`fat32_delete_file`, `cmd_rm`, shell `rm` command) | Boot smoke test (`fat32_delete`) | Implemented |
| FR-16 | [`high-level-design.md`](high-level-design.md) §1, §6, §17 (FAT32 driver / VFS multi-cluster write and append, shell `emit`) | ADR-0015 | `kernel/kernel.mtm` (`fat32_write_file`, `fat32_append_file`, `emit` command, `g_capture_buf`) | Boot smoke test (`fat32_multicluster`) | Implemented |
| FR-17 | [`high-level-design.md`](high-level-design.md) §1, §6, §18 (FAT32 driver / VFS subdirectories, shell `mkdir`/`cd`/`rmdir`) | ADR-0016 | `kernel/kernel.mtm` (`fat32_find_in`, `vfs_resolve_path`, `fat32_mkdir`, `fat32_rmdir`, `g_cwd_cluster`, `mkdir`/`cd`/`rmdir` commands) | Boot smoke test (`fat32_subdir`) | Implemented |
| FR-18 | [`high-level-design.md`](high-level-design.md) section 6 (FAT32 LFN + UTF-8) | ADR-0017 | `kernel/kernel.mtm` (LFN read/write, UTF-8/UTF-16LE conversion, short alias), `tools/fat32_format.py` | Boot smoke test (`fat32_lfn_read`/`fat32_lfn_write`/`fat32_lfn_delete`) | Implemented |
| FR-19 | [`high-level-design.md`](high-level-design.md) §1, §6, §20 (shell pipeline and stdin-consumer duty) | ADR-0018 | `kernel/kernel.mtm` (`shell_exec` `|` parsing, `cmd_cat` stdin echo, `g_stdin_active`/`g_stdin_len`), `tools/build_os.py` (Boot 10) | Boot smoke test (`shell_pipeline`) | Implemented |
| FR-20 | [`high-level-design.md`](high-level-design.md) §1, §6, §21 (chained pipeline and `|` + `>`/`>>` composition) | ADR-0019 | `kernel/kernel.mtm` (`shell_exec` multi-segment `|` parsing, `g_stdin_buf` hand-off, `cmd_cat` stdin echo), `tools/build_os.py` (Boot 10) | Boot smoke test (`shell_pipeline`) | Implemented |
| FR-21 | [`high-level-design.md`](high-level-design.md) §1, §6, §22 (shell stdin consumers and the stdin-consumer model) | ADR-0020 | `kernel/kernel.mtm` (`cmd_wc`, `cmd_head`, `cmd_tail`, decimal formatter), `tools/build_os.py` (Boot 11) | Boot smoke test (`stdin_consumers`) | Implemented |
| FR-22 | [`high-level-design.md`](high-level-design.md) §1, §6, §23 (shell pipeline completion and the streaming stdin source) | ADR-0021 | `kernel/kernel.mtm` (`shell_exec` non-final redirection, `stdin_getc()` streaming source, `cmd_cat`/`cmd_wc`/`cmd_head`/`cmd_tail` refactor), `tools/build_os.py` (Boot 12) | Boot smoke test (`pipeline_redirect`) | Implemented |
| FR-23 | [`high-level-design.md`](high-level-design.md) §1, §6, §24 (shell variables, `$env:` namespace, prompt, `pwd`/`exit`) | ADR-0022, ADR-0025 | `kernel/kernel.mtm` (`shell_preprocess`, `cwd_apply`, `env_lookup`, `var_find`/`shell_assign`/`shell_expand`, `g_cwd_path`, `g_cmd2`, `g_var_*`, `pwd`/`exit` commands), `tools/build_os.py` (Boot 13/14) | Boot smoke test (`shell_vars`, `shell_var_table_full`) | Implemented |
| NFR-01 | [`high-level-design.md`](high-level-design.md) §5 | ADR-0002 | `tools/build_os.py` (`pack_floppy`, `fat32_format.py`) | Build determinism | Implemented |
| NFR-02 | [`security-privacy.md`](security-privacy.md) §2 | — | `kernel/` | Code review; no I/O or external link | Implemented |
| NFR-03 | [`operations.md`](operations.md) §2 | — | `tools/build_os.py` | Measured timing recorded in the status snapshot | Implemented |
| NFR-04 | [`high-level-design.md`](high-level-design.md) §7 | ADR-0003 | `tools/build_os.py` | CI matrix (Windows) | Deferred |

## Gaps

NFR-04 is `Deferred` (ADR-0003): the Windows host build and CI byte-compare are implemented, but the Linux/macOS hosts wait on the Matum `x64-freestanding` port, so the cross-host CI matrix is not yet verifiable. FAT32 subdirectories are implemented (`FR-17`, ADR-0016 `Accepted`, verified by the `fat32_subdir` build check); long file names are implemented (FR-18, ADR-0017 `Accepted`, verified by the `fat32_lfn_read`/`fat32_lfn_write`/`fat32_lfn_delete` build checks); the `|` pipeline is implemented (FR-19, ADR-0018 `Accepted`, verified by the `shell_pipeline` build check); the chained `|` pipeline with `>`/`>>` composition is implemented (FR-20, ADR-0019 `Accepted`, verified by the `shell_pipeline` build check); the additional stdin consumers `wc`/`head`/`tail` are implemented (FR-21, ADR-0020 `Accepted`, verified by the `stdin_consumers` build check); FR-22 is implemented (ADR-0021 `Accepted`, TC-021 `Done`, verified by the `pipeline_redirect` build check): non-final `>`/`>>` redirection and the streaming stdin abstraction, which also amends FR-20's non-final-rejection clause (now composed per FR-22); FR-23 is implemented (ADR-0022 `Accepted`, TC-022 `Done`, verified by the `shell_vars`/`shell_var_table_full` build checks): the shell is renamed Hermes with a UNIX-style `root@hermes: <path> #` prompt (amended by ADR-0023, ADR-0024), PowerShell-style shell variables (`$name = value`, `$PWD`, `$env:OS`/`$env:ARCH`/`$env:SHELL`) with read-only protection and a fixed variable table, plus `pwd`/`exit` commands; all other requirements are traced to the implemented boot chain, kernel, block driver, FAT32, VFS, shell redirection, overwrite, append, delete, subdirectories and persistent interactive root disk (FR-13, ADR-0012, verified by the `persist_disk` build check; FR-14, ADR-0013, verified by the `fat32_append` build check; FR-15, ADR-0014, verified by the `fat32_delete` build check; FR-16, ADR-0015, verified by the `fat32_multicluster` build check; FR-17, ADR-0016, verified by the `fat32_subdir` build check; FR-18, ADR-0017, verified by the `fat32_lfn_read`/`fat32_lfn_write`/`fat32_lfn_delete` build checks); the C11 scaffold has been removed (ADR-0002). FR-12 (interactive debugger, ADR-0011) is implemented (TC-011): the COM1 monitor stops on `dbg`/`#BP`/`#DB` with fixed `DEBUG stop=<reason> rip=0x<hex>` markers and is verified by the `interactive_debugger` boot-smoke check; the kernel PE64 image outgrew the previous fixed MBR load window, so the fixed sector-count cap was removed in favor of loading the kernel by its actual size (a sector count patched into the boot sector; ADR-0002 revision 0.4).
