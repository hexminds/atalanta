---
title: Shell `|` pipeline (single-stage stdout-to-stdin)
adr_id: ADR-0018
version: 0.2
status: Accepted
owner: funnyddq
last_reviewed: 2027-01-01
deciders: funnyddq
date: 2026-12-20
category: adr
source_of_truth: false
---

# ADR-0018 Shell `|` pipeline (single-stage stdout-to-stdin)

## 1. Context

The shell runs one command per line and redirects its captured stdout to a file with `>`/`>>` (ADR-0008/0010/0013/0015/0016), but there is no stdin-consumer model: `cmd_cat` with no path prints `cat: missing path`, no command reads piped input, and there is no `|` operator. The capture mechanism (`g_capture`/`g_capture_buf`/`g_capture_len`, 16384 bytes) already buffers a command's stdout in memory; it is only ever drained into `fat32_write_file`/`fat32_append_file`.

The `|` pipeline was deferred through ADR-0008/0010/0013/0014/0015/0016/0017 (section 5 of each); ADR-0017 section 5 and [`development-status.md`](../development-status.md) name it as the only remaining deferred surface after long file names (P11, done).

Three scoping decisions were made by the owner:

1. **Single-stage only.** `cmd1 | cmd2` composes exactly two commands; chained `|` is deferred.
2. **`cat` is the sole stdin consumer.** `cat` with no path echoes its stdin; `cat <path>` is unchanged. A bare `cat` without a pipe still prints `cat: missing path`.
3. **No composition with redirection.** A command line that mixes `|` with `>`/`>>` is rejected, not interpreted; `|` composed with `>`/`>>` is deferred.

## 2. Decision

The shell gains a single-stage `|` operator that feeds one command's captured stdout to a second command's stdin.

1. **Parse.** In `shell_exec`, after trimming, scan for `|` (124) and for `>` (62). If both are present, or if there is more than one `|`, print `pipeline: unsupported` and stop. Otherwise a single `|` splits the line into a left and a right command; an empty left or right side prints `pipeline: missing command`.

2. **Flow.** Run the left command with `g_capture = 1` (its stdout accumulates in `g_capture_buf`, exactly as `>` does today). Then promote that buffer to stdin — set `g_stdin_len = g_capture_len` and `g_stdin_active = 1` — and run the right command with `g_capture = 0` so its stdout reaches the console. After the right command, reset `g_stdin_active = 0`. Two new globals are added: `g_stdin_active` (flag) and `g_stdin_len` (byte count); the buffer itself is the existing `g_capture_buf` (single-buffer reuse, since the right side never re-enters capture in this slice).

3. **Consumer.** `cmd_cat` with no path: when `g_stdin_active != 0`, echo `g_capture_buf[0..g_stdin_len)` to the console; otherwise keep printing `cat: missing path`.

4. **Stable messages.** `pipeline: missing command` (empty side), `pipeline: unsupported` (chained `|` or `|` mixed with `>`/`>>`). The `>`/`>>` redirection path and its messages are unchanged.

5. **Scope excluded.** Chained pipes, `|` composed with `>`/`>>`, and any stdin consumer other than bare `cat` are deferred to later ADRs.

## 3. Consequences

Positive:

- The shell can compose two commands' output→input (for example `echo hello | cat`, `emit 5000 | cat`, `ls / | cat`), demonstrating a minimal producer/consumer stdin model that later phases can extend.
- Reuses the existing capture buffer and `shell_exec_body` dispatch, so the change is small and localized.
- FR-19 records the capability and its acceptance.

Negative and accepted trade-offs:

- Only a single stage and a single consumer (`cat`) are supported; richer pipelines are deferred.
- `|` mixed with `>`/`>>` is rejected rather than composed; the stable `pipeline: unsupported` message is the documented behavior.
- A `|` character in a filename path is already unsupported (the alias generator strips `|`, ADR-0017), so reserving `|` as an operator does not narrow filename support further.
- The floppy golden hash moves with the kernel bytes; the root image and its hash are unchanged (no new fixture).

Obligations created by this decision:

- Add `FR-19` (recorded as `Not started` in [`../requirements.md`](../requirements.md) and [`../traceability.md`](../traceability.md) during planning) and move it to `Implemented` when the batch lands.
- Update [`../high-level-design.md`](../high-level-design.md) section 1/6/20 (shell `|` pipeline and the stdin consumer duty), [`../glossary.md`](../glossary.md) (add `pipe`/`stdin`), [`../testing.md`](../testing.md) section 3 (check count), [`../plan/roadmap.md`](../plan/roadmap.md) (P12), [`../development-status.md`](../development-status.md) and [`../../tracking/development-log.md`](../../tracking/development-log.md).
- Regenerate `tools/golden-images.sha256` (floppy only) and the derived `.ai` indexes / `context-map.md`; keep INV-05 (no new runtime or script dependency).

## 4. Alternatives considered

| Alternative | Why it was rejected |
| --- | --- |
| A separate 16 KiB `g_stdin_buf` instead of reusing `g_capture_buf` | The pipeline is sequential and the right side never re-enters capture, so a second buffer is dead memory; reuse keeps the kernel small. |
| Chained pipes (`a | b | c`) | Deferred: it needs a general producer→consumer dispatch and stdin plumbing across more than one stage. |
| Composing `|` with `>`/`>>` (`a | b > c`) | Deferred: it needs a defined operator precedence and nested capture/redirect; rejected rather than silently mis-parsed. |
| A dedicated consumer command (e.g. `wc`) | `cat` with no path is the minimal, already-present consumer; a new command is not needed to prove the stdin model. |
| Define precedence between `|` and `>` | Unnecessary for a single-operator slice; mixed operators are rejected with a stable message instead. |

## 5. Review triggers

- Revisit when chained pipes, `|` + `>`/`>>` composition, additional stdin consumers (`wc`/`head`/`tail`), or a general stdin abstraction are wanted.
