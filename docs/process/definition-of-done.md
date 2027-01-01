---
title: Definition of Done (DoD)
doc_id: PROC-DOD
version: 0.6
status: Accepted
owner: funnyddq
last_reviewed: 2027-01-01
source_of_truth: true
---

# Definition of Done (DoD)

> This file is the **sole source for completion criteria**. It breaks "all satisfied" into checkable items and lists the most common forms of fake completion.

## 1. Three levels

| Level | Applies to | Who judges |
| --- | --- | --- |
| Task | One task card or one batch | Executor self-check |
| Batch | The complete change behind one commit | Executor + gate scripts |
| Stage | One roadmap task group | Owner acceptance + status rewrite |

## 2. Task checklist

- [ ] Change is complete; `git diff` has no unrelated files
- [ ] The verification required by [`../testing.md`](../testing.md) §1.1 was run
- [ ] New or changed behavior has tests; bug fixes have a reproducing case
- [ ] No new compiler warnings
- [ ] Generated artifacts were regenerated and checked
- [ ] Documents are in sync (design, status, log, traceability)
- [ ] Technology-selection sync line written (or `N/A + reason`) and the referenced selection section backfilled (ADR-0047)
- [ ] New reusable pitfalls were synced to [`.ai/handoff-practices.md`](../../.ai/handoff-practices.md)
- [ ] Open items are in the status "open items" table, not only in the conversation

## 3. Batch checklist (before committing)

```sh
python tools/check_docs.py --selftest
python tools/gen_test_docs.py --check
python tools/doc_version.py --check
python tools/gen_ai_index.py --check
python tools/check_context_budget.py
python tools/check_context_budget.py --boot
python tools/gen_context_map.py --check
git diff --check
```

Build and test when code changed:

```sh
cmake --build build --config Debug
ctest --test-dir build -C Debug --output-on-failure
cmake --build build --config Release
ctest --test-dir build -C Release --output-on-failure
```

- [ ] Debug and Release are both fully green; the case count matches the status baseline
- [ ] Build logs have zero warnings
- [ ] The commit message carries `type(scope):` and an anchor

## 4. Stage checklist

- [ ] Every acceptance criterion in the roadmap task group has measured evidence
- [ ] `.ai/STATUS.md` was refreshed via `python tools/gen_ai_index.py` (daily tasks do not rewrite `development-status.md` or `tracking/development-log.md`; those are updated only at milestone boundaries, with numbers measured by command)
- [ ] Traceability rows are updated
- [ ] Owner acceptance passed; failed items return to "open items"

## 5. Six kinds of fake completion

1. Running only the relevant tests when the matrix requires the full suite.
2. Running only one configuration; green Debug does not imply green Release.
3. Editing a generated artifact without regenerating.
4. Changing expected values to make tests green.
5. Documenting "implemented" with no matching test.
6. Leaving open items in the conversation.

## 6. Report format

After every change, report: what changed, scope, new tests, commands run, test results (pass/fail counts and SKIP reasons), and open items. Documentation-only changes use the same format with the document gates as the test results. Never fabricate numbers.
