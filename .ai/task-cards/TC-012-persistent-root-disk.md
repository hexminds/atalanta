---
card_id: TC-012
title: Persistent FAT32 root disk for interactive runs
level: L2
status: Done
owner: funnyddq
created: 2026-12-19
related_adr: [ADR-0012]
related_inv: [INV-01, INV-05, INV-08]
---

# TC-012 Persistent FAT32 root disk for interactive runs

## Goal

`python tools/build_os.py --run-gui --persist` (and `run.bat`) keeps the FAT32 root disk at `<out_dir>/atalanta-persist-root.img` across Bochs launches: a file written with `echo <text> > /NAME` in one session is listed by `ls` and read back by `cat` after closing Bochs and relaunching, while `--run-gui` without `--persist` keeps the per-launch copy behavior.

## Basis

- Decision: [`docs/adr/0012-persistent-root-disk.md`](../../docs/adr/0012-persistent-root-disk.md) (Accepted, L2)
- Specification clauses: `docs/operations.md` §2 (build commands, outputs), `docs/high-level-design.md` §5 (build pipeline); invariant INV-08 (runtime state stays out of the deterministic images)
- Requirement: new `FR-13` in [`docs/requirements.md`](../../docs/requirements.md)
- Upstream plan: [`docs/plan/roadmap.md`](../../docs/plan/roadmap.md) P6.1

## Change Level and Rationale

L2. The change adds user-visible launcher behavior (`--persist` flag, `run.bat` default), a new runtime artifact path (`atalanta-persist-root.img` under `dist/` or `--out DIR`) and a new build check, while leaving the kernel, boot chain, FAT32 format, handoff contract, panic protocol and golden images untouched. ADR-0012 is `Accepted` on the owner's instruction in the session that created this card.

## Design Proposal (mandatory before coding)

1. **Change points and files**:
   - `tools/build_os.py`: add `PERSIST_ROOT_NAME = "atalanta-persist-root.img"`, `prepare_gui_disks(out_dir, os_img, root_img, persist) -> (launch_os, launch_root, created)` and `cleanup_gui_disks(launch_os, launch_root, persist)`; `run_gui(out_dir, os_img, root_img, persist=False)` uses them, prints created/reused state and keeps the persistent root on exit; `main()` parses `--persist` (requires `--run-gui`, otherwise `[error] --persist requires --run-gui`, exit 2), calls `run_gui(..., persist=persist_flag)` and runs a new `persist_disk` check before the `--build-only` / smoke branches; usage docstring updated.
   - `run.bat`: pass `--run-gui --persist` so the one-click launcher keeps files across runs.
   - `docs/adr/0012-persistent-root-disk.md`, `docs/adr/README.md`: new ADR and index row.
   - `docs/requirements.md`, `docs/traceability.md`: add `FR-13` and its coverage row.
   - `docs/high-level-design.md` §5 and new decision section, `docs/operations.md` §2/§3, `docs/getting-started.md` §2/§4, `docs/testing.md` §3, `docs/glossary.md`, `docs/plan/roadmap.md`, `docs/plan/risks.md`.
   - `docs/development-status.md`, `docs/development-log.md`, `docs/context-map.md` (regenerated).
   - `.ai/task-cards/TC-012-persistent-root-disk.md`, `.ai/task-cards/INDEX.md` (regenerated), `.ai/sessions/SESSION-20261219-04.md`, `.ai/sessions/INDEX.md` (regenerated), `.ai/handoff-practices.md`.

