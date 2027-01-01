---
card_id: TC-025
title: Shell variable assignment requires double-quoted strings (numeric literals unquoted)
level: L2
status: Done
owner: funnyddq
created: 2026-12-22
related_adr: [ADR-0025]
related_inv: [INV-02, INV-05, INV-08]
---

# TC-025 Shell variable assignment requires double-quoted strings (numeric literals unquoted)

## Goal

Change user-variable assignment so a string value must be a double-quoted literal (`$a = "OK"`) and a bare non-empty decimal digit literal stays unquoted (`$a = 1`); any other right-hand side prints `set: expected quoted value` and does not assign. `$PWD`/`$env:` read-only checks, `$name` expansion, the prompt and the fixed 16-slot table are unchanged.

## Basis

- Decision: [`docs/adr/0025-shell-assignment-quoted-strings.md`](../../docs/adr/0025-shell-assignment-quoted-strings.md) (`Accepted`, L2), which amends ADR-0022 Decision 2 point 1 (the `$name = value` syntax).
- Amendment note: [`docs/adr/0022-shell-variables-hermes-prompt.md`](../../docs/adr/0022-shell-variables-hermes-prompt.md) (names ADR-0025 at the top; stays `Accepted`).
- Requirements: `FR-23` acceptance markers in [`docs/requirements.md`](../../docs/requirements.md); test acceptance rows in [`docs/traceability.md`](../../docs/traceability.md).
- Invariants: INV-08 (the floppy golden hash moves with the kernel bytes; the root image and its hash are unchanged), INV-05 (Python 3 standard library only), INV-02 (the golden hash is regenerated, never hand-edited).

## Change Level and Rationale

L2. This is a language-visible shell syntax change: the assignment value now has two legal forms (quoted string or bare decimal literal) and anything else produces a new stable console message `set: expected quoted value`. The `$PWD`/`$env:` read-only behavior, expansion, the prompt, `pwd`/`exit` and the 16-slot table are unchanged. ADR-0025 must be `Accepted` and this card `Confirmed` before code.

## Design Proposal (mandatory before coding)

1. **Change points and files**:
   - `kernel/kernel.mtm`: `shell_assign` replaces the "value = rest of line" step with a right-hand-side classifier (quoted / numeric / error) and a shared store path.
   - `tools/build_os.py`: Boot 13 `shell_vars` and Boot 14 `shell_var_table_full` move every assignment to the quoted/numeric form and add negative cases.
   - `tools/golden-images.sha256`: regenerate the floppy hash; the root hash is unchanged.
   - `docs/adr/0025-shell-assignment-quoted-strings.md` (new, `Accepted`), `docs/adr/0022-shell-variables-hermes-prompt.md` (amendment note), `docs/adr/README.md` (index row).
   - `docs/requirements.md` (FR-23), `docs/traceability.md`, `docs/high-level-design.md` §24, `docs/testing.md`, `docs/getting-started.md`, `docs/glossary.md`, `docs/plan/roadmap.md` (P16), `docs/development-status.md`, `docs/development-log.md`.
   - `.ai/task-cards/TC-025-*.md`, `.ai/task-cards/INDEX.md` (regenerated), `.ai/sessions/SESSION-*.md`, `.ai/sessions/INDEX.md` (regenerated), `docs/context-map.md` (regenerated).

2. **Approach**: after `vstart` (the first non-space byte after `=`), classify the right-hand side. If it is `"` (0x22), scan for the next `"`; the bytes in between are the value (possibly empty); after the closing `"`, skip spaces and require end-of-line, else error. Otherwise take the run of non-space bytes; if it is non-empty and every byte is an ASCII decimal digit (0x30-0x39), it is the numeric value; else error. On error print `set: expected quoted value` and return without assigning. On success fall through to the existing `var_find`/table store code (value NUL-terminated, at most 63 bytes); only the vstart-to-value computation changes.

3. **Compatibility and impact**: the old silent `$a = hello` form is removed; FR-23's markers and Boot 13/14 cases move to `$x = "hello"` / `$v{i} = "x"` / `$n = 42`; the new `set: expected quoted value` joins the console contract. `$PWD = x` and `$env:OS = x` still print `set: read-only` (the read-only checks run before value parsing). Expansion and the `|`/`>`/`>>` split are unchanged. Only the floppy golden hash moves (INV-08); no new dependency (INV-05).

