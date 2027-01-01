---
title: Prompt shows the interactive user, not the shell name (root />)
adr_id: ADR-0023
version: 0.3
status: Accepted
owner: funnyddq
last_reviewed: 2027-01-01
deciders: funnyddq
date: 2026-12-21
category: adr
source_of_truth: false
---

# ADR-0023 Prompt shows the interactive user, not the shell name (`root /> `)

> **Amended by [ADR-0024](0024-prompt-root-at-hermes-default-cwd.md)**: the prompt marker is now `root@hermes: ` + path + ` #` (`root@hermes: /home/root #` at the default working directory) and the default working directory is `/home/root`, not `/`; the mount message is `Mounted FAT32 volume at / (read-write)`, and the root image pre-seeds `/etc`, `/etc/ok.txt`, `/home` and `/home/root`.

## 1. Context

ADR-0022 named the shell **Hermes** and set the prompt to `Hermes ` + current-directory path + `> ` — `Hermes /> ` at root and `Hermes /SUB> ` after `cd /SUB`. That made FR-02's boot marker and FR-23's acceptance markers `Hermes /> ` / `Hermes /SUB> `.

The owner now wants the prompt to show the interactive user — `root` — instead of the shell name. The shell is still named Hermes, but the name no longer appears in the prompt. Because the console marker string changes again (a user-visible, boot-contract change), this is L2 and amends ADR-0022 Decision 1.

Separately, BUG-004 (a relative `cd` from the root produced `//etc`, a doubled leading slash) was fixed in `cwd_apply`; the Boot 15 regression check that proves the fix shares this batch's test markers, so this ADR records the prompt-marker change together with the accompanying marker strings.

## 2. Decision

1. The prompt becomes `root ` + current-directory path + `> `. At root it is `root /> `; in a subdirectory it is `root /SUB> `.
2. The shell is still named **Hermes**. The OS boot banner and `info` stay `Matum x64 OS` (unchanged), and `$env:SHELL` stays `Hermes` (the shell name is an environment fact, not the prompt marker). Only the prompt marker changes.
3. This supersedes ADR-0022 Decision 1 point 2 (the prompt string) and amends point 4 (the boot marker). ADR-0022 stays `Accepted` for its remaining decisions (the Hermes name, shell variables, `$env:`, `pwd`, `exit`); a note at the top of ADR-0022 names this ADR as the amendment.
4. FR-02's boot marker and FR-23's acceptance markers change from `Hermes /> ` / `Hermes /SUB> ` to `root /> ` / `root /SUB> `. Every `read_until("Hermes ...> ")` marker in `tools/build_os.py` moves to the `root ...> ` form; the `$env:SHELL` boot check still asserts `Hermes` (the environment value is unchanged).

## 3. Consequences

Positive:

- The prompt now identifies the interactive user (`root`) rather than the shell name, matching the owner's request; the prompt still carries the working directory, so `cd` remains non-silent.
- The change is surface-only: no new kernel state, no new command, and no variable or environment change.

Negative and accepted trade-offs:

- The boot/console marker changes again (`Hermes /> ` -> `root /> `), so FR-02's acceptance wording and every boot-smoke marker string change (an L2 boot-contract change).
- The floppy golden hash moves with the kernel bytes (INV-08); the root image and its hash are unchanged.

Obligations created by this decision:

- Amend FR-02's acceptance and FR-23's acceptance markers (`root /> ` / `root /SUB> `); update `../testing.md`, `../getting-started.md`, `../glossary.md`, `../high-level-design.md` §24, `../plan/roadmap.md` P16, `../development-status.md`, `../../tracking/development-log.md` and `../traceability.md`, and regenerate `../context-map.md`.
- Register this ADR in `README.md`; add the amendment note to `0022-shell-variables-hermes-prompt.md`; regenerate `tools/golden-images.sha256` (floppy only).
- Keep the BUG-004 record in `tracking/bug-log.md` and the Boot 15 regression check that proves the double-slash fix.

## 4. Alternatives considered

| Alternative | Why it was rejected |
| --- | --- |
| Keep `Hermes ` in the prompt | Rejected by the owner, who explicitly asked the prompt to show `root` and not `Hermes`. |
| Rename the shell itself to `root` | Rejected: the shell name (`Hermes`) is a distinct concept from the interactive user (`root`); renaming would ripple through `$env:SHELL`, the glossary and ADR-0022 for no added value. |
| Show both (`Hermes(root)> ` or `root@Hermes> `) | Rejected: clutter with no requirement; the owner asked for `root /> ` exactly. |
| Edit ADR-0022 in place | Rejected: ADR-0022 is `Accepted`; changing an accepted decision requires a new ADR that supersedes it (ADR rules §2). |

## 5. Review triggers

- Revisit when a real user/login concept arrives (then `root` becomes a genuine account rather than a hardcoded marker), or if the owner changes the desired prompt again.
