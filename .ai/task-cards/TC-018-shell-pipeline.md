---
card_id: TC-018
title: Shell `|` pipeline (single-stage stdout-to-stdin via `cat`)
level: L2
status: Done
owner: funnyddq
created: 2026-12-20
related_adr: [ADR-0018]
related_inv: [INV-02, INV-05, INV-08]
---

# TC-018 Shell `|` pipeline (single-stage stdout-to-stdin via `cat`)

## Goal

The shell gains a single-stage `|` operator that feeds one command's captured stdout to a second command's stdin. `echo hello | cat` prints `hello`; `emit 5000 | cat` prints the `emit` output; `ls / | cat` prints the root listing. A bare `cat` with no path and no pipe still prints `cat: missing path`; a command line that mixes `|` with `>`/`>>` or chains more than one `|` prints `pipeline: unsupported`; an empty left or right side prints `pipeline: missing command`. The `matum> ` prompt and all existing `>`/`>>` messages are unchanged.

## Basis

- Decision: [`docs/adr/0018-shell-pipeline.md`](../../docs/adr/0018-shell-pipeline.md) (Accepted, L2)
- Specification clauses: `docs/high-level-design.md` §1/§6/§20 (shell pipeline duty and the stdin-consumer model); ADR-0008 (capture buffer), ADR-0010/0013/0015/0016 (the `>`/`>>` redirection that reuses the same capture path)
- Requirement: `FR-19` in [`docs/requirements.md`](../../docs/requirements.md) (`Not started` during planning, then `Implemented`)
- Upstream plan: [`docs/plan/roadmap.md`](../../docs/plan/roadmap.md) P12 (the `|` pipeline; the last deferred FAT32 surface after P11 long file names)
- Invariants: INV-02 (generated artifacts named "generator + check script"; only source changes), INV-05 (Python 3 standard library only), INV-08 (the floppy hash moves with the kernel bytes; the root image and its hash are unchanged)

## Change Level and Rationale

L2. The change adds a new shell operator, a stdin-consumer model and two kernel globals, and changes the kernel (moving the floppy hash, INV-08). It does not change the boot chain, FAT32 on-disk format, VFS mount contract, the `>`/`>>` redirection path or the `matum> ` prompt. ADR-0018 must be `Accepted` and this card `Confirmed` before implementation code is written.

## Design Proposal (mandatory before coding)

1. **Change points and files**:
   - `kernel/kernel.mtm`: in `shell_exec`, after trimming, scan for `|` (124) and `>` (62); if both are present or there is more than one `|`, print `pipeline: unsupported` and stop; if a single `|` has an empty left or right side, print `pipeline: missing command`. Otherwise split at the `|`, run the left command with `g_capture = 1` (stdout accumulates in `g_capture_buf`, the same buffer `>` uses), promote the buffer to stdin by setting `g_stdin_len = g_capture_len` and `g_stdin_active = 1`, run the right command with `g_capture = 0` so its stdout reaches the console, then reset `g_stdin_active = 0`. Add two globals `g_stdin_active` and `g_stdin_len`; the buffer itself is the existing `g_capture_buf` (single-buffer reuse).
   - `kernel/kernel.mtm`: in `cmd_cat`, when the path is empty and `g_stdin_active != 0`, echo `g_capture_buf[0..g_stdin_len)` to the console; otherwise keep printing `cat: missing path`.
   - `tools/build_os.py`: add Boot 10 (the pipeline round) and the `shell_pipeline` check: `echo hello | cat` prints `hello`; `emit 5000 | cat` prints the `emit` output; `ls / | cat` prints the root listing; a bare `cat` without a pipe still prints `cat: missing path`; a mixed `a | b > c` and a chained `a | b | c` each print `pipeline: unsupported`. The existing checks stay unchanged.
   - `tools/golden-images.sha256`: regenerate the floppy hash only; the root hash is unchanged (no new fixture).
   - `docs/high-level-design.md` §1/§6/§20, `docs/testing.md` §3, `docs/glossary.md` (add `pipe`/`stdin`), `docs/plan/roadmap.md` (P12), `docs/development-status.md`, `docs/development-log.md`, `docs/context-map.md` (regenerated).
   - `docs/requirements.md` (`FR-19` -> `Implemented`), `docs/traceability.md` (`FR-19` -> `Implemented`), `docs/adr/0018-shell-pipeline.md` (-> `Accepted`), `docs/adr/README.md` (index row status).
   - `.ai/task-cards/TC-018-shell-pipeline.md`, `.ai/task-cards/INDEX.md` (regenerated), `.ai/sessions/SESSION-*.md`, `.ai/sessions/INDEX.md` (regenerated), `.ai/handoff-practices.md`.

2. **Approach**: reuse `shell_exec_body`/`shell_exec` dispatch and the existing `g_capture`/`g_capture_buf`/`g_capture_len` capture model. The pipeline is sequential, so the right command never re-enters capture in this slice and a single 16384-byte buffer is enough; no separate stdin buffer is added. The `>`/`>>` redirection path and its messages are untouched.

