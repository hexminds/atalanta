---
title: First kernel boot contract (x86-64 long mode, Bochs)
adr_id: ADR-0002
version: 0.4
status: Accepted
owner: funnyddq
last_reviewed: 2026-12-19
deciders: funnyddq
date: 2026-12-18
category: adr
source_of_truth: true
---

# ADR-0002 First kernel boot contract (x86-64 long mode, Bochs)

## 1. Context

The P1 foundation established the document-driven framework and a superseded C11 CLI scaffold, but [`../high-level-design.md`](../high-level-design.md) §8 left three deliberate gaps that block any kernel work: the boot image format and sector layout, the initial CPU mode (protected vs. long mode), and the bootloader language. INV-07 requires the bootloader→kernel handoff to be a public, tested contract.

A working x64 boot chain and kernel already exist in `boot/` and `kernel/` (migrated from the sibling Matum repository). This ADR fixes the open items so the existing implementation, the documents and the verification all describe the same contract.

## 2. Decision

The kernel is a **64-bit long-mode kernel** whose boot chain is `MBR → Stage2 loader → PE64 kernel`, assembled and linked by **Tatum**, driven by one build entry point, and verified by a **Bochs** boot smoke test over the `0xE9` debug port and a COM1 socket.

1. **Boot image format** — a flat 10 MiB disk image (20 cylinders, 16 heads, 63 sectors/track, 512-byte sectors):

   | LBA | Content | Size |
   | --- | --- | --- |
   | 0 | MBR (real mode, `0x7C00`) | 1 sector (510 bytes + `0xAA55`) |
   | 1–4 | Stage2 loader (`0x7E00`) | 4 sectors (2048 bytes) |
   | 5+ | PE64 kernel image (`0x10000`, remapped to `0x100000`) | ⌈size/512⌉ sectors (patched into MBR offset `0x1FC`) |

   The MBR uses `int 0x13` `AH=0x42` (LBA extended read) and jumps to `0x0000:0x7E00`. The loader is loaded at `0x7E00`; the PE64 kernel is loaded at physical `0x10000` and its sections are copied to image base `0x100000`. The MBR reads the kernel by a sector count patched into the boot sector at offset `0x1FC` by the build from the kernel's actual size, so there is no fixed kernel-size cap.

2. **Initial CPU mode** — the loader enters 64-bit long mode: real mode → 32-bit protected mode → long mode. It builds a 4-level identity page table at `0x90000` (`PML4@0x90000`, `PDPT@0x91000`, `PD@0x92000`) mapping 0–16 MiB with 2 MiB pages, then enables `CR4.PAE`, `EFER.LME` and `CR0.PG`.

3. **Bootloader language** — Tatum assembly (lang 前端语法) for both `boot/mbr.ttm` and `boot/loader.ttm`. The kernel is Matum targeting `x64-freestanding`, linked by `tatum-link` into a PE64 executable with image base `0x100000`.

4. **Kernel handoff contract (INV-07)** — the loader calls `kernel_main` using the Win64 (Microsoft x64) calling convention with one argument in `RCX`:

   - Entry symbol: `kernel_main`.
   - Argument: pointer to a boot-info structure at physical `0x5000`.
   - Boot-info layout: `uint32 e820_count` at offset 0, `uint32 reserved` (=0) at offset 4, then up to 64 E820 entries of 24 bytes each (`uint64 base`, `uint64 length`, `uint32 type`, `uint32 attrs`) starting at offset 8.
   - Machine state at entry: long mode, identity-mapped 0–16 MiB, `RSP = 0x200000`, GDT selector `0x18` (64-bit code) and `0x10` (data).

5. **Verification emulator** — Bochs replaces the earlier QEMU choice. The build entry point writes a Bochs config that boots the image with `memory 32 MB`, `ata0-master` as a flat disk, `com1` as a socket server, `port_e9_hack` enabled (all rings), `display_library: nogui` and `panic: action=fatal`. The smoke test drives the shell over COM1 and asserts the post-boot state. Debug markers on `0xE9`: `M` (MBR), `B` (MBR loads done), `L` (loader), `3` (protected mode), `6` (long mode), `K` (kernel entry), `!` (disk error).

## 3. Consequences

Positive:

- The boot chain, the kernel entry and the handoff state are a single, testable contract instead of three open questions.
- The Bochs `0xE9`/COM1 harness runs headless and deterministic, so the boot smoke test can gate every kernel change.
- The contract is stable enough for P2.1–P2.4 acceptance (boot reaches the kernel, post-init state, console, deterministic image).

Negative and accepted trade-offs:

- Long mode requires the loader to build page tables before the kernel runs; this is more bootloader code than a real-mode handoff would need. Accepted because the kernel already targets x86-64.
- Bochs is a test-time external tool; a machine without it runs build-only and reports SKIP, never a false pass.
- The PE64 image has no fixed sector-count cap, but it still has physical bounds: it must fit the 1.44 MiB floppy kernel area (LBA 5..2879, ~1.4 MiB) and the raw-image load region `0x10000`..`0x90000` (512 KiB before it reaches the loader's page tables); the layout must be revisited before either becomes a real limit.

Obligations created by this decision:

- [`../high-level-design.md`](../high-level-design.md) §2, §3, §5 and §8 must record this contract (no longer "not yet decided").
- [`../operations.md`](../operations.md), [`../testing.md`](../testing.md) and [`../technology-selection.md`](../technology-selection.md) must name Bochs and `tools/build_os.py`, not QEMU.
- The C11 scaffold (superseded by this kernel) is removed in the same batch.

## 4. Alternatives considered

| Alternative | Why it was rejected |
| --- | --- |
| 32-bit protected mode handoff | The kernel targets x86-64 and the long-mode path is already implemented; a protected-mode handoff would split the toolchain target and add a second mode switch. |
| QEMU as the boot smoke emulator | QEMU's serial/debug port behavior is convenient but Bochs' `port_e9_hack` + COM1 socket is simpler to automate headlessly and is already wired into the build entry point. |
| Bootloader written in Matum instead of Tatum assembly | The bootloader needs precise 16/32/64-bit control and fixed offsets; Tatum (NASM syntax) expresses that directly and is already the assembler of record. |
| ELF or flat binary kernel instead of PE64 | Matum's `x64-freestanding` target emits PE64, which the existing loader already parses; switching formats would add a loader rewrite for no benefit. |

## 5. Review triggers

Revisit when the kernel outgrows the raw-image load region (`0x10000`..`0x90000`, i.e. 512 KiB) or the floppy kernel area (LBA 5..2879), when a second architecture is added, or when the boot smoke test no longer runs deterministically under Bochs.
