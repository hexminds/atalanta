---
card_id: TC-013
title: Append to a single-cluster FAT32 file through shell redirection
level: L2
status: Done
owner: funnyddq
created: 2026-12-19
related_adr: [ADR-0013]
related_inv: [INV-02, INV-05, INV-08]
---

# TC-013 Append to a single-cluster FAT32 file through shell redirection

## Goal

`echo <text> >> /NAME` appends a command's captured stdout to the end of an existing single-cluster 8.3 regular file on the FAT32 volume and prints `append ok`; `cat /NAME` then returns the original bytes followed by the appended bytes. A missing name prints `append: no such file`, a multi-cluster target prints `append: file too large`, a non-regular entry prints `append: not a file`, and in every rejected case the target is left unchanged. `>` remains the create/overwrite path and `>>` never creates or allocates a cluster.

## Basis

- Decision: [`docs/adr/0013-fat32-append.md`](../../docs/adr/0013-fat32-append.md) (Accepted, L2)
- Specification clauses: `docs/high-level-design.md` §1/§6 (FAT32 driver, VFS, shell duties); ADR-0008/ADR-0010 (`>` create and in-place overwrite)
- Requirement: `FR-14` in [`docs/requirements.md`](../../docs/requirements.md) (`Implemented`)
- Upstream plan: [`docs/plan/roadmap.md`](../../docs/plan/roadmap.md) P7.1 (append `>>`; delete, long file names, subdirectories, writable multi-cluster files and `|` pipeline stay deferred)
- Invariants: INV-02 (generated artifacts named "generator + check script"; only source changes), INV-05 (Python 3 standard library only), INV-08 (runtime writes touch only the per-boot root copy; only the floppy hash moves)

## Change Level and Rationale

L2. The change adds a kernel-level FAT32 append path (`fat32_append_file`) and a new shell `>>` operator, both user-visible, and moves the floppy golden hash because the kernel changes (INV-08). It does not change the boot chain, FAT32 on-disk format, panic protocol, VFS mount contract or the root image. ADR-0013 is `Accepted` and this card is `Confirmed`, authorizing implementation.

## Design Proposal (mandatory before coding)

1. **Change points and files**:
   - `kernel/kernel.mtm`: add `fat32_append_file(name11, content, size): i32` next to `fat32_write_file`; extend the redirection branch of `shell_exec` to detect `>>` (two consecutive `>` bytes) and map the result code to the fixed `append` messages, reusing the existing `g_capture_buf` / `g_capture_len` capture and `fat32_encode_83` path parsing.
   - `tools/build_os.py`: extend the Boot 6 FAT32 round with append steps and add a new `fat32_append` check; the existing `fat32_mount`, `fat32_list`, `fat32_cat`, `fat32_write` and `fat32_overwrite` checks stay unchanged.
   - `tools/golden-images.sha256`: regenerate the floppy hash only (kernel changed); the root image hash stays unchanged (INV-02).
   - `docs/high-level-design.md` §1/§6 (+ decision section), `docs/testing.md` §3, `docs/glossary.md` (already carries `Append`), `docs/plan/roadmap.md` (P7), `docs/development-status.md`, `docs/development-log.md`, `docs/context-map.md` (regenerated).
   - `docs/requirements.md` (`FR-14` → `Implemented`), `docs/traceability.md` (`FR-14` → `Implemented`), `docs/adr/0013-fat32-append.md` (→ `Accepted`), `docs/adr/README.md` (unchanged index row, status only).
   - `.ai/task-cards/TC-013-fat32-append.md`, `.ai/task-cards/INDEX.md` (regenerated), `.ai/sessions/SESSION-20261219-06.md`, `.ai/sessions/INDEX.md` (regenerated), `.ai/handoff-practices.md`.

2. **Approach**: `shell_exec` scans for the first `>` byte as today; if the next byte is also `>`, it records `append mode`, advances the path scan past both bytes and, after `shell_exec_body()` fills `g_capture_buf`, calls `fat32_append_file` instead of `fat32_write_file`. `fat32_append_file` runs `fat32_find` first: a miss returns `4`; a directory or otherwise non-regular entry (`g_fat32_found_attr` bit `0x18` set) returns `3`; a target whose cluster chain is not a single cluster (`fat32_next_cluster(cluster) >= 0x0FFFFFF8` required) or whose `new_size = g_fat32_file_size + size` exceeds one cluster returns `2` — all before any write. On success it overlays `content` at byte offset `g_fat32_file_size` of the existing cluster sector by sector (read sector into the ATA buffer, copy overlapping append bytes, write back; prior bytes untouched, no zero-padding), then updates only the directory-entry size field (offset +28) via one read-modify-write of the entry sector; the cluster number and end-of-chain FAT entry are unchanged, so no FAT write and no allocation. The shell maps `0` → `append ok`, `2` → `append: file too large`, `3` → `append: not a file`, `4` → `append: no such file`; `redirect: missing command` / `redirect: missing path` stay shared with `>`.

