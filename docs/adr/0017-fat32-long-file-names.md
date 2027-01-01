---
title: FAT32 long file names (VFAT LFN) with UTF-8 names and short-name aliases
adr_id: ADR-0017
version: 0.2
status: Accepted
owner: funnyddq
last_reviewed: 2027-01-01
deciders: funnyddq
date: 2026-12-20
category: adr
source_of_truth: false
---

# ADR-0017 FAT32 long file names (VFAT LFN) with UTF-8 names and short-name aliases

## 1. Context

The FAT32 driver is 8.3-only. `fat32_encode_83` truncates every path component to an 11-byte 8.3 name, `fat32_name_eq` compares those 11 bytes case-sensitively, and `fat32_print_name` prints the 8.3 form. Directory iteration in `fat32_find` and `vfs_list` already skips LFN entries (`(attr & 0x0F) != 0x0F`) but never assembles them, so a volume that contains long-name entries only ever shows their 8.3 aliases. There is no way to read, and no way to write, a long file name.

Long file names were deferred through ADR-0006/0008/0010/0013/0014/0015/0016 (section 5 of each); ADR-0016 section 5 and [`development-status.md`](../development-status.md) name LFN (with the `|` pipeline) as the next deferred FAT32 surface after subdirectories.

Three scoping decisions were made by the owner:

1. **The kernel stores characters as UTF-8**, and the filesystem supports UTF-8 as well. On disk, the FAT32 VFAT long-entry format stores the name as UTF-16LE, so the driver converts UTF-8 (kernel side) <-> UTF-16LE (disk side) at the directory-entry boundary.
2. **Name matching is case-sensitive** (no case folding), consistent with the existing byte-wise 8.3 comparison.
3. **Short-name aliases are generated.** The VFAT format makes a short entry mandatory: the LFN entries only decorate a short entry, which carries the real cluster, size and attributes, and whose 11 bytes define the checksum that links the LFN entries. So a long name cannot exist without a short alias.

Determinism (INV-02/INV-08): reading LFN independently of the kernel's own write path needs a long-named entry that was written by a reference implementation, so a seeded long-named fixture is added to `tools/fat32_format.py` (this changes the root image and its golden hash). The write path itself is exercised at runtime, matching the ADR-0015/ADR-0016 approach.

## 2. Decision

The kernel gains full VFAT long-file-name support, read and write, with UTF-8 names in the kernel, UTF-16LE on disk, case-sensitive matching, and a generated 8.3 short alias.

1. **Encoding model.** Kernel filenames are UTF-8 byte strings. On disk, LFN entries store UTF-16LE; the driver converts UTF-8 <-> UTF-16LE at the directory-entry boundary (BMP characters map to 1-3 UTF-8 bytes; non-BMP characters use surrogate pairs, 4 UTF-8 bytes). No other codepage is supported.

2. **Read path.** Directory iteration assembles the LFN entries that precede each short entry: the sequence byte (bit `0x40` marks the last entry, which is stored first), 13 UTF-16LE code units per entry, and the checksum at offset 13. The assembled name is decoded UTF-16LE to UTF-8 and accepted only if its checksum matches the following short entry; otherwise the driver falls back to the 8.3 name. `fat32_print_name`, `fat32_find` and path resolution display and match the long name; a missing or checksum-invalid LFN falls back to 8.3.

3. **Write path.** `>`/`>>`/`mkdir` write the LFN entries, a generated short alias and the checksum. The alias follows the MS convention: uppercase the ASCII subset, strip the characters `" * / : < > ? \ |` (plus the separator characters), split at the last dot, keep up to 6 base characters + `~N` and up to 3 extension characters, and increment `N` to avoid a collision in the directory. Non-ASCII UTF-8 characters are dropped from the alias. A name that already fits 8.3 is written as today (short entry only, no LFN entries).

