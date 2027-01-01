---
title: Shell variable assignment requires double-quoted strings (numeric literals unquoted)
adr_id: ADR-0025
version: 0.3
status: Accepted
owner: funnyddq
last_reviewed: 2027-01-01
deciders: funnyddq
date: 2026-12-22
category: adr
source_of_truth: false
---

# ADR-0025 Shell variable assignment requires double-quoted strings (numeric literals unquoted)

> **Amended by [ADR-0028](0028-shell-assignment-variable-reference.md)**: the right-hand side gains a third legal form — a `$`-prefixed variable reference (`$b = $a`, `$b = $PWD`, `$b = $env:OS`) resolved exactly like `shell_expand` (`var_find`/`env_lookup`, `$PWD` via `g_cwd_path`) and copied verbatim; an undefined reference prints `var: not found` and assigns nothing. Decision 3 is relaxed accordingly — a reference that resolves is no longer "anything else". The quoted-string and numeric-literal forms, the `set: expected quoted value` handling of trailing junk, and the read-only semantics are unchanged.

## 1. Context

ADR-0022 Decision 2 §1 defines shell-variable assignment as `$name = value`, where `value` is every byte after `=` to end of line (leading spaces skipped). The owner now wants assignment values to be explicit: a string value must be a double-quoted literal (`$a = "OK"`), while a bare numeric literal stays unquoted (`$a = 1`). This makes the value boundary visible and stops `$a = OK` from silently capturing trailing text.

This is a language-visible syntax change (L2) that amends ADR-0022 Decision 2 §1. `$PWD`/`$env:` read-only semantics, expansion, the prompt, `pwd`/`exit` and the fixed 16-entry table are unchanged.

## 2. Decision

1. **String values are double-quoted.** A user-variable assignment `$name = "value"` stores the bytes between the two double quotes (without the quotes). The value may be empty (`$a = ""`). There is no escape mechanism: the first `"` after `=` starts the value and the next `"` terminates it.
2. **Numeric literals are unquoted.** An assignment whose right-hand side is a non-empty run of ASCII decimal digits (`0`-`9`) and nothing else stores that digit text directly (`$a = 1` stores `1`). Values are stored as opaque text, so the digit rule is purely syntactic; there is no numeric type and no numeric validation beyond the character class.
3. **Anything else is rejected.** A right-hand side that is neither a double-quoted string nor a numeric literal prints the stable message `set: expected quoted value` and does not assign. This covers: an unquoted non-numeric value (`$a = OK`), an unterminated string (`$a = "OK`), trailing non-space bytes after the closing quote (`$a = "OK"x`) or after a numeric literal (`$a = 1x`), and a missing value (`$a =`). Trailing spaces after a valid value are allowed.
4. **Read-only and expansion are unchanged.** The `$PWD`/`$env:` read-only checks still run before the `=`/value parse, so `$PWD = "x"`, `$PWD = 1` and `$env:OS = "x"` still print `set: read-only`. Expansion (`shell_expand`) is unchanged; a quoted value is still expanded before the `|`/`>`/`>>` split (the ADR-0022 §3 limitation is unchanged).

## 3. Consequences

Positive:

- The value boundary is explicit: `$a = "hello world"` preserves spaces, and `$a = OK` no longer silently captures trailing text.
- Numeric literals keep the terse `$a = 1` form.

Negative and accepted trade-offs:

- FR-23's acceptance markers change (`$x = hello` -> `$x = "hello"`, plus numeric/empty/negative cases), so the `shell_vars`/`shell_var_table_full` boot checks move.
- A new stable message `set: expected quoted value` joins the machine-visible console interface (tests and documentation update together).
- The kernel grows a small right-hand-side parser, so the floppy golden hash moves (INV-08); the root image and its hash are unchanged (no new fixture).
- Negative/float/hex numbers (`-1`, `1.5`, `0x1F`) are not numeric literals and must be quoted; a value cannot contain a double quote (no escapes). Both are documented limitations.

Obligations created by this decision:

- Amend FR-23 in `../requirements.md` and its acceptance row in `../traceability.md`; update `../high-level-design.md` §24, `../testing.md`, `../getting-started.md`, `../glossary.md`, `../plan/roadmap.md` P16, `../development-status.md` and `../../tracking/development-log.md`; regenerate `../context-map.md`.
- Register this ADR in `README.md`; add an amendment note to `0022-shell-variables-hermes-prompt.md`; regenerate `tools/golden-images.sha256` (floppy only).

## 4. Alternatives considered

| Alternative | Why it was rejected |
| --- | --- |
| Require double quotes for every value, including numbers (`$a = "1"`) | Rejected by the owner, who wants bare numeric literals (`$a = 1`). |
| Keep the old unquoted-to-end-of-line value (no change) | Rejected: the owner asked for the value boundary to be explicit. |
| Allow unquoted values that contain no whitespace (`$a = OK`) | Rejected: it blurs the string/number boundary and defeats the explicit-quote rule. |
| Add `\` escapes and line continuation inside quotes | Rejected: out of scope; the shell has no escape mechanism and values rarely need embedded quotes. |
| A distinct message for unterminated versus trailing-junk cases | Rejected: one stable `set: expected quoted value` keeps the console interface minimal. |

## 5. Review triggers

- Revisit if the shell gains a numeric type (then `$a = 1` should parse and validate as a number), if negative/float/hex literals are wanted, or if values need embedded double quotes (escape support).
