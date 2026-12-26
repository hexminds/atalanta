---
title: Notification and Interaction Protocol
doc_id: PROC-NOTIFY
version: 0.2
status: Accepted
owner: funnyddq
last_reviewed: 2026-12-26
source_of_truth: true
---

# Notification and Interaction Protocol

> This file defines when the AI interrupts the user, when it proceeds, and how it reports. The goal is to never miss a decision point and never drown the work in process noise.

## 1. Three tiers

| Tier | Trigger | Handling |
| --- | --- | --- |
| **Blocking (A)** | Insufficient information; two sources conflict; the environment cannot verify anything; L3 authorization needed | Raise it immediately with 2–4 options and their consequences |
| **Needs confirmation (B)** | Direction choices before starting; commit / push / delete; changes outside the task scope; loosening a test or skipping verification | Ask **before** acting |
| **Informational (C)** | A stage completed; an unrelated problem found; a routine command run | Collect in the stage report |

Order of judgement: "if I guess wrong now, is the cost irreversible?" Yes → A. No → does it exceed scope? Yes → B. No → C.

## 2. Hard prohibitions

1. **A default is not authorization.** "I'll go with X by default" followed by execution is an unauthorized action. Silence is not consent.
2. **Never swallow a decision with "we'll discuss later".** It is asked now or written into the open items of the status snapshot.
3. **No progress spam.** Report at stage boundaries and on exceptions.
4. **Never fabricate execution results.** Do not write "should pass" for a command that was not run.

## 3. Question format

- Options are clickable, not numbered text requiring a typed answer.
- Each option states what it does and what follows.
- Put the recommended option first and say why, without hiding the trade-off.
- Say explicitly when multiple selections are allowed.

## 4. Report format

Per [`definition-of-done.md`](definition-of-done.md) §6: what changed, scope, new tests, commands, measured results, open items.

- Results carry measured numbers (`12/12`, `24 checks`), not "passed".
- Every open item has a destination file or a next-round owner.
- Deviations get their own paragraph.
- Actions not performed (not committed, not pushed) are stated explicitly.

## 5. Silent execution zone

Reading files, running read-only checks, running tests and gates, writing under `temp/`, and updating the status/log/handoff are tier C: no per-action confirmation, but they appear in the report.

## 6. Exceptions

| Situation | Action |
| --- | --- |
| A gate script errors (not a content problem) | Decide whether it is the environment or the script; log the environment issue in the bug ledger, fix script defects |
| Build environment unusable | Report the actual error and the workarounds tried; never present it as "tests passed" |
| A larger design problem appears | Raise it as tier A; do not fix it on the side in this batch |
| A user instruction conflicts with a specification | Show both sources and ask; never unify on your own |

## 7. Optional audio cue utility (`tools/notify.py`)

Cross-platform stage-boundary audio cues are available via `python tools/notify.py --type done|attention|fail` (`--dry-run` synthesizes without playback; `--strict` exits non-zero if playback fails). Playback failures degrade gracefully to terminal BEL and exit `0` by default; cues are collaboration signals, never verification criteria.
