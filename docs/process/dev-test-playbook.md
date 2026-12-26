---
title: Atalanta Design, Review, Development and Testing Playbook
doc_id: DEV-TEST-PLAYBOOK
version: 0.1
status: Accepted
owner: funnyddq
last_reviewed: 2026-12-26
category: process
source_of_truth: false
---

# Atalanta Design, Review, Development and Testing Playbook

This operational playbook consolidates Atalanta's end-to-end **Design → Review → TDD Develop → Tiered Verification → Deliver & Commit** workflow so human and AI collaborators follow one fast, repeatable path without redundant full-suite runs.

> Scope: `source_of_truth: false` (operational guide). Authoritative definitions live in [`../charter.md`](../charter.md), [`../testing.md`](../testing.md), [`ai-workflow.md`](ai-workflow.md), [`tdd-policy.md`](tdd-policy.md) and [`definition-of-done.md`](definition-of-done.md).

## 1. End-to-end workflow

```mermaid
flowchart LR
    S1["1. Design & Classify<br/>L0-L3 / ADR / TC-XXX"] --> S2["2. Pre-code Review<br/>ADR Accepted / TC Confirmed"]
    S2 --> S3["3. TDD Iteration<br/>Red -> Implement -> --only / --fast"]
    S3 --> S4["4. Single Close-out Gate<br/>python tools/verify.py"]
    S4 --> S5["5. Sync & Commit<br/>Doc bump / Handoff / Authorized commit"]
```

Core principles:

- **Contract before code**: L2/L3 changes require an `Accepted` ADR and a `Confirmed` task card with the 5-element Design Proposal before writing implementation code.
- **Tiered testing during iteration, single full run at close-out**: use `--only <round>` for rapid TDD red/green loops (~5–12s) and `--fast` for mid-task checks, then run `python tools/verify.py` once at close-out instead of repeating full 32-round runs.
- **Cold-shell ready**: `tools/verify.py`, `tools/build.py` and `tools/build_os.py` clear proxy/`PYTHONPATH` conflicts and auto-discover `cmake`/`ninja` (via `vswhere.exe`), `matumc`, `tatum`, `tatum-link` (newest `mtime` candidate first) and `bochs`.
- **Zero-regression hard gate**: every close-out run must exit `0` with `0 failed` across all 47 checks and all document gates.

## 2. Tiered verification matrix (`tools/verify.py`)

| Tier | Command | Coverage | When to run |
| --- | --- | --- | --- |
| **T0 Docs-only** | `python tools/verify.py --docs-only` | 7 document, version, index and context-budget gates (~3s) | Pure documentation / comment edits |
| **T1 Targeted TDD** | `python tools/verify.py --only <r1,r2>` | Build + selected Bochs round(s) only (~5–12s) | TDD red/green iteration on one kernel or shell feature |
| **T2 Fast subset** | `python tools/verify.py --fast` | Document gates + build + Golden + 6 core representative Bochs rounds in parallel | Cross-module mid-task check |
| **T3 Full close-out** | `python tools/verify.py` | Document gates + single-config CTest + build + Golden + all 32 Bochs rounds in parallel (47 checks) | Once per task card before wrap-up |
| **T4 Determinism** | `python tools/verify.py --determinism` | T3 full close-out + two consecutive `--build-only` passes verifying byte-identical SHA-256 on both images | Bootloader, build-pipeline or Golden-affecting changes |

Use `python tools/build_os.py --list` to inspect all registered boot rounds and `-j N` (`--jobs N`) to control Bochs worker parallelism (`-j 1` forces deterministic serial execution when debugging timing-sensitive races). When modifying `CMakeLists.txt` or `CMakePresets.json`, also run `python tools/build.py -c both --test`.

## 3. Parallel Bochs and isolation rules

- Each `boot_and_drive()` invocation creates an isolated `round_<tag>_<port>/` subdirectory with its own floppy copy, FAT32 root copy, `atalanta.bochsrc`, `bochs.log` and random localhost TCP port, and deletes the directory immediately in `finally:` so peak disk usage stays bounded.
- `tools/build_os.py` schedules the 32 rounds in Longest-Processing-Time-first (LPT) order (`userland_utils`, `fat32`, `kex_objects`, `kex_caps` first) using Python 3's standard-library `ThreadPoolExecutor` (`INV-05`).
- In `nogui` smoke rounds, `vga: extension=vbe` is enabled only for `fb_console` (`vbe=True`), while the other 31 rounds run on the ADR-0040 legacy 80x25 VGA text fallback path (faster boot + continuous fallback coverage). Interactive `--run-gui` launches always enable `vga: extension=vbe`.

## 4. Close-out and commit checklist

1. Regenerate generated artifacts (`python tools/gen_ai_index.py`, `python tools/gen_context_map.py`, and `python tests/gen_test_docs.py` if CTest changed).
2. Version-bump every modified controlled document once (`+0.1`) in the same commit; never hand-edit generated indexes or Golden manifests without measured build output.
3. Run the matching verification tier (`python tools/verify.py`, `--docs-only` or `--determinism`) and record measured numbers in the task card, `docs/development-status.md`, `docs/development-log.md` and `.ai/sessions/SESSION-YYYYMMDD-NN.md`.
4. Commit only after explicit owner authorization (`.githooks/pre-commit` must pass; never use `--no-verify`).
