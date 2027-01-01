---
title: Append to a single-cluster FAT32 file through shell redirection
adr_id: ADR-0013
version: 0.2
status: Accepted
owner: funnyddq
last_reviewed: 2027-01-01
deciders: funnyddq
date: 2026-12-19
category: adr
source_of_truth: false
---

# ADR-0013 Append to a single-cluster FAT32 file through shell redirection

## 1. Context

ADR-0008 and ADR-0010 delivered `>` redirection (create and in-place overwrite of a single-cluster 8.3 file) and explicitly deferred append (`>>`) among the remaining FAT32 capabilities (ADR-0010 §3/§5). P7 planning selects append as P7.1, the smallest delta that completes the shell redirection pair.

The existing code fixes the same constraints that shaped ADR-0010:

- The shell command buffer is capped at 120 bytes (`g_cmd_len < 120`) and the capture buffer at 4096 bytes (`g_capture_buf`), so a redirected `echo` produces at most one cluster; every file the kernel can write is single-cluster.
- `fat32_find` already walks the root directory, resolves the cluster chain and records size, attribute, cluster and the matched directory-entry location (`g_fat32_found_*`); `fat32_write_file` already validates single-cluster and not-a-file before writing (ADR-0010 §2).
- `tools/fat32_format.py` already seeds the two-cluster `BIG.TXT` fixture, which the append path can reuse for the `append: file too large` rejection.
- Determinism (INV-08): runtime writes touch only the per-boot copy of the root disk, never the build-time images; a kernel change moves only the floppy image hash.

Scope boundary: append captured stdout to the end of an existing single-cluster 8.3 regular file. Delete, long file names, subdirectories, writable multi-cluster files and the `|` pipeline remain deferred.

## 2. Decision

1. **Shell redirection contract (`>>`).** `shell_exec` detects a `>>` operator (two consecutive `>` bytes) and maps the append outcome to fixed messages:

   | Situation | Message |
   | --- | --- |
   | Name exists as a single-cluster 8.3 regular file; content appended | `append ok` |
   | Name is absent | `append: no such file` |
   | Target has a multi-cluster chain, or appending would exceed one cluster | `append: file too large` |
   | Target entry is a directory or otherwise not a regular file | `append: not a file` |

   `redirect: missing command` and `redirect: missing path` are unchanged and shared with `>`. Append requires an existing file: `>` remains the create path, so `>>` never creates or allocates a cluster.

2. **FAT32 driver — `fat32_append_file(name11, content, size): i32`.** One entry point owns the append and returns a result code (`0` appended, `2` too large, `3` not a file, `4` no such file); the shell maps the code to the messages above.
   - `fat32_find` runs first; if the name is not found, return `4` with no write.
   - Reject a directory or otherwise non-regular entry (attribute bits `0x18` set) with `3`, and a target whose chain is not a single cluster (`fat32_next_cluster(cluster) < 0x0FFFFFF8`) or whose `new_size = g_fat32_file_size + size` exceeds the cluster capacity with `2`, all before any write.
   - Append overlays `content` at byte offset `g_fat32_file_size` of the existing cluster, sector by sector: for each cluster sector, read it into the ATA buffer, copy the overlapping append bytes, and write the sector back. Existing bytes before the offset are untouched and no zero-padding is applied, so the previous content is preserved.
   - Update only the directory entry's size field (offset +28) to `new_size` through one read-modify-write of the entry's sector. The cluster number and its end-of-chain FAT entry stay unchanged, so no FAT write and no cluster allocation happen.
   - The content cap stays the 4096-byte capture buffer; an append never allocates, frees or re-chains clusters.

3. **Fixture coverage.** No new fixture: `BIG.TXT` (two clusters) exercises the `append: file too large` rejection and `HELLO.TXT` / a `>`-created file exercise successful append. The root image is unchanged; the floppy image changes with the kernel, so only the floppy hash in `tools/golden-images.sha256` is regenerated in the implementation batch (INV-02).

4. **Tests.** The FAT32 boot round keeps the existing steps and gains append steps: create `/WRITE.TXT` with `>`, append with `>>`, `cat` shows original+appended; append to the pre-seeded `/HELLO.TXT`; `echo x >> /MISSING.TXT` prints `append: no such file`; `echo x >> /BIG.TXT` prints `append: file too large` and `cat /BIG.TXT` still returns its fixture marker. A new `fat32_append` boot check asserts these markers; the existing `fat32_mount`, `fat32_list`, `fat32_cat`, `fat32_write` and `fat32_overwrite` checks stay unchanged.

## 3. Consequences

Positive:

- `>>` completes the shell redirection pair (`>` create/overwrite, `>>` append) with the smallest possible path: no cluster allocation, no FAT mutation, only data bytes and the directory-entry size field change.
- The errors are distinct and machine-assertable (`append: no such file` / `append: file too large` / `append: not a file`), parallel to the `>` messages.

Negative and accepted trade-offs:

- `>>` does not create a missing file (POSIX `>>` would); `>` owns creation, keeping the append path allocate-free and its semantics unambiguous.
- Multi-cluster append, delete, long file names, subdirectories, writable multi-cluster files and the `|` pipeline remain deferred.
- An append is not crash-atomic: a fault mid-write can leave a torn file (there is no journal), the same trade-off accepted for overwrite in ADR-0010.
- The floppy image changes because the kernel changes, so its golden hash moves in the implementation batch.

Obligations created by this decision:

- Add `FR-14` (recorded as `Not started` in [`../requirements.md`](../requirements.md) and [`../traceability.md`](../traceability.md) during planning) and move it to `Implemented` when the batch lands.
- Update [`../high-level-design.md`](../high-level-design.md) §1/§6 (FAT32 driver, VFS and shell duties) and add a decision section for ADR-0013.
- Update [`../testing.md`](../testing.md) §3, [`../glossary.md`](../glossary.md) (`Append`; adjust `Output redirection`), [`../plan/roadmap.md`](../plan/roadmap.md) (P7), [`../development-status.md`](../development-status.md) and [`../../tracking/development-log.md`](../../tracking/development-log.md).
- Regenerate `tools/golden-images.sha256` (floppy only) and the derived `.ai` indexes / `context-map.md`; keep INV-05 (no new runtime or script dependency).

## 4. Alternatives considered

| Alternative | Why it was rejected |
| --- | --- |
| Make `>>` create a missing file (POSIX-like) | Reuses the create path under a second prefix and muddies the append/create distinction; the charter avoids POSIX compatibility and `>` already owns creation. |
| Append by delete + recreate | Needs cluster freeing and directory-entry reuse; appending in place needs neither and cannot leave a missing file on failure. |
| Support multi-cluster append in the same batch | Needs chain growth and multi-step FAT rewrites; the capture buffer caps at one cluster, so it adds no capability the redirect path can currently exercise. Deferred until multi-cluster files are writable. |
| Implement delete first instead of append | Append is the smaller delta and the natural companion to `>`; delete needs new cluster-freeing machinery. |

## 5. Review triggers

- Revisit when delete, long file names, subdirectories, writable multi-cluster files or the `|` pipeline are scheduled.
- Revisit if create-on-append (POSIX) semantics are wanted, or if the capture buffer grows beyond one cluster.
- Revisit if append must preserve timestamps or attributes (the current entry carries zero timestamps and the archive bit, which append leaves untouched).
