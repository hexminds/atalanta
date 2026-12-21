# Bug Ledger

> **Append-only**: entries are added, never rewritten. Register a defect as soon as its root cause is confirmed (or clearly marked "undetermined") instead of batching them.

## Recording rules

1. **When**: any defect found during development — reported, self-found, or exposed by a gate — is recorded after the root cause is confirmed or explicitly marked unknown.
2. **Format**: one `## BUG-NNN` per entry with all six fields.
3. **Environment issues** (toolchain, build, injected variables) are recorded too, marked `Category: environment`.
4. **Handoffs** cite only `BUG-NNN` plus one sentence; details stay here.
5. **Forbidden**: deleting or rewriting an entry; leaving a defect as an unrecorded to-do.
6. **Timestamps** use ISO 8601 with seconds and offset.
7. **Numbering** increases by discovery time; numbers are never reused.

Fields:

```
Symptom / Trigger / Root cause / Fix / Verification / Lesson
```

## Known limitations (not bugs)

- NFR-04 cross-host byte-identity is deferred: the Windows host CI build and byte-compare are done (TC-003 / ADR-0003); Linux/macOS hosts wait on the Matum `x64-freestanding` port ([`docs/traceability.md`](../docs/traceability.md) NFR-04).
- A source-format gate for Matum/Tatum is not yet wired up; the former C11 `format.py` was removed with the scaffold. This is deferred, not a product defect.

---

## BUG-001

- **Symptom**: Bochs `>>PANIC<< image locked: root.img` on the second boot round of the FAT32 smoke test.
- **Trigger**: running multiple Bochs boot rounds against the same `root.img` path.
- **Root cause**: Bochs opens its disk images with an exclusive lock; the first round still held it when the second round tried to open the same file.
- **Fix**: `tools/build_os.py` copies a per-boot `root.img` into each round's working directory before launching Bochs.
- **Verification**: two consecutive boot rounds both pass; the `image locked` panic is gone.
- **Lesson**: Bochs disk images are opened exclusively; never share one image path across concurrent or back-to-back runs.

## BUG-002

- **Symptom**: Floppy boot crash `prefetch: EIP [00010000] > CS.limit [0000ffff]`.
- **Trigger**: the rewritten `boot/mbr.ttm` calling BIOS `int 0x13 AH=0x02` (CHS read).
- **Root cause**: BIOS `int 0x13 AH=0x02` reads the destination from `ES:BX`, not `ES:DI`; the buffer pointer had been placed in `DI`.
- **Fix**: add `mov bx, di` before the read call so the destination is in the register the BIOS expects.
- **Verification**: the floppy boots, the loader runs and the kernel reaches the FAT32 mount banner.
- **Lesson**: `int 0x13 AH=0x02` reads to `ES:BX`; a `DI`-based buffer must be copied to `BX` first.

## BUG-003

- **Symptom**: a lower-case directory created with `mkdir` (e.g. `mkdir /hello`) was created without its long file name — only the generated 8.3 alias appeared in `ls`.
- **Trigger**: `fat32_mkdir` on a name that needs an LFN entry, when the parent directory already contains long-named entries (e.g. the seeded `LongFileName.TXT` in `/`).
- **Root cause**: `fat32_mkdir` encoded the name to UTF-16 (`g_lfn_units`/`g_lfn_utf16`) *before* `lfn_generate_alias` and the parent-directory scan ran; those scans decode any pre-existing LFN entries and reset `g_lfn_units`/`g_lfn_utf16`, so the LFN entries were then written with a cleared unit count and the directory kept only its 8.3 alias.
- **Fix**: rebuild the LFN units after the alias/lookup scans (`g_lfn_units = 0; lfn_utf8_to_utf16()`), matching the order already used by `fat32_write_file`.
- **Verification**: a new boot check creates `mkdir /hello`, enters it and lists it back by its long name (`fat32_subdir` regression), and the floppy golden hash is refreshed (root image unchanged).
- **Lesson**: any scan that mutates the global LFN state (`g_lfn_units`/`g_lfn_utf16`) must be followed by rebuilding that state before LFN entries are written.
