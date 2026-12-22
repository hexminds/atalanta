---
card_id: TC-027
title: Shell Tab completion of directory and file names
level: L2
status: Done
owner: funnyddq
created: 2026-12-22
related_adr: [ADR-0027]
related_inv: [INV-02, INV-05, INV-08]
---

# TC-027 Shell Tab completion of directory and file names

## Goal

Add Tab-key auto-completion to the shell line editor: pressing Tab completes the directory/file-name prefix at the end of the current line. A single match completes in place (with a trailing `/` for a directory); multiple matches extend the longest common prefix, or list the candidates and redraw the prompt when nothing more can be added. Both 8.3 short names and VFAT long names (including dynamically created ones) must be completed.

## Basis

- Decision: [`docs/adr/0027-shell-tab-completion.md`](../../docs/adr/0027-shell-tab-completion.md) (`Accepted`, L2).
- Requirements: `FR-25` in [`docs/requirements.md`](../../docs/requirements.md); acceptance row in [`docs/traceability.md`](../../docs/traceability.md).
- Invariants: INV-08 (the floppy golden hash moves with the kernel bytes; the root image and its hash are unchanged), INV-05 (Python 3 standard library only), INV-02 (the golden hash is regenerated, never hand-edited).

## Change Level and Rationale

L2. This is a new user-visible console behavior (the Tab key and a completion algorithm). ADR-0027 must be `Accepted` and this card `Confirmed` before code.

## Design Proposal (mandatory before coding)

1. **Change points and files**:
   - `kernel/kernel.mtm`: map scancode 0x0F to ASCII 9 in `scancode_to_ascii`; new globals `g_comp_names[4096]` / `g_comp_len[32]` / `g_comp_is_dir[32]` / `g_comp_count`; new `fat32_short_name_copy`, `shell_complete_collect`, `shell_prompt` and `shell_tab_complete`; a Tab branch in `shell_loop`.
   - `tools/build_os.py`: new Boot 17 `shell_tab_complete` check.
   - `tools/golden-images.sha256`: regenerate the floppy hash; root hash unchanged.
   - `docs/adr/0027-shell-tab-completion.md` (new), `docs/adr/README.md` (index row).
   - `docs/requirements.md` (FR-25), `docs/traceability.md`, `docs/high-level-design.md` section 26, `docs/testing.md`, `docs/getting-started.md`, `docs/glossary.md`, `docs/plan/roadmap.md` (P18), `docs/development-status.md`, `docs/development-log.md`, `docs/context-map.md` (regenerated).
   - `.ai/task-cards/TC-027-*.md`, `.ai/task-cards/INDEX.md` (regenerated), `.ai/sessions/SESSION-*.md`, `.ai/sessions/INDEX.md` (regenerated).

2. **Approach**: `scancode_to_ascii` returns ASCII 9 for scancode 0x0F; `shell_loop` treats ASCII 9 as a completion request. `shell_tab_complete` extracts the last whitespace-delimited token, splits it at the last `/` into a directory part (resolved by `vfs_resolve_path` or `g_cwd_cluster`) and a name prefix, then calls `shell_complete_collect`, which walks the directory cluster chain exactly like `vfs_list` (LFN accumulate + checksum + UTF-16LE-to-UTF-8 decode, else 8.3 via `fat32_short_name_copy`), skipping volume labels and `.`/`..`, and collects up to 32 prefix matches into the fixed tables. A single match appends the remaining bytes (plus `/` for a directory); multiple matches extend the common prefix or list candidates and redraw the prompt.

3. **Compatibility and impact**: existing boot checks keep passing; the floppy golden hash moves with the kernel bytes (INV-08), the root hash is unchanged. Completion is a pure read of the directory; it never writes the directory or changes the current directory.

4. **Rejected alternatives and why**: a literal tab character, a line-editor library, command/variable completion, unbounded match storage, and case-insensitive matching — all rejected in ADR-0027 section 4.

5. **Verification method**: new Boot 17 `shell_tab_complete` check. `cat /HEL<Tab>` completes to `cat /HELLO.TXT` (single file match) and prints its content; `cd /ho<Tab>` completes to `cd /home/` (single directory match, trailing slash) and lands at `root@hermes: /home #`; after creating `aa1.txt`/`aa2.txt`, `ls /aa<Tab><Tab>` lists both candidates; after creating `foobar1.txt`/`foobar2.txt`, `ls /foo<Tab>` completes the common prefix to `ls /foobar`. `halt` ends the round.

## Files Allowed to Change (whitelist)

