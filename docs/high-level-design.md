---
title: High-Level Design
doc_id: DESIGN
version: 0.47
status: Accepted
owner: funnyddq
last_reviewed: 2026-12-29
category: design
source_of_truth: true
---

# High-Level Design

> This file is the **single source of truth for layering, module duties, the boot chain and the kernel contract**. It is a design, not a byte-level implementation guide.

## 1. Layers

| Layer | Duty | Source |
| --- | --- | --- |
| Bootloader | Real-mode first-stage loader: locate the kernel on the boot floppy and jump to its entry point. | `boot/` (Matum or Tatum assembly) |
| Kernel | CPU and machine initialization: stack, GDT, mode switch, IDT, ISR and the console. | `kernel/` (Matum) |
| Console driver | VGA text-mode output: clear and write string. | `kernel/kernel.mtm` (Matum) |
| Block device driver | ATA PIO LBA28 read of 512-byte sectors from the ATA primary master, polled with a bounded timeout; errors panic with stable codes. | `kernel/kernel.mtm` (Matum) |
| FAT32 driver | Parse the full-disk FAT32 volume (BPB, FAT, clusters), resolve cluster chains, read files, create, overwrite, append and delete files (single-cluster and up to four clusters by allocating, linking, zero-padding and freeing clusters as needed), and read/write VFAT long file names (assemble and decode LFN entries to UTF-8, convert UTF-8 to UTF-16LE, generate short-name aliases, free LFN entries on delete) (ADR-0008, ADR-0010, ADR-0013, ADR-0014, ADR-0015, ADR-0017). | `kernel/kernel.mtm` (Matum) |
| VFS | A single mount of the FAT32 root directory at `/`; lists a directory, reads a file by name (long name preferred, 8.3 fallback) and creates, overwrites, appends to or deletes a file (up to four clusters). | `kernel/kernel.mtm` (Matum) |
| Debugger monitor | Interactive COM1 command loop entered on a debugger stop (`dbg`, `#BP`, `#DB`) with a fixed `DEBUG stop=<reason> rip=0x<hex>` / `dbg> ` contract; reads/writes identity-mapped memory and drives software breakpoints and single-step (ADR-0011). | `kernel/kernel.mtm` (Matum) |
| Heap allocator | Boundary-tag first-fit free list with immediate coalescing, 16-byte alignment and a reserved kernel-heap region grown on demand in 4 KiB PMM frames (ADR-0033). | `kernel/kernel.mtm` (Matum) |

Layers communicate only downward: the bootloader calls the kernel entry; the kernel calls the console; the VFS calls the FAT32 driver, which calls the block device driver. No layer reaches into a lower layer's private data.

## 2. Boot chain

1. The BIOS/emulator loads the first sector (boot sector) of the boot floppy at `0x7C00`.
2. The boot sector loads the Stage2 loader (LBA 1–4) and the PE64 kernel (LBA 5+) via BIOS `int 0x13 AH=0x02` CHS reads (one sector per call, C=80/H=2/S=18), then jumps to the loader at `0x7E00`.
3. The loader probes the E820 memory map, enables A20, builds a 4-level identity map of 0–16 MiB, enters long mode, maps the PE64 sections to image base `0x100000` and calls `kernel_main`.
4. The kernel takes over: it installs its own stack and IDT and initializes the console; the loader has already established the GDT and long mode.
5. The kernel's block driver reads the full-disk FAT32 volume from the ATA primary master (`ata0-master`, the data disk) and mounts it at `/`.

The boot medium (floppy) and the data medium (FAT32 disk) are separate; the exact floppy sector layout and addressing mode are fixed by ADR-0002, and the floppy-plus-disk split by ADR-0006.

## 3. Kernel contract (INV-07)

| Concern | Contract |
| --- | --- |
| Entry | The kernel exposes one documented entry symbol `kernel_main`; the loader calls it via the Win64 ABI with the boot-info pointer in `RCX`. |
| Handoff state | Long mode, identity-mapped 0–16 MiB, `RSP = 0x200000`, code selector `0x18`, data selector `0x10`; boot-info at physical `0x5000` (`e820_count` at offset 0, `reserved` at offset 4, E820 entries from offset 8; optional 32-byte `BootFbInfo` at offset `0x700` = `0x5700` with `magic = 0x46425631` `"FBV1"`, `width`, `height`, `pitch`, `bpp`, `reserved`, `phys_base`, or `magic = 0` for legacy VGA text fallback per ADR-0040). |
| Panic | A fatal fault stops the machine and prints the ADR-0004 protocol over COM1: a `PANIC code=<vec> desc=<name>` line, the 15 GPRs, `vec`/`err`/`rip`/`cs`/`rflags`, and `cr2` for `#PF`; the source location is `RIP` for now (INV-06). Storage errors reuse the same protocol with stable codes (`0x80` ATA, `0x81` FAT32), and runtime guard violations reuse it with stable code `0x90` (ADR-0009). |
| Console | The kernel owns the VGA text console; only the console driver writes video memory. |
| Root disk | The FAT32 data disk (ATA primary master) is mounted once at `/`; `/` is a naming convention, not POSIX — no inodes, permissions, symlinks or multi-mount. |
| Debugger | A debugger stop (`dbg` via `int3`, `#BP`, or `#DB` single-step) prints `DEBUG stop=<entry\|bp\|step> rip=0x<hex>` then `dbg> `; commands reply `OK` or `ERR <reason>`; the monitor never panics the machine (ADR-0011). |

## 4. Console driver

The console driver (`kernel/console.mtm` + `kernel/font.ttm`) owns both the VBE `1024x768x32bpp` linear framebuffer TUI (mapped supervisor-only `NX` at virtual `0x30000000` via `PD[384..387]`, ADR-0040) and the legacy `0xB8000` 80x25 VGA text fallback (FR-04, FR-36), while keeping COM1 (`0x3F8`) plain text:

- `fb_init` activates the 128x48 TrueColor grid with an embedded 8x16 ASCII font (`kernel/font.ttm`), a table-driven warm dark palette (INV-03), a 128x48 cell cache for change-only blitting, and four regions: fixed header bar (row 0), 42-row scrollable viewport (rows 2..43, welcome card on boot), fixed bottom input box (row 45) and fixed footer status bar (row 47).
- `vga_clear` clears the scrollable viewport and redraws dividers/chrome (or clears `0xB8000` in text fallback).
- `vga_putc` writes to the viewport, wrapping at column 128 and scrolling only rows 2..43 (or 80x25 in text fallback).

## 5. Build pipeline

```text
boot/mbr.ttm     --tatum -f bin-->              mbr.bin     (floppy LBA 0)
boot/loader.ttm  --tatum -f bin-->              loader.bin  (floppy LBA 1-4)
kernel/isr.ttm   --tatum -f win64-->            isr.obj
kernel/kernel.mtm --matumc x64-freestanding-->  kernel.obj
kernel/sha256.mtm --matumc x64-freestanding-->  sha256.obj
user KEX fixtures --compile + inject all dirs--> final .kex bytes --hashlib.sha256--> generated trust_anchors.ttm --tatum -f win64--> trust_anchors.obj
kernel.obj + console.obj + heap.obj + ata.obj + sha256.obj + isr.obj + font.obj + hello_kex.obj + trust_anchors.obj --tatum-link--> kernel.exe (PE64, image base 0x100000, floppy LBA 5+)
pack_floppy                                     --> atalanta-floppy.img (1.44 MiB boot floppy)
fat32_format.format_fat32()                     --> atalanta-root.img (64 MiB full-disk FAT32)
```

The pipeline is driven by `tools/build_os.py`. Outputs are reproducible: the same sources produce a byte-identical `atalanta-floppy.img` and `atalanta-root.img` (INV-08); the FAT32 formatter is Python-stdlib only and deterministic.

The same entry point owns the interactive Bochs launcher (`--run-gui`): each launch boots from a per-launch floppy copy under `dist/`, and the FAT32 root disk is either a per-launch copy removed on exit (default) or, with `--persist` (ADR-0012), the fixed `atalanta-persist-root.img` that is created on first use and reused across launches.

## 6. Module duties

