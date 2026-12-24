---
title: KEX v2 可执行文件格式规范与 Atalanta 设计（中文版）
doc_id: KEX-FORMAT-ZH
version: 0.1
status: Draft
owner: funnyddq
last_reviewed: 2026-12-24
category: design
source_of_truth: false
---

# KEX v2 可执行文件格式规范与 Atalanta 设计

> **状态说明。** 本文档是 [`kex-executable-format.md`](../kex-executable-format.md) 的**中文译文**，仅作阅读辅助；**英文原版为权威版本**，两者冲突时以英文原版为准。它记录了 KEX v2 格式规范（第 1–8 节），并单独记录了 [ADR-0036](../adr/0036-ring3-batch-c-process-thread-kex-loader.md) 中的 Atalanta 范围决策（第 9 节）。「Atalanta 实现什么」的决策权威是 ADR-0036；本文件是 Batch C 加载器编写时参照的格式级规范。待 ADR-0036 变为 `Accepted` 后，英文原版晋升为 `Accepted` 并成为磁盘格式的唯一事实来源。

**KEX（Kernel Executable）** 是一套为现代自研操作系统内核设计、无历史包袱的可执行文件格式。它吸收了 ELF、PE 与 Mach-O 的核心优点，通过**固定头部 + 加载段表 + 可扩展目录表**的三层架构，平衡了加载器实现复杂度、运行时安全性以及未来的向后兼容性。

## 核心设计理念

1. **可扩展目录表（Directory Table）。** 扩展功能不再写死在 Header 中，而是通过类似 PE DataDirectory 的目录表机制挂载。未来新增压缩、签名、调试、沙盒等特性时，老版本内核可以直接安全跳过不认识的可选表项，实现**向后兼容**。
2. **加载视图与链接/元数据视图分离。** 严格区分加载视图（Segments）与元数据/工具视图（Directory / Extended Tables）。内核加载器只解析前者，动态链接器、调试器与打包工具负责解析后者。
3. **原生安全与现代特性。** 原生内置 **W^X 内存保护**、**PIE/ASLR**、**TLS（线程局部存储）**、**动态链接/重定位**以及**数字签名/能力清单（Capabilities）**。

## 1. 整体文件布局（File Layout）

统一采用**小端序（Little-Endian）**，所有核心结构体严格按 **8 字节自然对齐**，避免未对齐内存访问。

```text
+--------------------------------------------------+  偏移: 0x0000
|             KEX File Header (64B)                |  固定大小，含魔数、架构、目录表入口
+--------------------------------------------------+  偏移: 0x0040
|            Segment Table (N * 48B)               |  加载视图：告诉内核如何 mmap 内存页
+--------------------------------------------------+
|           Directory Table (M * 24B)              |  扩展视图：动态链接、重定位、签名、元数据等
+--------------------------------------------------+  (建议按 page_size 对齐，如 4KB)
|                                                  |
|        Loadable Raw Data (Code / Data)           |  .text, .rodata, .data 等实际二进制内容
|                                                  |
+--------------------------------------------------+  (可选，按 8B/16B 对齐)
|    Extended Tables (DynSym, StrTab, Reloc, etc.) |  动态符号表、字符串表、重定位表
+--------------------------------------------------+
|    Optional Metadata (Debug, Signature, Cap)     |  调试信息、数字签名、权限清单（内核按需读）
+--------------------------------------------------+
```

## 2. 核心数据结构（Matum 表达）

参考规范用 C11/`stdint.h` 书写；Atalanta 把每个结构体写成 Matum `struct`，每个命名常量写成 Matum `let` 绑定（命名规则见 [c-coding-style.md](../c-coding-style.md) §2）。类型映射：`uint8_t` → `u8`、`uint16_t` → `u16`、`uint32_t` → `u32`、`uint64_t` → `u64`、`int64_t` → `i64`。

### 2.1 文件头（`KexHeader`）

