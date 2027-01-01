---
title: Shell command-name Tab completion
adr_id: ADR-0029
version: 0.2
status: Accepted
owner: funnyddq
last_reviewed: 2027-01-01
deciders: funnyddq
date: 2026-12-22
category: adr
source_of_truth: false
---

# ADR-0029 Shell command-name Tab completion

## 1. Context

ADR-0027 gave the shell line editor Tab completion, but scoped it to directory and file names only: `shell_tab_complete` always splits the last whitespace-delimited token at its final `/` and walks a directory with the `vfs_list`-shaped LFN/8.3 logic. Command-name completion was explicitly deferred in ADR-0027 §4 and in [`../plan/roadmap.md`](../plan/roadmap.md) P18 ("out of P18 scope and still deferred: command-name completion, variable-name completion and case-insensitive matching").

Users still type every built-in command name in full, even though the command set is small and fixed. The shell already knows the complete list twice — the `if cmd_eq(...)` dispatch chain in `shell_exec_body` and the literal that `help` prints — so the information needed for command-name completion already exists and needs no new filesystem, parser or allocation machinery.

## 2. Decision

1. **Command-position detection.** On Tab, `shell_tab_complete` first decides whether the token under the cursor is a command name: the token is the first (and only) whitespace-delimited token of the line — it starts at column 0 (`ws == 0`) — and it contains no `/`. When both hold, command-name completion runs; otherwise the existing directory/file completion is used unchanged. This mirrors how commands are only recognized at the start of a line, so an argument token such as `cat /he<Tab>` or `echo foo<Tab>` never triggers command completion.

2. **Single source for the command-name list.** The 28 built-in command names live in one static, space-separated string — `help clear echo emit mem info halt reboot ud pf santest pmmtest vmmtest ls cat rm mkdir cd rmdir dbg wc head tail pwd spawn ps kill exit` — the exact byte sequence `help` prints today. `help` is changed to print this string, so the printable command list and completion cannot drift. `shell_exec_body` remains the dispatch authority; its `if cmd_eq(...)` chain is the behavioral mapping and is not replaced by the name list.

3. **Command collector.** A new `shell_command_collect(prefix, prefix_len)` walks the static name list, treating spaces as separators, and fills the existing fixed completion tables (`g_comp_names`, `g_comp_len`, `g_comp_count`) with every command whose name starts with the prefix, setting `g_comp_is_dir[i] = 0` for every entry so commands never gain a trailing `/`. The existing 32-entry hard cap is reused; the 28-command list can never reach it on its own.

4. **Completion behavior.** The single-match, common-prefix and candidate-list code paths in `shell_tab_complete` are shared unchanged. A single match is completed in place with no trailing slash; multiple matches first extend the longest common prefix, then list the candidates one per line and redraw the prompt plus the unmodified line. No candidate leaves the line unchanged.

5. **Matching and limits.** Matching is case-sensitive byte-wise, identical to `cmd_eq`/`cmd_starts_with`, so completion agrees with what the shell will actually dispatch. The 120-byte command-buffer guard is respected exactly as in ADR-0027; command completion never writes the directory or allocates.

## 3. Consequences

Positive:

- Built-in command names complete on Tab, removing the need to remember or retype them.
- The command-name list has a single source of truth shared by `help` and completion, so the documented command list can no longer drift from what completion offers.
- The change reuses the fixed completion tables and the single-match/common-prefix/list logic from ADR-0027, so it is a small, self-contained addition.

Negative and accepted trade-offs:

- The kernel binary grows slightly (the static name list plus `shell_command_collect` and the command-position branch), so the floppy golden hash moves (INV-08); the root image and its hash are unchanged.
- Command completion is case-sensitive, matching dispatch; case-insensitive matching remains deferred, as does variable-name (`$name`) completion.
- The name list and `shell_exec_body` must still be kept in lockstep when a command is added or removed; the two describe the same set from different angles (names vs. behavior).

Obligations created by this decision:

- Add FR-26 in `../requirements.md` and its acceptance row in `../traceability.md`; update `../high-level-design.md` (new section 27), `../testing.md`, `../getting-started.md`, `../glossary.md`, `../plan/roadmap.md` P18 (command-name completion no longer deferred), `../development-status.md` and `../../tracking/development-log.md`; regenerate `../context-map.md`.
- Register this ADR in `README.md`; regenerate `tools/golden-images.sha256` (floppy only).

## 4. Alternatives considered

| Alternative | Why it was rejected |
| --- | --- |
| Complete commands by adding synthetic entries to the directory walk | Rejected: commands are static kernel data, not filesystem entries; mixing the two sources would complicate `shell_complete_collect` and could collide with real file names. |
| A generic dictionary-completion framework (a pluggable candidate source) | Rejected: the command set is a fixed 28 names; a framework is over-engineering for one list and would grow the kernel more than the feature warrants. |
| Case-insensitive command matching | Rejected: `cmd_eq`/`cmd_starts_with` dispatch case-sensitively, so case-folding completion would suggest commands the shell would then reject. |
| Also complete variable names (`$name`) in the same change | Rejected: variable completion is a separate deferred item with its own resolution rules; it is out of scope here and can be added later without changing this decision. |
| Leave command completion out and document the limitation | Rejected: this is a requested, high-value continuation of P18, and the machinery already exists. |

## 5. Review triggers

- Revisit when the command set changes (adding or removing a command must update the name list and this ADR's enumeration in lockstep), when variable-name or case-insensitive completion is wanted, or when the shell moves to a user-mode process with a full line editor.
