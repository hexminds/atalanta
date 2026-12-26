---
card_id: TC-052
title: Add first-change walkthrough to getting-started and upgrade dev-test-playbook to 8-step lifecycle
level: L0
status: Done
owner: funnyddq
created: 2026-12-26
related_fr: []
related_adr: []
related_task: []
---

# TC-052 Add first-change walkthrough to getting-started and upgrade dev-test-playbook to 8-step lifecycle

## Objective
Improve newcomer onboarding in `atalanta` by adding a concrete first-kernel / userland-KEX change walkthrough to `docs/getting-started.md` and upgrading `docs/process/dev-test-playbook.md` to the unified 8-step tri-repo lifecycle (`Design -> Pre-Review -> Implement -> Verify -> Code Review -> Handoff -> Commit -> Push`) with an expanded Code Review checklist and bottom-up Push ordering.

## Design Proposal (5 Elements)
1. **Change points and files**:
   - `docs/getting-started.md` (`0.18 -> 0.19`): add §5 First Kernel / Userland KEX Change Walkthrough covering `kernel/`, `tools/kex_fixtures.py`, `tools/boot_tests.py`, and targeted `python tools/verify.py --only <round>` iteration.
   - `docs/process/dev-test-playbook.md` (`0.4 -> 0.5`): update §1 flowchart to 8 steps, expand §3.2 Code Review checklist (Bootloader->Kernel ABI, panic format, `commit-msg`), and document Push authorization & tri-repo push order (`tatum -> matum -> atalanta`) in §6.
2. **Approach**: docs-only update preserving one-paragraph-per-line formatting and all existing `atalanta` invariants (`INV-01`–`INV-08`).
3. **Compatibility and impact**: zero boot, kernel, userland, or image byte changes.
4. **Rejected alternatives**: adding a separate tutorial file was rejected so newcomers still have a single entry point in `docs/getting-started.md`.
5. **Verification method**: `python tools/verify.py --docs-only` (7/7 gates exit 0).

## Allowed Files (Whitelist)
- `.ai/task-cards/TC-052-onboarding-walkthrough-and-8-step-playbook.md`
- `.ai/sessions/SESSION-20261226-09.md`
- `.ai/sessions/INDEX.md`
- `.ai/task-cards/INDEX.md`
- `docs/context-map.md`
- `docs/getting-started.md`
- `docs/process/dev-test-playbook.md`

## Acceptance
- [x] `python tools/verify.py --docs-only` passes (7/7 gates, exit 0)
- [x] `.githooks/pre-commit` and `.githooks/commit-msg` pass on commit
