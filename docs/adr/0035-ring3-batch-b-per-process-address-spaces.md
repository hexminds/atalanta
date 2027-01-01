---
title: "Ring 3 — per-process address spaces: per-task page tables, CR3 switching and TSS.RSP0 update"
adr_id: ADR-0035
version: 0.2
status: Accepted
owner: funnyddq
last_reviewed: 2027-01-01
deciders: funnyddq
date: 2026-12-24
category: adr
source_of_truth: false
---

# ADR-0035 Ring 3 — per-process address spaces

## 1. Context

ADR-0034 (Batch A) established the kernel's first privilege boundary: a TSS whose `RSP0` points at a per-task kernel stack, a kernel-owned GDT with ring-3 code/data segments, a DPL-3 `int 0x80` system-call gate, and a built-in ring-3 `hello` task. But every task still runs in **one shared address space**: the loader's fixed page tables (`PML4@0x90000`, `PDPT@0x91000`, `PD@0x92000`, 8×2 MiB identity pages) are the only page tables that exist, and `vmm_map_page`/`vmm_unmap_page`/`vmm_lookup_pte` hardcode those three base addresses.

Two consequences make this insufficient as an isolation boundary:

1. **The temporary `U/S` marking exposes the kernel.** `vmm_mark_user_2m` sets bit 2 on `PML4[0]`, `PDPT[0]` and the `PD` entry of the whole 2 MiB page containing the user code (the kernel image at 1 MiB) and the user stack. The ring-3 `hello` task therefore can read — and, with write still set, write — the entire kernel image and the low memory around it. ADR-0034 records this explicitly as "not a security boundary" and as a review trigger for Batch B.
2. **`TSS.RSP0` is set once, at spawn.** `cmd_spawn` writes `RSP0` only when the single ring-3 task is created; `timer_irq_handler` never updates it. As soon as more than one ring-3 task exists, the second one's `int 0x80` lands on the first one's kernel stack.

ADR-0032's North Star fixes this ordering: its step 1 is "process + per-process address space", the prerequisite for the runtime loader (Batch C), the object metadata layer, and the capability sandbox. A privilege boundary without address-space isolation is incoherent — an isolated-but-ring-0 task can still reach every page. This decision records the **second increment** (Batch B): per-process page tables and the scheduler-side `CR3`/`RSP0` switch. The runtime loader (Batch C) and everything after it remain out of scope.

## 2. Decision

1. **Shared kernel mapping, private user mapping.** Keep the loader's boot page table (`CR3 = 0x90000`) as the single *kernel* page table used by every kernel task (task 0/shell, `worker`, `busy`). Its `PML4[0]` (`0x91003`) already covers the identity map (0..16 MiB) *and* the heap arena (`0x20000000`+, attached under `PDPT[0]`/`PD[256]` by `vmm_map_page`), all supervisor-only. Every ring-3 task gets a fresh 4 KiB `PML4` from `pmm_alloc_page` whose `PML4[0]` is set to the **same value** `0x91003` (pointing at the shared `PDPT@0x91000`). Because the lower-level kernel tables are shared *by reference*, the kernel mapping is byte-identical across all tasks and future heap growth via `vmm_map_page` is automatically visible in every table — no per-task replication and no desync.

2. **Per-task user subtree.** Each ring-3 task's `PML4[1]` points to a fresh 4 KiB `PDPT` (with `U/S` set), whose `PDPT[0]` points to a fresh 4 KiB `PD` (with `U/S` set), whose `PDE`s map the task's user code and user stack as **4 KiB pages** with `U/S` set. The whole user subtree is private to the task, so the `U/S` bit at every level (`PML4[1]`, `PDPT[0]`, `PDE`, `PTE`) is confined to that task's own tables. Kernel tasks never get a `PML4[1]`.

3. **User virtual layout.** User code lives at a fixed virtual address under `PML4[1]` (e.g. `0x8000000000`) and the user stack at the following 4 KiB (e.g. `0x8000001000`). The ring-3 demo program becomes a small built-in machine-code blob (the `putstr`/`exit` `int 0x80` sequence with its message embedded) that `cmd_spawn` copies into the user-code frame. This is a compiled-in demo, **not** a runtime loader — loading a real image is Batch C.

4. **VMM generalization.** `vmm_map_page`/`vmm_unmap_page`/`vmm_lookup_pte` gain a `root` (CR3) parameter and stop hardcoding `0x90000`; add `vmm_new_table()` (allocate and zero a per-task `PML4`/`PDPT`/`PD`, wire `PML4[0] = 0x91003` and `PML4[1]` to the private subtree) and `vmm_free_table()` (release the three frames). Remove `vmm_mark_user_2m` and clear the `U/S` bits it set on `PML4[0]`, `PDPT[0]` and the affected `PD` entries so the shared kernel tables are supervisor-only again.