```matum
let KEX_MAGIC: u32 = 0x58454B7F;   // 小端字节 7F 4B 45 58 = "\x7FKEX"（类似 ELF 的 \x7FELF）
let KEX_MAJOR_VER: u16 = 2;        // 主版本：不兼容变更时递增，老内核拒绝加载
let KEX_MINOR_VER: u16 = 0;        // 次版本：向后兼容的新增特性时递增

// KexArch — 目标架构（以 u16 存储）
let KEX_ARCH_NONE: u16 = 0;
let KEX_ARCH_X86_64: u16 = 1;
let KEX_ARCH_AARCH64: u16 = 2;
let KEX_ARCH_RISCV64: u16 = 3;
let KEX_ARCH_LOONGARCH64: u16 = 4;

// KexAbi — ABI、字节序与位宽
let KEX_ABI_SYSV: u16 = 0;
let KEX_ABI_CUSTOM: u16 = 1;

// KexType — 文件类型
let KEX_TYPE_EXEC: u16 = 1;        // 静态/动态可执行文件
let KEX_TYPE_DYN: u16 = 2;         // 共享库 (.kso) 或完全位置无关可执行文件 (PIE)
let KEX_TYPE_REL: u16 = 3;         // 可重定位目标文件 (.ko / 内核模块)
let KEX_TYPE_CORE: u16 = 4;        // 崩溃转储文件 (Core Dump)

// 全局标志位（u32）
let KEX_FLAG_PIE: u32 = 0x00000001;            // 1u << 0：位置无关，内核可启用 ASLR
let KEX_FLAG_STATIC: u32 = 0x00000002;         // 1u << 1：纯静态链接，无需用户态动态加载器
let KEX_FLAG_SIGNED: u32 = 0x00000004;         // 1u << 2：含签名目录项，内核必须验签
let KEX_FLAG_HAS_DEBUG: u32 = 0x00000008;      // 1u << 3：包含调试信息
let KEX_FLAG_NO_EXEC_STACK: u32 = 0x00000010;  // 1u << 4：强制栈不可执行 (NX Stack)

struct KexHeader {
    magic: u32;              // 0x00，必须等于 KEX_MAGIC
    major_ver: u16;          // 0x04
    minor_ver: u16;          // 0x06
    arch: u16;               // 0x08，enum KexArch
    type: u16;               // 0x0A，enum KexType
    flags: u32;              // 0x0C，KEX_FLAG_*
    entry_vaddr: u64;        // 0x10，入口虚拟地址（PIE 时为相对基址的偏移）
    seg_table_off: u64;      // 0x18，段表在文件中的偏移
    seg_count: u32;          // 0x20，段表条目数量
    seg_entry_size: u32;     // 0x24，单个段表项大小 = sizeof(KexSegment) = 48
                             //       [升级关键] 未来给 Segment 加字段时，老内核据此跨步跳过多余字节
    dir_table_off: u64;      // 0x28，目录表在文件中的偏移
    dir_count: u32;          // 0x30，目录表条目数量
    dir_entry_size: u32;     // 0x34，单个目录项大小 = sizeof(KexDirEntry) = 24
    preferred_base: u64;     // 0x38，建议的加载基址（非 PIE 时必须加载到此地址）
    page_size_shift: u32;    // 0x40，最小页对齐要求（12 = 4KB, 14 = 16KB, 16 = 64KB）
    header_crc32: u32;       // 0x44，文件头校验和（计算时本字段置 0）
}
// 字段求和 = 0x48（72 字节）；关于规范声称的 "64 字节" 见第 8 节待决事项
```

> **向后兼容关键设计。** 通过显式存储 `seg_entry_size` 与 `dir_entry_size`，未来版本在结构体末尾追加新字段时，老版本加载器依然可以 `ptr += header.seg_entry_size` 正确遍历所有条目并忽略新字段，避免崩溃。

### 2.2 段表条目（`KexSegment`，48 字节）

段（Segment）直接对应内核的虚拟内存分页映射单位。

