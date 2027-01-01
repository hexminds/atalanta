---
title: Writable multi-cluster 8.3 files through the shell > and >> redirection
adr_id: ADR-0015
version: 0.2
status: Accepted
owner: funnyddq
last_reviewed: 2027-01-01
deciders: funnyddq
date: 2026-12-19
category: adr
source_of_truth: false
---

# ADR-0015 Writable multi-cluster 8.3 files through `>` and `>>` redirection

## 1. Context

ADR-0008 created single-cluster files only. ADR-0010 (`>` in-place overwrite) and ADR-0013 (`>>` append) each rejected multi-cluster targets with `file too large` and re-deferred "writable multi-cluster files", because the kernel-side capture buffer is one cluster (4096 bytes) and the write path had no chain-growing machinery. ADR-0014 then added delete with full cluster-chain freeing. Every primitive the write path needs now exists — `fat32_next_cluster` (walk), `fat32_alloc_cluster` (allocate), `fat32_write_fat_entry` (link/unlink in both FAT copies) and multi-cluster read in `vfs_cat`. Writable multi-cluster files are therefore the last CRUD gap: `ls`/`cat`/`rm` already handle multi-cluster files, but `>`/`>>` still cannot produce or modify a file larger than one 4096-byte cluster.

The existing code fixes the constraints that shape the decision:

- `g_capture_buf` is `u8[4096]` and `kputc` caps capture at 4096 bytes, so a redirected command can never emit more than one cluster; `fat32_write_file`/`fat32_append_file` return `2` when the target chain has a second cluster (`next < 0x0FFFFFF8`) or the write would exceed one cluster.
- `fat32_create_new` allocates exactly one cluster; no code writes data across a chain or grows/shrinks a chain.
- `tools/fat32_format.py` seeds `BIG.TXT` as a two-cluster chain (4 -> 5, 5000 bytes) — a ready target for overwrite/append — but no shell command can emit more than 4096 bytes, so no boot round can currently exercise a multi-cluster write.
- Determinism (INV-02/INV-08): the root image must stay byte-identical, so the multi-cluster path must not require a new or larger fixture; the test content must be generated at runtime.

Scope boundary: `>` (create-or-overwrite) and `>>` (append) may produce or modify an 8.3 regular file up to a fixed kernel-side maximum of four clusters (16384 bytes); writing a file larger than that maximum, long file names, subdirectories and the `|` pipeline remain deferred.

## 2. Decision

1. **Capture buffer grows to four clusters.** `g_capture_buf` becomes `u8[16384]` and `kputc` caps capture at 16384 bytes (`MAX_CAPTURE`, four clusters × 4096). The capture bound is the maximum size a single `>`/`>>` can write; output beyond it is silently truncated exactly as it is today. The existing `cluster_bytes = g_fat32_sectors_per_cluster * 512` expression (4096 on the current volume) remains the per-cluster stride used by every new multi-cluster loop, so the code stays correct if the cluster geometry ever changes.

2. **Deterministic bulk-output command `emit <n>`.** To exercise the multi-cluster path without a fixture change, the shell gains `emit <n>`, which prints exactly `n` bytes (0 ≤ `n` ≤ 65535) of the repeating 16-byte pattern `0123456789ABCDEF`, with no trailing newline; a missing or non-numeric count prints `emit: bad count`. Because the pattern repeats every 16 bytes, byte `k` is `pattern[k & 15]`, so a cluster boundary (4096, a multiple of 16) is straightforward to assert. `emit` is added to the `help` command list.

