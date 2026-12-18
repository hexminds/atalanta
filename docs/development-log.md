---
title: Development Log
doc_id: LOG
version: 0.2
status: Accepted
owner: funnyddq
last_reviewed: 2026-12-18
category: overview
source_of_truth: true
---

# Development Log

> **Append-only.** Each batch adds an entry; old entries are never rewritten. Locate sections with `grep -n '^## '`; the current state is in [`development-status.md`](development-status.md).

## 2026-12-18 — P1 Foundation (TC-001 / ADR-0001)

**Scope**: bootstrap the repository.

- Created the root governance files (`AGENTS.md`, `README.md`, contribution/security/support/community files, license, editor and formatting configuration) and the CI matrix.
- Created the C11 project: `atalanta_core` static library, `atalanta` executable, strict warnings and a CTest entry point.
- Created the controlled documentation framework: charter, glossary, requirements, technology selection, high-level design, traceability, security, operations, testing, coding style, roles, status, log, process documents, ADR-0001 and plans.
- Created the collaboration runtime: task card TC-001, session handoff, bug ledger and handoff practice index; the two indexes are generated.
- Created the gates: document framework with self-test, version lock, test-case documentation sync, `.ai` index sync, context budgets, context map sync and source formatting; all registered in CTest and in the pre-commit hook.

**TDD evidence**: the unit tests were authored before the implementations; with stub functions they failed their assertions, then passed after the implementations were filled in. Exact counts are in `.ai/sessions/SESSION-20261218-01.md`.

**Verification**: Debug and Release CTest runs green; document gates green; generated artifacts regenerate with no diff.

**Open items**: the placeholder `greet` command must be replaced in P2; sanitizer, fuzz and Golden infrastructure are deferred to P3.

## 2026-12-18 — Scaffold completion and verification

**Scope**: finish the P1 scaffold so the build, tests and every gate pass.

- Fixed the unit-test include name (`tests/unit/test.h`) so Debug and Release builds succeed.
- Corrected `test_core` expectations: `"Hello, Ada."` is 11 characters and needs 12 bytes including the NUL, so capacity 11 is rejected and capacity 12 returns 11.
- Replaced the session-handoff template example id with the non-matching placeholder `SESSION-<YYYYMMDD>-<NN>` so `check_docs.py` no longer treats it as an undefined reference.
- Added `.ai/inbox/.gitkeep`, synced `.ai/handoff-practices.md` and wrote `SESSION-20261218-02.md`.
- Verified Debug and Release CTest 9/9 and all document gates; regenerated the `.ai` indexes.

**Verification**: Debug and Release CTest both report 9/9 passed; `test_core` 7 checks and `test_opts` 21 checks with 0 failures; `check_docs.py`, `gen_test_docs.py --check`, `gen_ai_index.py --check`, `check_context_budget.py`, `gen_context_map.py --check` and `format.py --check` pass.

**Open items**: Git repository initialization and the initial commit await owner authorization; `doc_version.py --check` skips until then.

## 2026-12-18 — Re-target to the Matum+Tatum kernel (docs only)

**Scope**: re-target Atalanta from the former C11 CLI scaffold to a Matum+Tatum x86 kernel, updating documents only (B scheme) per the owner's decision. No new Session/TC cards added; no Git repository created.

- Rewrote charter, requirements, high-level design, technology selection, glossary, roadmap, operations, testing, traceability, security-privacy and coding style to the kernel target.
- Updated the root and process documents (README, SECURITY, SUPPORT, index, AGENTS, process/*) to remove C11/CLI/greet content.
- Updated the existing card TC-001 and sessions SESSION-01/02 to reflect the kernel target; the temporary C11 scaffold is now superseded.
- Kept the append-only entries above intact; C11 scaffold removal, Git initialization and new task cards remain deferred pending owner approval.

**Verification**: documentation gates re-run; generated indexes regenerated.
