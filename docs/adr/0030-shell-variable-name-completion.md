---
title: Shell variable-name Tab completion
adr_id: ADR-0030
version: 0.2
status: Accepted
owner: funnyddq
last_reviewed: 2027-01-01
deciders: funnyddq
date: 2026-12-23
category: adr
source_of_truth: false
---

# ADR-0030: Shell variable-name Tab completion

## 1. Context

ADR-0027 gave the shell line editor Tab completion and ADR-0029 extended it to built-in command names, but variable-name completion was explicitly deferred in both (ADR-0027 §5, ADR-0029 §4) and in roadmap P18. Users still type every `$name` reference in full, even though the shell already knows the complete set of variable names: the read-only `$PWD` built-in, the three read-only `$env:` entries (`OS`/`ARCH`/`SHELL`) resolved by `env_lookup`, and the ≤16 user variables stored in `g_var_name`. Variable resolution (`shell_expand`/`var_find`/`env_lookup`) is case-sensitive byte-wise, so completion can agree exactly with what `shell_preprocess` will later expand.

## 2. Decision

1. **Trigger.** On Tab, `shell_tab_complete` already computes `name_start` (the offset just after the last space, advanced past the final `/` when one is present) and `name_n` (the token length). A new check runs first: when `name_n >= 1` and the byte at `name_start` is `$` (36), variable-name completion runs; otherwise the existing command-position and directory/file branches are unchanged. Because `name_start` points at the first byte of the current name component, this catches `$`-prefixed tokens at the start of a line and after a space.

2. **Candidate set.** A new `shell_var_collect(prefix, prefix_len)` fills the existing fixed completion tables (`g_comp_names`/`g_comp_len`/`g_comp_is_dir`/`g_comp_count`) with the `$`-prefixed names of every variable the shell can resolve: `$PWD`, `$env:OS`, `$env:ARCH`, `$env:SHELL` (the read-only built-ins, drawn from the same names `shell_expand` resolves — `$PWD` via `g_cwd_path`, `$env:*` via `env_lookup`), plus `$<name>` for each of the ≤16 user variables in `g_var_name`. Candidates are stored with the leading `$` so the shared completion paths append only the bytes after the typed prefix.

3. **Matching.** Matching is case-sensitive byte-wise, identical to `var_find`/`env_lookup`/`shell_expand`, so completion never suggests a variable the shell would then reject. The typed token's leading `$` matches each candidate's first byte; the remaining name bytes are compared against the built-in list and the user table.

4. **Completion behavior.** The single-match, common-prefix and candidate-list code paths in `shell_tab_complete` are shared unchanged. A single match is completed in place with no trailing `/`; multiple matches first extend the longest common prefix, then list the candidates one per line and redraw the prompt plus the unmodified line; no candidate leaves the line unchanged.

5. **Limits.** The existing 32-entry hard cap is reused (the candidate set is at most 4 built-ins + 16 user variables = 20, so it can never reach the cap on its own). The 120-byte command-buffer guard is respected exactly as in ADR-0027/ADR-0029. Variable completion never writes the directory, allocates clusters, changes the current directory or mutates the variable table.

## 3. Consequences

Positive:

- `$name`/`$PWD`/`$env:` references complete on Tab, removing the need to remember or retype variable names.
- Completion draws from the same resolution sources (`g_var_name`, `env_lookup`, `g_cwd_path`) as expansion, so completion cannot drift from what the shell resolves.
- Reuses the fixed completion tables and the shared single-match/common-prefix/list logic; a small, self-contained addition.

Negative:

- The kernel binary grows slightly (the built-in candidate list plus `shell_var_collect` and the `$` trigger), so the floppy golden hash moves (INV-08); the root image and its hash are unchanged.
- Variable completion is case-sensitive, matching resolution; case-insensitive matching remains deferred.
- Completion of `$PWD`/`$env:` reflects names only; the values are not completed.

Obligations:

- Add FR-27 in `requirements.md` and its acceptance row in `traceability.md`; update `high-level-design.md` (new §28), `testing.md`, `getting-started.md`, `glossary.md`, roadmap P19, `development-status.md`, `tracking/development-log.md`; regenerate `context-map.md`.
- Register this ADR in `docs/adr/README.md`; regenerate `golden-images.sha256` (floppy hash only) at implementation time.

## 4. Alternatives considered

| Alternative | Why rejected |
| --- | --- |
| Complete variables by reusing the directory walk | Rejected: variable names are kernel table data, not filesystem entries; mixing sources would complicate `shell_complete_collect` and could collide with file names. |
| A generic pluggable completion dictionary covering commands and variables | Rejected: commands and variables have different sources and prefixes; a unified framework is over-engineering for two small fixed lists. |
| Case-insensitive variable matching | Rejected: `var_find`/`env_lookup`/`shell_expand` resolve case-sensitively, so case-folding completion would suggest variables the shell would then reject. |
| Also complete values (`$name` → its value) | Rejected: completion completes the reference (the name), not the resolved value; value completion would be ambiguous and is out of scope. |
| Leave variable-name completion out and document the limitation | Rejected: this is the remaining deferred item from P18 and the machinery already exists. |

## 5. Review triggers

Revisit when the `$env:` namespace or `$PWD` semantics change (a new/removed read-only variable must update the built-in candidate list), when case-insensitive completion is wanted, or when the shell moves to a user-mode process with a full line editor.
