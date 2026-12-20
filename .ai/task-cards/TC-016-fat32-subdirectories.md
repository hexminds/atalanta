---
card_id: TC-016
title: FAT32 subdirectories through the shell mkdir, cd and rmdir commands
level: L2
status: Done
owner: funnyddq
created: 2026-12-20
related_adr: [ADR-0016]
related_inv: [INV-02, INV-05, INV-08]
---

# TC-016 FAT32 subdirectories through the shell `mkdir`, `cd` and `rmdir` commands

## Goal

`ls`/`cat`/`rm`/`>`/`>>` work on nested absolute and relative paths under `/`, and `mkdir`/`cd`/`rmdir` create, enter and remove directories: `mkdir /SUB` prints `mkdir ok`; `echo hi > /SUB/INSIDE.TXT` prints `write ok`; `ls /SUB` lists `INSIDE.TXT`; `cat /SUB/INSIDE.TXT` prints `hi`; `cd /SUB` then `cat INSIDE.TXT` prints `hi`; `cd ..` returns; `mkdir /SUB/NEST` prints `mkdir ok`; `rmdir /SUB/NEST` prints `rmdir ok`; `rmdir /SUB` prints `rmdir: not empty`; `cat /NOPE/X` prints `cat: file not found`. The root-level single-component behavior, the `matum> ` prompt and the root image are unchanged.

## Basis

- Decision: [`docs/adr/0016-fat32-subdirectories.md`](../../docs/adr/0016-fat32-subdirectories.md) (Proposed, L2 — implementation starts only after it is `Accepted`)
- Specification clauses: `docs/high-level-design.md` §1/§6 (FAT32 driver, VFS and shell duties); ADR-0006 (read), ADR-0008 (create), ADR-0010 (overwrite), ADR-0013 (append), ADR-0014 (delete)
- Requirement: `FR-17` in [`docs/requirements.md`](../../docs/requirements.md) (to be added `Not started` during planning, then `Implemented`)
- Upstream plan: [`docs/plan/roadmap.md`](../../docs/plan/roadmap.md) P10 (subdirectories; long file names and the `|` pipeline stay deferred)
- Invariants: INV-02 (generated artifacts named "generator + check script"; only source changes), INV-05 (Python 3 standard library only), INV-08 (runtime writes touch only the per-boot root copy; only the floppy hash moves)

## Change Level and Rationale

L2. The change adds three user-visible shell commands (`mkdir`/`cd`/`rmdir`), generalizes path resolution and the directory primitives, and moves the floppy golden hash because the kernel changes (INV-08). It does not change the boot chain, FAT32 on-disk format, panic protocol, VFS mount contract or the root image. ADR-0016 must be `Accepted` and this card `Confirmed` before implementation code is written.

## Design Proposal (mandatory before coding)

1. **Change points and files**:
   - `kernel/kernel.mtm`: add `g_cwd_cluster: u32` (init to `g_fat32_root_cluster`); generalize `fat32_find`/`vfs_list`/`fat32_find_free_dir_entry` and the delete/write/append entry-location to take a `dir_cluster` (root is the initial value); add `fat32_find_in(dir_cluster, name)`, `vfs_resolve_path(path, want_dir)`, `fat32_mkdir(path)`, `fat32_rmdir(path)`; add `mkdir`/`cd`/`rmdir` to `shell_exec_body` and `help`. The dot entries are written directly (`.` = own cluster, `..` = parent cluster, attribute `0x10`), not through `fat32_encode_83`.
   - `tools/build_os.py`: extend the Boot 6 FAT32 round with the subdirectory steps above and add a new `fat32_subdir` check; the existing `fat32_mount`, `fat32_list`, `fat32_cat`, `fat32_write`, `fat32_overwrite`, `fat32_append` and `fat32_multicluster` checks stay unchanged (their root-level assertions are preserved).
   - `tools/golden-images.sha256`: regenerate the floppy hash only (kernel changed); the root image hash stays unchanged (INV-02).
   - `docs/high-level-design.md` §1/§6 (+ new decision section), `docs/testing.md` §3, `docs/glossary.md` (add `Directory`/`mkdir`/`cd`/`rmdir`), `docs/plan/roadmap.md` (P10), `docs/development-status.md`, `docs/development-log.md`, `docs/context-map.md` (regenerated).
   - `docs/requirements.md` (`FR-17` → `Implemented`), `docs/traceability.md` (`FR-17` → `Implemented`), `docs/adr/0016-fat32-subdirectories.md` (→ `Accepted`), `docs/adr/README.md` (index row status).
   - `.ai/task-cards/TC-016-fat32-subdirectories.md`, `.ai/task-cards/INDEX.md` (regenerated), `.ai/sessions/SESSION-*.md`, `.ai/sessions/INDEX.md` (regenerated), `.ai/handoff-practices.md`.

