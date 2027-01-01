---
card_id: TC-050
title: Align tri-repo engineering governance baseline (gate scripts, notify.py, doctor probes, AGENTS.md red line, remove run.bat)
level: L3
status: Done
owner: funnyddq
created: 2026-12-26
related_adr: []
related_inv: [INV-01, INV-02, INV-05, INV-08]
---

# TC-050 Align tri-repo engineering governance baseline (gate scripts, notify.py, doctor probes, AGENTS.md red line, remove run.bat)

## Goal

Fulfill the cross-repo handoff ticket `.ai/inbox/MATUM-TRI-REPO-GOVERNANCE-20261226.md` (based on `matum/docs/plan/tri-repo-governance-baseline.md` v0.1, owner-decided 2026-12-26) by aligning Atalanta's engineering governance foundation with sibling repositories `tatum` and `matum` while preserving Atalanta's parallel Bochs boot smoke suite, `--boot` context budget gate and `--determinism` byte-identity verification:

1. Move `tests/check_docs.py`, `tests/doc_version.py` and `tests/gen_test_docs.py` into `tools/` and update `.githooks/pre-commit`, `.github/workflows/ci.yml`, `tests/CMakeLists.txt`, `tests/test-cases.cmake`, `tools/verify.py`, generated `docs/test-cases.md` and documentation references.
2. Remove root `run.bat` (interactive persistent GUI launch is already provided by `python tools/build_os.py --run-gui --persist`) and sync active documentation references.
3. Add the cross-repo read-only & `.ai/inbox/` 5-section handoff red line to `AGENTS.md` §8 (matching `tatum`/`matum`).
4. Add lightweight cross-platform `tools/notify.py` (`--type done|attention|fail`, `--dry-run`, `--strict`, Python 3 stdlib only, graceful BEL fallback).
5. Add minimal upstream capability probes (`tatum_win64_long_names` and `matumc_freestanding`) in `tools/env_config.py` + `tools/doctor.py`, and align `tools/env_config.py` sibling fallback probing order to deterministic `release` before `debug` (`build/release/bin` and `build/debug/bin` included).

## Basis

- Cross-repo handoff ticket: `.ai/inbox/MATUM-TRI-REPO-GOVERNANCE-20261226.md` (5-section format).
- Baseline reference: `../matum/docs/plan/tri-repo-governance-baseline.md` (v0.1, owner `funnyddq`, 2026-12-26).
- Related invariants: INV-01, INV-02, INV-05 (Python 3 stdlib only), INV-08 (byte-identical images unchanged).

## Change Level and Rationale

L3 (Red zone) because item 3 adds a new prohibition bullet to `AGENTS.md` §8 ("Changing this file's red lines" requires explicit owner confirmation per `AGENTS.md` §4–§5). Items 1, 2, 4 and 5 are L1 internal tooling/layout changes that preserve all kernel, bootloader, Golden image and verification contracts.

## Design Proposal (mandatory before coding)

