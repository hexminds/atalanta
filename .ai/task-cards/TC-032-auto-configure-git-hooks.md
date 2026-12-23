---
card_id: TC-032
title: Auto-configure cross-platform git hooks via CMake, bootstrap script, and CI parity
level: L1
status: Done
owner: funnyddq
created: 2026-12-23
related_adr: []
related_inv: [INV-05, INV-08]
---

# TC-032 Auto-configure cross-platform git hooks via CMake, bootstrap script, and CI parity

## Goal

Ensure that contributors cloning Atalanta on Windows, Linux, or macOS automatically get local `core.hooksPath = .githooks` configured during `cmake` configure (without clobbering custom settings or adding external dependencies), provide a Python 3 standard-library bootstrap script (`tools/setup_hooks.py`) for doc-only and `tools/build_os.py`-only workflows, and align `.github/workflows/ci.yml` with `.githooks/pre-commit` (following Tatum's TC-412).

## Basis

- Specification clause: `docs/charter.md` §5 (`INV-05`, `INV-08`)
- Design section: `docs/operations.md` §2, `CONTRIBUTING.md`
- ADR: N/A (L1 build/dev-tooling improvement; no kernel, boot-contract, CLI, or dependency contract change)
- Upstream plan item: ad-hoc developer-experience improvement requested by owner, modeled on Tatum `TC-412` (`e1f62014`)

## Change Level and Rationale

L1 per `docs/process/change-control.md` §1: modifies build configuration (`CMakeLists.txt`), adds a Python 3 standard-library helper script (`tools/setup_hooks.py`), adds one parity check to `.github/workflows/ci.yml`, and updates operational documentation. Does not change kernel behavior, boot/handoff contracts, disk images, generated-artifact contracts, or runtime dependencies.

## Design Proposal (mandatory before coding)

1. **Change points and files**:
   - `CMakeLists.txt`: add `ATALANTA_INSTALL_GIT_HOOKS` cache option (default `ON`) that sets `git config --local core.hooksPath .githooks` during configure when `.git` exists, `ENV{CI}` is unset, `Git` is available, and `core.hooksPath` is currently unset.
   - `tools/setup_hooks.py` (new): add a Python 3 standard-library script (`--check`, `--force`, `--repo`) for doc-only and non-CMake contributors that configures `core.hooksPath = .githooks` non-destructively (unless `--force`), ensures POSIX executable mode on `.githooks/pre-commit`, and reports Python readiness.
   - `.github/workflows/ci.yml`: add `python tools/check_context_budget.py --boot` to the `gates` job for parity with `.githooks/pre-commit`.
   - `docs/operations.md`: document cross-platform Git hook activation (`git clone -c core.hooksPath=.githooks`, automatic CMake configuration, `python tools/setup_hooks.py`, and `-DATALANTA_INSTALL_GIT_HOOKS=OFF`).
   - `CONTRIBUTING.md`: update the local hook section to mention automatic CMake configuration, `git clone -c core.hooksPath=.githooks`, and `python tools/setup_hooks.py`.
   - `tools/README.md`: add `setup_hooks.py` to the tools table.
2. **Approach**: mirror Tatum `TC-412` — use `EXISTS "${PROJECT_SOURCE_DIR}/.git"` in CMake (not `IS_DIRECTORY`) so both standard clones and `git worktree` checkouts (where `.git` is a file) work cleanly; query `git config --local --get core.hooksPath` before writing so empty is set to `.githooks`, `.githooks` stays silent, and any custom value emits a `STATUS` notice and is preserved; keep `tools/setup_hooks.py` strictly on the Python 3 standard library (`argparse`, `os`, `pathlib`, `shutil`, `stat`, `subprocess`, `sys`) per `INV-05`.
3. **Compatibility and impact**: no change to `kernel/`, `boot/`, `tools/build_os.py`, disk images, or `tools/golden-images.sha256` (`INV-08`); existing clones with `core.hooksPath` already set (either `.githooks` or a custom value) are untouched; source tarballs without `.git` and CI environments (`CI` env var set) skip hook configuration automatically.
4. **Rejected alternatives and why**: third-party hook managers (`pre-commit`, `husky`, `lefthook`) introduce external tool/runtime dependencies prohibited by `INV-05` and still require a post-clone install step; unconditionally overwriting `core.hooksPath` in `CMakeLists.txt` would clobber intentional developer custom hook configurations on every reconfigure; documentation-only (`git clone -c core.hooksPath=.githooks`) relies on contributors remembering a non-default clone flag every time.
5. **Verification method**: isolated temporary Git repository and `git worktree` tests running CMake configure and `tools/setup_hooks.py` to verify unset → `.githooks`, custom path preserved, `-DATALANTA_INSTALL_GIT_HOOKS=OFF` skipped, `CI=true` skipped, worktree `.git` file supported, and `setup_hooks.py` `--check`/unset/warning/`--force`; main-repo `cmake -S . -B build` + `ctest --test-dir build -C Debug --output-on-failure` (6/6 document gates); full pre-commit gate suite (`check_docs.py`, `gen_test_docs.py --check`, `doc_version.py --check`, `gen_ai_index.py --check`, `check_context_budget.py`, `check_context_budget.py --boot`, `gen_context_map.py --check`).

## Files Allowed to Change (whitelist)

- `CMakeLists.txt`
- `tools/setup_hooks.py` (new)
- `tools/README.md`
- `.github/workflows/ci.yml`
- `docs/operations.md`
- `CONTRIBUTING.md`
- `docs/development-status.md`
- `docs/development-log.md`
- `.ai/task-cards/TC-032-auto-configure-git-hooks.md`
- `.ai/task-cards/INDEX.md` (generated)
- `.ai/sessions/SESSION-20261223-02.md`
- `.ai/sessions/INDEX.md` (generated)
- `docs/context-map.md` (generated)
- `.ai/handoff-practices.md` (only if a reusable practice is added)

## Explicitly Forbidden

- Touching `kernel/`, `boot/`, `tools/build_os.py`, `tools/fat32_format.py`, or `tools/golden-images.sha256`
- Introducing any non-stdlib Python or third-party build dependency (`INV-05`)
- Hand-editing generated artifacts (`.ai/task-cards/INDEX.md`, `.ai/sessions/INDEX.md`, `docs/context-map.md`, `docs/test-cases.md`) (`INV-02`)
- Modifying `AGENTS.md` red lines
- Committing or pushing without explicit authorization (`AGENTS.md` §8, §9)

## Test Plan

- Verification checks:
  1. Isolated temp git repo with unset `core.hooksPath`: CMake configure sets `.githooks`.
  2. Isolated temp git repo with custom `core.hooksPath = .myhooks`: CMake configure leaves `.myhooks` unchanged.
  3. Isolated temp git repo with `-DATALANTA_INSTALL_GIT_HOOKS=OFF` or `CI=true`: CMake configure does not write `core.hooksPath`.
  4. Isolated `git worktree` checkout (where `.git` is a file): CMake configure sets `.githooks`.
  5. `tools/setup_hooks.py` on isolated temp git repo: `--check` fails when unset, default run sets `.githooks`, `--check` passes, custom path returns exit 2 without overwriting, `--force` overrides custom path.
  6. Main repo `cmake -S . -B build` + `ctest --test-dir build -C Debug --output-on-failure` passes 6/6 document gates.
  7. All `.githooks/pre-commit` gates plus `tools/gen_context_map.py --check` pass.

## Acceptance

- [x] Isolated git repo and worktree behavior checks pass (unset, custom preserved, opt-out, CI skip, `setup_hooks.py`)
- [x] Main repo CMake configure and `ctest` pass 6/6 document gates
- [x] Generated artifacts (`.ai/task-cards/INDEX.md`, `.ai/sessions/INDEX.md`, `docs/context-map.md`) regenerated and pass `--check`
- [x] Controlled documents bumped once (`+0.1`) and `doc_version.py --check` / `check_docs.py` pass
- [x] `check_context_budget.py` and `check_context_budget.py --boot` pass

## Documents to Sync

- [x] `docs/operations.md`
- [x] `CONTRIBUTING.md`
- [x] `tools/README.md`
- [x] `docs/development-status.md`
- [x] `docs/development-log.md`

## Actual Changes / Deviations (fill in when done)

- **Changes**: `CMakeLists.txt` added `ATALANTA_INSTALL_GIT_HOOKS` (default `ON`) non-destructive `core.hooksPath = .githooks` auto-configuration supporting standard clones and `git worktree`, skipping `CI` and non-git trees; `tools/setup_hooks.py` added Python 3 stdlib bootstrap/check script (`--check`, `--force`, `--repo`); `.github/workflows/ci.yml` added `python tools/check_context_budget.py --boot` for pre-commit parity; synced `docs/operations.md` (0.6 → 0.7), `CONTRIBUTING.md`, `tools/README.md`, `docs/development-status.md` (0.41 → 0.42), `docs/development-log.md` (0.40 → 0.41), `.ai/sessions/SESSION-20261223-02.md`, and regenerated `.ai/task-cards/INDEX.md`, `.ai/sessions/INDEX.md`, and `docs/context-map.md`.
- **Verification**: 6/6 isolated temp git repo + worktree cases passed (unset → `.githooks`, custom preserved, `OFF` opt-out, `CI=true` skip, worktree `.git` file, `setup_hooks.py` `--check`/default/warn/`--force`); main-repo `cmake -S . -B build` + `ctest --test-dir build -C Debug --output-on-failure` passed 6/6 document gates; all pre-commit gates (`check_docs.py`, `gen_test_docs.py --check`, `doc_version.py --check`, `gen_ai_index.py --check`, `check_context_budget.py`, `check_context_budget.py --boot`, `gen_context_map.py --check`) passed.
- **Deviations**: none.
