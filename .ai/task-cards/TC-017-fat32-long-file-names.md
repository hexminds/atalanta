---
card_id: TC-017
title: FAT32 VFAT long file names (read/write/delete with UTF-8 names and short aliases)
level: L2
status: Done
owner: funnyddq
created: 2026-12-20
related_adr: [ADR-0017]
related_inv: [INV-02, INV-05, INV-08]
---

# TC-017 FAT32 VFAT long file names (read/write/delete with UTF-8 names and short aliases)

## Goal

`ls`/`cat`/`rm`/`rmdir`/`>`/`>>` read and write VFAT long file names case-sensitively, with UTF-8 names in the kernel, UTF-16LE on disk, and a generated 8.3 short alias plus its checksum. A pre-seeded long-named fixture and a runtime-created long-named file are each listable and readable via both the long name and the generated alias, and `rm` removes both: `ls /` shows `LongFileName.TXT`; `cat /LongFileName.TXT` and `cat /LONGFI~1.TXT` both return `This is a long file name.`; `echo lfn-write > /MyLongFile.TXT` prints `write ok`; `cat /MyLongFile.TXT` and `cat /MYLONG~1.TXT` both return `lfn-write`; `rm /MyLongFile.TXT` and `rm /LongFileName.TXT` each print `rm ok` and the follow-up `cat` prints `cat: file not found`. A name that fits 8.3 keeps the existing single short-entry behavior, and the `matum> ` prompt, the root image layout and all existing single-level messages are unchanged.

## Basis

- Decision: [`docs/adr/0017-fat32-long-file-names.md`](../../docs/adr/0017-fat32-long-file-names.md) (Accepted, L2)
- Specification clauses: `docs/high-level-design.md` §1/§6/§19 (FAT32 driver LFN duties, UTF-8 <-> UTF-16LE conversion, short-alias generation); ADR-0006 (read), ADR-0008 (create), ADR-0010 (overwrite), ADR-0013 (append), ADR-0014 (delete), ADR-0016 (subdirectories)
- Requirement: `FR-18` in [`docs/requirements.md`](../../docs/requirements.md) (`Not started` during planning, then `Implemented`)
- Upstream plan: [`docs/plan/roadmap.md`](../../docs/plan/roadmap.md) P11 (long file names; the `|` pipeline stays deferred)
- Invariants: INV-02 (generated artifacts named "generator + check script"; only source changes), INV-05 (Python 3 standard library only), INV-08 (runtime writes touch only the per-boot root copy; the floppy hash moves with kernel changes and the root hash moves with the seeded fixture)

## Change Level and Rationale

L2. The change adds VFAT long-file-name read/write/delete with UTF-8 <-> UTF-16LE conversion and short-alias generation, seeds a long-named fixture in the root image (moving the root hash), and changes the kernel (moving the floppy hash, INV-08). It does not change the boot chain, FAT32 on-disk format, panic protocol, VFS mount contract or the `matum> ` prompt. ADR-0017 must be `Accepted` and this card `Confirmed` before implementation code is written.

## Design Proposal (mandatory before coding)