1. **Change points and files**:
   - Move `tests/check_docs.py` → `tools/check_docs.py`, `tests/doc_version.py` → `tools/doc_version.py`, `tests/gen_test_docs.py` → `tools/gen_test_docs.py` and update internal usage/banner strings inside those three scripts (`ROOT = Path(__file__).resolve().parent.parent` remains valid).
   - Update `.githooks/pre-commit`, `.github/workflows/ci.yml`, `tests/CMakeLists.txt`, `tests/test-cases.cmake`, `tools/verify.py`, `tools/README.md`, `CONTRIBUTING.md`, `.ai/handoff-practices.md` and active `docs/*.md` references to `tools/*.py`; regenerate `docs/test-cases.md`.
   - Delete root `run.bat` and update active docs (`docs/getting-started.md`, `docs/operations.md`, `docs/requirements.md`, `docs/traceability.md`, `.ai/handoff-practices.md`, etc.) to cite `python tools/build_os.py --run-gui --persist` (leave historical Accepted `docs/adr/0012-persistent-root-disk.md` prose intact).
   - Add one concise cross-repo read-only + `.ai/inbox/` 5-section handoff bullet to `AGENTS.md` §8 (keeping `AGENTS.md` well under its 16 KB context-budget cap).
   - Add `tools/notify.py` (Python 3 stdlib only, modeled on `matum/tools/notify.py`, English CLI/output per `AGENTS.md`) and register it in `tools/README.md` and `docs/process/notification-protocol.md`.
   - Extend `tools/env_config.py` with `probe_tatum_win64_long_names(tatum_exe)` (modeled on `matum/tools/env_config.py` `probe_tatum_long_names`, verifying `-f win64` COFF64 long-symbol binary offset) and `probe_matumc_freestanding(matumc_exe)` (verifying `--target=x64-freestanding` compilation in a temporary directory), and switch fallback candidate selection from mtime-sorted to deterministic `release`-before-`debug` order (including `matum/build/release/bin` and `matum/build/debug/bin`); wire both probes into `tools/doctor.py`.
   - Sync `docs/development-status.md`, `docs/development-log.md`, `docs/index.md`, regenerated indexes (`.ai/task-cards/INDEX.md`, `.ai/sessions/INDEX.md`, `docs/context-map.md`, `docs/test-cases.md`), and close out with `.ai/sessions/SESSION-20261226-07.md`.
   - After commit authorization, remove `.ai/inbox/MATUM-TRI-REPO-GOVERNANCE-20261226.md` and deliver a short receipt to `../matum/.ai/inbox/`.
2. **Approach**: Centralize all Python gate/utility scripts under `tools/` so every repository (`tatum`, `matum`, `atalanta`) shares identical CLI entry points (`tools/verify.py`, `tools/doctor.py`, `tools/env_config.py`, `tools/notify.py`, `tools/check_docs.py`, `tools/doc_version.py`, `tools/gen_test_docs.py`, `tools/gen_ai_index.py`, `tools/check_context_budget.py`) with zero root shell wrappers and zero non-stdlib dependencies.
3. **Compatibility and impact**: Kernel, bootloader, userland KEX fixtures, Golden image hashes and all 32 Bochs boot rounds are untouched. CTest case names (`check_docs`, `test_docs_sync`, `doc_version_check`, `ai_index_check`, `context_budget`, `context_map_check`) remain identical; only their underlying script paths move from `tests/` to `tools/`. Windows users previously double-clicking `run.bat` now run `python tools/build_os.py --run-gui --persist`.
4. **Rejected alternatives and why**:
   - Keeping shim wrappers in `tests/` that forward to `tools/`: rejected because it leaves duplicate scripts in `tests/` and violates S-04 (eliminate `tests/` vs `tools/` split).
   - Keeping `run.bat` alongside Python scripts: rejected because S-03 mandates zero root `.bat`/`.ps1`/`.sh` wrappers across all three repos and `tools/build_os.py --run-gui --persist` already implements the exact behavior.
   - Making `doctor.py` probes only check `--version`: rejected because `--version` does not detect stale COFF64 long-symbol encoding in `tatum` or broken `--target=x64-freestanding` codegen in `matumc`.
5. **Verification method**:
   - `python tools/doctor.py` and `python tools/doctor.py --strict` and `python tools/doctor.py --json` (both `tatum` and `matumc` probes PASS, 0 failures/warnings).
   - `python tools/notify.py --type done --dry-run` (exit 0).
   - `python tools/verify.py --docs-only` (7/7 gates PASS, exit 0).
   - `python tools/verify.py --fast` (doc gates + fast parallel smoke + Golden PASS, exit 0).
   - `python tools/verify.py` (full T3 close-out: 7 doc gates + CTest 6/6 + 47/47 parallel Bochs smoke + Golden PASS, exit 0).
   - Verify `.githooks/pre-commit` points exclusively to `tools/*.py` and passes on commit; verify no `.bat`/`.ps1`/`.sh` files remain in repo root.

## Files Allowed to Change (whitelist)