2. **Approach**: with `persist`, the data-disk path is `out_dir / PERSIST_ROOT_NAME` (`out_dir` is `--out DIR` when given, else `dist/`). `prepare_gui_disks` always writes the per-launch floppy copy `run_<pid>_atalanta-floppy.img`; in persist mode it creates the root disk from the freshly built root template when absent (`created=True`) or validates the existing file's size against the template's 64 MiB (`67108864` bytes) and reuses it untouched (`created=False`), raising `ValueError` on a size mismatch without rewriting it. Without `persist`, both images stay per-launch copies and `cleanup_gui_disks` removes both, as today; with `persist`, cleanup removes only the floppy copy and the root disk is kept. `run_gui` catches `OSError`/`ValueError` from preparation, prints `[error] ...` and returns `2`; it prints `[run-gui] persistent root disk created: <path>` or `... reused: <path>` and, on a non-zero Bochs exit with `persist`, notes that the persistent disk is kept. `--persist` without `--run-gui` exits `2` before building. Reformatting is deleting `atalanta-persist-root.img`; concurrent use of one persistent disk is left to Bochs's exclusive lock (BUG-001).

3. **Compatibility and impact**: no change to `python tools/build_os.py`, `--build-only`, `--check-golden`, the seven smoke rounds or the golden hashes (`tools/golden-images.sha256` unchanged). `--run-gui` without `--persist` behaves as before; `run.bat` becomes persistent and keeps `dist/atalanta-persist-root.img` across launches (delete the file to return to a pristine root disk). The new `persist_disk` check runs without Bochs in the default flow and in `--build-only`: expected counts become 15 passed default (1 build + 1 persist + 13 boot), 16 with `--check-golden`, and 3 with `--build-only --check-golden`. New glossary term, requirement and docs sync as listed.

4. **Rejected alternatives and why**: always-persistent `--run-gui` (silently changes the ephemeral default and accumulates fixture drift without opt-in); `--disk PATH`/`--reset-persist` flags (extra configuration surface for no capability needed); persisting the floppy (would boot stale kernel bytes against fresh sources); reusing `--out` build artifacts in place as the persistent disk (mixes guest state into deterministic CI artifacts); manual-only Bochs verification (not repeatable; the kernel/FAT32 write path is already covered by the boot checks) — all rejected in ADR-0012 §4.

5. **Verification method**: the new `persist_disk` check with expected values from ADR-0012 §2 — (a) `persist=False`: both per-launch copies exist, neither is `atalanta-persist-root.img`, cleanup removes both; (b) `persist=True` first call: `created=True`, the disk equals the formatted template, cleanup removes only the floppy; (c) a simulated guest write (first bytes of the persistent file overwritten) followed by a second `persist=True` call: `created=False`, no overwrite, the written bytes survive cleanup; (d) an existing wrong-size `atalanta-persist-root.img`: `prepare_gui_disks` raises `ValueError` and leaves the file unchanged. Red phase: stub helpers that keep the old ephemeral behavior → `[FAIL] persist_disk`; green phase → `[PASS] persist_disk` and the totals above.

## Files Allowed to Change (whitelist)

- `tools/build_os.py`, `run.bat`
- `docs/adr/0012-persistent-root-disk.md`, `docs/adr/README.md`
- `docs/requirements.md`, `docs/traceability.md`, `docs/high-level-design.md`, `docs/operations.md`, `docs/getting-started.md`, `docs/testing.md`, `docs/glossary.md`, `docs/plan/roadmap.md`, `docs/plan/risks.md`, `docs/development-status.md`, `docs/development-log.md`, `docs/context-map.md` (regenerated)
- `.ai/task-cards/TC-012-persistent-root-disk.md`, `.ai/task-cards/INDEX.md` (regenerated), `.ai/sessions/SESSION-20261219-04.md`, `.ai/sessions/INDEX.md` (regenerated), `.ai/handoff-practices.md`, `.ai/bug-log.md` (only if a defect is found)

## Explicitly Forbidden

- Changing the kernel, boot chain, FAT32 format, the `boot_and_drive` per-boot copy behavior or the golden image hashes
- Changing `--run-gui` behavior when `--persist` is absent
- Adding third-party runtime or script dependencies (INV-05): Python 3 standard library only
- Hand-editing generated artifacts (INV-02)
- Deleting or loosening existing checks, or committing without owner authorization

## Test Plan

