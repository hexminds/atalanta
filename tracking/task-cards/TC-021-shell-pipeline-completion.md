---
card_id: TC-021
title: Shell pipeline completion: non-final `>`/`>>` redirection and a streaming stdin abstraction
level: L2
status: Done
owner: funnyddq
created: 2026-12-21
related_adr: [ADR-0021]
related_inv: [INV-02, INV-05, INV-08]
---

# TC-021 Shell pipeline completion: non-final `>`/`>>` redirection and a streaming stdin abstraction

## Goal

The shell honors `>`/`>>` in a non-final stage with POSIX semantics, and the four stdin consumers share one streaming stdin source. `echo saved > /FILE.TXT | wc` prints `write ok` then `0 0 0` (empty stdin to `wc`), and a follow-up `cat /FILE.TXT` prints `saved`; `echo x >> /FILE.TXT | wc` prints `append ok` then `0 0 0`; `echo a | wc > /COUNT.TXT | head` prints `write ok`, a follow-up `cat /COUNT.TXT` prints `1 1 2`, and `head` prints nothing. `pipeline: unsupported` is retired; `pipeline: missing command`, the `>`/`>>` messages, the bare-`cat` message and the `matum> ` prompt are unchanged, and every existing `shell_pipeline`/`stdin_consumers` case still passes (the streaming stdin abstraction is a behavior-preserving refactor).

## Basis

- Decision: [`docs/adr/0021-shell-pipeline-completion.md`](../../docs/adr/0021-shell-pipeline-completion.md) (Accepted, L2)
- Specification clauses: `docs/high-level-design.md` §1/§6/§23 (shell pipeline duty and the streaming stdin model); ADR-0008/0010/0013/0015/0016 (the `>`/`>>` redirection and the file cluster-chain walk), ADR-0018/0019 (the `|` pipeline and the `g_stdin_buf` hand-off), ADR-0020 (the `wc`/`head`/`tail` consumers this refactors)
- Requirement: `FR-22` in [`docs/requirements.md`](../../docs/requirements.md) (`Not started` during planning, then `Implemented`); FR-20's non-final-rejection clause is amended by ADR-0021
- Upstream plan: [`docs/plan/roadmap.md`](../../docs/plan/roadmap.md) P15 (shell pipeline completion)
- Invariants: INV-02 (generated artifacts named "generator + check script"; only source changes), INV-05 (Python 3 standard library only), INV-08 (the floppy hash moves with the kernel bytes; the root image and its hash are unchanged)

## Change Level and Rationale

L2. The change makes `>`/`>>` in a non-final stage a supported, user-visible behavior (retiring the `pipeline: unsupported` message) and amends FR-20's acceptance; the streaming stdin abstraction is an internal refactor that keeps contracts but rides in the same batch. It does not change the boot chain, FAT32 on-disk format, the VFS mount contract, the `>`/`>>` file semantics or the `matum> ` prompt. ADR-0021 must be `Accepted` and this card `Confirmed` before implementation code is written.

## Design Proposal (mandatory before coding)

1. **Change points and files**:
   - `kernel/kernel.mtm`: in `shell_exec`, delete the loop that prints `pipeline: unsupported` for a `>` in a non-final stage; in the non-final branch, if the stage contains `>` (62), call `shell_exec_one()` (the existing capture + `fat32_write_file`/`fat32_append_file` path, printing its stable messages to the console) and then set `g_stdin_len = 0; g_stdin_active = 1` for the next stage; otherwise keep the capture + double-buffer hand-off. Remove the now-dead `pipeline: unsupported` string. Add a streaming stdin source selector and `stdin_getc()` (none/buffer/file: the buffer source indexes `g_stdin_buf`, the file source walks the FAT32 cluster chain through `g_ata_buf`), and refactor `cmd_cat`/`cmd_wc`/`cmd_head`/`cmd_tail` to consume through it — `cat`/`wc`/`head` keep reading the whole file, `tail` keeps its 16384-byte cap, and the piped-stdin/missing-input/file-not-found messages are unchanged.
   - `tools/build_os.py`: add a new `pipeline_redirect` check (Boot 12) — `echo saved > /FILE.TXT | wc` prints `write ok` then `0 0 0` and `cat /FILE.TXT` prints `saved`; `echo x >> /FILE.TXT | wc` prints `append ok` then `0 0 0`; `echo a | wc > /COUNT.TXT | head` prints `write ok`, `cat /COUNT.TXT` prints `1 1 2`; and the retired `pipeline: unsupported` is asserted absent on a former `echo a | b > c | d`-style line. The existing `shell_pipeline`/`stdin_consumers` checks stay green (the refactor preserves them).
   - `tools/golden-images.sha256`: regenerate the floppy hash only; the root hash is unchanged (no new fixture).
   - `docs/high-level-design.md` §1/§6/§23, `docs/testing.md` §3, `docs/glossary.md` (add `streaming stdin`, update `pipe`/`stdin`), `docs/plan/roadmap.md` (P15), `docs/development-status.md`, `docs/development-log.md`, `docs/context-map.md` (regenerated).
   - `docs/requirements.md` (`FR-22` -> `Implemented`; amend FR-20 acceptance to drop `echo a | b > c | d` -> `pipeline: unsupported`), `docs/traceability.md` (`FR-22` -> `Implemented`; amend the FR-20 row), `docs/adr/0021-shell-pipeline-completion.md` (-> `Accepted`), `docs/adr/README.md` (index row status).
   - `.ai/task-cards/TC-021-shell-pipeline-completion.md`, `.ai/task-cards/INDEX.md` (regenerated), `.ai/sessions/SESSION-*.md`, `.ai/sessions/INDEX.md` (regenerated).

