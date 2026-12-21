---
card_id: TC-020
title: Shell stdin consumers: `wc`, `head` and `tail`
level: L2
status: Done
owner: funnyddq
created: 2026-12-21
related_adr: [ADR-0020]
related_inv: [INV-02, INV-05, INV-08]
---

# TC-020 Shell stdin consumers: `wc`, `head` and `tail`

## Goal

The shell gains three stdin consumers `wc`, `head` and `tail` that each read either a file path or the piped stdin. `wc /HELLO.TXT` prints `1 3 22`; `wc /BIG.TXT` prints `0 1 5000`; `head /HELLO.TXT` and `tail /HELLO.TXT` print `Hello Atalanta FAT32!`; `echo hello world | wc` prints `1 2 12`; `echo hello | head` and `echo hello | tail` print `hello`; `ls / | wc` prints `3 3 35`. A bare `wc`/`head`/`tail` with no path and no pipe prints `<cmd>: missing input`; a missing or non-regular path prints `<cmd>: file not found`. The `matum> ` prompt, the `>`/`>>` messages and the bare-`cat` message are unchanged.

## Basis

- Decision: [`docs/adr/0020-shell-stdin-consumers.md`](../../docs/adr/0020-shell-stdin-consumers.md) (Accepted, L2)
- Specification clauses: `docs/high-level-design.md` §1/§6/§22 (shell pipeline duty and the stdin-consumer model); ADR-0008 (capture buffer), ADR-0010/0013/0015/0016 (the `>`/`>>` redirection and the file cluster-chain walk), ADR-0018/0019 (the `|` pipeline and the `g_stdin_buf` hand-off this extends)
- Requirement: `FR-21` in [`docs/requirements.md`](../../docs/requirements.md) (`Not started` during planning, then `Implemented`)
- Upstream plan: [`docs/plan/roadmap.md`](../../docs/plan/roadmap.md) P14 (shell stdin consumers `wc`/`head`/`tail`)
- Invariants: INV-02 (generated artifacts named "generator + check script"; only source changes), INV-05 (Python 3 standard library only), INV-08 (the floppy hash moves with the kernel bytes; the root image and its hash are unchanged)

## Change Level and Rationale

L2. The change adds three new shell commands (each with a file and a piped-stdin form) plus a small decimal formatter, and changes the kernel (moving the floppy hash, INV-08). It does not change the boot chain, FAT32 on-disk format, VFS mount contract, the existing `>`/`>>` redirection path/messages, the bare-`cat` message or the `matum> ` prompt. ADR-0020 must be `Accepted` and this card `Confirmed` before implementation code is written.

## Design Proposal (mandatory before coding)

1. **Change points and files**:
   - `kernel/kernel.mtm`: add `cmd_wc`, `cmd_head` and `cmd_tail` and dispatch them from the shell command table. Each parses an optional path: with a path, walk the FAT32 cluster chain (the same read as `cmd_cat`, up to 16384 bytes) — `wc`/`head` stream cluster by cluster, `tail` buffers into `g_stdin_buf` (reused as the read buffer when a path is present); with no path and `g_stdin_active != 0`, read `g_stdin_buf[0..g_stdin_len)`; with no path and no piped stdin, print `<cmd>: missing input`; a missing or non-regular path prints `<cmd>: file not found`. `wc` prints `<lines> <words> <bytes>\n` (decimal, single spaces) where a line is a `\n` (10), a word is a maximal run of non-whitespace (space/tab/newline) and the byte count is the input length; `head` prints the first 10 lines verbatim; `tail` prints the last 10 lines verbatim. Add one decimal formatter (`u32`/`u64` -> decimal string) used by `wc`. `kputc`, `g_capture_buf`, `g_stdin_buf`, `cmd_cat` and the `>`/`>>` write path are unchanged.
   - `tools/build_os.py`: add a new `stdin_consumers` check (Boot 11) — `wc /HELLO.TXT` prints `1 3 22`; `wc /BIG.TXT` prints `0 1 5000`; `head /HELLO.TXT` and `tail /HELLO.TXT` print `Hello Atalanta FAT32!`; `echo hello world | wc` prints `1 2 12`; `echo hello | head` and `echo hello | tail` print `hello`; `ls / | wc` prints `3 3 35`; `wc`/`head`/`tail` with no input print `<cmd>: missing input`; `wc /MISSING.TXT` prints `wc: file not found`. The existing checks stay unchanged.
   - `tools/golden-images.sha256`: regenerate the floppy hash only; the root hash is unchanged (no new fixture).
   - `docs/high-level-design.md` §1/§6/§22, `docs/testing.md` §3, `docs/glossary.md` (`wc`/`head`/`tail`; update `pipe`/`stdin`), `docs/plan/roadmap.md` (P14), `docs/development-status.md`, `docs/development-log.md`, `docs/context-map.md` (regenerated).
   - `docs/requirements.md` (`FR-21` -> `Implemented`), `docs/traceability.md` (`FR-21` -> `Implemented`), `docs/adr/0020-shell-stdin-consumers.md` (-> `Accepted`), `docs/adr/README.md` (index row status).
   - `.ai/task-cards/TC-020-shell-stdin-consumers.md`, `.ai/task-cards/INDEX.md` (regenerated), `.ai/sessions/SESSION-*.md`, `.ai/sessions/INDEX.md` (regenerated).

