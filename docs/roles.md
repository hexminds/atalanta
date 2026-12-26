---
title: Roles and Responsibilities
doc_id: ROLES
version: 0.2
status: Accepted
owner: funnyddq
last_reviewed: 2026-12-26
category: overview
source_of_truth: true
---

# Roles and Responsibilities

> Roles are hats, not headcount. The project is carried by the owner working with AI collaborators; one person may wear several hats. Permission tiers are in [`AGENTS.md`](../AGENTS.md) §4; this file defines duties and reading paths.

## 1. Role table

| Code | Role | Core responsibilities | Decision rights |
| --- | --- | --- | --- |
| `OWNER` | Project lead | Scope, priority, release, L3 decisions; maintains the charter, roadmap and status snapshot | Approves L2/L3, red-zone actions and releases |
| `A` | AI agent | Implements, tests, documents and verifies per the task card and permission tier | Autonomous in the green zone; yellow zone limited to the card; red zone drafts only |
| `ARCH` | Architecture designer | Maintains the high-level design; reviews cross-module changes and invariants | Proposes and reviews; cannot accept an L3 ADR alone |
| `D` | Developer | Implements, adds tests and keeps documents in sync | L0/L1 within the card; L2/L3 need an ADR and confirmation |
| `T` | Tester | Test design, failure reproduction, regression judgement | May block a completion recommendation on a gate failure |
| `REV` | Reviewer | Consistency, traceability and red-line checks | Raises findings; does not decide scope |
| `DOC` | Documentation maintainer | Document map, glossary, versions and gates | Proposes structure; L2/L3 still need an ADR and owner approval |

## 2. Reading paths

| Role | Read first |
| --- | --- |
| `OWNER` | `AGENTS.md` §1/§4/§5 → charter → development-status → roadmap → ADR index |
| `A` | `AGENTS.md` → index → development-status → latest handoff → process/ai-workflow §3 |
| `ARCH` | charter → high-level-design → ADR index → traceability |
| `D` | index → roles → charter/glossary/requirements → high-level-design → process/ai-workflow |
| `T` | roles → testing → test-cases → requirements → traceability |
| `REV` | `AGENTS.md` §8 → index §1 → roles → traceability → ADR index → development-log |
| `DOC` | roles → index → glossary → process/document-versioning → tools/check_docs.py |

## 3. Decision boundaries

- L0/L1 act autonomously inside the task card.
- L2 requires an `Accepted` ADR and a `Confirmed` card; the AI never marks an ADR `Accepted` alone.
- L3 additionally requires explicit owner approval.
- When a boundary is unclear, treat it one level higher.

## 4. Maintenance

Adding or renaming a role is L2 and updates this file, [`index.md`](index.md), and [`AGENTS.md`](../AGENTS.md) §4 in the same batch.
