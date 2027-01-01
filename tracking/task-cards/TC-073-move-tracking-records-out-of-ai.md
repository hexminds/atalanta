---
title: "TC-073 Move tracking records out of .ai and docs into tracking/"
card_id: TC-073
version: 0.1
status: Confirmed
owner: funnyddq
last_reviewed: 2027-01-01
source_of_truth: false
---

# TC-073 Move tracking records out of .ai and docs into tracking/

## Goal
`python tools/verify.py --force` passes with the tracking records living in `tracking/` (`task-cards/`, `bug-log.md`, `development-log.md`), `.ai/` holding only runtime state, and every controlled-document path reference resolving.

## Basis
- Specification clause: INV-01 (docs/paths stay consistent), INV-02 (generated indexes regenerated, not hand-edited)
- ADR: ADR-0048 (Accepted in this same batch)
- Upstream plan item: `.ai/inbox/20270101-matum-tracking-dir-alignment.md` + duplicate `20270101-matum-tracking-relocation.md` (matum TC-0357, commit `a63e997`)

## Change Level and Rationale
L3 — repo-wide directory-boundary migration; covered by `Accepted` ADR-0048 created for exactly this change. Owner authorization: "启动 tracking/ 迁移" card selection at 2027-01-01T22:30:00+08:00 (the option explicitly included "按 L3 流程先立 Accepted ADR").

## Design Proposal (mandatory before coding)
1. **Change points and files**:
   - `git mv .ai/task-cards tracking/task-cards` (70 cards, content untouched); `git mv .ai/bug-log.md tracking/bug-log.md`; `git mv docs/development-log.md tracking/development-log.md`.
   - `tracking/README.md` (new, uncontrolled): documents the boundary and lifetime rules moved from `.ai/README.md`.
   - `.ai/README.md`: table loses `task-cards/` and `bug-log.md` rows; points to `tracking/`.
   - `AGENTS.md` (v0.10 -> v0.11): §2/§3/§6 path references move to `tracking/`.
   - Controlled docs with old-path references (~45 measured): mechanical path-only rewrite (`.ai/task-cards` -> `tracking/task-cards`, `.ai/bug-log.md` -> `tracking/bug-log.md`, `docs/development-log.md` -> `tracking/development-log.md`, relative `../development-log.md` links retargeted depth-aware to `tracking/`), each bumped once.
   - Tools: `tools/gen_ai_index.py` (`CARDS` constant, bug-log path, STATUS card links, docstring), `tools/check_docs.py` (`defined_ids` bug-log path), `tools/check_context_budget.py` (task-card glob + development-log hint), `tools/gen_context_map.py` (development-log lines), `tools/reflow_md.py` (INDEX path), `tools/README.md`.
   - Generated: `tracking/task-cards/INDEX.md`, `.ai/STATUS.md`, `docs/context-map.md` regenerated; `.ai/task-cards/INDEX.md` disappears with the directory.
2. **Approach**: one temp migration script under `tmp/` performs the rewrites over the controlled-file set (`AGENTS.md`, `README.md`, `CONTRIBUTING.md`, `docs/**/*.md` minus `zh-Hans`) plus the active `.ai/` files (`.ai/README.md`, `.ai/handoff-practices.md`); historical `SESSION-*.md` and closed historical cards are not touched. Tool constants are edited individually. Then `doc_version.py --bump` for every changed controlled doc, regenerate artifacts, run full verify.
3. **Compatibility and impact**: no kernel/boot/generated-image bytes; no Golden impact. `check_docs` link gate must see zero broken links after retargeting. Historical `.ai/sessions/` records keep stale path mentions (accepted per ADR-0048 §2.4). `zh-Hans` mirrors carry zero old-path references (verified). The two duplicate tickets are deleted; `matum` receipt not required per ticket §5 (recorded in the session handoff).
4. **Rejected alternatives and why**: see ADR-0048 §4 (keep devlog in docs; docs-only wording; rewriting historical records).
5. **Verification method**: `python tools/verify.py --force` exit 0 (all 8 doc gates incl. `doc_version --check` for every changed controlled doc, 6/6 CTest, 49/49 `build_os` incl. golden + 34 Bochs rounds); `git check-ignore -v .ai/inbox/<ticket>` still ignored; `git status` shows `.ai/inbox/` untouched.

