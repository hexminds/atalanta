---
card_id: TC-024
title: Prompt shows root@hermes with a # terminator and a /home/root default working directory
level: L2
status: Done
owner: funnyddq
created: 2026-12-21
related_adr: [ADR-0024]
related_inv: [INV-02, INV-05, INV-08]
---

# TC-024 Prompt shows `root@hermes` with a `#` terminator and a `/home/root` default working directory

## Goal

Change the shell prompt to a conventional UNIX-style root prompt — `root@hermes: ` + current path + ` #` — where `root` is the user, `hermes` is the host, `: ` separates host from path and ` #` is the root terminator. At boot the shell starts in `/home/root` (a real home directory), so `pwd`/`$PWD` print `/home/root` and the prompt is `root@hermes: /home/root #`. Two related fixes share the batch: the stale `Mounted read-only FAT32 volume at /` banner is corrected to `Mounted FAT32 volume at / (read-write)`, and the image pre-seeds `/etc/ok.txt` so `cat /etc/ok.txt` works out of the box.

## Basis

- Decision: [`docs/adr/0024-prompt-root-at-hermes-default-cwd.md`](../../docs/adr/0024-prompt-root-at-hermes-default-cwd.md) (`Accepted`, L2), which supersedes ADR-0023 Decision 1 point 1 (the prompt string) and amends ADR-0022 Decision 1 point 2.
- Amendment notes: [`docs/adr/0022-shell-variables-hermes-prompt.md`](../../docs/adr/0022-shell-variables-hermes-prompt.md) and [`docs/adr/0023-prompt-root-user.md`](../../docs/adr/0023-prompt-root-user.md) (each names ADR-0024 at the top; both stay `Accepted`).
- Requirements: `FR-02` boot marker, `FR-21` `ls / | wc` expectation and `FR-23` acceptance markers in [`docs/requirements.md`](../../docs/requirements.md); test acceptance rows in [`docs/traceability.md`](../../docs/traceability.md).
- Invariants: INV-02 (generated artifacts named "generator + check script"; only source changes), INV-05 (Python 3 standard library only), INV-08 (both golden hashes move — the floppy hash with the kernel bytes, the root hash with the new fixtures).

## Change Level and Rationale

L2. The prompt, the boot banner and the root-image fixtures are user-visible boot/console-contract changes: the console string changes (`root ...> ` -> `root@hermes: ... #`), the mount message changes, and the deterministic image gains four fixtures. The shell name (`Hermes`), `$env:SHELL`, the OS banner/`info` (`Matum x64 OS`), any shell command and the FAT32 on-disk format are unchanged. ADR-0024 is `Accepted` and this card is `Confirmed`.

## Design Proposal (mandatory before coding)

1. **Change points and files**:
   - `kernel/kernel.mtm`: `shell_loop` prints `root@hermes: ` + `g_cwd_path` + ` #`; `fat32_mount()` prints `Mounted FAT32 volume at / (read-write)` then initializes `g_cwd_cluster`/`g_cwd_path` to `/home/root`.
   - `tools/fat32_format.py`: pre-seed `/etc` (cluster 7), `/etc/ok.txt` (cluster 8, content `ok`, 8.3 alias `OK.TXT`), `/home` (cluster 9) and `/home/root` (cluster 10, empty); update the FSInfo free count and next-free hint.
   - `tools/build_os.py`: replace every `root ...> ` prompt marker with `root@hermes: ... #`; boot anchor `root@hermes: /home/root #`; Boot 15 anchors `cd /` and reads the pre-seeded `/etc/ok.txt`; `ls / | wc` expects `5 5 44`.
   - `tools/golden-images.sha256`: regenerate both hashes.
   - `docs/adr/0024-prompt-root-at-hermes-default-cwd.md` (new), `docs/adr/0022-shell-variables-hermes-prompt.md` (amendment note), `docs/adr/0023-prompt-root-user.md` (amendment note), `docs/adr/README.md` (index row).
   - `docs/requirements.md` (FR-02/FR-21/FR-23), `docs/traceability.md`, `docs/high-level-design.md` §24, `docs/testing.md`, `docs/getting-started.md`, `docs/glossary.md`, `docs/plan/roadmap.md` (P14/P16), `docs/development-status.md`, `docs/development-log.md`.
   - `.ai/task-cards/TC-024-prompt-root-at-hermes-default-cwd.md`, `.ai/task-cards/INDEX.md` (regenerated), `.ai/sessions/SESSION-*.md`, `.ai/sessions/INDEX.md` (regenerated), `docs/context-map.md` (regenerated).

2. **Approach**: a small prompt-string change, a default-cwd initialization after mount, a deterministic fixture addition and a marker swap in the test driver. The shell name is an environment fact, not the prompt marker.

3. **Compatibility and impact**: the `root ...> ` prompt marker is retired (FR-02/FR-23 markers and every boot marker string change); the OS banner/`info`, `$env:SHELL` and all other shell messages are unchanged; the FAT32 on-disk format is unchanged (only the source image gains fixtures); both golden hashes move (INV-08). No new runtime or script dependency (INV-05).

