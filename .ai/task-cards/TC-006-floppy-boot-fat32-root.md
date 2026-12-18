---
card_id: TC-006
title: Floppy boot with a full-disk FAT32 root mounted at /
level: L2
status: Done
owner: funnyddq
created: 2026-12-18
related_adr: [ADR-0006]
related_inv: [INV-04, INV-05, INV-06, INV-07, INV-08]
---

# TC-006 Floppy boot with a full-disk FAT32 root mounted at /

## Goal

`tools/build_os.py` produces two deterministic images — `atalanta-floppy.img` (1.44 MB boot floppy) and `atalanta-root.img` (64 MB full-disk FAT32) — and Bochs boots from the floppy while the kernel, through a new ATA PIO block driver, a read-only FAT32 driver and a single-mount VFS at `/`, answers `ls /` and `cat /HELLO.TXT` with the expected output.

## Basis

- Decision: [`docs/adr/0006-floppy-boot-fat32-root.md`](../../docs/adr/0006-floppy-boot-fat32-root.md) (Accepted, L2)
- Invariants narrowed: INV-04 (little-endian FAT32 field order documented and tested), INV-05 (FAT32 formatter is Python-stdlib only), INV-06 (ATA errors panic with stable codes), INV-07 (handoff unchanged), INV-08 (both images byte-identical)
- Upstream plan: [`docs/plan/roadmap.md`](../../docs/plan/roadmap.md) §1/§3 — new P4 filesystem phase to be added

## Change Level and Rationale

L2. The change alters the boot medium (single 10 MiB image → floppy + disk), adds a new artifact contract (two images) and a new user-visible shell surface (`ls`, `cat`), but it does not change the INV-07 register/ABI handoff, the panic protocol shape (INV-06) or any architecture invariant. The `Accepted` ADR precedes implementation; this card stays `Draft` until ADR-0006 is `Accepted`.

## Design Proposal (mandatory before coding)

1. **Change points and files**: `boot/mbr.ttm` and `boot/loader.ttm` (floppy sector layout: boot sector LBA 0, loader LBA 1–4, PE64 kernel LBA 5+, loaded by `int 0x13 AH=0x42`); `tools/build_os.py` (two-image build, Bochs `floppya` + `ata0-master`, `boot: floppy`, smoke assertions); new `tools/fat32_format.py` (Python-stdlib full-disk FAT32 formatter); new `kernel/ata.ttm` (ATA PIO LBA28 polled block driver); new `kernel/fat32.ttm` (BPB parse, cluster→LBA, FAT chain walk, read-only); new `kernel/vfs.ttm` (single mount at `/`); `kernel/kernel.mtm` (wire the layers and add `ls`/`cat` shell commands); `docs/**` (design, requirements, traceability, glossary, roadmap).

2. **Approach**: layered top-down — VFS calls FAT32, FAT32 calls the block driver, the block driver reuses the existing `inb`/`outb` primitives and polls the `0x1F7` status port with a bounded timeout, reporting errors as stable panic codes (INV-06). FAT32 on-disk fields are decoded little-endian with documented order and Golden byte cases (INV-04). First milestone is read-only: mount, list `/`, read a file; write/delete/LFN are deferred.

3. **Compatibility and impact**: INV-07 handoff is unchanged (`kernel_main` via Win64 ABI, boot-info at `0x5000`, `RSP=0x200000`, selectors `0x10`/`0x18`, identity map 0–16 MiB); only the boot medium and boot-chain description change. The PIC mask (IRQ1 only) stays, so the block driver polls without IRQ14. The floppy caps kernel+loader at 1.44 MB (currently ~64 KiB).

4. **Rejected alternatives and why**: single-image FAT32 partition at a fixed LBA, bootloader-resident FAT32 reader, FAT12 boot floppy, MBR partition table on the data disk, AHCI/DMA — all rejected in ADR-0006 §4.

5. **Verification method**: build + Bochs boot smoke test extended with `ls /` and `cat /HELLO.TXT` assertions; the expected file bytes come from a Golden FAT32 image checked into the test harness and reproduced by the in-repo formatter (INV-08).

## Files Allowed to Change (whitelist)

- `boot/mbr.ttm`, `boot/loader.ttm`
- `kernel/kernel.mtm`, `kernel/ata.ttm`, `kernel/fat32.ttm`, `kernel/vfs.ttm`
- `tools/build_os.py`, `tools/fat32_format.py`
- `docs/**`, `.ai/**`

## Explicitly Forbidden

- Changing the INV-07 bootloader→kernel handoff register/ABI contract
- Third-party runtime dependencies (INV-05); the formatter must be Python 3 standard library only
- Write/delete/LFN support in this first milestone (deferred per ADR-0006)
- POSIX semantics: no inodes, permissions, symlinks or multi-mount
- Hand-editing generated artifacts (INV-02)

## Test Plan

- Tests added/modified: `tools/build_os.py` smoke assertions (floppy boot + `ls /` + `cat /HELLO.TXT` byte match); Golden FAT32 fixture for the formatter.
- Red-phase command and expected failure: `python tools/build_os.py --run` fails the new `ls /`/`cat /HELLO.TXT` assertions before `kernel/ata.ttm`/`kernel/fat32.ttm`/`kernel/vfs.ttm` exist (shell reports unknown command).
- Failure paths: missing `ata0-master` → stable ATA panic code; bad BPB signature → stable FAT32 panic code; out-of-range cluster chain → bounded, panic rather than hang (INV-06).

## Acceptance

- [x] Red phase observed and recorded
- [x] Green phase observed and recorded
- [x] Verification row from AGENTS.md §2.2 applied
- [x] Generated artifacts regenerated and checked
- [x] Controlled documents bumped once
- [x] Commit message carries a type prefix and an anchor
- [x] No new compiler warnings

## Documents to Sync

- [x] docs/development-status.md
- [x] docs/development-log.md
- [x] docs/high-level-design.md §2/§3/§4/§5/§6, docs/requirements.md, docs/traceability.md, docs/glossary.md, docs/plan/roadmap.md (P4)

## Actual Changes / Deviations (fill in when done)

- **All storage layers live in `kernel/kernel.mtm`**, not in the proposed `kernel/ata.ttm` / `kernel/fat32.ttm` / `kernel/vfs.ttm` files. Matum has no cross-file `import`, so the ATA PIO driver, the FAT32 parser and the VFS are all defined in the single kernel file; `kernel/isr.ttm` keeps only the `inw` assembly primitive.
- **Image names**: the build emits `atalanta.img` (boot floppy) and `root.img` (FAT32 data disk) rather than the `atalanta-floppy.img` / `atalanta-root.img` names in the Goal; both are still byte-identical across repeated builds (INV-08).
- **Floppy read API**: the boot sector uses `int 0x13 AH=0x02` CHS reads (one sector per call) instead of the `AH=0x42` extended reads named in the proposal, because the 1.44 MiB medium is addressed by CHS; the destination-buffer register is `ES:BX`, which was corrected during bring-up.
- The boot smoke test grew from 8 to 11 checks: `fat32_mount`, `fat32_list` and `fat32_cat` assert the mount message, the `ls` listing and the `cat` byte match.