- Tests added/modified: `tools/build_os.py` new `persist_disk` check over `prepare_gui_disks` / `cleanup_gui_disks` in a temp dir (no Bochs).
- Red-phase command and expected failure: `python tools/build_os.py` with stub helpers preserving ephemeral copies → `[FAIL] persist_disk` (exit 1) while the 14 existing checks pass.
- Failure paths: wrong-size existing persistent disk is rejected untouched; `--persist` without `--run-gui` prints `[error] --persist requires --run-gui` and exits 2 (CLI check); missing Bochs with `--run-gui` unchanged.

## Acceptance

- [x] Red phase observed and recorded
- [x] Green phase observed and recorded
- [x] Verification row from AGENTS.md §2.2 applied
- [x] Generated artifacts regenerated and checked
- [x] Controlled documents bumped once
- [x] Commit message carries a type prefix and an anchor (no commit made yet — pending owner authorization; proposed: `feat(build): TC-012 persistent interactive root disk (ADR-0012)`)
- [x] No new compiler warnings (no kernel or compiler input changed; Python scripts run clean)

## Documents to Sync

- [x] docs/requirements.md (`FR-13`), docs/traceability.md (`FR-13`)
- [x] docs/high-level-design.md §5 + §13, docs/operations.md §2/§3, docs/getting-started.md §2/§4, docs/testing.md §3, docs/glossary.md (`Persistent root disk`)
- [x] docs/plan/roadmap.md (P6 / P6.1), docs/plan/risks.md (RISK-09)
- [x] docs/development-status.md, docs/development-log.md
- [x] docs/adr/README.md, `.ai` card/index/session, `.ai/handoff-practices.md`

## Actual Changes / Deviations (fill in when done)

- **`tools/build_os.py`**: added `PERSIST_ROOT_NAME = "atalanta-persist-root.img"`, `prepare_gui_disks(out_dir, os_img, root_img, persist=False) -> (launch_os, launch_root, created)` and `cleanup_gui_disks(launch_os, launch_root, persist=False)`; `run_gui(out_dir, os_img, root_img, persist=False)` uses them, prints `[run-gui] persistent root disk created: <path>` / `reused: <path>`, catches `OSError`/`ValueError` as `[error] ...` returning 2, removes only the floppy copy with `persist` (via `try`/`finally`) and notes a non-zero Bochs exit; `main()` parses `--persist` (requires `--run-gui`, else `[error] --persist requires --run-gui`, exit 2) and runs the new `persist_disk` check before the `--build-only` / smoke branches. Usage docstring lists `--persist`.
- **`run.bat`**: now runs `python tools\build_os.py --run-gui --persist`.
- **Persistent disk contract**: `<out_dir>/atalanta-persist-root.img` (`out_dir` = `--out DIR` or `dist/`) is created by copying the freshly built root template on first persistent launch, then reused untouched after a size check against the template (64 MiB = 67108864 bytes); a size mismatch raises `ValueError` without rewriting the file. Cleanup with `persist` removes only the floppy copy. Reformatting is deleting the file. No kernel, boot-chain, FAT32 or golden-image change; `tools/golden-images.sha256` untouched.
- **Red phase**: check + stub helpers keeping ephemeral copies -> `python tools/build_os.py` reported `14 passed, 1 failed` (`[FAIL] persist_disk (persist: first run did not create the persistent disk)`, exit 1).
- **Green phase**: real helpers -> `python tools/build_os.py` reported `15 passed, 0 failed` (exit 0); `python tools/build_os.py --check-golden` reported `16 passed, 0 failed` (exit 0); `python tools/build_os.py --build-only --check-golden` reported `3 passed, 0 failed` (exit 0).
- **Failure paths exercised**: `python tools/build_os.py --persist` printed `[error] --persist requires --run-gui` (exit 2); a wrong-size persistent disk (synthetic 4096-byte template, existing file of 6 bytes) made `run_gui` return 2 with `[error] persistent root disk <path> has size 6, expected 4096; delete it to reformat` and leave the file untouched, with no floppy copy left behind.
- **Deviations**: none. All changes uncommitted pending owner commit authorization.
