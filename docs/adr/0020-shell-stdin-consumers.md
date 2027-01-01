---
title: Shell stdin consumers: `wc`, `head` and `tail`
adr_id: ADR-0020
version: 0.3
status: Accepted
owner: funnyddq
last_reviewed: 2027-01-01
deciders: funnyddq
date: 2026-12-21
category: adr
source_of_truth: false
---

# ADR-0020 Shell stdin consumers: `wc`, `head` and `tail`

## 1. Context

ADR-0019 delivered a chained `|` operator composed with `>`/`>>` (TC-019), keeping bare `cat` as the sole stdin consumer. It deferred additional stdin consumers to ADR-0019 §5, together with `>`/`>>` in a non-final stage and a general streaming stdin abstraction.

The owner now wants the additional stdin consumers first: three shell commands `wc`, `head` and `tail` that each read either a file path or the piped stdin and print a deterministic text result. Two scoping decisions were made:

1. **`wc`/`head`/`tail` read a file path or the piped stdin.** With a path, each command reads the FAT32 file's cluster chain (the same walk as `cmd_cat`, bounded by the four-cluster 16384-byte maximum). With no path and a piped stdin (`g_stdin_active != 0`), each reads `g_stdin_buf[0..g_stdin_len)`. With no path and no piped stdin, each prints `<cmd>: missing input`. A path that is missing or not a regular file (including a directory) prints `<cmd>: file not found`, matching `cmd_cat`.
2. **Fixed defaults, no flags.** `head`/`tail` use the POSIX default of 10 lines; there is no `-n`/`-l`/`-c` flag (keeps shell parsing minimal). `wc` counts lines, words and bytes with the simple whitespace-split word rule (space, tab, newline), not the more elaborate POSIX word rule.

## 2. Decision

The shell gains three commands, each accepting an optional path.

1. **`wc [path]`** prints `<lines> <words> <bytes>\n` (decimal, single spaces). A line is terminated by `\n` (10); the input may end with an unterminated final line, which still counts as one line. A word is a maximal run of non-whitespace bytes; whitespace is space (32), tab (9) and newline (10). The byte count is the input length.
2. **`head [path]`** prints the first 10 lines verbatim (each line including its trailing `\n`); fewer than 10 lines prints the whole input; a trailing unterminated line is printed as-is.
3. **`tail [path]`** prints the last 10 lines verbatim. Because the input is bounded by 16384 bytes, `tail` buffers the whole input and emits from the start of the 10th-from-last line. When the input is a file, `tail` reuses `g_stdin_buf` as its read buffer (no piped stdin is consumed when a path is present); when the input is piped stdin, `g_stdin_buf` already holds it and `tail` scans it in place. `wc` and `head` stream the file cluster by cluster without a second buffer.

4. **Composition.** `wc`/`head`/`tail` emit through `kputc`, so they compose for free with the existing `|` operator (as any stage) and with `>`/`>>` on the final command. Examples: `echo hello world | wc` prints `1 2 12`; `ls / | wc` prints `3 3 35`; `echo hi | wc > /COUNT.TXT` writes `1 1 3` to `/COUNT.TXT`.

5. **Stable messages.** `wc: missing input`, `head: missing input`, `tail: missing input`; `wc: file not found`, `head: file not found`, `tail: file not found`. The `>`/`>>` path/messages, the bare-`cat` message and the `matum> ` prompt are unchanged.

## 3. Consequences

Positive:

- Three deterministic stdin consumers that also read files; both the file and the pipeline forms are covered by one new boot check.
- No new global buffer (reuse `g_stdin_buf`), so no extra BSS beyond the existing 16384 bytes; `wc`/`head` stream the file directly.

Negative and accepted trade-offs:

- The kernel grows (three new commands plus a decimal formatter), so the floppy golden hash moves with the kernel bytes (INV-08); the root image and its hash are unchanged.
- `wc`'s word rule is the simple whitespace split, not the full POSIX rule; `head`/`tail` have no count flag.
- `>`/`>>` in a non-final stage and a general streaming stdin abstraction stay deferred (ADR-0019 §5).

Obligations created by this decision:

- Add `FR-21` (recorded `Not started` in [`../requirements.md`](../requirements.md) and [`../traceability.md`](../traceability.md) during planning) and move it to `Implemented` when the batch lands.
- Update [`../high-level-design.md`](../high-level-design.md) §1/§6/§22 (a new stdin-consumer section), [`../glossary.md`](../glossary.md) (update the `pipe`/`stdin` definitions and add `wc`/`head`/`tail`), [`../testing.md`](../testing.md) §3 (a new `stdin_consumers` boot check), [`../plan/roadmap.md`](../plan/roadmap.md) (P14), [`../development-status.md`](../development-status.md) and [`../../tracking/development-log.md`](../../tracking/development-log.md).
- Regenerate `tools/golden-images.sha256` (floppy only) and the derived `.ai` indexes / `context-map.md`; keep INV-05 (no new runtime or script dependency).

## 4. Alternatives considered

| Alternative | Why it was rejected |
| --- | --- |
| A general streaming stdin abstraction first (a uniform "read one byte from file-or-stdin" API) | Deferred: `wc`/`head`/`tail` are small enough to read the cluster chain or `g_stdin_buf` directly, and the abstraction stays on the ADR-0019 §5 deferred list. |
| `head`/`tail` with `-n`/`-l`/`-c` flags | Rejected: flags add parsing surface for no current need; the fixed 10-line default matches POSIX and the tests. |
| `tail` by re-reading the file twice (two-pass) instead of buffering | Rejected: buffering into the existing 16384-byte buffer is simpler given the hard four-cluster input cap. |
| `wc` with the full POSIX word rule | Rejected: the simple whitespace split is sufficient and deterministic for the current fixtures. |

## 5. Review triggers

- Revisit when a general streaming stdin abstraction is introduced (ADR-0019 §5), `>`/`>>` in a non-final stage is added, input larger than 16384 bytes must stream (a true streaming `tail`), or count/lines/bytes flags are wanted.
