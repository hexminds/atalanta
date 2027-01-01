---
title: In-place overwrite of a single-cluster FAT32 file through shell redirection
adr_id: ADR-0010
version: 0.3
status: Accepted
owner: funnyddq
last_reviewed: 2027-01-01
deciders: funnyddq
date: 2026-12-19
category: adr
source_of_truth: false
---

# ADR-0010 In-place overwrite of a single-cluster FAT32 file through shell redirection

## 1. Context

ADR-0008 added the minimal FAT32 write path: `echo <text> > /NAME` captures stdout into a 4096-byte buffer and creates a **new** single-cluster 8.3 file; a redirect to a name that already exists fails with `write: file exists`. Its consequences and review triggers explicitly deferred overwrite, delete, long names, subdirectories, multi-cluster files, append (`>>`) and the `|` pipeline.

P5 planning selects FAT32 overwrite as P5.1 ([`../plan/roadmap.md`](../plan/roadmap.md) §5). The existing code fixes several constraints that shape the decision:

- The shell command buffer is capped at 120 bytes (`g_cmd_len < 120` in `shell_loop`) and the capture buffer at 4096 bytes (`g_capture_buf`), so a redirected `echo` produces at most one cluster of data (8 sectors x 512 = 4096 bytes). Every file the kernel can create is single-cluster.
- `fat32_find` already walks the root directory, resolves the cluster chain and records size (`g_fat32_file_size`), and `vfs_cat` already follows multi-cluster chains; only the write path refuses existing names.
- `tools/fat32_format.py` seeds `HELLO.TXT` as a single-cluster fixture; no multi-cluster fixture exists yet, so multi-cluster rejection has nothing to test against.
- Determinism (INV-08): runtime writes touch only the per-boot copy of the root disk, never the build-time images. The root image changes only because the fixture changes.
- Scope boundary: **in-place overwrite of an existing single-cluster 8.3 regular file**. Delete, append (`>>`), long file names, subdirectories, multi-cluster writing and the `|` pipeline remain deferred.

## 2. Decision

1. **Shell redirection contract (`>`).** `shell_exec` maps the write outcome to fixed messages:

   | Situation | Message |
   | --- | --- |
   | Name is new; single-cluster file created | `write ok` |
   | Name exists as a single-cluster 8.3 regular file; content replaced in place | `write ok` |
   | Target has a multi-cluster chain, or content exceeds one cluster | `write: file too large` |
   | Target entry is a directory or otherwise not a regular file | `write: not a file` |
   | Creating a new file finds no free cluster or no free directory entry | `write: no space` |

   `redirect: missing command` and `redirect: missing path` (ADR-0008) are unchanged. `write: file exists` is retired: an existing name now overwrites instead of failing.

2. **FAT32 driver — `fat32_write_file(name11, content, size): i32`.** One entry point owns create-versus-overwrite dispatch and returns a result code (`0` created, `1` overwritten, `2` too large, `3` not a file, `4` no space). The shell maps the code to the messages above; no failure collapses into "file exists".
   - `fat32_find` additionally records the matched directory-entry location (`g_fat32_found_lba`, `g_fat32_found_off`), the entry attribute and its cluster; existing read callers are unchanged.
   - If the name is not found, the existing ADR-0008 create path runs unchanged (allocate one cluster, mark it end-of-chain in both FAT copies, zero-fill and write the cluster, find a free directory entry, write the 32-byte entry). No free cluster or no free directory entry returns `4` instead of a generic failure.
   - If the name exists: reject a directory or otherwise non-regular entry (directory attribute bit `0x10` or volume bit `0x08` set) with `3` **before any write**. Reject a target whose chain is not a single cluster (`fat32_next_cluster(cluster) < 0x0FFFFFF8`) or whose size (or the new content size) exceeds the cluster capacity with `2`, again before any write.
   - Overwrite writes `content` across the existing cluster's sectors and zero-pads the rest of the cluster (no stale tail bytes), then updates only the directory entry's size field at offset +28 through one read-modify-write of the entry's sector. The cluster number and its end-of-chain FAT entry stay unchanged, so **no FAT write is needed** and the directory entry keeps its position.
   - The content cap stays the 4096-byte capture buffer; a redirect never allocates, frees or re-chains clusters.

