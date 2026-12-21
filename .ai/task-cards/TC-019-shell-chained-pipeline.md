---
card_id: TC-019
title: Shell chained `|` pipeline with `>`/`>>` composition
level: L2
status: Done
owner: funnyddq
created: 2026-12-21
related_adr: [ADR-0019]
related_inv: [INV-02, INV-05, INV-08]
---

# TC-019 Shell chained `|` pipeline with `>`/`>>` composition

## Goal

The shell gains a chained `|` operator that composes any number of stages left-to-right, plus a `>`/`>>` redirection on the final command (POSIX semantics). `echo hello | cat | cat` prints `hello`; `ls / | cat | cat` prints the root listing; `echo hi | cat > /PIPE.TXT` prints `write ok` and a follow-up `cat /PIPE.TXT` returns `hi`; `emit 1000 | cat >> /PIPE.TXT` prints `append ok`. A bare `cat` with no path and no pipe still prints `cat: missing path`; a `>`/`>>` in a non-final stage (`echo a | b > c | d`) prints `pipeline: unsupported`; an empty stage (`echo a | | cat`) prints `pipeline: missing command`. The `matum> ` prompt and all existing `>`/`>>` messages are unchanged.

## Basis

- Decision: [`docs/adr/0019-shell-chained-pipeline.md`](../../docs/adr/0019-shell-chained-pipeline.md) (Accepted, L2)
- Specification clauses: `docs/high-level-design.md` §1/§6/§21 (shell pipeline duty and the stdin-consumer model); ADR-0008 (capture buffer), ADR-0010/0013/0015/0016 (the `>`/`>>` redirection), ADR-0018 (the single-stage pipeline this extends)
- Requirement: `FR-20` in [`docs/requirements.md`](../../docs/requirements.md) (`Not started` during planning, then `Implemented`)
- Upstream plan: [`docs/plan/roadmap.md`](../../docs/plan/roadmap.md) P13 (chained `|` and `|` + `>`/`>>` composition)
- Invariants: INV-02 (generated artifacts named "generator + check script"; only source changes), INV-05 (Python 3 standard library only), INV-08 (the floppy hash moves with the kernel bytes; the root image and its hash are unchanged)

## Change Level and Rationale

L2. The change adds multi-stage `|` parsing, a second kernel capture buffer and the `|` + `>`/`>>` composition, and changes the kernel (moving the floppy hash, INV-08). It does not change the boot chain, FAT32 on-disk format, VFS mount contract, the existing `>`/`>>` redirection path/messages or the `matum> ` prompt. ADR-0019 must be `Accepted` and this card `Confirmed` before implementation code is written.

## Design Proposal (mandatory before coding)

1. **Change points and files**:
   - `kernel/kernel.mtm`: in `shell_exec`, replace the single-stage `|` branch with a multi-segment split. After trimming, split on `|` (124) into N segments; an empty segment prints `pipeline: missing command`; a `>` (62) in any non-final segment prints `pipeline: unsupported`. Then run the segments left-to-right: every non-final segment runs with `g_capture = 1`; between stages the shell copies `g_capture_buf[0..g_capture_len)` into the new `g_stdin_buf[16384]` and sets `g_stdin_len = g_capture_len` / `g_stdin_active = 1`; the final segment runs with `g_capture = 0` (console) or, when it has `>`/`>>`, with `g_capture = 1` into `g_capture_buf` and the existing `fat32_write_file`/`fat32_append_file` path. Reset `g_stdin_active = 0` after the chain.
   - `kernel/kernel.mtm`: in `cmd_cat`, when the path is empty and `g_stdin_active != 0`, echo `g_stdin_buf[0..g_stdin_len)` (the second buffer) to the console; otherwise keep printing `cat: missing path`. `kputc`'s capture target stays `g_capture_buf`.
   - `tools/build_os.py`: extend the `shell_pipeline` check in Boot 10 — `echo hello | cat | cat` prints `hello`; `ls / | cat | cat` prints the root listing; `echo hi | cat > /PIPE.TXT` prints `write ok` and `cat /PIPE.TXT` returns `hi`; `emit 1000 | cat >> /PIPE.TXT` prints `append ok`; `echo a | b > c | d` prints `pipeline: unsupported`; `echo a | | cat` prints `pipeline: missing command`. The two old "unsupported" assertions (`a | b | c`, `a | b > c`) are removed because both are now supported. The other existing checks stay unchanged.
   - `tools/golden-images.sha256`: regenerate the floppy hash only; the root hash is unchanged (no new fixture).
   - `docs/high-level-design.md` §1/§6/§21, `docs/testing.md` §3, `docs/glossary.md` (update `pipe`/`stdin`), `docs/plan/roadmap.md` (P13), `docs/development-status.md`, `docs/development-log.md`, `docs/context-map.md` (regenerated).
   - `docs/requirements.md` (`FR-20` -> `Implemented`), `docs/traceability.md` (`FR-20` -> `Implemented`), `docs/adr/0019-shell-chained-pipeline.md` (-> `Accepted`), `docs/adr/README.md` (index row status).
   - `.ai/task-cards/TC-019-shell-chained-pipeline.md`, `.ai/task-cards/INDEX.md` (regenerated), `.ai/sessions/SESSION-*.md`, `.ai/sessions/INDEX.md` (regenerated), `.ai/handoff-practices.md`.