## Files Allowed to Change (whitelist)
- `tracking/**` (moved cards, `bug-log.md`, `development-log.md`, new `README.md`, regenerated `task-cards/INDEX.md`)
- `.ai/task-cards/**` (removed by the move), `.ai/bug-log.md` (removed), `docs/development-log.md` (removed)
- `.ai/README.md`, `.ai/handoff-practices.md`, `.ai/STATUS.md`
- `docs/**/*.md` (path-only rewrites + `context-map.md` regenerated), `AGENTS.md`, `README.md`, `CONTRIBUTING.md`
- `docs/adr/0048-tracking-directory-boundary.md`, `docs/adr/README.md`
- `tools/gen_ai_index.py`, `tools/check_docs.py`, `tools/check_context_budget.py`, `tools/gen_context_map.py`, `tools/reflow_md.py`, `tools/README.md`
- `.ai/task-cards/TC-073-move-tracking-records-out-of-ai.md` -> created at `tracking/task-cards/TC-073-...md`
- `.ai/inbox/` (two ticket deletions), `.ai/sessions/SESSION-20270101-06.md`, `tmp/` migration script

## Explicitly Forbidden
- Editing historical `SESSION-*.md` content or closed historical `TC-*.md` card content
- Rewriting `docs/zh-Hans/**`; touching `.ai/inbox/` beyond deleting the two processed tickets; kernel/build changes; hand-editing generated artifacts

## Test Plan
- Tests added/modified: none (path migration); `check_docs.py --selftest` fixture unaffected (fixture paths are self-contained)
- Red-phase command and expected failure: `python tools/check_docs.py` before the doc rewrite reports broken links to `development-log.md` after the moves
- Failure paths: link-resolution gate, `doc_version --check` bump gate, `gen_ai_index --check` staleness

## Acceptance
- [x] `git mv` done for the three record groups; `.ai/` holds only runtime state
- [x] Controlled-doc path references rewritten depth-aware; zero broken links (`check_docs` OK, 547 links)
- [x] Tool path constants updated; generated artifacts regenerated (`tracking/task-cards/INDEX.md`, `.ai/STATUS.md`, `docs/context-map.md`)
- [x] Every changed controlled doc bumped once (`doc_version --check` OK, 44 changed docs all bumped)
- [x] `python tools/verify.py --force` exit 0 (50.91s: 8/8 doc gates incl. selftest 13 classes, 6/6 CTest, 49/49 `build_os` incl. golden + 34 Bochs rounds)
- [x] Two tickets deleted; `.ai/inbox/` otherwise untouched

## Documents to Sync
- [x] `.ai/STATUS.md` regenerated
- [x] `AGENTS.md` boundary wording (v0.11)
- [x] No traceability row change (no new FR/NFR)

## Actual Changes / Deviations (fill in when done)
- All whitelisted items implemented as proposed. 48 files rewritten by the depth-aware migration script (43 controlled docs + `.ai/README.md` + `.ai/handoff-practices.md` + generated `docs/context-map.md`); ADR-0048's from->to wording restored manually after the blanket rewrite. `tracking/README.md` created; `.ai/README.md` table reduced to runtime state.
- Tool fixes: `gen_ai_index.py` (`CARDS` -> `tracking/task-cards`, bug-log path, STATUS card links -> `../tracking/task-cards/`, docstring), `check_docs.py` (`defined_ids` bug-log path + selftest fixture writes `tracking/bug-log.md`), `check_context_budget.py` (task-card glob + hint), `gen_context_map.py` (3 development-log lines), `reflow_md.py` + `tools/README.md` (INDEX path). One deviation found and fixed mid-run: the selftest fixture still wrote `.ai/bug-log.md`, breaking the baseline (`undefined BUG-001`) — caught by `check_docs --selftest` before the full run.
- `doc_version.py --check` initially flagged 43 unbumped docs; bumped in a loop to 44 changed docs all bumped (ADR-0048 new + README pre-bumped). Receipt to `matum` not sent — ticket §5 says none is required absent a layout conflict (none hit).
- Evidence: `check_docs` OK (84 docs, 547 links, 48 ADRs, 2 tech-selection syncs) + selftest OK (13 error classes); full `verify.py --force` PASS in 50.91s.
