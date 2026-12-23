---
title: "Kernel heap allocator (kmalloc/kfree)"
adr_id: ADR-0033
version: 0.1
status: Accepted
owner: funnyddq
last_reviewed: 2026-12-23
deciders: funnyddq
date: 2026-12-23
category: adr
source_of_truth: false
---

# ADR-0033 Kernel heap allocator (kmalloc/kfree)

## 1. Context

The kernel has no general-purpose dynamic memory. Every buffer is a fixed-size static array: the task table holds 8 slots (ADR-0026), the shell variable table holds 16 entries, the command line is a 120-byte buffer, and directory/file paths use fixed inline arrays. The physical memory manager (`pmm_alloc_page`/`pmm_free_page`) hands out whole 4 KiB frames and the virtual memory manager (`vmm_map_page`) can map arbitrary physical frames, but nothing allocates or frees variable-sized blocks smaller than a page at runtime.

The kernel capability gap analysis ranked a heap allocator as the highest-priority missing feature, because several planned increments (file-descriptor tables, per-task state, path-name buffers, and the process/address-space foundation that ADR-0032 lists as its step 1) all need variable-sized storage. This decision records the allocator design so implementation and later increments can be reviewed against it.

## 2. Decision

Add a kernel heap with three entry points in `kernel/kernel.mtm`: `heap_init()`, `kmalloc(size) -> ptr` and `kfree(ptr)`, exercised by a deterministic `heap` self-test shell command (the same shape as the existing PMM/VMM self-tests).

1. **Algorithm.** A first-fit free-list allocator with immediate coalescing of adjacent free blocks and 16-byte alignment. First-fit scans the free list in ascending address order, so the lowest sufficient block is used (deterministic, INV-04).
2. **Bookkeeping.** Intrusive boundary tags. Each block carries a 16-byte header (`size` with the low bit as the used/free flag, a `magic` guard word `0x48454150`, and the `next` free-list link) and an 8-byte footer that mirrors the size, so forward and backward coalescing are both O(1). The footer makes finding the previous physical block a single subtract.
3. **Arena growth.** The heap is a reserved kernel-heap region grown on demand in 4 KiB frames from the PMM, mapped with the existing `vmm_map_page`. The region base and grow policy are fixed by the task card.
4. **Failure behavior.** `kmalloc` returns null when the PMM is exhausted (out-of-memory is a return value, not a panic) so callers decide. `kfree(NULL)` is a no-op; `kfree` of a pointer whose magic does not match, or a double free, trips a guard panic with a stable code (INV-06, ADR-0009).
5. **Concurrency.** No locking in this increment. The kernel is single-core and allocator calls are not made from interrupt context; synchronization is deferred to the blocking/synchronization-primitive increment and recorded as a known limit.

## 3. Consequences

Positive:

- Unblocks the increments that need variable-sized storage (file-descriptor tables, per-task state, path buffers, and ultimately the process/address-space foundation).
- Gives a single, tested, deterministic allocation path instead of ad-hoc fixed buffers.

Negative and accepted trade-offs:

- Introduces two new failure modes - heap fragmentation and out-of-memory - so every future allocation site must handle a null return.
- The kernel image changes (new code plus the `heap` command string), so the golden hashes in `tools/golden-images.sha256` must be regenerated in the implementation batch (INV-08).

Obligations:

- `heap_init()` must run after the PMM and VMM are initialized, before any `kmalloc` caller.
- The `heap` self-test must be deterministic and drive allocation, free, coalescing, alignment, out-of-memory and the double-free guard, so the boot smoke test can assert a fixed transcript.

## 4. Alternatives considered

| Alternative | Why it was rejected |
| --- | --- |
| Bump/linear allocator | Cannot free individual blocks, so it cannot back a general-purpose heap; only suitable for a throwaway arena. |
| Buddy allocator | Efficient for power-of-two sizes but larger and more code; internal fragmentation for arbitrary sizes. Revisit only if allocation patterns justify it. |
| Slab allocator | Best for many fixed-size objects; premature here because no per-type caches exist yet. Revisit when such caches emerge. |
| Keep static buffers only | Already constraining (8-slot task table, 16-entry variable table, 120-byte command line) and cannot scale to fd tables or per-task state. |

## 5. Review triggers

- Revisit when a synchronization/blocking primitive lands: the allocator must then become reentrant/locked before any caller can allocate from interrupt or multi-task context.
- Revisit if the self-test or an allocation telemetry probe measures fragmentation above a documented threshold.
- Revisit if fixed-size object caches appear (then evaluate a slab layer above the free list).
