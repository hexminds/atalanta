---
title: "Ring 3 Batch C — Windows-style process/thread model, KEX static loader and the syscall/sysret fast path"
adr_id: ADR-0036
version: 0.3
status: Accepted
owner: funnyddq
last_reviewed: 2027-01-01
deciders: funnyddq
date: 2026-12-24
category: adr
source_of_truth: false
---

# ADR-0036 Ring 3 Batch C — Windows-style process/thread model, KEX static loader and the syscall/sysret fast path

## 1. Context

ADR-0034 (Batch A) built the first ring-3 privilege boundary (TSS, user GDT segments, a DPL-3 `int 0x80` gate, the `hello` demo task); ADR-0035 (Batch B) gave each ring-3 task its own page tables with `CR3`/`TSS.RSP0` switching. The ring-3 program is still a hand-assembled machine-code blob compiled into the kernel image, and there is no runtime loader, no process/thread model, and no `syscall`/`sysret` fast path.

The Batch C scope recorded in ADR-0035 §2.6/§5 is "a runtime loader, `fork`/`exec` and the `syscall`/`sysret` fast path" — that is, the Linux/POSIX process model. This decision replaces the `fork`/`exec` half of that scope with the Windows NT process/thread model, fixes the user-executable format as KEX v2, and keeps Matum as the only userland source language. It records the increment that unblocks ADR-0032 step 2 (runtime executable loader), whose later steps (object metadata, capability, sandbox) depend on a real process object to attach to.

## 2. Decision

### 2.1 Process/thread model (Windows NT style, not `fork`/`exec`)

Adopt `CreateProcess` / `CreateThread` semantics. **There is no `fork` and therefore no copy-on-write and no physical-frame reference counting.**

- A **process** owns the address space (`CR3` + page tables from ADR-0035), the loaded code image, the working directory, and — in a later batch — a per-process handle/capability table (the ADR-0032 step 4 mount point). Processes never share their user page tables.
- A **thread** owns an execution context: saved GPRs, a kernel stack, a user stack, and a TLS/TCB block (deferred, see 2.7). Threads of one process share the process `CR3`.
- The scheduler round-robins **threads** (as ADR-0026 does today); `CR3` is loaded only when the next thread belongs to a different process, and `TSS.RSP0` is written per thread.

The flat 8-slot task table (`g_task_*` in `kernel/kernel.mtm`) is split into a process table and a thread table, each with its own fixed bound and its own stable "table full" failure.

### 2.2 Executable format: KEX v2, static subset first

Adopt KEX v2 as the user-executable format, fully specified in [`../kex-executable-format.md`](../kex-executable-format.md). KEX is a three-layer layout — a fixed-size `KexHeader`, a segment table (`KexSegment`, one entry per loadable region), and an extensible directory table (`KexDirEntry`, 24 bytes each) — that maps load regions directly onto the VMM's page model and defers optional features (signature, capability, debug) to skippable directory entries.

Batch C implements only the **load view of a static executable**:

- `KEX_TYPE_EXEC` with `KEX_FLAG_STATIC`.
- `KEX_SEG_LOAD` segments (with `file_size <= mem_size`, the tail zero-filled as BSS) and `KEX_SEG_STACK` as the initial-stack hint.
- Header validation: `magic`, `major_ver`, `arch == X86_64`, `header_crc32`, and bounds checks that `seg_table_off + seg_count * seg_entry_size` (and the directory table) stay within the file and never touch the kernel half.
- Directory-table scan for the compatibility mechanism only: unknown entry types are skipped unless `KEX_DIR_FLAG_REQUIRED` is set, in which case load is refused.

Everything else is out of scope for this batch (see 2.7).

### 2.3 Matum is the only userland source language (`KEX_ABI_CUSTOM`)

User programs are written in Matum, encoded as `KEX_ABI_CUSTOM`. The KEX spec's GCC/Clang/LLD + ELF toolchain section does not apply to this project: **Tatum gains a KEX backend** (`tatum-link --target=kex`) that emits the KEX header, segment table and raw code/data, and computes `header_crc32`. `KEX_ABI_SYSV` stays in the enum but is unused here. (The Kex v2 `KexHeader` has no `abi` field, so where `KEX_ABI_CUSTOM` is recorded is an open item in the KEX format doc §8, resolved before the Tatum backend lands.)

### 2.4 Position-independent Matum code (no loader relocation in this batch)

