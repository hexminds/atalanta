---
title: Kernel Exported API Naming Convention
doc_id: API-NAMING
version: 0.1
status: Draft
owner: funnyddq
last_reviewed: 2026-12-24
category: design
source_of_truth: false
---

# Kernel Exported API Naming Convention

> **Status note.** This document is a `Draft` controlled document. It extends [`c-coding-style.md`](c-coding-style.md) §2 for the kernel's **exported API/ABI boundary only**; where the two differ, `c-coding-style.md` (the general Matum style authority) wins. It fixes one naming system for the exported surface — `sys_` (Ring 3 → Ring 0), `ke_` (kernel → driver/module) and `hal_` (hardware abstraction) — plus the ownership verbs, the error convention and the ABI versioning that keep that surface stable and cross-language. It is promoted to `Accepted` once it has been reviewed and applied to the first exported symbol.

The exported-API naming rules exist to **avoid global symbol collisions, make privilege-level and ownership boundaries explicit, and keep the ABI long-term stable and easy to bind from other languages**.

## 1. Base naming system

| Category | Convention | Example | Notes |
| :--- | :--- | :--- | :--- |
| Exported function | `snake_case` | `ke_mm_page_alloc` | No acronym-case joins (`pci`, `dma`, `mmu`); easy FFI |
| Type (struct / enum / handle) | `PascalCase` | `KexHeader`, `KeThread` | No `_t` suffix; separates types from values/functions; avoids the POSIX `_t` reservation |
| Constant / enum value / error code | `UPPER_SNAKE_CASE` | `KEX_FLAG_PIE`, `KE_OK`, `KE_ERR_NOMEM` | Clear visual separation from functions and types |
| Parameter / local | `snake_case` | `out_page`, `page_order` | Output parameters carry the `out_` prefix |

This matches [`c-coding-style.md`](c-coding-style.md) §2 (function `snake_case`, type `PascalCase`, constant `UPPER_SNAKE_CASE`). The only addition is the `out_` prefix, which refines `c-coding-style.md` §4.3 ("output buffers carry an explicit capacity").

## 2. Export function template

```text
<prefix>_<subsystem>_<object>_<action>[_<variant>][_v<N>]
```

### 2.1 Top-level boundary prefixes (strictly three)

- **`sys_`** — user-facing system-call ABI (Ring 3 → Ring 0). Highest stability; the entry point must strictly validate user pointers and permissions.
- **`ke_`** — kernel exported stable API for drivers/modules (Ring 0 → Ring 0).
- **`hal_`** — hardware abstraction layer API (architecture-specific, for the kernel and low-level bus drivers).
- *Internal, non-exported symbols* must never enter the export symbol table (a `__` prefix is reserved for subsystem-internal linkage).

`sys_`, `ke_` and `hal_` are the only legal boundary prefixes; a symbol carries exactly one of them, or none (in which case it is not an exported ABI symbol).

### 2.2 Subsystem abbreviations

| Abbreviation | Meaning | Abbreviation | Meaning |
| :--- | :--- | :--- | :--- |
| `mm` | memory management | `dev` | devices and drivers |
| `vfs` | virtual file system | `net` | network stack |
| `sched` | scheduler | `time` | clock and timers |
| `sync` | synchronization primitives | `irq` | interrupt management |
| `ipc` | inter-process communication | `io` | port / MMIO access |

## 3. Paired lifecycle verbs (strictly exclusive)

Each verb expresses exactly one memory/ownership contract; they must not be mixed:

| Verb pair | Contract | Example |
| :--- | :--- | :--- |
| `alloc` / `free` | Raw memory/slot acquisition and return; no object construction | `ke_mm_page_alloc` / `ke_mm_page_free` |
| `init` / `deinit` | In-place initialize/finalize an existing struct; no self-allocation | `ke_sync_mutex_init` / `ke_sync_mutex_deinit` |
| `create` / `destroy` | Allocate memory **and** initialize; destroy in the paired direction | `ke_sched_thread_create` / `ke_sched_thread_destroy` |
| `ref` / `unref` | Reference count +1 / -1 (the kernel triggers `destroy` on reaching zero) | `ke_vfs_node_ref` / `ke_vfs_node_unref` |
| `open` / `close` | Acquire/release an external resource or context handle | `sys_vfs_open` / `sys_vfs_close` |
| `map` / `unmap` | Establish/tear down a virtual-to-physical (or device) mapping | `ke_mm_vma_map` / `ke_mm_vma_unmap` |
| `lock` / `unlock` | Acquire/release a synchronization lock | `ke_sync_mutex_lock` / `ke_sync_mutex_unlock` |
| `register` / `unregister` | Register/unregister a callback, driver or device object | `ke_dev_driver_register` / `ke_dev_driver_unregister` |

## 4. Context and behavior suffixes (`_<variant>`)

Append a standard suffix when a function has a special execution-context constraint or behavior:

| Suffix | Meaning | Example |
| :--- | :--- | :--- |
| `_irq` | Interrupt-safe variant | `ke_sync_spinlock_lock_irq` |
| `_irqsave` | Save and disable interrupts, restore on return | `ke_sync_spinlock_lock_irqsave` |
| `_nolock` | Caller already holds the lock; no internal locking | `ke_mm_vma_map_nolock` |
| `_try` | Non-blocking attempt; returns immediately on failure | `ke_sync_mutex_lock_try` |
| `_timeout` | Takes a timeout parameter | `ke_sync_mutex_lock_timeout` |
| `_async` | Asynchronous submission; returns immediately | `ke_dev_io_submit_async` |

