---
title: 内核导出接口命名规范（中文版）
doc_id: API-NAMING-ZH
version: 0.1
status: Draft
owner: funnyddq
last_reviewed: 2026-12-24
category: design
source_of_truth: false
---

# 内核导出接口命名规范

> **状态说明。** 本文档是 [`kernel-api-naming.md`](../kernel-api-naming.md) 的**中文译文**，仅作阅读辅助；**英文原版为权威版本**，两者冲突时以英文原版为准。它仅针对内核的**导出 API/ABI 边界**扩展了 [`c-coding-style.md`](../c-coding-style.md) §2；两者不一致时，以 `c-coding-style.md`（Matum 通用风格权威）为准。它为导出面——`sys_`（Ring 3 → Ring 0）、`ke_`（内核 → 驱动/模块）与 `hal_`（硬件抽象）——确立了一套命名体系，以及保持该面长期稳定、易于跨语言对接的所有权动词、错误约定与 ABI 版本化规则。经评审并应用到第一个导出符号后晋升为 `Accepted`。

导出接口命名规则的目标是**避免全局符号冲突、明确特权级与所有权边界，并确保 ABI 长期稳定且易于跨语言对接**。

## 1. 基础命名体系

| 类别 | 命名风格 | 示例 | 说明 |
| :--- | :--- | :--- | :--- |
| 导出函数 | 小写蛇形 (`snake_case`) | `ke_mm_page_alloc` | 避免缩写词（`pci`、`dma`、`mmu`）大小写粘连，易于 FFI |
| 类型（结构体/枚举/句柄） | 大驼峰 (`PascalCase`) | `KexHeader`、`KeThread` | 无 `_t` 后缀；区分「类型」与「变量/函数」；避开 POSIX `_t` 保留规则 |
| 常量 / 枚举值 / 错误码 | 全大写蛇形 (`UPPER_SNAKE_CASE`) | `KEX_FLAG_PIE`、`KE_OK`、`KE_ERR_NOMEM` | 与函数、类型形成清晰视觉分层 |
| 参数与局部变量 | 小写蛇形 (`snake_case`) | `out_page`、`page_order` | 输出参数统一加 `out_` 前缀 |

这与 [`c-coding-style.md`](../c-coding-style.md) §2（函数 `snake_case`、类型 `PascalCase`、常量 `UPPER_SNAKE_CASE`）一致。唯一的增量是 `out_` 前缀，它细化了 `c-coding-style.md` §4.3（「输出缓冲区必须携带显式容量」）。

## 2. 导出函数标准模板

```text
<prefix>_<subsystem>_<object>_<action>[_<variant>][_v<N>]
```

### 2.1 顶级边界前缀（严格限制为 3 个）

- **`sys_`** —— 用户态系统调用 ABI（Ring 3 → Ring 0）。稳定性要求最高；入口必须严格校验用户态指针与权限。
- **`ke_`** —— 内核导出给驱动/模块的稳定 API（Ring 0 → Ring 0）。
- **`hal_`** —— 硬件抽象层 API（架构相关，供内核与底层总线驱动使用）。
- *内部未导出符号*：严禁暴露进导出符号表（`__` 前缀仅限子系统内部链接）。

`sys_`、`ke_` 与 `hal_` 是唯一合法的边界前缀；一个符号要么恰好携带其中之一，要么不携带（此时它不是导出 ABI 符号）。

### 2.2 常用子系统缩写

| 缩写 | 含义 | 缩写 | 含义 |
| :--- | :--- | :--- | :--- |
| `mm` | 内存管理 | `dev` | 设备与驱动 |
| `vfs` | 虚拟文件系统 | `net` | 网络栈 |
| `sched` | 调度器 | `time` | 时钟与定时器 |
| `sync` | 同步原语 | `irq` | 中断管理 |
| `ipc` | 进程间通信 | `io` | 端口 / MMIO 访问 |

## 3. 成对生命周期动词（严格互斥）

