---
card_id: TC-059
title: Eliminate redundant full test runs via --gates-only and .verify_stamp.json cache
level: L1
status: Done
owner: funnyddq
created: 2026-12-28
completed: 2026-12-28
related_fr: []
related_adr: []
related_task: [matum TC-0197, tatum TC-472]
---

# TC-059 Eliminate Redundant Full Test Runs (`--gates-only` + `.verify_stamp.json`)

## Goal

Eliminate redundant full CTest + 32-round Bochs + Golden runs during closeout by adding `--gates-only`, `--force`, and a deterministic code-fingerprint stamp (`.verify_stamp.json`) to `tools/verify.py`, and fixing the two-phase closeout rule in `AGENTS.md` and `docs/process/dev-test-playbook.md`.

## Design Proposal (5 Elements)

1. **Change points and files**:
   - `tools/verify.py`: add `--gates-only` (runs all 7 fast doc/index/budget gates for post-Handoff closeout) and `--force` (bypasses `.verify_stamp.json`); compute a deterministic SHA-256 code/test fingerprint (`HEAD` + `sys.platform` + all non-doc modified/untracked files + resolved upstream `matumc`/`tatum`/`tatum-link` size/mtime); write `.verify_stamp.json` on T3/T4 pass and print an explicit `[SKIP]` banner when a subsequent T3/T4 call has an identical fingerprint covered by the stamped tier.
   - `.gitignore`: ignore `/.verify_stamp.json`.
   - `AGENTS.md`: document `--gates-only`, `--force`, and the two-phase closeout rule (freeze code → single T3/T4 run → Handoff docs → `--gates-only` or stamp `[SKIP]`, no redundant full runs).
   - `docs/process/dev-test-playbook.md`: update §5.1 and §6 so Handoff runs `--gates-only` (or relies on stamp `[SKIP]`) instead of re-running full T3/T4 after writing docs.
   - `docs/development-status.md`, `docs/development-log.md`, `docs/context-map.md`, `.ai/task-cards/INDEX.md`, `.ai/sessions/SESSION-20261228-03.md`, `.ai/sessions/INDEX.md`, `.ai/handoff-practices.md`: closeout status, log, context map, handoff, and indexes.
2. **Approach**:
   - Keep `--docs-only`, `--only`, `--fast`, default T3, `--determinism`, `--list`, and `-j` fully backward-compatible.
   - Exclude only `.verify_stamp.json`, `.ai/**`, `docs/site/**`, and `*.md` from the code/test fingerprint; every kernel, bootloader, test, tooling, CMake, and Golden file hashes into the digest, alongside upstream `matumc`/`tatum`/`tatum-link` metadata.
   - Always execute all 7 document gates on every T3/T4/`--gates-only` call; stamp reuse only skips redundant CTest + Bochs + Golden + determinism passes when `tier_rank[stamped] >= tier_rank[requested]` and `--force` is not set.
3. **Compatibility and impact**:
   - Zero impact on kernel/bootloader images, Golden hashes, Bochs rounds, or CTest assertions (`INV-01`–`INV-08` preserved).
   - `.verify_stamp.json` is gitignored and local-only.
4. **Rejected alternatives and why**:
   - **Prose-only rule without a stamp**: rejected because AI agents still conservatively re-run `python tools/verify.py` after Handoff; a machine-checked stamp with explicit `[SKIP]` guarantees no wasted 42–48s Bochs runs.
   - **Excluding upstream toolchain binaries from the fingerprint**: rejected because rebuilding sibling `matumc` or `tatum` can change emitted images even when `atalanta` files are untouched; including their resolved `(path, size, mtime_ns)` guarantees automatic invalidation.
5. **Verification method**:
   - Run `python tools/verify.py` (T3) → runs 7 doc gates + CTest + 32 parallel Bochs rounds + Golden, writes `.verify_stamp.json`, exits `0`.
   - Edit Handoff docs (`.md` / `.ai/`), re-run `python tools/verify.py` → runs 7 doc gates, prints `[SKIP]`, exits `0` without re-running Bochs.
   - Run `python tools/verify.py --gates-only` → runs 7 doc gates and exits `0`.

## Files Allowed to Change (Whitelist)

- `tools/verify.py`
- `.gitignore`
- `AGENTS.md`
- `docs/process/dev-test-playbook.md`
- `docs/development-status.md`
- `docs/development-log.md`
- `docs/context-map.md`
- `.ai/task-cards/TC-059-verify-gates-only-and-stamp-cache.md`
- `.ai/task-cards/INDEX.md`
- `.ai/sessions/SESSION-20261228-03.md`
- `.ai/sessions/INDEX.md`
- `.ai/handoff-practices.md`

## Acceptance

- [x] `tools/verify.py` supports `--gates-only`, `--force`, and `.verify_stamp.json` caching with explicit `[SKIP]` output
- [x] `.gitignore` ignores `/.verify_stamp.json`
- [x] `AGENTS.md` (0.6→0.7) and `docs/process/dev-test-playbook.md` (0.5→0.6) updated and version-bumped `+0.1`
- [x] Full T3 `python tools/verify.py` passed (7/7 doc gates, 6/6 CTest, 47/47 Bochs/Golden, exit `0`), wrote `.verify_stamp.json`, and post-Handoff re-run hit `[SKIP]` (exit `0` in ~3s)
- [x] `python tools/verify.py --gates-only` passed 7/7 gates (exit `0`) after all Handoff edits
