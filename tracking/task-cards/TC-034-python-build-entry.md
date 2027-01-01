---
card_id: TC-034
title: Replace build.sh with cross-platform Python build entry driving Ninja presets
level: L1
status: Done
owner: funnyddq
created: 2026-12-23
related_adr: []
related_inv: [INV-05, INV-08]
---

# TC-034 Replace build.sh with cross-platform Python build entry driving Ninja presets

## Goal

Replace the legacy POSIX `tools/build.sh` helper with a cross-platform Python 3 standard-library `tools/build.py` entry point modeled on Tatum `TC-415` (`f7f2bf7c`), driving the Ninja single-config presets in `CMakePresets.json` (`debug` -> `build/debug`, `release` -> `build/release`) natively from Windows PowerShell/cmd, Linux, and macOS without Git Bash or external dependencies (`INV-05`, `INV-08`).

## Basis

- Specification clause: `docs/charter.md` §5 (`INV-05`, `INV-08`)
- Design section: `docs/operations.md` §2–§3, `CMakePresets.json`
- ADR: N/A (L1 build/dev-tooling improvement; no kernel, boot-contract, image, or dependency contract change)
- Upstream plan item: ad-hoc developer-experience improvement requested by owner, modeled on Tatum `TC-415` (`f7f2bf7c`)

## Change Level and Rationale

L1 per `docs/process/change-control.md` §1: replaces `tools/build.sh` with a Python 3 standard-library script `tools/build.py` driving existing `CMakePresets.json` Ninja presets, and updates operational/contributor documentation. Does not change kernel behavior, `tools/build_os.py`, disk images, generated-artifact contracts, or runtime dependencies.

## Design Proposal (mandatory before coding)

1. **Change points and files**:
   - `tools/build.py` (new): add a Python 3 standard-library cross-platform build/test entry point (`-c/--config debug|release|both`, `-t/--target`, `-j/--jobs`, `-d/--dir`, `--test`) that cleans proxy/`PYTHONPATH` variables, auto-locates `cmake`/`ctest`/`ninja` (including Visual Studio bundled tools via `vswhere.exe` on Windows), and drives `CMakePresets.json` Ninja single-config presets (`build/debug`, `build/release`).
   - `tools/build.sh` (delete): remove the legacy POSIX shell helper superseded by `tools/build.py`.
   - `docs/operations.md`: update §2 CTest/CMake instructions to document `python tools/build.py` and Ninja single-config presets (`cmake --preset debug`, `ctest --test-dir build/debug --output-on-failure`).
   - `CONTRIBUTING.md`: update the Development loop to use `python tools/build.py --test` and Ninja presets.
   - `tools/README.md` & `docs/index.md`: replace `build.sh` table entries with `build.py`.
   - `docs/development-status.md`, `docs/development-log.md`, `.ai/sessions/SESSION-20261223-06.md`, and regenerated indexes (`INDEX.md`, `docs/context-map.md`): record `TC-034`.
2. **Approach**: mirror Tatum `TC-415`'s `tools/build.py` structure using only the Python 3 standard library (`argparse`, `os`, `pathlib`, `shutil`, `subprocess`, `sys`, `time`), adapting for Atalanta's `LANGUAGES NONE` CMake project (no MSVC `Launch-VsDevShell.ps1` or `--asan` C sanitizer flags needed; only `cmake`, `ctest`, and `ninja` discovery plus clean proxy/`PYTHONPATH` env).
3. **Compatibility and impact**: zero impact on `kernel/`, `boot/`, `tools/build_os.py`, disk images, or `tools/golden-images.sha256` (`INV-08`); CMake presets in `CMakePresets.json` and all 6 CTest document gates remain identical; Windows contributors can run `python tools/build.py -c both --test` directly in PowerShell/cmd without Git Bash or VS Developer Prompt.
4. **Rejected alternatives and why**: keeping `tools/build.sh` alongside `tools/build.py` creates two diverging build helpers (and `build.sh` still hardcodes legacy non-preset `build/` + `build-release/` multi-config flags); folding CMake/CTest orchestration into `tools/build_os.py` mixes kernel image building/Bochs emulation with CMake preset/CTest gate driving, whereas separating `tools/build.py` matches Tatum's exact interface.
5. **Verification method**: run `python tools/build.py -c both --test` on Windows PowerShell and confirm both `build/debug` and `build/release` configure via Ninja presets, build cleanly, and pass 6/6 CTest document gates each; test negative CLI error path (`python tools/build.py -c both -d tmp` exits 2); run all pre-commit gates (`check_docs.py --selftest`, `gen_test_docs.py --check`, `doc_version.py --check`, `gen_ai_index.py --check`, `check_context_budget.py`, `check_context_budget.py --boot`, `gen_context_map.py --check`).

