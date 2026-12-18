---
title: Floppy boot with a full-disk FAT32 root mounted at /
adr_id: ADR-0006
version: 0.2
status: Accepted
owner: funnyddq
last_reviewed: 2026-12-18
deciders: funnyddq
date: 2026-12-18
category: adr
source_of_truth: false
---

# ADR-0006 Floppy boot with a full-disk FAT32 root mounted at /

## 1. Context

The P2 kernel boots from a single flat 10 MiB disk image (ADR-0002): `MBR → Stage2 loader → PE64 kernel`, with no block-device driver and no filesystem. The charter's non-goals forbid POSIX/libc compatibility but not a filesystem, and the next capability to add is a FAT32 filesystem.

The proposed direction separates the boot medium from the data medium, mirroring the common Unix layout: a boot floppy loads the kernel, and a separate data disk carries a full-disk FAT32 volume mounted at the path root `/`. This keeps the boot chain free of any FAT32 parsing and gives the filesystem a clean single mount point.

Three constraints bound the design:

1. The bootloader runs in real mode via BIOS `int 0x13`; the long-mode kernel cannot reuse it, so the kernel needs its own block driver (INV-05: no third-party runtime).
2. The bootloader→kernel register/ABI handoff is a public contract (INV-07) and must not be changed without reason.
3. Host build and gate scripts use only the Python 3 standard library (INV-05), so the FAT32 image must be produced by an in-repo formatter, deterministically (INV-08), not by an external `mkfs.fat`.

## 2. Decision

Boot from a 1.44 MB raw floppy and mount a separate full-disk FAT32 data disk at the path root `/`:

1. **Boot medium — raw 1.44 MB floppy.** The existing `MBR → Stage2 loader → PE64 kernel` chain moves onto a floppy boot sector (LBA 0) with the loader at LBA 1–4 and the PE64 kernel at LBA 5+, all loaded by BIOS `int 0x13 AH=0x42`. The floppy is **not** FAT12-formatted: the kernel is loaded raw, so a FAT12 reader would add bootloader complexity for no benefit. The loader→kernel handoff (INV-07) is unchanged: `kernel_main` via the Win64 ABI, boot-info at physical `0x5000`, `RSP=0x200000`, GDT selectors `0x10`/`0x18`, identity-mapped 0–16 MiB.

2. **Data disk — full-disk FAT32 ("superfloppy").** A separate flat disk image (default 64 MiB) whose very first sector is the FAT32 BPB (no MBR partition table). The kernel addresses it as the **ATA primary master** (I/O base `0x1F0`), the single block device of the current Bochs harness.

3. **Block driver — ATA PIO, LBA28, polled.** A new kernel layer reads/writes 512-byte sectors through `0x1F0`–`0x1F7`, reusing the existing `inb`/`outb` primitives. It polls the status port with a bounded timeout and reports errors as stable panic codes (INV-06). It does not enable IRQ14, keeping the current PIC mask (IRQ1 only) unchanged.

4. **FAT32 driver — read-only first.** Parse the BPB (bytes/sector, sectors/cluster, reserved sectors, number of FATs, sectors per FAT, root cluster), compute cluster→LBA and walk FAT cluster chains. On-disk fields are little-endian and their order is documented and tested (INV-04). First milestone is read-only: mount, list a directory, read a file; write/delete/LFN are deferred.

5. **Minimal VFS — mount at `/`.** A single-mount VFS layer treats the FAT32 root directory as the path root; the path separator is `/` (e.g. `ls /`, `cat /HELLO.TXT`). This is a naming convention, **not** POSIX: no inodes, no permissions, no symlinks, no multi-mount (charter non-goal #2).

6. **Build — two deterministic images.** `tools/build_os.py` produces `atalanta-floppy.img` (1.44 MB boot floppy) and `atalanta-root.img` (64 MiB full-disk FAT32, formatted by an in-repo Python-stdlib formatter) and boots Bochs with `floppya` + `ata0-master` and `boot: floppy`. Both images remain byte-identical across repeated builds (INV-08).

## 3. Consequences

Positive:

- Boot and data media are separated, matching the requested `/boot`-on-floppy, `/`-on-disk layout; the kernel needs no real-mode FAT32 parser.
- The INV-07 register/ABI handoff is preserved; only the boot medium and the boot-chain description change.
- FAT32 is added one capability at a time (block read → volume parse → directory/file read → VFS/shell), each independently testable.

Negative and accepted trade-offs:

- Two images instead of one; the boot smoke test and the Bochs harness must manage a floppy and a disk.
- ATA PIO is slow relative to DMA, but the first milestone reads only a few sectors and the current PIC configuration (IRQ1 only) favors polling.
- The floppy (1.44 MB) caps the kernel+loader size; the current 64 KiB kernel fits, but this is a new hard limit.
- `/` is a convention, not POSIX; callers must not assume POSIX path or permission semantics.

Obligations created by this decision:

- Update `high-level-design.md` §2 (boot chain), §3 (handoff unchanged, root-disk convention), §4/§6 (new block/FAT32/VFS layers).
- Add functional requirements to `requirements.md` and rows to `traceability.md`.
- Add glossary terms (block device driver, FAT32 driver, VFS, mount, root directory, path).
- Add a roadmap phase (P4) for the filesystem capability.
- Extend `tools/build_os.py` (two images, Bochs floppy+disk config, smoke assertions) and add the Python-stdlib FAT32 formatter.

## 4. Alternatives considered

| Alternative | Why it was rejected |
| --- | --- |
| Embedded FAT32 partition at a fixed LBA inside the single boot disk | Mixes boot and data media; keeps the `/boot`-and-`/` split hidden and is less faithful to the requested Linux-like layout. |
| Kernel stored as a file on the FAT32 disk, loaded by the bootloader | Requires a real-mode FAT32 reader in the bootloader; defers no complexity and expands the boot chain. |
| FAT12-formatted boot floppy | The kernel is loaded raw, so a FAT12 reader adds bootloader work with no benefit. |
| Single-partition MBR on the data disk instead of superfloppy | The data disk is never booted; a partition table adds an indirection with no purpose. |
| AHCI / DMA block driver | The Bochs harness uses the IDE `ata0` interface; PIO is simpler and sufficient for the first milestone. |
| POSIX-like VFS (inodes, permissions, multi-mount) | Out of scope per charter non-goal #2; a single FAT32 mount at `/` is enough. |

## 5. Review triggers

Revisit when the kernel outgrows the 1.44 MB floppy, when write/delete or long filenames are needed, when a second block device or multiple mounts appear, or when cross-host byte-identity is re-evaluated.
