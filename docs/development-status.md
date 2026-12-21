---
title: Current Development Status
doc_id: STATUS
version: 0.29
status: Accepted
owner: funnyddq
last_reviewed: 2026-12-21
category: overview
source_of_truth: true
---

# Current Development Status

> **Snapshot date: 2026-12-21.** This file is a snapshot of current state and is rewritten in full after each batch. History lives in [`development-log.md`](./development-log.md) (append-only; locate with `grep -n '^## '`); navigation is in [`context-map.md`](./context-map.md); the document map is maintained only in [`index.md`](./index.md). **Session-start reading**: `python tools/check_context_budget.py --boot` → all of this file → the latest record under `.ai/sessions/` → `context-map.md` to locate sections → read 1–3 sections.

## Current phase: P14 complete — P15 planning (shell pipeline completion, ADR-0021 `Proposed` / TC-021 `Draft`)

- **Completed**: P1 (TC-001 / ADR-0001); P2 boot chain, kernel entry, console and deterministic image (TC-002 / ADR-0002); NFR-04 Windows host CI build + byte-compare (TC-003 / ADR-0003); P3 boot-time panic report protocol (TC-004 / ADR-0004); P3 documentation site (TC-005 / ADR-0005); P4 floppy boot + full-disk FAT32 root at `/` (TC-006 / ADR-0006); P3 Golden image comparison (TC-007 / ADR-0007); P4 shell output redirection + minimal FAT32 write (TC-008 / ADR-0008); P3 runtime guards as sanitizer equivalents (TC-009 / ADR-0009); P5.1 FAT32 in-place overwrite through `>` redirection (TC-010 / ADR-0010); P6.1 persistent FAT32 root disk for interactive runs (TC-012 / ADR-0012); P5.2 interactive debugger monitor over COM1 (TC-011 / ADR-0011); P7.1 FAT32 append through `>>` redirection (TC-013 / ADR-0013); P8.1 FAT32 delete through the `rm` command (TC-014 / ADR-0014); P9.1 writable multi-cluster files through `>`/`>>` (TC-015 / ADR-0015); P10 FAT32 subdirectories through `mkdir`/`cd`/`rmdir` (TC-016 / ADR-0016); P11 FAT32 VFAT long file names through read/write/delete (TC-017 / ADR-0017); P12 shell `|` pipeline (TC-018 / ADR-0018); P13 shell chained `|` pipeline and `|` + `>`/`>>` composition (TC-019 / ADR-0019); P14 shell stdin consumers `wc`/`head`/`tail` (TC-020 / ADR-0020).
- **Planned**: P15.1 shell pipeline completion — non-final `>`/`>>` redirection plus a streaming stdin abstraction (ADR-0021 `Proposed`, TC-021 `Draft`), awaiting the owner's acceptance before implementation.
- **Deferred**: NFR-04 cross-host byte-identity — Linux/macOS hosts wait on the Matum `x64-freestanding` port; compiler-emitted sanitizer instrumentation, stack canary and fuzz targets (ADR-0009 §2.5, roadmap P3); a true concurrent streaming model (non-goal until the kernel gains multitasking).

