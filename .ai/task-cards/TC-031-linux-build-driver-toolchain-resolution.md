---
card_id: TC-031
title: Linux build-driver toolchain resolution
level: L1
status: Done
owner: funnyddq
created: 2026-12-23
related_adr: [ADR-0031]
related_inv: [INV-05, INV-08]
---

# TC-031 Linux build-driver toolchain resolution

## Goal

Extend `tools/build_os.py`'s `find_exe` sibling-repository candidate lists so the Linux/macOS builds of Matum and Tatum are discovered. The Linux layout keeps the `bin/<Config>/` directory and drops only the `.exe` extension: `../matum/build/matumc`, `../matum/build-release/matumc`, `../tatum/build-release/bin/Release/tatum`, `../tatum/build-release/bin/Release/tatum-link`, and the `../tatum/build/bin/Debug/` counterparts. No kernel or image behavior changes; this only widens host-toolchain discovery.

## Basis

- Decision: [`docs/adr/0031-cross-host-byte-identity-masm-tatum-win64.md`](../../docs/adr/0031-cross-host-byte-identity-masm-tatum-win64.md) (`Proposed` - this card implements the Atalanta-side slice; the card is L1 and does not require the ADR to be `Accepted` first).
- Invariants: INV-05 (Python 3 standard library only - the change is candidate-path data, no new dependency), INV-08 (the images and golden hashes are unchanged on Windows because the `.exe` entries still resolve first).

## Change Level and Rationale

L1. Internal build-tooling detail (toolchain discovery); no kernel, user-visible, artifact-contract, or verification-matrix change. ADR-0031 is the L2 strategy record and is referenced for context, not required for this card.

## Design Proposal (mandatory before coding)

1. **Change points and files**: `tools/build_os.py` - extend the `MATUMC`, `TATUM` and `TATUM_LINK` candidate lists with the extension-less Linux/macOS sibling paths.
2. **Approach**: append the extension-less siblings after the existing `.exe` entries in each `find_exe` call. `find_exe` already returns the first existing path and falls back to `shutil.which`, so Windows keeps resolving the `.exe` entries and Linux/macOS resolve the extension-less entries; no control-flow change.
3. **Compatibility and impact**: existing Windows resolution is unchanged (the `.exe` entries still match first; the appended paths do not exist on Windows); the built images and `tools/golden-images.sha256` are unchanged; `BOCHS` resolution is untouched.
4. **Rejected alternatives and why**: a `sys.platform` branch that swaps the candidate list (rejected - duplicates the list for no gain when extension-less entries are simply non-existent on Windows); a runtime helper that strips `.exe` (rejected - the Linux tatum layout is `bin/Debug/` for the debug build and `bin/Release/` for the release build, so a mechanical strip would not reproduce the real paths).
5. **Verification method**: on Windows run `python tools/build_os.py --check-golden` (regression: the toolchain still resolves and the golden hashes still pass). The Linux sibling paths were confirmed to exist during planning (`build/matumc`, `build-release/matumc`, `tatum/build-release/bin/Release/tatum` and `tatum-link`, `tatum/build/bin/Debug/tatum` and `tatum-link`). End-to-end Linux build is deferred to Matum M1-M3 (ADR-0031 phasing B).

## Files Allowed to Change (whitelist)

- `tools/build_os.py`
- `.ai/task-cards/TC-031-*.md`, `.ai/task-cards/INDEX.md` (regenerated)

## Explicitly Forbidden

- Changing the boot/kernel build pipeline, the image layout, or the golden hashes
- Adding a `sys.platform` branch or any third-party dependency (INV-05)
- Hand-editing generated artifacts (INV-02)
- Touching the Matum or Tatum repositories (out of scope for Atalanta)

## Test Plan

- Modified test: none (no kernel behavior change).
- Red-phase command and expected failure: n/a (no behavior change to observe; the change only adds non-matching candidates on Windows).
- Failure paths: if a Linux sibling path is mistyped, `find_exe` silently skips it and falls back to `PATH`, so a future Linux build would either resolve via `PATH` or fail at the `missing tools` guard.

## Acceptance

- [x] Windows `--check-golden` still passes (no regression)
- [x] Verification row from AGENTS.md section 2.2 applied
- [x] Generated artifacts regenerated and checked
- [x] Controlled documents bumped once
- [x] Commit message carries a type prefix and an anchor

## Documents to Sync

- [x] `docs/adr/0031-cross-host-byte-identity-masm-tatum-win64.md` (new, `Proposed`), `docs/adr/README.md`
- [x] `.ai` card/index

## Actual Changes / Deviations (fill in when done)

- **Changes**: `tools/build_os.py` (landed in commit `93f567a`) — the `MATUMC`, `TATUM` and `TATUM_LINK` `find_exe` candidate lists gained the extension-less Linux/macOS sibling paths (`../matum/build/matumc`, `../matum/build-release/matumc`, `../tatum/build-release/bin/Release/tatum` and `tatum-link`, `../tatum/build/bin/Debug/tatum` and `tatum-link`) appended after the existing `.exe` entries, so Windows still resolves the `.exe` entries first (INV-08) and Linux/macOS resolve the suffix-less entries; no control-flow change and no new dependency (INV-05). ADR-0031 and its `docs/adr/README.md` row were added `Proposed`; this card is finalized to `Done` with the acceptance and document-sync evidence recorded, and `.ai/task-cards/INDEX.md` regenerated.
- **Verification**: `python tools/build_os.py --check-golden` → 32 checks passed (0 failed), including `golden_image` (root hash unchanged; INV-08); the document gates (`check_docs.py`, `gen_test_docs.py --check`, `doc_version.py --check`, `gen_ai_index.py --check`, `check_context_budget.py`, `check_context_budget.py --boot`, `gen_context_map.py --check`) re-run green.
- **Deviations**: none. End-to-end Linux build remains deferred to Matum M1-M3 (ADR-0031 phasing B); ADR-0031 stays `Proposed` and NFR-04 stays `Deferred`.
