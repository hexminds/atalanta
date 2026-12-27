---
card_id: TC-054
title: Lower CMake minimum version to 3.21 and align CMakePresets schema version to 3
level: L1
status: Done
owner: funnyddq
created: 2026-12-27
related_fr: []
related_adr: []
related_task: []
related_inv: [INV-05, INV-08]
---

# TC-054 Lower CMake minimum version to 3.21 and align CMakePresets schema version to 3

## Goal
Lower the host CMake floor of the CTest document-gate build from 3.23 to 3.21 in `CMakeLists.txt` and align `CMakePresets.json` (schema `"version": 6` -> `3`, `cmakeMinimumRequired` `3.23.0` -> `3.21.0`) so every place that encodes the CMake minimum states the same 3.21 requirement.

## Basis
- Specification clause: `docs/charter.md` §5 (`INV-05`, `INV-08`); `docs/operations.md` §1 environment table, §2 build and test.
- ADR: N/A (L1 build/dev-tooling configuration change, same class as TC-032/TC-034; no kernel, boot-contract, image, generated-artifact or runtime dependency change).
- Upstream plan item: owner request to relax the host CMake minimum to 3.21 and presets schema to 3.

## Change Level and Rationale
L1 per `docs/process/change-control.md` §1: edits the root `CMakeLists.txt` and `CMakePresets.json` only; the project stays `LANGUAGES NONE` with the same presets, targets and 6 CTest cases. Verification follows the `docs/testing.md` §1.1 "Build configuration" row (clean Debug and Release build on at least one platform).

## Design Proposal (mandatory before coding)
1. **Change points and files**:
   - `CMakeLists.txt`: `cmake_minimum_required(VERSION 3.23)` -> `cmake_minimum_required(VERSION 3.21)`.
   - `CMakePresets.json`: top-level `"version": 6` -> `3`; `cmakeMinimumRequired.minor` `23` -> `21` (`major: 3`, `patch: 0` unchanged).
   - `docs/operations.md` (§1): add CMake (minimum 3.21) and Ninja rows to the environment requirement table so the written prerequisite matches the file.
   - `docs/development-status.md`, `docs/development-log.md`, `.ai/sessions/SESSION-20261227-02.md`, this card, `.ai/task-cards/INDEX.md`, `.ai/sessions/INDEX.md`, `docs/context-map.md`: record TC-054 and the measured card/doc counters.
2. **Approach**: keep the single root project, the `debug`/`release` Ninja single-config presets and all cache variables unchanged. Presets schema v3 covers every field in use (`hidden`, `inherits`, `generator`, `binaryDir`, `cacheVariables`, `buildPresets` with `configurePreset`), so no preset structure changes beyond the version numbers.
3. **Compatibility and impact**: no `kernel/`, `boot/`, `user/`, `tools/` or `tests/` change; CTest registers the same 6 gates; disk images and `tools/golden-images.sha256` untouched (INV-08). Hosts with CMake 3.21-3.24 (previously rejected by schema v6 / minimum 3.23) can configure and run CTest; CMake 3.25+ behavior is unchanged.
4. **Rejected alternatives and why**: lowering only `cmake_minimum_required` while keeping `"version": 6` was rejected because presets schema v6 itself requires CMake 3.25+, which would silently keep the real floor above 3.21; keeping a second legacy presets file was rejected as two divergent configurations.
5. **Verification method**: `cmake --list-presets` reads the schema v3 file; clean Debug and Release configure + build + CTest through `python tools/build.py -c both --test` must report 6/6 passed in each configuration (expected value: the 6 registered document gates); `python tools/verify.py --docs-only` must report 7/7 gates PASS.

## Files Allowed to Change (whitelist)
- `.ai/task-cards/TC-054-cmake-minimum-3-21-and-presets-v3.md`
- `.ai/task-cards/INDEX.md`
- `.ai/sessions/SESSION-20261227-02.md`
- `.ai/sessions/INDEX.md`
- `CMakeLists.txt`
- `CMakePresets.json`
- `docs/context-map.md`
- `docs/development-log.md`
- `docs/development-status.md`
- `docs/operations.md`

## Explicitly Forbidden
- `kernel/`, `boot/`, `user/`, `tools/`, `tests/` and `tools/golden-images.sha256`.
- Changing presets names, generator, binary directories, cache variables or the CTest case list.

## Test Plan
- Tests added/modified: none (no CTest case change).
- Red-phase evidence: pre-change `CMakePresets.json` schema v6 declares CMake 3.25+ while the requested floor is 3.21; the mismatch is shown by inspection plus a CMake configure with the new files.
- Failure paths: invalid presets schema or unsupported field would fail `cmake --list-presets` / configure; stale build dirs are removed so the configure is clean.

## Acceptance
- [x] `CMakeLists.txt` and `CMakePresets.json` state 3.21 / schema 3 with no other version reference left
- [x] Clean Debug and Release configure + build + CTest pass (6/6 each)
- [x] `python tools/verify.py --docs-only` passes (7/7 gates)
- [x] Controlled documents bumped once and indexes regenerated