| Date | Card | Content |
| --- | --- | --- |
| 2026-12-18 | TC-001 / ADR-0001 | Bootstrapped the repository: documentation framework, gates, `.ai` runtime, CI matrix. |
| 2026-12-18 | TC-002 / ADR-0002 | First bootable kernel: `boot sector → Stage2 → PE64` boot chain, long-mode kernel, console, PMM/VMM, deterministic image, Bochs boot smoke test. |
| 2026-12-18 | TC-003 / ADR-0003 | Windows host CI build: `--out` + sha256 image hash, two-pass byte-compare; Linux/macOS hosts deferred. |
| 2026-12-18 | TC-004 / ADR-0004 | Boot-time panic report protocol: stable `PANIC code=… desc=…` + 15-GPR dump, table-driven codes; MBR load window 64→128 sectors (ADR-0002 0.2). |
| 2026-12-18 | TC-005 / ADR-0005 | Documentation site: VitePress renders `docs/**` as a derived view plus a compile/Bochs/boot getting-started guide; INV-05 narrowed. |
| 2026-12-18 | TC-006 / ADR-0006 | Floppy boot + full-disk FAT32 root mounted at `/`: ATA PIO block driver, read-only FAT32 driver, single-mount VFS, `ls`/`cat` shell commands, two deterministic images. |
| 2026-12-18 | TC-008 / ADR-0008 | Shell output redirection + minimal FAT32 write: `echo <text> > /NAME` creates a single-cluster file (`outw` ATA write, cluster alloc, 8.3 directory entry); overwrite/delete/LFN remained deferred then. |
| 2026-12-18 | TC-007 / ADR-0007 | Golden image comparison: a checked-in sha256 manifest (`tools/golden-images.sha256`) plus `--check-golden`; the CI `build-image` job checks the manifest on pass 1 and byte-compares both images across two passes. |
| 2026-12-19 | TC-009 / ADR-0009 | Kernel runtime guards: `guard(cond, desc)` panics with stable code `0x90`, three invariants guarded (shell command buffer, PMM frame scan, FAT32 directory-entry offset), `santest` hook + `sanity_guard` boot-smoke check; golden manifest regenerated. |
| 2026-12-19 | TC-010 / ADR-0010 | FAT32 in-place overwrite: `>` creates or overwrites a single-cluster 8.3 file (same cluster, zero-padded tail, size field updated, no FAT write); stable messages (`write: file too large` / `not a file` / `no space`, `write: file exists` retired); two-cluster `BIG.TXT` fixture; both golden hashes regenerated; new `fat32_overwrite` check. |
| 2026-12-19 | TC-012 / ADR-0012 | Persistent FAT32 root disk for interactive runs: `--run-gui --persist` creates/reuses/keeps `<out_dir>/atalanta-persist-root.img` across Bochs launches, `run.bat` enables it, non-persistent runs stay ephemeral; new non-Bochs `persist_disk` build check; golden hashes unchanged. |
| 2026-12-19 | TC-011 / ADR-0011 | Interactive debugger monitor over COM1: `dbg`/`#BP`/`#DB` stops with fixed `DEBUG stop=<reason> rip=0x<hex>` / `dbg> ` markers, `regs`/`x`/`w`/`bp`/`bc`/`bl`/`si`/`c`/`help`/`halt` commands; new `interactive_debugger` boot check; floppy golden hash regenerated. The debugger grew the PE64 kernel past the fixed MBR load window, so the fixed sector-count cap was removed — the MBR now loads the kernel by an actual-size sector count patched into the boot sector (ADR-0002 0.4) — recorded as a deviation (boot chain was outside the card whitelist; the owner asked not to limit the kernel size). |
| 2026-12-19 | TC-013 / ADR-0013 | FAT32 append through `>>` redirection: `echo <text> >> /NAME` appends captured stdout to the end of an existing single-cluster 8.3 file (`append ok`), with stable rejections `append: no such file` / `append: file too large` / `append: not a file`; no cluster allocation or FAT write (only data bytes + the directory-entry size field change); new `fat32_append` boot check; floppy golden hash regenerated (root image unchanged). |
| 2026-12-19 | TC-014 / ADR-0014 | FAT32 delete through the `rm` shell command: `rm /NAME` deletes an existing single-cluster or multi-cluster 8.3 regular file (`rm ok`) by freeing its whole cluster chain in both FAT copies and tagging the directory entry free; stable rejections `rm: no such file` / `rm: not a file` / `rm: missing path`; no FSInfo update; new `fat32_delete` boot check; floppy golden hash regenerated (root image unchanged). |
| 2026-12-20 | TC-015 / ADR-0015 | Writable multi-cluster files through `>`/`>>`: `g_capture_buf` grows to four clusters (`u8[16384]`, `MAX_CAPTURE`), a new `emit <n>` shell command generates the repeating `0123456789ABCDEF` pattern, and `fat32_write_file`/`fat32_append_file` create, overwrite and append a regular 8.3 file up to four clusters by allocating/linking/zero-padding or freeing tail clusters (grow/shrink); result code `5` maps to `append: no space`; new `fat32_multicluster` boot check (the two-cluster `BIG.TXT` becomes the grow/shrink target); floppy golden hash regenerated (root image unchanged). |
| 2026-12-20 | TC-016 / ADR-0016 | FAT32 subdirectories through `mkdir`/`cd`/`rmdir`: a kernel-global `g_cwd_cluster` plus component-wise path resolution; `mkdir`/`cd`/`rmdir` create, enter and remove a directory (writing `.`/`..` dot entries with attribute `0x10`), and `ls`/`cat`/`rm`/`>`/`>>` operate on nested absolute and relative paths; new `fat32_subdir` boot check; floppy golden hash regenerated (root image unchanged). |
| 2026-12-20 | TC-017 / ADR-0017 | FAT32 VFAT long file names through read/write/delete: LFN read assembles the `0x0F` entries preceding each short entry (sequence byte, 13 UTF-16LE code units per entry, checksum at offset 13) and accepts the assembled name only when the checksum matches, else falls back to 8.3; LFN write (`>`/`>>`/`mkdir`) writes the LFN entries, a generated short alias and the checksum; UTF-8 <-> UTF-16LE conversion; case-sensitive byte-wise long-name matching; and LFN-aware delete frees the preceding LFN entries with the short entry; `fat32_find_free_dir_entry` locates N+1 contiguous free entries. New `fat32_lfn_read`/`fat32_lfn_write`/`fat32_lfn_delete` boot checks; `tools/fat32_format.py` seeds `LongFileName.TXT` (`LONGFI~1.TXT`); both golden hashes regenerated. |
| 2026-12-21 | TC-018 / ADR-0018 | Shell `|` pipeline: a single-stage `|` operator feeds one command's captured stdout to a second command's stdin — `shell_exec` scans for `|`/`>`, splits at a single `|`, runs the left command with `g_capture = 1`, promotes `g_capture_buf` to stdin via the new `g_stdin_active`/`g_stdin_len` globals, and runs the right command with `g_capture = 0`; bare `cat` echoes stdin; chained or `>`-mixed `|` prints `pipeline: unsupported` and an empty side prints `pipeline: missing command`. New `shell_pipeline` boot check (Boot 10); floppy golden hash regenerated (root image unchanged). |
| 2026-12-21 | TC-019 / ADR-0019 | Shell chained `|` pipeline with `>`/`>>` composition: `shell_exec` splits the trimmed line on `|` into N stages run left-to-right; an empty stage prints `pipeline: missing command` and a `>` in a non-final stage prints `pipeline: unsupported`; every non-final stage runs with `g_capture = 1` and its `g_capture_buf` is copied into the new `g_stdin_buf[16384]` (double-buffer hand-off) for the next stage, and the final stage runs with `g_capture = 0` or, with `>`/`>>`, reuses the existing `fat32_write_file`/`fat32_append_file` path; bare `cat` echoes `g_stdin_buf`. Extended `shell_pipeline` boot check (Boot 10); floppy golden hash regenerated (root image unchanged). |
| 2026-12-21 | TC-020 / ADR-0020 | Shell stdin consumers `wc`/`head`/`tail`: three commands each read a file path or (with no path) the piped `g_stdin_buf`; `wc` prints `<lines> <words> <bytes>` (whitespace-split words via a new decimal formatter), `head`/`tail` print the first/last 10 lines verbatim (no flags), `wc`/`head` stream the cluster chain and `tail` buffers the whole ≤ 16384-byte input in the reused `g_stdin_buf`; stable `<cmd>: missing input` / `<cmd>: file not found` messages. New `stdin_consumers` boot check (Boot 11); floppy golden hash regenerated (root image unchanged). |

