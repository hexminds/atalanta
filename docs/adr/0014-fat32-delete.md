---
title: Delete a FAT32 file through the shell rm command
adr_id: ADR-0014
version: 0.2
status: Accepted
owner: funnyddq
last_reviewed: 2027-01-01
deciders: funnyddq
date: 2026-12-19
category: adr
source_of_truth: false
---

# ADR-0014 Delete a FAT32 file through the shell `rm` command

## 1. Context

ADR-0006 mounted a full-disk FAT32 volume read-only at `/` and deferred write/delete/LFN. ADR-0008 added a minimal single-cluster create path, ADR-0010 added in-place single-cluster overwrite, and ADR-0013 added single-cluster append — each re-deferring delete because "delete needs new cluster-freeing machinery" (ADR-0013 §4). Create, read, overwrite and append now exist, so delete is the last missing CRUD operation. P8 planning selects delete as the smallest delta that completes the filesystem shell surface.

The existing code fixes the constraints that shape the decision:

- `fat32_find` already records the matched directory-entry location (`g_fat32_found_lba`, `g_fat32_found_off`), the entry attribute (`g_fat32_found_attr`) and the first cluster, alongside `g_fat32_file_size`; `fat32_next_cluster` already walks a cluster chain and `fat32_write_fat_entry(cluster, value)` already read-modify-writes both FAT copies while preserving the top 4 bits.
- `tools/fat32_format.py` seeds `BIG.TXT` as a two-cluster chain (4 -> 5), a ready fixture for exercising the cluster-freeing loop against a multi-cluster file.
- `fat32_alloc_cluster` scans the FAT linearly for the first free entry (`0`) and never reads the FSInfo free count (ADR-0008), so a delete does not need to maintain FSInfo for the kernel to reuse freed clusters.
- Determinism (INV-08): runtime writes touch only the per-boot copy of the root disk, never the build-time images; a kernel change moves only the floppy image hash.

Scope boundary: delete an existing single-cluster or multi-cluster 8.3 regular file. Deleting directories (`rmdir`), long file names, subdirectories, writable multi-cluster files and the `|` pipeline remain deferred.

## 2. Decision

1. **Shell command `rm`.** `shell_exec_body` gains a `rm` branch: `rm /NAME` deletes an existing 8.3 regular file. `rm` with no path prints `rm: missing path`. The outcome maps to fixed messages:

   | Situation | Message |
   | --- | --- |
   | Existing single-cluster or multi-cluster 8.3 regular file deleted | `rm ok` |
   | Name is absent | `rm: no such file` |
   | Target entry is a directory or otherwise not a regular file | `rm: not a file` |
   | No path after `rm` | `rm: missing path` |

   The `help` command list gains `rm`; `ls`, `cat`, `>` and `>>` are unchanged.

2. **FAT32 driver — `fat32_delete_file(name11): i32`.** One entry point owns the delete and returns a result code (`0` deleted, `1` no such file, `2` not a regular file); the shell maps the code to the messages above.
   - `fat32_find` runs first; if the name is not found, return `1` with no write.
   - Reject a non-regular entry — first cluster below 2, or a directory/volume attribute (`g_fat32_found_attr & 0x18` set) — with `2`, before any write.
   - Free the whole cluster chain: starting at the file's first cluster, loop `next = fat32_next_cluster(cur)`, `fat32_write_fat_entry(cur, 0)`, `cur = next` while `cur` is a valid cluster (`2 <= cur < 0x0FFFFFF8`). Both FAT copies are updated by the existing helper, so a multi-cluster file frees every cluster in its chain (`BIG.TXT` frees clusters 4 and 5). The loop terminates on an end-of-chain marker or an out-of-range value; it never panics.
   - Mark the matched directory entry deleted: read the entry's sector (`g_fat32_found_lba`) into the ATA buffer, set its first byte to `0xE5` at offset `g_fat32_found_off`, and write the sector back. The remaining 31 bytes of the entry are left as-is; a first byte of `0xE5` is what `vfs_list`, `fat32_find` and `fat32_find_free_dir_entry` already treat as free.
   - The FSInfo free-count / next-free fields are not updated: the kernel allocates by linear FAT scan and never reads FSInfo (ADR-0008), so the on-disk FSInfo free count is allowed to lag. This is the same trade-off the create path already accepts.
   - Delete never writes file data sectors; it only zeroes FAT entries and tags the directory entry.

