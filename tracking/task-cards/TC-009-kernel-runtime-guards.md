---
card_id: TC-009
title: Kernel runtime guards (sanitizer equivalents)
level: L2
status: Done
owner: funnyddq
created: 2026-12-18
related_adr: [ADR-0009]
related_inv: [INV-05, INV-06]
---

# TC-009 Kernel runtime guards (sanitizer equivalents)

## Goal

Add a `guard(cond, desc)` primitive that reports `PANIC code=0x90 desc=<desc>` and halts on a violated invariant, guard three exposed invariants in the kernel, and make the guard path assertable via a `santest` shell command asserted by a new `sanity_guard` boot-smoke check. The existing 12 checks stay unchanged.

## Basis

- Decision: [`docs/adr/0009-kernel-runtime-guards.md`](../../docs/adr/0009-kernel-runtime-guards.md) (Accepted, L2)
- Invariants honored: INV-06 (stable panic code + testability), INV-05 (no third-party runtime — guard reuses `cpu_halt_loop` and the panic shape)
- Upstream plan: [`docs/plan/roadmap.md`](../../docs/plan/roadmap.md) §3 — P3 "Sanitizer equivalents for Matum/Tatum"

## Change Level and Rationale

L2. The change adds a new stable panic code (`0x90`) and a user-visible shell command, and it changes the verification matrix (a new boot-smoke check). It does not touch the bootloader, the image layout geometry or any architecture invariant. The `Accepted` ADR precedes implementation.

## Design Proposal (mandatory before coding)

1. **Change points and files**: `kernel/kernel.mtm` (add `guard`, three guarded sites, the `santest` command); `tools/build_os.py` (add the `santest` boot step and the `sanity_guard` check); `tools/golden-images.sha256` (regenerate — image bytes change); `docs/testing.md` §3 + panic-contract wording, `docs/high-level-design.md`, `docs/glossary.md`, `docs/plan/roadmap.md` (mark P3 item done), `docs/development-status.md` / `docs/development-log.md` / `.ai/**` (sync).

2. **Approach**: `guard(cond, desc)` calls the existing panic shape when `cond == 0` (`PANIC code=0x90 desc=<desc>` then `cpu_halt_loop`). The guarded sites are: shell command byte append (`g_cmd_len < 128`), `pmm_alloc_page` bitmap scan (`frame < g_pmm_total_frames`), and the FAT32 root-directory-entry offset (`ent_off + 32 <= 512`). `santest` calls `guard(0, "santest")` to make the path assertable.

3. **Compatibility and impact**: no bootloader or layout change; no existing silent-truncation behavior changes (ADR-0008 capture truncation is left intact). The image bytes change only because the kernel gains the guard code, so the golden manifest is regenerated.

4. **Rejected alternatives and why**: compiler instrumentation (Matum has no pass), turning silent truncation into guards (changes ADR-0008), a third-party sanitizer runtime (INV-05) — all rejected in ADR-0009 §4.

5. **Verification method**: red phase = implement `guard` + `santest` and add the `sanity_guard` check with a deliberately wrong expected `desc` so it reports `[FAIL] sanity_guard`; green phase = correct the expectation and observe `[PASS] sanity_guard`. A full `python tools/build_os.py` run must then report 13 passed / 0 failed.

## Files Allowed to Change (whitelist)

- `kernel/kernel.mtm`
- `tools/build_os.py`, `tools/golden-images.sha256`
- `docs/testing.md`, `docs/high-level-design.md`, `docs/glossary.md`, `docs/plan/roadmap.md`, `docs/development-status.md`, `docs/development-log.md`, `docs/adr/0009-kernel-runtime-guards.md`, `docs/adr/README.md`
- `.ai/task-cards/TC-009-kernel-runtime-guards.md`, `.ai/sessions/**`, `.ai/indexes` (regenerated)

## Explicitly Forbidden

- Compiler instrumentation or any Matum/Tatum-repo change
- Third-party runtime dependencies (INV-05)
- Changing the existing 12 boot-smoke checks or the ADR-0008 capture-truncation behavior
- Hand-editing generated artifacts (INV-02)

## Test Plan

- Tests added/modified: `tools/build_os.py` `sanity_guard` check (asserts `PANIC code=144 desc=santest`); `santest` shell command as the trigger.
- Red-phase command and expected failure: `python tools/build_os.py` with the `sanity_guard` expectation seeded to a wrong `desc` → `[FAIL] sanity_guard`.
- Failure paths: `guard(0, …)` halts with `PANIC code=144 desc=<desc>`; the three guarded sites fail only on a genuine invariant violation, which the smoke test does not trigger (they are defensive, not test-hooked).

## Acceptance

- [x] Red phase observed and recorded
- [x] Green phase observed and recorded
- [x] Verification row from `AGENTS.md` §2.2 applied (boot smoke test + kernel guards)
- [x] Golden manifest regenerated (`tools/golden-images.sha256` floppy hash updated)
- [x] Controlled documents bumped and synced
- [x] Commit message carries a type prefix and an anchor (commit pending owner authorization)
- [x] No new compiler warnings

## Documents to Sync

- [x] `docs/testing.md`, `docs/high-level-design.md`, `docs/glossary.md`
- [x] `docs/plan/roadmap.md`, `docs/development-status.md`, `docs/development-log.md`
- [x] `.ai` indexes regenerated; handoff written

## Actual Changes / Deviations

- `kernel/kernel.mtm`: added `guard(cond, desc)` (stable code `0x90`, prints `PANIC code=144 desc=<desc>` and halts), the `santest` shell command (`guard(0, "santest")`), the three guarded sites (`g_cmd_len < 128` before a shell command-byte append, `f < g_pmm_total_frames` after the frame wrap in `pmm_alloc_page`, and `ent_off + 32 <= 512` in `fat32_find_free_dir_entry`), and listed `santest` in the `help` output.
- `tools/build_os.py`: added Boot 7 driving `santest` and the `sanity_guard` check asserting `PANIC code=144 desc=santest`.
- `tools/golden-images.sha256`: updated the floppy image hash (`310d31d8…` → `6a972e26…`); the root disk hash is unchanged.
- Red phase: the `sanity_guard` expectation was seeded to `desc=santest_red`; `python tools/build_os.py` reported `build_os: 12 passed, 1 failed` with `[FAIL] sanity_guard` while the serial log showed `PANIC code=144 desc=santest`.
- Green phase: corrected the expectation; `python tools/build_os.py --check-golden` reported `14 passed, 0 failed` (`build_image`, `golden_image`, 12 boot checks including `sanity_guard`), exit 0.
- The guarded sites are defensive and are not triggered by the smoke test (as designed).
- Deviation: none.