## Status highlights

- **Target**: a small x86-64 long-mode kernel in Matum, assembled/linked by Tatum, producing deterministic images ([`charter.md`](./charter.md), [`high-level-design.md`](./high-level-design.md)).
- **Boot chain**: boot floppy `boot sector → Stage2 loader → PE64 kernel`; the MBR loads the PE64 kernel from LBA 5 by a sector count patched into the boot sector from the kernel's actual size (ADR-0002 0.4); the loader builds a 4-level identity map and calls `kernel_main` via the Win64 ABI (ADR-0002). The data medium is a separate full-disk FAT32 volume on `ata0-master` (ADR-0006).
- **Kernel**: VGA/COM1 console, PIC+IDT with `#UD`/`#PF`/`#DB`/`#BP` dispatch, bitmap PMM, 4-level VMM, PS/2 + serial input, shell CLI, ATA PIO block driver, FAT32 driver (read + single-cluster create, in-place overwrite, append, delete, multi-cluster create/overwrite/append up to four clusters, subdirectories through component-wise path resolution, and VFAT long file names with UTF-8/UTF-16LE conversion and generated short aliases), single-mount VFS at `/` with `ls`/`cat` and `>`/`>>` redirection plus the `rm`, `emit`, `mkdir`, `cd` and `rmdir` commands, the chained `|` pipeline (single-stage and multi-stage, plus `|` composed with `>`/`>>`) with bare `cat` plus the `wc`/`head`/`tail` stdin consumers (`g_stdin_buf` double-buffer hand-off plus `g_stdin_active`/`g_stdin_len`), `guard(cond, desc)` runtime invariant checks (ADR-0009), and the COM1 interactive debugger monitor (ADR-0011) ([`kernel/kernel.mtm`](../kernel/kernel.mtm)).
- **Build**: two deterministic images — `atalanta-floppy.img` (1.44 MiB boot floppy) and `atalanta-root.img` (64 MiB full-disk FAT32 with `HELLO.TXT` + two-cluster `BIG.TXT` + long-named `LongFileName.TXT`, Python-stdlib formatter) ([`tools/build_os.py`](../tools/build_os.py), [`tools/fat32_format.py`](../tools/fat32_format.py)). The interactive launcher boots from per-launch copies under `dist/`; with `--persist` (used by `run.bat`) the FAT32 root disk is `dist/atalanta-persist-root.img`, created on first use and kept across launches (ADR-0012).
- **Tests**: 6 CTest document gates plus the `tools/build_os.py` boot smoke test (Bochs, `0xE9` + COM1, 25 checks: 1 build + 1 `persist_disk` launcher check + 23 boot, including `interactive_debugger`, `fat32_overwrite`, `fat32_append`, `fat32_delete`, `fat32_multicluster`, `fat32_subdir`, `fat32_lfn_read`, `fat32_lfn_write`, `fat32_lfn_delete`, `shell_pipeline`, `stdin_consumers` and `sanity_guard`); `--check-golden` adds an opt-in `golden_image` check against the sha256 manifest (26 checks total); `--build-only --check-golden` runs 3 checks.
- **Documents**: ADR-0001–0020 Accepted, ADR-0021 Proposed; FR-01–FR-21 implemented, FR-22 planned (`Not started`); NFR-01–NFR-03 implemented; NFR-04 Windows host done, cross-host deferred.

