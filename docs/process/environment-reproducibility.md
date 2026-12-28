---
title: Atalanta Cross-Developer Environment Reproducibility and Distribution Specification
doc_id: ENV-REPRO
version: 0.4
status: Accepted
owner: funnyddq
last_reviewed: 2026-12-28
category: process
source_of_truth: false
---

# Atalanta Cross-Developer Environment Reproducibility and Distribution Specification

This document records Atalanta's **five-layer defense architecture, implemented tooling and evolution roadmap** for preventing environment drift when the repository is distributed to different developers and AI collaborators (mirroring sibling Matum's `docs/process/environment-reproducibility.md`).

> Scope: `source_of_truth: false` (engineering specification and operational record). Authoritative build commands live in [`../operations.md`](../operations.md), the tiered verification workflow lives in [`dev-test-playbook.md`](dev-test-playbook.md), and measured numbers live in [`../development-status.md`](../development-status.md).

## 1. Failure modes across developer machines

Atalanta links no third-party kernel runtime (`INV-05`), but its host build and verification pipeline depends on Python 3.10+, Git, `matumc`, `tatum`, `tatum-link`, optional Bochs 3.1 (with BIOS/VGABIOS ROMs), and CMake/Ninja for CTest gates. Across freshly cloned machines, five failure classes recur:

1. **Implicit host environment pollution**: duplicate-case proxy keys (`HTTP_PROXY`/`http_proxy`) breaking Windows build shells, sandbox `PYTHONPATH`/`PYTHONHOME` hijacking Python gates, or inconsistent `core.autocrlf` causing CRLF noise and hash drift.
2. **Hardcoded tool paths and stale binaries**: developers installing Bochs or building sibling `../matum` / `../tatum` under different directories (`build/debug`, `build/release`, `build/`), or silently invoking an outdated binary instead of the newest build.
3. **Shell dialect divergence**: Windows PowerShell 5.1 vs PowerShell 7, CMD, Git Bash and POSIX sh differing in quoting, stderr handling, exit codes and UTF-8 output.
4. **Missing pre-flight diagnostics**: missing `tatum-link`, missing Bochs ROMs, or unset `core.hooksPath` surfacing only mid-build or at commit time with opaque errors.
5. **Cross-host determinism gaps**: Windows-first build determinism is verified today (`INV-08`); cross-host image parity (`NFR-04` / P29) is no longer pursued (ADR-0031 `Rejected`, Matum ADR-0040 routes Linux to ELF64/SysV), so per-host images legitimately differ.

## 2. Five-layer defense architecture and current status

| Layer | Goal | Mechanism and artifacts | Current status (2026-12-27) |
| --- | --- | --- | --- |
| **Layer 1: Environment sanitization & explicit local config** | Eliminate implicit host pollution and line-ending drift | (1) Root `.gitattributes` locks text files to LF, `.bat`/`.cmd` to CRLF and `.img`/`.bin`/`.obj`/`.kex`/`.exe` to `binary`; (2) gitignored `.atalanta.local.json` (template `.atalanta.local.example.json`) overrides local tool paths and `jobs` without modifying system `PATH` or tracked files; (3) `tools/env_config.py` strips `http_proxy`/`https_proxy`/`PYTHONPATH`/`PYTHONHOME` (all case variants) and sets `PYTHONIOENCODING=utf-8` across `build.py`, `build_os.py`, `verify.py` and `doctor.py` | **Implemented** (TC-049) |
| **Layer 2: One-command pre-flight diagnostics (`doctor.py`)** | Surface missing tools, ROMs or hooks in <1s with exact remediation | `python tools/doctor.py` (`--json`, `--strict`) verifies Python >= 3.10, `.atalanta.local.json`, duplicate-case env keys, Git `core.hooksPath = .githooks`, CMake/Ninja (including VS `vswhere.exe`), `matumc`, `tatum`, `tatum-link`, and Bochs + BIOS/VGABIOS ROMs | **Implemented** (TC-049; 10 ok / 0 warn / 0 fail) |
| **Layer 3: Cross-platform Python 3 stdlib orchestration** | Eliminate PowerShell/Bash/CMD dialect issues (`INV-05`) | All build, hook, test and verification entry points are pure Python 3 stdlib: `tools/doctor.py`, `tools/setup_hooks.py`, `tools/build.py`, `tools/build_os.py` (+ `kex_fixtures.py` / `boot_tests.py`), `tools/verify.py` | **Implemented** (TC-032, TC-034, TC-047, TC-048, TC-049) |
| **Layer 4: Toolchain decoupling and version pinning** | Remove implicit sibling-repo assumptions for external contributors | `tools/env_config.py` already supports repo-local `.tools/bin/` (gitignored) for prebuilt toolchain bundles; optional `toolchain.json` minimum-version / SHA-256 verification can be added when external distribution scales | **Hook ready** (`.tools/bin` supported; version pin deferred) |
| **Layer 5: Containerized dev environment & clean CI matrix** | Guarantee clean-room reproducibility off the author's host | GitHub Actions runs document gates + Windows byte-identical build (`build-image`); the three-host CI matrix (`NFR-04` / P29) is dropped (ADR-0031 `Rejected`, Matum ADR-0040), optional `.devcontainer/` may be added later for per-platform determinism only | **Windows CI active**; cross-host parity dropped (P29) |