2. **Approach**: reuse the existing `cmd_cat` cluster-chain read, the `g_stdin_active`/`g_stdin_len`/`g_stdin_buf` hand-off from ADR-0019, and `kputc` for all output. `wc`/`head` stream the file without a second buffer; `tail` needs the last 10 lines so it buffers the whole input (reusing `g_stdin_buf` as the read buffer when a path is present, since no piped stdin is then consumed; piped stdin is already in place). All three emit through `kputc`, so they compose with `|` and `>`/`>>` through the existing capture path with no change to the write path.

3. **Compatibility and impact**: the `>`/`>>` path/messages, the bare-`cat` message and the `matum> ` prompt are unchanged; the root image and its hash are unchanged; the floppy hash moves with the kernel bytes. No new runtime or script dependency (INV-05). The check count grows by one (`stdin_consumers`), so the default pass count becomes `25` and the `--check-golden` count becomes `26`.

4. **Rejected alternatives and why**: a general streaming stdin abstraction first (deferred, ADR-0019 §5); `head`/`tail` count flags (add parsing surface for no current need); `tail` two-pass re-read (buffering into the existing buffer is simpler under the 16384-byte cap); full POSIX `wc` word rule (the simple whitespace split is deterministic and sufficient). All rejected in ADR-0020 §4.

5. **Verification method**: the new `stdin_consumers` boot check, whose expected values come from ADR-0020 §2 and FR-21 — the marker messages in the Goal section. The existing checks stay unchanged.

## Files Allowed to Change (whitelist)

- `kernel/kernel.mtm`
- `tools/build_os.py`, `tools/golden-images.sha256` (regenerated floppy hash)
- `docs/adr/0020-shell-stdin-consumers.md` (status -> `Accepted`), `docs/adr/README.md`
- `docs/requirements.md`, `docs/traceability.md`, `docs/high-level-design.md`, `docs/testing.md`, `docs/glossary.md`, `docs/plan/roadmap.md`, `docs/development-status.md`, `docs/development-log.md`, `docs/context-map.md` (regenerated)
- `.ai/task-cards/TC-020-shell-stdin-consumers.md`, `.ai/task-cards/INDEX.md` (regenerated), `.ai/sessions/SESSION-*.md`, `.ai/sessions/INDEX.md` (regenerated)

## Explicitly Forbidden

- Changing the boot chain, FAT32 on-disk format, the VFS mount contract, the existing `>`/`>>` redirection path/messages, the bare-`cat` message or the `matum> ` prompt
- `>`/`>>` in a non-final stage, a general streaming stdin abstraction, or `head`/`tail` count flags in this batch
- Adding third-party runtime or script dependencies (INV-05)
- Hand-editing generated artifacts (INV-02): only `gen_ai_index.py`, the context-map generator and the golden-images regeneration run the writes
- Writing implementation code before ADR-0020 is `Accepted` and this card is `Confirmed`

## Test Plan

- Tests added/modified: `tools/build_os.py` — add the `stdin_consumers` check (Boot 11) with the file and pipeline cases; the existing checks stay unchanged.
- Red-phase command and expected failure: `python tools/build_os.py` with the new check in place but `cmd_wc`/`cmd_head`/`cmd_tail` not yet wired -> the `stdin_consumers` check fails (the commands print `unknown command` or the shell reports an unknown command) while the existing checks pass.
- Failure paths: `wc`/`head`/`tail` with no path and no pipe print `<cmd>: missing input`; `wc /MISSING.TXT` prints `wc: file not found`.

## Acceptance

- [x] Red phase observed and recorded
- [x] Green phase observed and recorded
- [x] Verification row from AGENTS.md §2.2 applied
- [x] Generated artifacts regenerated and checked
- [x] Controlled documents bumped once
- [x] Commit message carries a type prefix and an anchor
- [x] No new compiler warnings

## Documents to Sync

- [x] docs/requirements.md (`FR-21` -> `Implemented`), docs/traceability.md (`FR-21` -> `Implemented`)
- [x] docs/high-level-design.md (§1/§6/§22), docs/testing.md §3, docs/glossary.md (`wc`/`head`/`tail`, `pipe`/`stdin`), docs/plan/roadmap.md (P14)
- [x] docs/development-status.md, docs/development-log.md, docs/context-map.md (regenerated)
- [x] docs/adr/0020-shell-stdin-consumers.md (`Accepted`), docs/adr/README.md
- [x] `.ai` card/index/session

## Actual Changes / Deviations

- The three commands were implemented as designed: `cmd_wc`/`cmd_head`/`cmd_tail` plus one decimal formatter; `wc`/`head` stream the cluster chain, `tail` buffers the whole ≤ 16384-byte input into the reused `g_stdin_buf` (no piped stdin is consumed when a path is present), and all three emit through `kputc`, so they compose with `|` and `>`/`>>` for free; the `>`/`>>` path and its messages are untouched.
- `docs/high-level-design.md` gained a new §22 for ADR-0020 rather than reusing §21, so the §1/§6 references in this card, `docs/adr/0020-shell-stdin-consumers.md` and `docs/traceability.md` point to §22.
- `docs/glossary.md` `wc`/`head`/`tail`/`pipe`/`stdin` entries were already added during the P14 planning batch, so no further change was needed here.
- The `stdin_consumers` check added a new Boot 11 round, so the default pass count grows from `24` to `25` and the `--check-golden` count from `25` to `26`.