## Next steps (recommended order)

1. Accept ADR-0021 and confirm TC-021, then implement P15.1 — non-final `>`/`>>` redirection plus the streaming stdin abstraction (the last ADR-0019 §5 items).
2. Port Matum's `x64-freestanding` target to Linux/macOS to un-defer NFR-04's cross-host byte-identity.
3. Revisit compiler-emitted instrumentation (stack canary / bounds checks) and fuzz targets when Matum gains an instrumentation pass or a parser surface grows (ADR-0009 §5).

## Open items and known issues

| Item | Current state | Where it goes |
| --- | --- | --- |
| NFR-04 cross-host CI matrix | Windows host build + byte-compare implemented; Linux/macOS deferred on the Matum `x64-freestanding` port | [`.github/workflows/ci.yml`](../.github/workflows/ci.yml), [`traceability.md`](./traceability.md) NFR-04 |
| Shell `|` pipeline extensions | Implemented: single-stage and chained `|` plus `|` + `>`/`>>` composition (ADR-0019 `Accepted`) and the stdin consumers `wc`/`head`/`tail` (ADR-0020 `Accepted`); planned: non-final `>`/`>>` redirection plus a streaming stdin abstraction (ADR-0021 `Proposed`, TC-021 `Draft`) | [`adr/0019-shell-chained-pipeline.md`](./adr/0019-shell-chained-pipeline.md) §2/§5, [`adr/0020-shell-stdin-consumers.md`](./adr/0020-shell-stdin-consumers.md) §2/§5, [`adr/0021-shell-pipeline-completion.md`](./adr/0021-shell-pipeline-completion.md) §2/§5, [`plan/roadmap.md`](./plan/roadmap.md) P13/P14/P15 |
| Persistent root disk staleness | Accepted trade-off of ADR-0012 (RISK-09): the persistent image outlives fixture changes; delete `atalanta-persist-root.img` to reformat, size mismatch is rejected with a clear message | [`adr/0012-persistent-root-disk.md`](./adr/0012-persistent-root-disk.md) §3/§5, [`operations.md`](./operations.md) §3 |
| Compiler instrumentation and stack canary | Not supported by Matum's `x64-freestanding` target; the manual `guard` primitive is the current sanitizer equivalent | [`adr/0009-kernel-runtime-guards.md`](./adr/0009-kernel-runtime-guards.md) §2.5, §5 |
| Debugger monitor trust boundary | The COM1 monitor has no authentication; it is a trusted developer channel, not a security boundary | [`security-privacy.md`](./security-privacy.md) §5, [`adr/0011-interactive-debugger.md`](./adr/0011-interactive-debugger.md) |

## Key numbers (measured 2026-12-21)

| Metric | Value |
| --- | --- |
| CTest cases registered | 6 (document gates) |
| Boot smoke checks | 25 (`build_os.py`: 1 build + 1 `persist_disk` + 23 boot); 26 with `--check-golden` (`golden_image`); 3 with `--build-only --check-golden` |
| Requirements | 22 FR + 4 NFR (FR-01–FR-21 implemented, FR-22 planned; NFR-01–NFR-03 implemented; NFR-04 Windows done, cross-host deferred) |
| ADRs | 21 (20 Accepted, 1 Proposed) |
| Task cards | 21 (20 Done, 1 Draft) |
| Controlled documents | re-measured by `check_docs.py` after this batch |
| `AGENTS.md` size | within the 16 KB ceiling (`tools/check_context_budget.py`) |

## Document map and maintenance

- The map is maintained only in [`index.md`](./index.md) §1; navigation is in [`context-map.md`](./context-map.md).
- This file is rewritten in full after each batch and keeps only current facts.
- Size ceilings: status ≤ 24 KB, one handoff ≤ 8 KB, one card ≤ 24 KB, `AGENTS.md` ≤ 16 KB.