```matum
// KexSegType（u32）
let KEX_SEG_NULL: u32 = 0;            // 空段，忽略
let KEX_SEG_LOAD: u32 = 1;            // 可加载段（代码/数据/BSS）
let KEX_SEG_TLS: u32 = 2;             // TLS 模板（.tdata + .tbss）
let KEX_SEG_STACK: u32 = 3;           // 栈属性提示（mem_size 为建议初始栈大小）
let KEX_SEG_INTERP: u32 = 4;          // 动态加载器路径（如 "/lib/kld.kso"）
let KEX_SEG_RO_AFTER_RELOC: u32 = 5;  // 重定位完成后设为只读（对标 GNU_RELRO）

// 段权限与属性标志（u32）
let KEX_PERM_R: u32 = 0x00000001;          // 1u << 0：可读
let KEX_PERM_W: u32 = 0x00000002;          // 1u << 1：可写
let KEX_PERM_X: u32 = 0x00000004;          // 1u << 2：可执行
let KEX_SEG_COMPRESSED: u32 = 0x00000100;  // 1u << 8：文件数据经压缩（如 LZ4/Zstd）
let KEX_SEG_SHARED: u32 = 0x00000200;      // 1u << 9：允许跨进程共享只读物理页
let KEX_SEG_HUGEPAGE: u32 = 0x00000400;    // 1u << 10：优先尝试大页（2MB/1GB）映射

struct KexSegment {
    type: u32;             // 0x00，enum KexSegType
    flags: u32;            // 0x04，KEX_PERM_* | KEX_SEG_*
    file_offset: u64;      // 0x08，数据在文件中的偏移（纯 ZERO/BSS 段可为 0）
    vaddr: u64;            // 0x10，目标虚拟地址（PIE 时为相对偏移）
    file_size: u64;        // 0x18，文件中占用的字节数
    mem_size: u64;         // 0x20，内存中占用的字节数（mem_size >= file_size，超出部分清零）
    align: u64;            // 0x28，对齐要求（2 的幂，通常 >= 1 << page_size_shift）
}
// 字段求和 = 0x30（48 字节）
```

### 2.3 目录表（`KexDirEntry`，24 字节）

所有非「基础内存加载」的扩展功能均通过目录表挂载。

```matum
// KexDirType（u32）
let KEX_DIR_NONE: u32 = 0;
let KEX_DIR_DYNAMIC: u32 = 1;         // 动态链接配置表（依赖库列表、INIT/FINI 钩子）
let KEX_DIR_DYNSYM: u32 = 2;          // 动态符号表（导出/导入的函数与变量）
let KEX_DIR_STRTAB: u32 = 3;          // 字符串表（供符号表、依赖库名使用）
let KEX_DIR_RELOC: u32 = 4;           // 重定位表（支持 ASLR 和动态库）
let KEX_DIR_HASH: u32 = 5;            // 符号哈希表（加速动态链接器查找符号）
let KEX_DIR_SIGNATURE: u32 = 6;       // 数字签名与证书链（如 Ed25519 + SHA-256）
let KEX_DIR_CAPABILITY: u32 = 7;      // 沙盒权限清单（声明所需系统调用/硬件/网络权限）
let KEX_DIR_DEBUG_INFO: u32 = 8;      // 调试信息（DWARF 或自定义极简行号表）
let KEX_DIR_RESOURCES: u32 = 9;       // 内嵌资源区（图标、配置、多语言文本）
let KEX_DIR_METADATA: u32 = 10;       // 程序元信息（版本号、作者、包名，键值对格式）

// 0x80000000 以上保留给厂商/第三方自定义扩展
let KEX_DIR_VENDOR_BASE: u32 = 0x80000000;

// 目录项标志（u32）
let KEX_DIR_FLAG_REQUIRED: u32 = 0x00000001;  // 1u << 0：类型未知时内核必须拒绝加载

struct KexDirEntry {
    type: u32;             // 0x00，enum KexDirType
    flags: u32;            // 0x04，KEX_DIR_FLAG_REQUIRED
    file_offset: u64;      // 0x08，该表在文件中的偏移
    size: u64;             // 0x10，该表的总字节数
}
// 字段求和 = 0x18（24 字节）
```

## 3. 关键扩展子表（按需启用）

### 3.1 动态链接与重定位（`KEX_DIR_DYNSYM` / `KEX_DIR_RELOC`）

采用显式加数（`RELA`）风格的重定位设计，统一支持 PIE/ASLR 与共享库（`.kso`）。

