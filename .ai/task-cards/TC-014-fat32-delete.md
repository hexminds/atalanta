---
card_id: TC-014
title: Delete a FAT32 file through the shell rm command
level: L2
status: Done
owner: funnyddq
created: 2026-12-19
related_adr: [ADR-0014]
related_inv: [INV-02, INV-05, INV-08]
---

# TC-014 Delete a FAT32 file through the shell `rm` command

## Goal

`rm /NAME` deletes an existing single-cluster or multi-cluster 8.3 regular file on the FAT32 volume — freeing its whole cluster chain in both FAT copies and tagging its directory entry as free — and prints `rm ok`; `cat /NAME` then reports `cat: file not found` and the freed clusters are allocatable again. A missing name prints `rm: no such file`, a directory or otherwise non-regular entry prints `rm: not a file`, and `rm` with no path prints `rm: missing path`. `ls`, `cat`, `>` and `>>` are unchanged.

## Basis

- Decision: [`docs/adr/0014-fat32-delete.md`](../../docs/adr/0014-fat32-delete.md) (Proposed, L2 — implementation starts only after it is `Accepted`)
- Specification clauses: `docs/high-level-design.md` §1/§6 (FAT32 driver, VFS and shell duties); ADR-0006 (read), ADR-0008 (create), ADR-0010 (overwrite), ADR-0013 (append)
- Requirement: `FR-15` in [`docs/requirements.md`](../../docs/requirements.md) (to be added `Not started` during planning, then `Implemented`)
- Upstream plan: [`docs/plan/roadmap.md`](../../docs/plan/roadmap.md) P8 (delete; long file names, subdirectories, writable multi-cluster files and `|` pipeline stay deferred)
- Invariants: INV-02 (generated artifacts named "generator + check script"; only source changes), INV-05 (Python 3 standard library only), INV-08 (runtime writes touch only the per-boot root copy; only the floppy hash moves)

## Change Level and Rationale

L2. The change adds a kernel-level FAT32 delete path (`fat32_delete_file`) and a new shell `rm` command, both user-visible, and moves the floppy golden hash because the kernel changes (INV-08). It does not change the boot chain, FAT32 on-disk format, panic protocol, VFS mount contract or the root image. ADR-0014 must be `Accepted` and this card `Confirmed` before implementation code is written.

## Design Proposal (mandatory before coding)

1. **Change points and files**:
   - `kernel/kernel.mtm`: add `fat32_delete_file(name11): i32` next to `fat32_append_file`; add a `cmd_rm()` helper and a `rm` branch to `shell_exec_body` (and add `rm` to the `help` command list) mapping the result code to the fixed `rm` messages.
   - `tools/build_os.py`: extend the Boot 6 FAT32 round with delete steps and add a new `fat32_delete` check; the existing `fat32_mount`, `fat32_list`, `fat32_cat`, `fat32_write`, `fat32_overwrite` and `fat32_append` checks stay unchanged.
   - `tools/golden-images.sha256`: regenerate the floppy hash only (kernel changed); the root image hash stays unchanged (INV-02).
   - `docs/high-level-design.md` §1/§6 (+ new decision section), `docs/testing.md` §3, `docs/glossary.md` (add `Delete`), `docs/plan/roadmap.md` (P8), `docs/development-status.md`, `docs/development-log.md`, `docs/context-map.md` (regenerated).
   - `docs/requirements.md` (`FR-15` → `Implemented`), `docs/traceability.md` (`FR-15` → `Implemented`), `docs/adr/0014-fat32-delete.md` (→ `Accepted`), `docs/adr/README.md` (index row status).
   - `.ai/task-cards/TC-014-fat32-delete.md`, `.ai/task-cards/INDEX.md` (regenerated), `.ai/sessions/SESSION-*.md`, `.ai/sessions/INDEX.md` (regenerated), `.ai/handoff-practices.md`.

2. **Approach**: `cmd_rm()` parses the path the way `cmd_cat()` does (skip leading spaces and one leading `/`, take the token up to the next space, encode 8.3 into `g_fat32_target`), prints `rm: missing path` when the token is empty, and otherwise calls `fat32_delete_file`. `fat32_delete_file` runs `fat32_find` first: a miss returns `1`; a first cluster below 2 or a directory/volume attribute (`g_fat32_found_attr & 0x18` set) returns `2` — both before any write. On success it frees the whole cluster chain by looping `next = fat32_next_cluster(cur)`, `fat32_write_fat_entry(cur, 0)`, `cur = next` while `2 <= cur < 0x0FFFFFF8` (so a multi-cluster file frees every cluster; both FAT copies are updated by the existing helper), then reads the entry's sector (`g_fat32_found_lba`) into the ATA buffer, sets its first byte to `0xE5` at `g_fat32_found_off`, and writes the sector back. FSInfo is not updated (the kernel allocates by linear scan, ADR-0008). The shell maps `0` → `rm ok`, `1` → `rm: no such file`, `2` → `rm: not a file`.

