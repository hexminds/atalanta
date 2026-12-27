---
title: Atalanta 工具链能力现状
doc_id: REF-TOOLCHAIN
version: 0.2
status: Accepted
owner: funnyddq
last_reviewed: 2026-12-27
category: reference
source_of_truth: false
---

# Atalanta 工具链能力现状

> 本文盘点 Atalanta 构建工具链的**当前保留状态**：哪些路径仍在使用、哪些已关闭、默认链路是什么。它是 [operations.md](../operations.md) 与 [technology-selection.md](../technology-selection.md) 的能力总览补充；本文不承载运行数字（运行数字只写在 [development-status.md](../development-status.md)）。

## 1. 历史脉络

Atalanta 的构建工具链演进围绕「去掉 C 脚手架、统一到 Matum + Tatum」与「跨主机字节一致」两次变化：

| 阶段 | 历史 | 关键工具 |
| --- | --- | --- |
| ① C11 脚手架 | P1 阶段建立文档驱动框架和一个后被替代的 C11 CLI 脚手架 | `cl`、CMake、C11 |
| ② 单一 Matum + Tatum 构建 | 确立 `MBR → Stage2 loader → PE64 kernel` 引导契约，移除 C11 脚手架，统一到一个构建入口 | `matumc`、`tatum`、`tatum-link` |
| ③ 确定性构建与黄金镜像 | 引入字节级可复现镜像与 SHA256 黄金对比，锁定确定性 | `tools/build_os.py`、`tools/golden-images.sha256` |
| ④ 跨主机字节一致（已放弃） | 统一各主机到 MASM 后端 + Tatum `win64` 的方案被否决（ADR-0031 `Rejected`）；Matum ADR-0040 令 Linux 走 ELF64/SysV，跨主机字节一致不再追求 | —（方案已放弃） |

## 2. 能力保留状态总表

| 能力 | 状态 | 入口 | 依据 |
| --- | --- | --- | --- |
| `matumc` 编译内核 `.mtm` → `x64-freestanding` 对象 | 保留（唯一编译器） | `--target=x64-freestanding --entry kernel_main` | §3.1 |
| `matumc` 编译用户 KEX 静态镜像 | 保留 | `--format=kex --static` | §3.1 |
| `tatum` 汇编引导扇区（`-f bin`） | 保留 | `-f bin` | §3.2 |
| `tatum` 汇编内核桩 / 运行时桩（`-f win64`） | 保留 | `-f win64` | §3.2 |
| `tatum-link` 链接 `kernel.exe`（PE64） | 保留 | `--image-base 0x100000` | §3.3 |
| `tatum-link` 链接用户 KEX | 保留 | `--target=kex --image-base=0x8000000000` | §3.3 |
| Python 3 标准库构建驱动 | 保留 | `tools/build_os.py`（INV-05） | §3.4 |
| Bochs 启动烟测 | 保留（仅测试期） | `--run-gui` / 默认烟测 | §3.5 |
| C11 / CMake 脚手架 | **已关闭** | —（已删除） | §4 |

## 3. 各路径详述

### 3.1 Matum 编译器 `matumc`

[tools/build_os.py](../../tools/build_os.py) 是唯一构建入口，`matumc` 在其中承担两类编译。内核单元（`kernel/kernel.mtm`、`console.mtm`、`heap.mtm`、`ata.mtm`、`sha256.mtm`）以 `matumc --target=x64-freestanding --entry kernel_main -c <asm> -o <obj> <src>` 编译为 win64 对象，再交给 `tatum-link` 链接。用户 KEX fixture 有两种形态：简单静态 KEX 用 `matumc --target=x64-freestanding --format=kex --static --pie=no --no-relocations --entry=_start -c <asm> -o <kex> <src>`（如 `hello.kex`、`args.kex`）；运行时链 KEX 先以 `matumc --target=x64-freestanding --object-format=win64 -c <asm> -o <obj> <src>` 编译对象，再与 Atalanta 自有的 `user/runtime.ttm` 桩链接（如 `fileio`、`iotest`、`sleep`、`cap*`、`wc`/`head`/`tail`）。

### 3.2 Tatum 汇编器 `tatum`

Tatum 前端固定为 `lang`（[technology-selection.md](../technology-selection.md) 与 [ADR-0002](../adr/0002-first-kernel-boot-contract.md) 均记为 `lang` 前端语法；`preproc`/`asm` 前端未使用）。`build_os.py` 中 Tatum 直接承担：引导扇区 `tatum -f bin -o mbr.bin boot/mbr.ttm` 与 `tatum -f bin -o loader.bin boot/loader.ttm`；内核桩 `tatum -f win64 -o isr.obj kernel/isr.ttm`、`tatum -f win64 -o font.obj kernel/font.ttm`；用户运行时桩 `tatum -f win64 -o runtime.obj user/runtime.ttm`；以及生成对象 `hello_kex.obj`、`trust_anchors.obj`（均 `-f win64`）。

### 3.3 Tatum 链接器 `tatum-link`

