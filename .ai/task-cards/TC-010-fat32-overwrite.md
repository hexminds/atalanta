---
card_id: TC-010
title: In-place overwrite of a single-cluster FAT32 file through shell redirection
level: L2
status: Done
owner: funnyddq
created: 2026-12-19
related_adr: [ADR-0010]
related_inv: [INV-01, INV-05, INV-08]
---

# TC-010 In-place overwrite of a single-cluster FAT32 file through shell redirection

## Goal

`echo <text> > /NAME` writes to an existing single-cluster 8.3 file in place (same cluster, size updated, zero-padded tail) instead of failing with `write: file exists`; non-regular and multi-cluster targets are rejected without being modified, with distinct stable messages. The FAT32 formatter gains a deterministic two-cluster `BIG.TXT` fixture so the rejection and the multi-cluster read path are asserted by the boot smoke test.

## Basis

- Decision: [`docs/adr/0010-fat32-overwrite.md`](../../docs/adr/0010-fat32-overwrite.md) (Accepted, L2)
- Invariants honored: INV-01 (spec, code and tests describe one behavior), INV-05 (no new runtime or script dependency), INV-08 (runtime writes stay on the per-boot copy; build-time images deterministic)
- Upstream plan: [`docs/plan/roadmap.md`](../../docs/plan/roadmap.md) §5 — P5.1
- Requirement: `FR-11` in [`docs/requirements.md`](../../docs/requirements.md) (`Not started` until this card lands)

## Change Level and Rationale

L2. The change adds user-visible shell behavior (overwrite plus new failure messages), a changed FAT32 write path and changed build-time images (kernel bytes plus the root fixture). It does not alter the boot chain, the INV-07 handoff or the panic protocol. ADR-0010 is `Accepted` and the owner confirmed this card on 2026-12-19.

## Design Proposal (mandatory before coding)

1. **Change points and files**:
   - `kernel/kernel.mtm`: `fat32_find` records the matched entry location/attribute (`g_fat32_found_lba`, `g_fat32_found_off`, `g_fat32_found_attr`); add `fat32_write_file(name11, content, size): i32` (create-or-overwrite dispatch, result codes `0` created / `1` overwritten / `2` too large / `3` not a file / `4` no space) reusing the ADR-0008 create helpers; the `shell_exec` redirect branch calls it and maps result codes to the message table.
   - `tools/fat32_format.py`: seed the deterministic two-cluster `BIG.TXT` (clusters 4 -> 5, stable pattern) and update the FSInfo free count / next-free hint.
   - `tools/build_os.py`: update the Boot 6 redirect steps, replace the `write: file exists` assertion in `fat32_write`, add the `fat32_overwrite` check.
   - `tools/golden-images.sha256`: regenerate both image hashes (floppy from the kernel write-path change, root from the fixture).
   - Docs and records: `docs/requirements.md` (`FR-11` -> `Implemented`), `docs/traceability.md`, `docs/high-level-design.md` §1/§6 + ADR-0010 decision section, `docs/glossary.md`, `docs/testing.md` §3, `docs/plan/roadmap.md` P5.1, `docs/development-status.md`, `docs/development-log.md`, `docs/adr/0010-fat32-overwrite.md` (Accepted) + `docs/adr/README.md`, `.ai/task-cards/TC-010...`, `.ai/task-cards/INDEX.md` (regenerated), `.ai/sessions/**`.

2. **Approach**: `fat32_write_file` first calls `fat32_find(name11)`; not found -> the existing create path (allocate cluster, mark EOC in both FAT copies, zero-fill + write cluster, find free directory entry, write 32-byte entry; failure to allocate or find an entry returns `4`). Found -> check the attr bits before any write (`0x10` directory / `0x08` volume -> `3`), then check single-cluster (`fat32_next_cluster(cluster) >= 0x0FFFFFF8`) and `size`/cluster capacity -> `2`; otherwise overwrite the existing cluster's sectors (zero-padding the tail), then read-modify-write just the directory entry's size field at offset +28 via the recorded lba/offset and return `1`. No FAT entry changes and no new directory entry are needed on overwrite. The shell maps the code to `write ok` (0/1), `write: file too large` (2), `write: not a file` (3), `write: no space` (4).

