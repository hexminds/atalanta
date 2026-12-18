---
title: Branching and Commit Strategy
doc_id: PROC-BRANCH
version: 0.1
status: Accepted
owner: funnyddq
last_reviewed: 2026-12-18
source_of_truth: true
---

# Branching and Commit Strategy

> The commit message format is authoritative in [`AGENTS.md`](../../AGENTS.md) §9. This file adds the branch-level conventions.

## 1. Current state

- A single default branch (`master`), linear history and no remote protection.
- One person pair-programming with AI.
- Pushing happens only after explicit user authorization.

## 2. Default workflow

```
master ──●──●──●──●──>   one batch of changes = one (or two) commits
```

- Work directly on `master` by default.
- After a batch, verify per [`definition-of-done.md`](definition-of-done.md) §3 and commit.
- If a commit hash must be recorded later, add a separate documentation commit; do not amend history that is already committed.

## 3. When to create a branch

| Situation | Branch |
| --- | --- |
| Exploratory approach that may be dropped | `exp/<topic>` |
| Comparing two implementations | `exp/<topic>-<variant>` |
| Large rework the user wants isolated | `feat/<topic>` |

Kebab-case, no personal prefix. Delete the branch after merging back.

## 4. Commit rules

- Format: `<type>(<scope>): <anchor> <description>`, with an English bullet body.
- `type`: feat | fix | perf | refactor | test | docs | build | ci | chore | style | revert.
- `scope`: cli | core | docs | build | tests | ci.
- The anchor (TC-x / ADR-x / INV-xx / version change) is mandatory.
- One commit per batch; unrelated fixes get their own commit.
- When the hook fails, fix the content; never use `--no-verify`.

## 5. Pushing and remotes

- Pushing requires explicit authorization for that instance.
- Before pushing, show `git log --oneline origin/master..master`.
- Force-pushing `master` is forbidden.
- Creating, renaming or deleting a remote repository needs approval.

## 6. Rollback

| Goal | Method | Forbidden |
| --- | --- | --- |
| Undo uncommitted changes | `git restore <file>` after confirming ownership | `git checkout -- .` |
| Undo an unpushed commit | A new inverse commit | `reset --hard` |
| Undo a pushed commit | A new commit plus an explanation | `push --force` |
| Inspect an old state | `git switch --detach <sha>` | Committing on a detached head |

## 7. Relation to change levels

An L2/L3 ADR is committed first (`docs(adr): ...`), then the implementation. The two are never mixed in one commit, so the decision can be traced separately.
