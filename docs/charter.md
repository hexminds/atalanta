---
title: Project Charter
doc_id: CHARTER
version: 0.6
status: Accepted
owner: funnyddq
last_reviewed: 2027-01-01
category: overview
source_of_truth: true
---

# Project Charter

> This file is the **single source of truth for scope and invariants**. Division of labour with [`AGENTS.md`](../AGENTS.md): the charter says "what to do, what not to do and what must never break"; `AGENTS.md` says "how to do it and how to verify it". If they conflict, the charter wins and the conflict is recorded as a deviation in the handoff record.

## 1. Vision

To build a small, honest x86 operating-system kernel written in **Matum** and assembled and linked by **Tatum**: a bootable disk image produced deterministically from source, a boot chain and a kernel contract that are documented and tested, and a development process in which every decision has a written reason.

The kernel starts minimal — a real-mode bootloader that locates and jumps to a Matum kernel, which initializes the CPU and writes to a VGA text console — and grows one capability at a time, each with requirement, design, code, test, gate and handoff in the same batch.

## 2. What we do

| Capability | Current status | Authoritative doc |
| --- | --- | --- |
| Build a bootable disk image from Matum sources with the Tatum toolchain, Windows host (macOS arm64 approved in future scope pending slice implementation and native verification, ADR-0046; Linux/macOS deferred, ADR-0003) | Implemented (Windows) | [`operations.md`](operations.md) §2 |
| Real-mode bootloader that locates and transfers control to the kernel | Implemented | [`high-level-design.md`](high-level-design.md) §2 |
| Kernel initialization: stack, GDT, protected/long mode, IDT and a minimal ISR | Implemented | [`high-level-design.md`](high-level-design.md) §3 |
| VGA text console as the kernel's minimal interface | Implemented | [`high-level-design.md`](high-level-design.md) §4 |
| Deterministic byte-identical image and an emulator boot smoke test | Implemented | [`testing.md`](testing.md) |
| Documentation framework gates (frontmatter, IDs, index, versions, budgets) | Implemented | [`testing.md`](testing.md) §2 |
| Task cards, handoff records and a bug ledger under `.ai/` | Implemented | [`.ai/README.md`](../.ai/README.md) |

## 3. What we do not do (Non-goals)

The following directions are **explicitly out of scope**; changing them requires L3 authorization plus an `Accepted` ADR:

1. **No user-space process model or system calls** in the initial kernel.
2. **No POSIX / libc compatibility layer.**
3. **No network stack, no graphical interface, no accounts, no telemetry.**
4. **No third-party runtime dependency**: the kernel links nothing external; the host build depends only on Matum, Tatum and the Python 3 standard library. The documentation site is an optional derived view and is exempt from this rule (ADR-0005). See INV-05.
5. **No compatibility shims for external tools.** Another tool's behavior never becomes this project's standard.

## 4. Principles

1. Correctness takes priority over implementation convenience.
2. Simplicity takes priority over unnecessary abstraction.
3. Explicit behavior takes priority over implicit behavior.
4. The same concept behaves the same way everywhere it appears.
5. Platform differences are explicitly isolated.
6. Nothing is claimed complete without verification.

## 5. Invariants

Invariants are properties that **no change may break**. Violating one is treated as an L3 change and requires an ADR explaining why the exception is worthwhile.

| ID | Invariant | Guaranteed by |
| --- | --- | --- |
| INV-01 | Specification, implementation and tests describe the same behavior consistently | Unit tests + document sync + traceability |
| INV-02 | Generated artifacts are never hand-edited, only regenerated | `--check` scripts in [`index.md`](index.md) §1.5 |
| INV-03 | Behavior that belongs to data is table-driven, not hardcoded | Design review + unit tests |
| INV-04 | Ordering that carries semantics is documented and tested | Specification + Golden cases |
| INV-05 | The kernel links no third-party runtime; the host build depends only on Matum + Tatum and gate/build scripts only on the Python 3 standard library; the documentation site (an optional derived view of `docs/`) may use VitePress on Node.js, isolated from the kernel build | Dependency review in [`technology-selection.md`](technology-selection.md) |
| INV-06 | Every kernel panic carries a source location and a stable panic code | Panic contract tests |
| INV-07 | The bootloader→kernel handoff (register / ABI contract) is a public contract | Boot smoke tests + [`high-level-design.md`](high-level-design.md) §3 |
| INV-08 | The same sources produce a byte-identical image across repeated builds | Deterministic-build check (`--out` + sha256) + CI byte-compare (ADR-0003) |

## 6. Success metrics

| Metric | Current baseline | How judged |
| --- | --- | --- |
| Bootable image boots to the console | Not started | Emulator boot smoke test |
| Deterministic build | zero diff | Byte-compare the image across repeated builds (Windows host) |
| Document gates | recorded in [`development-status.md`](development-status.md) | Gate scripts |
| Build warnings | 0 | Build log inspection |
| Unimplemented requirements | tracked, none hidden | [`traceability.md`](traceability.md) |

Runtime numbers are maintained only in [`development-status.md`](development-status.md).

## 7. Security and privacy boundary

The kernel has no user/privilege boundary yet, no filesystem and no network. Three boundaries:

1. **No out-of-bounds:** bootloader and console code must not read or write outside their declared regions.
2. **No runaway:** the boot chain and the console loop have explicit termination; a triple fault or an invalid descriptor must panic, not loop silently.
3. **Boot integrity:** the image is produced deterministically from reviewed source; nothing is patched in by hand.

Honest conclusion on the current posture: no boot image exists yet, so there is no runtime attack surface; the posture is a design-time guarantee to be verified by the first boot smoke test. The full threat model is in [`security-privacy.md`](security-privacy.md).

## 8. Relationship to other documents

- Scope changes edit §2/§3 and adjust [`plan/roadmap.md`](plan/roadmap.md).
- Invariant changes need an `Accepted` ADR first, then an edit of §5.
- Concrete rules and verification commands are in [`AGENTS.md`](../AGENTS.md).
- Terminology is in [`glossary.md`](glossary.md).
