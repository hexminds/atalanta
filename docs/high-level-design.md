---
title: High-Level Design
doc_id: DESIGN
version: 0.5
status: Accepted
owner: funnyddq
last_reviewed: 2026-12-18
category: design
source_of_truth: true
---

# High-Level Design

> This file is the **single source of truth for layering, module duties, the boot chain and the kernel contract**. It is a design, not a byte-level implementation guide.

## 1. Layers

| Layer | Duty | Source |
| --- | --- | --- |
| Bootloader | Real-mode first-stage loader: locate the kernel on the image and jump to its entry point. | `boot/` (Matum or Tatum assembly) |
| Kernel | CPU and machine initialization: stack, GDT, mode switch, IDT, ISR and the console. | `kernel/` (Matum) |
| Console driver | VGA text-mode output: clear and write string. | `kernel/console` (Matum) |

Layers communicate only downward: the bootloader calls the kernel entry; the kernel calls the console. No layer reaches into a lower layer's private data.

## 2. Boot chain

1. The BIOS/emulator loads the first sector (MBR) of the image at `0x7C00`.
2. The MBR loads the Stage2 loader (LBA 1–4) and the PE64 kernel (LBA 5+) via LBA extended reads, then jumps to the loader at `0x7E00`.
3. The loader probes the E820 memory map, enables A20, builds a 4-level identity map of 0–16 MiB, enters long mode, maps the PE64 sections to image base `0x100000` and calls `kernel_main`.
4. The kernel takes over: it installs its own stack and IDT and initializes the console; the loader has already established the GDT and long mode.

The exact sector layout and addressing mode are fixed by ADR-0002 and stated in full there.

## 3. Kernel contract (INV-07)

| Concern | Contract |
| --- | --- |
| Entry | The kernel exposes one documented entry symbol `kernel_main`; the loader calls it via the Win64 ABI with the boot-info pointer in `RCX`. |
| Handoff state | Long mode, identity-mapped 0–16 MiB, `RSP = 0x200000`, code selector `0x18`, data selector `0x10`; boot-info at physical `0x5000` (`e820_count` at offset 0, `reserved` at offset 4, E820 entries from offset 8). |
| Panic | A fatal fault stops the machine and prints the ADR-0004 protocol over COM1: a `PANIC code=<vec> desc=<name>` line, the 15 GPRs, `vec`/`err`/`rip`/`cs`/`rflags`, and `cr2` for `#PF`; the source location is `RIP` for now (INV-06). |
| Console | The kernel owns the VGA text console; only the console driver writes video memory. |

## 4. Console driver

The console driver is the kernel's minimal interface and the first testable behavior (FR-04):

- `clear` resets the text framebuffer and cursor.
- `write` prints a NUL-terminated string, advancing the cursor and wrapping at the screen edge.
- Behavior that varies by data (for example, control characters) is table-driven (INV-03).

## 5. Build pipeline

```textboot/mbr.ttm     --tatum -f bin-->              mbr.bin    (LBA 0)
boot/loader.ttm  --tatum -f bin-->              loader.bin (LBA 1-4)
kernel/isr.ttm   --tatum -f win64-->            isr.obj
kernel/kernel.mtm --matumc x64-freestanding-->  kernel.obj
kernel.obj + isr.obj --tatum-link-->            kernel.exe (PE64, image base 0x100000, LBA 5+)
pack_image                                      --> atalanta.img (10 MiB flat)
```

The pipeline is driven by `tools/build_os.py`. Outputs are reproducible: the same sources produce a byte-identical `atalanta.img` (INV-08).

## 6. Module duties

| Module | One responsibility |
| --- | --- |
| Bootloader | Load and jump. It owns no kernel policy. |
| Kernel entry | Machine state that must exist before any kernel code runs. |
| IDT/ISR | Descriptor table and the minimal return-safe handler. |
| Console | Framebuffer ownership and text output. |

## 7. Host build (Windows-first)

The build entry point runs on Windows and produces the same image across repeated builds (INV-08). The Linux/macOS host targets are deferred until Matum's `x64-freestanding` target is ported to those hosts (NFR-04, ADR-0003). Platform-specific behavior is isolated in the build entry point, not in the kernel sources.

## 8. Decided by ADR-0002

- Boot image format and sector layout: flat 10 MiB image, MBR@LBA0, loader@LBA1–4, PE64@LBA5+.
- Initial mode: 64-bit long mode with a 4-level identity map of 0–16 MiB.
- Bootloader language: Tatum assembly (NASM syntax) for both the MBR and the Stage2 loader.

The full contract, including the handoff state and the Bochs verification harness, is in [`adr/0002-first-kernel-boot-contract.md`](adr/0002-first-kernel-boot-contract.md).