2. **Approach**: reuse the existing `shell_exec_one()` redirection path unchanged for non-final redirection (it already captures, writes/appends and prints the stable messages), then zero the hand-off so the next stage sees EOF. The streaming abstraction is a mechanical consolidation: `stdin_getc()` selects the buffer (`g_stdin_buf`) or the file (cluster-chain walk via `g_ata_buf`) and the four consumers loop over it, removing each command's duplicated file-vs-buffer branch without changing output.

3. **Compatibility and impact**: `pipeline: unsupported` is retired; all other shell messages and the `matum> ` prompt are unchanged; the root image and its hash are unchanged; the floppy hash moves with the kernel bytes. No new runtime or script dependency (INV-05). The check count grows by one (`pipeline_redirect`), so the default pass count becomes `26` and the `--check-golden` count becomes `27`.

4. **Rejected alternatives and why**: a true concurrent streaming model (the kernel is single-threaded, ADR-0019 already chose the double-buffer hand-off); implementing non-final redirection alone and deferring the abstraction (the owner asked to plan both together); keeping `pipeline: unsupported` (no trigger remains). All rejected in ADR-0021 §4.

5. **Verification method**: the new `pipeline_redirect` boot check, whose expected values come from ADR-0021 §2 and FR-22 — the marker messages in the Goal section. The existing `shell_pipeline`/`stdin_consumers` checks stay unchanged and prove the refactor is behavior-preserving.

## Files Allowed to Change (whitelist)

- `kernel/kernel.mtm`
- `tools/build_os.py`, `tools/golden-images.sha256` (regenerated floppy hash)
- `docs/adr/0021-shell-pipeline-completion.md` (status -> `Accepted`), `docs/adr/README.md`
- `docs/requirements.md`, `docs/traceability.md`, `docs/high-level-design.md`, `docs/testing.md`, `docs/glossary.md`, `docs/plan/roadmap.md`, `docs/development-status.md`, `docs/development-log.md`, `docs/context-map.md` (regenerated)
- `.ai/task-cards/TC-021-shell-pipeline-completion.md`, `.ai/task-cards/INDEX.md` (regenerated), `.ai/sessions/SESSION-*.md`, `.ai/sessions/INDEX.md` (regenerated)

## Explicitly Forbidden

- Changing the boot chain, FAT32 on-disk format, the VFS mount contract, the `>`/`>>` file semantics, the `pipeline: missing command`/`redirect: ...`/`write ok`/`append ok` messages, the bare-`cat` message or the `matum> ` prompt
- Changing the output of any existing `stdin_consumers` or `shell_pipeline` case (the streaming abstraction must be behavior-preserving)
- A true concurrent streaming model, or `head`/`tail` count flags in this batch
- Adding third-party runtime or script dependencies (INV-05)
- Hand-editing generated artifacts (INV-02): only `gen_ai_index.py`, the context-map generator and the golden-images regeneration run the writes
- Writing implementation code before ADR-0021 is `Accepted` and this card is `Confirmed`

## Test Plan

- Tests added/modified: `tools/build_os.py` — add the `pipeline_redirect` check (Boot 12) with the non-final `>`/`>>` and empty-stdin cases; the existing checks stay unchanged.
- Red-phase command and expected failure: `python tools/build_os.py` with the new check in place but the non-final-redirection and streaming changes not yet wired -> the `pipeline_redirect` check fails (the old `pipeline: unsupported` message appears, or the commands report unknown) while the existing checks pass.
- Failure paths: an empty stage still prints `pipeline: missing command`; a non-final redirection with a missing command/path prints the existing `redirect: missing command`/`redirect: missing path`.

## Acceptance

- [x] Red phase observed and recorded
- [x] Green phase observed and recorded
- [x] Verification row from AGENTS.md §2.2 applied
- [x] Generated artifacts regenerated and checked
- [x] Controlled documents bumped once
- [x] Commit message carries a type prefix and an anchor
- [x] No new compiler warnings

## Documents to Sync

- [x] docs/requirements.md (`FR-22` -> `Implemented`; FR-20 acceptance amended), docs/traceability.md (`FR-22` -> `Implemented`; FR-20 row amended)
- [x] docs/high-level-design.md (§1/§6/§23), docs/testing.md §3, docs/glossary.md (`streaming stdin`, `pipe`/`stdin`), docs/plan/roadmap.md (P15)
- [x] docs/development-status.md, docs/development-log.md, docs/context-map.md (regenerated)
- [x] docs/adr/0021-shell-pipeline-completion.md (`Accepted`), docs/adr/README.md
- [x] `.ai` card/index/session

## Actual Changes / Deviations

- Implemented as designed: removed the non-final `>` rejection from `shell_exec`; a non-final stage carrying `>`/`>>` now runs the existing `shell_exec_one()` path then sets `g_stdin_len = 0; g_stdin_active = 1`; added the streaming stdin state (`g_stdin_src`/`g_stdin_pos`/`g_stdin_fclu`/`g_stdin_frem`/`g_stdin_fsec`/`g_stdin_foff`) with `stdin_open_buffer()`/`stdin_open_file()`/`stdin_getc()`; refactored `cmd_cat`/`cmd_wc`/`cmd_head`/`cmd_tail` onto the single reader and removed the now-redundant `wc_scan`/`head_emit` helpers.
- `docs/high-level-design.md` gained a new §23 for ADR-0021, so the §1/§6 references in this card and in `docs/adr/0021-shell-pipeline-completion.md`/`docs/traceability.md` point to §23.
- `docs/glossary.md` `streaming stdin`/`stdin`/`pipe` entries were already added during the P15 planning batch, so no further change was needed here.
- The `pipeline_redirect` check added a new Boot 12 round, so the default pass count grows from `25` to `26` and the `--check-golden` count from `26` to `27`.
