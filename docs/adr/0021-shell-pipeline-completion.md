---
title: Shell pipeline completion: non-final `>`/`>>` redirection and a streaming stdin abstraction
adr_id: ADR-0021
version: 0.3
status: Accepted
owner: funnyddq
last_reviewed: 2027-01-01
deciders: funnyddq
date: 2026-12-21
category: adr
source_of_truth: false
---

# ADR-0021 Shell pipeline completion: non-final `>`/`>>` redirection and a streaming stdin abstraction

## 1. Context

ADR-0019 delivered the chained `|` operator composed with `>`/`>>` on the final stage (TC-019), and ADR-0020 delivered the stdin consumers `wc`/`head`/`tail` (TC-020). Two items remain on ADR-0019 §5's deferred list:

1. `>`/`>>` in a non-final stage (POSIX `a > f | b`).
2. A general streaming stdin abstraction.

The owner has decided to continue from ADR-0019 §5 now, rather than wait on the external Matum `x64-freestanding` Linux/macOS port (which unblocks only NFR-04), and to plan both items together.

## 2. Decision

### Decision 1 — non-final `>`/`>>` redirection (L2, user-visible)

1. **Parse.** The shell no longer rejects `>` (62) in a non-final stage. The stable message `pipeline: unsupported` is retired (no trigger remains); `pipeline: missing command` (empty stage) and the existing `>`/`>>` messages are unchanged.
2. **Semantics (POSIX).** `a > f | b` redirects `a`'s stdout to file `f` and feeds empty (zero-byte) stdin to `b`; `a >> f | b` appends. A non-final stage that carries `>`/`>>` still receives the previous stage's piped stdin, but its own stdout goes to the file, so the next stage reads EOF.
3. **Flow.** For a non-final stage, if it contains `>` the shell runs the existing `shell_exec_one()` redirection path (capture the stage's stdout, then `fat32_write_file`/`fat32_append_file`, printing `write ok`/`append ok`/stable messages to the console) and then sets `g_stdin_len = 0; g_stdin_active = 1` so the next stage reads empty stdin. A non-final stage without `>` keeps the existing capture + double-buffer hand-off. The final stage and a bare `>`/`>>` are unchanged.

### Decision 2 — a general streaming stdin abstraction (L1 refactor, keeps contracts)

1. **One byte-reader.** Introduce a single `stdin_getc()` that returns the next input byte (0..255) or `-1` (EOF) from a source selector: none, buffer, or file. The buffer source indexes `g_stdin_buf`; the file source walks the FAT32 cluster chain through `g_ata_buf` (no second full-size buffer).
2. **Consumers share it.** Refactor `cmd_cat`/`cmd_wc`/`cmd_head`/`cmd_tail` to consume through `stdin_getc()`, replacing each command's dual file-vs-buffer branch with one read path. `tail` still buffers the whole input to emit the last 10 lines.
3. **Byte bounds preserved.** `cat`/`wc`/`head` keep reading the whole file; `tail` keeps its 16384-byte buffer cap. No observable output change for any existing `stdin_consumers` or `shell_pipeline` case.

## 3. Consequences

Positive:

- Completes the ADR-0019 §5 pipeline extension; redirection now composes with `|` at any stage with POSIX semantics.
- The four stdin consumers share one read path, removing duplicated cluster-chain/buffer branches.

Negative and accepted trade-offs:

- The kernel grows, so the floppy golden hash moves with the kernel bytes (INV-08); the root image and its hash are unchanged.
- `pipeline: unsupported` is retired (a stable shell message is removed).
- FR-20's "a `>`/`>>` in a non-final stage ... rejected" clause is amended: the rejection no longer applies, and the behavior moves to FR-22.

Obligations created by this decision:

- Add `FR-22` (recorded `Not started` in [`../requirements.md`](../requirements.md) and [`../traceability.md`](../traceability.md) during planning) and move it to `Implemented` when the batch lands; amend FR-20's acceptance (drop the `echo a | b > c | d` → `pipeline: unsupported` case).
- Update [`../high-level-design.md`](../high-level-design.md) §1/§6/§23 (a new pipeline-completion section), [`../glossary.md`](../glossary.md) (add `streaming stdin`, update `pipe`/`stdin`), [`../testing.md`](../testing.md) §3 (a new `pipeline_redirect` boot check), [`../plan/roadmap.md`](../plan/roadmap.md) (P15), [`../development-status.md`](../development-status.md) and [`../../tracking/development-log.md`](../../tracking/development-log.md).
- Regenerate `tools/golden-images.sha256` (floppy only) and the derived `.ai` indexes / `context-map.md`; keep INV-05 (no new runtime or script dependency).

## 4. Alternatives considered

| Alternative | Why it was rejected |
| --- | --- |
| Wait for the Matum `x64-freestanding` Linux/macOS port first | Rejected by the owner: that port unblocks NFR-04 only, and the pipeline extension can proceed now. |
| Implement non-final redirection alone and defer the streaming abstraction | Rejected: the owner asked to plan both together, and the abstraction removes the now-repeated file/buffer branches in four consumers. |
| A true concurrent streaming model (producer/consumer overlap) | Rejected: the kernel is single-threaded; ADR-0019 already chose the double-buffer hand-off. |
| Keep `pipeline: unsupported` for some remaining case | Rejected: after this decision no stage/operator combination is unsupported, so the message has no trigger. |

## 5. Review triggers

- Revisit when input larger than 16384 bytes must stream (a true streaming `tail`), or when a producer/consumer overlap model becomes possible under multitasking.
