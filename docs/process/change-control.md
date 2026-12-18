---
title: Change Control
doc_id: PROCESS-CHANGE-CONTROL
version: 0.1
status: Accepted
owner: funnyddq
last_reviewed: 2026-12-18
source_of_truth: true
---

# Change Control

## 1. Change levels

| Level | Triggers | ADR | Confirmation |
| --- | --- | --- | --- |
| **L0** | Bug fix that matches an existing definition, comments, formatting, adding tests, document wording | No | None |
| **L1** | Internal implementation details, local refactoring that keeps contracts, reordering planned tasks | No (task card is enough) | Task card |
| **L2** | User-visible behavior, public API / boot contracts, new artifact contracts, new runtime dependencies, verification-matrix changes | **Required** | Task card + ADR |
| **L3** | Red lines in [`AGENTS.md`](../../AGENTS.md), architecture invariants, project positioning and non-goals, the documentation framework itself | **Required** | ADR + explicit owner approval |

When in doubt, treat it as one level higher.

## 2. Levels versus the verification matrix

The level decides whether an ADR and a card are needed; [`../testing.md`](../testing.md) §1.1 decides what to run. They are independent.

| Change content | Level | Required verification |
| --- | --- | --- |
| Documentation wording (no generated artifact, no tests) | L0/L1 | Documentation-only row |
| Kernel logic | L2 | Failing test first + module tests + boot smoke test |
| Boot chain / console output | L2 | Success/failure path tests + boot smoke test + document sync |
| Adding or modifying CTest cases | L1 | Registry + `test-cases.cmake` + regenerate `test-cases.md` |
| Build configuration | L2 | Clean Debug/Release configure and build |
| Generated artifact contract | L2 | Regenerate + `--check` |

## 3. Document sync order

1. **Code / data** → 2. **Tests** → 3. **Generated artifacts** (regenerate) → 4. **Design documents** → 5. **Specifications** → 6. **Status snapshot** → 7. **Development log** → 8. **Handoff record** → 9. **ADR index** (when an ADR is added).

Specifications describe what should be; status/log describe what is. Updating the former first keeps a process state from being recorded as a conclusion.

## 4. When inconsistencies appear

1. Stop implementing.
2. Record the deviation in the handoff record (and in the card, if one is involved).
3. State the two sources, the priority you believe applies, and the recommended action.
4. Wait for a decision. Do not pick a side so things "look consistent".

## 5. When an ADR is needed but time is short

Write an ADR skeleton with `status: Proposed` and note "ADR not finalized" in the handoff. Never skip the record.

## 6. Rollback

- Roll code back with a revert commit, not `reset --hard`.
- Document versions are not downgraded; add a "rolled back" note under the same ADR.
- Regenerate a rolled-back artifact; never restore it by hand.