- `kernel/kernel.mtm`
- `tools/build_os.py`, `tools/golden-images.sha256` (regenerated floppy hash)
- `docs/adr/0027-shell-tab-completion.md` (new), `docs/adr/README.md`
- `docs/requirements.md`, `docs/traceability.md`, `docs/high-level-design.md`, `docs/testing.md`, `docs/getting-started.md`, `docs/glossary.md`, `docs/plan/roadmap.md`, `docs/development-status.md`, `docs/development-log.md`, `docs/context-map.md` (regenerated)
- `.ai/task-cards/TC-027-*.md`, `.ai/task-cards/INDEX.md` (regenerated), `.ai/sessions/SESSION-*.md`, `.ai/sessions/INDEX.md` (regenerated)

## Explicitly Forbidden

- Changing the prompt, the existing command set/messages, or the keyboard IRQ1 path beyond the 0x0F mapping
- Completing commands or shell variables (out of scope; ADR-0027 section 4)
- Writing the directory, allocating clusters, or changing the current directory during completion
- Exceeding the 32-entry completion table or the 120-byte command buffer
- Adding third-party runtime or script dependencies (INV-05)
- Hand-editing generated artifacts (INV-02)
- Writing implementation code before ADR-0027 is `Accepted` and this card is `Confirmed`

## Test Plan

- New test: `tools/build_os.py` boot check `shell_tab_complete` (sequence above). Existing 30 checks unchanged and still green.
- Red-phase command and expected failure: run the new check against the current kernel -> Tab (0x0F) produces no completion, so the `cat /HELLO.TXT` marker is absent and the check fails.
- Failure paths: a prefix with no match leaves the line unchanged; completion refuses to overflow the 120-byte buffer; a path whose directory prefix cannot be resolved is a no-op.

## Acceptance

- [x] Red phase observed and recorded
- [x] Green phase observed and recorded
- [x] Verification row from AGENTS.md section 2.2 applied
- [x] Generated artifacts regenerated and checked
- [x] Controlled documents bumped once
- [x] Commit message carries a type prefix and an anchor
- [x] No new compiler warnings

## Documents to Sync

- [x] docs/requirements.md (FR-25), docs/traceability.md
- [x] docs/high-level-design.md section 26, docs/testing.md, docs/getting-started.md, docs/glossary.md, docs/plan/roadmap.md (P18)
- [x] docs/development-status.md, docs/development-log.md, docs/context-map.md (regenerated)
- [x] docs/adr/0027-shell-tab-completion.md (`Accepted`), docs/adr/README.md
- [x] `.ai` card/index/session

## Actual Changes / Deviations (fill in when done)

- `kernel/kernel.mtm`: `scancode_to_ascii` maps scancode 0x0F to ASCII 9 (`// Tab (shell completion)`); `shell_loop` dispatches ASCII 9 to `shell_tab_complete`; new globals `g_comp_names[4096]` (32 x 128-byte flat stride) + `g_comp_len[32]` + `g_comp_is_dir[32]` + `g_comp_count`; new `fat32_short_name_copy` (8.3 padding strip + dot insertion), `shell_complete_collect` (a `vfs_list`-shaped LFN/8.3 walk with prefix matching and a 32-entry cap), `shell_prompt` (`root@hermes: <cwd> # `) and `shell_tab_complete` (token split at the last `/`, `vfs_resolve_path` for the directory, single-match complete + directory slash, common-prefix extension, else list candidates and redraw).
- `tools/build_os.py`: new Boot 17 `shell_tab_complete` check (`cat /HEL<Tab>`, `cd /ho<Tab>`, `ls /aa<Tab><Tab>`, `ls /foo<Tab>`, plus `aa1.txt`/`aa2.txt`/`foobar1.txt`/`foobar2.txt` fixtures).
- `tools/golden-images.sha256`: floppy hash regenerated (`9260dcd7...` -> `1f5af978...`); root hash unchanged.
- Also fixed three cross-sector FAT32 directory-entry defects exposed by the new check (recorded as BUG-006): `fat32_find_free_dir_entry` reset its consecutive-free counter at every sector boundary (leaving a mid-directory `0x00` terminator), and `lfn_write_entries` / `fat32_create_new` computed wrong per-entry LBA/offset for entries that straddle a sector.
- Documents synced: ADR-0027 (0.1, `Accepted`), requirements FR-25 `Implemented`, traceability FR-25 `Implemented` + gaps note, ADR index, HLD section 26, testing, getting-started, glossary, roadmap P18 `done`, development-status, development-log, and this card; `.ai` indexes and `docs/context-map.md` regenerated; BUG-006 recorded.