3. **Compatibility and impact**: `>` behavior is unchanged (create/overwrite still owned by `fat32_write_file`); `>>` never creates a missing file, so the create path and the allocate-free invariant are preserved. The kernel changes, so the floppy golden hash moves; the root image hash and `tools/fat32_format.py` fixtures are unchanged (`BIG.TXT`'s two clusters already exercise the `append: file too large` rejection). No new runtime or script dependency (INV-05). Existing checks are untouched; the default `python tools/build_os.py` and `--check-golden` pass counts each increment by exactly one (the new `fat32_append` check).

4. **Rejected alternatives and why**: make `>>` create a missing file (reuses the create path under a second prefix and muddies the append/create distinction; the charter avoids POSIX compatibility and `>` already owns creation); append by delete + recreate (needs cluster freeing and directory-entry reuse, while in-place append needs neither and cannot leave a missing file on failure); support multi-cluster append in the same batch (needs chain growth and multi-step FAT rewrites; the 4096-byte capture buffer caps at one cluster, so it adds no capability the redirect path can currently exercise); implement delete first (append is the smaller delta and the natural companion to `>`). All rejected in ADR-0013 §4.

5. **Verification method**: the `fat32_append` boot check, whose expected values come from ADR-0013 §2/§3 — create `/WRITE.TXT` with `>`, append with `>>`, `cat` returns original+appended; append to the pre-seeded `/HELLO.TXT`; `echo x >> /MISSING.TXT` prints `append: no such file`; `echo x >> /BIG.TXT` prints `append: file too large` and a subsequent `cat /BIG.TXT` still returns its fixture marker.

## Files Allowed to Change (whitelist)

- `kernel/kernel.mtm`
- `tools/build_os.py`, `tools/golden-images.sha256` (regenerated floppy hash only)
- `docs/adr/0013-fat32-append.md` (status → `Accepted`), `docs/adr/README.md`
- `docs/requirements.md`, `docs/traceability.md`, `docs/high-level-design.md`, `docs/testing.md`, `docs/glossary.md`, `docs/plan/roadmap.md`, `docs/development-status.md`, `docs/development-log.md`, `docs/context-map.md` (regenerated)
- `.ai/task-cards/TC-013-fat32-append.md`, `.ai/task-cards/INDEX.md` (regenerated), `.ai/sessions/SESSION-20261219-06.md`, `.ai/sessions/INDEX.md` (regenerated), `.ai/handoff-practices.md`

## Explicitly Forbidden

- Changing the boot chain, FAT32 on-disk format, the `>` create/overwrite path, the VFS mount contract or the root image hash
- Changing `tools/fat32_format.py` or adding any new fixture
- Implementing delete, long file names, subdirectories, writable multi-cluster files or the `|` pipeline in this batch
- Adding third-party runtime or script dependencies (INV-05)
- Hand-editing generated artifacts (INV-02): only `gen_ai_index.py`, `context-map` generator and `golden-images` regeneration run the writes
- Deleting or loosening existing checks, or writing implementation code before ADR-0013 is `Accepted` and this card is `Confirmed`

## Test Plan

- Tests added/modified: `tools/build_os.py` — extend Boot 6 with append steps and add `fat32_append` (no new boot round, no Bochs outside the existing Boot 6).
- Red-phase command and expected failure: `python tools/build_os.py` with `fat32_append_file` not yet wired (shell still routes `>>` through `fat32_write_file`) → `[FAIL] fat32_append` while the existing checks pass.
- Failure paths: `echo x >> /MISSING.TXT` → `append: no such file`; `echo x >> /BIG.TXT` → `append: file too large` with `cat /BIG.TXT` unchanged; a directory/`ls`-visible non-file target → `append: not a file`; appending a payload that would exceed one cluster → `append: file too large` with the target unchanged.

## Acceptance

- [x] Red phase observed and recorded
- [x] Green phase observed and recorded
- [x] Verification row from AGENTS.md §2.2 applied (kernel logic: failing test first + boot smoke + console contract)
- [x] Generated artifacts regenerated and checked (golden manifest floppy hash; `.ai` indexes; context map)
- [x] Controlled documents bumped once
- [ ] Commit message carries a type prefix and an anchor (pending owner authorization to commit)
- [x] No new compiler warnings

## Documents to Sync

- [x] docs/requirements.md (`FR-14` → `Implemented`), docs/traceability.md (`FR-14` → `Implemented`)
- [x] docs/high-level-design.md §15, docs/testing.md §3, docs/glossary.md (`Append` already present), docs/plan/roadmap.md (P7 done)
- [x] docs/development-status.md, docs/development-log.md, docs/context-map.md (regenerated)
- [x] docs/adr/0013-fat32-append.md (`Accepted`), docs/adr/README.md
- [x] `.ai` card/index/session

## Actual Changes / Deviations (fill in when done)

Implemented per the design proposal with no deviations. `kernel/kernel.mtm` gained `fat32_append_file(name11, content, size)` (single-cluster append: `fat32_find` first, reject non-file entries, multi-cluster chains and over-one-cluster appends before any write, then sector-by-sector overlay at byte offset `g_fat32_file_size` and one read-modify-write of the directory-entry size field only — no FAT write, no allocation) plus the `>>` branch in `shell_exec` mapping result codes to `append ok` / `append: no such file` / `append: file too large` / `append: not a file`; `>` create/overwrite is unchanged. `tools/build_os.py` extended Boot 6 with the append steps and added the `fat32_append` check. The floppy golden hash was regenerated (`ad0b98cd…` -> `3a50f01b…`); the root image hash is unchanged (INV-08).

**Verification**: red phase — the `fat32_append` check against the pre-kernel-change build failed (`[FAIL] fat32_append`, 16 passed / 1 failed). Green phase — `python tools/build_os.py` reported `17 passed, 0 failed` (1 build + 1 `persist_disk` + 15 boot) and `python tools/build_os.py --check-golden` reported `18 passed, 0 failed` including `fat32_append` and `golden_image`; `--build-only --check-golden` stays `3 passed, 0 failed`. The floppy hash reproduces across a second `--build-only` run and the root hash is unchanged.