3. **Tests.** The FAT32 boot round (Boot 6) keeps the existing steps and gains delete steps: `rm /WRITE.TXT` (a single-cluster `>`-created file), `cat /WRITE.TXT` returns `cat: file not found`; `rm /BIG.TXT` (a two-cluster file) and `cat /BIG.TXT` returns `cat: file not found`; `rm /MISSING.TXT` prints `rm: no such file`; a follow-up `echo ... > /REUSED.TXT` still prints `write ok` and `cat /REUSED.TXT` reads it back, proving the freed clusters are allocatable again. A new `fat32_delete` boot check asserts these markers; the existing `fat32_mount`, `fat32_list`, `fat32_cat`, `fat32_write`, `fat32_overwrite` and `fat32_append` checks stay unchanged.

## 3. Consequences

Positive:

- `rm` completes the CRUD surface (create `>`, read `ls`/`cat`, update `>`/`>>`, delete `rm`) and works for both single-cluster and multi-cluster files with no new directory-entry or FAT machinery beyond the existing helpers.
- The failure messages are distinct and machine-assertable (`rm ok` / `rm: no such file` / `rm: not a file`), parallel to the `>`/`>>` messages.

Negative and accepted trade-offs:

- Deleting a directory (`rmdir`), long file names, subdirectories, writable multi-cluster files and the `|` pipeline remain deferred.
- A delete is not crash-atomic: a fault mid-chain-free can leave a partially freed cluster chain or a torn FAT (there is no journal), the same trade-off accepted for overwrite (ADR-0010) and append (ADR-0013).
- The on-disk FSInfo free-count lags after a delete; the kernel does not read it, so this is invisible to the kernel and only observable to external tools that trust FSInfo.
- The floppy image changes because the kernel changes, so its golden hash moves in the implementation batch (the root image hash is unchanged).

Obligations created by this decision:

- Add `FR-15` (recorded as `Not started` in [`../requirements.md`](../requirements.md) and [`../traceability.md`](../traceability.md) during planning) and move it to `Implemented` when the batch lands.
- Update [`../high-level-design.md`](../high-level-design.md) §1/§6 (FAT32 driver and shell duties) and add a decision section for ADR-0014.
- Update [`../testing.md`](../testing.md) §3, [`../glossary.md`](../glossary.md) (add `Delete`), [`../plan/roadmap.md`](../plan/roadmap.md) (P8), [`../development-status.md`](../development-status.md) and [`../../tracking/development-log.md`](../../tracking/development-log.md).
- Regenerate `tools/golden-images.sha256` (floppy only) and the derived `.ai` indexes / `context-map.md`; keep INV-05 (no new runtime or script dependency).

## 4. Alternatives considered

| Alternative | Why it was rejected |
| --- | --- |
| Support delete only for single-cluster files (reject multi-cluster with a "too large" message) | A `rm: file too large` for delete is nonsensical; the chain walk already exists in `fat32_next_cluster`, so freeing a multi-cluster chain is the same loop, and `BIG.TXT` is a ready test target. |
| Mark only the directory entry `0xE5` without freeing the FAT chain | Leaks clusters (they stay end-of-chain/allocated forever) and contradicts the purpose of delete; freeing is the point of the cluster-freeing machinery the earlier ADRs deferred. |
| Free the chain but leave the directory entry in place (hide instead of delete) | The name stays occupied and would be re-found by `fat32_find`; delete must make the name absent. |
| Make `rm` also delete directories (`rmdir`) | Subdirectories are deferred (ADR-0006/ADR-0008); a directory entry is rejected with `rm: not a file` instead. |
| Implement writable multi-cluster files first instead of delete | Blocked: the 4096-byte capture buffer means `>` cannot produce multi-cluster content yet (ADR-0010 §4), whereas delete is unblocked and smaller. |
| Update the FSInfo free-count / next-free hint on every delete | The kernel allocates by linear scan and never reads FSInfo, so updating it adds writes with no kernel-visible benefit; accepted as a lag. |

## 5. Review triggers

- Revisit when long file names, subdirectories (`rmdir`), writable multi-cluster files or the `|` pipeline are scheduled.
- Revisit if delete must be crash-atomic (journal) or must maintain the FSInfo free-count for external tooling.
- Revisit if delete must preserve timestamps or attributes (the current entries carry zero timestamps and the archive bit, which delete discards with the entry).
