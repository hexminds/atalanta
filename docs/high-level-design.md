---
title: High-Level Design
doc_id: DESIGN
version: 0.2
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

1. The BIOS/emulator loads the first sector (MBR or equivalent) of the image.
2. The bootloader relocates the kernel and jumps to the kernel entry point.
3. The kernel takes over: it sets its own stack, installs the GDT, switches to protected/long mode, installs the IDT and initializes the console.

The exact sector layout and addressing mode are decided by the first kernel ADR and recorded here when they exist; this document holds the contract, not the provisional arithmetic.

## 3. Kernel contract (INV-07)

| Concern | Contract |
| --- | --- |
| Entry | The kernel exposes one documented entry symbol; the bootloader calls it with the handoff state described below. |
| Handoff state | Registers and segments passed from the bootloader are documented and never relied on implicitly. |
| Panic | A fatal fault stops the machine and prints a panic with a source location and a stable code (INV-06). |
| Console | The kernel owns the VGA text console; only the console driver writes video memory. |

## 4. Console driver

The console driver is the kernel's minimal interface and the first testable behavior (FR-04):

- `clear` resets the text framebuffer and cursor.
- `write` prints a NUL-terminated string, advancing the cursor and wrapping at the screen edge.
- Behavior that varies by data (for example, control characters) is table-driven (INV-03).

## 5. Build pipeline

```text
kernel/*.mtm  --matumc-->  *.asm  --tatum-->  *.o  --tatum-link-->  atalanta.img
boot/*.(mtm|asm)  --tatum/tatum-link-->  boot block
```

The pipeline is driven by one build entry point under `tools/` (or a root script). Outputs are reproducible: the same sources produce a byte-identical `atalanta.img` (INV-08).

## 6. Module duties

| Module | One responsibility |
| --- | --- |
| Bootloader | Load and jump. It owns no kernel policy. |
| Kernel entry | Machine state that must exist before any kernel code runs. |
| IDT/ISR | Descriptor table and the minimal return-safe handler. |
| Console | Framebuffer ownership and text output. |

## 7. Cross-platform build

The host toolchain runs on Windows, Linux and macOS and produces the same image. Platform-specific behavior is isolated in the build entry point, not in the kernel sources.

## 8. Not yet decided (to be fixed by ADR)

- Boot image format and sector layout.
- Protected mode vs. long mode for the initial kernel.
- Whether the bootloader is written in Matum, Tatum assembly, or both.

These are deliberate gaps; deciding them is the first kernel ADR and is a P2 exit criterion in [`plan/roadmap.md`](plan/roadmap.md).