## 3. Deterministic 6-level tool discovery contract

[`tools/env_config.py`](../../tools/env_config.py) is the single discovery implementation used by `build_os.py`, `verify.py` and `doctor.py`:

```text
1. Explicit CLI argument (when supported)
2. Explicit environment variable (MATUMC / MATUM_COMPILER, MATUM_TATUM, MATUM_TATUM_LINK, MATUM_BOCHS)
3. Repository-local `.atalanta.local.json` (gitignored; copy from `.atalanta.local.example.json`)
4. System PATH
5. Repository `.tools/bin/` (gitignored prebuilt toolchain bundle drop-in)
6. Sibling development repos (`../matum`, `../tatum`, newest mtime first) / standard OS Bochs install paths
```

Selecting the newest `mtime` among multiple sibling build directories (`build/release`, `build/debug`, `build/`) prevents silently testing a stale compiler or assembler binary.

## 4. Onboarding checklist for a new developer or AI

```sh
# 1. Pre-flight diagnostics (<1s: checks tools, ROMs, hooks and env hazards)
python tools/doctor.py

# 2. Configure local git pre-commit hooks if doctor reports core.hooksPath unset
python tools/setup_hooks.py

# 3. Optional: override non-default tool paths locally without touching system PATH
cp .atalanta.local.example.json .atalanta.local.json

# 4. Run fast verification (doc gates + core 6-round parallel Bochs + Golden)
python tools/verify.py --fast

# 5. Full close-out verification (or --determinism for 2x byte-identity check)
python tools/verify.py
```

## 5. Future triggers

1. **Toolchain version pin (`toolchain.json`)**: when external contributors or frequent `matum`/`tatum` ABI changes warrant hard minimum-version checks in `tools/doctor.py`.
2. **Cross-host CI & Dev Container (P29 / `NFR-04`)**: dropped — ADR-0031 is `Rejected` and Matum ADR-0040 routes Linux `x64-freestanding` to ELF64/SysV, so no three-host byte-identity matrix is pursued. A `.devcontainer/` may still be added for per-platform deterministic reproduction (INV-08/NFR-01).

## 6. Cross-repo upstream probes and `.ai/inbox/` naming

1. **Upstream fix -> downstream probe**: whenever an upstream repository (`tatum` / `matum`) fixes an ABI, encoding, or CLI defect that previously blocked `atalanta`, `tools/doctor.py` retains a fast (<1s) capability probe (such as `tatum_capabilities` and `matumc_freestanding`) to catch stale binaries immediately.
2. **Unified `.ai/inbox/` naming**: cross-repo handoffs and receipts across `tatum` / `matum` / `atalanta` follow `YYYYMMDD-<from>-<topic>.md`, keep `.ai/inbox/.gitkeep`, and delete processed messages to preserve "empty inbox = no pending handoffs".