## Files Allowed to Change (whitelist)

- `tools/build.py` (new)
- `tools/build.sh` (delete)
- `tools/README.md`
- `docs/operations.md`
- `docs/index.md`
- `CONTRIBUTING.md`
- `docs/development-status.md`
- `docs/development-log.md`
- `.ai/task-cards/TC-034-python-build-entry.md`
- `.ai/task-cards/INDEX.md` (generated)
- `.ai/sessions/SESSION-20261223-06.md`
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
  1. `python tools/build.py -c both --test` configures `debug` (`build/debug`) and `release` (`build/release`) via Ninja presets, builds, and passes 6/6 CTest document gates in each configuration.
  2. `python tools/build.py -c both -d build-custom` exits with code 2 and an error message (negative path).
  3. `python tools/build.py --help` exits 0 and displays usage.
  4. All `.githooks/pre-commit` gates plus `tools/gen_context_map.py --check` pass after doc sync and artifact regeneration.

## Acceptance

- [x] `python tools/build.py -c both --test` passes 6/6 CTest cases in both `debug` and `release`
- [x] Negative CLI check (`-c both -d ...`) exits 2 cleanly
- [x] `tools/build.sh` removed and all references in `docs/` and `tools/README.md` updated
- [x] Generated artifacts (`.ai/task-cards/INDEX.md`, `.ai/sessions/INDEX.md`, `docs/context-map.md`) regenerated and pass `--check`
- [x] Controlled documents bumped once (`+0.1`) and `doc_version.py --check` / `check_docs.py` pass
- [x] `check_context_budget.py` and `check_context_budget.py --boot` pass

## Documents to Sync

- [x] `docs/operations.md`
- [x] `docs/index.md`
- [x] `CONTRIBUTING.md`
- [x] `tools/README.md`
- [x] `docs/development-status.md`
- [x] `docs/development-log.md`

## Actual Changes / Deviations (fill in when done)

- **Changes**: added `tools/build.py` (Python 3 stdlib, Ninja single-config presets, VS `vswhere.exe` CMake/Ninja auto-discovery on Windows, proxy/`PYTHONPATH` cleanup); deleted `tools/build.sh`; synced `docs/operations.md` (0.8 → 0.9), `docs/index.md` (0.4 → 0.5), `CONTRIBUTING.md`, `tools/README.md`, `docs/development-status.md` (0.44 → 0.45), `docs/development-log.md` (0.43 → 0.44), `.ai/sessions/SESSION-20261223-06.md`, and regenerated `.ai/task-cards/INDEX.md`, `.ai/sessions/INDEX.md`, and `docs/context-map.md`.
- **Verification**: `python tools/build.py -c both --test` passed 6/6 CTest cases in both `debug` (`build/debug`) and `release` (`build/release`); `python tools/build.py -c both -d build-custom` exited 2; `python tools/build.py --help` exited 0; all pre-commit gates (`check_docs.py --selftest`, `gen_test_docs.py --check`, `doc_version.py --check`, `gen_ai_index.py --check`, `check_context_budget.py`, `check_context_budget.py --boot`, `gen_context_map.py --check`) passed.
- **Deviations**: none.
