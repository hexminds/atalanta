---
title: Definition of Ready (DoR)
doc_id: PROC-DOR
version: 0.1
status: Accepted
owner: funnyddq
last_reviewed: 2026-12-18
source_of_truth: true
---

# Definition of Ready (DoR)

> DoR answers one question: **when may a task start changing code.** It pairs with [`definition-of-done.md`](definition-of-done.md): DoR prevents starting with insufficient information, DoD prevents closing with insufficient verification.

## 1. Six ready conditions

| # | Condition | How to judge | When unmet |
| --- | --- | --- | --- |
| 1 | Goal is decidable | State in one sentence which command's which output changes | Ask the user; do not guess |
| 2 | Scope has boundaries | List what this task will **not** do | Narrow or split the card |
| 3 | Basis is traceable | Point at a specification section, an ADR, or an existing file | Read first, then ask |
| 4 | Verification method is fixed | Name the test case or gate script | Design the test approach first |
| 5 | Authorization level is fixed | Classified L0–L3 | Obtain authorization for L2/L3 |
| 6 | Context is loaded | Required documents read per [`ai-workflow.md`](ai-workflow.md) §3 | Keep reading; do not infer |

Condition 1 is the most often skipped and the most expensive. "Make the console print a known string" is decidable; "improve the boot chain" is not.

## 2. Additional criteria by task type

| Task type | Also required |
| --- | --- |
| Kernel logic change | A test that currently fails (actual vs expected) |
| Boot chain / console change | The documented post-boot state, plus the negative cases |
| Data structure change | Before/after expressiveness comparison and affected call sites |
| Generator or gate | The current diff of the target file and the exit-code contract |
| Documentation only | Which gate decides it (`check_docs.py`, `doc_version.py`, ...) |

## 3. Four things that look ready but are not

1. **A state transition without a contract.** You know it should "work" but have not listed the post-boot state or the failure mode.
2. **An implementation without an independent expectation.** The implementation cannot be its own expected value.
3. **A scope that says "while we're at it".** Split it out or write it into Non-goals.
4. **A card without a design proposal.** The card exists but the five elements are missing.

## 4. Relation to the task card

The six conditions are exactly what the "Basis" and "Verification method" fields of the card require. If those cannot be filled in, DoR has not passed.

## 5. Exceptions

Exploratory work the user explicitly asks for may skip conditions 2 and 4, but the handoff must state "exploratory, no verification" and the work must not be committed to the default branch directly.
