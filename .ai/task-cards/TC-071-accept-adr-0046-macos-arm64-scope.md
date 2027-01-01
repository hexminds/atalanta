---
card_id: TC-071
title: Accept ADR-0046 and sync macOS arm64 host scope wording
level: L2
status: Done
owner: funnyddq
created: 2027-01-01
related_fr: [FR-01, NFR-04]
related_adr: [ADR-0046]
related_task: []
---

# TC-071 · Accept `ADR-0046` and Sync Platform Scope

Authorized by the owner's explicit selection of "批准 ADR-0046（推荐）" in this round; `ADR-0046` was previously drafted as `Proposed` in `ae779cb`.

## Goal

Promote `ADR-0046` to `Accepted` and synchronize `FR-01`, `NFR-04`, `docs/charter.md` §2 and `docs/operations.md` §1–§3 so the documented macOS arm64 scope matches the decision without claiming delivered support.

## Basis
- Specification clause: `docs/requirements.md` `FR-01`, `NFR-04`; `docs/charter.md` §2; `INV-01`
- ADR: `ADR-0046` (`Accepted` in this batch), `ADR-0003` (`Accepted`, Windows-first), `ADR-0031` (`Rejected`, cross-host byte identity)
- Upstream handoff: `.ai/inbox/MATUM-20270101-adr-macos-arm64-support.md` (`matum` ADR 0054 v0.3)

## Change Level and Rationale
L2: user-visible platform scope and requirement wording change, backed by an `Accepted` ADR (`ADR-0046`); no code, boot contract, Golden baseline or CI job changes.

## Design proposal
1. **Change points and files**:
   - `docs/adr/0046-macos-arm64-host-target-scope.md`: `status: Proposed` -> `Accepted`, `version: 0.1` -> `0.2`, remove draft banner, convert "Decision (proposed)" and "on acceptance" wording to settled decision.
   - `docs/requirements.md` (`v0.57` -> `v0.58`): `FR-01` notes approved macOS arm64 future scope (pending slice implementation/native verification) while Windows remains the implemented host; `NFR-04` cites `ADR-0046` for approved scope without changing its `Deferred` status.
   - `docs/charter.md` (`v0.5` -> `v0.6`): §2 capability row notes Windows implemented and macOS arm64 approved in scope pending verification.
   - `docs/operations.md` (`v0.15` -> `v0.16`): §1 adds a host-scope note distinguishing the implemented Windows image build path from approved-but-unverified macOS arm64 scope (ADR-0046).
   - `docs/adr/README.md` (`v0.65` -> `v0.66`): `ADR-0046` status -> `Accepted`.
   - `.ai/task-cards/TC-071-...`, `.ai/sessions/SESSION-20270101-04.md`, new receipt in `../matum/.ai/inbox/`, delete processed inbox ticket.
2. **Approach**: wording-only sync across five controlled documents, each bumped once; keep `FR-01` `Implemented` (Windows) and `NFR-04` `Deferred` so INV-01 is preserved (no unimplemented capability claimed as delivered). Reuse `ADR-0046` as the single source for the scope decision.
3. **Compatibility and impact**: no kernel/boot/CI/Golden changes; `check_docs` 0 broken links, `doc_version --check`, `gen_ai_index --check`, `check_context_budget` and `check_copyright` must pass. Cross-repo ADR tokens without local definitions are written as `matum ADR 0054` to avoid `check_docs` undefined-id errors.
4. **Rejected alternatives and why**:
   - *Claiming macOS arm64 as implemented*: rejected by INV-01 and ADR-0046 (no native arm64 `matumc` or `macos-latest` image build exists).
   - *Changing CI to `macos-latest` for the image build job*: rejected because the handoff only asks for scope alignment and requires native `matumc` arm64 support first.
5. **Verification method**: documentation-only change per `AGENTS.md` §2.2 → `python tools/verify.py --gates-only` (8/8 document gates, exit 0); no build/CTest/Bochs rerun. Expected values come from `ADR-0046` §2 and `FR-01`/`NFR-04`.

## Files Allowed to Change (whitelist)

- `docs/adr/0046-macos-arm64-host-target-scope.md`
- `docs/requirements.md`
- `docs/charter.md`
- `docs/operations.md`
- `docs/adr/README.md`
- `.ai/task-cards/TC-071-accept-adr-0046-macos-arm64-scope.md`
- `.ai/sessions/SESSION-20270101-04.md`
- `.ai/inbox/MATUM-20270101-adr-macos-arm64-support.md` (delete after processing)
- `../matum/.ai/inbox/` (create-only receipt)

## Explicitly Forbidden

- Changing `ADR-0003`, `ADR-0031`, CI workflow, kernel/boot sources or Golden manifest.
- Marking any other `Proposed` ADR accepted.

## Acceptance

- [x] `ADR-0046` `Accepted` with version bumped once (`0.1` -> `0.2`)
- [x] `FR-01`, `NFR-04`, `charter.md`, `operations.md`, `adr/README.md` synced and bumped once
- [x] `python tools/verify.py --gates-only` PASS
- [x] Processed inbox ticket deleted and receipt delivered to `matum/.ai/inbox/`

## Actual Changes / Deviations

- `docs/adr/0046-macos-arm64-host-target-scope.md`: `Proposed` -> `Accepted`, `v0.1` -> `v0.2`, draft banner replaced with an explicit "approved but not implemented/CI-verified" note, decision and consequences wording settled.
- `docs/requirements.md` (`v0.58`): `FR-01` now reads `Implemented (Windows)` with macOS arm64 approved in future scope (ADR-0046); `NFR-04` keeps `Deferred` and cites ADR-0046.
- `docs/charter.md` (`v0.6`) §2 and `docs/operations.md` (`v0.16`) §1: host scope note distinguishing implemented Windows image production from approved-but-unverified macOS arm64.
- `docs/adr/README.md` (`v0.66`): `ADR-0046` status -> `Accepted`.
- Regenerated `docs/context-map.md`, `.ai/STATUS.md`, `.ai/task-cards/INDEX.md`, `.ai/sessions/INDEX.md` (INV-02).
- Deleted `.ai/inbox/MATUM-20270101-adr-macos-arm64-support.md`; created 5-section receipt `../matum/.ai/inbox/ATALANTA-20270101-adr-0046-accepted.md`.
- Verification: `python tools/verify.py --gates-only` **PASS** (exit 0, `2.45s`): 8/8 document gates, `check_docs` 84 docs / 47 ADRs / 1903 id refs, `doc_version --check` 5 changed docs all bumped, `check_copyright` 27 files. No build/CTest/Bochs rerun per `AGENTS.md` §2.2 (documentation-only).