2. **Approach**: reuse `shell_exec_body`/`shell_exec` dispatch and the existing `g_capture`/`g_capture_buf`/`g_capture_len` capture model. The pipeline stays sequential, but a middle stage must read its stdin while capturing its own stdout, so the single-buffer reuse of ADR-0018 no longer holds: add one `g_stdin_buf[16384]` and copy `g_capture_buf` into it between stages. `kputc` still captures only into `g_capture_buf`, so the `>`/`>>` write path (which reads `g_capture_buf`) is untouched; only `cmd_cat`'s stdin source changes to `g_stdin_buf`. The final stage's `>`/`>>` runs after the last command with the existing redirection path and messages.

3. **Compatibility and impact**: the `>`/`>>` path/messages, the bare-`cat` message and the `matum> ` prompt are unchanged; the root image and its hash are unchanged; the floppy hash moves with the kernel bytes (+16 KiB BSS). No new runtime or script dependency (INV-05). The `shell_pipeline` check count stays the same (its assertions change), so the default and `--check-golden` pass counts stay `24` and `25`.

4. **Rejected alternatives and why**: a buffer-selector ping-pong (capture into either buffer, no copy — but it forces `kputc` and the `>`/`>>` write path to become selection-aware); a streaming producer→consumer model (needs a concurrency runtime the kernel lacks); full POSIX per-stage redirection (`a > f | b` — a rare corner, needs per-stage capture-vs-redirect precedence); additional stdin consumers `wc`/`head`/`tail` (not needed to prove the multi-stage model). All rejected in ADR-0019 §4.

5. **Verification method**: the extended `shell_pipeline` boot check, whose expected values come from ADR-0019 §2 and FR-20 — the marker messages in the Goal section. The other existing checks stay unchanged.

## Files Allowed to Change (whitelist)

- `kernel/kernel.mtm`
- `tools/build_os.py`, `tools/golden-images.sha256` (regenerated floppy hash)
- `docs/adr/0019-shell-chained-pipeline.md` (status -> `Accepted`), `docs/adr/README.md`
- `docs/requirements.md`, `docs/traceability.md`, `docs/high-level-design.md`, `docs/testing.md`, `docs/glossary.md`, `docs/plan/roadmap.md`, `docs/development-status.md`, `docs/development-log.md`, `docs/context-map.md` (regenerated)
- `.ai/task-cards/TC-019-shell-chained-pipeline.md`, `.ai/task-cards/INDEX.md` (regenerated), `.ai/sessions/SESSION-*.md`, `.ai/sessions/INDEX.md` (regenerated), `.ai/handoff-practices.md`

## Explicitly Forbidden

- Changing the boot chain, FAT32 on-disk format, the VFS mount contract, the existing `>`/`>>` redirection path/messages or the `matum> ` prompt
- `>`/`>>` in a non-final stage, or any stdin consumer other than bare `cat` in this batch
- Adding third-party runtime or script dependencies (INV-05)
- Hand-editing generated artifacts (INV-02): only `gen_ai_index.py`, the context-map generator and the golden-images regeneration run the writes
- Writing implementation code before ADR-0019 is `Accepted` and this card is `Confirmed`

## Test Plan

- Tests added/modified: `tools/build_os.py` — extend the `shell_pipeline` check in Boot 10 with the chained and composition cases; the other existing checks stay unchanged.
- Red-phase command and expected failure: `python tools/build_os.py` with the extended check in place but the multi-stage parser not yet wired -> the `shell_pipeline` check fails (`echo hello | cat | cat` and `echo hi | cat > /PIPE.TXT` still print `pipeline: unsupported`) while the existing checks pass.
- Failure paths: `echo a | b > c | d` prints `pipeline: unsupported`; `echo a | | cat` prints `pipeline: missing command`; a bare `cat` with no path and no pipe prints `cat: missing path`.

## Acceptance

- [x] Red phase observed and recorded
- [x] Green phase observed and recorded
- [x] Verification row from AGENTS.md §2.2 applied
- [x] Generated artifacts regenerated and checked
- [x] Controlled documents bumped once
- [x] Commit message carries a type prefix and an anchor
- [x] No new compiler warnings

## Documents to Sync

- [x] docs/requirements.md (`FR-20` -> `Implemented`), docs/traceability.md (`FR-20` -> `Implemented`)
- [x] docs/high-level-design.md (§1/§6/§21), docs/testing.md §3, docs/glossary.md (`pipe`/`stdin`), docs/plan/roadmap.md (P13)
- [x] docs/development-status.md, docs/development-log.md, docs/context-map.md (regenerated)
- [x] docs/adr/0019-shell-chained-pipeline.md (`Accepted`), docs/adr/README.md
- [x] `.ai` card/index/session

## Actual Changes / Deviations

- The two-buffer hand-off was implemented as designed: `g_stdin_buf[16384]` plus the `g_capture_buf[0..g_capture_len)` copy between stages; `kputc` still captures only into `g_capture_buf`, so the `>`/`>>` path and its messages are untouched.
- `docs/high-level-design.md` gained a new §21 for ADR-0019 rather than reusing §20, so the §1/§6 references in this card, `docs/adr/0019-shell-chained-pipeline.md` and `docs/traceability.md` point to §21.
- `docs/glossary.md` `pipe`/`stdin` entries were already added during the P13 planning batch, so no further change was needed here.
- `docs/requirements.md` FR-19 acceptance text and `docs/plan/roadmap.md` P12 deferred list were minimally corrected because `a | b | c` and `a | b > c` are no longer `unsupported` after this change.
- The `shell_pipeline` check count stayed the same (its assertions changed), so the pass counts stay `24`/`25`/`3`.