3. **Compatibility and impact**: existing create behavior for new names is unchanged (`write ok`); the redirect messages `redirect: missing command` / `redirect: missing path` are unchanged; `write: file exists` (ADR-0008) is retired and its test assertion replaced by overwrite assertions. `ls`/`cat`/VFS reads are untouched; `cat /BIG.TXT` now exercises the existing multi-cluster chain walk. Both images change — the root image from the `BIG.TXT` fixture and the floppy image from the kernel write-path change — so both golden hashes in `tools/golden-images.sha256` are regenerated in the same batch. Runtime writes still target only the per-boot disk copy (INV-08).

4. **Rejected alternatives and why**: delete-then-create, multi-cluster chain allocation/freeing in this batch, append (`>>`) instead of overwrite, keeping the single `write: file exists` failure message, and rescanning the directory instead of recording the entry location — all rejected in ADR-0010 §4.

5. **Verification method**: red phase = implement the overwrite path but seed the `fat32_overwrite` expectation to a wrong marker (or stub `fat32_write_file` overwrite to fail) so `python tools/build_os.py` reports `[FAIL] fat32_overwrite`; green phase = correct it and observe `[PASS] fat32_overwrite` in a full `python tools/build_os.py --check-golden` run. Expected final count: 15 passed / 0 failed (`build_image`, `golden_image`, 13 boot checks including `fat32_overwrite`), with `fat32_mount`/`fat32_list`/`fat32_cat`/`fat32_write` still passing.

## Files Allowed to Change (whitelist)

- `kernel/kernel.mtm`
- `tools/fat32_format.py`, `tools/build_os.py`, `tools/golden-images.sha256`
- `docs/requirements.md`, `docs/traceability.md`, `docs/high-level-design.md`, `docs/glossary.md`, `docs/testing.md`, `docs/plan/roadmap.md`, `docs/development-status.md`, `docs/development-log.md`, `docs/adr/0010-fat32-overwrite.md`, `docs/adr/README.md`, `docs/context-map.md` (regenerated)
- `.ai/task-cards/TC-010-fat32-overwrite.md`, `.ai/task-cards/INDEX.md` (regenerated), `.ai/sessions/**`

## Explicitly Forbidden

- Delete, append (`>>`), long file names, subdirectories, multi-cluster file writing or the `|` pipeline (out of scope)
- Changing the boot chain, the INV-07 handoff, the panic/guard protocols or the root fixture beyond `BIG.TXT` (the floppy image changes only through the kernel write-path code)
- Third-party runtime or script dependencies (INV-05): only kernel code and Python stdlib are used
- Hand-editing generated artifacts (INV-02)
- Demoting or deleting `fat32_mount`, `fat32_list`, `fat32_cat` or the other 9 boot-smoke checks (only the retired `write: file exists` assertion inside `fat32_write` is replaced)

## Test Plan

- Tests added/modified: `tools/fat32_format.py` fixture `BIG.TXT` (two clusters, deterministic marker at the start and data past 4096 bytes); `tools/build_os.py` Boot 6 steps and `fat32_write` + new `fat32_overwrite` checks.
- Red-phase command and expected failure: `python tools/build_os.py` with the `fat32_overwrite` expectation seeded to a wrong marker -> `[FAIL] fat32_overwrite` and non-zero exit.
- Failure paths: redirect to a multi-cluster file -> `write: file too large`, followed by `cat` proving the bytes are unchanged; directory/non-regular target -> `write: not a file` (defensive, not fixture-tested); no free cluster or directory entry on create -> `write: no space`; path-only and command-only redirects keep `redirect: missing path` / `redirect: missing command`.

## Acceptance

- [x] Red phase observed and recorded
- [x] Green phase observed and recorded
- [x] Verification row from AGENTS.md §2.2 applied (kernel logic: failing test first + boot smoke + console contract)
- [x] Generated artifacts regenerated and checked (golden manifest both hashes; `.ai` indexes; context map)
- [x] Controlled documents bumped once
- [x] Commit message carries a type prefix and an anchor (commit pending owner authorization)
- [x] No new compiler warnings

