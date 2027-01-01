---
title: Persistent FAT32 root disk for interactive runs
adr_id: ADR-0012
version: 0.2
status: Accepted
owner: funnyddq
last_reviewed: 2027-01-01
deciders: funnyddq
date: 2026-12-19
category: adr
source_of_truth: false
---

# ADR-0012 Persistent FAT32 root disk for interactive runs

## 1. Context

The kernel can write the FAT32 data disk and files survive a software `reboot` because the ATA PIO writes reach the flat disk image synchronously ([`0010-fat32-overwrite.md`](0010-fat32-overwrite.md)). The interactive launcher defeats that persistence today: `python tools/build_os.py --run-gui` (and `run.bat`, which calls it) rebuilds both images into a fresh temporary directory, copies them to per-launch files under `dist/` (`run_<pid>_atalanta-root.img`, `run_<pid>_atalanta-floppy.img`), boots Bochs from those copies and deletes both copies when Bochs exits (`tools/build_os.py` `run_gui`). Closing the window and running the launcher again therefore always starts from a pristine formatted root disk, and a file created with `echo <text> > /NAME` in one session is gone in the next.

Several constraints shape the fix:

- Bochs opens every disk image with an exclusive lock (BUG-001), so one disk path cannot be shared by two concurrently running instances; the launcher must name a single fixed path per persistent disk and leave concurrency handling to Bochs plus a clear message.
- The boot floppy carries the freshly built kernel and loader (ADR-0002, ADR-0006): it must stay a per-launch copy so every launch boots the current sources. Only the FAT32 **root disk** is guest-writable state.
- Determinism (INV-08) applies to build outputs: `atalanta-floppy.img` and `atalanta-root.img` stay byte-identical across builds, and CI compares them under `--out`. The smoke test must keep booting from per-boot copies so runtime writes never touch build outputs.
- `dist/` is the repo-local, gitignored output directory for `--run-gui` (documented in `docs/operations.md`); a persistent disk belongs there next to the GUI `bochsrc` and `serial.log`, not in the deterministic `--out` artifacts.
- `run.bat` is the beginner-facing one-click launcher; a persistent mode that requires typing a new flag would leave the default experience losing files again.

## 2. Decision

Add an opt-in **persistent root disk** mode to the interactive launcher: `python tools/build_os.py --run-gui --persist` (and `run.bat`) keeps the FAT32 data disk at `<out_dir>/atalanta-persist-root.img` across Bochs launches, where `<out_dir>` is `--out DIR` when given and `dist/` otherwise.

1. **CLI.** `--persist` is a boolean flag that requires `--run-gui`; using it alone prints `[error] --persist requires --run-gui` and exits `2` before building. `--run-gui` without `--persist` keeps today's ephemeral behavior unchanged. `run.bat` changes to `--run-gui --persist` so the one-click launcher persists files by default; passing no flag to `tools/build_os.py` directly stays ephemeral.

2. **Launcher disk helpers.** `tools/build_os.py` gains `PERSIST_ROOT_NAME = "atalanta-persist-root.img"`, `prepare_gui_disks(out_dir, os_img, root_img, persist) -> (launch_os, launch_root, created)` and `cleanup_gui_disks(launch_os, launch_root, persist)`; `run_gui(out_dir, os_img, root_img, persist=False)` calls them.

   - `prepare_gui_disks` always copies the freshly built floppy to the per-launch `run_<pid>_atalanta-floppy.img` and creates `out_dir` if missing.
   - Without `persist` it also copies the root template to `run_<pid>_atalanta-root.img` and returns `created=False`; `cleanup_gui_disks` removes both per-launch copies, as today.
   - With `persist` the root disk is `out_dir / PERSIST_ROOT_NAME`: if absent it is created by copying the freshly built root template (`created=True`); if present it is validated to have the template's size (64 MiB = 67108864 bytes) and reused **untouched** (`created=False`). A size mismatch raises `ValueError` without rewriting the file; `run_gui` prints `[error] persistent root disk <path> has size <actual>, expected <expected>; delete it to reformat` and returns `2`.
   - With `persist`, `cleanup_gui_disks` removes only the floppy copy; the persistent root disk is never deleted by the tool. `run_gui` prints `[run-gui] persistent root disk created: <path>` or `... reused: <path>` and, when Bochs exits non-zero, notes that the persistent disk is kept.

3. **Reset and single instance.** Reformatting is done by deleting `atalanta-persist-root.img`; the next persistent launch recreates it from the deterministic template. Two concurrent Bochs instances on one persistent disk are rejected by Bochs's own exclusive lock (BUG-001) rather than by the launcher; the disk file is left in place.

