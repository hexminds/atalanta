---
title: Shell Tab completion of directory and file names
adr_id: ADR-0027
version: 0.2
status: Accepted
owner: funnyddq
last_reviewed: 2027-01-01
deciders: funnyddq
date: 2026-12-22
category: adr
source_of_truth: false
---

# ADR-0027 Shell Tab completion of directory and file names

## 1. Context

The shell line editor (`shell_loop`) today reads one byte at a time and handles Enter, Backspace and printable ASCII. The PS/2 `scancode_to_ascii` maps Backspace (0x0E) and Space (0x39) specially, but the Tab scancode 0x0F is not handled and produces a zero byte, so it is silently dropped. Users therefore have to type every directory and file name in full — including VFAT long names such as `LongFileName.TXT` and dynamically created `foobar1.txt` — which is error-prone and slow.

The FAT32 driver already has everything completion needs: a `vfs_list`-style directory walk that accumulates LFN `0x0F` entries, verifies their checksum, decodes UTF-16LE to UTF-8, and falls back to the 8.3 short name, plus `vfs_resolve_path` for resolving a directory prefix and a kernel-global current directory `g_cwd_cluster`.

## 2. Decision

1. **Tab key mapping.** `scancode_to_ascii` returns ASCII 9 for scancode 0x0F. The line editor in `shell_loop` treats ASCII 9 as a completion request and never inserts a literal tab character.
2. **Completion trigger and scope.** On Tab, `shell_tab_complete` takes the current line and extracts the last whitespace-delimited token, then splits it at the last `/`: the part before the slash is a directory (resolved by `vfs_resolve_path` when a slash is present, otherwise the current directory `g_cwd_cluster`), and the part after it is the name prefix. Only directory and file names in that directory are completed.
3. **Directory walk.** `shell_complete_collect` walks the directory's cluster chain exactly like `vfs_list`: it accumulates LFN `0x0F` entries and, when the checksum of the following short entry matches, decodes the assembled UTF-16LE name to UTF-8; otherwise it extracts the 8.3 name (via `fat32_short_name_copy`, which strips padding and inserts the dot before the extension). Volume labels (`attr & 0x08`) and the `.`/`..` entries are skipped. An entry is collected when its display name starts with the prefix.
4. **Fixed completion tables.** Matches are stored in three fixed global tables: `g_comp_names` (4096 bytes, flat with a 128-byte stride), `g_comp_len[32]` and `g_comp_is_dir[32]`, with `g_comp_count` up to a hard cap of 32 entries. The cap keeps the tables bounded and the walk stops early once it is reached.
5. **Completion behavior.** A single match is completed in place — the remaining bytes are appended to the line and echoed, and a directory match additionally gets a trailing `/`. Multiple matches first extend the longest common prefix of all candidates; when no further common prefix exists, the candidates are listed one per line (directories with a trailing `/`) and the prompt plus the unmodified line are redrawn. No candidate leaves the line unchanged.
6. **Limits and invariants.** Completion respects the existing 120-byte command-buffer guard and refuses to append past it. It is a pure read of the directory; it never writes the directory, allocates clusters or changes the current directory.

## 3. Consequences

Positive:

- Users can complete both short 8.3 names and VFAT long names, and directories complete with a trailing slash, reducing typing and name-memory errors.
- The implementation reuses the existing LFN and 8.3 walk, so completion agrees with what `ls`/`cat`/`cd` accept — including dynamically created long-named files.

Negative and accepted trade-offs:

- The kernel binary grows (four completion tables, `shell_complete_collect`, `shell_tab_complete`, `shell_prompt`, `fat32_short_name_copy`), so the floppy golden hash moves (INV-08); the root image and its hash are unchanged.
- Completion is a fixed 32-entry, 128-byte-stride table with a 120-byte command buffer; these are the same hard limits as the rest of the shell and are documented, not user-tunable.
- Completion is case-sensitive byte-wise, matching the existing long-name matching (FR-18); there is no case-insensitive matching or cycling through candidates.

Obligations created by this decision:

- Add FR-25 in `../requirements.md` and its acceptance row in `../traceability.md`; update `../high-level-design.md` (new section 26), `../testing.md`, `../getting-started.md`, `../glossary.md`, `../plan/roadmap.md` P18, `../development-status.md` and `../../tracking/development-log.md`; regenerate `../context-map.md`.
- Register this ADR in `README.md`; regenerate `tools/golden-images.sha256` (floppy only).

## 4. Alternatives considered

| Alternative | Why it was rejected |
| --- | --- |
| Insert a literal tab character on 0x0F | Rejected: the shell is line-oriented and has no use for a tab character; completing is the expected and more useful behavior. |
| A line-editor library (readline/linenoise-style) | Rejected: this kernel links nothing external (INV-05) and the shell is deliberately minimal; a small self-contained completion routine is enough. |
| Completion of commands and variables too | Rejected for this phase: only directory and file names are requested; command and `$var` completion can be added later without changing this decision. |
| Unbounded dynamic match storage | Rejected: a fixed 32-entry, flat 4096-byte table keeps the kernel bounded and allocation-free, matching the shell's other fixed buffers. |
| Case-insensitive matching | Rejected: long-name matching is case-sensitive byte-wise today (FR-18); introducing case-folding would diverge from `cat`/`cd` resolution. |

## 5. Review triggers

- Revisit when the command buffer or completion tables become limiting (more than 32 candidates, longer names, or a larger line), when command or variable completion is wanted, or when the shell moves to a user-mode process with a full line editor.