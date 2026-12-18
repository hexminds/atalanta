---
card_id: TC-008
title: Shell output redirection to a file with minimal FAT32 write support
level: L2
status: Done
owner: funnyddq
created: 2026-12-18
related_adr: [ADR-0008]
related_inv: [INV-04, INV-05, INV-08]
---

# TC-008 Shell output redirection to a file with minimal FAT32 write support

## Goal

The shell gains `echo <text> > /NAME` — stdout of a command is captured and written to a **new** file on the FAT32 volume, readable by `ls` and `cat` in the same boot. The filesystem gains the smallest write path: an ATA write-sector primitive and a single-cluster create (a name that already exists is rejected). Overwrite, delete, LFN, subdirectories, multi-cluster files, `>>` and `|` remain deferred.

## Basis

- Decision: [`docs/adr/0008-writable-fat32-shell-redirect.md`](../../docs/adr/0008-writable-fat32-shell-redirect.md) (Proposed, L2)
- Upstream plan: [`docs/plan/roadmap.md`](../../docs/plan/roadmap.md) §4 — the ADR-0006 "read-only first" extension ("write/delete/LFN deferred").
- Requirements: new `FR-10` in [`docs/requirements.md`](../../docs/requirements.md); the read-only `FR-08`/`FR-09` are unchanged.

## Change Level and Rationale

L2. The change adds user-visible shell behavior and a new on-disk write path (ATA write + FAT32 directory/FAT mutation). It does not alter the boot chain, the handoff contract (INV-07), the panic protocol, or the build-image bytes (writes are confined to the per-boot disk copy). The `Accepted` ADR precedes implementation; this card stays `Draft` until ADR-0008 is `Accepted`.

## Design Proposal (mandatory before coding)

1. **Change points and files**: `kernel/kernel.mtm` (add `outw` extern, `g_capture`/`g_capture_buf`/`g_capture_len`, `write_u16_le`/`write_u32_le`, `ata_write_sector`, `fat32_alloc_cluster`, `fat32_write_fat_entry`, `fat32_find_free_dir_entry`, `fat32_write_dir_entry`, `fat32_create_file`; make `kputc` capture-aware; clear capture at the top of `isr_dispatch`; split `shell_exec` into `shell_exec_body` + `>` redirection); `kernel/isr.ttm` (add `outw`); `tools/build_os.py` (extend the FAT32 boot with write steps and a `fat32_write` check); `docs/**` and `.ai/**` (sync).

2. **Approach**: capture at the console boundary (`kputc`) so `echo` is redirected for free; the shell splits on the first `>` into command half and path half, runs the command half under capture, then encodes the path and creates the file from the captured bytes. The write path reuses the shared 512-byte sector buffer with one read-modify-write per sector; FAT mutations write both FAT copies and preserve the top 4 entry bits.

3. **Compatibility and impact**: existing commands (`ls`, `cat`, `echo`, `help`, …) are unchanged when no `>` is present; the 11 existing boot checks still run before the write steps. Runtime writes never touch the build-time image template (`boot_and_drive` boots a copy), so the image sha256 stays fixed.

4. **Rejected alternatives and why**: overwrite/delete/append in the same batch, the `|` pipeline first, per-command buffering, and a dedicated second write buffer — all rejected in ADR-0008 §4.

5. **Verification method**: red phase = build with the write path present but `fat32_create_file` returning failure unconditionally → the new `fat32_write` check fails; green phase = restore the path and observe `[PASS] fat32_write`. A full `python tools/build_os.py` run must report 12 passed / 0 failed.

## Files Allowed to Change (whitelist)

- `kernel/kernel.mtm`, `kernel/isr.ttm`
- `tools/build_os.py`
- `docs/requirements.md`, `docs/traceability.md`, `docs/high-level-design.md`, `docs/glossary.md`, `docs/development-status.md`, `docs/development-log.md`, `docs/adr/0008-writable-fat32-shell-redirect.md`, `docs/adr/README.md`
- `.ai/task-cards/TC-008-writable-fat32-shell-redirect.md`, `.ai/task-cards/INDEX.md` (regenerated), `.ai/sessions/**`

## Explicitly Forbidden

- Changing the boot chain, the INV-07 handoff, the panic protocol, or the build-image bytes
- Overwrite/delete/LFN/subdirectory/multi-cluster/append/`|` pipeline (out of scope for this batch)
- Third-party runtime dependencies (INV-05): only `outw` and Python stdlib are added
- Hand-editing generated artifacts (INV-02)
- Demoting or deleting the existing 11 boot smoke checks

## Test Plan

- Tests added/modified: `tools/build_os.py` — extend the FAT32 boot steps with `echo hello-write > /WRITE.TXT`, `ls /`, `cat /WRITE.TXT`, and `echo again > /WRITE.TXT`, then add a `fat32_write` check over those markers.
- Red-phase command and expected failure: `python tools/build_os.py` with `fat32_create_file` stubbed to fail → `[FAIL] fat32_write`.
- Failure paths: redirect with a missing path → `redirect: missing path`; a name that already exists → `write: file exists`; content longer than 4096 bytes is truncated to the buffer size.

## Acceptance

- [x] Red phase observed and recorded
- [x] Green phase observed and recorded
- [x] Verification row from AGENTS.md §2.2 applied
- [x] Generated artifacts regenerated and checked
- [x] Controlled documents bumped once
- [x] Commit message carries a type prefix and an anchor
- [x] No new compiler warnings

## Documents to Sync

- [x] docs/requirements.md (FR-10), docs/traceability.md (FR-10)
- [x] docs/high-level-design.md §1/§6/§10
- [x] docs/glossary.md (Stdout, Output capture, Output redirection, Single-cluster file)
- [x] docs/development-status.md, docs/development-log.md, docs/plan/roadmap.md (P4.4), docs/testing.md
- [x] docs/adr/README.md (ADR-0008 index), .ai indexes

## Actual Changes / Deviations (fill in when done)

- **`fat32_create_file` returns 1 on success / 0 on any failure**, and the shell maps every failure to the single message `write: file exists`; the three failure causes (name already exists, no free cluster, no free directory entry) are not distinguished, and the last two are not exercised by the smoke test.
- **Capture lives in a single global 4096-byte buffer** (`g_capture_buf` / `g_capture_len`), so one redirect runs at a time and content beyond 4096 bytes is truncated; no dynamic allocation.
- **`fat32_write_fat_entry` preserves the top 4 entry bits** via a shift-built mask (`0x0F << 28`) rather than a high-value literal, and writes both FAT copies with one read-modify-write each.
- **Writes reuse the shared 512-byte `g_ata_buf`**, one sector per `ata_write_sector`, so no dedicated second buffer was added (matching ADR-0008 §4).
- The boot smoke test grew from 11 to 12 checks: the new `fat32_write` check asserts `write ok`, the `WRITE.TXT` listing, `cat` returning `hello-write`, and `write: file exists` on the second redirect.