每个动词只表达一种明确的「内存与所有权契约」，禁止混用：

| 动词对 | 语义与内存契约 | 示例 |
| :--- | :--- | :--- |
| `alloc` / `free` | 纯原始内存/槽位的申请与归还，不做复杂对象构造 | `ke_mm_page_alloc` / `ke_mm_page_free` |
| `init` / `deinit` | 原地初始化/反初始化已有结构体，不分配自身内存 | `ke_sync_mutex_init` / `ke_sync_mutex_deinit` |
| `create` / `destroy` | 分配内存**并**完成初始化，成对销毁 | `ke_sched_thread_create` / `ke_sched_thread_destroy` |
| `ref` / `unref` | 引用计数 +1 / -1（归零时由内核内部触发 `destroy`） | `ke_vfs_node_ref` / `ke_vfs_node_unref` |
| `open` / `close` | 获取/释放外部资源或上下文句柄 | `sys_vfs_open` / `sys_vfs_close` |
| `map` / `unmap` | 建立/解除虚拟地址到物理页或设备的映射 | `ke_mm_vma_map` / `ke_mm_vma_unmap` |
| `lock` / `unlock` | 获取/释放同步锁 | `ke_sync_mutex_lock` / `ke_sync_mutex_unlock` |
| `register` / `unregister` | 注册/注销回调、驱动或设备对象 | `ke_dev_driver_register` / `ke_dev_driver_unregister` |

## 4. 上下文与行为修饰后缀 (`_<variant>`)

当函数具有特殊执行上下文约束或行为模式时，在动词后追加标准后缀：

| 后缀 | 含义 | 示例 |
| :--- | :--- | :--- |
| `_irq` | 中断安全版本 | `ke_sync_spinlock_lock_irq` |
| `_irqsave` | 保存并禁用中断，返回时恢复原中断状态 | `ke_sync_spinlock_lock_irqsave` |
| `_nolock` | 假设调用者已持有相关锁，内部不再加锁 | `ke_mm_vma_map_nolock` |
| `_try` | 非阻塞尝试，失败立即返回 | `ke_sync_mutex_lock_try` |
| `_timeout` | 带超时参数 | `ke_sync_mutex_lock_timeout` |
| `_async` | 异步提交，立即返回 | `ke_dev_io_submit_async` |

## 5. 错误处理、输出参数与 ABI 版本化

1. **错误处理约定。**
   - 可能失败的函数：统一返回 `KeStatus`（`i32`）。`0`（`KE_OK`）表示成功，**负值**（`-KE_ERR_NOMEM`、`-KE_ERR_INVALID`）表示具体错误码。
   - 输出参数（生成的指针、句柄或长度）放在参数列表**末尾**，并强制使用 **`out_`** 前缀。
   - 不可能失败的函数：直接返回 `void` 或具体值（如 `u64`）。
2. **ABI 演进与版本化。**
   - 当需要不兼容地修改导出接口参数时，保留原符号，新增 `_v2`、`_v3` 数字后缀：`ke_vfs_open(...)` → `ke_vfs_open_v2(...)`。

### 5.1 `KeStatus` 的 Matum 表达

Matum 没有 `typedef`，因此 `KeStatus` **不是一个命名类型**：它是一条书面契约——「返回类型为 `i32`，`0` = 成功，负值 = 错误」。错误码常量是普通 `let` 绑定，定义为正数、返回时取负：

```matum
let KE_OK: i32 = 0;
let KE_ERR_INVALID: i32 = 1;
let KE_ERR_NOMEM: i32 = 2;
```

C 侧用 `typedef int32_t KeStatus;` 为它起别名（§6.1），因为 C 是与语言无关的 ABI 权威视图。

## 6. C 与 Matum 签名示例

### 6.1 C 语言头文件示例（与语言无关的 ABI 权威视图）