内核链接：`tatum-link --image-base 0x100000 -e kernel_main -o kernel.exe <kernel objs> isr.obj font.obj hello_kex.obj trust_anchors.obj`，产出 PE64 内核（镜像基址 `0x100000`，与 [ADR-0002](../adr/0002-first-kernel-boot-contract.md) 的引导契约一致）。用户 KEX 链接：`tatum-link --target=kex --image-base=0x8000000000 -e _start -o <kex> <obj> runtime.obj`，产出带 `_start` 入口的静态 KEX v2 镜像（固定镜像基址 `0x8000000000`，无 ASLR）。

### 3.4 Python 3 标准库构建驱动

`tools/build_os.py` 只用 Python 3 标准库（INV-05），对每个工具（`matumc`、`tatum`、`tatum-link`、`bochs`）按三级顺序解析：环境变量覆盖（`MATUMC`/`MATUM_COMPILER`、`MATUM_TATUM`、`MATUM_TATUM_LINK`、`MATUM_BOCHS`）→ `PATH` → 兄弟仓库 `../matum` 与 `../tatum` 的多候选路径回退（含 `.exe` 与无扩展名、`build/`/`build-release/`、`bin/<Config>/` 等布局）。镜像打包与确定性（INV-08）由它负责：编译并注入全部 KEX fixture 后计算 SHA256 信任锚，链接 `kernel.exe`，再用 [fat32_format.py](../../tools/fat32_format.py) 打包 1.44 MiB 软盘与 64 MiB FAT32 根盘。

### 3.5 Bochs（仅测试期）

Bochs 是测试期外部工具，不是运行时依赖（[ADR-0002](../adr/0002-first-kernel-boot-contract.md)）。默认烟测通过 `0xE9` 调试端口与 COM1 断言开机后状态；`--run-gui` 启动 GUI，`--run-gui --persist` 跨启动保留 FAT32 根盘（[ADR-0012](../adr/0012-persistent-root-disk.md)）。Bochs 未安装时烟测跳过，`--build-only` 不跑烟测。

## 4. 已关闭路径：C11 / CMake 脚手架

早期 C11 + CMake/MSVC 的 CLI 脚手架已被**主动删除**，不作为构建路径：

- [ADR-0002](../adr/0002-first-kernel-boot-contract.md) §1：确立引导契约的同一批次中移除被替代的 C11 脚手架。
- [operations.md](../operations.md) §1：环境要求注明「former C11 scaffold and its CMake/C-compiler requirements have been removed (ADR-0002)」。
- [technology-selection.md](../technology-selection.md) §2：C11 / CMake as the kernel build 列为「Explicitly not used」。

结论：构建栈只依赖 Matum + Tatum + Python 3 标准库；C11/CMake 不再是能力项。

## 5. 默认链路一览

| 阶段 | 工具 | 参数 | 产物 |
| --- | --- | --- | --- |
| 引导扇区 | `tatum` | `-f bin` | `mbr.bin`、`loader.bin` |
| 内核桩 | `tatum` | `-f win64` | `isr.obj`、`font.obj` |
| 内核单元 | `matumc` | `--target=x64-freestanding --entry kernel_main` | `kernel.obj` 等 |
| 内核链接 | `tatum-link` | `--image-base 0x100000 -e kernel_main` | `kernel.exe`（PE64） |
| 用户 fixture | `matumc` + `tatum-link` | `--format=kex` / `--target=kex` | `*.kex` |
| 镜像打包 | `build_os.py` + `fat32_format.py` | 确定性 FAT32 | `atalanta-floppy.img`、`atalanta-root.img` |

确定性由 [ADR-0007](../adr/0007-golden-image-comparison.md) 的黄金镜像对比落地：`--check-golden` 对 [golden-images.sha256](../../tools/golden-images.sha256) 校验哈希，`--out DIR` 每次构建打印 sha256。

## 6. 未验证面

- 跨主机字节一致（NFR-04）已放弃并保持 `Deferred`：ADR-0031 标记为 `Rejected`，Matum ADR-0040 令 Linux `x64-freestanding` 走 ELF64/SysV（Tatum 原生 `#` 方言、`-f elf64`），各主机镜像合法地不同；确定性仅按平台保证（INV-08/NFR-01，Windows 实测），见 [ADR-0031](../adr/0031-cross-host-byte-identity-masm-tatum-win64.md)。
- 同一主机、同一目标平台、同一编译器版本的汇编输出保持确定（INV-08/NFR-01）；跨主机/目标格式不要求字节相同（Matum ADR-0040 的确定性口径）。
- GAS 后端不是字节一致性的对齐目标（留在 Matum 侧，见 ADR-0031）。
- CI 上的 Bochs 烟测在宿主时序抖动下不可靠，全量烟测目前仅在本地安静宿主运行。

## 7. 关联文档

- [operations.md](../operations.md) —— 环境要求、构建命令与工具链查找规则
- [technology-selection.md](../technology-selection.md) —— 工具链选型单一事实源
- [development-status.md](../development-status.md) —— 实测状态与黄金镜像哈希
- [ADR-0002](../adr/0002-first-kernel-boot-contract.md) —— 引导契约与 C11 脚手架移除
- [ADR-0003](../adr/0003-host-build-scope-windows-first.md) —— Windows 优先的宿主范围
- [ADR-0007](../adr/0007-golden-image-comparison.md) —— 黄金镜像对比
- [ADR-0031](../adr/0031-cross-host-byte-identity-masm-tatum-win64.md) —— 跨主机字节一致策略（`Rejected`）
