---
title: Atalanta AI Collaboration Contract
doc_id: AGENTS
version: 0.11
status: Accepted
owner: funnyddq
last_reviewed: 2027-01-01
source_of_truth: false
---

# AGENTS.md — AI Collaboration Contract

**This is the first document any AI collaborator must read.** It contains summaries and quick references only; authoritative definitions live in the linked documents. When documents disagree, follow §1, then §10.

## 1. Priority (highest first)

```
docs/charter.md (scope / principles / invariants)
  > Accepted ADRs in docs/adr/ (decisions and rationale)
  > docs/requirements.md (requirements and acceptance)
  > docs/high-level-design.md and any docs/design-*.md (layering / contracts / algorithms)
  > docs/traceability.md (coverage links)
  > docs/plan/ (progress and acceptance criteria)
  > docs/process/ (process rules)
  > code and comments
  > this file (summary)
```

If any two levels disagree, handle it per §10. **Never "quietly unify" them.**

Changing any controlled document follows [`docs/process/change-control.md`](docs/process/change-control.md).

**Default development language is English**: new code, comments, documentation, ADRs, task cards, handoff records and commit messages are written in English. Going forward, new controlled documents pair the authoritative English source (`docs/`) with a Chinese mirror (`docs/zh-Hans/`, `source_of_truth: false`, same `doc_id`/`adr_id` as English, no `version` bump for Chinese-only edits; historical documents remain untouched for now).

## 2. Before every task

1. Read this file, `.ai/STATUS.md` (auto-generated board, <= 6 KB) and the latest record under `.ai/sessions/` (`docs/development-status.md` is a milestone-level snapshot read on demand; daily L0/L1/L2 tasks do not manually edit `development-status.md` or `tracking/development-log.md`).
2. Load context per the matrix in [`docs/process/ai-workflow.md`](docs/process/ai-workflow.md) §3 (at most 6 documents before starting).
3. Restate the goal and the related FR / INV / ADR. Where anything is vague, ask; do not guess.
4. Classify the change L0–L3 (§5). L2/L3 are marked "ADR required".
5. **Write the design proposal first, then create the task card** (§2.1, [`docs/process/task-card.md`](docs/process/task-card.md)). Yellow zone and above write implementation code only after the card reaches `status: Confirmed`.
6. Change only files on the card's whitelist. For correctness-related work, write the failing test first ([`docs/process/tdd-policy.md`](docs/process/tdd-policy.md)).
7. Run the verification required by §2.2. Handle failures per [`docs/process/tdd-policy.md`](docs/process/tdd-policy.md) §8.
8. Close the loop: tick the DoD ([`docs/process/definition-of-done.md`](docs/process/definition-of-done.md)), sync documents, write the handoff record, append this round's reusable pitfalls to [`.ai/handoff-practices.md`](.ai/handoff-practices.md) (write "none" when there are none), log real defects in already-committed repository code in [`tracking/bug-log.md`](tracking/bug-log.md) (uncommitted WIP fixes need no `BUG-NNN`), and commit per §9. Interaction follows the three tiers in [`docs/process/notification-protocol.md`](docs/process/notification-protocol.md).
9. Report with measured numbers; never fabricate test results.

### 2.1 A design proposal is mandatory before code

**Code may not be written for a change that is not described in the task card's "Design proposal" section.** At least five elements are required; a missing element means there is no proposal:

1. **Change points and files**: what changes in each file, one sentence per file.
2. **Approach**: data structures / interfaces / control flow; which module is reused and which layer is added.
3. **Compatibility and impact**: existing bytes, public API, boot/handoff contract or generated artifacts affected, and which existing tests or Golden files are impacted.
4. **Rejected alternatives and why**: at least one. A proposal without an alternative is not a proposal.
5. **Verification method**: case name plus the source of the expected value (specification table, external reference tool, or manual derivation).

L2/L3 require an `Accepted` ADR first; the card states the implementation approach only. If the implementation deviates from the proposal, **update the proposal first** and record the deviation at the end of the card. Never back-fill the proposal from the implementation.

### 2.2 Verification matrix quick reference

Authoritative source: [`docs/testing.md`](docs/testing.md) §1.1.

| Change type | Mandatory verification besides the build |
| --- | --- |
| Documentation / comments only (no generated artifacts, no tests) | Relevant document gates; do not rerun build or ctest |
| Kernel / boot code (pure logic) | Failing test first + module tests + boot smoke test |
| Boot chain / console output | Boot smoke test reaches the expected state + console contract tests + document sync |
| Generated artifacts | Regenerate + the matching `--check` script; never hand-edit the artifact |
| Adding or modifying CTest cases | Update `tests/test-cases.cmake` + regenerate `docs/test-cases.md` and `--check` |
| Configuration / defaults | `--show-config`-style Golden + precedence tests + document sync (when the project has configuration) |