## Documents to Sync

- [x] `docs/requirements.md` (`FR-11`), `docs/traceability.md` (`FR-11`)
- [x] `docs/high-level-design.md` §1/§6 + ADR-0010 decision section (§12)
- [x] `docs/glossary.md` (`Overwrite`, `Multi-cluster file`), `docs/testing.md` §3
- [x] `docs/plan/roadmap.md` (P5.1 done), `docs/development-status.md`, `docs/development-log.md`
- [x] `docs/adr/0010-fat32-overwrite.md` (Accepted), `docs/adr/README.md`; `.ai` task card + indexes; handoff

## Actual Changes / Deviations (fill in when done)

- **Kernel** (`kernel/kernel.mtm`): `fat32_find` now sets `g_fat32_found` plus the matched entry's lba/offset/attribute; `fat32_create_file` was split into `fat32_create_new` (create-only helper, returns 0/1) and `fat32_write_file` (create-or-overwrite dispatch returning `0` created, `1` overwritten, `2` too large, `3` not a file, `4` no space). Overwrite rewrites the existing cluster's sectors with a zero-padded tail and read-modify-writes only the directory-entry size field at offset +28; no FAT write and no new entry. The shell maps the codes to `write ok` (0/1), `write: file too large` (2), `write: not a file` (3), `write: no space` (4).
- **Defensive detail**: the overwrite path rejects a matched entry whose start cluster is `< 2` with `3` (`not a file`) before touching `fat32_next_cluster`, since a zero-cluster entry would otherwise underflow the cluster LBA computation. This guard is not exercised by the smoke test.
- **Fixture** (`tools/fat32_format.py`): `BIG.TXT` is 5000 bytes (`BIGSTART:` + deterministic hex pattern + `:BIGEND`) on clusters 4 -> 5; FAT entries 4 -> 5 and 5 = EOC, root entry at offset 96, FSInfo free count = clusters - 4, next-free hint = 6.
- **Tests** (`tools/build_os.py`): Boot 6 adds `cat /BIG.TXT` (marker `BIGEND`), shorter and longer overwrites of `/WRITE.TXT`, overwrite of `/HELLO.TXT`, rejected overwrite of `/BIG.TXT` (`write: file too large`), and a sentinel `DONE.TXT` after the rejection so ordering of the post-rejection `cat /BIG.TXT` is observable in the cumulative serial buffer. `fat32_overwrite` asserts the overwrite markers, exactly two `\nWRITE.TXT\n` listings (one per `ls`, no duplicate entry), and `BIGSTART:`/`BIGEND` after the rejection.
- **Golden manifest**: both hashes changed, as corrected in ADR-0010 before implementation — floppy `6a972e26abe436f43b0ba6ce75d6751e99b145315256edce937cc64fcc098bab` -> `d53206f17e0fe9fe4f8dc69f53b4f940f3bfe82fd1186990238b6479863fdb34`, root `dca297558ef3616f20cfb8ff32ef12801f3bb5fcace81a9bda94373f659774b6` -> `9c99c1aff0a710ffa903368cdead7b6b83c03b9059bda340e08df8a800cc4df7`.
- **Red phase**: new fixture + Boot 6 expectations against the old kernel -> `python tools/build_os.py` reported `13 passed, 1 failed` (`[FAIL] fat32_overwrite`, exit 1); multi-cluster `cat /BIG.TXT` already passed.
- **Green phase**: after the kernel change -> `python tools/build_os.py` reported `14 passed, 0 failed`; `python tools/build_os.py --check-golden` reported `15 passed, 0 failed` (exit 0); a second `--build-only --check-golden` run (run after this card was written) confirmed the same hashes.
- **Deviations**: none beyond the corrected both-images golden note (proposal updated before code) and the defensive `< 2` cluster guard above. `write: not a file` and `write: no space` remain untested defensive paths as planned.