| Module | One responsibility |
| --- | --- |
| Bootloader | Load and jump. It owns no kernel policy. |
| Kernel entry | Machine state that must exist before any kernel code runs. |
| IDT/ISR | Descriptor table and the minimal return-safe handler. |
| Console | VGA framebuffer ownership and text output plus the COM1 serial driver; the capture-aware `kputc`/`kputs` formatting layer stays in the core. Implementation: `kernel/console.mtm` (serial + VGA) and `kernel/kernel.mtm` (capture/direct output) (§7). |
| Block device driver | 512-byte sector reads and writes from the ATA primary master (`kernel/ata.mtm`); owns no state or filesystem policy (`g_ata_buf` is the core FAT32/VFS sector buffer). |
| FAT32 driver | Volume parse, file reads, single-cluster creation, in-place single-cluster overwrite, single-cluster append, delete (cluster-chain free), multi-cluster create/overwrite/append up to four clusters (chain link/extend/free), VFAT LFN read/write (assemble/decode LFN entries, UTF-8 <-> UTF-16LE conversion, short-alias generation, LFN delete) and component-wise directory lookup/create/remove (`fat32_find_in`, `fat32_mkdir`, `fat32_rmdir`); owns no path policy. |
| VFS | The single `/` mount, absolute/relative path resolution by name (long name preferred, 8.3 fallback) (`vfs_resolve_path`, kernel-global `g_cwd_cluster`) and create-overwrite-append-or-delete of a file plus directory create/enter/remove; owns no on-disk format. |
| Debugger monitor | The `dbg>` loop over COM1: parses commands, reads/writes identity-mapped memory, manages the 8-entry software breakpoint table and single-step; owns no panic policy. |
| Heap allocator | `heap_init`/`kmalloc`/`kfree` in `kernel/heap.mtm`: 16-byte-aligned first-fit allocation over a boundary-tag free list (16-byte header + 8-byte footer), immediate forward/backward coalescing, 4 KiB PMM-backed arena growth and a null return on OOM; owns no path or filesystem policy. |
| Syscall gate / user mode | The ring-3 privilege boundary: a 104-byte TSS whose `RSP0` points at the thread's kernel stack, a GDT ordered for SYSRET, and the `syscall`/`sysret` entry and return. The dispatcher handles `putstr`/`exit` keyed by RAX; the DPL-3 interrupt gate remains available during transition (§33). |
| VMM / per-process address spaces | Per-process page tables and CR3 switching: `vmm_new_table`/`vmm_free_table` allocate/release a private 4-level table per ring-3 task (`PML4[0] = 0x91003` shares the supervisor-only kernel identity map and heap arena, `PML4[1]` maps only that task's own `U/S` user code/stack as 4 KiB pages), `vmm_map_page`/`vmm_unmap_page`/`vmm_lookup_pte` take a `root` CR3 and stop hardcoding `0x90000`, and the scheduler loads the incoming task's `CR3` and `TSS.RSP0` on every switch; owns the ring-3 isolation boundary (ADR-0035). |
| Process/thread model | The Windows NT `CreateProcess`/`CreateThread` split: a fixed 4-slot process table (address space `CR3`, image frames, working directory) and a fixed 8-slot thread table (saved-context frame, kernel stack and user context); the scheduler round-robins threads, reloads `CR3` only when the next thread belongs to a different process and writes `TSS.RSP0` per thread; the last thread's exit tears down its process (page table + image frames); `EFER.NXE` plus the NX PTE bit enforce W^X (code `U/S + R`, data/stack `U/S + R/W + NX`); owns the process/thread ownership and teardown policy (ADR-0036, §32). |
| Static KEX loader | Validates KEX v2 load views, maps process-owned frames and builds the initial crt0 stack with real `argc`/`argv`; loads the embedded `hello` image (`spawn`) or a bounded (≤ 256 KiB) FAT32 `/bin/*.kex` file read through `vfs_read_file_alloc` (`start`). Built by Matum and Tatum (§33). |

## 7. Host build (Windows-first)

The build entry point runs on Windows and produces the same image across repeated builds (INV-08). The Linux/macOS host targets remain deferred (ADR-0003); when they land they target ELF64/SysV per Matum ADR-0040, so cross-host byte-identity (NFR-04) is not pursued and per-host images may legitimately differ (ADR-0031 `Rejected`). Platform-specific behavior is isolated in the build entry point, not in the kernel sources.

The kernel is compiled as four Matum translation units — `kernel/kernel.mtm` (core: console capture/formatting, IDT/PIC, keyboard, PMM/VMM, KEX, FAT32/VFS, shell, scheduler, `kernel_main`), `kernel/console.mtm` (COM1 serial + VGA text driver), `kernel/heap.mtm` (kernel heap allocator) and `kernel/ata.mtm` (ATA PIO block driver) — each with `matumc --target=x64-freestanding --entry kernel_main` into its own COFF object (`TC-041 / E1`). `tatum-link` links `kernel.obj console.obj heap.obj ata.obj isr.obj hello_kex.obj` in that fixed order into the PE64 kernel. Matum's C frontend exposes cross-unit calls only through functions: the defining unit marks an entry point `export unsafe function ...` (COFF `PUBLIC`) and the caller declares `extern function ...`; the parser has no `extern` variable declaration, so each unit owns file-local globals and passes state through exported functions. Sharing an object-level ABI keeps the runtime contract of each module row in §6 unchanged.

## 8. Decided by ADR-0002

- Boot image format and sector layout: flat boot image, boot sector@LBA0, loader@LBA1–4, PE64@LBA5+.
- Initial mode: 64-bit long mode with a 4-level identity map of 0–16 MiB.
- Bootloader language: Tatum assembly (NASM syntax) for both the boot sector and the Stage2 loader.

The full contract, including the handoff state and the Bochs verification harness, is in [`adr/0002-first-kernel-boot-contract.md`](adr/0002-first-kernel-boot-contract.md).

## 9. Decided by ADR-0006

- Boot medium: a raw 1.44 MiB floppy (`atalanta-floppy.img`) that is **not** FAT12-formatted; the kernel is loaded raw.
- Data medium: a separate full-disk FAT32 volume (`atalanta-root.img`, "superfloppy") on the ATA primary master.
- Block driver: ATA PIO, LBA28, polled, no IRQ14.
- FAT32 driver: read-only first — mount, list a directory, read a file; write/delete/LFN deferred.
- VFS: a single mount at `/`; `/` is a naming convention, not POSIX.
- Build: two deterministic images; Bochs boots `floppya` with `ata0-master` attached and `boot: floppy`.

The full decision is in [`adr/0006-floppy-boot-fat32-root.md`](adr/0006-floppy-boot-fat32-root.md).

## 10. Decided by ADR-0008

- Shell: `>` redirects a command's stdout into a 4096-byte capture buffer and creates a new file on the FAT32 volume; a name that already exists is rejected with `write: file exists`.
- Block driver: `ata_write_sector` mirrors the read path with the ATA `WRITE SECTORS` (`0x30`) command; a new `outw` port primitive backs the 16-bit data writes.
- FAT32 driver: minimal single-cluster create — allocate one free cluster, mark it end-of-chain in both FAT copies (preserving the top 4 entry bits), zero-fill the cluster, write the content and write a free 8.3 directory entry; overwrite/delete/LFN/subdirectories/multi-cluster remain deferred.
- Determinism: runtime writes are confined to the per-boot disk copy, so the build-time image sha256 stays fixed (INV-08).

The full decision is in [`adr/0008-writable-fat32-shell-redirect.md`](adr/0008-writable-fat32-shell-redirect.md).

## 11. Decided by ADR-0009

- Guard primitive: `guard(cond, desc)` in `kernel/kernel.mtm` reports `PANIC code=0x90 desc=<desc>` in the ADR-0004 panic shape and halts when `cond == 0`; it reuses the existing console helpers and `cpu_halt_loop` with no external runtime (INV-05).
- Guarded invariants: the shell command-byte append (`g_cmd_len < 128` before indexing `g_cmd`), the PMM bitmap scan (`frame < g_pmm_total_frames` inside `pmm_alloc_page`) and the FAT32 root-directory-entry offset (`ent_off + 32 <= 512` in `fat32_find_free_dir_entry`). Existing silent-truncation behavior (output capture at 4096 bytes) is unchanged.
- Test hook: the `santest` shell command calls `guard(0, "santest")`; the `sanity_guard` boot-smoke check asserts `PANIC code=144 desc=santest` over COM1.
- Non-goal: compiler-emitted instrumentation and a stack canary are deferred until Matum gains an instrumentation pass.

The full decision is in [`adr/0009-kernel-runtime-guards.md`](adr/0009-kernel-runtime-guards.md).

## 12. Decided by ADR-0010

- Shell: `>` creates a new file or overwrites an existing single-cluster 8.3 file in place, printing `write ok` for both; fixed failure messages `write: file too large` (multi-cluster or oversized target), `write: not a file` (directory/non-regular entry) and `write: no space` (create cannot allocate) replace the retired `write: file exists`.
- FAT32 driver: `fat32_write_file` owns create-versus-overwrite dispatch with result codes (`0` created, `1` overwritten, `2` too large, `3` not a file, `4` no space); `fat32_find` records the matched directory entry (lba, offset, attribute); overwrite rewrites the existing cluster with a zero-padded tail and updates only the directory-entry size field, leaving the cluster and its end-of-chain FAT entry unchanged (no FAT write).
- Fixture: `tools/fat32_format.py` seeds a deterministic two-cluster `BIG.TXT` (chain 4 -> 5, 5000 bytes); the boot smoke test reads it across the chain and asserts that overwriting it is rejected without changing its bytes.

The full decision is in [`adr/0010-fat32-overwrite.md`](adr/0010-fat32-overwrite.md).

## 13. Decided by ADR-0012

- Launcher: `tools/build_os.py --run-gui --persist` keeps the FAT32 root disk at `<out_dir>/atalanta-persist-root.img` (`out_dir` = `--out DIR` or `dist/`); the first persistent launch creates it from the deterministic root template, later launches reuse it untouched after a size check against the template (mismatch prints `[error] ... delete it to reformat` and exits 2), and Bochs exit never deletes it. Without `--persist` the existing per-launch copy behavior is unchanged; `--persist` without `--run-gui` exits 2.
- Helpers: `prepare_gui_disks` / `cleanup_gui_disks` in `tools/build_os.py` own the disk lifecycle; the boot floppy stays a per-launch copy because it carries the freshly built kernel; `--run-gui --persist` keeps files across runs; deleting `atalanta-persist-root.img` is the reformat action; concurrent instances rely on Bochs's exclusive lock (BUG-001).
- Verification: the non-Bochs `persist_disk` check runs in the default build flow (16 checks default, 17 with `--check-golden`, 3 with `--build-only --check-golden`); golden image hashes are unchanged because runtime state never touches build outputs.

The full decision is in [`adr/0012-persistent-root-disk.md`](adr/0012-persistent-root-disk.md).

## 14. Decided by ADR-0011

- Debugger monitor: a polled COM1 command loop entered on a debugger stop — the shell `dbg` command (via `trigger_int3`), `#BP` (vector 3) or `#DB` (vector 1, single-step) — prints `DEBUG stop=<entry|bp|step> rip=0x<hex>` then `dbg> `; commands reply `OK` or `ERR <reason>` and `halt` stops the machine with `System halted.`.
- Trap-frame stops: `isr_dispatch` branches vectors 1 and 3 into the monitor instead of the panic path, leaving all other vectors unchanged (INV-06); `#BP` matches `rip - 1` against an 8-entry software-breakpoint table, restores the saved byte and rewinds `rip`; `#DB` clears TF before stopping.
- Commands: `regs`, `x`/`w` (memory read/write range-checked to the 16 MiB identity map `[0x00000000, 0x01000000)`), `bp`/`bc`/`bl` (set/clear/list software breakpoints), `si` (set TF and resume), `c` (continue, re-patching active breakpoints and single-stepping over one at the stop address) and `help`.
- Non-goals: no register writes, no port I/O commands, no symbol table, no hardware breakpoints (DR0–DR3) and no stop-on-panic (ADR-0011 §4).
- Boot-contract consequence: the debugger grows the PE64 kernel image past the previous fixed MBR load window, so the fixed sector-count cap is removed entirely — the MBR now loads the kernel by a sector count patched into the boot sector from the kernel's actual size (ADR-0002 revision 0.4); the only remaining bounds are physical (the floppy kernel area LBA 5..2879 and the raw load region `0x10000`..`0x90000`).

The full decision is in [`adr/0011-interactive-debugger.md`](adr/0011-interactive-debugger.md).

## 15. Decided by ADR-0013

- Shell: `>>` appends a command's captured stdout to the end of an existing single-cluster 8.3 regular file and prints `append ok`; fixed failure messages are `append: no such file` (name absent), `append: file too large` (multi-cluster chain or the append would exceed one cluster) and `append: not a file` (directory or otherwise non-regular entry). `>` remains the create/overwrite path, so `>>` never creates or allocates a cluster.
- FAT32 driver: `fat32_append_file(name11, content, size)` returns `0` appended, `2` too large, `3` not a file, `4` no such file; it runs `fat32_find` first and rejects before any write, then overlays `content` at byte offset `g_fat32_file_size` of the existing cluster sector by sector (read sector, copy the overlapping append bytes, write back; prior bytes untouched, no zero-padding) and updates only the directory-entry size field (offset +28) through one read-modify-write of the entry sector — the cluster number and its end-of-chain FAT entry stay unchanged, so no FAT write and no allocation happen.
- Fixture: no new fixture — the two-cluster `BIG.TXT` exercises the `append: file too large` rejection, and `HELLO.TXT` plus a `>`-created file exercise successful append; the root image is unchanged, only the floppy hash is regenerated (INV-08).
- Verification: the `fat32_append` boot check (inside the Boot 6 FAT32 round) asserts `append ok`, the original+appended `cat` output and the two rejection messages; the default build flow now runs 17 checks (18 with `--check-golden`).

The full decision is in [`adr/0013-fat32-append.md`](adr/0013-fat32-append.md).

## 16. Decided by ADR-0014

- Shell: `rm /NAME` deletes an existing single-cluster or multi-cluster 8.3 regular file and prints `rm ok`; fixed messages are `rm: no such file` (name absent), `rm: not a file` (directory or otherwise non-regular entry) and `rm: missing path` (no path). `rm` completes the CRUD surface (create `>`, read `ls`/`cat`, update `>`/`>>`, delete `rm`).
- FAT32 driver: `fat32_delete_file(name11)` returns `0` deleted, `1` no such file, `2` not a regular file; it runs `fat32_find` first and rejects a missing name or a non-regular entry (first cluster below 2, or `attr & 0x18`) before any write, then frees the whole cluster chain — `next = fat32_next_cluster(cur)`, `fat32_write_fat_entry(cur, 0)`, `cur = next`, while `2 <= cur < 0x0FFFFFF8` — updating both FAT copies, and tags the matched directory entry free by setting its first byte to `0xE5` through one read-modify-write of the entry sector. The FSInfo free-count/next-free are left untouched (the kernel allocates by linear FAT scan and never reads FSInfo, ADR-0008).
- Fixture: no new fixture — the two-cluster `BIG.TXT` exercises the multi-cluster delete, and a `>`-created single-cluster file exercises the single-cluster delete; the root image is unchanged, only the floppy hash is regenerated (INV-08).
- Verification: the `fat32_delete` boot check (inside the Boot 6 FAT32 round) asserts `rm ok` (twice), `cat: file not found` for both deleted files, `rm: no such file` and a follow-up create/read-back; the default build flow now runs 18 checks (19 with `--check-golden`).

The full decision is in [`adr/0014-fat32-delete.md`](adr/0014-fat32-delete.md).

## 17. Decided by ADR-0015

- Shell: the capture buffer `g_capture_buf` grows to four clusters (`u8[16384]`, `MAX_CAPTURE`) and `kputc` caps capture at 16384 bytes; the new `emit <n>` command prints exactly `n` bytes (0 ≤ `n` ≤ 65535) of the repeating 16-byte pattern `0123456789ABCDEF` with no trailing newline (`emit: bad count` on a missing or non-numeric count) and is added to the `help` list.
- FAT32 driver: `fat32_write_file` generalizes create-or-overwrite to multi-cluster chains — allocate and link `ceil(size / cluster_bytes)` clusters for a new name (freeing them all and returning `4` on allocation failure), and for an existing regular file shrink (unlink and free the excess tail, set the new last cluster to `0x0FFFFFF8`) or grow (allocate and link first, free only the new tail on failure and return `4`) before writing `size` bytes across the chain and updating the directory-entry size field through `g_fat32_found_lba`/`g_fat32_found_off`; result codes stay `0`/`1`/`2`/`3`/`4`. `fat32_append_file` generalizes append — `new_size = g_fat32_file_size + size`, return `2` if `new_size > MAX_CAPTURE`, extend the chain the same way (new result code `5` no space on allocation failure), overlay `content` at offset `g_fat32_file_size` sector by sector and update the size field. The shell maps `5` to the new stable message `append: no space`.
- Fixture: no new fixture — the existing two-cluster `BIG.TXT` becomes the multi-cluster overwrite/append target and `emit` generates the test content at runtime, so the root image stays byte-identical (INV-02/INV-08); only the floppy hash is regenerated.
- Verification: a new `fat32_multicluster` boot check (inside the Boot 6 FAT32 round) asserts `emit 5000 > /MULTI.TXT` (`write ok` + two-cluster read-back), `echo tiny > /BIG.TXT` (overwrite-shrink), `emit 16000 > /BIG.TXT` (overwrite-grow to four clusters), `emit 500 >> /BIG.TXT` (`append: file too large` with unchanged bytes) and `emit 3200 >> /MULTI.TXT` (`append ok` across a cluster boundary); `fat32_overwrite`/`fat32_append` are updated in place because the two-cluster `BIG.TXT` is now writable. The default build flow now runs 19 checks (20 with `--check-golden`).

The full decision is in [`adr/0015-writable-multicluster-fat32.md`](adr/0015-writable-multicluster-fat32.md).

## 18. Decided by ADR-0016

- Current directory: a kernel-global `g_cwd_cluster: u32` starts at the root cluster; an absolute path (leading `/`) resolves from the root, a relative path from `g_cwd_cluster`. There are no processes, so one global cwd suffices.
- On-disk directories: a directory is a cluster chain of 32-byte entries like the root; its first two entries are `.` (own cluster) and `..` (parent cluster), both attribute `0x10`. `mkdir` allocates one cluster, writes the dot entries and writes a `0x10` entry in the resolved parent.
- Path resolution: `vfs_resolve_path(path, want_dir)` splits on `/`, skips empty components and `.`, and walks each component with `fat32_find_in(dir_cluster, name)`; a `..` component reads the current directory's `..` entry. The directory primitives (`fat32_find`, `vfs_list`, `fat32_find_free_dir_entry` and the delete/write/append entry location) are generalized to take a `dir_cluster`, so root callers are unchanged.
- Shell commands: `mkdir <path>` prints `mkdir ok` (rejections `mkdir: already exists`, `mkdir: no space`, `mkdir: no such directory`, `mkdir: missing path`); `cd <path>`/`cd`/`cd /`/`cd ..` sets `g_cwd_cluster` silently (`cd: no such directory` on failure); `rmdir <path>` prints `rmdir ok` (rejections `rmdir: not empty`, `rmdir: no such directory`, `rmdir: not a directory`, `rmdir: missing path`); removing the root or the current directory prints `rmdir: cannot remove`.
- Nested paths: `ls [path]`, `cat <path>`, `rm <path>` and `>`/`>>` to `<path>` resolve through `vfs_resolve_path`; `rm` on a directory stays `rm: not a file`. Root-level single-component messages are preserved.

The full decision is in [`adr/0016-fat32-subdirectories.md`](adr/0016-fat32-subdirectories.md).

## 19. Decided by ADR-0017

- Encoding model: kernel filenames are UTF-8 byte strings; on disk, VFAT LFN entries store UTF-16LE, converted at the directory-entry boundary (BMP code points map to 1-3 UTF-8 bytes, non-BMP use surrogate pairs). No other codepage is supported.
- Read path: directory iteration assembles the LFN entries preceding each short entry — the sequence byte (bit `0x40` marks the last entry, stored first), 13 UTF-16LE code units per entry and the checksum at offset 13 — and accepts the assembled name only when its checksum matches the following short entry; otherwise it falls back to the 8.3 name. `fat32_print_name`, `fat32_find` and path resolution display and match the long name first.
- Write path: `>`/`>>`/`mkdir` write the LFN entries, a generated short alias and the checksum. The alias follows the MS convention — uppercase the ASCII subset, strip the characters `" * / : < > ? \ |`, split at the last dot, keep up to 6 base characters + `~N` and up to 3 extension characters, increment `N` to avoid a collision, and drop non-ASCII characters. A name that already fits 8.3 is written as before (short entry only).
- Case sensitivity: long-name matching is case-sensitive (byte-wise UTF-8); the short entry stores the uppercased alias and is matched byte-wise as before; no case folding is applied.
- Delete: `rm`/`rmdir` free the LFN entries preceding the short entry (tag them `0xE5`) together with the short entry, leaving no dangling LFN entries.
- Allocation: a name needing N LFN entries makes `fat32_find_free_dir_entry` locate N+1 contiguous free entries (N LFN + 1 short) instead of a single slot.
- Fixture and tests: `tools/fat32_format.py` seeds a long-named fixture so the read path is verified against a reference implementation; the boot smoke test adds `fat32_lfn_read`/`fat32_lfn_write`/`fat32_lfn_delete` checks that list, read, create, overwrite, append and delete long names at runtime. The root image and its golden hash regenerate.

The full decision is in [`adr/0017-fat32-long-file-names.md`](adr/0017-fat32-long-file-names.md).

## 20. Decided by ADR-0018

- Operator: the shell gains a single-stage `|` operator that feeds one command's captured stdout to a second command's stdin; `cat` with no path is the sole stdin consumer.
- Parse: `shell_exec` scans the trimmed line for `|` (124) and `>` (62). If both are present, or if there is more than one `|`, it prints `pipeline: unsupported` and stops; a single `|` with an empty left or right side prints `pipeline: missing command`. Otherwise the `|` splits the line into a left and a right command.
- Flow: the left command runs with `g_capture = 1`, accumulating its stdout in `g_capture_buf` (the same buffer `>` uses); the buffer is then promoted to stdin by setting `g_stdin_len = g_capture_len` and `g_stdin_active = 1`; the right command runs with `g_capture = 0` so its stdout reaches the console; after it returns, `g_stdin_active` is reset to `0`. Two new globals (`g_stdin_active`, `g_stdin_len`) name the stdin state; the buffer itself is the existing `g_capture_buf` (single-buffer reuse, since the right side never re-enters capture in this slice).
- Consumer: `cmd_cat` with no path echoes `g_capture_buf[0..g_stdin_len)` to the console when `g_stdin_active != 0`; otherwise it keeps printing `cat: missing path`. `cat <path>` is unchanged.
- Scope excluded (deferred): chained `|`, `|` composed with `>`/`>>`, and any stdin consumer other than bare `cat`.

The full decision is in [`adr/0018-shell-pipeline.md`](adr/0018-shell-pipeline.md).

## 21. Decided by ADR-0019

- Operator: the shell gains a chained `|` operator that composes any number of stages left-to-right, plus a `>`/`>>` redirection on the final stage (POSIX semantics); `cat` with no path is the sole stdin consumer.
- Parse: `shell_exec` splits the trimmed line on `|` (124) into N stages. An empty stage prints `pipeline: missing command`; a `>` (62) in any non-final stage prints `pipeline: unsupported`; `>`/`>>` is recognized only in the final stage. A line with no `|` keeps the existing `>`/`>>` path unchanged.
- Flow (double-buffer hand-off): stages run sequentially; every non-final stage runs with `g_capture = 1`, and between stages the shell copies `g_capture_buf[0..g_capture_len)` into the new `g_stdin_buf[16384]` and sets `g_stdin_len`/`g_stdin_active`; the final stage runs with `g_capture = 0` (console) or, when `>`/`>>` is present, with `g_capture = 1` into `g_capture_buf` and the existing `fat32_write_file`/`fat32_append_file` path. `g_stdin_active` is reset after the chain.
- Consumer: `cmd_cat` with no path echoes `g_stdin_buf[0..g_stdin_len)` to the console when `g_stdin_active != 0`; otherwise it keeps printing `cat: missing path`. `cat <path>` is unchanged.
- Scope excluded (deferred): additional stdin consumers (`wc`/`head`/`tail`), `>`/`>>` in a non-final stage, and a general streaming stdin abstraction.

The full decision is in [`adr/0019-shell-chained-pipeline.md`](adr/0019-shell-chained-pipeline.md).

## 22. Decided by ADR-0020

- Commands: the shell gains three stdin consumers `wc`, `head` and `tail`, each accepting an optional path. With a path they walk the FAT32 cluster chain (the same read as `cmd_cat`, bounded by 16384 bytes); with no path and piped stdin (`g_stdin_active != 0`) they read `g_stdin_buf[0..g_stdin_len)`; with no path and no pipe they print `<cmd>: missing input`; a missing or non-regular path prints `<cmd>: file not found`.
- `wc`: prints `<lines> <words> <bytes>\n` (decimal, single spaces) where a line is a `\n` (10), a word is a maximal run of non-whitespace (space/tab/newline), and the byte count is the input length. `wc` and `head` stream the file cluster by cluster (no second buffer); `tail` buffers the whole input into the reused `g_stdin_buf` and emits the last 10 lines verbatim.
- `head`/`tail`: print the first/last 10 lines verbatim (no count flag); fewer than 10 lines prints the whole input.
- Output: all three emit through `kputc`, so they compose with the existing `|` operator and `>`/`>>` through the unchanged capture path.
- Scope excluded (deferred): `>`/`>>` in a non-final stage and a general streaming stdin abstraction.

The full decision is in [`adr/0020-shell-stdin-consumers.md`](adr/0020-shell-stdin-consumers.md).

## 23. Decided by ADR-0021

- Operator: non-final `>`/`>>` redirection is now honored with POSIX semantics — `a > f | b` redirects `a`'s stdout to file `f` and feeds empty (zero-byte) stdin to `b`, and `a >> f | b` appends. The stable `pipeline: unsupported` message is retired (no trigger remains); `pipeline: missing command` and the existing `>`/`>>` messages are unchanged.
- Parse/flow: `shell_exec` no longer rejects `>` (62) in a non-final stage. A non-final stage carrying `>` runs the existing `shell_exec_one()` redirection path (capture the stage's stdout, then `fat32_write_file`/`fat32_append_file`, printing `write ok`/`append ok`/stable messages to the console) and then sets `g_stdin_len = 0; g_stdin_active = 1` so the next stage reads EOF; a non-final stage without `>` keeps the existing capture + double-buffer hand-off. The final stage and a bare `>`/`>>` are unchanged.
- Streaming stdin source: a single `stdin_getc()` byte-reader returns the next byte (0..255) or `-1` (EOF) from a source selector (none, buffer, or file). The buffer source indexes `g_stdin_buf`; the file source walks the FAT32 cluster chain through `g_ata_buf` (no second full-size buffer). `cmd_cat`/`cmd_wc`/`cmd_head`/`cmd_tail` consume through it, replacing each command's dual file-vs-buffer branch with one read path.
- Bounds: `cat`/`wc`/`head` keep reading the whole file; `tail` keeps its 16384-byte buffer cap. There is no observable output change for any existing `shell_pipeline` or `stdin_consumers` case.

The full decision is in [`adr/0021-shell-pipeline-completion.md`](adr/0021-shell-pipeline-completion.md).

## 24. Decided by ADR-0022

- Naming: the interactive shell is named **Hermes**; the boot banner and `info` still report `Matum x64 OS` (the shell name is not the OS name). The prompt is `root@hermes: ` + current path + ` #`, i.e. `root@hermes: /home/root #` at the default working directory and `root@hermes: /SUB #` after `cd /SUB` (ADR-0023 changed the prompt marker from `Hermes ` to `root `; ADR-0024 changed it to the `root@hermes: ` + path + ` #` form and moved the default working directory to `/home/root`).
- Variables: PowerShell-style `$name` syntax with a deliberately minimal, kernel-owned set. Built-ins are `$PWD` (current path) and the read-only `$env:` namespace, which exposes only three fixed entries the kernel itself knows from boot — `$env:OS` (`Matum x64 OS`), `$env:ARCH` (`x64`), `$env:SHELL` (`Hermes`). There is no `$PSVersionTable`, `$?`, `$LASTEXITCODE`, `$null`, no mutable environment, no inheritance, and no `$env:PATH`/`$env:HOME`.
- Assignment: `$name = "value"` (double-quoted string, empty allowed), `$name = 1` (a bare non-empty decimal literal) or `$name = $other` (a `$`-prefixed variable reference — `$other`, `$PWD` or `$env:NAME` — resolved like `shell_expand` and copied verbatim) stores a user variable (silent on success); an undefined reference prints `var: not found`, and any other right-hand side prints `set: expected quoted value`. Assigning to `$PWD` or any `$env:` name prints `set: read-only`. The user variable table is a fixed 16-entry table; a 17th distinct variable prints `var: table full`.
- Expansion: a `shell_preprocess()` pass runs before dispatch and expands every `$name` and `$env:NAME` reference into a second command buffer (`g_cmd2`). `$PWD` expands to the current path; an undefined variable or unknown `$env:` name prints `var: not found` and the line is not executed.
- Path tracking: `cd` (and the boot-time default to `/home/root`) maintain the `g_cwd_path` string; `cwd_apply()` keeps it in sync after a successful `cd`. Two new commands — `pwd` (prints the current path) and `exit` (prints `System halted.` then halts) — are added to the dispatch table and to the `help` output.

The full decision is in [`adr/0022-shell-variables-hermes-prompt.md`](adr/0022-shell-variables-hermes-prompt.md).

## 25. Decided by ADR-0026

- Model: preemptive round-robin scheduling over a fixed table of at most 8 kernel tasks (ring 0, shared identity-mapped address space). Task 0 is the main/shell task and always exists; there is no user mode, no TSS, no per-task address space and no blocking state in this phase.
- Tick: the 8253 PIT channel 0 is programmed in mode 3 with divisor 11932 (~100 Hz); IRQ0 is unmasked and dispatched through IDT vector 0x20 to `isr_irq0_stub`. Each tick saves the current task's `rsp`, sends EOI, advances the round-robin cursor over `RUNNABLE` slots and returns the next task's `rsp` in `rax`; the stub then swaps `rsp` and restores the registers.
- Task table and stacks: each of the 8 slots holds a used flag, a name, a saved `rsp` and a 4 KiB stack page from `pmm_alloc_page`. Task 0 keeps the boot stack; its `rsp` is captured lazily on the first tick that switches away from it. `kill` frees the stack page back to the allocator and marks the slot free.
- Context switch: `isr_irq0_stub` saves the 15 GPRs, calls the scheduler, swaps `rsp` to the returned value, restores the 15 GPRs and `iretq`. A fresh task stack is pre-seeded with 15 zero GPRs plus the full 64-bit `iretq` frame — `rip` (the entry function), `cs` (0x18), `rflags` (0x202), `rsp` (the stack top) and `ss` (0x10) — because in 64-bit mode `iretq` always pops five qwords even at the same privilege level.
- Shell surface: `spawn <name>` prints `spawn ok id=<n>`, `spawn: missing name`, `spawn: bad name` or `spawn: table full`; `ps` prints one `<id> <name> <running|runnable>` line per non-free slot; `kill <id>` prints `kill ok` or `kill: bad id` and frees the slot. The demo tasks are `worker` (prints `worker 0`..`worker 4`, then idles) and `busy` (spins silently). The `help` list is extended with `spawn`/`ps`/`kill`.

The full decision is in [`adr/0026-kernel-multitasking-round-robin.md`](adr/0026-kernel-multitasking-round-robin.md).

## 26. Decided by ADR-0027

- Tab mapping: the PS/2 scancode 0x0F (Tab) maps to ASCII 9 in `scancode_to_ascii`; it is a completion request, never a literal character, and the line editor (`shell_loop`) dispatches ASCII 9 to `shell_tab_complete`.
- Scope: completion covers directory and file names only (no command names, no `$` variables). The editor extracts the last whitespace-delimited token and splits it at the final `/` into a directory (resolved with `vfs_resolve_path`, or the current directory when the token has no `/`) and a name prefix.
- Walk: the completion collector mirrors `vfs_list` — it assembles VFAT LFN chains (checksum-verified, UTF-16LE-to-UTF-8 decoded) and falls back to the 8.3 short name, so it agrees exactly with `ls`/`cat`/`cd`, including dynamically created long-named files.
- Behavior: a single match is completed in place (a directory gains a trailing `/`); multiple matches extend the longest common prefix; with no further common prefix the candidates are listed and the prompt is redrawn. Matches are capped at 32 entries in fixed flat tables (`g_comp_names` 4096 bytes at a 128-byte stride, `g_comp_len`/`g_comp_is_dir`/`g_comp_count`), and completion never overflows the 120-byte command buffer.

The full decision is in [`adr/0027-shell-tab-completion.md`](adr/0027-shell-tab-completion.md).

## 27. Decided by ADR-0029

- Command-position detection: on Tab, `shell_tab_complete` completes a built-in command name only when the token under the cursor is the first whitespace-delimited token of the line (`ws == 0`) and contains no `/`; every other token (an argument, or one containing `/`) keeps the ADR-0027 directory/file completion unchanged.
- Single source: the 28 built-in command names live in one static space-separated string (`shell_command_names` — `help clear echo emit mem info halt reboot ud pf santest pmmtest vmmtest ls cat rm mkdir cd rmdir dbg wc head tail pwd spawn ps kill exit`), which `help` now prints and `shell_command_collect` walks; `shell_exec_body` remains the dispatch authority.
- Collector: `shell_command_collect(prefix, prefix_len)` walks the static string, treats spaces as separators, and appends each name that starts with the prefix to the existing fixed completion tables (`g_comp_names` 128-byte stride, `g_comp_len`, `g_comp_count`), setting `g_comp_is_dir[i] = 0` so commands never gain a trailing `/`; the 32-entry cap is reused.
- Behavior: the single-match/common-prefix/candidate-list paths are shared unchanged; matching is case-sensitive byte-wise (identical to `cmd_eq`), and the 120-byte command-buffer guard is respected exactly as in ADR-0027.

The full decision is in [`adr/0029-shell-command-name-completion.md`](adr/0029-shell-command-name-completion.md).

## 28. Decided by ADR-0030

- Trigger: on Tab, `shell_tab_complete` first checks whether the token under the cursor starts with `$` (`name_n >= 1` and `g_cmd[name_start] == 36`); when it does, it calls `shell_var_collect(prefix, name_n)` and returns, skipping the ADR-0029 command-position branch and the ADR-0027 directory/file branch. Every other token keeps those branches unchanged.
- Candidate sources: `shell_var_collect` fills the existing fixed completion tables with the read-only built-ins the shell resolves — `$PWD` (backed by `g_cwd_path`) and `$env:OS`/`$env:ARCH`/`$env:SHELL` (backed by `env_lookup`) — plus `$<name>` for each of the ≤16 user variables in `g_var_name` (`var_find`'s table). Candidates are stored with the leading `$` and `g_comp_is_dir[i] = 0`, so variables never gain a trailing `/`.
- Matching: case-sensitive byte-wise and identical to `var_find`/`env_lookup`/`shell_expand`, so completion cannot suggest a variable the shell would then reject; completion completes the reference name only, never the resolved value.
- Behavior: the single-match/common-prefix/candidate-list paths are shared unchanged (the same `g_comp_names` 128-byte stride, `g_comp_len`, `g_comp_count`, the 32-entry cap and the 120-byte command-buffer guard). The candidate set is at most 4 built-ins + 16 user variables = 20, so it cannot reach the 32-entry cap on its own.

The full decision is in [`adr/0030-shell-variable-name-completion.md`](adr/0030-shell-variable-name-completion.md).

## 29. Decided by ADR-0033

- Allocation: `kmalloc(size)` scans an address-ordered free list (ascending, first-fit) and returns a 16-byte-aligned payload, or null when the PMM is exhausted.
- Bookkeeping: each block carries a 16-byte header (size with a low-bit used/free flag, magic `0x48454150`, next free-list link) plus an 8-byte footer mirroring the size, so forward and backward coalescing in `kfree` are both O(1).
- Arena: the heap is a reserved kernel-heap region grown on demand in 4 KiB PMM frames mapped with `vmm_map_page`; `heap_init` runs in `kernel_main` after PMM/VMM init.
- Failure: `kfree(NULL)` is a no-op; a double free or a corrupted magic trips a guard panic with a stable code (INV-06). No locking this increment (single-core, no interrupt-context allocation).

The full decision is in [`adr/0033-kernel-heap-allocator.md`](adr/0033-kernel-heap-allocator.md).

## 30. Decided by ADR-0034

- Privilege boundary: a ring-3 task runs at CPL=3 with IOPL=0 and can reach the kernel only through the `int 0x80` system-call gate.
- TSS: a 104-byte TSS whose only populated field is `RSP0` (the per-task kernel stack); loaded with `ltr 0x30`. On `int 0x80` the CPU switches to `RSP0`, and `iretq` restores the user `ss:rsp` from the interrupt frame.
- GDT: the kernel owns its own GDT mirroring the loader's first four entries, adding ring-3 code `0x20`/data `0x28` and the TSS descriptor at `0x30`/`0x38`; the loader GDT is untouched (INV-07).
- Syscall gate: a DPL-3 `int 0x80` IDT gate (`0xEE`); `isr_syscall_stub` saves the 15 GPRs (no error code for software interrupts) and returns via `iretq`; `syscall_dispatch` is keyed by `rax` with `putstr` (kernel `kputs` of a NUL-terminated user string) and `exit` (free the task slot and reclaim the two stacks).
- User pages: the user code and stack pages are marked `U/S` (`0x87`) across PML4/PDPT/PD/PDE — a temporary 2 MiB-wide convenience, not a security boundary; per-process page tables replace it in Batch B.
- Non-goals (deferred to ADR-0034 §5): per-process address spaces / CR3 switching, a runtime loader, fork/exec, a `BLOCKED` state and the `syscall`/`sysret` fast path.

The full decision is in [`adr/0034-user-mode-ring3-privilege-infrastructure.md`](adr/0034-user-mode-ring3-privilege-infrastructure.md).

## 31. Decided by ADR-0035

- Shared kernel mapping, private user mapping: the loader's boot table (`CR3 = 0x90000`) stays the single kernel page table; its `PML4[0]` (`0x91003`) covers the 0..16 MiB identity map and the heap arena, all supervisor-only. Every ring-3 task gets a fresh 4 KiB `PML4` whose `PML4[0] = 0x91003` shares those kernel tables by reference, so the kernel mapping is byte-identical across tasks and later heap growth through `vmm_map_page` is visible in every table.
- Per-task user subtree: each ring-3 task's `PML4[1]` points to a fresh `PDPT` -> `PD` -> `PT` subtree with the `U/S` bit set at every level, mapping only the task's own user code and user stack as 4 KiB pages. Kernel tasks never get a `PML4[1]`.
- User virtual layout: user code lives at a fixed address under `PML4[1]` (`0x8000000000`) and the user stack at the following 4 KiB (`0x8000001000`); the ring-3 demo is a small built-in machine-code blob (the `putstr`/`exit` `int 0x80` sequence with its message embedded) that `cmd_spawn` copies into the user-code frame, a compiled-in demo and not a runtime loader (Batch C).
- VMM generalization: `vmm_map_page`/`vmm_unmap_page`/`vmm_lookup_pte` take a `root` (CR3) parameter and stop hardcoding `0x90000`; `vmm_new_table()` allocates and wires a per-task `PML4`/`PDPT`/`PD`/`PT` (`PML4[0] = 0x91003`, `PML4[1]` -> private `U/S` subtree) and `vmm_free_table()` releases the four frames. `vmm_mark_user_2m` is removed and the `U/S` bits it set are cleared, so the shared kernel tables are supervisor-only again.
- CR3 + TSS.RSP0 switching: `g_task_cr3[8]` stores each slot's `PML4` base (kernel tasks store `0x90000`); `timer_irq_handler` loads `CR3 = g_task_cr3[next]` through the new `load_cr3` assembly helper and, for a ring-3 next task, writes `TSS.RSP0 = g_task_stack[next] + 4096`; `syscall_dispatch`'s `exit` path loads `CR3 = 0x90000`.
- Non-goals (deferred to ADR-0035 §2): no runtime loader, `fork` or `exec` (Batch C); no `BLOCKED` state; no `syscall`/`sysret` fast path; only ring-3 tasks get private tables.

The full decision is in [`adr/0035-ring3-batch-b-per-process-address-spaces.md`](adr/0035-ring3-batch-b-per-process-address-spaces.md).

## 32. Decided by ADR-0036

- Process/thread split: the flat 8-slot `g_task_*` table is replaced by a fixed 4-slot process table (`g_proc_used`/`g_proc_cr3`/`g_proc_code`/`g_proc_cwd`/`g_proc_name`) and a fixed 8-slot thread table (`g_thread_used`/`g_thread_rsp`/`g_thread_stack`/`g_thread_ustack`/`g_thread_proc`/`g_thread_name`). A process owns the address space (`CR3` from ADR-0035), a ring-3 code-image page and the working directory; a thread owns the saved-context frame, a kernel stack and a ring-3 user stack. Threads of one process share the process `CR3` (Windows NT `CreateProcess`/`CreateThread` semantics — no `fork`, no copy-on-write).
- Kernel threads vs. ring-3 processes: `cmd_spawn busy`/`cmd_spawn worker` create built-in kernel threads in kernel process 0 (no user stack, `CR3 = 0x90000`); `cmd_spawn hello` creates a ring-3 process plus its primary thread with a private page table and a code image (the `putstr`/`exit` blob from ADR-0035 §31). `ps` lists threads; `kill <id>` frees a thread's stacks and, when the thread was the last of a non-kernel process, calls `proc_teardown` to free the process page table and code image.
- Scheduler: `timer_irq_handler` round-robins the 8-slot thread table; it reloads `CR3` (through `load_cr3`) only when the next thread belongs to a different process than the current one (saving a TLB flush on same-process switches) and always writes `TSS.RSP0` to the next thread's kernel-stack top before returning.
- W^X / NX: `boot/loader.ttm` enables `EFER.NXE` (bit 11). User code pages are mapped `U/S + R` (NX clear — executable, not writable); user data/stack pages are mapped `U/S + R/W + NX` (NX set — writable, not executable). The `NX` bit is bit 63 of the PTE, built as `1 << 63` because the Matum compiler saturates the signed literal `0x8000000000000000`.
- The later KEX v2 static loader and syscall/sysret integration are described in §33.

The full decision is in [`adr/0036-ring3-batch-c-process-thread-kex-loader.md`](adr/0036-ring3-batch-c-process-thread-kex-loader.md).

## 33. Static KEX loading and syscall entry

- `kex_validate` checks the 72-byte header, CRC-32/IEEE, static custom ABI, table bounds, load ranges, alignment, overlap, W^X and required directories. The loader accepts 4 KiB pages in the first 1 GiB of the private user subtree and at most 256 owned pages.
- `kex_load_process` creates a private page table, copies load segments into zeroed frames, maps code RX and data RW/NX, and maps the stack NX. Read-only data is NX. The process owns these frames and releases them on failure or teardown.
- `vfs_read_file_alloc` reads a disk KEX into a temporary `kmalloc` buffer: it resolves the path through the VFS, requires a regular file with size 1..262144 bytes, walks the FAT32 cluster chain into the buffer, and reports stable status codes for not found, not a file, too large, no memory and an empty file; `cmd_start` frees the buffer on every path.
- `kex_load_process(pid, image, size, argv_buf, argc)` copies up to 16 NUL-terminated argument strings (total strings plus pointer table within the 4096-byte stack page) into the top user stack page, aligns the pointer table to 16 bytes below them, and writes `[argc, argv[0..argc-1], 0, 0 (envp), auxv..., 0, 0]` as specified in [KEX-FORMAT](kex-executable-format.md) §4.1 with the image base, entry, page size 4096 and zero TLS/random addresses; `g_proc_initial_rsp` points at the aligned `argc` word. With zero arguments the layout matches the earlier empty-argv frame.
- The build compiles the Matum/Tatum `hello` KEX once for the embedded `spawn hello` fixture and compiles it plus the `args` program again as disk fixtures under `/bin/hello.kex` and `/bin/args.kex` in `atalanta-root.img` (with a 262145-byte `/bin/TOOLARGE.BIN` rejection fixture). `spawn hello` loads the embedded image; `start <path> [args...]` loads a file image and seeds the primary thread. The crt0 stub calls main with the real `argc`/`argv`/`envp` and exits.
- Hermes `start <path> [args...]` parses the path and up to 15 following arguments into a packed NUL-separated buffer, validates the image, allocates a free thread slot, a free process slot and the user stack page, loads and seeds the task, and emits `start ok id=<tid>` atomically under `cpu_cli`/`cpu_sti`. Rejections print `start: missing path`, `start: too many arguments` (more than 16 argument words including argv[0]), `start: file not found`, `start: not a file`, `start: file too large`, `start: invalid image`, `start: table full`, `start: process table full` or `start: no memory`; the child runs asynchronously and its slot is reclaimed on exit.
- The GDT orders kernel code/data and user data/code for `syscall`/`sysret`. The kernel sets IA32_STAR, IA32_LSTAR and IA32_SFMASK, and enables EFER.SCE at boot. The scheduler updates the syscall kernel-stack pointer and TSS.RSP0 for the incoming user thread. The fast entry constructs the dispatcher frame on that stack; a returning call uses SYSRET, while exit restores a saved scheduler frame with IRET. The DPL-3 `int 0x80` gate was retired by ADR-0039 (see §35).
- Dynamic linking, relocation, TLS and PATH-style executable discovery remain outside this increment (ADR-0036, ADR-0038); `start` takes an explicit path. Blocking, exit status and handle I/O arrive with ADR-0039 (§35).

## 34. User string validation

- `putstr` walks the current process's page tables and requires present and user-accessible entries at every level. It accepts only 4 KiB mappings in the first 1 GiB of the private user subtree.
- The dispatcher copies at most 4096 bytes including the NUL into a kernel buffer before output. RAX is zero on success, -14 for an invalid address and -36 for a missing terminator. Failures emit no bytes. Both entry paths share the dispatcher.
- The syscall entry masks interrupts on the single-core kernel. The shared buffer is used only while the entry remains masked (ADR-0037).

## 35. Decided by ADR-0039

- Thread states: `g_thread_used` is replaced by `g_thread_state[8]` (`0 FREE`, `1 RUNNABLE`, `2 BLOCKED`) with a 64-bit tick counter `g_ticks`, per-thread wait metadata (`g_thread_wait_kind` 0/1/2, `g_thread_wait_arg`, `g_thread_wait_result`, `g_thread_wake_pending`, `g_thread_syscall_block`). `sched_pick_next(from)` scans round-robin for the first `RUNNABLE` thread; `sched_activate(next)` updates `g_cur_thread`, reloads `CR3` only across processes and refreshes `TSS.RSP0`/`syscall_set_stack` for ring-3 threads; `timer_irq_handler` increments `g_ticks`, wakes one-shot sleepers whose deadline passed (`g_thread_wait_kind == 2`) and returns the chosen frame (or the interrupted frame when the current thread stays).
- Blocking: `ring3_block(frame, kind, arg)` marks the current thread `BLOCKED`; if another thread is runnable it saves the syscall entry frame in `g_thread_rsp` with `g_thread_syscall_block = 1` and returns the next thread's frame (frame swap through `syscall_fast_switch`); otherwise it parks in a `cpu_sti(); cpu_hlt(); cpu_cli();` loop until woken. `sched_wake(tid, result)` flips `BLOCKED` to `RUNNABLE`, stores the result and either patches the saved frame's RAX or leaves it for the parked idle loop. `ring3_yield` switches to another `RUNNABLE` thread or returns 0; `sleep(ms)` sets a one-shot deadline `g_ticks + ceil(ms/10)` (100 Hz); `wait(tid)` registers the caller as the target process's single waiter and blocks the same way. The shell's foreground wait uses `kernel_wait_proc(pid)` (thread 0 parked with interrupts enabled, result returned after wake).
- Exit status and reaping: `exit(status)` stores `status & 0xFF` in `g_proc_exit_code[proc]`, wakes the single registered `g_proc_waiter[proc]` (if any) and reaps the thread and, for its last thread, the process immediately — there is no zombie state; an async `start` child has no waiter so its code is discarded. `wait(tid)` returns `-3` for free/nonexistent threads, `-22` for self or kernel-process threads and `-16` when the target process already has a waiter. `kill` of a user process behaves as exit code 255 for any waiter.
- Hermes `start [-w] <path> [args...]`: `-w` is consumed as a flag and never reaches `argv`; the shell registers `g_proc_waiter[pid] = 0` before activating the child, emits `start ok id=<tid>` atomically, blocks in `kernel_wait_proc`, then emits `wait ok id=<tid> exit=<code>` atomically. Bare `start -w` reports `start: missing path`; all other `start:` messages and the 16-argument cap are unchanged.
- Handle table and syscalls: each user process owns 8 slots (`pid*8 + fd`): `0/1/2` are permanent console handles (`write` on 1/2 via `kputc`, `read` on 0 returns `-38` when no piped stdin was active at process creation, otherwise serves the per-process snapshot (`has`/`len`/`pos`) from `g_stdin_buf` (`0` at EOF for an empty pipe), `close` on standard handles `-9`), `3..7` are read-only FAT32 file handles (`open` flags must be 0, size cap 262144). `user_range_ok` validates full user buffers with ADR-0037 permission walks (`mask 5` readable, `mask 7` readable+writable, overflow rejected); `user_copy_out` copies into validated writable pages and `user_console_write` emits from validated readable pages before any side effect. Syscall numbers: 0 `putstr`, 1 `exit`, 2 `open`, 3 `read`, 4 `write`, 5 `close`, 6 `wait`, 7 `getpid`, 8 `yield`, 9 `sleep`; unknown numbers return `-38`; stable error values are `-2`, `-3`, `-9`, `-12`, `-14`, `-16`, `-21`, `-22`, `-24`, `-27`, `-36`, `-38`.
- User runtime: `user/runtime.ttm` is an Atalanta-owned Tatum assembly stub (`_start` reads the KEX §4.1 stack, aligns it, calls Matum `main(argc, argv, envp)` with the Win64 ABI and passes its i32 result to `sys_exit`; `sys_putstr`/`sys_exit`/`sys_open`/`sys_read`/`sys_write`/`sys_close`/`sys_wait`/`sys_getpid`/`sys_yield`/`sys_sleep` map Win64 registers to the syscall ABI). `tools/build_os.py` assembles it with `tatum -f win64`, compiles Matum sources with `matumc --target=x64-freestanding --object-format=win64` and links with `tatum-link --target=kex --image-base=0x8000000000 -e _start`; `/bin/fileio.kex`, `/bin/iotest.kex` and `/bin/sleep.kex` join `/bin/hello.kex` and `/bin/args.kex` on the root volume.
- `int 0x80` retirement: the DPL-3 gate, `idt_set_gate_user`, `isr_syscall_stub`/`isr_syscall_addr` and the `syscall_putstr`/`syscall_exit` thunks are removed from `kernel/isr.ttm` and `kernel.mtm`; `syscall`/`sysret` (`syscall_fast_dispatch` → `syscall_dispatch`) is the single entry path.
## 36. Decided by ADR-0041

- **Capability classes and per-process mask**: four classes `CAP_FS_READ` (`0x1`), `CAP_FS_WRITE` (`0x2`), `CAP_CONSOLE` (`0x4`) and `CAP_SPAWN` (`0x8`) defined in a 64-bit mask `g_proc_caps[4]` per process slot. Matum leaves uninitialized globals in `.data?` storage, so `cap_init()` assigns the class constants and the string tables (`CAP_PROFILE_TABLE` = `"default 5 console 4 none 0"`, `CAP_CLASS_NAMES` = `"fs_read fs_write console spawn"`) once at boot; Hermes (process 0) receives `CAP_ALL` (`0xF`) as the trust root. The effective mask is computed once by `kex_load_process(pid, image, size, argv_buf, argc, grant)` as `grant AND (manifest_present ? requested_caps : ALL_DEFINED)` and never changes during the process lifetime; unknown bits in `requested_caps` can never survive intersection with a profile mask. `spawn hello` passes the `default` profile (`0x5`).
- **Default-deny handle installation**: `proc_handles_apply(pid, mask)` replaces unconditional `proc_handles_init`: all 8 slots are cleared first and the console handles `0/1/2` are installed only when `mask` carries `CAP_CONSOLE`. File handles are never inherited. A process without `CAP_CONSOLE` therefore gets `-9` (EBADF) from `write(1, ...)` because the slot is free, and `-1` (`EPERM`) from `putstr`.
- **Syscall gates and `getcaps`**: `cap_check(pid, need)` checks `(g_proc_caps[pid] & need) != 0`. Syscall 0 `putstr` requires `CAP_CONSOLE`; syscall 2 `open` checks `CAP_FS_READ` before resolving the user path (so a process without the class learns nothing about the filesystem) and also in the syscall branch ahead of path-copy errors; `read`/`write` on a console handle require `CAP_CONSOLE` and on a file handle require `CAP_FS_READ` (checked after the handle-kind/bad-fd checks so ADR-0039 codes and the 27 `iotest` expectations stay intact). Syscalls 1, 5, 6, 7, 8, 9 remain class-less. Syscall 10 `getcaps` returns `g_proc_caps[pid]` and is exposed to user programs as `sys_getcaps` in `user/runtime.ttm`. A missing capability returns `-1` (`EPERM`), the only new error code.
- **KEX manifest loading and memory ceiling**: `kex_validate` recognizes directory type 7 (`KEX_DIR_CAPABILITY`) even with `KEX_DIR_FLAG_REQUIRED` and requires `entry_size >= 24` with unchanged bounds checks; all other `REQUIRED` directory types still fail validation (code 4). `kex_caps_read` extracts `requested_caps`, `max_memory_bytes` and `max_threads` (recorded, not enforced in P26). `kex_load_process` returns 0 on invalid/load failure, 1 on success and 2 when a non-zero `max_memory_bytes` is smaller than `kex_loadable_bytes(image)` (the sum of `KEX_SEG_LOAD` and `KEX_SEG_STACK` `mem_size` values); `cmd_start` maps result 2 to `start: not permitted` and releases the thread stack page and image buffer.
- **Build-side manifest injection and fixtures**: `tools/build_os.py` `kex_add_capability` (via `inject_capability`) writes the 24-byte `KexCapability` payload and a 24-byte `KexDirEntry` (type 7, flags 0, size 24) into the free area between the directory table and the first loadable segment, increments `dir_count` and recomputes `header_crc32` using `zlib.crc32` (stdlib only, INV-05, deterministic INV-08). Four fixtures are compiled against `user/runtime.ttm` and seeded under `/bin` through the existing `fat32_format.format_fat32(kex_files)` parameter (so `fat32_format.py` itself needs no change): `capcon.kex` (`0x4`), `capfs.kex` (`0x5`), `capnone.kex` (`0x0`) and `capmem.kex` (`0x5` with `max_memory_bytes = 16`, below its loadable size). Both golden hashes in `tools/golden-images.sha256` are regenerated from measured `--build-only` output.
- **Hermes introspection and launch syntax**: `shell_command_names()` now lists 37 built-ins by adding `caps` before `exit`; `cmd_caps` prints `profile <name> mask=0x<16 hex digits> classes=<comma list or none>` for the three profiles. `start [--caps=<profile>] [-w] <path> [args...]` consumes option tokens in any order before the path: `-w` sets foreground wait and `--caps=<profile>` looks the name up in `CAP_PROFILE_TABLE` via `cap_profile_mask` (unknown or empty names print `start: bad profile`; any other leading-dash token prints `start: bad option`; options with no path print `start: missing path`). Without `--caps=` the profile defaults to `default`.

## 37. Decided by ADR-0042

- **Object metadata carrier (`KEX_DIR_OBJECT` = 11)**: object identity and trust travel inside KEX v2 bytes as a 32-byte `KexObjectMeta` (`<IIIIQQ`: `object_kind`, `trust_state`, `exec_policy`, `interpreter_id`, `reserved0`, `reserved1`), so FAT32 rename (`renamed.txt`) or byte copy never changes object identity and FAT32 directory entries/sidecars are untouched. `kex_validate` recognizes type 11 (`KEX_DIR_FLAG_REQUIRED` allowed for types 7 and 11 only, `size >= 32`, existing bounds checks); `kex_object_read` additionally rejects duplicate type 11 entries or non-zero reserved fields as malformed (code 3 from `kex_object_admit` -> `start: invalid image`), while missing type 11 returns untyped and is policy-refused. Structural `kex_validate`/`kex_load_process` behavior is unchanged so `kextest` synthetic buffers and `spawn hello` continue to work.
- **Pure Matum SHA-256 and kernel trust table**: `kernel/sha256.mtm` exports `sha256_digest(data, len, out32)` and `sha256_self_test()` in pure Matum with no external runtime (INV-05); all round constants and initial hash values live in function locals because Matum drops module-level initializers, and message words are computed with native wrapping `u32` arithmetic and FIPS-180-4 rotations, big-endian message loads and big-endian digest stores. `kextest` gates `kex validation: OK` on `sha256_self_test()` passing the three FIPS known-answer vectors (`""`, `"abc"`, 56-byte two-block message). Build side, `tools/build_os.py` reorders `build()` so every user KEX fixture is compiled and receives all directory entries (type 7 capability, type 11 object, and for scripts type 9 resource) **before** hashing: `kex_inject_dirs` appends entries at `dir_off + old_count*24` and payloads after the expanded directory table and pre-existing payload ends, checks final end against `min(file_len, first_segment_data)`, then writes `dir_count` and `zlib.crc32` `header_crc32` once (`kex_add_capability` remains a single-entry wrapper). Python computes `hashlib.sha256(final_bytes)` for each anchor entry and writes sorted `trust_anchors.ttm` (stride 36: 32 digest bytes + `u32` trust, plus `trust_anchor_table()`/`trust_anchor_count()` accessors) assembled to `trust_anchors.obj` and linked into `kernel.exe` on the boot floppy (INV-08 deterministic).
- **Effective trust and table-driven admission**: `kex_object_admit` computes `anchor_trust` via `trust_anchor_lookup` (0 when absent) and `effective_trust = min(anchor_trust, g_obj_trust)`, refusing `trust_state > 2` or `effective_trust < 1`. Two dispatch rows initialized in `obj_init()` (`(kind, policy, interp, action)` in `g_obj_table`) admit only `(2, 1, 0, 1)` native and `(3, 2, 1, 2)` script (INV-03); every other triple or missing type 11 returns 0. Native admission additionally checks `cap_check(g_thread_proc[g_cur_thread], CAP_SPAWN)` (Hermes pid 0 holds `CAP_ALL`, so interactive `start` is unaffected and ADR-0041 `CAP_SPAWN` gains a concrete check). `cmd_start` invokes `kex_object_admit` right after `kex_validate` and **before** thread/process slot lookup and `pmm_alloc_page`: result 0 frees the image and prints `start: not permitted`, result 3 prints `start: invalid image`, result 2 runs `script_exec(image)` then frees the image and returns, and result 1 falls through to the unchanged native `kex_load_process`/`max_memory_bytes`/`start ok`/`wait ok` path. Non-KEX files still fail `kex_validate` first with `start: invalid image`; no syscall number or built-in shell command is added (still 0..10 and 37).
- **Built-in Hermes script runtime (`INTERP_HERMES_V1`)**: script text lives in the unique type 9 `KEX_DIR_RESOURCES` entry (`flags == 0`, `1 <= size <= 4096`, located by `kex_script_resource_read`). `script_exec` pre-validates the entire payload before executing line 1: no NUL byte anywhere, split on `\n` (strip `\r` and outer spaces), skip blank and `#`-prefixed lines (so `#!` is pure comment), at most 32 command lines of at most 119 trimmed bytes each, and `obj_line_forbidden` splits each line on `|` and checks every stage's first token against the space-delimited forbidden table `"start spawn kill halt reboot exit dbg"` (word-exact via `obj_token_forbidden`, closing pipeline bypasses). Any pre-validation failure returns 0 and `cmd_start` prints `start: not permitted` with zero lines executed. On success `script_exec` saves `g_cmd[128]`, `g_cmd_len`, `g_cwd_cluster`, `g_cwd_path[128]` and `g_stdin_active`/`g_stdin_len`, clears stdin state before each line, runs each line through `shell_exec()` (so pipes, variables and redirection behave as interactively), restores all saved state and prints `script ok\n` via `kputs`; no `start ok`/`wait ok` is emitted and `-w` is accepted identically.
- **Fixtures and smoke evidence**: all 9 existing disk fixtures (`hello`, `args`, `fileio`, `iotest`, `sleep` at type 11 only, `capcon`/`capfs`/`capnone`/`capmem` with type 7 + type 11 in one `kex_inject_dirs` call) and embedded `hello.kex` get `(2, 2, 1, 0)` at anchor trust 2, keeping all 27 prior boot rounds green. Ten new `/bin` seeds are passed through `format_fat32(kex_files)` (`tools/fat32_format.py` unchanged): `renamed.txt` (byte-identical final `hello.kex`), `scriptobj.kex` and byte-identical `script.txt` (type 11 `(3,1,2,1)` + script resource `#! ...`/`cd /etc`/`pwd`/`echo script-alpha`/`echo script-beta`, native `main` marker `script-native-should-not-run` never executed, anchor trust 1), and negatives `blob.kex` (`BLOB_DATA` policy 0, anchored at 1), `untrusted.kex` (`trust_state=0` narrowing anchor 2), `forged.kex` (`SYSTEM_SIGNED` digest absent from anchor), `plain.kex` (non-KEX text), `legacy.kex` (type 7 only, no type 11), `mismatch.kex` (`(2,1,2,1)` triple mismatch, anchored at 1) and `badscript.kex` (safe line 1 then `echo safe-stage | start /bin/hello.kex`, anchored at 1, refused pre-execution). Boot 28 `kex_objects` checks positive rename/script behavior, state restoration, exact refusal counts and `kextest` FIPS gate using unique expanded `$env:OS` markers.

## 38. Decided by ADR-0043

- **Piped ring-3 stdin snapshot**: `kex_load_process` stores `g_proc_stdin_has`/`g_proc_stdin_len`/`g_proc_stdin_pos` per pid when `1 <= pid < 4`, and `proc_teardown` clears them. `handle_read` fd 0 returns `-38` only when `has == 0`; otherwise it validates the user buffer (`-14` on failure), copies `min(len, len - pos)` bytes from `g_stdin_buf + pos`, advances `pos`, and returns the byte count (`0` at EOF or for an empty pipe). fd 0 uses `CAP_CONSOLE`, never `CAP_FS_READ`; shell `g_stdin_pos` is untouched and non-piped fd 0 remains `-38`.
- **Shared foreground launcher**: `start_launch(path_ptr, path_len, argc, wait_flag, quiet)` factors `cmd_start`'s post-parse launch chain (image read, `kex_validate`, `kex_object_admit`, slot lookup, kernel stack, `kex_load_process`, thread/process seeding, BUG-012 masked-interrupt wait) and suppresses only `start ok`/`wait ok` when `quiet == 1`; failure messages and exit codes are unchanged. `g_start_args` grows to `u8[256]` with per-token bounds checks, and `cmd_start` passes `quiet = 0`.
- **Thin ring-3 forwarders**: `cmd_wc`/`cmd_head`/`cmd_tail` build `/bin/<util>.kex` as `argv[0]`, skip the utility name and leading spaces, and pack the entire remaining `g_cmd` span as one `argv[1]` (no token splitting, so paths with interior spaces work). They call `start_launch(..., 1, 1)` with grant `0x5` and ignore the child exit code, preserving FR-21/FR-22 output, pipeline capture, redirection and the 37 built-in command count.
- **Userland programs and manifests**: `/bin/wc.kex`, `/bin/head.kex` and `/bin/tail.kex` link with unchanged `user/runtime.ttm`, use only syscalls 0..10, cap every read/write slice at 4096 bytes, and keep `tail`'s 16384-byte buffer in module-level `.bss`. Build side injects type 7 (`0x5`, unlimited memory) and type 11 native metadata in one `kex_inject_dirs` call, adds the three names to `trust2_names`, extends `P27_DISK_FILES` from 19 to 22 `/bin` seeds, and adds Boot 29 `userland_utils` with all 28 prior rounds unchanged. Both Golden hashes are regenerated from measured byte-identical builds; `kernel.exe` is `397312` bytes and `trust_anchors.obj` has 17 anchors.
- **Non-goals and cross-references**: interactive keyboard stdin, isolated concurrent pipes, ring-3 `cat` migration, utility count flags, writable file handles, new syscall numbers and the 37-command count are unchanged. This refines ADR-0039 §2.3 only for piped stdin; `docs/adr/0039` §6 records the implementation note, and P29 cross-host byte identity is dropped (ADR-0031 `Rejected`, Matum ADR-0040).

## 39. Decided by ADR-0044

- **Capability bit and grant profile**: `kernel/kernel.mtm` adds `CAP_IPC = 0x10` (`CAP_ALL = 0x1F`), appends `ipc 21` (`CAP_FS_READ | CAP_CONSOLE | CAP_IPC`) to `CAP_PROFILE_TABLE` ahead of `none 0`, appends `ipc` to `CAP_CLASS_NAMES`, and updates `cap_print_classes` from `bit < 4` to `bit < 5` so `caps` prints all 5 class bits. Existing `default` (`0x5`), `console` (`0x4`) and `none` (`0x0`) profiles stay unchanged.
- **Directional handles and bounded channel pool**: the per-process 8-slot handle table gains kinds `3` (`ipc_recv`) and `4` (`ipc_send`), reusing `g_handle_cluster` to store channel index `0..3`. A static 1 KiB pool (`g_ipc_active[4]`, `g_ipc_buf[1024]`, `g_ipc_head[4]`, `g_ipc_tail[4]`, `g_ipc_len[4]`, `g_ipc_readers[4]`, `g_ipc_writers[4]`) implements 4 unidirectional 256-byte FIFO ring buffers with zero heap allocation and no ambient name lookup.
- **Syscalls and lifecycle**: `syscall_dispatch` adds `11 ipc_create(out_fds)` and `12 ipc_grant(target_tid, fd)` (exposed in `user/runtime.ttm` as `sys_ipc_create`/`sys_ipc_grant`) and extends `read` (3), `write` (4) and `close` (5) for kinds `3`/`4`. `ipc_grant` enforces `CAP_IPC` on both caller and target and rejects non-IPC handles (`-9`) and kernel/self targets (`-22`). Non-blocking I/O returns `-11` (`EAGAIN`) when empty-with-writers or full-with-readers and `-32` (`EPIPE`) when writing with zero readers. `proc_teardown` invokes `ipc_close_handle` for kinds `3`/`4` so exiting processes never leak channel slots or strand EOF.

## 40. Capability-scoped writable file handles (P31, ADR-0045)

- **Capability & profile**: `CAP_FS_WRITE` (`0x2`) is enforced through the new grant profile `fsrw` (`0x7 = CAP_FS_READ | CAP_FS_WRITE | CAP_CONSOLE`, placed before `none 0` in `CAP_PROFILE_TABLE`); `default`, `console`, `ipc`, and `none` remain unchanged.
- **Handle kind & staging pool**: Handle kind `5` (`fs_write`) backs write-only FAT32 8.3 handles over a fixed 2×16384-byte static staging pool (`g_fw_*`). `open` (syscall `2`) checks `CAP_FS_WRITE` before path resolution for write flags (`O_WRONLY=0x1`, `O_CREAT=0x2`, `O_TRUNC=0x4`, `O_APPEND=0x8`).
- **Commit & teardown**: `read` on kind `5` and `write` on kind `2` return `-9`; `write` validates user buffers (`-14`) and the 16384-byte cap (`-27`). `close` commits staged bytes via `fat32_write_file`/`fat32_append_file` (mapping space failures to `-28` `ENOSPC`); `proc_teardown` calls `fw_discard_handle` to drop uncommitted data without touching disk.
