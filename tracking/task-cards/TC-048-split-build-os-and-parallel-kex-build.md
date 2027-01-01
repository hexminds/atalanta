---
card_id: TC-048
title: Split tools/build_os.py into kex_fixtures and boot_tests and parallelize fixture builds
level: L1
status: Done
owner: funnyddq
created: 2026-12-26
related_adr: []
related_inv: [INV-01, INV-02, INV-05, INV-08]
---

# TC-048 Split tools/build_os.py into kex_fixtures and boot_tests and parallelize fixture builds

## Goal

Modularize the 2,670-line `tools/build_os.py` monolith into three focused Python 3 stdlib modules — `tools/kex_fixtures.py` (userland KEX source strings and manifest injection helpers), `tools/boot_tests.py` (all 32 Bochs boot smoke rounds and `BOOT_ROUNDS` registry), and `tools/build_os.py` (toolchain resolution, parallel KEX/kernel build, deterministic image packing, Golden verification, GUI launcher and CLI entry) — while keeping all 47 verification checks, all CLI flags, and both Golden image SHA-256 hashes byte-identical.

## Basis

- Specification: [`docs/operations.md`](../../docs/operations.md), [`docs/testing.md`](../../docs/testing.md), P2 recommendation from the 2026-12-26 workflow optimization review (following TC-047).
- Decision: Owner authorized continuation (`继续`) on 2026-12-26.
- Related invariants: INV-01, INV-02, INV-05 (Python 3 stdlib only), INV-08 (byte-identical images unchanged).

## Change Level and Rationale

L1 because this is an internal host-tooling modularization and parallel-build optimization that preserves every external CLI contract, every test assertion, and both deterministic disk image hashes unchanged.

## Design Proposal (mandatory before coding)

1. **Change points and files**: `tools/kex_fixtures.py` (new) holds the 22 Matum KEX fixture source strings (`HELLO_SOURCE`, `ARGS_SOURCE`, ..., `P27_DISK_FILES`) and the CRC-32/IEEE directory injection helpers (`kex_object_payload`, `kex_capability_payload`, `kex_inject_dirs`, `kex_add_capability`, `inject_capability`). `tools/boot_tests.py` (new) holds `boot_step_segments`, `run_boot29_userland_utils`, all 32 `_round_*` smoke functions and the `BOOT_ROUNDS` LPT registry, bound to `build_os` primitives via `configure(...)` to avoid circular imports. `tools/build_os.py` imports `kex_fixtures` and `boot_tests`, parallelizes independent KEX fixture and Matum kernel-unit compilation using `ThreadPoolExecutor` while preserving exact deterministic anchor/link order, and drops from ~2,670 lines to ~800 lines. `tools/README.md`, `docs/development-status.md`, `docs/development-log.md` and generated indexes are synchronized.
2. **Approach**: Extract `kex_fixtures.py` and `boot_tests.py` verbatim so zero assertion or fixture bytes can drift. In `build_disk_kex_fixtures()` and `build()`, submit independent `matumc` compilations to a bounded `ThreadPoolExecutor` and collect results in the original deterministic list order before emitting `trust_anchors.ttm` and invoking `tatum-link`, guaranteeing `INV-08` byte-identity.
3. **Compatibility and impact**: All `tools/build_os.py` and `tools/verify.py` CLI options and exit codes remain identical. Both `atalanta-floppy.img` and `atalanta-root.img` remain byte-identical to `tools/golden-images.sha256`.
4. **Rejected alternatives and why**: Keeping all 2,670 lines in `tools/build_os.py` makes reviewing build vs fixture vs test changes noisy. Importing `build_os` directly from `boot_tests.py` would create a circular import cycle when `build_os.py` runs as `__main__`; explicit `boot_tests.configure(...)` injection avoids any cycle cleanly.
5. **Verification method**: Run `python tools/build_os.py --list`, `python tools/build_os.py --build-only --check-golden` (measuring build speedup and verifying Golden match), `python tools/verify.py --determinism` (7 doc gates + CTest 6/6 + full 47/47 smoke + 2x byte-identical SHA-256), and `python tools/build.py -c both --test`.

## Files Allowed to Change (whitelist)

- `tools/build_os.py`, `tools/kex_fixtures.py` (new), `tools/boot_tests.py` (new), `tools/README.md`
- `docs/development-status.md`, `docs/development-log.md`
- `.ai/task-cards/TC-048-split-build-os-and-parallel-kex-build.md`, `.ai/sessions/SESSION-20261226-05.md`
- Generated `.ai/task-cards/INDEX.md`, `.ai/sessions/INDEX.md`, `docs/context-map.md` via their generators

## Explicitly Forbidden

- Modifying any file under `boot/`, `kernel/`, `user/`, `tools/fat32_format.py`, or `tools/golden-images.sha256`.
- Changing any fixture source text or any of the 47 check assertions.
- Introducing any non-stdlib Python dependency.

## Test Plan

- `python tools/build_os.py --list`
- `python tools/build_os.py --build-only --check-golden` (measure build time before vs after)
- `python tools/verify.py --determinism` (7 doc gates + CTest + 47/47 parallel smoke + 2x byte-identity)
- `python tools/build.py -c both --test` (6/6 Debug + 6/6 Release)

## Acceptance

- [x] `tools/kex_fixtures.py` and `tools/boot_tests.py` cleanly extracted with zero circular imports
- [x] Parallel KEX fixture + kernel unit compilation preserves byte-identical Golden hashes
- [x] `python tools/verify.py --determinism` passes (47/47, 0 failed)
- [x] All document gates, CTest Debug+Release, and generated indexes pass

## Documents to Sync

- [x] `tools/README.md`
- [x] `docs/development-status.md` and `docs/development-log.md`

## Actual Changes / Deviations (fill in when done)

Extracted `tools/kex_fixtures.py` (596 lines) and `tools/boot_tests.py` (1,045 lines) from `tools/build_os.py` (now 1,123 lines), parallelized 19 KEX fixture + 5 kernel-unit compilations while preserving deterministic anchor/link order. `--build-only --check-golden` dropped from 3.30s to 2.70s with byte-identical Golden hashes; `python tools/verify.py --determinism` passed all 47 checks and 2x byte-identity verification.
