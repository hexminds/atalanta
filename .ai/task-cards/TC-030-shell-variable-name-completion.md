---
card_id: TC-030
title: Shell variable-name Tab completion
level: L2
status: Done
owner: funnyddq
created: 2026-12-23
related_adr: [ADR-0030]
related_inv: [INV-02, INV-05, INV-08]
---

# TC-030 Shell variable-name Tab completion

## Goal

Extend shell Tab completion so that, when the current name component begins with `$`, pressing Tab completes a variable name. A single match completes in place with no trailing `/`; multiple matches extend the longest common prefix, or list the candidates and redraw the prompt when nothing more can be added. Candidates are drawn from the same sources the shell resolves (`$PWD` via `g_cwd_path`, `$env:OS`/`$env:ARCH`/`$env:SHELL` via `env_lookup`, and the ≤16 `$name` user variables in `g_var_name`), so completion and expansion cannot drift.

## Basis

- Decision: [`docs/adr/0030-shell-variable-name-completion.md`](../../docs/adr/0030-shell-variable-name-completion.md) (`Proposed`, L2 — must be `Accepted` before code).
- Requirements: `FR-27` in [`docs/requirements.md`](../../docs/requirements.md); acceptance row in [`docs/traceability.md`](../../docs/traceability.md).
- Invariants: INV-08 (the floppy golden hash moves with the kernel bytes; the root image and its hash are unchanged), INV-05 (Python 3 standard library only), INV-02 (the golden hash is regenerated, never hand-edited).

## Change Level and Rationale

L2. This is a new user-visible console behavior (variable-name completion). ADR-0030 must be `Accepted` and this card `Confirmed` before code.

## Design Proposal (mandatory before coding)

1. **Change points and files**:
   - `kernel/kernel.mtm`: a `$`-trigger branch in `shell_tab_complete`; a new `shell_var_collect` that fills the existing completion tables with the built-in and user variable names.
   - `tools/build_os.py`: extend Boot 17 `shell_tab_complete` with variable-name cases.
   - `tools/golden-images.sha256`: regenerate the floppy hash; root hash unchanged.
   - `docs/adr/0030-shell-variable-name-completion.md` (new), `docs/adr/README.md` (index row).
   - `docs/requirements.md` (FR-27), `docs/traceability.md`, `docs/high-level-design.md` section 28, `docs/testing.md`, `docs/getting-started.md`, `docs/glossary.md`, `docs/plan/roadmap.md` (P19), `docs/development-status.md`, `docs/development-log.md`, `docs/context-map.md` (regenerated).
   - `.ai/task-cards/TC-030-*.md`, `.ai/task-cards/INDEX.md` (regenerated), `.ai/sessions/SESSION-*.md`, `.ai/sessions/INDEX.md` (regenerated).

2. **Approach**: `shell_tab_complete` already computes `name_start` (just after the last space, advanced past the final `/` when present) and `name_n` (the token length). A new check runs first: when `name_n >= 1` and the byte at `name_start` is `$` (36), it calls `shell_var_collect(prefix, name_n)` and returns, skipping the command-position and directory/file branches; otherwise those branches are unchanged. `shell_var_collect` appends `$PWD`, `$env:OS`, `$env:ARCH`, `$env:SHELL` (the read-only built-ins the shell resolves) and `$<name>` for each of the ≤16 user variables in `g_var_name` to the existing `g_comp_names` 128-byte stride, sets `g_comp_len` and `g_comp_is_dir = 0`, increments `g_comp_count` and stops at 32. Candidates are stored with the leading `$`; matching is case-sensitive byte-wise, identical to `var_find`/`env_lookup`/`shell_expand`. The single-match / common-prefix / candidate-list code is shared with file and command completion unchanged; variables gain no trailing slash.

3. **Compatibility and impact**: existing boot checks keep passing; the floppy golden hash moves with the kernel bytes (INV-08), the root hash is unchanged. Variable completion is a pure read of kernel tables; it never writes the directory, allocates clusters, changes the current directory, mutates the variable table, or exceeds the 32-entry table or the 120-byte command buffer. The candidate set is at most 4 built-ins + 16 user variables = 20, so it cannot reach the 32-entry cap on its own.

