---
title: FAT32 subdirectories through the shell mkdir, cd and rmdir commands
adr_id: ADR-0016
version: 0.2
status: Accepted
owner: funnyddq
last_reviewed: 2027-01-01
deciders: funnyddq
date: 2026-12-20
category: adr
source_of_truth: false
---

# ADR-0016 FAT32 subdirectories through the shell `mkdir`, `cd` and `rmdir` commands

## 1. Context

The FAT32 driver searches only the root directory: `fat32_find`, `vfs_list` and `fat32_find_free_dir_entry` all hardcode `g_fat32_root_cluster`. The VFS is a single mount at `/` and the shell treats every path as one 8.3 name (it drops a leading `/` and never traverses a hierarchy). `rm` rejects any non-regular entry (`rm: not a file`), so a directory cannot be deleted, and nothing can create one. Subdirectories were deferred through ADR-0006/ADR-0008 and re-deferred by every FAT32 ADR since; ADR-0015 §4 names them (with LFN and the `|` pipeline) as the remaining larger surfaces.

With writable CRUD now complete (create, overwrite, append, delete, and multi-cluster files through ADR-0015), the single flat root `/` is the last structural gap in the filesystem: there is no way to organize files. Subdirectories are therefore the next filesystem feature.

The existing code fixes the constraints that shape the decision:

- Every directory primitive (`fat32_find`, `vfs_list`, `fat32_find_free_dir_entry`, and the delete/write/append entry location) reads entries from `g_fat32_root_cluster`; the 32-byte entry format (11-byte name, attribute at offset 11, first-cluster at offsets 20/26, size at offset 28) is already parsed, and `fat32_find` already records `g_fat32_found_attr` so a directory entry (`0x10`) is distinguishable from a file.
- `fat32_find` does not skip dot entries (`first == '.'`), so the `.`/`..` entries can be located by name; `vfs_list` does skip them, so a directory listing already hides them.
- Determinism (INV-02/INV-08): the root image must stay byte-identical, so the subdirectory test structure must be created at runtime (like the `emit`-generated multi-cluster content), never seeded into `tools/fat32_format.py`.
- The boot/console contract asserts the `matum> ` prompt and the existing single-level messages (`cat: file not found`, `rm: no such file`, `write ok`, `append ok`, …); changing the prompt to show a working directory would break that contract, and the root-level single-component paths must keep their exact output.

Scope boundary: subdirectories are 8.3-only (component names stay 8.3, no LFN); long file names, the `|` pipeline, `pwd` (reverse path resolution) and recursive delete remain deferred.

## 2. Decision

The kernel gains a FAT32 directory tree backed by on-disk subdirectory clusters plus a kernel-global current directory, with component-wise path resolution:

1. **On-disk directory representation.** A directory is a cluster chain of 32-byte entries, exactly like the root. A subdirectory's first two entries are `.` (first cluster = its own) and `..` (first cluster = its parent), both with attribute `0x10`. `mkdir` allocates one cluster, writes those two dot entries, and writes a `0x10` directory entry in the resolved parent.

2. **Kernel-global current directory.** A new `g_cwd_cluster: u32` starts at `g_fat32_root_cluster`. There are no processes, so one global cwd suffices. An absolute path (leading `/`) resolves from the root; a relative path resolves from `g_cwd_cluster`.

3. **Path resolution.** A `vfs_resolve_path(path, want_dir)` splits the path on `/` and, for each component, calls the generalized `fat32_find_in(dir_cluster, name)`. Intermediate components must be directories (`attr & 0x10`); the final component may be a file or a directory. Empty components (`//`) and `.` are skipped; a `..` component resolves to the parent by reading the current directory's `..` entry (the dot names are handled directly, not through `fat32_encode_83`).

4. **Generalized directory primitives.** `fat32_find`, `vfs_list`, `fat32_find_free_dir_entry` and the delete/write/append entry-location take a `dir_cluster` parameter (the root is just the initial value). `fat32_find` becomes a thin wrapper over `fat32_find_in(g_cwd_cluster, …)`, so existing root-level callers are unchanged.

