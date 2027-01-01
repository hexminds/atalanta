---
card_id: TC-015
title: Writable multi-cluster 8.3 files through the shell > and >> redirection
level: L2
status: Done
owner: funnyddq
created: 2026-12-19
related_adr: [ADR-0015]
related_inv: [INV-02, INV-05, INV-08]
---

# TC-015 Writable multi-cluster 8.3 files through the shell `>` and `>>` redirection

## Goal

`>` and `>>` can create, overwrite and append a regular 8.3 file up to four clusters (16384 bytes), not just a single cluster: `emit 5000 > /MULTI.TXT` prints `write ok` and `cat /MULTI.TXT` reads back the two-cluster pattern; `echo tiny > /BIG.TXT` prints `write ok` and `cat /BIG.TXT` returns `tiny\n` (overwrite-shrink of a two-cluster file); `emit 16000 > /BIG.TXT` prints `write ok` and `cat /BIG.TXT` reads back the four-cluster pattern (overwrite-grow); `emit 500 >> /BIG.TXT` prints `append: file too large` and `cat /BIG.TXT` is unchanged; `emit 3200 >> /MULTI.TXT` prints `append ok` and `cat /MULTI.TXT` reads back the grown three-cluster pattern (append crossing a cluster boundary). `ls`, `rm` and the single-cluster `>`/`>>` paths keep their current behavior.

## Basis

- Decision: [`docs/adr/0015-writable-multicluster-fat32.md`](../../docs/adr/0015-writable-multicluster-fat32.md) (Proposed, L2 — implementation starts only after it is `Accepted`)
- Specification clauses: `docs/high-level-design.md` §1/§6 (FAT32 driver, VFS and shell duties); ADR-0006 (read), ADR-0008 (create), ADR-0010 (overwrite), ADR-0013 (append), ADR-0014 (delete)
- Requirement: `FR-16` in [`docs/requirements.md`](../../docs/requirements.md) (to be added `Not started` during planning, then `Implemented`)
- Upstream plan: [`docs/plan/roadmap.md`](../../docs/plan/roadmap.md) P9 (writable multi-cluster files; long file names, subdirectories and `|` pipeline stay deferred)
- Invariants: INV-02 (generated artifacts named "generator + check script"; only source changes), INV-05 (Python 3 standard library only), INV-08 (runtime writes touch only the per-boot root copy; only the floppy hash moves)

## Change Level and Rationale

L2. The change grows the capture buffer, adds a new shell `emit` command and generalizes the `>`/`>>` write path to multi-cluster chains, all user-visible, and moves the floppy golden hash because the kernel changes (INV-08). It does not change the boot chain, FAT32 on-disk format, panic protocol, VFS mount contract or the root image. ADR-0015 must be `Accepted` and this card `Confirmed` before implementation code is written.

## Design Proposal (mandatory before coding)

1. **Change points and files**:
   - `kernel/kernel.mtm`: grow `g_capture_buf` to `u8[16384]` and cap capture in `kputc` at 16384 bytes (`MAX_CAPTURE`, four clusters); add `emit <n>` (repeating `0123456789ABCDEF`, no trailing newline, `emit: bad count` on a missing/non-numeric count) to `shell_exec_body` and to the `help` list; generalize `fat32_write_file` and `fat32_append_file` to multi-cluster chains (chain count, extend/link new tail, free excess tail, write/overlay across sectors), keeping their result codes plus a new `5` no-space on `fat32_append_file`.
   - `tools/build_os.py`: extend the Boot 6 FAT32 round with the multi-cluster steps and add a new `fat32_multicluster` check; the existing `fat32_mount`, `fat32_list`, `fat32_cat` and `fat32_write` checks stay unchanged; the `fat32_overwrite` and `fat32_append` checks are updated because the two-cluster `BIG.TXT` is now writable (its `file too large` assertions are replaced by the new grow/shrink assertions).
   - `tools/golden-images.sha256`: regenerate the floppy hash only (kernel changed); the root image hash stays unchanged (INV-02).
   - `docs/high-level-design.md` §1/§6 (+ new decision section), `docs/testing.md` §3, `docs/glossary.md` (add `Multi-cluster write`/`emit`), `docs/plan/roadmap.md` (P9), `docs/development-status.md`, `docs/development-log.md`, `docs/context-map.md` (regenerated).
   - `docs/requirements.md` (`FR-16` → `Implemented`), `docs/traceability.md` (`FR-16` → `Implemented`), `docs/adr/0015-writable-multicluster-fat32.md` (→ `Accepted`), `docs/adr/README.md` (index row status).
   - `.ai/task-cards/TC-015-writable-multicluster-fat32.md`, `.ai/task-cards/INDEX.md` (regenerated), `.ai/sessions/SESSION-*.md`, `.ai/sessions/INDEX.md` (regenerated), `.ai/handoff-practices.md`.

