# Draft Proposals: Remaining 2027-01-01 `matum` Governance Tickets

- **Status**: `Draft` — proposals only; no gate or implementation has been changed. Proposals 2 and 3 were drafted as `Proposed` ADRs in `docs/adr/0046-macos-arm64-host-target-scope.md` and `docs/adr/0047-tech-selection-four-elements-gate.md` (registered in `docs/adr/README.md` v0.65); Proposal 1 is deferred pending owner approval and `matum` layout stability.
- **Prepared**: 2027-01-01T21:59:00+08:00
- **Owner decision required**: yes, for all three items (L2/L3 per `AGENTS.md` §4/§5).
- **Tickets covered**: `20270101-matum-tracking-dir-alignment.md`, `20270101-matum-tracking-relocation.md` (duplicate pair), `MATUM-20270101-adr-macos-arm64-support.md`, `MATUM-20270101-tech-selection-adr-sync.md`.

---

## Proposal 1 · Adopt `tracking/` directory boundary (L3, ADR + owner approval)

### 1. Change points and files
- `git mv .ai/task-cards/ tracking/task-cards/` (69 cards, content untouched).
- `git mv .ai/bug-log.md tracking/bug-log.md`; `git mv docs/development-log.md tracking/development-log.md`.
- Keep `.ai/inbox/` (unchanged cross-repo Red Line #11), `.ai/sessions/`, `.ai/handoff-practices.md`, `.ai/STATUS.md`, `.ai/README.md`.
- Update 15 controlled markdown files that contain markdown links to `.ai/task-cards/` or `.ai/bug-log.md` (measured by `grep -rlE '\.ai/task-cards|\.ai/bug-log\.md' --include='*.md' docs/ AGENTS.md README.md CONTRIBUTING.md`), plus `AGENTS.md` (`version: 0.10` -> `0.11`), `.ai/README.md`, and plain-text references in active docs (71 total lines measured).
- Update hardcoded paths in `tools/gen_ai_index.py`, `tools/check_context_budget.py`, `tools/gen_context_map.py`, `tools/README.md`; check `tools/check_commit_msg.py`, `tools/check_docs.py`, `tools/check_copyright.py`, `tools/verify.py` for path assumptions (no hardcoded `.ai/task-cards` found in the latter four today).
- Regenerate `.ai/STATUS.md`, `.ai/task-cards/INDEX.md`, `.ai/sessions/INDEX.md` and `docs/context-map.md`; bump every modified controlled doc once (`doc_version.py --check`).

### 2. Approach
Follow `matum` TC-0357 (`a63e997`) boundary: `tracking/` holds uncontrolled project-level audit records, `.ai/` holds AI collaboration runtime state, `docs/` holds controlled specifications only. `tools/check_docs.py` `controlled_files()` scans `AGENTS.md` + `docs/**/*.md`, so the migration must update link targets in those 15 files or `check_docs` fails on broken links. Historical `SESSION-*.md` and closed `TC-*.md` files are **not rewritten** (per both tickets), but their relative references to `.ai/task-cards/TC-xxx` become stale paths; accept this as historical record or add an explicit note in `.ai/README.md`.

### 3. Compatibility and impact
- No kernel/boot/generated-image bytes change; no Golden impact.
- Generated indexes and `docs/context-map.md` change paths; `check_context_budget.py` tracking-file cap entries change from `.ai/task-cards/TC-*.md` to `tracking/task-cards/TC-*.md`.
- `AGENTS.md` §6 single-source-of-truth table and §2/§8/§9 references must be updated in the same batch.
- Ticket duplication: `20270101-matum-tracking-dir-alignment.md` and `20270101-matum-tracking-relocation.md` request the same migration with slightly different file lists; consolidate into one L3 card.

### 4. Rejected alternatives and why
- *Adopt `tracking/` without moving `docs/development-log.md`*: rejected because both tickets align with `matum`'s full boundary, leaving a controlled-doc inconsistency.
- *Keep `.ai/task-cards/` and only update `AGENTS.md`*: rejected because it creates a permanent divergence from `matum` and leaves the two tickets unaddressed.
- *Rewrite historical `SESSION-*.md` links*: rejected by both tickets ("Do not rewrite historical closed task cards or historical session handoff notes").

### 5. Verification method
`python tools/verify.py --force` (exit 0; `check_docs` 0 broken links, `doc_version --check`, `gen_ai_index --check`, `gen_context_map --check`, `check_context_budget`, `check_copyright`), plus `git check-ignore -v` confirming `.ai/inbox/` remains ignored and `git status` showing no `.ai/inbox/` changes.

### Recommendation
**Defer to a dedicated L3 batch after owner confirmation of an Accepted ADR**; `../matum` itself currently has uncommitted `tracking/task-cards/TC-0360-...`, so its layout is still settling. Impact is measurable and bounded (15 controlled docs, 69 cards, 4 tools), not a small cleanup.

---

## Proposal 2 · macOS arm64 (Apple Silicon) host scope ADR (L2/L3, ADR required)

### Draft ADR-0046 (status: `Proposed` — do not mark `Accepted` autonomously)

**Title**: macOS arm64 (Apple Silicon) host target scope

**1. Context**: `matum` `ADR-0054` v0.3 (2027-01-01) includes macOS `arm64` as a first-class hosted target, noting `x86_64` delivered and `arm64` approved/pending slice implementation. `atalanta` currently has `ADR-0003` (`Accepted`: Windows-first, Linux/macOS deferred), `FR-01` Implemented on Windows, `NFR-04` Deferred, `ADR-0031` (`Rejected`: cross-host byte identity dropped after `Matum ADR-0040` moved Linux to ELF64/SysV), and `.github/workflows/ci.yml` builds the image only on `windows-latest`. `tools/build_os.py` already resolves extension-less Linux/macOS sibling toolchain paths, but there is no native macOS arm64 `matumc` build or CI run.

**2. Decision (Proposed)**: include macOS `arm64` (Apple Silicon) in `atalanta`'s **approved future host scope**, aligned with `matum` `ADR-0054` v0.3, while explicitly recording status as **Approved — pending slice implementation and native verification**. Windows remains the only implemented and CI-verified host. No claim of delivered macOS arm64 support; Rosetta 2 `x86_64` transition is a `matum` toolchain concern that `atalanta` consumes, not an `atalanta` implementation step.

**3. Consequences**: on acceptance, sync `FR-01`, `NFR-04`, `docs/charter.md` §2, `docs/requirements.md`, `docs/operations.md` §1–§3, `docs/adr/README.md` and `docs/index.md` (controlled docs, version bumps once). No code, Golden or CI change in the ADR batch. Review trigger: when `matum` ships an arm64 `x64-freestanding` `matumc` and a `macos-latest` arm64 image build passes.

**4. Alternatives considered**: (a) declare macOS arm64 out of `atalanta` scope — rejected because it breaks four-repo platform alignment; (b) claim macOS arm64 already supported — rejected because no native build or CI evidence exists (violates INV-01).

**5. Verification method**: document gates (`python tools/verify.py --gates-only`) after the acceptance sync batch; no boot rounds needed (documentation-only).

### Owner decision
Approve `ADR-0046` as `Proposed` and authorize the sync batch, **or** send a receipt stating `atalanta` keeps macOS arm64 deferred with no ADR change. `AGENTS.md` §8 forbids marking it `Accepted` autonomously.

---

## Proposal 3 · Technology-selection four-elements + gate (L2/L3, ADR + owner approval)

### 1. Change points and files
- `docs/technology-selection.md` (`v0.4` -> `v0.5`): add top "Writing principles" section — four elements (背景与问题 / 备选方案对比 / 结论与取舍理由 / 完整正/反代码示例), no one-line pseudo-code substitutes.
- `docs/process/task-card.md` (`v0.2` -> `v0.3`) template: add required item `技术选型同步：<path §x.y | N/A + reason>`; `docs/adr/0000-template.md` (`v0.2` -> `v0.3`): add selection-sync field; `AGENTS.md` (`v0.10` -> `v0.11` or `v0.12` if combined with Proposal 1): add delivery-checklist clause for "ADR `Proposed -> Accepted` writes selection context in the same batch; implementation close-out backfills actual diagnostics and regression case paths".
- `tools/check_docs.py`: add a gate for **newly added or newly `Accepted`** technical/architecture ADRs (diff against `HEAD` or an explicit allowlist of the 45 existing Accepted ADRs), requiring a corresponding `docs/technology-selection.md` section reference, four elements, and at least 2 complete fenced code blocks; pure license/governance ADRs may use an explicit `N/A` exemption. Extend `check_docs.py --selftest` with negative cases (missing code blocks, missing section reference).

### 2. Approach
Reuse `tools/check_docs.py`'s existing `check_adr()` / `check_traceability()` / `--selftest` machinery (stdlib only, INV-05). Scope the gate incrementally so the 45 existing Accepted ADRs are grandfathered; do not rewrite historical ADRs.

### 3. Compatibility and impact
- **Verification-matrix change** (`AGENTS.md` §2.2 / `docs/testing.md` §1.1): L2/L3, requires an Accepted ADR and owner approval before touching `check_docs.py`.
- `check_docs --selftest` error-class count increases from 8; any doc claiming that count must be synced.
- No kernel/boot/Golden impact.

### 4. Rejected alternatives and why
- *Enforce the four-elements rule on all 45 existing ADRs immediately*: rejected because it would force rewriting historical Accepted ADRs and violates "historical documents remain untouched".
- *Document-only rule with no gate*: rejected because the ticket's core requirement is automated leak prevention (layer 1).

### 5. Verification method
`python tools/check_docs.py --selftest` (positive + negative fixtures: missing 2nd code block, missing selection section link, `N/A` exemption on a governance ADR), then `python tools/verify.py --force` (8/8 doc gates, 6/6 CTest, 49/49 `build_os`).

### Owner decision
Approve an ADR for the gate + confirmation of the grandfathering rule, **or** adopt the documentation clauses (Green/Yellow) while deferring the gate to a later batch.

---

## Owner decision checklist

| # | Item | Decision needed | Recommended next step |
| --- | --- | --- | --- |
| 1 | `tracking/` relocation (2 duplicate tickets) | Approve L3 ADR + full 15-doc/4-tool migration, or defer | Defer until `matum` settles its own `tracking/` layout; deduplicate tickets |
| 2 | macOS arm64 ADR | Draft `ADR-0046` `Proposed` + sync docs, or reply "deferred" | Draft `Proposed` only, await owner acceptance |
| 3 | Tech-selection four-elements gate | Approve ADR + incremental gate, or docs-only first | Approve ADR with 45-ADR grandfathering rule |
