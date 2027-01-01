---
card_id: TC-068
title: Upgrade GitHub Actions plugins to v7 and verify macOS runner assumptions
level: L1
status: Done
owner: funnyddq
created: 2027-01-01
related_fr: []
related_adr: []
related_task: []
---

# TC-068 · Upgrade CI Actions to v7

Authorized by the owner's instruction to process `.ai/inbox/MATUM-20270101-ci-macos-arch-and-actions-upgrade.md` (2027-01-01).

## Goal

Eliminate deprecated GitHub Actions major versions in `.github/workflows/ci.yml` and confirm no Intel x86_64 hardcoding exists on the `macos-latest` runner.

## Design proposal

1. **Change points and files**:
   - `.github/workflows/ci.yml`: replace `actions/checkout@v4` with `@v7` (3 occurrences) and `actions/setup-python@v5` with `@v7` (2 occurrences).
   - `.ai/task-cards/TC-068-ci-actions-v7-macos-runner.md`: authorization and design record.
2. **Approach**: update only `uses:` lines in the CI workflow; keep job topology, matrix, Python version, build/test commands and byte-identity comparison unchanged. Reuse the existing `macos-latest` matrix entry; no Rosetta 2 or Homebrew steps are needed because this workflow never invokes Homebrew or x86_64-only binaries.
3. **Compatibility and impact**: no kernel, boot, Golden image, generated artifact, or Python gate is affected. CI YAML only; runner-side behavior remains the same configure/build/ctest on `ubuntu-latest`, `windows-latest`, `macos-latest`. Upstream `refs/tags/v7` existence verified via `git ls-remote` for both actions (`actions/checkout` `v7.0.1`, `actions/setup-python` `v7.1.0`).
4. **Rejected alternatives and why**:
   - *Pinning to exact patch versions (`v7.0.1` / `v7.1.0`)*: rejected because the repo convention already uses major-version tags (`@v4` / `@v5`), and the handoff explicitly asks for `@v7`.
   - *Adding `macos-15-intel` Rosetta 2 setup steps*: rejected because `ci.yml` already uses `macos-latest` and has no Homebrew/x86_64 step; extra steps would add unrelated CI complexity.
5. **Verification method**: `git grep -n "uses:" -- .github/` shows zero `@v4` / `@v5` action pins; `git grep -n "macos-15-intel"` returns nothing; `python tools/verify.py --gates-only` confirms local document gates stay green. Expected values come from the handoff's acceptance suggestions and upstream tag check.

## Files Allowed to Change (whitelist)

- `.github/workflows/ci.yml`
- `.ai/task-cards/TC-068-ci-actions-v7-macos-runner.md`

## Explicitly Forbidden

- Modifying CI job logic, matrix, Python version or test commands.
- Touching sibling repositories.

## Acceptance

- [x] `actions/checkout@v7` and `actions/setup-python@v7` across `.github/workflows/ci.yml`
- [x] No `macos-15-intel` or x86_64-only steps in `.github/workflows/ci.yml`
- [x] Document gates green (`python tools/verify.py --gates-only`)

## Actual changes / deviations

- Replaced 3 `actions/checkout@v4` and 2 `actions/setup-python@v5` pins with `@v7` in `.github/workflows/ci.yml`.
- `git ls-remote --tags` confirmed `refs/tags/v7` on both upstream repos (`actions/checkout`: `3d3c42e5aac5ba805825da76410c181273ba90b1`, `actions/setup-python`: `6d4fd22b20465ccc0f7354476588e8df7c9ca0e0`).
- macOS runner check: `.github/workflows/ci.yml` uses `macos-latest` only, with plain CMake configure/build/ctest; no Homebrew, Rosetta 2, `macos-15-intel` or x86_64-only binary assumption.
- Handoff ticket `.ai/inbox/MATUM-20270101-ci-macos-arch-and-actions-upgrade.md` deleted upon completion; receipt written to `matum/.ai/inbox/`.