4. **Rejected alternatives and why**: require quotes for every value including numbers (`$a = "1"`) — rejected by the owner; keep the old unquoted-to-end-of-line value — rejected (the owner wants an explicit boundary); allow unquoted whitespace-free values (`$a = OK`) — rejected (blurs the string/number boundary); add `\` escapes in quotes — rejected (out of scope). All in ADR-0025 §4.

5. **Verification method**: existing boot checks `shell_vars` and `shell_var_table_full` with updated markers; expected values come from the ADR-0025 grammar (quoted value, numeric literal, `set: expected quoted value`) and the unchanged read-only/table-full semantics.

## Files Allowed to Change (whitelist)

- `kernel/kernel.mtm`
- `tools/build_os.py`, `tools/golden-images.sha256` (regenerated floppy hash)
- `docs/adr/0025-shell-assignment-quoted-strings.md` (new), `docs/adr/0022-shell-variables-hermes-prompt.md` (amendment note), `docs/adr/README.md`
- `docs/requirements.md`, `docs/traceability.md`, `docs/high-level-design.md`, `docs/testing.md`, `docs/getting-started.md`, `docs/glossary.md`, `docs/plan/roadmap.md`, `docs/development-status.md`, `docs/development-log.md`, `docs/context-map.md` (regenerated)
- `.ai/task-cards/TC-025-*.md`, `.ai/task-cards/INDEX.md` (regenerated), `.ai/sessions/SESSION-*.md`, `.ai/sessions/INDEX.md` (regenerated)

## Explicitly Forbidden

- Changing the `$PWD`/`$env:` read-only semantics or the `set: read-only` / `var: not found` messages
- Changing `$name` expansion or the `|`/`>`/`>>` split
- Changing the prompt, `pwd`/`exit`, or the 16-slot table (`var: table full`)
- Adding third-party runtime or script dependencies (INV-05)
- Hand-editing generated artifacts (INV-02)
- Writing implementation code before ADR-0025 is `Accepted` and this card is `Confirmed`

## Test Plan

- Tests modified: `tools/build_os.py` — Boot 13 `shell_vars`: `$x = hello` -> `$x = "hello"` (echo stays `hello`), add `$n = 42` (echo `42`), `$e = ""` (silent success), and the negatives `$bad = OK` and `$u = "oops` (each `set: expected quoted value`); keep `$PWD = x` / `$env:OS = x` (`set: read-only`) and the two `var: not found` cases. Boot 14 `shell_var_table_full`: `$v{i} = x` -> `$v{i} = "x"` and `$v16 = x` -> `$v16 = "x"` (the `var: table full` marker stays).
- Red-phase command and expected failure: `python tools/build_os.py` after the marker swap but before the kernel change -> `$x = "hello"` stores the literal bytes `"hello"` so `echo $x` prints `"hello"` (the `hello\n` assertion fails), and `$bad = OK` succeeds silently so `set: expected quoted value` is absent (the count assertion fails).
- Failure paths: `$bad = OK` and `$u = "oops` each print `set: expected quoted value`; `$x = "hello"` echoes `hello`; `$n = 42` echoes `42`; `$PWD = x` / `$env:OS = x` stay `set: read-only`; the 17th name stays `var: table full`.

## Acceptance

- [x] Red phase observed and recorded
- [x] Green phase observed and recorded
- [x] Verification row from AGENTS.md §2.2 applied
- [x] Generated artifacts regenerated and checked
- [x] Controlled documents bumped once
- [x] Commit message carries a type prefix and an anchor
- [x] No new compiler warnings

## Documents to Sync

- [x] docs/requirements.md (FR-23), docs/traceability.md
- [x] docs/high-level-design.md §24, docs/testing.md, docs/getting-started.md, docs/glossary.md, docs/plan/roadmap.md (P16)
- [x] docs/development-status.md, docs/development-log.md, docs/context-map.md (regenerated)
- [x] docs/adr/0025-shell-assignment-quoted-strings.md (`Accepted`), docs/adr/0022-shell-variables-hermes-prompt.md (amendment note), docs/adr/README.md
- [x] `.ai` card/index/session

## Actual Changes / Deviations (fill in when done)

- `kernel/kernel.mtm` `shell_assign`: replaced the "value = rest of line" step with a right-hand-side classifier — a leading `"` scans for the next `"` (value = bytes in between, empty allowed, trailing spaces only); a non-quote run must be non-empty ASCII decimal digits; anything else prints `set: expected quoted value` and returns. `$PWD`/`$env:` read-only checks still run first; `var_find`/table store unchanged.
- `tools/build_os.py`: Boot 13 `$x = hello` -> `$x = "hello"`, added `$n = 42` (echo `42`), `$e = ""` (silent), `$bad = OK` / `$u = "oops` (each `set: expected quoted value`, asserted count 2); Boot 14 `$v{i} = x` -> `$v{i} = "x"`, `$v16 = x` -> `$v16 = "x"`.
- `tools/golden-images.sha256`: floppy hash regenerated to `df976451…ccc2b7`; root hash unchanged (INV-08).
- Documents bumped once as listed; generated artifacts (indexes, `context-map.md`) regenerated.
- No deviations from the proposal.
