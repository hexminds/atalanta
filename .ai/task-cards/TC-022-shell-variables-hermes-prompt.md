---
card_id: TC-022
title: Shell variables, environment variables, pwd/exit, and the Hermes PowerShell-style prompt
level: L2
status: Done
owner: funnyddq
created: 2026-12-21
related_adr: [ADR-0022]
related_inv: [INV-02, INV-05, INV-08]
---

# TC-022 Shell variables, environment variables, `pwd`/`exit`, and the Hermes PowerShell-style prompt

## Goal

The shell is named Hermes and shows a PowerShell-style prompt that carries the working directory: `Hermes /> ` at root and `Hermes /SUB> ` after `cd /SUB`. `pwd` prints the current path (`/` at root, `/SUB` after `cd /SUB`), and `exit` prints `System halted.` and halts (like `halt`). Shell variables: `$x = hello` is silent, `echo $x` prints `hello`, `$PWD` expands to the current path (so `echo $PWD` prints `/SUB` after `cd /SUB`), `$PWD = x` prints `set: read-only`, `echo $nope` prints `var: not found` and runs nothing, and a 17th distinct variable prints `var: table full`. Environment variables: `echo $env:OS` prints `Matum x64 OS`, `echo $env:ARCH` prints `x64`, `echo $env:SHELL` prints `Hermes`, `$env:OS = x` prints `set: read-only`, and `echo $env:NOPE` prints `var: not found`. The static `matum> ` prompt is retired (FR-02's boot marker becomes `Hermes /> `); the OS boot banner and `info` stay `Matum x64 OS`.

## Basis

- Decision: [`docs/adr/0022-shell-variables-hermes-prompt.md`](../../docs/adr/0022-shell-variables-hermes-prompt.md) (`Accepted`, L2)
- Specification clauses: `docs/high-level-design.md` §1/§6 plus a new shell-variables/environment-variables/prompt section; ADR-0016 §4 (the cwd-in-prompt and `pwd` deferral this supersedes)
- Requirement: `FR-23` in [`docs/requirements.md`](../../docs/requirements.md) (`Not started` during planning, then `Implemented`); FR-02's acceptance is amended by ADR-0022
- Upstream plan: [`docs/plan/roadmap.md`](../../docs/plan/roadmap.md) P16 (Hermes shell variables, environment variables and prompt)
- Invariants: INV-02 (generated artifacts named "generator + check script"; only source changes), INV-05 (Python 3 standard library only), INV-08 (the floppy hash moves with the kernel bytes; the root image and its hash are unchanged)

## Change Level and Rationale

L2. The change replaces the boot/console marker (`matum> ` -> `Hermes /> `, amending FR-02's acceptance), adds user-visible shell language (`$name` shell variables, a read-only `$env:` namespace, `pwd`, `exit`) and reverses ADR-0016 §4's deferral of cwd-in-prompt/`pwd`. It does not change the FAT32 on-disk format, the VFS mount contract, the OS banner/`info`, or any existing shell message other than the prompt. ADR-0022 is `Accepted` and this card is `Confirmed`.

## Design Proposal (mandatory before coding)

1. **Change points and files**:
   - `kernel/kernel.mtm`: replace the static `kputs("matum> ")` in `shell_loop` (line 3576) with `kputs("Hermes "); kputs(g_cwd_path); kputs("> ");`. Add globals `g_cwd_path: u8[128]` (init `/`), `g_var_count: i32`, `g_var_name: u8[256]` (16 x 16) and `g_var_value: u8[1024]` (16 x 64). Add `cwd_apply(path, n)` used by `cmd_cd` (after `g_cwd_cluster = clu` succeeds) to maintain `g_cwd_path`. Add `env_lookup(name, n)` returning the static string for `OS` -> `Matum x64 OS`, `ARCH` -> `x64`, `SHELL` -> `Hermes`, or null. Add a `shell_preprocess()` called at the top of `shell_exec()`: if the line is a `$name = value` assignment, set the variable (printing `set: read-only`/`var: table full` as needed) and return handled; otherwise expand every `$env:NAME` (via `env_lookup`) and `$name` token into a new `g_cmd2: u8[128]` buffer then copy back, with `$PWD` -> path, undefined -> `var: not found` + abort, and a lone `$` left literal. Add `pwd` (print `g_cwd_path`) and `exit` (print `System halted.` + `cpu_halt_loop()`, optionally with an ignored numeric argument) to the `shell_exec_body` dispatch, and add `pwd exit` to the `help` line.
   - `tools/build_os.py`: replace every `read_until("matum> ")` marker with the Hermes prompt (root `Hermes /> `; after `cd /SUB` -> `Hermes /SUB> `); add a new `shell_vars` check covering the assignment/echo/`$PWD`/`$env:OS`/`$env:ARCH`/`$env:SHELL`/`pwd`/`set: read-only`/`var: not found`/`var: table full` cases and assert `exit` -> `System halted.` as the final command.
   - `tools/golden-images.sha256`: regenerate the floppy hash only; the root hash is unchanged (no new fixture).
   - `docs/high-level-design.md` §1/§6 + a new section, `docs/testing.md` §3 + the `matum> ` references, `docs/glossary.md` (`Hermes`, `shell variable`, `environment variable`, `prompt`), `docs/getting-started.md` (`matum> ` -> Hermes prompt), `docs/plan/roadmap.md` (P16), `docs/development-status.md`, `docs/development-log.md`, `docs/context-map.md` (regenerated).
   - `docs/requirements.md` (`FR-23` -> `Implemented`; amend FR-02 acceptance), `docs/traceability.md` (`FR-23` -> `Implemented`; amend the FR-02 row), `docs/adr/0022-shell-variables-hermes-prompt.md` (-> `Accepted`), `docs/adr/README.md` (index row status).
   - `.ai/task-cards/TC-022-shell-variables-hermes-prompt.md`, `.ai/task-cards/INDEX.md` (regenerated), `.ai/sessions/SESSION-*.md`, `.ai/sessions/INDEX.md` (regenerated).

2. **Approach**: one preprocessing pass (`shell_preprocess`) before the existing `|`/`>`/`>>` split, so expansion happens first and assignment never reaches dispatch. Shell variables use a fixed parallel-array table (the `g_dbg_bp_*` idiom) with manual indexing; `$PWD` is special-cased and not stored in the table. Environment variables are a fixed, read-only namespace resolved by name (no table): `shell_preprocess` recognizes the `$env:` prefix before a plain `$name`, `env_lookup` compares against the three hardcoded entries and returns a static string, `$env:NAME = value` is rejected with `set: read-only` before any write, and an unknown `$env:` name prints `var: not found`. `cwd_apply` normalizes path components exactly as `vfs_resolve_path` (absolute reset, skip `.`/empty, pop on `..`, append a name), so the string and the resolved cluster agree; `cd` is the only mutator of the working directory.

3. **Compatibility and impact**: the `matum> ` prompt is retired (FR-02's marker and every boot marker string change); the OS banner/`info` and all other shell messages are unchanged; the root image and its hash are unchanged; the floppy hash moves with the kernel bytes. No new runtime or script dependency (INV-05). One new check (`shell_vars`), so the default and `--check-golden` pass counts each increment by one.

4. **Rejected alternatives and why**: copying PowerShell's built-in variables (`$PSVersionTable`, `$?`, `$env:`, `$null`, ...) — rejected by the owner (minimal built-ins only); a full mutable environment (settable `$env:`, `$env:PATH`, inheritance to child processes) — rejected (no process model or home directory); keeping the static `matum> ` prompt and adding only `pwd` — rejected (the owner asked for a PowerShell-style prompt and to name the shell); reconstructing `pwd` by walking FAT32 `..` entries — rejected (extra I/O and reverse lookup, `cd` is the only mutator); POSIX/`%VAR%` syntax — rejected (PowerShell-style `$name`); a full object pipeline now — rejected (too large for one slice). All rejected in ADR-0022 §4.

5. **Verification method**: the new `shell_vars` boot check, whose expected values come from ADR-0022 §2 and FR-23 — the marker messages in the Goal section. The existing checks stay green except the prompt-marker swap; the FR-02 marker becomes `Hermes /> `.

## Files Allowed to Change (whitelist)

- `kernel/kernel.mtm`
- `tools/build_os.py`, `tools/golden-images.sha256` (regenerated floppy hash)
- `docs/adr/0022-shell-variables-hermes-prompt.md` (-> `Accepted`), `docs/adr/README.md`
- `docs/requirements.md`, `docs/traceability.md`, `docs/high-level-design.md`, `docs/testing.md`, `docs/glossary.md`, `docs/getting-started.md`, `docs/plan/roadmap.md`, `docs/development-status.md`, `docs/development-log.md`, `docs/context-map.md` (regenerated)
- `.ai/task-cards/TC-022-shell-variables-hermes-prompt.md`, `.ai/task-cards/INDEX.md` (regenerated), `.ai/sessions/SESSION-*.md`, `.ai/sessions/INDEX.md` (regenerated)

## Explicitly Forbidden

- Copying PowerShell's built-in variables (`$PSVersionTable`, `$?`, `$LASTEXITCODE`, `$null`, ...)
- Adding a mutable environment, `$env:PATH`/`$env:HOME`, or environment inheritance (no process model)
- Changing the OS boot banner or the `info` output (they stay `Matum x64 OS`)
- Changing the FAT32 on-disk format, the VFS mount contract, or any existing shell message other than the prompt
- Any Linux-side freestanding / cross-host work (out of scope for this batch)
- Adding third-party runtime or script dependencies (INV-05)
- Hand-editing generated artifacts (INV-02): only `gen_ai_index.py`, the context-map generator and the golden-images regeneration run the writes
- Writing implementation code before ADR-0022 is `Accepted` and this card is `Confirmed`

## Test Plan

- Tests added/modified: `tools/build_os.py` — add the `shell_vars` check with the assignment/expansion/`$PWD`/`$env:OS`/`$env:ARCH`/`$env:SHELL`/`pwd`/read-only/undefined/table-full cases and the final `exit` halt assertion; replace the `matum> ` markers with the Hermes prompt throughout.
- Red-phase command and expected failure: `python tools/build_os.py` with the `shell_vars` check in place but the kernel unchanged -> the `shell_vars` check fails (the old `matum> ` prompt appears and `pwd`/`exit`/`$x = hello`/`echo $x`/`echo $env:OS` report `Unknown command`) while the existing checks fail on the prompt marker.
- Failure paths: `set: read-only`, `var: not found`, `var: table full`, a lone `$` stays literal, `exit` halts the session.

## Acceptance

- [x] Red phase observed and recorded
- [x] Green phase observed and recorded
- [x] Verification row from AGENTS.md §2.2 applied
- [x] Generated artifacts regenerated and checked
- [x] Controlled documents bumped once
- [x] Commit message carries a type prefix and an anchor
- [x] No new compiler warnings

## Documents to Sync

- [x] docs/requirements.md (`FR-23` -> `Implemented`; FR-02 acceptance amended), docs/traceability.md (`FR-23` -> `Implemented`; FR-02 row amended)
- [x] docs/high-level-design.md (§1/§6 + new section), docs/testing.md §3, docs/glossary.md (`Hermes`, `shell variable`, `environment variable`, `prompt`), docs/getting-started.md (`matum> ` -> Hermes prompt), docs/plan/roadmap.md (P16)
- [x] docs/development-status.md, docs/development-log.md, docs/context-map.md (regenerated)
- [x] docs/adr/0022-shell-variables-hermes-prompt.md (`Accepted`), docs/adr/README.md
- [x] `.ai` card/index/session

## Actual Changes / Deviations

- Implemented as designed: added `g_cmd2: u8[128]` (expansion buffer) and the `g_cwd_path`/`g_var_count`/`g_var_name`/`g_var_value` globals; `fat32_mount` initializes `g_cwd_path` to `/` and `cmd_cd` calls `cwd_apply()` after a successful change; added `shell_is_name_start`/`shell_is_name_byte`/`cwd_apply`/`env_lookup`/`var_find`/`shell_assign`/`shell_expand`/`shell_preprocess`; `shell_exec()` calls `shell_preprocess()` at the top; added `pwd` and `exit` commands and updated `help`; replaced the static `matum> ` prompt with `Hermes ` + `g_cwd_path` + `> `.
- `tools/build_os.py` replaced all seven `matum> ` prompt markers with the path-specific Hermes prompt and gained two checks — `shell_vars` (Boot 13) and `shell_var_table_full` (Boot 14) — because the 17th-variable overflow is a distinct round; the default pass count grows from `26` to `28` and `--check-golden` from `27` to `29`.
- `tools/golden-images.sha256` floppy hash regenerated (root hash unchanged).
- Deviations: none; the two-check split (`shell_vars` + `shell_var_table_full`) supersedes the single `shell_vars` check named in the proposal, with the same acceptance markers.
