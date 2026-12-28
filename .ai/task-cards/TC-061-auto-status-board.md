---
card_id: TC-061
title: Replace manual development-status.md closeout with auto-generated .ai/STATUS.md
level: L1
status: Done
owner: funnyddq
created: 2026-12-28
completed: 2026-12-28
related_fr: []
related_adr: []
related_task: [matum TC-0198, tatum TC-473]
---

# TC-061 Auto-Generated `.ai/STATUS.md` & Zero-Manual-Status Daily Closeout

## Goal

Eliminate the recurring time and token cost of manually rewriting `docs/development-status.md` and `docs/development-log.md` on every task closeout and reading `development-status.md` whole at every session start. Generate a deterministic, compact `.ai/STATUS.md` (<= 6 KB) via `tools/gen_ai_index.py`, switch session startup to `.ai/STATUS.md` + latest `SESSION`, and demote `docs/development-status.md` to milestone-only snapshots.

## Design Proposal (5 Elements)

1. **Change points and files**:
   - `tools/gen_ai_index.py`: generate and `--check` `.ai/STATUS.md` alongside `.ai/sessions/INDEX.md` and `.ai/task-cards/INDEX.md`, derived purely from repo files (cards, sessions, `docs/adr/[0-9]*.md`, `.ai/bug-log.md` Open bugs) with zero git-HEAD/timestamp drift.
   - `tools/check_context_budget.py`: add `.ai/STATUS.md` (6 KB cap) to `RULES`; switch `boot_files()` to read `.ai/STATUS.md` instead of `docs/development-status.md`.
   - `AGENTS.md`: update §2 startup reading so sessions start from `AGENTS.md` + `.ai/STATUS.md` + latest `SESSION` and daily tasks do not manually rewrite `docs/development-status.md` / `docs/development-log.md`.
   - `docs/process/dev-test-playbook.md`: update Stage 1 startup reading and Stage 5 closeout to use `.ai/STATUS.md` via `python tools/gen_ai_index.py`.
   - `.ai/STATUS.md`, `docs/context-map.md`, `.ai/task-cards/INDEX.md`, `.ai/sessions/SESSION-20261228-04.md`, `.ai/sessions/INDEX.md`: generated outputs and handoff.
2. **Approach**:
   - Keep `.ai/STATUS.md` bounded to counts + active non-Done cards + recent 5 cards + recent 5 sessions + Open bug IDs (~2 KB forever).
   - Keep `docs/development-status.md` intact as a milestone-level snapshot (read on demand, updated only at milestone boundaries).
3. **Compatibility and impact**:
   - Zero impact on kernel, bootloader, images, Golden hashes, or Bochs rounds (`INV-01`–`INV-08` preserved).
   - All 7 document gates and 6 CTest document checks remain green; startup boot tokens drop from ~8,068 to ~5,000.
4. **Rejected alternatives and why**:
   - **Embedding `git log` in `.ai/STATUS.md`**: rejected because commit advances `HEAD` and breaks `gen_ai_index.py --check`.
   - **Keeping manual `development-status.md` updates in daily closeout**: rejected because it duplicates card/session facts and triggers repeated size-trimming work.
5. **Verification method**:
   - Run `python tools/gen_ai_index.py` and `--check` → exit `0`, `.ai/STATUS.md` <= 3 KB.
   - Run `python tools/check_context_budget.py --boot` → exit `0` with reduced boot tokens.
   - Run `python tools/build.py -c debug --test` (6/6 CTest doc gates, no Bochs) and `python tools/verify.py --gates-only` → 7/7 gates PASS (exit `0`).

## Files Allowed to Change (Whitelist)

- `tools/gen_ai_index.py`
- `tools/check_context_budget.py`
- `AGENTS.md`
- `docs/process/dev-test-playbook.md`
- `.ai/STATUS.md`
- `docs/context-map.md`
- `.ai/task-cards/TC-061-auto-status-board.md`
- `.ai/task-cards/INDEX.md`
- `.ai/sessions/SESSION-20261228-04.md`
- `.ai/sessions/INDEX.md`

## Acceptance

- [x] `tools/gen_ai_index.py` generates and checks `.ai/STATUS.md` deterministically (<= 6 KB)
- [x] `tools/check_context_budget.py --boot` uses `.ai/STATUS.md` instead of `docs/development-status.md`
- [x] `AGENTS.md` (0.7→0.8) and `docs/process/dev-test-playbook.md` (0.6→0.7) updated and version-bumped `+0.1`
- [x] `python tools/build.py -c debug --test` (6/6) and `python tools/verify.py --gates-only` (7/7) pass (exit `0`)