```matum
// 动态符号表项（24 字节）
struct KexSymbol {
    name_off: u32;         // 0x00，符号名在 KEX_DIR_STRTAB 中的偏移
    type: u8;              // 0x04，0: 未定义(导入), 1: 函数, 2: 数据对象, 3: TLS
    bind: u8;              // 0x05，0: 局部, 1: 全局, 2: 弱符号(Weak)
    section_idx: u16;      // 0x06，所属段索引
    value: u64;            // 0x08，虚拟地址或偏移
    size: u64;             // 0x10，符号大小
}

// KexRelocType（u32）
let KEX_RELOC_NONE: u32 = 0;
let KEX_RELOC_RELATIVE: u32 = 1;   // *(base + offset) = base + addend（ASLR 核心，最快）
let KEX_RELOC_ABS64: u32 = 2;      // *(base + offset) = sym_addr + addend
let KEX_RELOC_JUMP_SLOT: u32 = 3;  // 延迟绑定函数槽（PLT/GOT）
let KEX_RELOC_GLOB_DAT: u32 = 4;   // 全局数据指针（GOT）

// 重定位表项（24 字节）
struct KexReloc {
    offset: u64;           // 0x00，需修改的目标虚拟地址（相对基址）
    type: u32;             // 0x08，enum KexRelocType
    sym_idx: u32;          // 0x0C，符号在 KEX_DIR_DYNSYM 中的索引（RELATIVE 时为 0）
    addend: i64;           // 0x10，显式偏移加数
}
```

### 3.2 数字签名与完整性校验（`KEX_DIR_SIGNATURE`）

用于安全启动、用户态程序完整性校验以及内核模块准入控制。

```matum
struct KexSignatureHeader {
    hash_algo: u32;        // 0x00，1: SHA-256, 2: BLAKE3
    sig_algo: u32;         // 0x04，1: Ed25519, 2: ECDSA-P256
    file_digest: u8[32];   // 0x08，除 Signature 目录项自身外整个文件的哈希
    sig_len: u32;          // 0x28，签名字节数（如 Ed25519 为 64）
    cert_len: u32;         // 0x2C，内嵌公钥/证书链长度
}
// 紧随其后是 u8 signature[sig_len] 与 u8 cert[cert_len]
```

### 3.3 沙盒权限清单（`KEX_DIR_CAPABILITY`）

适用于微内核或沙盒权限管理，允许可执行文件在加载阶段声明所需的最小权限集。

```matum
struct KexCapability {
    requested_caps: u64;   // 0x00，位掩码：允许网络、允许访问特定设备、允许 fork 等
    max_memory_bytes: u64; // 0x08，进程申请的最大内存上限（0 为不限）
    max_threads: u32;      // 0x10，最大线程数上限
    reserved: u32;         // 0x14
}
```

## 4. 内核加载器执行规范（Loader Contract）

1. **严格校验阶段（零信任原则）。**
   - 校验 `magic`、`major_ver == 2`、`arch`、`header_crc32`。
   - 校验 `seg_table_off + seg_count * seg_entry_size` 不溢出且小于文件大小（目录表同理）。
   - 校验所有 `KEX_SEG_LOAD` 段的 `vaddr + mem_size` 不溢出、不重叠、且**绝不侵入内核高半核地址空间**。
   - 强制检查 **W^X 策略**：拒绝加载同时含 `KEX_PERM_W` 与 `KEX_PERM_X` 的段。
2. **目录表扫描。**
   - 遍历 `KexDirEntry`。遇到未知 `type` 且带 `KEX_DIR_FLAG_REQUIRED` 标志时，**立即报错拒绝加载**；否则静默跳过。
   - 若置位 `KEX_FLAG_SIGNED`，在映射前校验 `KEX_DIR_SIGNATURE`。
3. **内存映射与重定位。**
   - 若存在 `KEX_SEG_INTERP`（动态链接器），内核同时映射程序与 `interp`（如 `/lib/kld.kso`），把控制权交给 `interp` 解析 `DYNAMIC`/`DYNSYM`/`RELOC`；若纯静态链接（`KEX_FLAG_STATIC`），直接按 `entry_vaddr` 启动。
   - 为 `KEX_SEG_TLS` 记录模板地址与大小，供创建主线程及后续子线程时分配线程控制块（TCB）。
