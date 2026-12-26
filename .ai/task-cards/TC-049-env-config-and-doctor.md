---
card_id: TC-049
title: Add env_config.py, doctor.py and local config override for cross-developer environment portability
level: L1
status: Done
owner: funnyddq
created: 2026-12-26
related_adr: []
related_inv: [INV-01, INV-02, INV-05, INV-08]
---

# TC-049 Add env_config.py, doctor.py and local config override for cross-developer environment portability

## Goal

Eliminate machine-specific environment drift when distributing Atalanta to different developers by adopting Matum's environment isolation pattern: a gitignored `.atalanta.local.json` (with tracked `.atalanta.local.example.json`), a shared `tools/env_config.py` with deterministic 6-level tool resolution and automatic poison-variable sanitization, and a one-command `tools/doctor.py` pre-flight diagnostics tool wired into `tools/build_os.py` and `tools/verify.py`.

## Basis

- Specification: [`docs/operations.md`](../../docs/operations.md), sibling Matum `tools/env_config.py`, `tools/doctor.py` and `.matum.local.example.json`.
- Decision: Owner requested handling cross-developer environment differences by referencing Matum on 2026-12-26.
- Related invariants: INV-01, INV-02, INV-05 (Python 3 stdlib only), INV-08 (byte-identical images unchanged).

## Change Level and Rationale

L1 because this adds internal host environment discovery/diagnostics tooling and updates operations documentation while keeping the kernel, bootloader, disk image bytes, Golden hashes and all 47 verification contracts unchanged.

## Design Proposal (mandatory before coding)

1. **Change points and files**: `.atalanta.local.example.json` (new, tracked template) and `.gitignore` (ignore `.atalanta.local.json` and `.tools/`). `tools/env_config.py` (new, Python 3 stdlib) implements deterministic 6-level tool resolution (`cli` → `env:` → `.atalanta.local.json` → `PATH` → `.tools/bin` → sibling/OS fallback with newest `mtime`) and `sanitized_env()` / `detect_duplicate_case_env()`. `tools/doctor.py` (new, Python 3 stdlib) checks Python, local config, duplicate-case env hazards, Git hooks, CMake/Ninja, `matumc`, `tatum`, `tatum-link`, and Bochs (+ BIOS/VGABIOS ROMs) with `--json` and `--strict`. `tools/build_os.py` and `tools/verify.py` delegate tool resolution and env sanitization to `env_config.py` (including `default_jobs()`). `tools/README.md`, `docs/operations.md`, `docs/process/dev-test-playbook.md`, `docs/development-status.md`, `docs/development-log.md` and generated indexes are synchronized.
2. **Approach**: Centralize all environment sanitization and tool discovery in `tools/env_config.py` so every script (`build_os.py`, `verify.py`, `doctor.py`) follows identical precedence and never breaks on duplicate-case proxy variables, sandbox `PYTHONPATH`/`PYTHONHOME`, or custom local toolchain paths.
3. **Compatibility and impact**: All existing environment variables (`MATUMC`, `MATUM_COMPILER`, `MATUM_TATUM`, `MATUM_TATUM_LINK`, `MATUM_BOCHS`), sibling repo layouts (`../matum`, `../tatum`), CLI flags, and Golden image hashes remain 100% backward-compatible.
4. **Rejected alternatives and why**: Requiring developers to edit global system `PATH` or hardcode paths in committed scripts breaks multi-developer portability and causes dirty working trees. Requiring a PowerShell-only `setup_env.ps1` fails on Linux/macOS and non-PowerShell shells; Python 3 stdlib works everywhere (`INV-05`).
5. **Verification method**: Run `python tools/doctor.py`, `python tools/doctor.py --json`, `python tools/doctor.py --strict`, `python tools/build_os.py --build-only --check-golden` (3/3 PASS, Golden unchanged), `python tools/verify.py --docs-only` (7/7 PASS), and verify `.atalanta.local.json` override precedence with a temporary config test.

## Files Allowed to Change (whitelist)

- `.gitignore`, `.atalanta.local.example.json` (new)
- `tools/env_config.py` (new), `tools/doctor.py` (new), `tools/build_os.py`, `tools/verify.py`, `tools/README.md`
- `docs/operations.md`, `docs/process/dev-test-playbook.md`, `docs/development-status.md`, `docs/development-log.md`
- `.ai/task-cards/TC-049-env-config-and-doctor.md`, `.ai/sessions/SESSION-20261226-06.md`
- Generated `.ai/task-cards/INDEX.md`, `.ai/sessions/INDEX.md`, `docs/context-map.md` via their generators

## Explicitly Forbidden

- Modifying any file under `boot/`, `kernel/`, `user/`, `tools/fat32_format.py`, or `tools/golden-images.sha256`.
- Committing `.atalanta.local.json` or machine-specific absolute paths.
- Introducing any non-stdlib Python dependency.

## Test Plan

- `python tools/doctor.py` and `python tools/doctor.py --json`
- `python tools/build_os.py --build-only --check-golden` (verify Golden match)
- `python tools/verify.py --docs-only` (7/7 doc gates)

## Acceptance

- [x] `.atalanta.local.example.json` added and `.atalanta.local.json` + `.tools/` gitignored
- [x] `tools/env_config.py` and `tools/doctor.py` work cleanly with Python 3 stdlib only
- [x] `tools/build_os.py` and `tools/verify.py` delegate to `env_config.py`
- [x] `python tools/doctor.py`, `build_os.py --build-only --check-golden` and `verify.py --docs-only` all pass

## Documents to Sync

- [x] `tools/README.md`, `docs/operations.md`, `docs/process/dev-test-playbook.md`
- [x] `docs/development-status.md`, `docs/development-log.md`

## Actual Changes / Deviations (fill in when done)

Implemented as proposed: added `.atalanta.local.example.json`, `tools/env_config.py` and `tools/doctor.py`, updated `.gitignore`, wired `env_config` into `tools/build_os.py` and `tools/verify.py`, and synchronized docs/indexes. `python tools/doctor.py --strict` reported 10 ok / 0 warnings / 0 failures; `python tools/build_os.py --build-only --check-golden` passed 3/3 with unchanged Golden hashes; `python tools/verify.py --docs-only` passed 7/7.