3. **`fat32_write_file` generalized (create-or-overwrite).** Result codes stay `0` created, `1` overwritten, `2` too large (`size > MAX_CAPTURE` — unreachable through capture, kept defensively), `3` not a regular file, `4` no space.
   - Absent name: allocate `ceil(size / cluster_bytes)` clusters, link them (each new cluster's FAT entry set to the next cluster, the last to `0x0FFFFFF8`), write `size` data bytes across the chain zero-padding the final cluster's tail, and write the directory entry (first cluster + size). If any allocation fails, free every newly allocated cluster and return `4`.
   - Existing regular file: count the existing chain, then
     - if it has more clusters than `ceil(size / cluster_bytes)`, unlink and free the excess tail (set the new last cluster's FAT entry to `0x0FFFFFF8`, zero the freed entries via `fat32_write_fat_entry(cluster, 0)`);
     - if it has fewer, allocate and link the additional clusters first — if any allocation fails, free only the newly allocated tail and return `4` without touching the file's data or size;
     - then write `size` bytes across the chain (zero-padding the final cluster's tail) and update the directory-entry size field. The cluster number and any new end-of-chain link are written through `fat32_write_fat_entry`, which updates both FAT copies.
   - `g_fat32_found_lba`/`g_fat32_found_off` (recorded by `fat32_find`) are reused to update the size field, exactly as the single-cluster path does today.

4. **`fat32_append_file` generalized.** Result codes stay `0` appended, `2` too large (`new_size > MAX_CAPTURE`), `3` not a regular file, `4` no such file, plus a new `5` no space (allocation failure while growing).
   - Absent name → `4`; non-regular entry → `3` (unchanged).
   - `new_size = g_fat32_file_size + size`; if `new_size > MAX_CAPTURE`, return `2` before any write.
   - Count the existing chain; if it has fewer clusters than `ceil(new_size / cluster_bytes)`, allocate and link the additional clusters first — on allocation failure free the newly allocated tail and return `5` without touching data or size.
   - Overlay `content` at byte offset `g_fat32_file_size` across the chain sector by sector (read sector, copy the overlapping append bytes, write back), exactly generalizing the single-cluster overlay; prior bytes stay untouched, no zero-padding and no FAT write beyond the newly linked tail. Update the directory-entry size field to `new_size`.
   - The shell maps `5` to a new stable message `append: no space`, parallel to the existing `write: no space`; the other `append:`/`write:` messages are unchanged.

5. **Tests.** The Boot 6 FAT32 round keeps the existing single-cluster create/overwrite/append/delete steps and gains a multi-cluster round driven by `emit`: `emit 5000 > /MULTI.TXT` prints `write ok` and `cat /MULTI.TXT` reads back the two-cluster pattern; `echo tiny > /BIG.TXT` prints `write ok` and `cat /BIG.TXT` returns `tiny\n` (overwrite-shrink of a two-cluster file to one cluster); `emit 16000 > /BIG.TXT` prints `write ok` and `cat /BIG.TXT` reads back the four-cluster pattern (overwrite-grow); `emit 500 >> /BIG.TXT` prints `append: file too large` and `cat /BIG.TXT` is unchanged (`new_size` would exceed 16384); `emit 3200 >> /MULTI.TXT` prints `append ok` and `cat /MULTI.TXT` reads back the grown three-cluster pattern (append crossing a cluster boundary). A new `fat32_multicluster` boot check asserts these markers. The existing `fat32_mount`, `fat32_list`, `fat32_cat` and `fat32_write` checks stay unchanged; the `fat32_overwrite` and `fat32_append` checks are updated because the two-cluster `BIG.TXT` is no longer "too large" (it becomes a writable multi-cluster target), and the `>` "file too large" path becomes unreachable through capture. The default build flow runs 19 checks (20 with `--check-golden`).

## 3. Consequences

Positive:

- `>` and `>>` now complete the writable CRUD surface for multi-cluster files: create, read, overwrite, append and delete all work on files up to four clusters (16384 bytes), removing the last "single-cluster only" restriction from ADR-0008/ADR-0010/ADR-0013.
- The change reuses the existing primitives (`fat32_next_cluster`, `fat32_alloc_cluster`, `fat32_write_fat_entry`, `vfs_cat`) and adds only chain-counting, chain-extension and chain-tail-free logic; the tail-free loop is the same loop `fat32_delete_file` already uses.
- The `emit` command is a deterministic content source, so the multi-cluster write path is boot-tested without changing the root image (INV-02/INV-08).

Negative and accepted trade-offs:

- A write or append that grows a file is not crash-atomic (as in ADR-0010/ADR-0013/ADR-0014): a fault mid-chain can leave a partially linked chain or a torn FAT (there is no journal).
- Capture still silently truncates output beyond 16384 bytes; writing a file larger than four clusters remains deferred.
- The "file too large" rejection moves from the one-cluster bound to the `MAX_CAPTURE` bound: the `>` "file too large" path is now unreachable through capture (kept defensively), and the `>>` overflow path plus the new `append: no space` path are code-review-only (there is no larger-than-four-cluster fixture, and the volume is far from full).
- The floppy image changes because the kernel changes, so its golden hash moves in the implementation batch (the root image hash is unchanged).

Obligations created by this decision:

- Add `FR-16` (recorded as `Not started` in [`../requirements.md`](../requirements.md) and [`../traceability.md`](../traceability.md) during planning) and move it to `Implemented` when the batch lands.
- Update [`../high-level-design.md`](../high-level-design.md) §1/§6 (FAT32 driver and shell duties) and add a decision section for ADR-0015.
- Update [`../testing.md`](../testing.md) §3 (check count), [`../glossary.md`](../glossary.md) (add `Multi-cluster write`/`emit`), [`../plan/roadmap.md`](../plan/roadmap.md) (P9), [`../development-status.md`](../development-status.md) and [`../../tracking/development-log.md`](../../tracking/development-log.md).
- Regenerate `tools/golden-images.sha256` (floppy only) and the derived `.ai` indexes / `context-map.md`; keep INV-05 (no new runtime or script dependency).

## 4. Alternatives considered

| Alternative | Why it was rejected |
| --- | --- |
| Grow `g_cmd` and use a very long `echo` to emit more than 4096 bytes | Touches the shell input buffer (`u8[128]`, guarded by INV "shell command buffer overflow") and the serial line path, more invasive than a dedicated bulk emitter, and a 16 KiB command line is fragile in the boot harness. |
| Test multi-cluster growth only through many repeated `>>` appends (no new command) | Verbose (~35 steps), slow, and only exercises the append path — it cannot test `>` creating or overwriting a multi-cluster file, which is the core of this change. |
| Require a larger or new fixture in `tools/fat32_format.py` | Changes the root image bytes and its golden hash (INV-02/INV-08); generating the test content at runtime keeps the root image untouched. |
| Keep the single-cluster `file too large` rejections and only make `rm` multi-cluster | Leaves `>`/`>>` unable to write the multi-cluster files the rest of the stack already reads and deletes, so CRUD stays incomplete. |
| Implement subdirectories, long file names or the `|` pipeline first | Larger surfaces with more deferred dependencies (ADR-0006/ADR-0008); writable multi-cluster is the smallest remaining CRUD gap and reuses existing primitives. |

## 5. Review triggers

- Revisit when files larger than four clusters (or a configurable maximum) must be written, when subdirectories, long file names or the `|` pipeline are scheduled, or when write/append must be crash-atomic (journal).
- Revisit if the silent capture truncation must become a user-visible error.
- Revisit the `emit` command if it outlives its test purpose (it is user-visible, not test-only).