## 5. Error handling, output parameters and ABI versioning

1. **Error convention.**
   - A function that can fail returns `KeStatus` (`i32`). `0` (`KE_OK`) means success; a **negative** value (`-KE_ERR_NOMEM`, `-KE_ERR_INVALID`) is the specific error code.
   - Output parameters (produced pointer, handle or length) are placed at the **end** of the parameter list and always carry the **`out_`** prefix.
   - A function that cannot fail returns `void` or a concrete value (e.g. `u64`).
2. **ABI evolution and versioning.**
   - When an exported interface must be changed incompatibly, the original symbol is kept and a `_v2`, `_v3` numeric suffix is added: `ke_vfs_open(...)` → `ke_vfs_open_v2(...)`.

### 5.1 Matum representation of `KeStatus`

Matum has no `typedef`, so `KeStatus` is **not a named type**: it is the documented contract "return type is `i32`, `0` = OK, negative = error". The error constants are ordinary `let` bindings defined positive and returned negated:

```matum
let KE_OK: i32 = 0;
let KE_ERR_INVALID: i32 = 1;
let KE_ERR_NOMEM: i32 = 2;
```

C aliases this as `typedef int32_t KeStatus;` (§6.1) because C is the language-agnostic ABI view.

## 6. C and Matum signature examples

### 6.1 C header example (the language-agnostic ABI view)

```c
typedef int32_t KeStatus;

#define KE_OK           0
#define KE_ERR_INVALID  1
#define KE_ERR_NOMEM    2

// Fallible: returns KeStatus; output parameters use the out_ prefix.
KeStatus ke_mm_page_alloc(size_t order, uint32_t flags, void **out_page);
KeStatus ke_sched_thread_create(const KeThreadDesc *desc, KeThread **out_thread);

// ABI upgrade example: keep the old interface, add _v2.
KeStatus sys_vfs_open(const char *path, uint32_t flags, KeHandle *out_handle);
KeStatus sys_vfs_open_v2(const char *path, uint32_t flags, uint32_t mode, KeHandle *out_handle);

// Infallible: returns void or a value directly.
void     ke_mm_page_free(void *page);
void     ke_vfs_node_ref(KeVfsNode *node);
void     ke_vfs_node_unref(KeVfsNode *node);
uint64_t hal_time_ticks_get(void);
```

### 6.2 Matum declaration example (real syntax)

```matum
// `extern function` declares a symbol implemented in assembly/elsewhere;
// `export function` marks a Matum-defined exported symbol (see
// `export unsafe function syscall_dispatch(...)` in kernel/kernel.mtm).

// C `size_t`/`uint64_t` -> Matum `u64`; C `int32_t`/`KeStatus` -> `i32`;
// C `void **out_page` -> Matum `out_page: pointer(pointer(u8))`.
extern function ke_mm_page_alloc(order: u64, flags: u32, out_page: pointer(pointer(u8))): i32;
extern function ke_mm_page_free(page: pointer(u8)): void;
extern function hal_time_ticks_get(): u64;
```

## 7. Taboo list (code review checklist)

- Do not use a `sys_` interface directly as an internal `ke_` driver interface (this skips or blurs the user-pointer validation boundary).
- Do not export prefix-less generic names such as `alloc`, `open`, `mutex_lock`.
- Do not mix `new`/`delete`, `get`/`put` or other verbs that conflict with §3.
- Do not reuse a pointer as an error-code return (e.g. `ERR_PTR`) on the exported ABI.

## 8. Atalanta reconciliation (how this applies to the project)

This section records how the convention is applied to Atalanta today, so the spec and the current code agree.

1. **`sys_` is the syscall prefix; `syscall_*` is internal.** The existing `syscall_putstr`, `syscall_exit` and `syscall_dispatch` in `kernel/kernel.mtm` are the `int 0x80` ring-transition stubs, not the user-visible ABI. When [ADR-0036](adr/0036-ring3-batch-c-process-thread-kex-loader.md) replaces `int 0x80` with `syscall`/`sysret`, the user-facing thin wrappers become `sys_putstr`, `sys_exit`, …, and the stubs remain internal.
2. **Negative error codes for the exported ABI.** Exported functions return `0` for success and a negative `-KE_ERR_*` for failure. The existing `g_path_status: i32` positive idiom (0 ok / 1 missing component / 2 not a directory / 3 no final component) is a module-private status variable, not an exported return value, so it is unaffected.
3. **`ke_` / `hal_` are reserved forward-looking prefixes.** There is no driver/module layer and no separate HAL yet; the kernel is a single linked image whose current public names (`pmm_alloc_page`, `vmm_map_page`, `heap_*`, `console_*`, `vga_*`, `fat32_*`, `isr_dispatch`, `kbd_irq_handler`, `syscall_dispatch`, …) are internal module functions governed by `c-coding-style.md`. When a module/HAL layer lands, its exported symbols adopt `ke_` / `hal_` here.
4. **Existing internal names are not bulk-renamed.** They keep their module prefixes until they cross the exported boundary; only symbols that become part of the `sys_`/`ke_`/`hal_` surface adopt this spec.