Changing tests, generated artifacts, configuration or code is never "documentation only"; the boundary is defined in [`docs/testing.md`](docs/testing.md) §1.1.

### 2.3 Unified tiered verification entry (`tools/verify.py`)

Operational playbook: [`docs/process/dev-test-playbook.md`](docs/process/dev-test-playbook.md). Use targeted/fast tiers during TDD iteration and run full close-out **once** per task card when code is frozen (passing T3/T4 writes gitignored `.verify_stamp.json`; after Handoff doc edits, run `--gates-only` or rely on the explicit `[SKIP]` stamp reuse instead of re-running Bochs/CTest; pass `--force` to bypass the stamp). Judge pass/fail by exit code `0` (never by partial PASS lines):

```sh
python tools/verify.py --docs-only            # T0: 7 document/index/budget gates only (~3s)
python tools/verify.py --gates-only           # T0+: same 7 fast gates for post-Handoff closeout (~3s)
python tools/verify.py --only fb_console      # T1: build + targeted Bochs round(s) for TDD (~8-11s)
python tools/verify.py --fast                 # T2: doc gates + core 6-round parallel smoke + Golden (~20-25s)
python tools/verify.py                        # T3: doc gates + CTest + all 32 parallel Bochs rounds + Golden (~42s; stamps .verify_stamp.json)
python tools/verify.py --determinism          # T4: T3 + 2x build-only byte-identity SHA-256 check (~48s; stamps .verify_stamp.json)
python tools/verify.py --force                # ignore .verify_stamp.json and force full re-run
python tools/build_os.py --list               # list all 32 registered boot rounds (use -j 1 for serial debug)
```

## 3. Hard constraints quick reference

Full definitions: [`docs/charter.md`](docs/charter.md) §5.

| ID | One sentence |
| --- | --- |
| INV-01 | Specification, implementation and tests describe the same behavior consistently. |
| INV-02 | Generated artifacts are never hand-edited; they are regenerated. |
| INV-03 | Behavior that belongs to data is table-driven, not hardcoded. |
| INV-04 | Ordering that carries semantics is documented and tested. |
| INV-05 | The kernel links no third-party runtime; the host build depends only on Matum + Tatum and scripts only on the Python 3 standard library. |
| INV-06 | Every kernel panic carries a source location and a stable panic code. |
| INV-07 | The bootloader→kernel handoff (register / ABI contract) is a public contract. |
| INV-08 | The same sources produce a byte-identical image across repeated builds (Windows host; cross-host deferred, ADR-0003). |

Three rules with the same force as the invariants:

- **Generated artifacts**: registered in [`docs/index.md`](docs/index.md) §1.5. Change the source, regenerate, run `--check`; never edit the product.
- **Configuration**: when the project gains configuration items, every item changes in four places — built-in default, the precedence rule, documentation, and tests.
- **Panics and console output**: wording, codes and format are a machine-visible interface; changing them updates the tests and the documentation in the same batch.

## 4. Permission tiers

| Tier | May act autonomously | Must get confirmation first |
| --- | --- | --- |
| 🟢 Green | Run checks, add tests, fix document wording, format, read code and docs | — |
| 🟡 Yellow | Implement inside an approved task group, internal refactoring, add data rows, write document drafts | **Task card confirmation**; changes to task-group scope or acceptance criteria |
| 🔴 Red | Draft proposals only | Changing this file's red lines, language-visible behavior, public API / boot contract, verification matrix, deleting documents, generated-artifact contracts, Git history operations |

When in doubt, treat it as one level higher. Red-zone actions need confirmation whether or not they are already planned.

## 5. Change levels quick reference

Full trigger list: [`docs/process/change-control.md`](docs/process/change-control.md) §1.

| Level | Triggers | ADR |
| --- | --- | --- |
| L0 | Bug fix that matches an existing definition, comments, formatting, adding tests, document wording | No |
| L1 | Internal implementation details, pure data rows, local refactoring that keeps contracts, reordering planned tasks | No (task card is enough) |
| L2 | Language-visible or user-visible behavior, public API / boot contract, new artifact contracts, new runtime dependencies, verification-matrix changes | **Required** |
| L3 | This file's red lines, architecture invariants, project positioning and non-goals, the documentation framework itself | **Required + owner approval** |

When in doubt, treat it as one level higher. The level decides whether an ADR and a task card are needed; §2.2 decides what to run.

## 6. Single source of truth quick reference