4. **辅助向量（Auxv）传递。**
   - 在用户态栈顶压入 `argc`、`argv`、`envp` 及精简的 `KexAuxv` 数组，把程序的 `base_addr`、`entry_vaddr`、`page_size`、`tls_template` 和随机种子（`AT_RANDOM`）传给用户态运行时（CRT）或动态加载器。

## 5. 工具链生成建议

> **原规范建议（为完整性保留；对 Atalanta 已被第 7.3 节 / ADR-0036 覆盖）。**

原规范建议在开发初期不必从零写编译器或链接器，而是复用 GCC/Clang + LLD：

1. 用自定义链接脚本 `linker.ld` 把用户态程序编译为标准 ELF（确保各段按 4 KB 页对齐且代码与数据分离）。
2. 写一个转换脚本（如 `elf2kex.py`）解析 ELF 的 `PT_LOAD`/`PT_TLS`/`PT_INTERP` 段及动态表项，打包生成符合本规范的 `.kex` 并计算 `header_crc32`。

Atalanta 放弃这条路径：本项目仅用 Matum/Tatum，不引入外部工具链（见第 7.3 节）。

## 6. 演进与兼容性矩阵

| 未来需求 | 如何升级（无需改 `major_ver`） | 老版本内核行为 |
| :--- | :--- | :--- |
| 给 `KexSegment` 增加新属性 | 末尾加字段，增大 `seg_entry_size`，`minor_ver++` | 用 `seg_entry_size` 跨步遍历，无视新字段 |
| 新增二进制压缩或加密 | 在 `flags` 中置位，新增对应 `KexDirType` | 若标了 `REQUIRED` 则安全拒绝；否则忽略 |
| 支持新的 CPU 架构 | 在 `KexArch` 中分配新值 | 校验 `arch` 不匹配，返回 `ENOEXEC` |
| 支持插件/内核模块（`.ko`） | `type = KEX_TYPE_REL` + `KEX_DIR_DYNSYM` + `KEX_DIR_RELOC` | 由独立模块加载器解析，复用同一套数据结构 |
| 支持多架构胖二进制（Fat Binary） | 外层包裹极简 `KEXF` 容器头，列出不同 `arch` 子文件偏移与大小 | 按当前 CPU 架构跳转到对应子文件偏移加载 |

## 7. Atalanta 在 Batch C 的范围

本节记录 [ADR-0036](../adr/0036-ring3-batch-c-process-thread-kex-loader.md) 的决策，是「Batch C 加载器实现什么、不实现什么」的格式级表述；ADR-0036 仍是决策权威。

### 7.1 进程/线程模型（Windows NT 式，无 `fork`/`exec`）

Atalanta 采用 `CreateProcess` / `CreateThread` 语义。**进程**拥有地址空间（[ADR-0035](../adr/0035-ring3-batch-b-per-process-address-spaces.md) 的 per-process `CR3`）、已加载的 KEX 镜像与工作目录；**线程**拥有执行上下文（保存的 GPR、内核栈、用户栈、TCB）。没有 `fork`，因而没有写时复制、没有物理帧引用计数。加载器从 KEX 镜像创建一个进程，并从其 `entry_vaddr` 创建第一个线程。

### 7.2 静态子集（Batch C 接受哪些内容）

- Header：`type == KEX_TYPE_EXEC`，`flags` 含 `KEX_FLAG_STATIC`（用户程序还含 `KEX_FLAG_NO_EXEC_STACK`）。
- 段：`KEX_SEG_LOAD`（要求 `file_size <= mem_size`，超出部分清零作 BSS）与作为初始栈提示的 `KEX_SEG_STACK`。
- 目录：仅做扫描式兼容。未知 `type` 无 `KEX_DIR_FLAG_REQUIRED` 时跳过；带 `REQUIRED` 的未知类型则拒绝加载。
- 延后（若 `REQUIRED` 则拒绝，否则忽略）：`KEX_TYPE_DYN`/`KEX_TYPE_REL`、`KEX_SEG_TLS`/`KEX_SEG_INTERP`/`KEX_SEG_RO_AFTER_RELOC`，以及目录 `DYNAMIC`/`DYNSYM`/`STRTAB`/`RELOC`/`HASH`/`SIGNATURE`/`CAPABILITY`/`DEBUG_INFO`/`RESOURCES`/`METADATA`。

