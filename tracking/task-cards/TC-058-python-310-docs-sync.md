---
card_id: TC-058
title: Sync Python minimum version 3.10 across documentation and doctor remediation text
level: L0
status: Done
owner: funnyddq
created: 2026-12-28
related_fr: []
related_adr: []
related_task: [TC-056, TC-057]
---

# TC-058 Sync Python minimum version 3.10 across documentation and doctor remediation text

## Goal
Make every current document and tool hint state the same Python floor as the hooks and `tools/doctor.py` (Python 3.10+), so no contributor is told 3.9 is sufficient.

## Design Proposal (5 Elements)
1. **Change points and files**: update the environment requirement rows in `docs/operations.md` and `docs/getting-started.md`, the two Python version mentions in `docs/process/environment-reproducibility.md`, the Python floor sentence in `tools/README.md`, and the stale comment/remediation string in `tools/doctor.py`.
2. **Approach**: documentation wording plus one user-facing remediation string; no control flow, data structure or interface changes. The authoritative floor remains enforced by `.githooks/pre-commit`, `.githooks/commit-msg` and `tools/doctor.py` (`sys.version_info >= (3, 10)`, TC-056).
3. **Compatibility and impact**: no kernel, boot, image, test, Golden or contract change; no generated-artifact contract change. Only document text and the doctor `fix` hint change.
4. **Rejected alternatives**: lowering the hook/doctor check back to 3.9 was rejected because the uniform 3.10 floor is the owner requirement and TC-056 already enforces it; adding an ADR was rejected because the change matches existing definitions (L0); leaving historical records (`.ai/sessions/`, `.ai/task-cards/`, `docs/development-log.md`) untouched follows the append-only rule.
5. **Verification method**: `python tools/verify.py --docs-only` (7 document gates, exit 0); `python tools/doctor.py` reports the `python` row `OK`; a repository grep confirms no Python-version `3.9` mention remains in current docs, tools or hooks.

## Files Allowed to Change (Whitelist)
- `docs/operations.md`
- `docs/getting-started.md`
- `docs/process/environment-reproducibility.md`
- `docs/development-status.md`
- `docs/development-log.md`
- `tools/README.md`
- `tools/doctor.py`
- `.ai/task-cards/TC-058-python-310-docs-sync.md`
- `.ai/task-cards/INDEX.md`
- `.ai/sessions/SESSION-20261228-02.md`
- `.ai/sessions/INDEX.md`
- `.ai/handoff-practices.md`
- `docs/context-map.md`

## Acceptance
- [x] Current docs and `tools/doctor.py` state Python 3.10+ everywhere
- [x] `python tools/verify.py --docs-only` passes (7/7 gates, exit 0)
- [x] `python tools/doctor.py` python row OK
- [x] Controlled documents bumped once per commit (`operations.md` 0.14 -> 0.15, `getting-started.md` 0.19 -> 0.20, `environment-reproducibility.md` 0.3 -> 0.4, `development-status.md` 0.73 -> 0.75, `development-log.md` 0.69 -> 0.71)
- [x] Generated indexes regenerated (`gen_ai_index.py`, `gen_context_map.py`)

## Actual Changes / Deviations
- Updated the Python floor from 3.9 to 3.10 in `docs/operations.md`, `docs/getting-started.md`, `docs/process/environment-reproducibility.md` and `tools/doctor.py` (comment + `fix` string), and added the 3.10+ requirement to `tools/README.md`.
- Recorded the TC-056/TC-057/TC-058 rounds in `docs/development-status.md` and `docs/development-log.md`; added `.ai/handoff-practices.md` §16; regenerated the `.ai` indexes and `docs/context-map.md`.
- Merge resolution: upstream `643136f` claimed TC-057 for the Python 3.10+ startup gate in `tools/env_config.py` and all `tools/*.py` entries; this documentation-sync card was renumbered from TC-057 to TC-058, and the `.ai/task-cards/INDEX.md` conflict was resolved by regenerating the index instead of hand-editing it (INV-02).
- Deviations: none.