| Fact | Sole source |
| --- | --- |
| Scope / principles / invariants | [`docs/charter.md`](docs/charter.md) |
| Term definitions | [`docs/glossary.md`](docs/glossary.md) |
| Requirements and acceptance | [`docs/requirements.md`](docs/requirements.md) |
| Decision rationale | `docs/adr/*` (only `Accepted` ADRs bind) |
| Technology choices and deferrals | [`docs/technology-selection.md`](docs/technology-selection.md) |
| Layering, module duties, boot chain and kernel contract | [`docs/high-level-design.md`](docs/high-level-design.md) |
| Coverage links | [`docs/traceability.md`](docs/traceability.md) |
| Security boundary and threat model | [`docs/security-privacy.md`](docs/security-privacy.md) |
| Build commands, environment limits, cross-platform conventions | [`docs/operations.md`](docs/operations.md) |
| Verification matrix and test strategy | [`docs/testing.md`](docs/testing.md) §1.1 |
| Document map and reading order | [`docs/index.md`](docs/index.md) |
| Generated artifacts and generators | [`docs/index.md`](docs/index.md) §1.5 |
| Current state | [`docs/development-status.md`](docs/development-status.md) |
| Historical facts | [`tracking/development-log.md`](tracking/development-log.md) (append-only) |
| Task authorization and design proposals | `tracking/task-cards/*` |
| Defect records | [`tracking/bug-log.md`](tracking/bug-log.md) |

Runtime numbers (test counts, document counts, ADR counts) live only in [`docs/development-status.md`](docs/development-status.md) and must be measured by command, never recalled from memory.

> **Tool-private memory is not a source of truth.** Anything that must survive across different AI tools belongs in `docs/` or `.ai/`. Local notes kept by one tool are derived copies and carry no authority.

## 7. Terminology red lines

Use only the names defined in [`docs/glossary.md`](docs/glossary.md). Typical misuse: calling a "generated artifact" an "auto file", a "gate" a "check", a "Golden" a "reference", a "token" a "symbol", or the "single source of truth" a "main document". New terms require a glossary entry first (L2, ADR required).

## 8. Absolute prohibitions

- Writing implementation code in the yellow zone or above without a task card, or without a design proposal; changing files outside the card's whitelist.
- Asserting that a feature exists or is complete without reading code, docs and tests.
- Updating Golden files, loosening criteria, deleting cases or skipping tests to make a suite pass; fabricating test records.
- Hand-editing generated artifacts instead of regenerating them and running the matching `--check`.
- Introducing dependencies from the "not now" list in [`docs/technology-selection.md`](docs/technology-selection.md); treating an external tool's behavior as this project's design standard.
- Disabling warnings or lowering warning levels to hide a problem.
- Overwriting the user's uncommitted changes; making changes unrelated to the task.
- Committing or pushing without §9 authorization, or running destructive Git operations (`reset --hard`, `push --force`).
- Leaving open items in the conversation instead of writing them into the status/log.
- Marking an ADR `Accepted` on your own; deleting a controlled document.
- Skipping the session handoff record, or writing one without a card number.
- Modifying any repository outside `atalanta`: sibling repos (`tatum`, `matum`, etc.) are strictly read-only. The sole write exception is creating a new 5-section handoff ticket (`Facts → Evidence → Requests → Acceptance → Receipt`) under the target repo's `.ai/inbox/` (create-only; never edit or delete existing files there). Recipients delete the incoming ticket once completed.

## 9. Commit conventions

```
<type>(<scope>): <anchor> <description>
```

`type`: feat | fix | perf | refactor | test | docs | build | ci | chore | style | revert. `scope`: kernel | boot | docs | build | tests | ci. The body follows a blank line, expands what changed and how it was verified, and carries the anchor (TC-x / ADR-x / INV-xx / version change). English only.

**Commit authorization** comes only from an explicit user request in the current round, or from an approved plan that explicitly says "one commit per batch". Authorization is limited to that plan. **Direct-commit rule**: when the user replies "commit" and code/tests have not changed since this round's green T3/T4 run (including after Handoff doc edits), run `git add` + `git commit` directly (relying on `.githooks/pre-commit`); **never** re-run `verify.py`, CTest, or Bochs.

Before committing, `.githooks/pre-commit` must pass: `check_docs.py`, `gen_test_docs.py --check`, `doc_version.py --check`, `gen_ai_index.py --check`, and `check_context_budget.py`. The hook is local configuration; run `git config core.hooksPath .githooks` once after cloning. Controlled documents are version-bumped before the commit and never bumped twice in the same commit ([`docs/process/document-versioning.md`](docs/process/document-versioning.md)).

Markdown prose is written one paragraph per physical line and never hard-wrapped ([`docs/index.md`](docs/index.md) §5).

## 10. When documents disagree

1. Stop implementing.
2. Record the deviation in the current handoff record under `.ai/sessions/`; if a task card is involved, also record it in the card's "Actual changes / deviations".
3. State the two conflicting sources, the priority you believe applies, and the recommended action (add an ADR / fix the document / revert the code).
4. Wait for a human decision. **Do not pick one side and change it so things "look consistent".**