### 7.3 Matum 是唯一用户态源语言

用户程序用 Matum 编写，编码为 `KEX_ABI_CUSTOM`。Tatum 新增 KEX 后端（`tatum-link --target=kex`），负责输出头部、段表与原始代码/数据并计算 `header_crc32`。第 5 节的 GCC/Clang + `elf2kex.py` 路径不采用。另见 [technology-selection.md](../technology-selection.md)。

### 7.4 位置无关的 Matum 代码（本批不做加载器重定位）

Matum 生成纯 `rip` 相对寻址的 PIC（如同当前 ring-3 演示 blob 的 `lea rdi,[rip+disp]`），故加载器在 Batch C **不做重定位**。带 `KEX_DIR_RELOC` 目录且标记 `REQUIRED` 的镜像被拒绝。本批不置位 `KEX_FLAG_PIE`：进程加载到 `preferred_base`，因每个进程拥有独立地址空间（ADR-0035）而安全。

### 7.5 W^X 与 NX 是前置条件

为落实 KEX 的 W^X 与 `KEX_FLAG_NO_EXEC_STACK`，Batch C 在任何加载之前包含两项必须改动：

1. 在 `boot/loader.ttm` 中开启 `EFER.NXE`（目前只置位 `EFER.LME`）。
2. 扩展 `vmm_map_page` 的 `flags` 处理，支持 NX 位（PTE 第 63 位）。

用户映射变为：代码 `U/S + R`（可执行、不可写），数据与栈 `U/S + R/W + NX`（不可执行）。加载器拒绝任何同时含 `KEX_PERM_W` 与 `KEX_PERM_X` 的 `KEX_SEG_LOAD`（第 4.1 节）。

### 7.6 运行时桩（`crt0`）与内核/用户 ABI

每个 KEX 链接一小段 Matum + 汇编的 `_start` 桩，内核在 `entry_vaddr` 进入。桩读取初始用户栈、调用用户 `main`，并在 `main` 返回时调用 `exit`。固定两个契约：

1. **初始用户栈布局** —— 内核压入 `argc`、`argv`/`envp` 指针数组与 auxv 数组（`base_addr` = `preferred_base`、`entry_vaddr`、`page_size` = `1 << page_size_shift`、`tls_template` 延后），然后进入桩。
2. **系统调用 ABI** —— 系统调用号、参数与返回值的寄存器约定，与 Matum 调用约定对齐，通过薄封装（`sys_putstr`、`sys_exit`，…）暴露给用户代码。

### 7.7 `syscall`/`sysret` 快速路径

`int 0x80` 路径替换为 `syscall`/`sysret`：配置 `IA32_LSTAR`、`IA32_STAR`、`IA32_SFMASK` 并开启 `EFER.SCE`；内核自行保存/恢复用户寄存器。复用现有 `syscall_dispatch` 接口（`putstr`/`exit`）。

### 7.8 非目标（本迭代）

不做动态链接/共享库、不做 TLS/TCB 分配、不做 `SIGNATURE`/`CAPABILITY` 目录、不做 ASLR/PIE、不做 per-process 句柄表、不做 `BLOCKED` 状态。

## 8. 实现前需解决的待决事项

1. **头部大小。** 规范声明头部为「64 字节」（第 1 节图与 `KexHeader` 注释），但第 2.1 节字段求和为 72 字节（`0x48`）。在编写加载器与 Tatum 后端前需二选一，并相应更新 `seg_table_off`/`dir_table_off` 的调用方。
2. **`KexAbi` 没有头部字段。** `KEX_ABI_SYSV`/`KEX_ABI_CUSTOM` 枚举已定义，但 `KexHeader` 中并无 `abi` 成员，而 ADR-0036 要求记录 `KEX_ABI_CUSTOM`。实现前需分配编码位置（复用保留位/标志位，或经 minor 版本升级新增字段）。