1. **Change points and files**:
   - `kernel/kernel.mtm`: add LFN read (assemble the `0x0F` entries preceding each short entry — sequence byte with bit `0x40` marking the last entry stored first, 13 UTF-16LE code units per entry and the checksum at offset 13 — and accept the assembled name only when its checksum matches the following short entry, else fall back to 8.3), LFN write (`>`/`>>`/`mkdir` write the LFN entries, a generated short alias and the checksum), UTF-8 <-> UTF-16LE conversion at the directory-entry boundary, case-sensitive byte-wise long-name matching, and an LFN-aware delete that frees the preceding LFN entries together with the short entry; `fat32_find_free_dir_entry` locates N+1 contiguous free entries (N LFN + 1 short). A name that already fits 8.3 is written as before (short entry only).
   - `tools/fat32_format.py`: seed the long-named fixture `LongFileName.TXT` (alias `LONGFI~1.TXT`) using the same alias/checksum rules as the kernel, so the read path is verified against a reference implementation.
   - `tools/build_os.py`: add Boot 9 and the `fat32_lfn_read`/`fat32_lfn_write`/`fat32_lfn_delete` checks (list the long name, read via the long name and the 8.3 alias, create a long-named file at runtime, read it back via both names, then delete both files); the existing `fat32_*` checks stay unchanged.
   - `tools/golden-images.sha256`: regenerate both hashes (kernel changed and the long-named fixture is seeded).
   - `docs/high-level-design.md` §1/§6/§19, `docs/testing.md` §3, `docs/glossary.md` (add `LFN`/`UTF-16LE`/`short alias`), `docs/plan/roadmap.md` (P11), `docs/development-status.md`, `docs/development-log.md`, `docs/context-map.md` (regenerated).
   - `docs/requirements.md` (`FR-18` -> `Implemented`), `docs/traceability.md` (`FR-18` -> `Implemented`), `docs/adr/0017-fat32-long-file-names.md` (-> `Accepted`), `docs/adr/README.md` (index row status).
   - `.ai/task-cards/TC-017-fat32-long-file-names.md`, `.ai/task-cards/INDEX.md` (regenerated), `.ai/sessions/SESSION-*.md`, `.ai/sessions/INDEX.md` (regenerated), `.ai/handoff-practices.md`.

2. **Approach**: `fat32_print_name`/`fat32_find`/`vfs_resolve_path` display and match the long name first and fall back to 8.3 when the LFN checksum is invalid or the entries are missing. The alias generator uppercases the ASCII subset, strips `" * / : < > ? \ |` (plus separator characters), splits at the last dot, keeps up to 6 base characters + `~N` and up to 3 extension characters, increments `N` to avoid a collision, and drops non-ASCII characters. UTF-8 (kernel side) <-> UTF-16LE (disk side) conversion happens at the directory-entry boundary; non-BMP code points use surrogate pairs. Delete tags the LFN entries preceding the short entry `0xE5` together with the short entry. The existing 8.3 create/overwrite/append/delete/mkdir/rmdir entry-location primitives are reused; only the entry write/scan paths are generalized to the N+1 LFN layout.

3. **Compatibility and impact**: 8.3-only names keep the exact existing single short-entry behavior and messages; the `matum> ` prompt is unchanged; the root image changes only by the seeded long-named fixture (its hash moves); the floppy hash moves with the kernel bytes. No new runtime or script dependency (INV-05). The default `python tools/build_os.py` pass count increments by three (the three new `fat32_lfn_*` checks) and `--check-golden` increments by three.

4. **Rejected alternatives and why**: ASCII-only LFN (the owner chose UTF-8 names with filesystem UTF-8 support); read-only LFN without alias generation (VFAT requires a short alias for every entry); case-insensitive matching (the owner chose case-sensitive, consistent with 8.3); Windows-exact tilde-hash alias (unnecessary complexity for a small driver); implementing the `|` pipeline first (orthogonal surface; LFN reuses the existing directory-entry primitives). All rejected in ADR-0017 §4.

5. **Verification method**: the `fat32_lfn_read`/`fat32_lfn_write`/`fat32_lfn_delete` boot checks, whose expected values come from ADR-0017 §2 and FR-18 — the marker messages in the Goal section. Existing `fat32_*` checks stay unchanged.

## Files Allowed to Change (whitelist)

- `kernel/kernel.mtm`
- `tools/fat32_format.py`, `tools/build_os.py`, `tools/golden-images.sha256` (regenerated hashes)
- `docs/adr/0017-fat32-long-file-names.md` (status -> `Accepted`), `docs/adr/README.md`
- `docs/requirements.md`, `docs/traceability.md`, `docs/high-level-design.md`, `docs/testing.md`, `docs/glossary.md`, `docs/plan/roadmap.md`, `docs/development-status.md`, `docs/development-log.md`, `docs/context-map.md` (regenerated)
- `.ai/task-cards/TC-017-fat32-long-file-names.md`, `.ai/task-cards/INDEX.md` (regenerated), `.ai/sessions/SESSION-*.md`, `.ai/sessions/INDEX.md` (regenerated), `.ai/handoff-practices.md`

## Explicitly Forbidden

