---
title: Matum Coding Style
doc_id: CSTYLE
version: 0.4
status: Accepted
owner: funnyddq
last_reviewed: 2026-12-24
category: design
source_of_truth: true
---

# Matum Coding Style

> This file is the **single source of truth for Matum style and function design**. It supersedes the former C11 style. The mechanical formatter for Matum sources is a P2 deliverable.

## 1. Language level

- Kernel sources are Matum targeting the x86 backend chosen by the first kernel ADR (real mode, protected mode or long mode).
- Only the Matum standard library is allowed in product code; the kernel links no third-party runtime (INV-05).
- No compiler-specific escape hatches in `kernel/` and `boot/`; machine-specific code, when needed, is isolated in dedicated files.

## 2. Files and naming

| Element | Convention | Example |
| --- | --- | --- |
| File | lowercase with underscores | `console.mtm`, `gdt.mtm` |
| Function | `snake_case` with a module prefix for public API | `console_write` |
| Internal function | module-private, `snake_case` | `vga_put_char` |
| Type | `PascalCase` with a module prefix | `GdtEntry` |
| Enum constant | upper snake case with prefix | `PANIC_GPF` |
| Constant | upper snake case | `VGA_WIDTH` |

Naming for the **exported API/ABI boundary** — the `sys_` / `ke_` / `hal_` top-level prefixes, subsystem abbreviations, ownership verb pairs, error convention and ABI versioning — is specified in [`kernel-api-naming.md`](kernel-api-naming.md). That document extends this §2; where they differ, this file (the general Matum style authority) wins.

## 3. Layout

- 4 spaces, no tabs.
- 100-column limit.
- Braces attach to the preceding line; every `if`/`for`/`while` body uses braces.
- One declaration per line; initialize scalars at declaration when possible.
- Module-private functions and file-scope data are preferred to exported symbols.

## 4. Functions and interfaces

1. A function does one thing; if its description needs "and", split it.
2. Inputs are validated at the boundary; internal functions may trust documented preconditions.
3. Output buffers carry an explicit capacity; never write past it.
4. The kernel performs no host I/O and holds mutable global state only where the design says so.
5. Public functions are declared once; internal helpers stay module-private.
6. Ownership is stated in the doc comment: who allocates, who frees.

## 5. Formatting baseline

The mechanical formatter for Matum sources is introduced in P2. Until then, style is enforced by review.

## 6. Comments

- Comments explain why, not what; self-evident code needs none.
- Public API comments state purpose, parameters, return values and failure behavior.
- Comments are written in English.
- Do not leave commented-out code; delete it (history keeps it).

## 7. Memory and errors

- The kernel allocates only what the design declares; no hidden allocation.
- Every panic path stops with a source location and a stable code (INV-06).
- Error handling in the boot chain is explicit; no silent fall-through.

## 8. Warnings

- Compiler and assembler warnings are treated as defects; they are fixed, never suppressed.
- A new warning blocks the batch.

## 9. Verification

```sh
ctest --test-dir build -C Debug --output-on-failure
```

Managed files for formatting: tracked sources under `kernel/` and `boot/` once the P2 formatter exists; generated files are listed as exclusions and regenerated, never reformatted.

## 10. Review checklist

- [ ] Names follow §2; no abbreviations that need a glossary entry.
- [ ] No host I/O or external link added to the kernel.
- [ ] Buffer capacities checked; failure paths return the documented sentinel.
- [ ] New public symbols have doc comments.
- [ ] No new compiler or assembler warnings.
