---
card_id: TC-029
title: Shell command-name Tab completion
level: L2
status: Done
owner: funnyddq
created: 2026-12-22
related_adr: [ADR-0029]
related_inv: [INV-02, INV-05, INV-08]
---

# TC-029 Shell command-name Tab completion

## Goal

Extend shell Tab completion so that, at the start of a line, pressing Tab completes a built-in command name. A single match completes in place with no trailing slash; multiple matches extend the longest common prefix, or list the candidates and redraw the prompt when nothing more can be added. The command list is a single shared source that `help` also prints, so the documented list and completion cannot drift.

## Basis

- Decision: [`docs/adr/0029-shell-command-name-completion.md`](../../docs/adr/0029-shell-command-name-completion.md) (`Proposed`, L2 — must be `Accepted` before code).
- Requirements: `FR-26` in [`docs/requirements.md`](../../docs/requirements.md); acceptance row in [`docs/traceability.md`](../../docs/traceability.md).
- Invariants: INV-08 (the floppy golden hash moves with the kernel bytes; the root image and its hash are unchanged), INV-05 (Python 3 standard library only), INV-02 (the golden hash is regenerated, never hand-edited).

## Change Level and Rationale

L2. This is a new user-visible console behavior (command-name completion). ADR-0029 must be `Accepted` and this card `Confirmed` before code.

## Design Proposal (mandatory before coding)

1. **Change points and files**:
   - `kernel/kernel.mtm`: a command-position branch in `shell_tab_complete`; a new `shell_command_names` accessor returning the single space-separated command-name string; a new `shell_command_collect`; `help` prints the shared string.
   - `tools/build_os.py`: extend Boot 17 `shell_tab_complete` with command-name cases.
   - `tools/golden-images.sha256`: regenerate the floppy hash; root hash unchanged.
   - `docs/adr/0029-shell-command-name-completion.md` (new), `docs/adr/README.md` (index row).
   - `docs/requirements.md` (FR-26), `docs/traceability.md`, `docs/high-level-design.md` section 27, `docs/testing.md`, `docs/getting-started.md`, `docs/glossary.md`, `docs/plan/roadmap.md` (P18), `docs/development-status.md`, `docs/development-log.md`, `docs/context-map.md` (regenerated).
   - `.ai/task-cards/TC-029-*.md`, `.ai/task-cards/INDEX.md` (regenerated), `.ai/sessions/SESSION-*.md`, `.ai/sessions/INDEX.md` (regenerated).

2. **Approach**: `shell_tab_complete` already computes `ws` (position after the last space) and `last_slash` (last `/` in the token). When `ws == 0` and `last_slash < 0`, the token is a command name, so it calls `shell_command_collect(prefix, name_n)` and returns, skipping directory resolution; otherwise the existing directory/file path is unchanged. `shell_command_collect` walks the single space-separated string returned by `shell_command_names()` (`help clear echo emit mem info halt reboot ud pf santest pmmtest vmmtest ls cat rm mkdir cd rmdir dbg wc head tail pwd spawn ps kill exit`), treats spaces as separators, and for each name whose length is at least `prefix_len` and whose bytes equal the prefix, appends it to the existing `g_comp_names` 128-byte stride, sets `g_comp_len` and `g_comp_is_dir = 0`, increments `g_comp_count` and stops at 32. `help` prints `"Commands: "` + `shell_command_names()` + `"\n"`, so help and completion share one source. The single-match / common-prefix / candidate-list code is shared with file completion unchanged; commands gain no trailing slash. `shell_exec_body` stays the dispatch authority and is otherwise unchanged.

3. **Compatibility and impact**: existing boot checks keep passing; the floppy golden hash moves with the kernel bytes (INV-08), the root hash is unchanged. Command completion is a pure read of a static kernel string; it never writes the directory, allocates clusters, changes the current directory, or exceeds the 32-entry table or the 120-byte command buffer.

4. **Rejected alternatives and why**: completing commands as synthetic directory entries, a generic pluggable dictionary framework, case-insensitive command matching, and bundling variable-name (`$name`) completion into this change — all rejected in ADR-0029 section 4.

5. **Verification method**: extend the Boot 17 `shell_tab_complete` check. `hel<Tab>` completes to `help` and runs it (serial shows `Commands: help clear echo`); `in<Tab>` completes to `info` and runs it (serial shows `Matum x64 OS | Long Mode`); `s<Tab>` lists `santest` and `spawn` (multi-match), and Enter on the uncompleted `s` yields `Unknown command: s`. `halt` ends the round.

## Files Allowed to Change (whitelist)

- `kernel/kernel.mtm`
- `tools/build_os.py`, `tools/golden-images.sha256` (regenerated floppy hash)
- `docs/adr/0029-shell-command-name-completion.md` (new), `docs/adr/README.md`
- `docs/requirements.md`, `docs/traceability.md`, `docs/high-level-design.md`, `docs/testing.md`, `docs/getting-started.md`, `docs/glossary.md`, `docs/plan/roadmap.md`, `docs/development-status.md`, `docs/development-log.md`, `docs/context-map.md` (regenerated)
- `.ai/task-cards/TC-029-*.md`, `.ai/task-cards/INDEX.md` (regenerated), `.ai/sessions/SESSION-*.md`, `.ai/sessions/INDEX.md` (regenerated)

## Explicitly Forbidden

- Changing the prompt, the command set, dispatch or messages, except `help` now printing its list from the shared string
- Completing shell variables (`$name`) or case-insensitive matching (out of scope; ADR-0029)
- Writing the directory, allocating clusters, or changing the current directory during completion
- Exceeding the 32-entry completion table or the 120-byte command buffer
- Adding third-party runtime or script dependencies (INV-05)
- Hand-editing generated artifacts (INV-02)
- Writing implementation code before ADR-0029 is `Accepted` and this card is `Confirmed`

## Test Plan

- Modified test: `tools/build_os.py` boot check `shell_tab_complete` (extended with the command cases above). Existing checks unchanged and still green.
- Red-phase command and expected failure: run the extended check against the current kernel -> Tab on `hel`/`in`/`s` triggers directory completion (no matching file in the cwd), so the `Commands: help clear` marker is absent and the check fails.
- Failure paths: a prefix matching no command leaves the line unchanged; a token containing `/` or appearing after a space still uses directory/file completion; completion refuses to overflow the 120-byte buffer.

## Acceptance

- [x] Red phase observed and recorded
- [x] Green phase observed and recorded
- [x] Verification row from AGENTS.md section 2.2 applied
- [x] Generated artifacts regenerated and checked
- [x] Controlled documents bumped once
- [x] Commit message carries a type prefix and an anchor
- [x] No new compiler warnings

## Documents to Sync

- [x] docs/requirements.md (FR-26), docs/traceability.md
- [x] docs/high-level-design.md section 27, docs/testing.md, docs/getting-started.md, docs/glossary.md, docs/plan/roadmap.md (P18)
- [x] docs/development-status.md, docs/development-log.md, docs/context-map.md (regenerated)
- [x] docs/adr/0029-shell-command-name-completion.md (`Accepted`), docs/adr/README.md
- [x] `.ai` card/index/session

## Actual Changes / Deviations (fill in when done)

Implemented as planned, no deviations. `kernel/kernel.mtm` gained `shell_command_names()` and `shell_command_collect()`; `shell_tab_complete` gained the command-position branch (`ws == 0 && last_slash < 0`); `help` prints the shared command-name string. `tools/build_os.py` Boot 17 gained the command-name cases; `tools/golden-images.sha256` floppy hash regenerated (root unchanged). All documents synced; checks green.
