---
card_id: TC-028
title: Shell variable assignment accepts a variable reference
level: L2
status: Done
owner: funnyddq
created: 2026-12-22
related_adr: [ADR-0028]
related_inv: [INV-02, INV-05, INV-08]
---

# TC-028 Shell variable assignment accepts a variable reference

## Goal

Allow the assignment right-hand side to be a `$`-prefixed variable reference, so `$b = $a`, `$c = $n`, `$d = $PWD` and `$os = $env:OS` copy an existing value verbatim into a user variable. An undefined reference prints `var: not found` and assigns nothing; the quoted-string and decimal-literal forms and the read-only semantics of ADR-0025 are unchanged.

## Basis

- Decision: [`docs/adr/0028-shell-assignment-variable-reference.md`](../../docs/adr/0028-shell-assignment-variable-reference.md) (`Accepted`, L2).
- Requirements: `FR-23` in [`docs/requirements.md`](../../docs/requirements.md); acceptance row in [`docs/traceability.md`](../../docs/traceability.md).
- Invariants: INV-08 (the floppy golden hash moves with the kernel bytes; the root image and its hash are unchanged), INV-05 (Python 3 standard library only), INV-02 (the golden hash is regenerated, never hand-edited).

## Change Level and Rationale

L2. This extends a user-visible shell syntax. ADR-0028 must be `Accepted` and this card `Confirmed` before code.

## Design Proposal (mandatory before coding)

1. **Change points and files**:
   - `kernel/kernel.mtm`: `shell_assign` gains a `$`-prefixed right-hand-side branch that scans the reference name, resolves `$env:NAME` via `env_lookup`, `$PWD` via `g_cwd_path`, and otherwise `var_find`; the value is copied verbatim through a `vsrc` source pointer and measured with `str_len_raw`. An undefined reference prints `var: not found` and assigns nothing; trailing junk prints `set: expected quoted value`.
   - `tools/build_os.py`: Boot 13 `shell_vars` gains the reference cases and the `var: not found` count moves 2 -> 3.
   - `tools/golden-images.sha256`: regenerate the floppy hash; root hash unchanged.
   - `docs/adr/0028-shell-assignment-variable-reference.md` (new), `docs/adr/README.md` (index row), amendment notes in `0022`/`0025`.
   - `docs/requirements.md` (FR-23), `docs/traceability.md`, `docs/high-level-design.md` §24, `docs/testing.md`, `docs/getting-started.md`, `docs/glossary.md`, `docs/plan/roadmap.md` (P16), `docs/development-status.md`, `docs/development-log.md`, `docs/context-map.md` (regenerated).
   - `.ai/task-cards/TC-028-*.md`, `.ai/task-cards/INDEX.md` (regenerated), `.ai/sessions/SESSION-20261222-05.md`, `.ai/sessions/INDEX.md` (regenerated).

2. **Approach**: `shell_assign` detects a `$` (0x24) as the first byte of the value, scans the reference name, and checks the `$env:` prefix before falling back to `var_find`; `$PWD` resolves through `g_cwd_path`. The resolved source pointer is stored in the existing `vsrc`, and the copy loop reads through `dereference(vsrc + offset)`; the value length comes from `str_len_raw(vsrc)`. The read-only check for the left-hand side runs before the value is interpreted, and the branch requires the reference to be followed only by spaces or end-of-line.

3. **Compatibility and impact**: the quoted-string and decimal-literal forms are unchanged; `$b = $a` flips from `set: expected quoted value` to a silent assignment. The floppy golden hash moves with the kernel bytes (INV-08); the root hash is unchanged.

4. **Rejected alternatives and why**: expanding the reference in place before assignment (duplicates `shell_expand`), accepting any bare token as a raw string (ADR-0025, typo hazard), a dedicated assignment-only resolver (redundant) — all rejected in ADR-0028 §4.

5. **Verification method**: extend Boot 13 `shell_vars` with `$b = $x`/`echo $b` (`hello`), `$c = $n`/`echo $c` (`42`), `$d = $PWD`/`echo $d` (`/home/root`), `$os = $env:OS`/`echo $os` (`Matum x64 OS`), and `$miss = $nope` (`var: not found`). `halt` ends the round.

## Files Allowed to Change (whitelist)

- `kernel/kernel.mtm`
- `tools/build_os.py`, `tools/golden-images.sha256` (regenerated floppy hash)
- `docs/adr/0028-shell-assignment-variable-reference.md` (new), `docs/adr/README.md`, amendment notes in `docs/adr/0022-*.md` and `docs/adr/0025-*.md`
- `docs/requirements.md`, `docs/traceability.md`, `docs/high-level-design.md`, `docs/testing.md`, `docs/getting-started.md`, `docs/glossary.md`, `docs/plan/roadmap.md`, `docs/development-status.md`, `docs/development-log.md`, `docs/context-map.md` (regenerated)
- `.ai/task-cards/TC-028-*.md`, `.ai/task-cards/INDEX.md` (regenerated), `.ai/sessions/SESSION-20261222-05.md`, `.ai/sessions/INDEX.md` (regenerated)

## Explicitly Forbidden

- Changing the quoted-string or decimal-literal forms, the `set: expected quoted value` handling of trailing junk, or the read-only semantics
- Expanding references for output (`echo`) differently than today
- Exceeding the 16-slot variable table or the 63-byte value limit
- Adding third-party runtime or script dependencies (INV-05)
- Hand-editing generated artifacts (INV-02)
- Writing implementation code before ADR-0028 is `Accepted` and this card is `Confirmed`

## Test Plan

- New cases folded into Boot 13 `shell_vars` (sequence above). Existing 30 checks unchanged and still green.
- Red-phase command and expected failure: run the new check against the current kernel -> `$b = $x` prints `set: expected quoted value`, so the `hello` marker is absent and the check fails.
- Failure paths: `$miss = $nope` prints `var: not found`; a reference with trailing junk prints `set: expected quoted value`; a reference to a `$PWD`/`$env:` target still prints `set: read-only`.

## Acceptance

- [x] Red phase observed and recorded
- [x] Green phase observed and recorded
- [x] Verification row from AGENTS.md section 2.2 applied
- [x] Generated artifacts regenerated and checked
- [x] Controlled documents bumped once
- [x] Commit message carries a type prefix and an anchor
- [x] No new compiler warnings

## Documents to Sync

- [x] docs/requirements.md (FR-23)
- [x] docs/traceability.md
- [x] docs/high-level-design.md §24
- [x] docs/testing.md
- [x] docs/getting-started.md
- [x] docs/glossary.md
- [x] docs/plan/roadmap.md P16
- [x] docs/development-status.md
- [x] docs/development-log.md
- [x] docs/adr/README.md
- [x] docs/context-map.md (regenerated)
- [x] .ai/task-cards/INDEX.md (regenerated)
- [x] .ai/sessions/INDEX.md (regenerated)
