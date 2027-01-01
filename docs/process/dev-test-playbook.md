---
title: Atalanta Design, Optimization, Review, Development and Testing Playbook
doc_id: DEV-TEST-PLAYBOOK
version: 0.8
status: Accepted
owner: funnyddq
last_reviewed: 2027-01-01
category: process
source_of_truth: false
---

# Atalanta Design, Optimization, Review, Development and Testing Playbook

This playbook consolidates Atalanta's verified end-to-end **Design → Review → TDD Develop & Optimize → Tiered Parallel Verification → Deliver & Commit** workflow, matching the structure of sibling Matum's `docs/process/dev-test-playbook.md` while reflecting Atalanta's bare-metal x86-64 kernel, Bochs smoke harness and modular Python 3 stdlib tooling (`tools/verify.py`, `tools/build_os.py`, `tools/kex_fixtures.py`, `tools/boot_tests.py`).

> Scope: `source_of_truth: false` (operational playbook). Authoritative definitions live in [`../charter.md`](../charter.md), [`../testing.md`](../testing.md), [`ai-workflow.md`](ai-workflow.md), [`tdd-policy.md`](tdd-policy.md), [`definition-of-done.md`](definition-of-done.md) and [`../development-status.md`](../development-status.md).

## 1. End-to-end workflow overview

```mermaid
flowchart LR
    S1["1. Design & Classify<br/>L0-L3 / ADR / 5-Part Proposal / TC"] --> S2["2. Pre-Review<br/>ADR Accepted / TC Confirmed"]
    S2 --> S3["3. Implement (TDD)<br/>Red -> Implement -> --only / --fast"]
    S3 --> S4["4. Verify<br/>tools/verify.py / --determinism"]
    S4 --> S5["5. Code Review<br/>Invariants / ABI / Diff"]
    S5 --> S6["6. Handoff & Gates<br/>Status/Log/Sessions/INDEX + --gates-only"]
    S6 --> S7["7. Commit<br/>Auth + pre-commit & commit-msg"]
    S7 --> S8["8. Push<br/>Auth push (tatum->matum->atalanta)"]
```

Core principles:

- **Contract before code**: L2/L3 changes require an `Accepted` ADR and a `Confirmed` task card with the mandatory 5-element Design Proposal (`AGENTS.md` §2.1) before writing implementation code; L1 changes require a `Confirmed` task card.
- **Measure before optimizing**: performance and workflow improvements start with a timed baseline pass to locate real bottlenecks before touching tooling or kernel code.
- **Tiered testing during iteration, single full close-out**: use `--only <round>` for rapid TDD loops (~5–11s) and `--fast` for mid-task checks, then run `python tools/verify.py` (or `--determinism`) once at close-out instead of repeating full 32-round runs.
- **Cold-shell ready & portable across machines**: `tools/env_config.py` sanitizes proxy/`PYTHONPATH`/`PYTHONHOME` hazards and resolves tools in deterministic 6-level precedence (CLI → env → gitignored `.atalanta.local.json` → `PATH` → `.tools/bin` → sibling `../matum`/`../tatum` newest `mtime` / OS install paths). Run `python tools/doctor.py` on any fresh machine for instant pre-flight diagnostics.
- **Zero-regression hard gate**: every close-out run must exit `0` with `0 failed` across all 47 checks, all 7 document gates and unchanged Golden hashes (unless an intended image change regenerates `tools/golden-images.sha256`).

## 2. Stage 1 — Design and classification

1. **Restate goal and classify (L0–L3)**: state who needs what behavior, boundary/error cases and decidable acceptance criteria, then classify per [`change-control.md`](change-control.md) §1 (`L0` wording/bug fix matching spec, `L1` internal implementation/tooling/refactor, `L2` user-visible behavior/public ABI/boot contract/new artifact contract, `L3` invariants/`AGENTS.md` red lines/framework). When in doubt, choose the higher level.
2. **Bounded context loading**: read `AGENTS.md`, `.ai/STATUS.md` (auto-generated board, <= 6 KB), the latest `.ai/sessions/` record, and at most 3–6 targeted sections located via `docs/context-map.md` (`docs/development-status.md` is a milestone snapshot read on demand; startup stays well below the 20,000-token ceiling checked by `check_context_budget.py --boot`).
3. **ADR first (L2/L3 mandatory)**: copy `docs/adr/0000-template.md` into `docs/adr/NNNN-<slug>.md` with `status: Proposed`, including alternatives rejected, negative consequences, obligations and review triggers; register it in `docs/adr/README.md`. Never mark your own ADR `Accepted`, and never reference undefined future `FR-NN` IDs in a draft ADR (check with `check_docs.py`).
4. **Task card with 5-element Design Proposal**: create `tracking/task-cards/TC-NNN-<slug>.md` containing (1) change points and files, (2) approach, (3) compatibility and impact, (4) rejected alternatives and why, and (5) verification method with expected-value source, plus an explicit file whitelist and forbidden list.