3. **Fixture coverage.** `tools/fat32_format.py` gains a deterministic two-cluster fixture `BIG.TXT` (clusters 4 -> 5, e.g. 5000 bytes with a stable byte pattern; FSInfo free count and next-free hint updated). This gives the boot smoke test a multi-cluster `cat` target and a target for the `write: file too large` rejection. This changes the root image, and the kernel change in the same batch changes the floppy image, so both image hashes in `tools/golden-images.sha256` are regenerated in the implementation batch (INV-02).

4. **Tests.** The FAT32 boot round (Boot 6) keeps the create steps and replaces the retired `write: file exists` step with overwrite steps: overwrite `/WRITE.TXT` with shorter content (`trim`), then with longer content, verifying `write ok` and `cat` output each time and that `/WRITE.TXT` still appears once; overwrite the pre-seeded `/HELLO.TXT`; redirect to `/BIG.TXT` and assert `write: file too large` followed by `cat /BIG.TXT` still returning its fixture marker. A new `fat32_overwrite` boot check asserts these markers; the existing `fat32_mount`, `fat32_list` and `fat32_cat` checks stay unchanged.

## 3. Consequences

Positive:

- `>` can replace an existing file for every file the kernel can create today (single cluster, 8.3 name, at most 4096 bytes) with no new directory entry and no FAT mutation — the smallest possible overwrite path.
- Clear, distinct failure messages replace the ambiguous `write: file exists`, making failures machine-assertable.
- The `BIG.TXT` fixture exercises the existing multi-cluster read path and proves rejection leaves the bytes untouched.

Negative and accepted trade-offs:

- Multi-cluster files cannot be overwritten (`write: file too large`); delete, append (`>>`), LFN, subdirectories, multi-cluster writing and the `|` pipeline remain deferred.
- An overwrite is not crash-atomic: a fault mid-write can leave a torn file (there is no journal). Accepted at this scale.
- The root image changes because of the `BIG.TXT` fixture and the floppy image changes because the kernel write path changes, so both golden hashes move in the same batch.
- The user-visible message `write: file exists` disappears; tests and documentation that quoted it are updated in the same batch.

Obligations created by this decision:

- Add `FR-11` (recorded as `Not started` in [`../requirements.md`](../requirements.md) and [`../traceability.md`](../traceability.md) during planning) and move it to `Implemented` when the batch lands.
- Update [`../high-level-design.md`](../high-level-design.md) §1/§6 (FAT32 driver and VFS duties) and add a decision section for ADR-0010.
- Update [`../testing.md`](../testing.md) §3, [`../glossary.md`](../glossary.md) (`Overwrite`, `Multi-cluster file`), [`../plan/roadmap.md`](../plan/roadmap.md) (P5.1), [`../development-status.md`](../development-status.md) and [`../../tracking/development-log.md`](../../tracking/development-log.md).
- Regenerate `tools/golden-images.sha256` (both images: floppy from the kernel change, root from the fixture) and the derived `.ai` indexes / `context-map.md`; keep INV-05 (no new runtime or script dependency).

## 4. Alternatives considered

| Alternative | Why it was rejected |
| --- | --- |
| Delete the old file, then create a new one (free the chain and directory entry, allocate anew) | Needs cluster freeing and directory-entry reuse logic; in-place overwrite needs neither, keeps the entry position stable and cannot leave a missing file if creation fails midway. |
| Support multi-cluster overwrite (grow/shrink chains, free clusters) in the same batch | Much wider surface (chain allocation, freeing, multi-step FAT rewrites); the shell can produce at most one cluster (4096 bytes), so it adds no capability the redirect path can currently exercise. Deferred until multi-cluster files are writable. |
| Keep create-only and add append (`>>`) instead | Overwrite is the more common redirection operation and the requested P5 feature; append would still need the directory-entry size update plus cluster-tail handling. |
| Keep the single failure message `write: file exists` for every write failure | After overwrite the name no longer causes a failure, and collapsing "too large", "not a file" and "no space" into one misleading message hides real errors from users and tests. |
| Overwrite by rescanning the root directory for the name to patch its size instead of recording the entry location in `fat32_find` | Adds a second directory walk and duplicate name-matching logic; recording lba/offset/attribute in `fat32_find` is a single state addition that reuses the existing walk. |

## 5. Review triggers

- Revisit when delete, append (`>>`), long file names, subdirectories, writable multi-cluster files or the `|` pipeline are scheduled.
- Revisit if the shell command or capture buffer grows beyond one cluster, or if write crash-consistency becomes a requirement.
- Revisit if the write path must preserve file timestamps or attributes on overwrite (the current entry carries zero timestamps and the archive bit, which overwrite leaves untouched).
