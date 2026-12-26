---
card_id: TC-047
title: Parallelize Bochs boot smoke suite and add tiered verification orchestrator
level: L1
status: Done
owner: funnyddq
created: 2026-12-26
related_adr: []
related_inv: [INV-01, INV-02, INV-05, INV-08]
---

# TC-047 Parallelize Bochs boot smoke suite and add tiered verification orchestrator

## Goal

Optimize Atalanta's development and testing workflow by parallelizing the 32 Bochs boot smoke rounds in `tools/build_os.py` with LPT scheduling, adding targeted/fast test selection (`--only`, `--fast`, `--list`, `-j N`), running VBE only on `fb_console` (and `--run-gui`) in `nogui` smoke rounds, adding a unified tiered verification orchestrator `tools/verify.py`, and documenting the workflow in `docs/process/dev-test-playbook.md` — without changing any kernel/boot/userland source, Golden image bytes, or existing 47 verification assertions.

## Basis

- Specification: [`docs/testing.md`](../../docs/testing.md), [`docs/operations.md`](../../docs/operations.md), sibling Matum workflow optimizations (`d93594e`, `90a5852`, `d083d5c`).
- Decision: Owner authorized P0 + P1 implementation on 2026-12-26.
- Related invariants: INV-01, INV-02, INV-05 (Python 3 stdlib only), INV-08 (byte-identical images unchanged).

## Change Level and Rationale

L1 because this optimizes internal host test orchestration, CLI options and process documentation while keeping the kernel, bootloader, disk image bytes, Golden sha256 manifest, and all 47 existing check contracts unchanged.

## Design Proposal (mandatory before coding)

1. **Change points and files**: `tools/build_os.py` makes `check()` thread-safe, selects the newest `mtime` candidate in `find_exe()`, isolates each `boot_and_drive()` call into its own `round_<tag>_<port>/` subdirectory cleaned up immediately on exit, gates `vga: extension=vbe` behind `vbe=True` (`fb_console` and `--run-gui` only), extracts all 32 boot rounds into a `BOOT_ROUNDS` registry with LPT weights and `is_fast` flags, and adds `-j/--jobs`, `--only`, `--fast`, `--list` and per-round timing. `tools/verify.py` (new, Python 3 stdlib) provides the unified tiered entry (`--docs-only`, `--only`, `--fast`, default full, `--determinism`, `-j`). `docs/process/dev-test-playbook.md` (new) documents the end-to-end design/review/TDD/tiered-test/commit workflow; `docs/index.md`, `docs/operations.md`, `docs/testing.md`, `tools/README.md`, `docs/development-status.md` and `docs/development-log.md` are synchronized, and generated indexes regenerated.
2. **Approach**: Use `concurrent.futures.ThreadPoolExecutor` (Python 3 stdlib, INV-05) sorted by descending LPT weight so the slowest rounds (`userland_utils`, `fat32`, `kex_objects`, `kex_caps`) start first. Each round runs Bochs in its own temporary directory with its own floppy copy, root copy, `bochsrc`, `bochs.log` and random localhost TCP port, deleting the directory in `finally:` to cap peak disk usage. `tools/verify.py` wraps the document gates, single-config CTest and `tools/build_os.py` into one command with measured stage timings.
3. **Compatibility and impact**: All existing `tools/build_os.py` flags (`--build-only`, `--check-golden`, `--run-gui`, `--persist`, `--out DIR`) remain 100% backward-compatible. Both `atalanta-floppy.img` and `atalanta-root.img` remain byte-identical to `tools/golden-images.sha256` (zero kernel/boot/fixture changes). All 47 checks execute with identical assertions; non-`fb_console` rounds now exercise the ADR-0040 VGA 80x25 fallback path while `fb_console` continues verifying VBE `1024x768x32`.
4. **Rejected alternatives and why**: Keeping sequential execution with only a `--fast` flag was rejected because full close-out verification would still take ~3m48s. Splitting `tools/build_os.py` into three modules (P2) in the same batch was deferred to keep the diff focused and easy to audit. Keeping `vga: extension=vbe` enabled on all 29 nogui rounds was rejected because nogui discards pixels while software-filling 3 MiB per boot adds ~2.5s per round.
5. **Verification method**: Measure before/after wall-clock times on this host: verify `python tools/verify.py --docs-only`, `python tools/verify.py --only fb_console`, `python tools/verify.py --fast`, `python tools/verify.py` (47/47 PASS with `--check-golden`), `python tools/verify.py --determinism`, `python tools/build_os.py --list`, `python tools/build_os.py -j 1 --only boot_cli`, and `python tools/build.py -c both --test` (6/6 Debug + 6/6 Release).

## Files Allowed to Change (whitelist)

- `tools/build_os.py`, `tools/verify.py` (new), `tools/README.md`
- `docs/process/dev-test-playbook.md` (new), `docs/index.md`, `docs/operations.md`, `docs/testing.md`, `docs/development-status.md`, `docs/development-log.md`
- `.ai/task-cards/TC-047-parallel-bochs-and-tiered-verify.md`, `.ai/sessions/SESSION-20261226-04.md`, `.ai/handoff-practices.md`
- Generated `.ai/task-cards/INDEX.md`, `.ai/sessions/INDEX.md`, `docs/context-map.md` via their generators

## Explicitly Forbidden

- Modifying any file under `boot/`, `kernel/`, `user/`, `tools/fat32_format.py`, or `tools/golden-images.sha256`.
- Weakening or deleting any of the 47 existing check assertions.
- Introducing any non-stdlib Python dependency.
- Touching unrelated untracked files (e.g. `.ai/sessions/SESSION-20261226-03.md`).

## Test Plan

- Run `python tools/build_os.py --list` and `python tools/build_os.py --only fb_console --check-golden`.
- Run `python tools/verify.py --docs-only`, `python tools/verify.py --fast`, and `python tools/verify.py --determinism`.
- Run `python tools/build.py -c both --test` and all pre-commit document gates.
- Record measured baseline (227.68s) vs optimized wall-clock times.

## Acceptance

- [x] `tools/build_os.py` supports LPT parallel Bochs (`-j N`), `--only`, `--fast`, `--list`, per-round timing, and on-demand VBE
- [x] `tools/verify.py` implements tiered verification (`--docs-only`, `--only`, `--fast`, full, `--determinism`)
- [x] `docs/process/dev-test-playbook.md` added and registered in `docs/index.md`
- [x] Full 47/47 `--check-golden` passes with zero Golden hash drift and significant measured speedup
- [x] All document gates, CTest Debug+Release, and generated indexes pass

## Documents to Sync

- [x] `docs/index.md`, `docs/operations.md`, `docs/testing.md`, `tools/README.md`
- [x] `docs/development-status.md`, `docs/development-log.md`

## Actual Changes / Deviations (fill in when done)

Implemented P0 + P1 as proposed with zero deviations from the design proposal. Measured before/after:
- Baseline: `build_os.py --check-golden` = 221.95s (47/47 PASS); full flow with `build.py -c both --test` = 227.68s.
- Optimized: `build_os.py --check-golden` (`jobs=6`) = 37.37s (47/47 PASS, 5.94x speedup); `--only fb_console --check-golden` = 10.81s (4/4 PASS); `tools/verify.py --docs-only`, `--fast`, `--determinism` and `tools/build.py -c both --test` all green; both Golden hashes unchanged.