5. **CR3 + TSS.RSP0 switching.** Add `g_task_cr3[8]` (each slot's `PML4` physical base; kernel tasks store `0x90000`). In `timer_irq_handler`, after the round-robin cursor advances, load `CR3 = g_task_cr3[next]` via a new `load_cr3` assembly helper (mirroring `lgdt_load`/`ltr_load` in `isr.ttm`) and, when the next task is ring-3 (`g_task_ustack[next] != 0`), write `TSS.RSP0 = g_task_stack[next] + 4096`. `syscall_dispatch`'s `exit` path (which switches to task 0) loads `CR3 = 0x90000`. The kernel is always mapped at the same virtual addresses in every table, so the switch is safe at any point in the handler.

6. **Non-goals (this increment).** No runtime loader, `fork` or `exec` (Batch C). No `BLOCKED` state or blocking synchronization. No `syscall`/`sysret` fast path. No demand paging, copy-on-write, kernel ASLR, PCID, or a high-half kernel. Only ring-3 tasks get private tables; kernel tasks keep the shared boot table.

## 3. Consequences

Positive:

- The kernel gains real address-space isolation: a ring-3 task's table marks only its own code and stack `U/S`, so a ring-3 read or write of a kernel address faults instead of succeeding.
- The foundation ADR-0032 step 1 requires (process + per-process address space) is now in place, unblocking Batch C and everything after it.
- Sharing the kernel mapping by reference (`PML4[0]` → shared `PDPT`/`PD`) means there is exactly one copy of the kernel page tables, so no replication logic and no risk of the kernel mapping drifting out of sync as the heap grows.

Negative and accepted trade-offs:

- Each ring-3 task costs three page-table frames plus its code/stack frames; bounded by the 8-slot table.
- The ring-3 program is a raw machine-code blob, which is brittle and untyped; it is explicitly temporary until the Batch C runtime loader replaces it.
- `timer_irq_handler` now performs a `mov cr3` (a full TLB flush on CR3 write, absent PCID) plus a conditional `RSP0` write on every context switch; negligible at 100 Hz and accepted for a first boundary.
- The kernel image changes (new VMM primitives, the blob, the scheduler), so the floppy golden hash moves (INV-08); the root image hash is unchanged.

Obligations created by this decision:

- Add FR-30 in `../requirements.md` and its acceptance row in `../traceability.md`; update `../high-level-design.md` (new §31), `../testing.md`, `../getting-started.md`, `../glossary.md`, `../plan/roadmap.md`, `../development-status.md` and `../../tracking/development-log.md`; regenerate `../context-map.md`.
- Register this ADR in `README.md`; regenerate `tools/golden-images.sha256` (floppy only).

## 4. Alternatives considered

| Alternative | Why it was rejected |
| --- | --- |
| Replicate the full kernel page table into each task's private table (copy `PML4`/`PDPT`/`PD`/`PT` contents) | Every later `vmm_map_page` (e.g. heap growth) must then be replayed into all 8 tables; that is a permanent desync bug class for zero benefit when the kernel mapping is identical by construction. |
| High-half kernel (map the kernel at `PML4[511]`, user space at `PML4[0..N]`) | Requires relocating the kernel to high addresses and redefining the boot handoff (INV-07); too large a change for one increment and unnecessary while the kernel is identity-mapped. |
| Keep the shared 2 MiB `U/S` marking and defer isolation | Leaves the kernel image writable by ring 3, contradicts ADR-0034 §5, and blocks ADR-0032 step 1 — the whole point of this batch. |
| Use 2 MiB user pages in the per-task table instead of 4 KiB pages | A 2 MiB user page maps adjacent physical frames alongside the user code/stack, re-introducing the same over-broad exposure Batch A had; ADR-0034's alternative table already committed to the 4 KiB path. |

## 5. Review triggers

- Revisit when the runtime loader lands (Batch C): the compiled-in machine-code blob is replaced by loading a real image into the per-task table.
- Revisit when a second ring-3 task, `fork` or `exec` requires page-table sharing or copy-on-write.
- Revisit when TLB pressure from the `mov cr3` on every switch justifies PCID/ASID or a high-half kernel.
- Revisit if the kernel mapping ever moves (e.g. to a high-half layout): the "share `PML4[0]` by reference" assumption must be re-checked against the new layout.