5. **New shell commands.**
   - `mkdir <path>`: create a directory at the resolved parent, printing `mkdir ok`; stable rejections `mkdir: already exists`, `mkdir: no space` (allocation failure), `mkdir: bad path` (an intermediate component is not a directory), `mkdir: missing path`.
   - `cd <path>` / `cd` (no argument = root) / `cd /` / `cd ..`: set `g_cwd_cluster`; rejections `cd: no such directory` (missing) and `cd: not a directory` (final component not a directory). Success is silent (no prompt change), keeping the console contract stable.
   - `rmdir <path>`: remove an empty directory — free its single cluster and tag its parent entry `0xE5`; rejections `rmdir: not empty` (it contains anything beyond `.`/`..`), `rmdir: no such directory`, `rmdir: not a directory`, `rmdir: missing path`. Removing the root or the current directory (`.`/`..`) is rejected.

6. **Nested paths on existing commands.** `ls [path]`, `cat <path>`, `rm <path>` and `>`/`>>` to `<path>` all resolve through `vfs_resolve_path`. `ls` with no path lists `g_cwd_cluster`; `ls <path>` lists that directory. Their existing single-level messages are preserved for root paths; a nested path whose parent directory is missing or not a directory reuses the existing not-found message of the command.

7. **`rm` on a directory stays rejected** (`rm: not a file`); `rmdir` is the only directory-removal path.

## 3. Consequences

Positive:

- The FAT32 volume becomes a real hierarchy: files can be created, read, overwritten, appended and deleted under nested directories, and the tree can be created, entered and cleaned up with `mkdir`/`cd`/`rmdir` (FR-17).
- The refactor (a `dir_cluster` parameter) removes the root-only assumption in exactly one place; root behavior is unchanged because `g_cwd_cluster` starts at the root and `fat32_find` is a thin wrapper.

Negative and accepted trade-offs:

- `mkdir` and `rmdir` are not crash-atomic (no journal), consistent with the existing write/delete paths.
- `rmdir` is empty-only; a non-empty directory is rejected with `rmdir: not empty` and recursive delete stays deferred.
- Path length is bounded by the shell input buffer (`g_cmd` = 128 bytes) and each component is still encoded to 8.3 (no LFN), so a path is at most about fifteen 8-character components; `.`/`..` are handled but there is no escaping above the tree.
- There is no working directory in the prompt (the console contract is preserved); the user tracks cwd manually, and `pwd` stays deferred.
- The floppy image changes because the kernel changes, so its golden hash moves in the implementation batch; the root image hash is unchanged (the test directory is created at runtime).

Obligations created by this decision:

- Add `FR-17` (recorded as `Not started` in [`../requirements.md`](../requirements.md) and [`../traceability.md`](../traceability.md) during planning) and move it to `Implemented` when the batch lands.
- Update [`../high-level-design.md`](../high-level-design.md) §1/§6 (FAT32 driver and shell duties) and add a decision section for ADR-0016.
- Update [`../testing.md`](../testing.md) §3 (check count), [`../glossary.md`](../glossary.md) (add `Directory`/`mkdir`/`cd`/`rmdir`), [`../plan/roadmap.md`](../plan/roadmap.md) (P10), [`../development-status.md`](../development-status.md) and [`../../tracking/development-log.md`](../../tracking/development-log.md).
- Regenerate `tools/golden-images.sha256` (floppy only) and the derived `.ai` indexes / `context-map.md`; keep INV-05 (no new runtime or script dependency).

## 4. Alternatives considered

| Alternative | Why it was rejected |
| --- | --- |
| Absolute paths only, no `cd`/current directory | Relative paths and `cd` are the core value of a directory tree; without a cwd the feature is just a path parser with no state, and shell ergonomics stay poor. |
| Build an in-memory VFS tree at mount and cache every directory | Adds a memory budget and a cache-invalidation layer for no benefit at this scale; the kernel already streams FAT32 on-disk per operation, and the root read path is the natural template. |
| Seed the test directory in `tools/fat32_format.py` | Changes the root image bytes and its golden hash (INV-02/INV-08); creating the directory at runtime with `mkdir` plus a nested write keeps the root image untouched, matching the `emit` approach of ADR-0015. |
| Show the working directory in the `matum> ` prompt | Breaks the boot-smoke console contract; cwd display is deferred (`pwd`), and `cd` stays silent. |
| Implement long file names or the `|` pipeline first | Orthogonal surfaces (UTF-16 LFN entries; a stdin-consumer model the shell does not yet have). Subdirectories are the foundational gap and reuse the existing directory-entry read/write primitives. |

## 5. Review triggers

- Revisit when recursive delete (`rm -r`) or a non-empty `rmdir` is needed, when `pwd`/prompt cwd display is wanted, when LFN is scheduled (component names then exceed 8.3), or when more than one execution context needs its own current directory.