## 3. Stage 2 — Review gates

### 3.1 Pre-code review (human confirmation)

- **L2/L3 / Red-zone gate**: owner must explicitly approve advancing the ADR to `Accepted` and the task card to `Confirmed` before any implementation code is written.
- **Cross-repository boundary**: when a gap originates in sibling `../matum` or `../tatum`, document the external prerequisite or file a handoff note rather than silently editing sibling repositories.

### 3.2 Code Review & pre-delivery checklist

| # | Check | Criterion |
| --- | --- | --- |
| 1 | Whitelist & minimal diff | `git diff --name-only` stays strictly inside the task card whitelist with no unrelated refactors; unrelated defects go to `tracking/bug-log.md` |
| 2 | Hard invariants (`INV-01`–`INV-08`) | No third-party kernel runtime or non-stdlib Python dependency (`INV-05`); byte-identical images (`INV-08`); no hand-edited generated artifacts (`INV-02`) |
| 3 | Boot ABI & panic contract | Bootloader->kernel register/ABI handoff (`INV-07`) and machine-readable panic location/code format (`INV-06`) remain intact |
| 4 | Test contract intact | No deleted cases, loosened assertions or skipped checks; real TDD red failure and green pass evidence recorded |
| 5 | COM1 / display isolation | Visual TUI chrome/colors stay on the framebuffer/VGA display; COM1 plain-text protocol remains untouched for smoke checks |
| 6 | Document, version & commit gates | Controlled docs edited in the batch are version-bumped once (`+0.1`; `docs/zh-Hans/` mirrors exempt); `verify.py --docs-only` and `.githooks/commit-msg` exit `0` |

## 4. Stage 3 — TDD development and optimization loop

1. **Red → Green → Refactor**: add a failing test covering normal, boundary and error paths in `tools/boot_tests.py` (or a host gate test), run the targeted round (`python tools/verify.py --only <round>`) to record the expected red failure, implement in small compilable steps, turn the targeted round green, then refactor cleanly.
2. **Optimization loop (Measure → Isolate → Parallelize → Re-verify)**:
   - Measure baseline wall-clock time per stage and per round before changing code.
   - Eliminate redundant work first (for example, disabling VBE rendering on `nogui` smoke rounds that do not test framebuffer output, and cleaning up per-round 64 MiB disk copies immediately in `finally:`).
   - Parallelize independent work using Python 3 stdlib `ThreadPoolExecutor` with Longest-Processing-Time-first (LPT) scheduling, explicit resource isolation (dedicated temp directories, unique localhost TCP ports with bind-collision retry) and fixed deterministic output ordering (`INV-08`).
   - Re-verify full suite + `--determinism` to prove zero flakiness and zero byte drift.
3. **Atalanta kernel / Matum guardrails**:
   - Multi-unit Matum exports require `export unsafe function ...` on the producer and `extern function ...` on the consumer; Matum has no `extern let` variables (share state via exported accessors).
   - In object-mode Matum calls to `extern` functions taking `pointer(u8)`, bind string literals to typed `pointer(u8)` locals first.
   - Multi-call console lines emitted in preemptible contexts must be wrapped in `cpu_cli()`/`cpu_sti()` to prevent timer-tick interleaving (`BUG-008`).
   - Fixed kernel MMIO mappings in `PD` (`0x92000`) must avoid `0x20000000` (`PD[256]`, reserved for `g_heap_base` and `vmm_self_test`; LFB uses `0x30000000`, `PD[384..387]`).
   - In Tatum `.ttm` assembly, write segment overrides outside brackets (`fs:[si]`) and use ASCII-only `//` comments.

## 5. Stage 4 — Tiered verification and parallel test architecture

### 5.1 Five verification tiers (`tools/verify.py`)

