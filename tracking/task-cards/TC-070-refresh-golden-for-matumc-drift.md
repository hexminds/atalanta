---
card_id: TC-070
title: Refresh Golden image manifest for current matumc toolchain
level: L1
status: Done
owner: funnyddq
created: 2027-01-01
related_fr: []
related_adr: [ADR-0007]
related_task: []
---

# TC-070 · Refresh Golden Manifest for `matumc` Drift

Authorized by the owner's explicit selection of "刷新 Golden 并提交" on 2027-01-01T21:55:52+08:00 after `SESSION-20270101-02` reported the upstream `matumc` Golden drift.

## Goal

Make `tools/golden-images.sha256` match the deterministic image produced by the current sibling `matumc` toolchain so `python tools/verify.py --force` exits 0 without loosening any check.

## Design proposal

1. **Change points and files**:
   - `tools/golden-images.sha256`: replace the two stale digests with the SHA-256 values measured from a clean `python tools/build_os.py --build-only` run on the current toolchain.
   - `.ai/task-cards/TC-070-refresh-golden-for-matumc-drift.md`: authorization, design proposal and measured result.
   - `.ai/sessions/SESSION-20270101-02.md`: record the resolution of the upstream Golden blocker.
2. **Approach**: use the existing `tools/build_os.py` image builder and `check_golden` manifest format (`<sha256>  <image-name>`); no change to `tools/build_os.py`, `tools/verify.py`, or any kernel/boot source. Re-run full `python tools/verify.py --force` for byte-identity and boot-round confirmation.
3. **Compatibility and impact**: the Golden baseline moves from `matumc` at `TC-067` (`kernel.exe` 414208 B) to the current `../matum` HEAD `89b4705` with uncommitted `src/ir/irgen.c` (+1 line) (`kernel.exe` 413696 B). All 34 Bochs boot rounds, CTest and document gates already passed on the new image; the changed bytes are toolchain codegen output, not an `atalanta` behavior change (ADR-0007 / INV-08 per-platform determinism still holds). If `../matum` changes again, this manifest must be refreshed in a new card.
4. **Rejected alternatives and why**:
   - *Keeping the old Golden manifest*: leaves `tools/verify.py` and CI permanently red on a comment-only atalanta change, blocking the handoff batch.
   - *Loosening or removing `golden_image` / skipping Bochs rounds*: explicitly forbidden by AGENTS.md §8 and weakens ADR-0007.
5. **Verification method**: `python tools/verify.py --force` expects exit 0 with all 8 document gates, 6/6 CTest Debug and 49/49 `build_os` checks PASS (including `golden_image` and all 34 Bochs boot rounds). Expected values come from the deterministic build output measured on this host.

## Files Allowed to Change (whitelist)

- `tools/golden-images.sha256`
- `.ai/task-cards/TC-070-refresh-golden-for-matumc-drift.md`
- `.ai/sessions/SESSION-20270101-02.md`

## Explicitly Forbidden

- Modifying `tools/build_os.py`, `tools/verify.py`, kernel/boot sources, or `../matum`.
- Disabling or weakening any Golden or Bochs check.

## Acceptance

- [x] Manifest digests measured from a clean build, not hand-guessed
- [x] `python tools/verify.py --force` exits 0 (49/49 `build_os` checks)
- [x] Commit authorization covered by the owner's "刷新 Golden 并提交" selection

## Actual changes / deviations

- Measured on `../matum` HEAD `89b4705` (uncommitted `src/ir/irgen.c` +1 line; `matumc.exe` built 2027-01-01 18:48): `atalanta-floppy.img` = `155c0c3ec3a08a44990bfd08086106c7a94bbe5a762b873751f87fcb76601437`, `atalanta-root.img` = `022bae99b3a0d474c90c64532a74cf676af33af8cbb7505a6462b5bfe74b5c1e`, `kernel.exe` = `413696` bytes.
- Updated `tools/golden-images.sha256` with these two digests.
- Final verification: `python tools/verify.py --force` → **PASS** (exit 0, `43.50s`): 8/8 document gates (`1.99s`), 6/6 CTest Debug (`1.52s`), 49/49 `build_os` checks (`39.81s`), including `build_image`, `golden_image`, `persist_disk`, and all 34 Bochs boot rounds (`35.50s`). `.verify_stamp.json` stamped green.