4. **Case sensitivity.** Long-name matching is case-sensitive (byte-wise UTF-8). The short entry stores the uppercased alias and is matched byte-wise as today; no case folding is applied anywhere.

5. **Delete.** `rm`/`rmdir` free the LFN entries preceding the short entry (tag them `0xE5`) together with the short entry, so a deleted long name leaves no dangling LFN entries.

6. **Allocation.** For a name needing N LFN entries, `fat32_find_free_dir_entry` locates N+1 contiguous free entries (N LFN + 1 short) instead of a single slot.

7. **Fixtures and tests.** `tools/fat32_format.py` seeds a long-named fixture (and a non-ASCII UTF-8 fixture) so the read path is verified against a reference implementation; the boot smoke test adds a `fat32_lfn` check that lists, reads, creates, overwrites, appends, deletes and `rmdir`s long names at runtime. The root image and both golden hashes regenerate.

## 3. Consequences

Positive:

- A FAT32 volume with long names (created by Windows or any other formatter) now lists, reads, writes and deletes them correctly, and the kernel can create long-named files itself.
- UTF-8 in the kernel plus UTF-16LE on disk is the standard interchange, so non-ASCII names round-trip.
- FR-18 records the capability and its acceptance.

Negative and accepted trade-offs:

- The alias generator is a simplified MS-style algorithm: non-ASCII characters are dropped from the alias, and the produced alias may differ from Windows' exact tilde-hash. The result is still a legal 8.3 name, so the volume stays spec-conformant.
- Case-sensitive matching means a lowercase-typed name does not match an uppercase-stored short alias; this is the chosen model and matches the existing 8.3 behavior.
- The write path is not crash-atomic (no journal), consistent with the existing create/overwrite/append/delete paths.
- The root image and its golden hash change because long-named fixtures are seeded.
- A name is bounded by the shell input buffer (`g_cmd`, 128 bytes); longer names are rejected at the shell.

Obligations created by this decision:

- Add `FR-18` (recorded as `Not started` in [`../requirements.md`](../requirements.md) and [`../traceability.md`](../traceability.md) during planning) and move it to `Implemented` when the batch lands.
- Update [`../high-level-design.md`](../high-level-design.md) section 1/6 (FAT32 LFN and UTF-8 <-> UTF-16LE conversion duties), [`../glossary.md`](../glossary.md) (add `LFN`, `UTF-16LE`, `short alias`), [`../testing.md`](../testing.md) section 3 (check count), [`../plan/roadmap.md`](../plan/roadmap.md) (P11), [`../development-status.md`](../development-status.md) and [`../../tracking/development-log.md`](../../tracking/development-log.md).
- Regenerate `tools/golden-images.sha256` (both images) and the derived `.ai` indexes / `context-map.md`; keep INV-05 (no new runtime or script dependency).

## 4. Alternatives considered

| Alternative | Why it was rejected |
| --- | --- |
| ASCII-only LFN (no UTF-8/UTF-16 conversion) | The owner chose UTF-8 names with filesystem UTF-8 support; ASCII-only would not round-trip non-ASCII names. |
| Read-only LFN (no write path, no alias) | The VFAT format requires a short alias for every entry, and the owner chose to add alias generation, so the write path is in scope. |
| Case-insensitive matching | The owner chose case-sensitive matching, consistent with the existing byte-wise 8.3 comparison. |
| Windows-exact tilde-hash alias | Unnecessary complexity for a small driver; a legal simplified alias satisfies the format and keeps the kernel small. |
| Implement the `|` pipeline first | Orthogonal surface (needs a stdin-consumer model the shell does not yet have); LFN is the last deferred FAT32 surface and reuses the existing directory-entry read/write primitives. |

## 5. Review triggers

- Revisit when case-insensitive matching is wanted, when the exact Windows alias is required for byte-level interop, when names longer than the shell buffer are required, or when non-ASCII short-alias rules must match a specific OEM codepage.
