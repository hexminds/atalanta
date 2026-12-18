---
title: Current Development Status
doc_id: STATUS
version: 0.12
status: Accepted
owner: funnyddq
last_reviewed: 2026-12-18
category: overview
source_of_truth: true
---

# Current Development Status

> **Snapshot date: 2026-12-18.** This file is a snapshot of current state and is rewritten in full after each batch. History lives in [`development-log.md`](./development-log.md) (append-only; locate with `grep -n '^## '`); navigation is in [`context-map.md`](./context-map.md); the document map is maintained only in [`index.md`](./index.md). **Session-start reading**: `python tools/check_context_budget.py --boot` → all of this file → the latest record under `.ai/sessions/` → `context-map.md` to locate sections → read 1–3 sections.

## Current phase: P4 filesystem complete (read + minimal write); P3 hardening in progress (three items done)

- **Completed**: P1 (TC-001 / ADR-0001); P2 boot chain, kernel entry, console and deterministic image (TC-002 / ADR-0002); NFR-04 Windows host CI build + byte-compare (TC-003 / ADR-0003); P3 boot-time panic report protocol (TC-004 / ADR-0004); P3 documentation site (TC-005 / ADR-0005); P4 floppy boot + full-disk FAT32 root at `/` (TC-006 / ADR-0006); P4 shell output redirection + minimal FAT32 write (TC-008 / ADR-0008); P3 Golden image comparison (TC-007 / ADR-0007).
- **Deferred**: NFR-04 cross-host byte-identity — Linux/macOS hosts wait on the Matum `x64-freestanding` port; FAT32 overwrite/delete/LFN/subdirectories/multi-cluster/append/`|` pipeline (ADR-0008, minimal single-cluster create only).
- **In progress**: P3 hardening — boot-time debugger protocol, documentation site and Golden image comparison done; sanitizer equivalents remain.

| Date | Card | Content |
| --- | --- | --- |
| 2026-12-18 | TC-001 / ADR-0001 | Bootstrapped the repository: documentation framework, gates, `.ai` runtime, CI matrix. |
| 2026-12-18 | TC-002 / ADR-0002 | First bootable kernel: `boot sector → Stage2 → PE64` boot chain, long-mode kernel, console, PMM/VMM, deterministic image, Bochs boot smoke test. |
| 2026-12-18 | TC-003 / ADR-0003 | Windows host CI build: `--out` + sha256 image hash, two-pass byte-compare; Linux/macOS hosts deferred. |
| 2026-12-18 | TC-004 / ADR-0004 | Boot-time panic report protocol: stable `PANIC code=… desc=…` + 15-GPR dump, table-driven codes; MBR load window 64→128 sectors (ADR-0002 0.2). |
| 2026-12-18 | TC-005 / ADR-0005 | Documentation site: VitePress renders `docs/**` as a derived view plus a compile/Bochs/boot getting-started guide; INV-05 narrowed. |
| 2026-12-18 | TC-006 / ADR-0006 | Floppy boot + full-disk FAT32 root mounted at `/`: ATA PIO block driver, read-only FAT32 driver, single-mount VFS, `ls`/`cat` shell commands, two deterministic images. |
| 2026-12-18 | TC-008 / ADR-0008 | Shell output redirection + minimal FAT32 write: `echo <text> > /NAME` creates a single-cluster file (`outw` ATA write, cluster alloc, 8.3 directory entry); overwrite/delete/LFN remain deferred. |
| 2026-12-18 | TC-007 / ADR-0007 | Golden image comparison: a checked-in sha256 manifest (`tools/golden-images.sha256`) plus `--check-golden`; the CI `build-image` job checks the manifest on pass 1 and byte-compares both images across two passes. |

## Status highlights

