---
title: ADR Template
adr_id: ADR-XXXX
version: 0.3
status: Proposed
owner: funnyddq
last_reviewed: 2027-01-01
deciders: funnyddq
date: 2026-12-18
category: adr
source_of_truth: false
---

# ADR-XXXX `<title>`

> Template only. Copy to `NNNN-slug.md`, replace every placeholder, and register the new ADR in [`README.md`](README.md).

Technology-selection sync: `<docs/technology-selection.md §x.y | N/A + reason>` — mandatory for every ADR beyond the ADR-0047 grandfather allowlist (`ADR-0001`…`ADR-0046`); write the selection context at `Proposed` -> `Accepted` and backfill close-out findings later (`tools/check_docs.py` enforces this).

## 1. Context

What problem exists, which forces are at play, and why a decision is needed now. Cite the requirements, invariants and documents that constrain the answer.

## 2. Decision

The decision in one sentence, followed by the details that make it implementable: interfaces, data structures, contracts, boundaries and defaults.

## 3. Consequences

- Positive consequences.
- Negative consequences and accepted trade-offs.
- What becomes harder or impossible.
- What must be updated in the same batch (code, tests, documents, task cards).

## 4. Alternatives considered

| Alternative | Why it was rejected |
| --- | --- |
| `<option>` | `<reason>` |

At least one alternative is mandatory; a decision with no alternative is not a decision.

## 5. Review triggers

Conditions under which this decision should be revisited (new requirement, dependency change, measurement crossing a threshold). Write "none" when the decision is intended to be permanent.