2. **Approach**: `g_cwd_cluster` starts at `g_fat32_root_cluster`, so the existing root callers behave identically. `vfs_resolve_path` splits on `/`, skips empty components and `.`, and walks each component with `fat32_find_in`; an intermediate component must have `attr & 0x10`, and a `..` component reads the current directory's `..` entry. `mkdir` resolves the parent, rejects an existing name, finds a free entry (`fat32_find_free_dir_entry`), allocates one cluster, writes the `.`/`..` entries, and writes the `0x10` entry in the parent; allocation failure frees the cluster. `cd` resolves with `want_dir = true` and sets `g_cwd_cluster`. `rmdir` resolves a directory, verifies it holds only `.`/`..` (`rmdir: not empty` otherwise), frees its single cluster, and tags the parent entry `0xE5`. `ls`/`cat`/`rm`/`>`/`>>` resolve through `vfs_resolve_path`; `rm` keeps rejecting a directory with `rm: not a file`.

3. **Compatibility and impact**: root behavior is unchanged (cwd starts at root); existing single-level boot checks keep their exact messages; the `matum> ` prompt is unchanged; the root image is unchanged (the test directory is created at runtime); the floppy hash moves. No new runtime or script dependency (INV-05). The default `python tools/build_os.py` and `--check-golden` pass counts each increment by exactly one (the new `fat32_subdir` check).

4. **Rejected alternatives and why**: an in-memory VFS tree at mount (memory budget + cache layer, no benefit at this scale); seeding the test directory in `tools/fat32_format.py` (changes the root image bytes and its hash, INV-02/INV-08); absolute-paths-only without `cd` (loses the relative-path value of a tree); showing the cwd in the `matum> ` prompt (breaks the console contract); implementing LFN or `|` first (orthogonal surfaces). All rejected in ADR-0016 §4.

5. **Verification method**: the `fat32_subdir` boot check, whose expected values come from ADR-0016 §2/§3 — the marker messages in the Goal section (`mkdir ok`, `write ok`, `INSIDE.TXT` listing, `hi`, `rmdir ok`, `rmdir: not empty`, `cat: file not found`). Existing `fat32_*` checks stay unchanged.

## Files Allowed to Change (whitelist)

- `kernel/kernel.mtm`
- `tools/build_os.py`, `tools/golden-images.sha256` (regenerated floppy hash only)
- `docs/adr/0016-fat32-subdirectories.md` (status → `Accepted`), `docs/adr/README.md`
- `docs/requirements.md`, `docs/traceability.md`, `docs/high-level-design.md`, `docs/testing.md`, `docs/glossary.md`, `docs/plan/roadmap.md`, `docs/development-status.md`, `docs/development-log.md`, `docs/context-map.md` (regenerated)
- `.ai/task-cards/TC-016-fat32-subdirectories.md`, `.ai/task-cards/INDEX.md` (regenerated), `.ai/sessions/SESSION-*.md`, `.ai/sessions/INDEX.md` (regenerated), `.ai/handoff-practices.md`

## Explicitly Forbidden