- **Target**: a small x86-64 long-mode kernel in Matum, assembled/linked by Tatum, producing deterministic images ([`charter.md`](./charter.md), [`high-level-design.md`](./high-level-design.md)).
- **Boot chain**: boot floppy `boot sector → Stage2 loader → PE64 kernel`; the loader builds a 4-level identity map and calls `kernel_main` via the Win64 ABI (ADR-0002). The data medium is a separate full-disk FAT32 volume on `ata0-master` (ADR-0006).
- **Kernel**: VGA/COM1 console, PIC+IDT with `#UD`/`#PF` dispatch, bitmap PMM, 4-level VMM, PS/2 + serial input, shell CLI, ATA PIO block driver, FAT32 driver (read + minimal single-cluster create), single-mount VFS at `/` with `ls`/`cat` and `>` redirection ([`kernel/kernel.mtm`](../kernel/kernel.mtm)).
- **Build**: two deterministic images — `atalanta-floppy.img` (1.44 MiB boot floppy) and `atalanta-root.img` (64 MiB full-disk FAT32, Python-stdlib formatter) ([`tools/build_os.py`](../tools/build_os.py), [`tools/fat32_format.py`](../tools/fat32_format.py)).
- **Tests**: 6 CTest document gates plus the `tools/build_os.py` boot smoke test (Bochs, `0xE9` + COM1, 12 checks: 1 build + 11 boot); `--check-golden` adds an opt-in `golden_image` check against the sha256 manifest.
- **Documents**: ADR-0001–0008 Accepted; FR-01–FR-10 and NFR-01–NFR-03 implemented; NFR-04 Windows host done, cross-host deferred.

## Next steps (recommended order)

1. Continue P3 hardening: sanitizer equivalents remain (boot-time debugger protocol, documentation site and Golden image comparison done, TC-004 / TC-005 / TC-007).
2. Port Matum's `x64-freestanding` target to Linux/macOS to un-defer NFR-04's cross-host byte-identity.
3. Extend the FAT32 milestone when needed: overwrite/delete/LFN/subdirectories/multi-cluster/append/`|` pipeline (deferred per ADR-0008).
4. Commit only with owner authorization ([`AGENTS.md`](../AGENTS.md) §9).

## Open items and known issues

| Item | Current state | Where it goes |
| --- | --- | --- |
| NFR-04 cross-host CI matrix | Windows host build + byte-compare implemented; Linux/macOS deferred on the Matum `x64-freestanding` port | [`.github/workflows/ci.yml`](../.github/workflows/ci.yml), [`traceability.md`](./traceability.md) NFR-04 |
| P3 hardening | In progress — boot-time debugger protocol (TC-004 / ADR-0004), documentation site (TC-005 / ADR-0005) and Golden image comparison (TC-007 / ADR-0007) done; sanitizer equivalents remain | [`plan/roadmap.md`](./plan/roadmap.md) P3 |
| FAT32 overwrite/delete/LFN/subdirs/multi-cluster/append/`\|` | Deferred (ADR-0008 minimal single-cluster create only); revisit when a fuller writable filesystem is needed | [`adr/0008-writable-fat32-shell-redirect.md`](./adr/0008-writable-fat32-shell-redirect.md) §5 |

## Key numbers (measured 2026-12-18)

| Metric | Value |
| --- | --- |
| CTest cases registered | 6 (document gates) |
| Boot smoke checks | 12 (`build_os.py`: 1 build + 11 boot checks) |
| Requirements | 10 FR + 4 NFR (FR-01–FR-10 and NFR-01–NFR-03 implemented; NFR-04 Windows done, cross-host deferred) |
| ADRs | 8 |
| Controlled documents | re-measured by `check_docs.py` after this batch |
| `AGENTS.md` size | within the 16 KB ceiling (`tools/check_context_budget.py`) |

## Document map and maintenance

- The map is maintained only in [`index.md`](./index.md) §1; navigation is in [`context-map.md`](./context-map.md).
- This file is rewritten in full after each batch and keeps only current facts.
- Size ceilings: status ≤ 24 KB, one handoff ≤ 8 KB, one card ≤ 24 KB, `AGENTS.md` ≤ 16 KB.