```c
typedef int32_t KeStatus;

#define KE_OK           0
#define KE_ERR_INVALID  1
#define KE_ERR_NOMEM    2

// 可能失败的接口：返回 KeStatus，输出参数使用 out_ 前缀。
KeStatus ke_mm_page_alloc(size_t order, uint32_t flags, void **out_page);
KeStatus ke_sched_thread_create(const KeThreadDesc *desc, KeThread **out_thread);

// ABI 升级示例：保留旧接口，新增 _v2。
KeStatus sys_vfs_open(const char *path, uint32_t flags, KeHandle *out_handle);
KeStatus sys_vfs_open_v2(const char *path, uint32_t flags, uint32_t mode, KeHandle *out_handle);

// 不可能失败的接口：直接返回 void 或数值。
void     ke_mm_page_free(void *page);
void     ke_vfs_node_ref(KeVfsNode *node);
void     ke_vfs_node_unref(KeVfsNode *node);
uint64_t hal_time_ticks_get(void);
```

### 6.2 Matum 声明对照示例（真实语法）

```matum
// `extern function` 声明一个在汇编/别处实现的符号；
// `export function` 标记一个 Matum 定义的导出符号（见 kernel/kernel.mtm 中的
// `export unsafe function syscall_dispatch(...)`）。

// C 的 `size_t`/`uint64_t` -> Matum `u64`；C 的 `int32_t`/`KeStatus` -> `i32`；
// C 的 `void **out_page` -> Matum `out_page: pointer(pointer(u8))`。
extern function ke_mm_page_alloc(order: u64, flags: u32, out_page: pointer(pointer(u8))): i32;
extern function ke_mm_page_free(page: pointer(u8)): void;
extern function hal_time_ticks_get(): u64;
```

## 7. 禁忌清单（Code Review 检查项）

- 禁止将 `sys_` 接口直接作为内部 `ke_` 驱动接口混用（这会跳过或模糊用户态指针校验边界）。
- 禁止导出无前缀的通用名称（如 `alloc`、`open`、`mutex_lock`）。
- 禁止混用 `new`/`delete`、`get`/`put` 等与第 3 节冲突的生命周期动词。
- 禁止在导出 ABI 上复用指针作为错误码返回值（如 `ERR_PTR`）。

## 8. Atalanta 落地说明（本规范如何应用到本项目）

本节记录本规范当前在 Atalanta 中的落地方式，使规范与现有代码一致。

1. **`sys_` 是系统调用前缀；`syscall_*` 是内部实现。** `kernel/kernel.mtm` 中现有的 `syscall_putstr`、`syscall_exit` 与 `syscall_dispatch` 是 `int 0x80` 的 ring 转移桩，不是用户可见的 ABI。当 [ADR-0036](../adr/0036-ring3-batch-c-process-thread-kex-loader.md) 用 `syscall`/`sysret` 替换 `int 0x80` 时，用户可见的薄封装改为 `sys_putstr`、`sys_exit` 等，而桩保持内部。
2. **导出 ABI 采用负值错误码。** 导出函数成功返回 `0`、失败返回负值 `-KE_ERR_*`。现有的 `g_path_status: i32` 正值惯用法（0 正常 / 1 缺组件 / 2 非目录 / 3 无末级组件）是模块私有状态变量，不是导出返回值，因此不受影响。
3. **`ke_` / `hal_` 为前瞻保留前缀。** 目前尚无驱动/模块层、也无独立 HAL；内核是单一链接镜像，其现有公共名（`pmm_alloc_page`、`vmm_map_page`、`heap_*`、`console_*`、`vga_*`、`fat32_*`、`isr_dispatch`、`kbd_irq_handler`、`syscall_dispatch` 等）是受 `c-coding-style.md` 约束的内部模块函数。当模块/HAL 层落地时，其导出符号再采用此处的 `ke_` / `hal_`。
4. **存量内部名不整体重命名。** 它们保留模块前缀，直到跨越导出边界；只有成为 `sys_`/`ke_`/`hal_` 面一部分的符号才采用本规范。
