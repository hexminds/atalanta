---
title: Task Card Template and Rules
doc_id: PROCESS-TASK-CARD
version: 0.4
status: Accepted
owner: funnyddq
last_reviewed: 2027-01-01
source_of_truth: false
---

# Task Card

A task card is the **authorization boundary** of one task: what may change, on what basis, how, and what counts as done. It is not a to-do list. Name it `TC-<three-digit index>-<slug>.md`, keep it in `tracking/task-cards/`, and retain it permanently.

## 1. Rules

- Green-zone actions need no card; **yellow zone and above may not write implementation code without a card at `status: Confirmed`**.
- `level` is L0–L3 per [`change-control.md`](change-control.md) §1; the card records the conclusion.
- Status: `Draft` (not authorized), `Confirmed` (code allowed), `Done` (accepted and archived), `Abandoned` (dropped, with the reason).
- The design proposal is mandatory before coding. If it cannot be filled in, DoR has not passed.
- One card covers one module and one class of change; cross-module work is split.
- "Files allowed to change" is a whitelist. Going beyond it must be stated in the handoff.
- Acceptance cites the matching row of the verification matrix and is never silently downgraded.
- L2/L3 cards carry an `Accepted` ADR number; the card states the implementation approach only.
- Generated artifacts are named as "generator + check script"; only the source changes.
- TDD evidence is an acceptance item: record the red-phase command and failure count, then the green-phase command and pass count.
- If the implementation differs from the proposal, update the proposal first and record the deviation; never back-fill it.

## 2. Template

```markdown
---
card_id: TC-001
title: <one-sentence goal>
level: L0 | L1 | L2 | L3
status: Draft | Confirmed | Done | Abandoned
owner: funnyddq
created: YYYY-MM-DD
related_adr: [ADR-NNNN]
related_inv: [INV-01]
---

# TC-001 <one-sentence goal>

## Goal
<Which command's which output changes once this is done.>

## Basis
- Specification clause: docs/high-level-design.md §x / INV-xx
- ADR: <L2/L3 must be Accepted>
- Upstream plan item: docs/plan/roadmap.md <task group>

## Technology-Selection Sync (ADR-0047, mandatory)
`Technology-selection sync: <docs/technology-selection.md §x.y | N/A + reason>`

- Write moment 1: when the ADR moves `Proposed` -> `Accepted`, write its discussion context (background, alternatives, trade-off, complete examples) into the referenced selection section in the same batch.
- Write moment 2: at implementation close-out, backfill final diagnostics, boundary differences and actual regression case paths into the same section.
- Pure license/governance cards may use `N/A + reason`; `tools/check_docs.py` enforces the line and the referenced section for every ADR beyond the ADR-0047 grandfather allowlist.

## Change Level and Rationale
<L0-L3 with the judgement basis.>

## Design Proposal (mandatory before coding)
1. **Change points and files**: <one sentence per file.>
2. **Approach**: <data structures / interfaces / control flow; reused modules; layer.>
3. **Compatibility and impact**: <bytes / public API / boot contract / artifacts / tests affected.>
4. **Rejected alternatives and why**: <at least one.>
5. **Verification method**: <case name + source of the expected value.>

## Files Allowed to Change (whitelist)
- <path>

## Explicitly Forbidden
- <scope exclusions; common prohibitions are in AGENTS.md §8>

## Test Plan
- Tests added/modified: <file + case name>
- Red-phase command and expected failure: <command + failing assertion>
- Failure paths: <negative cases covered>

## Acceptance
- [ ] Red phase observed and recorded
- [ ] Green phase observed and recorded
- [ ] Verification row from AGENTS.md §2.2 applied
- [ ] Generated artifacts regenerated and checked
- [ ] Controlled documents bumped once
- [ ] Technology-selection sync line written (or `N/A + reason`) and the referenced section backfilled
- [ ] Commit message carries a type prefix and an anchor
- [ ] No new compiler warnings

## Documents to Sync
- [ ] .ai/STATUS.md regenerated (python tools/gen_ai_index.py)
- [ ] docs/development-status.md / tracking/development-log.md (milestone boundaries only)
- [ ] Design/specification sections and traceability row

## Actual Changes / Deviations (fill in when done)
<Change list, red/green evidence, version bumps, deviations and why; write "none" if none.>
```

## 3. Relation to the handoff

The card records **authorization and the plan**; the handoff records **what happened**. When they disagree, the handoff's deviations are the audit starting point. A handoff without a card number is treated as an unauthorized change.
