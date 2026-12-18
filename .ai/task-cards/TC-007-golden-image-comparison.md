---
card_id: TC-007
title: Golden image comparison for the deterministic build
level: L2
status: Draft
owner: funnyddq
created: 2026-12-18
related_adr: [ADR-0007]
related_inv: [INV-05, INV-08]
---

# TC-007 Golden image comparison for the deterministic build

## Goal

`tools/build_os.py --build-only --check-golden` builds the two images (`atalanta.img`, `root.img`) and asserts their sha256 against a checked-in manifest `tools/golden-images.sha256`, failing the build on drift. The `build-image` CI job runs this gate, and its byte-compare now also covers `root.img`.

## Basis

- Decision: [`docs/adr/0007-golden-image-comparison.md`](../../docs/adr/0007-golden-image-comparison.md) (Proposed, L2)
- Invariants narrowed: INV-08 (golden baseline makes the deterministic-byte property checkable across commits), INV-05 (manifest read by stdlib `hashlib` only)
- Upstream plan: [`docs/plan/roadmap.md`](../../docs/plan/roadmap.md) §3 — P3 "Golden image comparison" item

## Change Level and Rationale

L2. The change adds a new artifact contract (the golden manifest) and changes the verification matrix (a new CI gate). It does not touch kernel logic, the boot chain, the panic protocol or any architecture invariant. The `Accepted` ADR precedes implementation; this card stays `Draft` until ADR-0007 is `Accepted`.

## Design Proposal (mandatory before coding)

1. **Change points and files**: `tools/build_os.py` (add `--check-golden` and a manifest reader; report one `golden_image` check); new `tools/golden-images.sha256` (two `<sha256>  <name>` lines); `.github/workflows/ci.yml` (run `--check-golden` on pass 1, extend the byte-compare to `root.img`); `docs/testing.md` (update §5 golden policy and §3 build-determinism wording, which still names the old 10 MiB layout); `docs/plan/roadmap.md` (mark the P3 item done) and `docs/development-status.md`/`docs/development-log.md`/`.ai/**` (sync).

2. **Approach**: the manifest is parsed into a `name -> sha256` map with `hashlib` (already imported); each image is checked in turn and the single `golden_image` check fails only if any hash mismatches or the manifest is missing/invalid. The `--check-golden` flag works in both `--build-only` and full smoke modes because both compute the hashes in `main()`.

3. **Compatibility and impact**: no kernel or bootloader change; the default `build_os.py` invocation is unchanged (golden check is opt-in via the flag). CI still builds twice: pass 1 now also asserts the golden, pass 2 stays for within-run determinism.

4. **Rejected alternatives and why**: committing the full images, a stdlib-only CTest gate, and a floppy-only golden — all rejected in ADR-0007 §4.

5. **Verification method**: red phase = run `--check-golden` against a manifest seeded with a wrong `root.img` hash and observe `[FAIL] golden_image`; green phase = correct the hash and observe `[PASS] golden_image`. A full `python tools/build_os.py` run must still report 11 passed / 0 failed.

## Files Allowed to Change (whitelist)

- `tools/build_os.py`, `tools/golden-images.sha256`
- `.github/workflows/ci.yml`
- `docs/testing.md`, `docs/plan/roadmap.md`, `docs/development-status.md`, `docs/development-log.md`, `docs/adr/0007-golden-image-comparison.md`, `docs/adr/README.md`
- `.ai/task-cards/TC-007-golden-image-comparison.md`, `.ai/sessions/**`, `.ai/indexes` (regenerated)

## Explicitly Forbidden

- Changing kernel, bootloader or image layout bytes in this batch (that would defeat the golden's purpose of pinning the current known-good bytes)
- Third-party runtime dependencies (INV-05): the manifest reader uses Python stdlib only
- Hand-editing generated artifacts (INV-02)
- Demoting or deleting the existing 11 boot smoke checks

## Test Plan

- Tests added/modified: `tools/build_os.py` `--check-golden` (a single `golden_image` check); `tools/golden-images.sha256` fixture; CI `build-image` job step.
- Red-phase command and expected failure: `python tools/build_os.py --build-only --check-golden` with a deliberately wrong `root.img` hash in the manifest → `[FAIL] golden_image` and exit 1.
- Failure paths: missing manifest → FAIL with a clear message; a manifest line without a known image name → FAIL; a hash mismatch → FAIL naming the image and both hashes.