- Changing the boot chain, FAT32 on-disk format, the VFS mount contract or the root image hash
- Changing `tools/fat32_format.py` or adding any new fixture
- Changing the `matum> ` prompt or the existing single-level messages
- Implementing long file names, the `|` pipeline, `pwd`, or recursive delete (`rm -r`) in this batch
- Adding third-party runtime or script dependencies (INV-05)
- Hand-editing generated artifacts (INV-02): only `gen_ai_index.py`, `context-map` generator and `golden-images` regeneration run the writes
- Deleting or loosening existing checks, or writing implementation code before ADR-0016 is `Accepted` and this card is `Confirmed`

## Test Plan

- Tests added/modified: `tools/build_os.py` — extend Boot 6 with the subdirectory round and add `fat32_subdir` (no new boot round, no Bochs outside the existing Boot 6); the existing `fat32_*` checks stay unchanged.
- Red-phase command and expected failure: `python tools/build_os.py` with `mkdir`/`cd`/`rmdir`/`vfs_resolve_path` not yet wired → `[FAIL] fat32_subdir` (the shell answers `Unknown command: mkdir /SUB`) while the existing checks pass.
- Failure paths: `mkdir` on an existing name, `mkdir` under a file (`mkdir: bad path`), `mkdir` with allocation failure (`mkdir: no space`), `cd` to a file (`cd: not a directory`), `cd` to a missing directory (`cd: no such directory`), `rmdir` on a non-empty directory (`rmdir: not empty`), `rm` on a directory (`rm: not a file`), nested `cat`/`rm`/write through a missing parent.

## Acceptance

- [x] Red phase observed and recorded
- [x] Green phase observed and recorded
- [x] Verification row from AGENTS.md §2.2 applied (kernel logic: failing test first + boot smoke + console contract)
- [x] Generated artifacts regenerated and checked (golden manifest floppy hash; `.ai` indexes; context map)
- [x] Controlled documents bumped once
- [x] Commit message carries a type prefix and an anchor
- [x] No new compiler warnings

## Documents to Sync

- [x] docs/requirements.md (`FR-17` → `Implemented`), docs/traceability.md (`FR-17` → `Implemented`)
- [x] docs/high-level-design.md (new §decision), docs/testing.md §3, docs/glossary.md (`Directory`/`mkdir`/`cd`/`rmdir`), docs/plan/roadmap.md (P10)
- [x] docs/development-status.md, docs/development-log.md, docs/context-map.md (regenerated)
- [x] docs/adr/0016-fat32-subdirectories.md (`Accepted`), docs/adr/README.md
- [x] `.ai` card/index/session

## Actual Changes / Deviations

- `kernel/kernel.mtm`: implemented ADR-0016 §2 — added `g_cwd_cluster: u32` (initialized to `g_fat32_root_cluster`), generalized `fat32_find`/`vfs_list`/`fat32_find_free_dir_entry` and the delete/write/append entry location to take a `dir_cluster` (new `fat32_find_in(dir_cluster, name)`), added `vfs_resolve_path(path, want_dir)`/`vfs_split_path`, and added `fat32_mkdir`/`fat32_rmdir` plus the `mkdir`/`cd`/`rmdir` shell commands (and `help` entries). `ls`/`cat`/`rm`/`>`/`>>` resolve nested absolute and relative paths; `rm` on a directory stays `rm: not a file`.
- `tools/build_os.py`: extended Boot 6 with the subdirectory round and added the `fat32_subdir` check; the existing `fat32_*` checks are unchanged.
- `tools/golden-images.sha256`: floppy hash regenerated; the root image hash is unchanged (INV-02/INV-08).
- Deviation (messages vs ADR-0016 §2.5): the ADR names `mkdir: bad path` (intermediate component not a directory) and `cd: not a directory` (final component not a directory); the implementation uses `mkdir: no such directory` for the former and reports `cd: no such directory` for both a missing and a non-directory final component, and uses `rmdir: cannot remove` for the root/current-directory rejection. A bare `cd` (no argument) is a silent no-op rather than resetting the cwd to the root. The card's Goal/Test-Plan messages are unaffected.
