---
title: Technology-selection four-elements gate for newly accepted ADRs
adr_id: ADR-0047
version: 0.2
status: Accepted
owner: funnyddq
last_reviewed: 2027-01-01
deciders: funnyddq
date: 2027-01-01
category: adr
source_of_truth: false
---

# ADR-0047 Technology-selection four-elements gate for newly accepted ADRs

Technology-selection sync: N/A — pure process/governance ADR accepted together with the gate it defines; it introduces no language, toolchain or algorithm choice (ADR-0001…ADR-0046 are grandfathered by the allowlist below).

## 1. Context

A 2027-01-01 cross-repo handoff (`MATUM-20270101-tech-selection-adr-sync.md`, anchored to `matum` ADR 0079 and `docs/04-tech-selection.md` v0.21 §9.10) asks `atalanta` to adopt the three-layer mechanism that keeps ADRs and technology-selection records in sync:

1. **Gate (layer 1)**: check that new or newly `Accepted` technical/architecture ADRs have a matching technology-selection section, all four elements, and at least 2 complete fenced code blocks; pure license/governance ADRs may claim an explicit `N/A` exemption.
2. **Two write moments (layer 2)**: `Proposed -> Accepted` writes the discussion context (background, alternatives, trade-off, full examples) into the selection document in the same batch; implementation close-out backfills final diagnostics, boundary differences and actual regression case paths.
3. **Templates and checklist (layer 3)**: task card template gains a required `技术选型同步：<path §x.y | N/A + reason>` item; delivery checklist gains the corresponding tick.

`atalanta` currently has `docs/technology-selection.md` (`v0.4`, three decision tables), `docs/process/task-card.md` (`v0.2`), `docs/adr/0000-template.md` (`v0.2`), and `tools/check_docs.py` with `check_adr`, `check_traceability`, and `--selftest` (8 error classes). 46 ADRs (`ADR-0001` … `ADR-0046`) existed when this ADR was accepted and are grandfathered. `FR-06` and `docs/testing.md` §1.1 define the verification matrix; adding a document gate changes that matrix (L2/L3 per `AGENTS.md` §5).

## 2. Decision

1. Add a "Writing principles" preamble to `docs/technology-selection.md`: each key technical choice records **background and problem**, **alternative comparison**, **conclusion and rationale**, and **complete positive/negative code examples**; a one-line pseudo-code row or summary does not satisfy the rule, and examples discussed in ADRs are not truncated.
2. Add the two write moments to `docs/process/task-card.md`, `docs/adr/0000-template.md` and the delivery checklist in `docs/process/definition-of-done.md` (the checklist lives there; `AGENTS.md` §2 step 8 only points at the DoD), with explicit `N/A + reason` allowed for pure license/governance ADRs.
3. Extend `tools/check_docs.py` (stdlib only, INV-05) with a gate applied **only to ADRs numbered beyond the grandfather allowlist** (`ADR-0001` … `ADR-0046`, the ADRs that existed when this ADR was accepted; enforced for `Proposed` and `Accepted` ADRs):
   - an explicit `Technology-selection sync:` line referencing `docs/technology-selection.md §x.y`, or an explicit `N/A` exemption with reason;
   - the four required elements (background / alternatives / rationale / examples, detected as markers) and at least 2 complete fenced code blocks inside the referenced selection section when not exempt.
4. Extend `tools/check_docs.py --selftest` with negative fixtures (missing code blocks, missing/unresolved selection reference, `N/A` without a reason), and update `docs/testing.md` §1.1 / `AGENTS.md` §2.2 verification matrix in the same batch.

## 3. Consequences

- Positive: prevents ADR discussion context from being lost; aligns with `matum`/`tatum`/`optix`.
- Negative: adds one more condition to ADR acceptance; `--selftest` error-class count increases beyond 8, so any document quoting that count must be synced.
- What becomes harder: drafting an ADR now requires the selection-document context in the same batch.
- What must be updated on acceptance (done in the same batch, TC-072): `docs/technology-selection.md`, `docs/process/task-card.md`, `docs/adr/0000-template.md`, `docs/process/definition-of-done.md`, `docs/testing.md`, `tools/check_docs.py`, `docs/adr/README.md` and the verification matrix row (each controlled document bumped once).

## 4. Alternatives considered

| Alternative | Why it was rejected |
| --- | --- |
| Enforce the four-elements + code-block rule on all ADRs accepted before this gate (`ADR-0001` … `ADR-0046`) immediately | Would require rewriting historical Accepted ADRs and violates the cross-repo rule that historical documents remain untouched. |
| Document-only rule with no automated gate | Rejected because the handoff's core requirement is automated leak prevention (layer 1). |
| New standalone gate script instead of extending `tools/check_docs.py` | Adds a second entry point to maintain and wire into `tools/verify.py`, CTest and CI; reusing `check_adr` / `--selftest` keeps INV-05 and the existing gate topology. |

## 5. Verification method

- `python tools/check_docs.py --selftest`: positive and negative fixtures covering missing second code block, missing selection section reference, and `N/A` exemption on a governance ADR.
- `python tools/verify.py --force`: exit 0 with all 8 document gates, 6/6 CTest Debug and 49/49 `build_os` checks (the gate change is documentation-only in effect; no kernel/boot bytes change).
- Expected values come from the handoff acceptance suggestions and `matum` `docs/04-tech-selection.md` v0.21 §9.10.
