---
title: Shell variable assignment accepts a variable reference
adr_id: ADR-0028
version: 0.2
status: Accepted
owner: funnyddq
last_reviewed: 2027-01-01
deciders: funnyddq
date: 2026-12-22
category: adr
source_of_truth: false
---

# ADR-0028 Shell variable assignment accepts a variable reference

## 1. Context

ADR-0025 narrowed the assignment right-hand side to exactly two legal forms: a double-quoted string (`$a = "OK"`, empty allowed, no escapes) or a bare non-empty decimal literal (`$a = 1`); anything else prints `set: expected quoted value` and does not assign. As a result the obviously useful `$b = $a` — copying one user variable to another — was rejected, because `$a` is neither a quoted string nor a decimal literal. Copying values between variables is a basic shell expectation, and the shell already has all the machinery to resolve a `$`-prefixed name: `shell_expand` resolves `$name`, `$PWD` and `$env:NAME` for output expansion, and the assignment path already reads from four distinct value sources through its `vsrc` pointer.

## 2. Decision

1. **Third right-hand-side form.** `$name = <reference>` gains a `$`-prefixed variable reference as a legal right-hand side. The reference is resolved exactly like `shell_expand`: `$env:NAME` via `env_lookup`, `$PWD` via `g_cwd_path`, and any other `$name` via `var_find` in the 16-slot user table.
2. **Copy semantics.** The resolved value is copied verbatim into the target slot, sharing one code path with the string and literal forms through the `vsrc` source pointer and `str_len_raw` for the length. The source may be the command buffer itself, the environment table, the CWD path, or the variable table.
3. **Undefined reference.** A reference whose name is not found prints `var: not found` and assigns nothing, reusing the message `shell_expand` already emits for an unknown variable.
4. **Read-only targets unchanged.** Assigning to `$PWD` or any `$env:NAME` on the left still prints `set: read-only`. The read-only check runs before the value is interpreted, so `$PWD = $x` is rejected regardless of the new form.
5. **Trailing junk still rejected.** A reference must be followed only by spaces or end-of-line; trailing characters still print `set: expected quoted value` and assign nothing, matching ADR-0025.

## 3. Consequences

Positive:

- `$b = $a`, `$c = $n` (copying a numeric variable), `$d = $PWD` and `$os = $env:OS` all now work, removing a surprising rejection of a basic operation.
- The change reuses the existing resolution logic and messages, so the syntax stays consistent with output expansion.

Negative and accepted trade-offs:

- The right-hand side is no longer strictly two forms; the grammar is now string, decimal literal, or variable reference. Tooling and documentation that enumerated the forms must be updated.
- The kernel binary grows slightly, so the floppy golden hash moves (INV-08); the root image and its hash are unchanged.

Obligations created by this decision:

- Amend `../requirements.md` FR-23 and its acceptance row in `../traceability.md`; update `../high-level-design.md` §24, `../testing.md`, `../getting-started.md`, `../glossary.md`, `../plan/roadmap.md` P16, `../development-status.md` and `../../tracking/development-log.md`; regenerate `../context-map.md`.
- Register this ADR in `README.md`; regenerate `tools/golden-images.sha256` (floppy only).

## 4. Alternatives considered

- **Keep two forms and document the limitation.** Rejected: rejecting `$b = $a` is a surprising gap for a shell, and the resolution machinery already exists.
- **Expand the reference in place before assignment.** Rejected: would duplicate `shell_expand` and risk reordering relative to the read-only check.
- **Accept any bare token as a raw string.** Rejected by ADR-0025 and still undesirable: it silently changes the meaning of typos and trailing junk.
- **A dedicated assignment-only resolver.** Rejected: the existing `env_lookup`/`var_find`/`g_cwd_path` path is already sufficient and keeps behavior identical to `shell_expand`.