3. **Compatibility and impact**: the `>`/`>>` path, bare-`cat` message and the `matum> ` prompt are unchanged; the root image and its hash are unchanged; the floppy hash moves with the kernel bytes. No new runtime or script dependency (INV-05). The default `python tools/build_os.py` pass count increments by one (the new `shell_pipeline` check) and `--check-golden` increments by one.

4. **Rejected alternatives and why**: a separate 16 KiB `g_stdin_buf` (dead memory; the right side never re-enters capture, so reuse keeps the kernel small); chained pipes `a | b | c` (needs a general producer→consumer dispatch across stages — deferred); composing `|` with `>`/`>>` (needs operator precedence and nested capture/redirect — rejected with a stable message instead); a dedicated consumer command such as `wc` (`cat` with no path is the minimal, already-present consumer). All rejected in ADR-0018 §4.

5. **Verification method**: the `shell_pipeline` boot check, whose expected values come from ADR-0018 §2 and FR-19 — the marker messages in the Goal section. Existing checks stay unchanged.

## Files Allowed to Change (whitelist)

- `kernel/kernel.mtm`
- `tools/build_os.py`, `tools/golden-images.sha256` (regenerated floppy hash)
- `docs/adr/0018-shell-pipeline.md` (status -> `Accepted`), `docs/adr/README.md`
- `docs/requirements.md`, `docs/traceability.md`, `docs/high-level-design.md`, `docs/testing.md`, `docs/glossary.md`, `docs/plan/roadmap.md`, `docs/development-status.md`, `docs/development-log.md`, `docs/context-map.md` (regenerated)
- `.ai/task-cards/TC-018-shell-pipeline.md`, `.ai/task-cards/INDEX.md` (regenerated), `.ai/sessions/SESSION-*.md`, `.ai/sessions/INDEX.md` (regenerated), `.ai/handoff-practices.md`

## Explicitly Forbidden

- Changing the boot chain, FAT32 on-disk format, the VFS mount contract, the `>`/`>>` redirection path or the `matum> ` prompt
- Chained pipes, `|` composed with `>`/`>>`, or any stdin consumer other than bare `cat` in this batch
- Adding third-party runtime or script dependencies (INV-05)
- Hand-editing generated artifacts (INV-02): only `gen_ai_index.py`, the context-map generator and the golden-images regeneration run the writes
- Writing implementation code before ADR-0018 is `Accepted` and this card is `Confirmed`

## Test Plan

- Tests added/modified: `tools/build_os.py` — add Boot 10 (the pipeline round) and the `shell_pipeline` check; the existing checks stay unchanged.
- Red-phase command and expected failure: `python tools/build_os.py` with Boot 10 in place but the pipeline not yet wired -> the `shell_pipeline` check fails (the shell does not parse `|`, so `echo hello | cat` does not print `hello`) while the existing checks pass.
- Failure paths: a bare `cat` with no path and no pipe prints `cat: missing path`; `a | b > c` and `a | b | c` print `pipeline: unsupported`; ` | cat` and `echo |` print `pipeline: missing command`.

## Acceptance

- [x] Red phase observed and recorded
- [x] Green phase observed and recorded
- [x] Verification row from AGENTS.md §2.2 applied
- [x] Generated artifacts regenerated and checked
- [x] Controlled documents bumped once
- [x] Commit message carries a type prefix and an anchor
- [x] No new compiler warnings

## Documents to Sync

- [x] docs/requirements.md (`FR-19` -> `Implemented`), docs/traceability.md (`FR-19` -> `Implemented`)
- [x] docs/high-level-design.md (§1/§6/§20), docs/testing.md §3, docs/glossary.md (`pipe`/`stdin`), docs/plan/roadmap.md (P12)
- [x] docs/development-status.md, docs/development-log.md, docs/context-map.md (regenerated)
- [x] docs/adr/0018-shell-pipeline.md (`Accepted`), docs/adr/README.md
- [x] `.ai` card/index/session

## Actual Changes / Deviations

- `kernel/kernel.mtm`: implemented ADR-0018 §2 — `shell_exec` scans the trimmed line for `|` (124) and `>` (62); both present or more than one `|` prints `pipeline: unsupported`, an empty side prints `pipeline: missing command`; a single `|` splits the line, runs the left command with `g_capture = 1`, promotes `g_capture_buf` to stdin via the new `g_stdin_active`/`g_stdin_len` globals, runs the right command with `g_capture = 0`, then resets `g_stdin_active`. `cmd_cat` with no path echoes `g_capture_buf[0..g_stdin_len)` when `g_stdin_active != 0`, else prints `cat: missing path`.
- `tools/build_os.py`: added Boot 10 (the pipeline round) and the `shell_pipeline` check; the existing checks are unchanged.
- `tools/golden-images.sha256`: floppy `4ba91dd0…` -> `ab805215…`; the root hash is unchanged (INV-02/INV-08).
- Deviation (empty-right-side coverage): the Test Plan named `echo |` for `pipeline: missing command`; Boot 10 exercises `echo a |` (a non-empty left side with an empty right side, the same rejection path) alongside the `| cat` empty-left-side case.
