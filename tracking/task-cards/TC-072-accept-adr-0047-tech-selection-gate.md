---
title: "TC-072 Accept ADR-0047 and implement the technology-selection incremental gate"
card_id: TC-072
version: 0.1
status: Done
owner: funnyddq
last_reviewed: 2027-01-01
source_of_truth: false
---

# TC-072 Accept ADR-0047 and implement the technology-selection incremental gate

## Goal
`python tools/check_docs.py --selftest` detects a new non-grandfathered ADR that lacks the `Technology-selection sync:` line, an unresolved selection-section reference, or a referenced selection section with fewer than 2 fenced code blocks; ADR-0047 becomes `Accepted` and the three-layer mechanism is wired into the templates and the DoD.

## Basis
- Specification clause: INV-01, INV-05; FR-06 / docs/testing.md §1.1 (new document-gate condition)
- ADR: ADR-0047 (accepted in this same batch; the gate it defines is implemented here)
- Upstream plan item: handoff ticket `.ai/inbox/MATUM-20270101-tech-selection-adr-sync.md` (matum commit be32236 / ADR-0079, docs/04-tech-selection.md v0.21 §9.10)

## Change Level and Rationale
L2 — a new automated document gate plus controlled-document sync; covered by the `Accepted` ADR-0047 created for exactly this change. Owner authorization: "批准，ADR-0047 转正并检查 docs 增量门禁" at 2027-01-01T22:13:34+08:00.

## Design Proposal (mandatory before coding)
1. **Change points and files**:
   - `docs/adr/0047-tech-selection-four-elements-gate.md` — v0.1→v0.2, `Proposed`→`Accepted`, drop the draft banner, finalize the decision wording (gate scope: ADR numbers beyond the grandfather allowlist ADR-0001…ADR-0046; automated checks = sync line, section resolution, ≥2 fenced code blocks, four element markers; four-elements prose completeness stays a human review item at `Proposed`→`Accepted`).
   - `docs/adr/README.md` — v0.66→v0.67, ADR-0047 row → Accepted.
   - `docs/technology-selection.md` — v0.4→v0.5, add the "Writing principles" preamble (four elements + untruncated positive/negative examples) and §4.1, a real four-elements record for the gate choice with 2 complete code blocks.
   - `docs/process/task-card.md` — v0.2→v0.3, add the required card item `Technology-selection sync: <path §x.y | N/A + reason>` and the two write moments.
   - `docs/adr/0000-template.md` — v0.2→v0.3, add the sync line to the template.
   - `docs/process/definition-of-done.md` — v0.4→v0.5, add the delivery tick for the sync item.
   - `docs/testing.md` — v0.47→v0.48, note the new gate condition inside the `check_docs` gate row.
   - `tools/check_docs.py` — add `check_tech_selection_sync` (grandfather allowlist ADR-0001…ADR-0046; applies to `Proposed`/`Accepted` ADRs beyond it), six new error classes (missing sync line, `N/A` without reason, missing selection reference, unresolved section, <2 fenced blocks, missing element markers), five new selftest negative fixtures, dynamic selftest class count.
2. **Approach**: pure stdlib; the gate parses each in-scope ADR body for a `Technology-selection sync:` line. `N/A` + non-empty reason exempts (governance/license ADRs). Otherwise it resolves `docs/technology-selection.md §X.Y` to a heading in `docs/technology-selection.md`, slices the section, and requires the four element markers (background/alternatives/rationale/examples, case-insensitive) and ≥2 fenced code blocks. Reuses the existing `run()` aggregation and `--selftest` fixture machinery; no new script, no new CTest case.
3. **Compatibility and impact**: no kernel/boot bytes, no Golden, no public API. `check_docs` gains error classes (selftest count changes from 8 to 11 — printed dynamically). `docs/testing.md` §1.1 wording synced. The 46 grandfathered ADRs, including the newly accepted ADR-0046, are untouched.
4. **Rejected alternatives and why**: enforcing the rule on all existing ADRs — rejected by ADR-0047 §4 (historical documents stay untouched). A standalone gate script — rejected, reuses `check_adr`/`--selftest` topology and keeps INV-05.
5. **Verification method**: `python tools/check_docs.py --selftest` (three new negative fixtures with expected needles sourced from ADR-0047 §5 and the handoff acceptance suggestions); `python tools/verify.py` full close-out must exit 0.

## Files Allowed to Change (whitelist)
- `docs/adr/0047-tech-selection-four-elements-gate.md`
- `docs/adr/README.md`
- `docs/technology-selection.md`
- `docs/process/task-card.md`
- `docs/adr/0000-template.md`
- `docs/process/definition-of-done.md`
- `docs/testing.md`
- `tools/check_docs.py`
- `.ai/task-cards/TC-072-accept-adr-0047-tech-selection-gate.md` (this card)
- `.ai/sessions/SESSION-20270101-05.md`, `.ai/inbox/` (ticket deletion), `matum/.ai/inbox/ATALANTA-20270101-adr-0047-accepted.md` (receipt)

## Explicitly Forbidden
- Editing any grandfathered ADR (0001–0046) or its index wording beyond the README status cell
- Hand-editing generated artifacts; extending the gate to `Draft` ADRs; kernel or build changes

## Test Plan
- Tests added/modified: `tools/check_docs.py --selftest` — three injected-error cases (`missing tech-selection sync`, `unresolved selection section`, `selection section with <2 code blocks`)
- Red-phase command and expected failure: run the new fixtures against a fixture root; `run()` must report the corresponding message
- Failure paths: `N/A` without a reason also errors; a sync line pointing at a missing section errors

## Acceptance
- [x] ADR-0047 v0.2 `Accepted`; README row synced
- [x] Four templates/checklists carry the sync item and the two write moments
- [x] `python tools/check_docs.py --selftest` green with 13 detected error classes
- [x] `python tools/verify.py` full run exit 0 (58.59s: 8/8 doc gates, 6/6 CTest, 49/49 build_os incl. golden_image + 34 Bochs rounds)
- [x] Controlled documents bumped once (6 changed files + this card)
- [x] Ticket deleted; receipt in `matum/.ai/inbox/`

## Documents to Sync
- [x] `.ai/STATUS.md` regenerated (`python tools/gen_ai_index.py`)
- [x] docs/testing.md §1.1 gate wording (check_docs row updated, v0.48)
- [x] No traceability row change (no new FR/NFR)

## Actual Changes / Deviations (fill in when done)
- All whitelisted changes implemented as proposed; design proposal updated before coding for the error-class count (3 → 6 classes: missing sync line, `N/A` without reason, missing selection reference, unresolved section, <2 fenced blocks, missing element markers) and the fixture count (3 → 5). Deviation from ADR-0047 §2.2 as drafted: the delivery checklist lives in `docs/process/definition-of-done.md` (there is no `AGENTS.md` §2.8), already reflected in the accepted ADR text.
- The selftest shrinks `GRANDFATHERED_ADRS` to `{1, 2}` so the fixture's `ADR-0003` acts as a beyond-allowlist ADR without needing 47 contiguous fixture ADRs; the allowlist constant itself stays `1..46` in production runs.
- Evidence: `python tools/check_docs.py --selftest` → `check_docs: OK (84 docs, ..., 1 tech-selection syncs)` + `selftest: OK (13 error classes detected)` (was 8); `doc_version --check` OK (6 changed docs, all bumped). Full `verify.py` result recorded in SESSION-20270101-05.