3. **Compatibility and impact**: `ls`, `cat`, `>` and `>>` behavior is unchanged; delete only zeroes FAT entries and tags one directory-entry first byte, so the create/overwrite/append paths and their allocate-free invariants are preserved. The kernel changes, so the floppy golden hash moves; the root image hash and `tools/fat32_format.py` fixtures are unchanged (`BIG.TXT`'s two clusters become the multi-cluster delete target). No new runtime or script dependency (INV-05). Existing checks are untouched; the default `python tools/build_os.py` and `--check-golden` pass counts each increment by exactly one (the new `fat32_delete` check).

4. **Rejected alternatives and why**: support delete only for single-cluster files (a `rm: file too large` for delete is nonsensical; freeing a multi-cluster chain is the same loop and `BIG.TXT` is a ready fixture); mark only the directory entry `0xE5` without freeing the FAT chain (leaks clusters, contradicts the purpose of delete); free the chain but leave the directory entry (the name stays occupied); make `rm` also delete directories (subdirectories are deferred, a directory is rejected with `rm: not a file`); implement writable multi-cluster files first (blocked: the 4096-byte capture buffer cannot yet produce multi-cluster content, ADR-0010 §4). All rejected in ADR-0014 §4.

5. **Verification method**: the `fat32_delete` boot check, whose expected values come from ADR-0014 §2/§3 — `rm /WRITE.TXT` prints `rm ok` and `cat /WRITE.TXT` returns `cat: file not found`; `rm /BIG.TXT` prints `rm ok` and `cat /BIG.TXT` returns `cat: file not found`; `rm /MISSING.TXT` prints `rm: no such file`; a follow-up `echo ... > /REUSED.TXT` prints `write ok` and `cat /REUSED.TXT` reads it back.

## Files Allowed to Change (whitelist)

- `kernel/kernel.mtm`
- `tools/build_os.py`, `tools/golden-images.sha256` (regenerated floppy hash only)
- `docs/adr/0014-fat32-delete.md` (status → `Accepted`), `docs/adr/README.md`
- `docs/requirements.md`, `docs/traceability.md`, `docs/high-level-design.md`, `docs/testing.md`, `docs/glossary.md`, `docs/plan/roadmap.md`, `docs/development-status.md`, `docs/development-log.md`, `docs/context-map.md` (regenerated)
- `.ai/task-cards/TC-014-fat32-delete.md`, `.ai/task-cards/INDEX.md` (regenerated), `.ai/sessions/SESSION-*.md`, `.ai/sessions/INDEX.md` (regenerated), `.ai/handoff-practices.md`

## Explicitly Forbidden

- Changing the boot chain, FAT32 on-disk format, the `>` create/overwrite path, the `>>` append path, the VFS mount contract or the root image hash
- Changing `tools/fat32_format.py` or adding any new fixture
- Implementing long file names, subdirectories (or `rmdir`), writable multi-cluster files or the `|` pipeline in this batch
- Adding third-party runtime or script dependencies (INV-05)
- Hand-editing generated artifacts (INV-02): only `gen_ai_index.py`, `context-map` generator and `golden-images` regeneration run the writes
- Deleting or loosening existing checks, or writing implementation code before ADR-0014 is `Accepted` and this card is `Confirmed`

## Test Plan

- Tests added/modified: `tools/build_os.py` — extend Boot 6 with delete steps and add `fat32_delete` (no new boot round, no Bochs outside the existing Boot 6).
- Red-phase command and expected failure: `python tools/build_os.py` with `fat32_delete_file` not yet wired (shell has no `rm` command) → `[FAIL] fat32_delete` while the existing checks pass.
- Failure paths: `rm /MISSING.TXT` → `rm: no such file`; a directory/`ls`-visible non-file target → `rm: not a file` (not separately boot-exercised today because there is no directory fixture — subdirectories are deferred, matching the `write: not a file` / `append: not a file` paths).

## Acceptance

- [x] Red phase observed and recorded
- [x] Green phase observed and recorded
- [x] Verification row from AGENTS.md §2.2 applied (kernel logic: failing test first + boot smoke + console contract)
- [x] Generated artifacts regenerated and checked (golden manifest floppy hash; `.ai` indexes; context map)
- [x] Controlled documents bumped once
- [ ] Commit message carries a type prefix and an anchor (pending owner authorization to commit)
- [x] No new compiler warnings

## Documents to Sync

- [x] docs/requirements.md (`FR-15` → `Implemented`), docs/traceability.md (`FR-15` → `Implemented`)
- [x] docs/high-level-design.md (new §decision), docs/testing.md §3, docs/glossary.md (`Delete`), docs/plan/roadmap.md (P8)
- [x] docs/development-status.md, docs/development-log.md, docs/context-map.md (regenerated)
- [x] docs/adr/0014-fat32-delete.md (`Accepted`), docs/adr/README.md
- [x] `.ai` card/index/session

## Actual Changes / Deviations (fill in when done)

Implemented as proposed with no deviations. `kernel/kernel.mtm` gained `fat32_delete_file(name11)` (returns `0`/`1`/`2`) and a `cmd_rm()` shell branch (`rm` added to `help`); `tools/build_os.py` extended Boot 6 with the delete round and added the `fat32_delete` check; `tools/golden-images.sha256` floppy hash `3a50f01b…` -> `b61e4f37…` (root image hash unchanged). All whitelisted documents were synced (requirements `FR-15` Implemented, traceability, high-level-design §16, testing §3, glossary `Delete`, roadmap P8, development-status, development-log, ADR-0014 Accepted, ADR README) and the derived `.ai` indexes / `context-map.md` regenerated.

Red phase: `python tools/build_os.py` -> `[FAIL] fat32_delete`, `17 passed, 1 failed` (the shell had no `rm`, so `rm /MISSING.TXT` printed `Unknown command: rm /MISSING.TXT`). Green phase: `python tools/build_os.py` -> `18 passed, 0 failed`; `--check-golden` -> `19 passed, 0 failed`; `--build-only --check-golden` -> `3 passed, 0 failed`. Determinism: the floppy hash reproduces across a second `--build-only` run; the root hash is unchanged.