4. **Rejected alternatives and why**: reusing the directory walk, a generic pluggable completion dictionary, case-insensitive variable matching, completing values rather than names, and leaving the limitation documented — all rejected in ADR-0030 section 4.

5. **Verification method**: extend the Boot 17 `shell_tab_complete` check. After `cd /`, assign `$color = "red"` and `$count = "7"` (silent). Then `echo $P<Tab>` completes to `echo $PWD` (single match; Enter prints the current path), `echo $env:O<Tab>` completes to `echo $env:OS` (single match; Enter prints `Matum x64 OS`), `echo $colo<Tab>` completes to `echo $color` (single match among user variables; Enter prints `red`), and `echo $c<Tab><Tab>` first extends `$c` to `$co` then lists the two candidates `$color` and `$count`. `halt` ends the round.

## Files Allowed to Change (whitelist)

- `kernel/kernel.mtm`
- `tools/build_os.py`, `tools/golden-images.sha256` (regenerated floppy hash)
- `docs/adr/0030-shell-variable-name-completion.md` (new), `docs/adr/README.md`
- `docs/requirements.md`, `docs/traceability.md`, `docs/high-level-design.md`, `docs/testing.md`, `docs/getting-started.md`, `docs/glossary.md`, `docs/plan/roadmap.md`, `docs/development-status.md`, `docs/development-log.md`, `docs/context-map.md` (regenerated)
- `.ai/task-cards/TC-030-*.md`, `.ai/task-cards/INDEX.md` (regenerated), `.ai/sessions/SESSION-*.md`, `.ai/sessions/INDEX.md` (regenerated)

## Explicitly Forbidden

- Changing the prompt, the command set, dispatch or messages
- Case-insensitive matching (out of scope; ADR-0030)
- Completing variable values (`$name` → its value) rather than the name
- Writing the directory, allocating clusters, changing the current directory, or mutating the variable table during completion
- Exceeding the 32-entry completion table or the 120-byte command buffer
- Adding third-party runtime or script dependencies (INV-05)
- Hand-editing generated artifacts (INV-02)
- Writing implementation code before ADR-0030 is `Accepted` and this card is `Confirmed`

## Test Plan

- Modified test: `tools/build_os.py` boot check `shell_tab_complete` (extended with the variable cases above). Existing command-name and directory/file cases unchanged and still green.
- Red-phase command and expected failure: run the extended check against the current kernel -> Tab on `$P`/`$env:O`/`$colo`/`$c` triggers directory/file completion (no matching file in the cwd), so the `echo $PWD`/`echo $env:OS`/`echo $color` markers are absent and the check fails.
- Failure paths: a `$`-prefixed token matching no variable leaves the line unchanged; a `$`-prefixed token that contains no valid name byte matches nothing; completion refuses to overflow the 120-byte buffer.

## Acceptance

- [x] Red phase observed and recorded
- [x] Green phase observed and recorded
- [x] Verification row from AGENTS.md section 2.2 applied
- [x] Generated artifacts regenerated and checked
- [x] Controlled documents bumped once
- [x] Commit message carries a type prefix and an anchor
- [x] No new compiler warnings

## Documents to Sync

- [x] docs/requirements.md (FR-27), docs/traceability.md
- [x] docs/high-level-design.md section 28, docs/testing.md, docs/getting-started.md, docs/glossary.md, docs/plan/roadmap.md (P19)
- [x] docs/development-status.md, docs/development-log.md, docs/context-map.md (regenerated)
- [x] docs/adr/0030-shell-variable-name-completion.md (`Accepted`), docs/adr/README.md
- [x] `.ai` card/index/session

## Actual Changes / Deviations (fill in when done)

Implemented as planned, no deviations. `kernel/kernel.mtm` gained `shell_var_collect(prefix, prefix_len)` and the `$`-trigger branch (`name_n >= 1 && g_cmd[name_start] == 36`) at the top of `shell_tab_complete`; candidates are `$PWD`/`$env:OS`/`$env:ARCH`/`$env:SHELL` plus the ≤16 `$name` user variables, case-sensitive with `g_comp_is_dir = 0`. `tools/build_os.py` Boot 17 gained the five variable cases; `tools/golden-images.sha256` floppy hash regenerated (root unchanged). All documents synced; `python tools/build_os.py --check-golden` → 32 passed, 0 failed.
