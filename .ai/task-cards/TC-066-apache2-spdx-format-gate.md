---
card_id: TC-066
title: Adopt Apache-2.0 LICENSE, NOTICE, SPDX headers, check_copyright and clang-format baseline
level: L1
status: Done
owner: funnyddq
created: 2027-01-01
related_fr: []
related_adr: []
related_task: []
---

# TC-066 · Adopt Apache-2.0, SPDX Headers & Format Gate

Authorized by the owner-approved Hexminds multi-repo governance plan handoff memo (`.ai/inbox/2027-01-01-hexminds-governance-plan.md`, `D-02`, 2027-01-01) and the user's instruction to process the handoff ticket.

## Goal

Align `atalanta` licensing, attribution, copyright checking, and C formatting configuration with `tatum` and `matum`:

1. Replace root `LICENSE` with verbatim Apache License 2.0 text.
2. Add root `NOTICE` following the Apache Software Foundation template with `Atalanta` and `Hexminds Technology Co., Ltd.`.
3. Add stdlib-only `tools/check_copyright.py` and wire it into `tools/verify.py` (`DOC_GATES`).
4. Add two-line English SPDX headers to all tracked `CMakeLists.txt`, `.mtm`, and `.py` files (`.c`/`.h` supported by the gate when added later).
5. Add `.clang-format` and `tools/format.py` aligned with `tatum`/`matum` (in English per `AGENTS.md`).

## Design proposal

1. **Change points and files**:
   - `LICENSE`: replace proprietary license text with verbatim Apache License 2.0 text matching `matum/LICENSE`.
   - `NOTICE`: add ASF-standard notice for `Atalanta` (`Copyright 2026 Hexminds Technology Co., Ltd.`).
   - `.clang-format`: add LLVM-based 4-space / 100-col C formatting baseline aligned with `matum`/`.clang-format`.
   - `tools/format.py`: add English-language stdlib Python 3 `clang-format` / `clang-tidy` wrapper (`--check`, `--staged`, `--tidy`) aligned with `matum/tools/format.py`.
   - `tools/check_copyright.py`: add stdlib Python 3 gate verifying `LICENSE`, `NOTICE`, and two-line SPDX headers across tracked `.c`/`.h`/`.cpp`/`.hpp`/`.mtm`/`.py`/`.sh`/`CMakeLists.txt` files.
   - `tools/verify.py`: append `check_copyright` to `DOC_GATES`.
   - `CMakeLists.txt`, `tests/CMakeLists.txt`, `kernel/*.mtm`, `tools/*.py`: prepend two-line English SPDX header (after shebang when present).
   - `.ai/task-cards/TC-066-apache2-spdx-format-gate.md`, `.ai/sessions/SESSION-20270101-01.md`, `.ai/STATUS.md`, `.ai/task-cards/INDEX.md`, `.ai/sessions/INDEX.md`: task card, handoff record, and regenerated indexes.
2. **Approach**: mirror `matum`'s proven `LICENSE`, `NOTICE`, `.clang-format`, `tools/check_copyright.py`, and `tools/format.py` implementations, adapted for `Atalanta` and English project conventions. No runtime code logic changes; only comment headers are added to `.mtm` and `.py` files.
3. **Compatibility and impact**:
   - Root `LICENSE` changes from proprietary to Apache-2.0 per owner governance decision D-02.
   - `kernel/*.mtm` receive comment-only headers; Golden image SHA-256 hashes must remain identical (`atalanta-floppy.img`, `atalanta-root.img`), verified by `tools/verify.py`.
   - `tools/verify.py` gains one fast stdlib doc gate (`check_copyright`); no new third-party dependencies (INV-05 preserved).
   - No C/H files currently exist in `atalanta`; `tools/format.py --check` exits 0 with a clear no-files message until C/H sources are introduced.
4. **Rejected alternatives and why**:
   - *Skipping `tools/format.py` and `.clang-format` because no `.c`/`.h` files exist yet*: rejected because the handoff explicitly requires aligning formatting tooling across all four C/Native repositories.
   - *Skipping `tests/CMakeLists.txt` by copying `matum`'s `"tests/"` skip entry*: rejected because `atalanta/tests/` contains only `CMakeLists.txt`, which is explicitly in scope for SPDX headers.
5. **Verification method**:
   - `python tools/check_copyright.py`: expects exit 0 with all 27 tracked in-scope files (`CMakeLists.txt`, `tests/CMakeLists.txt`, 5 `.mtm`, 20 `.py` including the two new scripts) passing.
   - `python tools/format.py --check`: expects exit 0.
   - `python tools/verify.py`: expects exit 0 (all doc gates including `check_copyright`, CTest, all registered Bochs boot rounds, Golden SHA-256 match).

## Files Allowed to Change (Whitelist)

- `.ai/task-cards/TC-066-apache2-spdx-format-gate.md`
- `.ai/sessions/SESSION-20270101-01.md`
- `.ai/STATUS.md` (regenerated)
- `.ai/task-cards/INDEX.md` (regenerated)
- `.ai/sessions/INDEX.md` (regenerated)
- `.clang-format`
- `LICENSE`
- `NOTICE`
- `CMakeLists.txt`
- `tests/CMakeLists.txt`
- `kernel/*.mtm`
- `tools/*.py`

## Actual changes / deviations

- Completed all governance edits:
  - Replaced root `LICENSE` with verbatim Apache License 2.0 text copied from `../matum/LICENSE`.
  - Added root `NOTICE` (`Atalanta`, `Copyright 2026 Hexminds Technology Co., Ltd.`, standard ASF attribution).
  - Added `.clang-format` and English-language `tools/format.py` aligned with `tatum`/`matum`.
  - Added stdlib-only `tools/check_copyright.py` and wired it into `tools/verify.py` (`DOC_GATES`).
  - Added two-line English SPDX headers (preserving original line endings and shebang placement) to all 25 tracked in-scope files (`CMakeLists.txt`, `tests/CMakeLists.txt`, 5 `kernel/*.mtm`, 18 `tools/*.py`).
- Verification results:
  - `python tools/check_copyright.py`: PASS (`25 files checked, 0 errors`; explicit check on new untracked `tools/check_copyright.py` and `tools/format.py`: `2 files checked, 0 errors`).
  - `python tools/format.py --check`: PASS (`OK clang-format (no C/H files to check)`).
  - `python tools/verify.py --force`: **PASS** (exit 0, `62.81s`) after `TC-067` resolved the upstream `matumc` `BUG-162` compatibility issue: 8/8 document gates (`3.36s`), 6/6 CTest Debug (`2.77s`), 49/49 `build_os` checks (all 34 Bochs boot rounds + `build_image` + `golden_image` + `persist_disk`, `56.17s`).
- Handoff memo `.ai/inbox/2027-01-01-hexminds-governance-plan.md` deleted upon completion.
