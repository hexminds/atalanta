---
title: Adopt the tracking/ directory boundary for uncontrolled project records
adr_id: ADR-0048
version: 0.1
status: Accepted
owner: funnyddq
last_reviewed: 2027-01-01
deciders: funnyddq
date: 2027-01-01
category: adr
source_of_truth: false
---

# ADR-0048 Adopt the tracking/ directory boundary for uncontrolled project records

Technology-selection sync: N/A — repository-layout governance ADR; it introduces no language, toolchain or algorithm choice.

## 1. Context

The 2027-01-01 `matum` handoffs (`20270101-matum-tracking-dir-alignment.md` and its duplicate `20270101-matum-tracking-relocation.md`, anchored to `matum` TC-0357 / commit `a63e997`) relocate project-level, uncontrolled tracking and audit records out of `.ai/` and `docs/` into a top-level `tracking/` directory: `.ai/task-cards/` -> `tracking/task-cards/`, `.ai/bug-log.md` -> `tracking/bug-log.md`, `docs/development-log.md` -> `tracking/development-log.md`. `.ai/` is reserved strictly for AI collaboration runtime state (`inbox/`, `sessions/`, `handoff-practices.md`, `STATUS.md`, `README.md`); `.ai/inbox/` is unchanged (cross-repo Red Line #11). `docs/` holds controlled specifications only.

In `atalanta` the matching paths existed before this migration (`.ai/task-cards/` with 70 cards, `.ai/bug-log.md`, `docs/development-log.md`). Measured impact before the migration: 43 controlled-doc lines mentioned `.ai/task-cards`, 41 controlled docs mentioned `development-log.md` (22 of them with markdown links that `tools/check_docs.py` gate-checks for resolution), and 5 tool scripts hardcoded the old paths (`gen_ai_index.py`, `check_docs.py`, `check_context_budget.py`, `gen_context_map.py`, `reflow_md.py`).

## 2. Decision

Adopt the same boundary as `matum` TC-0357:

1. Move the tracking records with `git mv` (content untouched): `.ai/task-cards/` -> `tracking/task-cards/`, `.ai/bug-log.md` -> `tracking/bug-log.md`, `docs/development-log.md` -> `tracking/development-log.md`. Keep `.ai/inbox/`, `.ai/sessions/`, `.ai/handoff-practices.md`, `.ai/STATUS.md`, `.ai/README.md` in place.
2. Update every controlled document that references the old paths in the same batch — a mechanical path-only migration (links, backticked paths, text mentions), not a content or decision rewrite; each changed controlled document is version-bumped once via `doc_version.py`.
3. Update the repo-local tooling that hardcodes the old paths (`tools/gen_ai_index.py`, `tools/check_docs.py`, `tools/check_context_budget.py`, `tools/gen_context_map.py`, `tools/reflow_md.py`, `tools/README.md`) and regenerate the generated artifacts (`tracking/task-cards/INDEX.md`, `.ai/STATUS.md`, `docs/context-map.md`).
4. Historical `SESSION-*.md` records and closed historical `TC-*.md` cards are **not rewritten**; their internal old-path mentions remain historical record. `docs/zh-Hans/` mirrors carry no old-path references (verified 0) and stay untouched.

## 3. Consequences

- Positive: one consistent cross-repo boundary — uncontrolled audit records in `tracking/`, AI runtime state in `.ai/`, controlled specifications in `docs/`; aligns with `matum` and closes both duplicate handoff tickets.
- Negative: a one-time wide-but-shallow diff (about 45 controlled documents with path-only edits); historical session/card records now contain stale path mentions, accepted as historical.
- What becomes harder: nothing ongoing; the path constants live in 5 tool scripts.
- What must be updated in the same batch: the moves, the controlled-doc path rewrites (each bumped once), the tool path constants, `.ai/README.md` and `AGENTS.md` boundary wording, generated indexes and `docs/context-map.md`.

## 4. Alternatives considered

| Alternative | Why it was rejected |
| --- | --- |
| Adopt `tracking/` but keep `tracking/development-log.md` in place | Leaves a controlled-doc inconsistency with `matum`'s full boundary and fails both tickets' alignment intent. |
| Keep `tracking/task-cards/` and only update `AGENTS.md` wording | Creates a permanent divergence from `matum` and leaves the handoff tickets unaddressed. |
| Rewrite historical `SESSION-*.md` and closed `TC-*.md` path mentions | Rejected by both tickets; historical records stay untouched. |

## 5. Verification method

- `python tools/verify.py --force` exit 0: `check_docs` (no broken links after the path rewrite), `doc_version --check` (every changed controlled doc bumped once), `gen_ai_index --check`, `gen_context_map --check`, `check_context_budget`, CTest and the Bochs rounds (no kernel/build bytes change).
- `git status` confirms `.ai/inbox/` untouched and `git check-ignore -v` confirms `.ai/inbox/*` stays ignored; `tracking/` is version-controlled.
- Expected values come from the handoff tickets and the measured impact counts above.
