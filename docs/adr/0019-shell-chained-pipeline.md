---
title: Shell chained `|` pipeline with `>`/`>>` composition
adr_id: ADR-0019
version: 0.3
status: Accepted
owner: funnyddq
last_reviewed: 2027-01-01
deciders: funnyddq
date: 2026-12-21
category: adr
source_of_truth: false
---

# ADR-0019 Shell chained `|` pipeline with `>`/`>>` composition

## 1. Context

ADR-0018 delivered a single-stage `|` operator (TC-018): `cmd1 | cmd2` composes exactly two commands, with bare `cat` as the sole stdin consumer and the existing `g_capture_buf` reused as the stdin buffer. It deliberately rejected chained `|` (`a | b | c`) and `|` mixed with `>`/`>>` (`a | b > c`) with the stable message `pipeline: unsupported`, and deferred them together with additional stdin consumers to ADR-0018 §5.

The owner now wants the operator-level extensions first: chained pipes and `|` composed with `>`/`>>`. Three scoping decisions were made:

1. **Chained `|` is supported.** `a | b | c | ...` composes any number of stages, bounded only by the 128-byte shell command buffer (guarded at 120); no explicit stage limit is introduced.
2. **`|` composed with `>`/`>>` follows POSIX semantics.** `a | b > c` redirects `b`'s stdout to `c` (the redirection binds to the final command, not to the whole pipeline). A `>`/`>>` in a non-final stage (`a > f | b`) is out of scope and rejected with `pipeline: unsupported`.
3. **`cat` stays the sole stdin consumer.** `wc`/`head`/`tail` and any general streaming stdin abstraction are deferred.

## 2. Decision

The shell gains a chained `|` operator whose stages run left-to-right, plus a `>`/`>>` redirection on the final stage.

1. **Parse.** After trimming, split the line on `|` (124) into N segments (N = pipe count + 1). An empty segment prints `pipeline: missing command`. A `>` (62) in any non-final segment prints `pipeline: unsupported`; `>`/`>>` is recognized only in the final segment (POSIX: it redirects that command's stdout). A line with no `|` keeps the existing `>`/`>>` path unchanged.

2. **Flow (double-buffer hand-off).** Stages run sequentially left-to-right; each stage's captured stdout becomes the next stage's stdin. Because a middle stage must read its stdin while capturing its own stdout, the single-buffer reuse of ADR-0018 no longer holds: a second 16384-byte buffer `g_stdin_buf` is added. `kputc` still captures only into `g_capture_buf`; between stages the shell copies `g_capture_buf[0..g_capture_len)` into `g_stdin_buf` and sets `g_stdin_len`/`g_stdin_active`, so `cmd_cat` echoes `g_stdin_buf` (not `g_capture_buf`). Every non-final stage captures; the final stage runs with `g_capture = 0` (console) or, when `>`/`>>` is present, with `g_capture = 1` into `g_capture_buf` and the existing `fat32_write_file`/`fat32_append_file` path, which is unchanged because it already reads `g_capture_buf`.

3. **Consumer.** `cmd_cat` with no path echoes `g_stdin_buf[0..g_stdin_len)` when `g_stdin_active != 0`; other commands keep ignoring stdin. A bare `cat` with no pipe still prints `cat: missing path`.

4. **Stable messages.** `pipeline: missing command` (empty segment), `pipeline: unsupported` (a `>`/`>>` in a non-final stage). Chained `a | b | c` is now supported, so it no longer prints `pipeline: unsupported`. The `>`/`>>` redirection messages are unchanged.

5. **No explicit stage limit.** The 128-byte command buffer bounds the stage count naturally (each stage needs at least a command word plus a separator). Revisit only if the command buffer ever grows.

## 3. Consequences

Positive:

- The shell composes an arbitrary chain (`echo hello | cat | cat`, `ls / | cat | cat`) and composes `|` with `>`/`>>` (`echo hi | cat > /PIPE.TXT`), extending the producer→consumer model without adding new consumers.
- Reuses the capture buffer model, the `>`/`>>` write path and `shell_exec_body` dispatch; the change is local to `shell_exec`, `cmd_cat`'s stdin echo and the new hand-off copy.

Negative and accepted trade-offs:

- A second 16384-byte buffer is added (+16 KiB BSS); the kernel bytes change and the floppy golden hash moves with them (the root image and its hash are unchanged).
- `a > f | b` (redirection in a non-final stage, a rare POSIX corner) is rejected rather than composed.
- `cat` remains the only stdin consumer; `wc`/`head`/`tail` stay deferred.

Obligations created by this decision:

- Add `FR-20` (recorded `Not started` in [`../requirements.md`](../requirements.md) and [`../traceability.md`](../traceability.md) during planning) and move it to `Implemented` when the batch lands.
- Update [`../high-level-design.md`](../high-level-design.md) §1/§6/§21 (chained pipeline and `|` + `>`/`>>` composition), [`../glossary.md`](../glossary.md) (update the `pipe`/`stdin` definitions), [`../testing.md`](../testing.md) §3 (check count unchanged; the `shell_pipeline` check's assertions change), [`../plan/roadmap.md`](../plan/roadmap.md) (P13), [`../development-status.md`](../development-status.md) and [`../../tracking/development-log.md`](../../tracking/development-log.md).
- Regenerate `tools/golden-images.sha256` (floppy only) and the derived `.ai` indexes / `context-map.md`; keep INV-05 (no new runtime or script dependency).

## 4. Alternatives considered

| Alternative | Why it was rejected |
| --- | --- |
| A streaming producer→consumer model (real concurrent pipes) | Needs a multi-task/coroutine runtime the kernel does not have; sequential hand-off buffers are far smaller. |
| A buffer-selector ping-pong (capture into either buffer, no copy) | Avoids the hand-off copy but forces `kputc` and the `>`/`>>` write path to become buffer-selection-aware; the hand-off copy keeps the capture path untouched. |
| Full POSIX per-stage redirection (`a > f | b`, `>` in any stage) | Deferred: rare corner, and it needs per-stage capture-vs-redirect precedence that is not required to prove the multi-stage model. |
| Additional stdin consumers (`wc`/`head`/`tail`) | Deferred: not needed to prove the multi-stage model; each consumer needs its own output contract. |

## 5. Review triggers

- Revisit when additional stdin consumers (`wc`/`head`/`tail`), redirection in a non-final stage (`a > f | b`), a general streaming stdin abstraction, or a larger command buffer (stage limit) are wanted.
