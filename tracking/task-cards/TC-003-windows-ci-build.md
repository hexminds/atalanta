---
card_id: TC-003
title: Windows host CI build + byte-identical comparison (NFR-04 phase 1)
level: L1
status: Done
owner: funnyddq
created: 2026-12-18
related_adr: [ADR-0003]
related_inv: [INV-05, INV-08]
---

# TC-003 Windows host CI build + byte-identical comparison (NFR-04 phase 1)

## Goal

`tools/build_os.py` gains a stable image output (`--out DIR`) plus a SHA-256 report, and the CI matrix adds a Windows job that clones the sibling `matum`/`tatum` toolchain, builds it, then builds the kernel image twice and asserts the two images are byte-identical.

## Basis

- Specification clause: [`docs/operations.md`](../../docs/operations.md) §2, [`docs/high-level-design.md`](../../docs/high-level-design.md) §7
- Invariant: INV-05 (Python stdlib only), INV-08 (byte-identical image)
- Upstream plan item: [`docs/plan/roadmap.md`](../../docs/plan/roadmap.md) P1.3, NFR-04

## Change Level and Rationale

L1: internal build infrastructure only. The kernel, boot chain and image layout are unchanged; the new `--out` flag and the Windows CI job copy the existing local build flow. The Linux/macOS host targets stay out of scope for this phase: the Matum `x64-freestanding` target is not implemented on non-Windows hosts.

## Design Proposal (mandatory before coding)

1. **Change points and files**: `tools/build_os.py` (parse `--out DIR`; after a successful build pack the image once, print its SHA-256 and copy it out), `.github/workflows/ci.yml` (new `build-image` job on `windows-latest`), `docs/**`.
2. **Approach**: keep the existing `build()` pipeline untouched; move the image pack in front of the `--build-only` early return so every build emits a hash. The CI job checks out `atalanta`, clones `hexminds/matum` and `hexminds/tatum` into `../matum`/`../tatum` (the paths `find_exe` already probes), builds both with `cmake --build --config Release`, then runs `build_os.py --build-only --out` twice and compares the SHA-256 and bytes.
3. **Compatibility and impact**: `--build-only` now also packs + hashes the image (negligible cost). No change to the boot contract or the image layout.
4. **Rejected alternatives and why**: building the Linux/macOS hosts now — rejected because Matum's `x64-freestanding` target is Windows-only (`src/platform/linux/platform_linux.c`); using environment-variable toolchain paths instead of the default sibling layout — unnecessary since `find_exe` already resolves `../matum` and `../tatum`.
5. **Verification method**: two local `--build-only --out` runs produce identical SHA-256; document gates re-run.

## Files Allowed to Change (whitelist)

- `tools/build_os.py`
- `.github/workflows/ci.yml`
- `docs/**`, `.ai/**`

## Explicitly Forbidden

- Changes to the boot chain, kernel, image layout or boot/handoff contract (INV-07)
- Third-party runtime dependencies (INV-05)
- Hand-edited generated artifacts (INV-02)

## Test Plan

- Tests added/modified: `build_os.py --out` (hash + copy), the CI `build-image` byte-compare step.
- Red-phase command and expected failure: two builds of a modified source differ in SHA-256.
- Failure paths: missing toolchain (rc=2), `--out` without an argument (rc=2), non-identical second build (CI step fails).

## Acceptance

- [x] `--out DIR` writes `atalanta.img` and prints its SHA-256
- [x] Two consecutive `--build-only --out` runs produce byte-identical images
- [x] CI `build-image` job configures the Windows toolchain and compares the two images
- [x] Document gates and `.ai` indexes regenerate with no diff
