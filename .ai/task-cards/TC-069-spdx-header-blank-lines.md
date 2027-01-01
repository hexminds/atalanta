---
card_id: TC-069
title: Align SPDX copyright header blank lines and check_copyright.py enforcement
level: L1
status: Done
owner: funnyddq
created: 2027-01-01
related_fr: []
related_adr: []
related_task: []
---

# TC-069 · SPDX Header Blank-Line Alignment

Authorized by the owner's instruction to process `.ai/inbox/MATUM-20270101-spdx-header-blank-lines.md` (`ADR-0078` / `TRI-REPO`, 2027-01-01).

## Goal

Make every SPDX-tracked source file follow the tri-repo header spacing rule (one blank line after a leading `#!` shebang, one blank line after the SPDX copyright header block), and enforce both rules in `tools/check_copyright.py` so edits cannot regress.

## Design proposal

1. **Change points and files**:
   - `CMakeLists.txt`, `tests/CMakeLists.txt`, `kernel/*.mtm`, `tools/*.py` (27 files total, including untracked `tools/check_copyright.py` and `tools/format.py`): insert one blank line after the SPDX header line; for `.py` files also insert one blank line after the leading `#!` shebang.
   - `tools/check_copyright.py`: add two blank-line checks mirroring `matum/tools/check_copyright.py` lines 84-108 and 130-144 (`require_blank_after_shebang`, `require_blank_after_header`).
   - `.ai/task-cards/TC-069-spdx-header-blank-lines.md`: authorization and design record.
2. **Approach**: byte-preserving header-only insertion (original LF/CRLF endings and existing `//` header style kept; no conversion of `.mtm` headers to `/* */` blocks). Reuse `tools/check_copyright.py`'s existing style classification and `_check_header` window; extend it with explicit blank-line assertions instead of adding a new gate (gate already wired into `tools/verify.py` `DOC_GATES` by `TC-066`).
3. **Compatibility and impact**: comment/whitespace-only edits; no runtime behavior, public API, boot contract, or Python semantics change. Golden image SHA-256 must stay identical (`atalanta-floppy.img`, `atalanta-root.img`); `tools/verify.py` checks this plus all 8 doc gates, CTest and Bochs boot rounds. `tools/check_copyright.py` becomes stricter (27 files must now satisfy both blank-line rules).
4. **Rejected alternatives and why**:
   - *Converting atalanta's `//` `.mtm` headers to C-style `/* ... */` blocks to match matum exactly*: rejected because the handoff only asks for blank-line alignment, and comment-style conversion would inflate the diff without adding rule compliance.
   - *Keeping the blank-line rule as documentation only*: rejected because the handoff explicitly requires `check_copyright.py` enforcement to prevent regressions.
5. **Verification method**: `python tools/check_copyright.py` expects exit 0 with `27 files checked, 0 errors`; negative check with a temporary file missing the blank line must produce the corresponding error; `python tools/verify.py` expects exit 0 (all doc gates, CTest, Bochs rounds, Golden SHA-256 unchanged). Expected values come from the handoff's verification suggestions and `matum/tools/check_copyright.py`.

## Files Allowed to Change (whitelist)

- `.ai/task-cards/TC-069-spdx-header-blank-lines.md`
- `tools/check_copyright.py`
- `CMakeLists.txt`
- `tests/CMakeLists.txt`
- `kernel/*.mtm`
- `tools/*.py`

## Explicitly Forbidden

- Changing SPDX holder text, license text, or header comment style.
- Modifying compiled source lines beyond header blank lines.
- Touching sibling repositories.

## Acceptance

- [x] All 27 in-scope files have a blank line after shebang (hash style) and after the SPDX header block
- [x] `tools/check_copyright.py` enforces both rules and rejects negative fixtures
- [x] `python tools/check_copyright.py` green
- [x] `python tools/verify.py` green — resolved by `TC-070` Golden refresh; final full run PASS (8/8 doc gates, 6/6 CTest, 49/49 `build_os`)
- [ ] Golden image SHA-256 unchanged — upstream `matumc` drift changed the image baseline; handled in `TC-070`

## Actual changes / deviations

- Inserted 20 blank lines after shebangs in `tools/*.py` and 27 blank lines after SPDX header lines across `CMakeLists.txt`, `tests/CMakeLists.txt`, `kernel/*.mtm` and `tools/*.py`, preserving original LF endings and `//` / `#` header styles.
- Extended `tools/check_copyright.py` `_check_header` with `missing blank line after shebang before copyright header` and `missing blank line after SPDX copyright header` checks (C-style `*/` aware).
- Negative check: a temporary `.py` with no shebang blank line and no header blank line produced both expected errors; removed afterwards.
- Handoff ticket `.ai/inbox/MATUM-20270101-spdx-header-blank-lines.md` deleted upon completion; receipt written to `matum/.ai/inbox/`.
- **Deviation / upstream blocker (2027-01-01T21:54:36+08:00)**: full `python tools/verify.py --force` exited 1 in `63.34s` — 8/8 doc gates PASS (`2.03s`), 6/6 CTest Debug PASS (`1.93s`), 48/49 `build_os` checks PASS including all 34 Bochs boot rounds (`54.01s`), `golden_image` FAIL. `kernel.exe` is `413696` bytes (previous `414208`); `atalanta-floppy.img` = `155c0c3ec3a08a44990bfd08086106c7a94bbe5a762b873751f87fcb76601437`, `atalanta-root.img` = `022bae99b3a0d474c90c64532a74cf676af33af8cbb7505a6462b5bfe74b5c1e`. Root cause is outside this card: sibling `../matum` HEAD moved to `89b4705` (21:21) and has uncommitted `src/ir/irgen.c` (+1 line), while this card's `kernel/*.mtm` diff is 5 comment-only blank lines. Golden manifest `tools/golden-images.sha256` was deliberately **not** updated (AGENTS.md §8); owner decision needed on a separate Golden refresh card once the `matumc` toolchain is settled.
