---
card_id: TC-065
title: Ignore local cross-repo handoff directory .ai/inbox/*
level: L0
status: Done
owner: funnyddq
created: 2027-01-01
related_fr: []
related_adr: []
related_task: []
---

# TC-065 · Ignore `.ai/inbox/*` in `.gitignore`

## Goal

Ignore `.ai/inbox/*` (keeping `!.ai/inbox/.gitkeep`) in `.gitignore` so cross-repo handoff memos
do not pollute `git status`.

## Files Allowed to Change (Whitelist)

- `.ai/task-cards/TC-065-gitignore-ai-inbox.md`
- `.gitignore`

## Actual changes / deviations

- `.gitignore` gained `.ai/inbox/*` and `!.ai/inbox/.gitkeep`, committed as `639f918` (`chore(docs): TC-065 ignore .ai/inbox/*`); `git check-ignore -v` confirms incoming handoff memos are ignored while `.gitkeep` stays tracked.
- Card status closed to `Done` on 2027-01-01; no further code changes were needed.