4. **Unchanged parts.** No kernel, boot-chain, FAT32 or golden-image change. The smoke test (`boot_and_drive` per-boot copies) keeps isolating runtime writes from build outputs, and `--check-golden` hashes stay untouched.

5. **Verification.** A new non-Bochs `persist_disk` check in `tools/build_os.py` runs in the default build flow (also with `--build-only`) and asserts the helper contract: non-persistent prepare/cleanup removes both copies; the first persistent prepare creates the disk from the template and cleanup keeps it; after a simulated guest write to the persistent file a second prepare reuses the file untouched; an existing wrong-size file raises `ValueError` and is left unchanged. Expected check counts become 15 passed for the default run, 16 with `--check-golden`, and 3 with `--build-only --check-golden`.

## 3. Consequences

Positive:

- Files written through `echo <text> > /NAME` in an interactive `run.bat` / `--run-gui --persist` session survive closing Bochs and relaunching, because the same FAT32 root image file is reused.
- The launcher-level lifecycle is testable without a GUI: `prepare_gui_disks` and `cleanup_gui_disks` are pure filesystem operations covered by `persist_disk` on every build.
- Build determinism is untouched: `atalanta-floppy.img` and `atalanta-root.img` remain byte-identical and CI artifacts are not mixed with guest state.

Negative and accepted trade-offs:

- The persistent disk is long-lived guest state: it can hold deleted fixtures or stale content after the deterministic fixture layout changes; the size check catches only truncation/corruption, and recovery is deleting `atalanta-persist-root.img` (documented).
- Bochs holds the persistent disk exclusively while running; a second concurrent `--persist` launch fails inside Bochs, not with a launcher-level lock check.
- A persistent disk is not fsck-checked and FAT32 writes remain non-atomic at the cluster level; a killed guest can leave the guest-visible file state inconsistent.
- `run.bat` changes behavior from ephemeral to persistent; anyone expecting a pristine root disk per double-click must delete the image or launch `python tools/build_os.py --run-gui` without `--persist`.

Obligations created by this decision:

- Add `FR-13` in [`../requirements.md`](../requirements.md) and its row in [`../traceability.md`](../traceability.md).
- Update [`../operations.md`](../operations.md) §2/§3, [`../getting-started.md`](../getting-started.md) §2/§4, [`../testing.md`](../testing.md) §3, [`../glossary.md`](../glossary.md) (`Persistent root disk`), [`../high-level-design.md`](../high-level-design.md) §5 plus a decision section, [`../plan/roadmap.md`](../plan/roadmap.md), [`../plan/risks.md`](../plan/risks.md), [`../development-status.md`](../development-status.md) and [`../../tracking/development-log.md`](../../tracking/development-log.md).
- Regenerate the `.ai` indexes and `docs/context-map.md`; keep INV-05 (Python standard library only).

## 4. Alternatives considered

| Alternative | Why it was rejected |
| --- | --- |
| Make every `--run-gui` launch persistent without a flag | Silently changes the existing ephemeral behavior of interactive runs and makes fixture drift accumulate on every GUI launch without an explicit opt-in; the flag keeps both modes under the caller's control (run.bat opts in, direct invocations choose). |
| Add `--disk PATH` and `--reset-persist` flags | Adds configuration items with precedence rules and extra branches for no capability the fixed path plus "delete the file to reformat" lacks; a single fixed name under `out_dir` stays predictable and machine-checkable. |
| Persist the floppy image too | The floppy embeds the freshly built kernel and loader; reusing an old floppy would boot stale kernel bytes against fresh sources and break the image-from-source expectation (INV-08). |
| Reuse the `--out DIR` build artifacts in place as the persistent disk | `--out` images are deterministic build outputs that CI compares and callers may wipe; mixing guest writes into them would corrupt their artifact meaning. A separate `atalanta-persist-root.img` keeps build outputs and runtime state apart. |
| Rely on a manual Bochs session to verify persistence | Not repeatable and not run by CI or the build entry; the launcher-level `persist_disk` check is automated, while the kernel/FAT32 write path is already covered by the `fat32_write`/`fat32_overwrite` boot checks. |

## 5. Review triggers

- Revisit if a configurable persistent-disk path or a launcher-level reset command is requested, or if multiple concurrent interactive instances must share or queue on one persistent disk.
- Revisit if the FAT32 fixture layout is replaced in a way the size check cannot detect, or if an fsck/repair step is added for persistent disks.
- Revisit if `run.bat` should stop passing `--persist`, or if interactive runs move out of `dist/` into a dedicated state directory.