4. **Rejected alternatives and why**: keep `root /> ` (rejected by the owner); adopt `root@hermes` but keep `/` as the default cwd (rejected — the owner asked for `/home/root`); keep the `Mounted read-only ...` message (rejected — factually wrong since ADR-0008); require a manual `mkdir /etc` + write before `cat /etc/ok.txt` works (rejected — the fixture should be pre-seeded). All rejected in ADR-0024 §4.

5. **Verification method**: the existing boot checks, whose prompt markers move to the `root@hermes: ... #` form; Boot 15 asserts the pre-seeded `/etc/ok.txt` reads `ok`; `ls / | wc` asserts `5 5 44`.

## Files Allowed to Change (whitelist)

- `kernel/kernel.mtm`
- `tools/fat32_format.py`, `tools/build_os.py`, `tools/golden-images.sha256` (regenerated hashes)
- `docs/adr/0024-prompt-root-at-hermes-default-cwd.md` (new), `docs/adr/0022-shell-variables-hermes-prompt.md` (amendment note), `docs/adr/0023-prompt-root-user.md` (amendment note), `docs/adr/README.md`
- `docs/requirements.md`, `docs/traceability.md`, `docs/high-level-design.md`, `docs/testing.md`, `docs/getting-started.md`, `docs/glossary.md`, `docs/plan/roadmap.md`, `docs/development-status.md`, `docs/development-log.md`, `docs/context-map.md` (regenerated)
- `.ai/task-cards/TC-024-prompt-root-at-hermes-default-cwd.md`, `.ai/task-cards/INDEX.md` (regenerated), `.ai/sessions/SESSION-*.md`, `.ai/sessions/INDEX.md` (regenerated)

## Explicitly Forbidden

- Renaming the shell itself (`Hermes` -> anything) or changing `$env:SHELL`
- Changing the OS boot banner or the `info` output (they stay `Matum x64 OS`)
- Changing the FAT32 on-disk format or the VFS mount contract
- Adding third-party runtime or script dependencies (INV-05)
- Hand-editing generated artifacts (INV-02)
- Writing implementation code before ADR-0024 is `Accepted` and this card is `Confirmed`

## Test Plan

- Tests modified: `tools/build_os.py` — replace every `root ...> ` prompt marker with the `root@hermes: ... #` form; the boot anchor becomes `root@hermes: /home/root #`; Boot 15 anchors `cd /`, reads the pre-seeded `/etc/ok.txt` and drops the runtime `mkdir /etc` + `echo hi > ok.txt` steps; `ls / | wc` moves from `3 3 35` to `5 5 44`; `pwd`/`$PWD` at boot move from `/` to `/home/root`.
- Red-phase command and expected failure: `python tools/build_os.py` with the marker swap in place but the kernel/image unchanged -> every prompt-based check fails (the old `root /> ` prompt appears and `cat /etc/ok.txt` fails).
- Failure paths: the prompt shows `root@hermes: ` + path + ` #`; `cat /etc/ok.txt` returns `ok`; `ls / | wc` prints `5 5 44`.

## Acceptance

- [x] Red phase observed and recorded
- [x] Green phase observed and recorded
- [x] Verification row from AGENTS.md §2.2 applied
- [x] Generated artifacts regenerated and checked
- [x] Controlled documents bumped once
- [x] Commit message carries a type prefix and an anchor
- [x] No new compiler warnings

## Documents to Sync

- [x] docs/requirements.md (FR-02, FR-21, FR-23), docs/traceability.md
- [x] docs/high-level-design.md §24, docs/testing.md, docs/getting-started.md, docs/glossary.md, docs/plan/roadmap.md (P14/P16)
- [x] docs/development-status.md, docs/development-log.md, docs/context-map.md (regenerated)
- [x] docs/adr/0024-prompt-root-at-hermes-default-cwd.md (`Accepted`), docs/adr/0022-shell-variables-hermes-prompt.md (amendment note), docs/adr/0023-prompt-root-user.md (amendment note), docs/adr/README.md
- [x] `.ai` card/index/session

## Actual Changes / Deviations

- Implemented as designed: `shell_loop` prints `root@hermes: ` + `g_cwd_path` + ` #`; `fat32_mount()` prints `Mounted FAT32 volume at / (read-write)` then resolves `/home/root` into the default working directory.
- `tools/fat32_format.py`: pre-seeds `/etc`/`/etc/ok.txt`/`/home`/`/home/root` (clusters 7–10) and updates FSInfo.
- `tools/build_os.py`: all `root ...> ` markers moved to `root@hermes: ... #`; Boot 15 reads the pre-seeded fixture; `ls / | wc` -> `5 5 44`.
- `tools/golden-images.sha256`: both hashes regenerated (floppy `0073c123…` -> `a920a43c…`, root `1bde180c…` -> `34f54292…`).
- Deviations: none. This card adds no new boot check; the pass counts stay 29 default / 30 `--check-golden`.
