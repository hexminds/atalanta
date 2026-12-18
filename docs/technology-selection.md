---
title: Technology Selection
doc_id: TECH
version: 0.4
status: Accepted
owner: funnyddq
last_reviewed: 2026-12-18
category: design
source_of_truth: true
---

# Technology Selection

> This file is the **single source of truth for language, toolchain and deferred choices**. A decision made here binds until an `Accepted` ADR changes it.

## 1. Decisions

| Concern | Choice | Reason |
| --- | --- | --- |
| Kernel language | Matum | Self-hosting systems language; targets x86 real-mode and CRT-free x86-64; has inline assembly and OS primitives. |
| Assembler / linker | Tatum | x86 assembler and linker producing flat `bin`, MBR and loadable images; no external toolchain needed. |
| Tatum assembly frontend | `lang` | The only Tatum frontend this project uses. Every `tatum` invocation passes `--frontend=lang`; the `preproc` and `asm` frontends are not used. |
| Host build driver | `matumc` + `tatum` / `tatum-link`, driven by `tools/build_os.py` | Single cross-platform entry point; deterministic output. |
| Host scripting | Python 3 standard library only | Documentation gates and generators stay dependency-free (INV-05). |
| Documentation site generator | VitePress (Node.js) | Optional derived view of `docs/`; build-isolated from the kernel build and the Python gates (ADR-0005). |
| Emulator (test only) | Bochs | Boot the image and assert a known post-boot state over `0xE9` and COM1 (ADR-0002); a test-time external tool, not a runtime dependency. |
| Test runner (host) | CTest until the kernel build owns its own runner | The document gates are already registered as CTest cases; the kernel boot smoke test is registered beside them. |

## 2. Explicitly not used

| Choice | Reason |
| --- | --- |
| C11 / CMake as the kernel build | Removed; the former C11 CLI scaffold was superseded by Matum + Tatum and has been deleted (ADR-0002). |
| A hosted libc in the kernel | The kernel links nothing external (INV-05). |
| A dynamic or interpreted runtime | The kernel is a static, self-contained image. |

## 3. Deferred items

| Item | Reason to defer |
| --- | --- |
| Sanitizer and fuzz targets | Meaningful once the kernel has a non-trivial input or memory surface. |
| A boot-time debugger protocol | Useful after interrupts and the console exist; a Tatum-side debugger already exists and may be reused. |

A deferred item is introduced only with an `Accepted` ADR; it never appears in code first.