| Tier | Command | Coverage | Typical duration | When to run |
| --- | --- | --- | --- | --- |
| **T0 Docs-only** | `python tools/verify.py --docs-only` | 7 document, version, index and context-budget gates | ~3.3s | Pure documentation / comment edits |
| **T0+ Gates-only** | `python tools/verify.py --gates-only` | Same 7 fast document/version/index/budget gates | ~3.3s | Post-Handoff closeout after T3/T4 already passed (never re-run Bochs for doc-only edits) |
| **T1 Targeted TDD** | `python tools/verify.py --only <r1,r2>` | Parallel build + selected Bochs round(s) only | ~8–11s | TDD red/green iteration on one feature |
| **T2 Fast subset** | `python tools/verify.py --fast` | Document gates + build + Golden + 6 core parallel Bochs rounds (`boot_cli`, `fat32_lfn`, `kex_disk_exec`, `fb_console`, `kex_objects`, `userland_utils`) | ~20–25s | Mid-task cross-module check |
| **T3 Full close-out** | `python tools/verify.py` | Document gates + single-config CTest (6/6) + parallel build + Golden + all 32 Bochs rounds in parallel (47 checks; stamps `.verify_stamp.json`; pass `--force` to re-run) | ~42s | Once per task card when code is frozen |
| **T4 Determinism** | `python tools/verify.py --determinism` | T3 full close-out + two consecutive `--build-only` passes verifying byte-identical SHA-256 on both images (stamps `.verify_stamp.json`) | ~48s | Once when bootloader, build-pipeline or Golden-affecting code is frozen |

Auxiliary commands: `python tools/build_os.py --list` prints all 32 registered rounds; `-j N` (`--jobs N`) overrides worker parallelism (`-j 1` forces deterministic serial execution for race debugging); when `CMakeLists.txt` or `CMakePresets.json` changes, also run `python tools/build.py -c both --test`.

### 5.2 Modular tooling and parallel execution architecture

- **Three focused modules** (`TC-048`, Python 3 stdlib only, `INV-05`): `tools/kex_fixtures.py` (22 Matum KEX fixture sources + CRC-32/IEEE manifest injection), `tools/boot_tests.py` (32 Bochs smoke rounds + `BOOT_ROUNDS` LPT registry, bound via `configure(...)` with zero circular imports), and `tools/build_os.py` (toolchain resolution, parallel KEX/kernel compilation, image packing, Golden verification, GUI launcher and CLI).
- **Parallel build**: independent KEX fixtures (19 builds) and Matum kernel units (5 units) compile concurrently via `ThreadPoolExecutor`, then assemble trust anchors and `tatum-link` inputs in fixed deterministic order (`--build-only --check-golden` in ~2.7s).
- **Parallel Bochs isolation**: each `boot_and_drive()` runs inside a dedicated `r_<tag>_<port>_*/` directory with its own floppy copy, FAT32 root copy, `atalanta.bochsrc`, `bochs.log` and unique localhost port from `_alloc_port()` (with bind-collision retry), deleting the directory in `finally:` immediately after Bochs exits. Only `fb_console` (`vbe=True`) and `--run-gui` enable `vga: extension=vbe`; the other 31 `nogui` rounds run on the ADR-0040 legacy 80x25 VGA fallback path.

## 6. Stage 5 — Two-phase close-out, document sync and authorized commit

1. **Phase 1 (code freeze & single full verification)**: once code, tests and build scripts are frozen, run `python tools/verify.py` (or `--determinism`) **once** and record the measured results; on pass it writes gitignored `.verify_stamp.json` keyed by code/test + upstream toolchain fingerprint.
2. **Phase 2 (Handoff sync — never re-run full Bochs/CTest for doc-only edits)**:
   - Regenerate generated artifacts with `python tools/gen_ai_index.py` (which also refreshes `.ai/STATUS.md`) and `python tools/gen_context_map.py` (plus `python tools/gen_test_docs.py` if CTest cases changed); never hand-edit generated files.
   - Synchronize affected specs only when contracts change (daily L0/L1/L2 tasks do **not** manually edit `docs/development-status.md` or `tracking/development-log.md`; update `development-status.md` only at milestone boundaries), bumping each modified controlled document's `version` once (`+0.1`) in the same commit; keep Markdown prose one paragraph per physical line (never hard-wrapped).
   - Mark the task card `Done` with red/green evidence and deviations; write `.ai/sessions/SESSION-YYYYMMDD-NN.md`; append reusable pitfalls to `.ai/handoff-practices.md` (or note "none") and record any defects in `tracking/bug-log.md`.
   - Run `python tools/verify.py --gates-only` (~3s) to confirm all 7 document/version/index/budget gates pass (re-running `python tools/verify.py` with unchanged code also re-runs the 7 gates and prints `[SKIP]` via `.verify_stamp.json`).
3. **Commit & Push only with explicit authorization**: present measured results and wait for owner authorization before running `git commit` (`<type>(<scope>): <anchor> <description>`, English only, enforced by `.githooks/commit-msg`). Local `.githooks/pre-commit` must pass; never use `--no-verify`. Pushing to a remote is a red-zone action requiring explicit permission; for cross-repo changes across the native stack, always push bottom-up in order **`tatum` -> `matum` -> `atalanta`**.