- Remove: `run.bat`, `tests/check_docs.py`, `tests/doc_version.py`, `tests/gen_test_docs.py`, `.ai/inbox/MATUM-TRI-REPO-GOVERNANCE-20261226.md` (upon completion)
- Add: `tools/check_docs.py`, `tools/doc_version.py`, `tools/gen_test_docs.py`, `tools/notify.py`, `.ai/task-cards/TC-050-tri-repo-governance-alignment.md`, `.ai/sessions/SESSION-20261226-07.md`, and receipt in `../matum/.ai/inbox/` (sole cross-repo write exception)
- Edit: `AGENTS.md`, `.githooks/pre-commit`, `.github/workflows/ci.yml`, `CONTRIBUTING.md`, `tests/CMakeLists.txt`, `tests/test-cases.cmake`, `tools/verify.py`, `tools/env_config.py`, `tools/doctor.py`, `tools/README.md`, `.ai/handoff-practices.md`, `docs/index.md`, `docs/operations.md`, `docs/getting-started.md`, `docs/high-level-design.md`, `docs/requirements.md`, `docs/roles.md`, `docs/testing.md`, `docs/traceability.md`, `docs/plan/roadmap.md`, `docs/process/definition-of-done.md`, `docs/process/dev-test-playbook.md`, `docs/process/document-versioning.md`, `docs/process/notification-protocol.md`, `docs/development-status.md`, `docs/development-log.md`
- Regenerate: `docs/test-cases.md`, `docs/context-map.md`, `.ai/task-cards/INDEX.md`, `.ai/sessions/INDEX.md`

## Explicitly Forbidden

- Modifying any file under `boot/`, `kernel/`, `user/`, `tools/fat32_format.py`, or `tools/golden-images.sha256`.
- Modifying any existing file in `../matum` or `../tatum` (only creating the new receipt file under `../matum/.ai/inbox/` is allowed).
- Introducing any non-stdlib Python dependency (`INV-05`).
- Hand-editing generated artifacts (`INV-02`).

## Test Plan

- `python tools/doctor.py --strict` and `python tools/doctor.py --json`
- `python tools/notify.py --type done --dry-run`
- `python tools/verify.py --docs-only`
- `python tools/verify.py --fast`
- `python tools/verify.py` (full T3 close-out)

## Acceptance

- [x] `tests/check_docs.py`, `tests/doc_version.py`, `tests/gen_test_docs.py` moved to `tools/` and all hooks/CI/CTest/docs synced
- [x] Root `run.bat` removed (no `.bat`/`.ps1`/`.sh` in repo root)
- [x] `AGENTS.md` §8 includes the cross-repo read-only + `.ai/inbox/` 5-section handoff red line (within 16 KB cap)
- [x] `tools/notify.py` works with `--type done|attention|fail` and `--dry-run`
- [x] `tools/doctor.py` probes upstream `matumc` and `tatum` capabilities and `tools/env_config.py` uses deterministic `release`-before-`debug` fallback order
- [x] `python tools/verify.py --docs-only`, `--fast`, and full `python tools/verify.py` all exit 0
- [x] Incoming `.ai/inbox/MATUM-TRI-REPO-GOVERNANCE-20261226.md` deleted and receipt delivered to `../matum/.ai/inbox/`

## Documents to Sync

- [x] `AGENTS.md`, `CONTRIBUTING.md`, `tools/README.md`, `.ai/handoff-practices.md`
- [x] `docs/index.md`, `docs/operations.md`, `docs/getting-started.md`, `docs/high-level-design.md`, `docs/requirements.md`, `docs/roles.md`, `docs/testing.md`, `docs/traceability.md`, `docs/plan/roadmap.md`
- [x] `docs/process/definition-of-done.md`, `docs/process/dev-test-playbook.md`, `docs/process/document-versioning.md`, `docs/process/notification-protocol.md`
- [x] `docs/development-status.md`, `docs/development-log.md`
- [x] Regenerated `docs/test-cases.md`, `docs/context-map.md`, `.ai/task-cards/INDEX.md`, `.ai/sessions/INDEX.md`

## Actual Changes / Deviations (fill in when done)

Implemented all 5 items from `.ai/inbox/MATUM-TRI-REPO-GOVERNANCE-20261226.md` as proposed, verified (`doctor.py --strict` 12/12, `notify.py --dry-run` exit 0, `verify.py --docs-only` 7/7, `--fast` PASS, full `verify.py` 47/47 + CTest 6/6 in 42.23s), committed locally, deleted incoming ticket and delivered receipt to `../matum/.ai/inbox/`.
