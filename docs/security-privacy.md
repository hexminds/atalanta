---
title: Security and Privacy
doc_id: SECURITY
version: 0.6
status: Accepted
owner: funnyddq
last_reviewed: 2026-12-27
category: quality
source_of_truth: true
---

# Security and Privacy

> This file is the **single source of truth for the trust boundary, the threat model and known security gaps**. It is not a substitute for [`SECURITY.md`](../SECURITY.md), which defines how to report a vulnerability.

## 1. Trust boundary

| Element | Trusted? | Notes |
| --- | --- | --- |
| Boot image content | **No** | Produced deterministically from reviewed source; nothing patched by hand. |
| Bootloader | Partially | First-stage code that runs before the kernel's own checks; kept minimal and contract-tested. |
| Kernel memory regions | **No** | Bootloader and console code must not read or write outside declared regions. |
| User processes | No | Ring-3 processes have private user mappings and reach the kernel through the syscall entry. |

The ring-3 boundary separates user mappings from supervisor memory. Syscall arguments and executable images are untrusted. The COM1 debugger remains a trusted developer channel.

## 2. Threat model

| ID | Threat | Mitigation | Residual risk |
| --- | --- | --- | --- |
| T-01 | Bootloader or console reads/writes out of bounds | Declared regions, contract tests, boot smoke test | A descriptor bug still corrupts memory before the panic path runs. |
| T-02 | A fault loops silently instead of stopping | A triple fault or invalid descriptor panics with a source location and stable code (INV-06). | An early fault before the console is up has no visible panic yet. |
| T-03 | A nondeterministic build hides a tampered image | Byte-identical build across repeated builds (INV-08, ADR-0003). | The check runs only when the deterministic-build test is invoked. |
| T-04 | Cross-platform divergence changes the image | Windows host CI builds and compares the image across two passes (INV-08); cross-host byte-identity is not pursued (ADR-0031 `Rejected`, Matum ADR-0040 → Linux ELF64/SysV). | Per-platform determinism is verified only on Windows; Linux/macOS images are expected to differ and are out of scope for byte comparison. |
| T-05 | An unvalidated handoff corrupts control flow | The bootloader→kernel handoff is a public, tested contract (INV-07). | The contract is fixed only after the first kernel ADR. |
| T-06 | A user pointer crosses into an unmapped or supervisor-only page | `putstr` checks each paging level and copies at most 4096 bytes before output (ADR-0037). | Mapping changes during a syscall would require a revised synchronization design. |

## 3. Resource limits

| Resource | Limit | Enforced by |
| --- | --- | --- |
| Boot chain | Finite stages with explicit termination | Design; boot smoke test |
| Console output | Bounded by the framebuffer size; wraps at the edge | Console contract tests |

## 4. Filesystem and privacy

The kernel accesses the guest FAT32 disk through its ATA driver and provides shell filesystem commands. It has no network access or telemetry. Console output is available through VGA and COM1.

## 5. Known gaps

- Syscall validation relies on a single core and interrupts being masked during entry and copying. Concurrent mapping changes or nested syscall entry require a new synchronization design.
- The COM1 debugger monitor (ADR-0011) is an interactive developer channel with no authentication or authorization: it can read and write any identity-mapped address and control execution, so it is trusted input only and is not a security boundary. It never runs unless entered via `dbg`, `#BP` or `#DB`, and it does not weaken the panic protocol (INV-06).