Matum emits **pure RIP-relative PIC** (all references into the image use `rip`-relative addressing, like the current ring-3 blob's `lea rdi,[rip+disp]`), so the loader performs **no relocation** in Batch C. An image that carries a `KEX_DIR_RELOC` directory marked `REQUIRED` is refused. `KEX_FLAG_PIE` is not set for this batch; processes load at a fixed `preferred_base`, which is safe because each process has its own address space.

### 2.5 W^X and NX are prerequisites

To enforce KEX's W^X and `NO_EXEC_STACK` policy, this batch includes two required changes:

1. Enable `EFER.NXE` (bit 11) in `boot/loader.ttm`, which today only enables `EFER.LME` (bit 8).
2. Extend `vmm_map_page`'s `flags` handling to accept the NX bit (PTE bit 63).

User mappings become: code `U/S + R` (executable, not writable), data and stack `U/S + R/W + NX` (not executable). The loader rejects any `KEX_SEG_LOAD` segment carrying both `W` and `X`.

### 2.6 Runtime stub (`crt0`) and the kernel/user ABI contract

Every KEX links a small Matum + assembly runtime stub (`_start`) that the kernel enters via `entry_vaddr`. The stub (a) reads the initial user stack, (b) sets up TLS/TCB when that lands, (c) calls the user `main`, and (d) calls `exit` when `main` returns. The kernel and the stub agree on two contracts, fixed in this decision:

1. **Initial user stack layout** — the kernel pushes `argc`, the `argv`/`envp` pointer arrays and the auxiliary vector (KEX §4.4: `base_addr`, `entry_vaddr`, `page_size`, `tls_template`, `AT_RANDOM`) in a defined order before entering the stub.
2. **Syscall ABI** — the register convention for the syscall number, arguments and return value, aligned with Matum's calling convention, exposed to user code through thin wrappers (`sys_putstr`, `sys_exit`, …).

### 2.7 `syscall`/`sysret` fast path

Replace the `int 0x80` path with `syscall`/`sysret`: configure `IA32_LSTAR`, `IA32_STAR`, `IA32_SFMASK` and enable `EFER.SCE`. The kernel side saves/restores the user registers itself (no `iretq` frame). The existing `syscall_dispatch` surface (`putstr`/`exit`) is reused; whether to keep the `int 0x80` gate during the transition is decided at implementation.

### 2.8 Non-goals (this increment)

No dynamic linking or shared libraries (no `KEX_TYPE_DYN`/`KEX_TYPE_REL`, `DYNSYM`/`STRTAB`/`RELOC`). No TLS segment / TCB allocation. No `SIGNATURE` or `CAPABILITY` directories (ADR-0032 steps 4/5). No ASLR/PIE. No per-process handle table. No `BLOCKED` state or blocking synchronization.

## 3. Consequences

Positive:

- No `fork` means no copy-on-write and no frame reference counting — the two hardest parts of the POSIX model disappear.
- The process/thread split maps cleanly onto the per-task `CR3` work already done in ADR-0035: `CR3` is per process, `RSP0` is per thread.
- KEX's directory table gives ADR-0032 steps 4/5 a concrete encoding slot (`SIGNATURE`/`CAPABILITY`), and its W^X/segment model matches the VMM's page flags.
- Pure RIP-relative PIC removes load-time relocation entirely from this batch.

Negative and accepted trade-offs:

- A process image is always loaded fresh; deriving a process from another process's memory (`fork`'s cheap-child property) is impossible.
- The batch now spans Tatum (KEX backend) and Matum (PIC), not just the kernel — a larger, toolchain-coupled surface than a kernel-only increment.
- Two fixed tables (process + thread) with explicit teardown rules replace one flat task table.

Obligations created by this decision:

- Acceptance updates only [`README.md`](README.md) (the ADR index); the obligations below are discharged at implementation.
- At implementation, supersede the `fork`/`exec` wording in ADR-0035 §2.6/§5 (and ADR-0034 if present); add a new roadmap phase; update [`../requirements.md`](../requirements.md) and [`../traceability.md`](../traceability.md) with a new FR; update [`../high-level-design.md`](../high-level-design.md), [`../testing.md`](../testing.md), [`../getting-started.md`](../getting-started.md), [`../glossary.md`](../glossary.md) (add `process`/`thread`), [`../plan/roadmap.md`](../plan/roadmap.md), [`../development-status.md`](../development-status.md) and [`../../tracking/development-log.md`](../../tracking/development-log.md).
- Land the KEX v2 format as a controlled document, regenerate the golden image (INV-08) and the generated indexes.

## 4. Alternatives considered

| Alternative | Why it was rejected |
| --- | --- |
| Keep `fork`/`exec` (Linux/POSIX) | Requires copy-on-write and physical-frame reference counting; the object model it implies is a poorer fit for ADR-0032's per-process capability table than an explicit process/thread split. |
| Reuse PE64 as the user-executable format | The boot image (PE64) and the user-executable are different domains; PE64 has no directory-table slot for the signature/capability metadata ADR-0032 needs, whereas KEX was designed for it. |
| Use ELF via GCC/Clang + LLD | Introduces an external toolchain and the SysV ABI into a Matum/Tatum-only project. |
| Keep `int 0x80` only (no `syscall`/`sysret`) | Slower, and the fast path is already part of the recorded Batch C scope. |
| Keep the flat 8-slot task table (no process/thread split) | Cannot express "N threads share one address space" without a process object, which blocks ADR-0032. |

## 5. Review triggers

- Revisit when dynamic linking or shared libraries are wanted: requires a Matum "shared object" concept plus `KEX_TYPE_DYN` and `DYNSYM`/`RELOC`.
- Revisit when TLS lands: `KEX_SEG_TLS` + per-`CreateThread` TCB allocation.
- Revisit when ASLR/PIE is wanted: needs an entropy source; if Matum PIC ever carries absolute references, `KEX_RELOC_RELATIVE` becomes mandatory.
- Revisit when ADR-0032 steps 4/5 land: `SIGNATURE`/`CAPABILITY` provide the in-file encoding but not the filesystem-level `object_kind` that the "zero-guess loader" also requires.
- Revisit the ADR-0035 "share `PML4[0]` by reference" assumption if the kernel mapping ever moves.