- Changing the boot chain, FAT32 on-disk format, the VFS mount contract or the `matum> ` prompt
- Changing the existing single-level 8.3 messages or loosening existing checks
- Implementing the `|` pipeline, case-insensitive matching, or the Windows-exact tilde-hash alias in this batch
- Adding third-party runtime or script dependencies (INV-05)
- Hand-editing generated artifacts (INV-02): only `gen_ai_index.py`, the context-map generator and the golden-images regeneration run the writes
- Writing implementation code before ADR-0017 is `Accepted` and this card is `Confirmed`

## Test Plan

- Tests added/modified: `tools/build_os.py` — add Boot 9 (the VFAT LFN round) and the `fat32_lfn_read`/`fat32_lfn_write`/`fat32_lfn_delete` checks; `tools/fat32_format.py` seeds `LongFileName.TXT` (`LONGFI~1.TXT`); the existing `fat32_*` checks stay unchanged.
- Red-phase command and expected failure: `python tools/build_os.py` with the new fixture and Boot 9 in place but the LFN kernel paths not yet wired -> the three `fat32_lfn_*` checks fail (the shell still shows only the 8.3 alias and `echo ... > /MyLongFile.TXT` truncates to 8.3) while the existing checks pass.
- Failure paths: reading a long name whose LFN checksum does not match falls back to 8.3; a long-named file whose generated alias collides increments `~N`; a non-ASCII name round-trips through UTF-8 <-> UTF-16LE (surrogate pairs for non-BMP); a name longer than the shell input buffer is rejected at the shell; delete removes the LFN entries together with the short entry.

## Acceptance

- [x] Red phase observed and recorded
- [x] Green phase observed and recorded
- [x] Verification row from AGENTS.md §2.2 applied (kernel logic: failing test first + boot smoke + console contract)
- [x] Generated artifacts regenerated and checked (golden manifest both hashes; `.ai` indexes; context map)
- [x] Controlled documents bumped once
- [x] Commit message carries a type prefix and an anchor
- [x] No new compiler warnings

## Documents to Sync

- [x] docs/requirements.md (`FR-18` -> `Implemented`), docs/traceability.md (`FR-18` -> `Implemented`)
- [x] docs/high-level-design.md (§1/§6/§19), docs/testing.md §3, docs/glossary.md (`LFN`/`UTF-16LE`/`short alias`), docs/plan/roadmap.md (P11)
- [x] docs/development-status.md, docs/development-log.md, docs/context-map.md (regenerated)
- [x] docs/adr/0017-fat32-long-file-names.md (`Accepted`), docs/adr/README.md
- [x] `.ai` card/index/session

## Actual Changes / Deviations

- `kernel/kernel.mtm`: implemented ADR-0017 §2 — LFN read (assemble the `0x0F` entries preceding each short entry, 13 UTF-16LE code units + checksum per entry, accept only on a checksum match else 8.3 fallback), LFN write (`>`/`>>`/`mkdir` write the LFN entries, a generated short alias and the checksum), UTF-8 <-> UTF-16LE conversion, case-sensitive byte-wise long-name matching, and LFN-aware delete (frees the preceding LFN entries with the short entry); `fat32_find_free_dir_entry` locates N+1 contiguous free entries. A name that fits 8.3 is written as a short entry only.
- `tools/fat32_format.py`: seeded `LongFileName.TXT` (alias `LONGFI~1.TXT`, content `This is a long file name.\n`) using the same alias/checksum rules as the kernel.
- `tools/build_os.py`: added Boot 9 and the `fat32_lfn_read`/`fat32_lfn_write`/`fat32_lfn_delete` checks; the existing `fat32_*` checks are unchanged.
- `tools/golden-images.sha256`: floppy `d5e25e1a…` -> `4ba91dd0…` and root `9c99c1af…` -> `1bde180c…` (INV-02/INV-08).
- Deviation (fixture coverage vs ADR-0017 §2.7): the ADR also named a non-ASCII UTF-8 fixture; this batch seeds only the ASCII `LongFileName.TXT`. Non-ASCII names round-trip through the same UTF-8 <-> UTF-16LE conversion, but no boot fixture exercises a non-ASCII name. The boot checks cover read/create/delete (per FR-18's acceptance); overwrite/append of long names go through the same generalized `fat32_write_file`/`fat32_append_file` write path but are not separately boot-checked.