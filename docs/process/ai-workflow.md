---
title: AI Collaboration Workflow
doc_id: PROCESS-AI-WORKFLOW
version: 0.4
status: Accepted
owner: funnyddq
last_reviewed: 2027-01-01
source_of_truth: true
---

# AI Collaboration Workflow

> [`AGENTS.md`](../../AGENTS.md) is the contract summary; this file is its operational expansion: task lifecycle, context loading and wrap-up actions. `AGENTS.md` wins on conflict. The verification matrix is in [`../testing.md`](../testing.md) §1.1; completion criteria are in [`definition-of-done.md`](definition-of-done.md).

## 1. Permission tiers

| Tier | May act autonomously | Must get confirmation first |
| --- | --- | --- |
| 🟢 Green | Run checks, add tests, fix wording, format, read code and docs | — |
| 🟡 Yellow | Implement inside an approved task group, internal refactoring, write document drafts | Changes to task-group scope or acceptance criteria |
| 🔴 Red | Draft proposals only | Red lines, user-visible behavior, public API / boot contract, verification matrix, document deletion, generated-artifact contracts, Git history operations |

## 2. Task lifecycle

```
0. Read the required documents (§3)
1. Review the latest handoff under .ai/sessions/
2. Restate the goal and related clauses; ask where vague
3. Determine the change level (change-control.md §1)
4. L2/L3 write the ADR first; L0/L1 may start directly
5. Write the design proposal -> create the task card (task-card.md §2);
   yellow zone and above code only after status: Confirmed
6. Write the failing test first, then the implementation (tdd-policy.md)
7. Verify per the matrix in ../testing.md §1.1
8. Wrap up: sync documents, write the handoff, report results
```

### 2.1 Starting a new session

**The session-start reading is `AGENTS.md`, the auto-generated [`.ai/STATUS.md`](../../.ai/STATUS.md) board (≤ 6 KB) and the latest handoff record; [`development-status.md`](../development-status.md) (≤ 24 KB) is a milestone-level snapshot read on demand rather than in full every session.**

- Measure the startup cost: `python tools/check_context_budget.py --boot`. Above 20,000 estimated tokens, report the number to the user before deciding whether to continue.
- Locate, do not read whole: [`context-map.md`](../context-map.md) maps sections to start lines; [`handoff-practices.md`](../../.ai/handoff-practices.md) maps symptoms to criteria and sources.
- Never read whole: [`tracking/development-log.md`](../../tracking/development-log.md), [`test-cases.md`](../test-cases.md), `tests/test-cases.cmake`, and any build output. Use `grep` and read by range.
- Size caps are enforced by `tools/check_context_budget.py`: `.ai/STATUS.md` ≤ 6 KB, status snapshot ≤ 24 KB, one handoff ≤ 8 KB, one task card ≤ 24 KB, `AGENTS.md` ≤ 16 KB.

### 2.2 Phases one to five

| Phase | Key point |
| --- | --- |
| Understand | Read the relevant code, documents and tests; pin the expected behavior |
| Design | Fill the card's five-element design proposal before coding |
| Implement | Small verifiable steps; no unrelated refactoring; add tests |
| Build and test | Iterate with `python tools/verify.py --only <round>` / `--fast`, then close out once with `python tools/verify.py` (or `--determinism`); see [`dev-test-playbook.md`](dev-test-playbook.md) |
| Check and report | No unrelated changes; documents in sync; truthful report |

## 3. Context loading matrix

| Task type | Must read | As needed |
| --- | --- | --- |
| Any task | `AGENTS.md`, `.ai/STATUS.md`, latest handoff | `index.md`, `development-status.md` (on demand), `context-map.md`, `process/dev-test-playbook.md` |
| Kernel logic change | `high-level-design.md` §1–§4, `testing.md` §1.1 | The matching ADR |
| Boot chain / console change | `high-level-design.md` §2–§4, `testing.md` §1.1 | `operations.md` §2 |
| Documentation batch | `index.md` §1/§4/§5, `testing.md` §1.1 | The affected documents |
| Build / cross-platform | `operations.md` §1–§3, `technology-selection.md` | `tools/` build entry |
| Process change | `process/change-control.md` §1 | The affected process documents |

Read ceiling: at most 6 documents before starting one round; explain first if more are needed.

## 4. Locator commands

```sh
grep -nE '^## |^### ' docs/high-level-design.md
grep -nE '^## ' tracking/development-log.md | tail -20
grep -n '^### ' .ai/sessions/INDEX.md
```

## 5. Wrap-up actions

1. `git diff` contains no unrelated changes.
2. Verification per [`../testing.md`](../testing.md) §1.1 completed.
3. Generated artifacts regenerated when applicable.
4. `.ai/STATUS.md` refreshed via `python tools/gen_ai_index.py`; `development-status.md` and `tracking/development-log.md` are updated only at milestone boundaries (daily L0/L1/L2 tasks do not edit them).
5. Handoff record written under `.ai/sessions/`.
6. Defects logged in [`tracking/bug-log.md`](../../tracking/bug-log.md).
7. New reusable pitfalls synced to [`.ai/handoff-practices.md`](../../.ai/handoff-practices.md) (write "none" when there are none).
8. Risk state updated when a risk item was touched ([`../plan/risks.md`](../plan/risks.md) §3).

## 6. Anti-patterns

- Claiming a feature exists without reading the code or documents.
- Claiming completion without building and testing.
- Loosening assertions, deleting cases or skipping tests to get green.
- Hand-editing generated artifacts.
- Leaving open items only in the conversation.
- Treating a default action as already authorized.