2. **Approach**: `fat32_write_file` runs `fat32_find` first (miss → allocate `ceil(size / cluster_bytes)` clusters, link them, write data zero-padding the final cluster's tail, write the directory entry; allocation failure frees the new chain and returns `4`). For an existing regular file it counts the chain: more clusters than needed → unlink and free the excess tail (set the new last cluster's FAT entry to `0x0FFFFFF8`, zero the freed entries); fewer → allocate and link the additional clusters first (failure frees only the new tail and returns `4` without touching data/size); then write `size` bytes across the chain and update the size field via `g_fat32_found_lba`/`g_fat32_found_off`. `fat32_append_file` computes `new_size = g_fat32_file_size + size`, returns `2` if `new_size > MAX_CAPTURE`, extends the chain the same way (failure → `5`), overlays `content` at offset `g_fat32_file_size` sector by sector and updates the size field. The `emit` pattern's byte `k` is `pattern[k & 15]` and 4096 is a multiple of 16, so the cluster boundary is a simple deterministic assertion. The shell maps `5` → `append: no space`.

3. **Compatibility and impact**: `ls`, `cat` and `rm` behavior is unchanged; the single-cluster `>`/`>>` code path is preserved for single-cluster targets and shares the generalized logic. The kernel changes, so the floppy golden hash moves; the root image hash and `tools/fat32_format.py` fixtures are unchanged (`BIG.TXT`'s two clusters become the overwrite/append-grow target). No new runtime or script dependency (INV-05). The default `python tools/build_os.py` and `--check-golden` pass counts each increment by exactly one (the new `fat32_multicluster` check); `fat32_overwrite` and `fat32_append` are updated in place, not removed.

4. **Rejected alternatives and why**: grow `g_cmd`/`echo` to emit >4096 bytes (touches the shell input buffer and serial line path, more invasive and fragile); test growth only through many repeated `>>` appends (verbose and cannot exercise `>` multi-cluster create/overwrite); add or enlarge a fixture in `tools/fat32_format.py` (changes the root image bytes and its hash, INV-02/INV-08); keep the single-cluster rejections and only make `rm` multi-cluster (CRUD stays incomplete); implement subdirectories/LFN/`|` first (larger surface, more deferred dependencies). All rejected in ADR-0015 §4.

5. **Verification method**: the `fat32_multicluster` boot check, whose expected values come from ADR-0015 §2/§3 — the marker messages above (`write ok`, `cat` read-backs of the two/four-cluster pattern, the three-cluster grown pattern, `append: file too large` with unchanged `cat /BIG.TXT`). `fat32_overwrite` and `fat32_append` are updated to assert the new grow/shrink/overflow markers for `BIG.TXT`.

## Files Allowed to Change (whitelist)

- `kernel/kernel.mtm`
- `tools/build_os.py`, `tools/golden-images.sha256` (regenerated floppy hash only)
- `docs/adr/0015-writable-multicluster-fat32.md` (status → `Accepted`), `docs/adr/README.md`
- `docs/requirements.md`, `docs/traceability.md`, `docs/high-level-design.md`, `docs/testing.md`, `docs/glossary.md`, `docs/plan/roadmap.md`, `docs/development-status.md`, `docs/development-log.md`, `docs/context-map.md` (regenerated)
- `.ai/task-cards/TC-015-writable-multicluster-fat32.md`, `.ai/task-cards/INDEX.md` (regenerated), `.ai/sessions/SESSION-*.md`, `.ai/sessions/INDEX.md` (regenerated), `.ai/handoff-practices.md`

## Explicitly Forbidden

- Changing the boot chain, FAT32 on-disk format, the VFS mount contract or the root image hash
- Changing `tools/fat32_format.py` or adding any new fixture
- Implementing long file names, subdirectories or the `|` pipeline in this batch
- Writing files larger than four clusters (16384 bytes) or making capture truncation a user-visible error in this batch
- Adding third-party runtime or script dependencies (INV-05)
- Hand-editing generated artifacts (INV-02): only `gen_ai_index.py`, `context-map` generator and `golden-images` regeneration run the writes
- Deleting or loosening existing checks (only `fat32_overwrite`/`fat32_append` are updated, not removed), or writing implementation code before ADR-0015 is `Accepted` and this card is `Confirmed`

## Test Plan

- Tests added/modified: `tools/build_os.py` — extend Boot 6 with the multi-cluster round and add `fat32_multicluster` (no new boot round, no Bochs outside the existing Boot 6); update `fat32_overwrite` and `fat32_append` for the now-writable `BIG.TXT`.
- Red-phase command and expected failure: `python tools/build_os.py` with `emit`/multi-cluster write not yet wired → `[FAIL] fat32_multicluster` while the existing checks pass.
- Failure paths: `emit 500 >> /BIG.TXT` (after `emit 16000 > /BIG.TXT`) → `append: file too large`; the `write:`/`append:` no-space paths and the `>` `file too large` defensive path are code-review-only (no full-volume fixture, no larger-than-four-cluster fixture).

## Acceptance

- [x] Red phase observed and recorded
- [x] Green phase observed and recorded
- [x] Verification row from AGENTS.md §2.2 applied (kernel logic: failing test first + boot smoke + console contract)
- [x] Generated artifacts regenerated and checked (golden manifest floppy hash; `.ai` indexes; context map)
- [x] Controlled documents bumped once
- [x] Commit message carries a type prefix and an anchor
- [x] No new compiler warnings

## Documents to Sync

- [x] docs/requirements.md (`FR-16` → `Implemented`), docs/traceability.md (`FR-16` → `Implemented`)
- [x] docs/high-level-design.md (new §decision), docs/testing.md §3, docs/glossary.md (`Multi-cluster write`/`emit`), docs/plan/roadmap.md (P9)
- [x] docs/development-status.md, docs/development-log.md, docs/context-map.md (regenerated)
- [x] docs/adr/0015-writable-multicluster-fat32.md (`Accepted`), docs/adr/README.md
- [x] `.ai` card/index/session

## Actual Changes / Deviations (fill in when done)

Implemented as proposed; no deviations.
- Red phase: the `fat32_multicluster` check failed against the pre-kernel-change build (`[FAIL] fat32_multicluster`, 18 passed / 1 failed, exit 1), per the Test Plan.
- Green phase: `python tools/build_os.py --check-golden` = `20 passed, 0 failed` (default `19 passed, 0 failed` = 1 build + 1 `persist_disk` + 17 boot; `--build-only --check-golden` = `3 passed, 0 failed`).
- Floppy golden hash `b61e4f37…` → `d944b68d…` (kernel changed); root image hash unchanged (`9c99c1af…`). `kernel.exe` size 97792 bytes; no new compiler warnings.
- Batch not yet committed (owner authorization pending per AGENTS.md §9); the commit box above stays unticked until then.
