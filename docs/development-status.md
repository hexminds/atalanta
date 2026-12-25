---
title: Current Development Status
doc_id: STATUS
version: 0.59
status: Accepted
owner: funnyddq
last_reviewed: 2026-12-25
category: overview
source_of_truth: true
---

# Current Development Status

> **Snapshot date: 2026-12-25.** This file is a snapshot of current state and is rewritten in full after each batch. History lives in [`development-log.md`](./development-log.md) (append-only; locate with `grep -n '^## '`); navigation is in [`context-map.md`](./context-map.md); the document map is maintained only in [`index.md`](./index.md). **Session-start reading**: `python tools/check_context_budget.py --boot` → all of this file → the latest record under `.ai/sessions/` → `context-map.md` to locate sections → read 1–3 sections.

## Current phase: VBE 1024x768x32 framebuffer console and full-screen Hermes TUI complete (ADR-0040 `Accepted` / TC-043 `Done`); P25 complete — blocking scheduler, exit status, handle I/O syscalls and user runtime (ADR-0039 `Accepted` / TC-042 `Done`); P24 and E1 complete (ADR-0038 / TC-040, TC-041); P22/P23 complete (ADR-0035/0036 / TC-036/TC-038); P21 ring-3 user mode (ADR-0034 `Accepted` / TC-035 `Done`); P20 heap (ADR-0033 `Accepted` / TC-033 `Done`); P26 capability rights drafted (ADR-0041 `Proposed` / TC-044 `Draft`)

- **Completed**: P1–P25 task groups recorded in [`development-log.md`](./development-log.md), including P17 round-robin scheduler (TC-026 / ADR-0026), P18–P19 shell Tab completion (TC-027/TC-029/TC-030 / ADR-0027/0029/0030), P20 kernel heap (TC-033 / ADR-0033), P21 ring-3 privilege boundary (TC-035 / ADR-0034), P22 per-process address spaces (TC-036 / ADR-0035), P23 static KEX loader and `syscall`/`sysret` fast path (TC-038 / ADR-0036, plus user pointer validation TC-039 / ADR-0037), P24 disk KEX loading and Hermes `start` (TC-040 / ADR-0038), E1 kernel module split and legacy cleanup (TC-041, L1, RISK-03 closed), P25 blocking scheduler, exit status, handle I/O syscalls and user runtime stub (TC-042 / ADR-0039), and VBE `1024x768x32bpp` linear framebuffer console + Anthropic-inspired 128x48 TrueColor full-screen Hermes TUI with legacy VGA fallback and COM1 isolation (TC-043 / ADR-0040).
- **Planned**: P26 capability rights and default-deny handle inheritance (ADR-0032 Step 4; ADR-0041 `Proposed` / TC-044 `Draft`) and P27 object metadata layer and zero-guess loader (ADR-0032 Steps 3 & 5); NFR-04 cross-host byte-identity strategy — ADR-0031 `Proposed` / TC-031 `Done` (Atalanta-side Linux build-driver toolchain resolution landed); strong-typed capability-driven execution North Star — ADR-0032 `Proposed` / NFR-05 `Deferred` (non-binding, no implementation authorized). Case-insensitive matching and compiler-emitted instrumentation remain deferred below.
- **Deferred**: NFR-04 cross-host byte-identity — Linux/macOS hosts wait on the Matum `x64-freestanding` port; compiler-emitted sanitizer instrumentation, stack canary and fuzz targets (ADR-0009 §2.5, roadmap P3); case-insensitive matching (ADR-0027/0029/0030 §4–5); NFR-05 capability-driven execution (non-binding North Star).

## Status highlights

- **Target**: a small x86-64 long-mode kernel in Matum, assembled/linked by Tatum, producing deterministic images ([`charter.md`](./charter.md), [`high-level-design.md`](./high-level-design.md)).
- **Boot chain**: boot floppy `boot sector → Stage2 loader → PE64 kernel`; the MBR loads the PE64 kernel from LBA 5 by a sector count patched into the boot sector from the kernel's actual size (ADR-0002 0.4); the loader builds a 4-level identity map and calls `kernel_main` via the Win64 ABI (ADR-0002). The data medium is a separate full-disk FAT32 volume on `ata0-master` (ADR-0006).
- **Kernel**: VGA/COM1 console, PIC+IDT with `#UD`/`#PF`/`#DB`/`#BP` dispatch, bitmap PMM, 4-level VMM, PS/2 + serial input, shell CLI, ATA PIO block driver, FAT32 driver (read, in-place overwrite, append, delete, multi-cluster, subdirectories, VFAT long file names), single-mount VFS at `/`, chained `|` pipeline, streaming stdin (`wc`/`head`/`tail`), Hermes shell with `root@hermes: <path> #` prompt, variables and read-only `$env:`, 100 Hz round-robin scheduler, `guard` panic primitive, COM1 debugger (`dbg`), boundary-tag heap (`kmalloc`/`kfree`), W^X/NX ring-3 process/thread model with per-process `CR3`, static KEX v2 loader with real `argc`/`argv` and disk loading (`start <path> [args...]`), and P25: `FREE`/`RUNNABLE`/`BLOCKED` thread states with tick counter and lost-wakeup guarding, `wait`/`sleep`/`yield`, exit status delivery through a single registered waiter with immediate reaping, per-process 8-slot handle tables (`0/1/2` console, `3..7` read-only FAT32 files), validated syscalls 2..9 (`open`/`read`/`write`/`close`/`wait`/`getpid`/`yield`/`sleep`) with the stable negative error table, `user/runtime.ttm` linked into static KEX v2 fixtures, Hermes foreground `start -w` (`wait ok id=<tid> exit=<code>`), and the `int 0x80` gate retired (ADR-0026 to ADR-0039).
- **Kernel modules**: `kernel/kernel.mtm` (core: console capture/formatting, IDT/PIC, keyboard, PMM/VMM, scheduler, KEX loader, FAT32/VFS, handles/syscalls, Hermes shell, `kernel_main`) plus `kernel/console.mtm` (COM1 + VBE 1024x768x32 framebuffer TUI + VGA fallback), `kernel/font.ttm` (8x16 ASCII bitmap font), `kernel/heap.mtm` (heap allocator), `kernel/ata.mtm` (ATA PIO) and `kernel/isr.ttm` (ISR/syscall stubs); compiled separately with `matumc --target=x64-freestanding --entry kernel_main` and linked with `hello_kex.obj` by `tatum-link` in fixed order (TC-041, TC-043). `user/runtime.ttm` is the separate Atalanta-owned user runtime object (ADR-0039).
- **Build**: two deterministic images — `atalanta-floppy.img` (1.44 MiB boot floppy) and `atalanta-root.img` (64 MiB full-disk FAT32 with `HELLO.TXT`, `BIG.TXT`, `LongFileName.TXT`, `/etc`, `/home`, `/home/root` and `/bin` fixtures `hello.kex`, `args.kex`, `fileio.kex`, `iotest.kex`, `sleep.kex`, `TOOLARGE.BIN`; Python-stdlib formatter) ([`tools/build_os.py`](../tools/build_os.py), [`tools/fat32_format.py`](../tools/fat32_format.py)). Interactive launcher boots per-launch copies under `dist/`; `--persist` keeps `dist/atalanta-persist-root.img` (ADR-0012).
- **Tests**: 6 CTest document gates (`python tools/build.py -c both --test`, TC-034) plus the `tools/build_os.py` boot smoke test (Bochs with `vga: extension=vbe`, `0xE9` + COM1, 43 checks: 1 build + 1 `persist_disk` + 41 boot, including `kex_disk_exec`, `kex_file_io`, `kex_blocked_sleep`, `kex_syscall_errors`, `fb_console` and all earlier rounds); `--check-golden` adds `golden_image` (44 checks total); `--build-only --check-golden` runs 3 checks. Local `.githooks/pre-commit` auto-configured (TC-032) or `python tools/setup_hooks.py`.
- **Documents**: ADR-0001–0030 and ADR-0033–0040 Accepted; ADR-0031–0032 and ADR-0041 Proposed; FR-01–FR-36 implemented; NFR-01–NFR-03 implemented; NFR-04 Windows host done, cross-host deferred; NFR-05 deferred (non-binding North Star).

## Next steps (recommended order)

1. P26 capability rights and default-deny handle inheritance (ADR-0032 Step 4): ADR-0041 is drafted (`Proposed`) and TC-044 is drafted (`Draft`). The owner accepts ADR-0041 and confirms TC-044; the implementation then adds the per-process capability mask, the grant profiles, the `KEX_DIR_CAPABILITY` enforcement, the `getcaps` syscall, the `caps` command and the `kex_caps` boot check.
2. Port Matum's `x64-freestanding` target to Linux/macOS to un-defer NFR-04 cross-host byte-identity (P28).

## Open items and known issues

| Item | Current state | Where it goes |
| --- | --- | --- |
| NFR-04 cross-host CI matrix | Windows host build + byte-compare implemented; Linux/macOS deferred on the Matum `x64-freestanding` port; ADR-0031 `Proposed` / TC-031 `Done` | [`.github/workflows/ci.yml`](../.github/workflows/ci.yml), [`traceability.md`](./traceability.md) NFR-04, [`adr/0031-cross-host-byte-identity-masm-tatum-win64.md`](./adr/0031-cross-host-byte-identity-masm-tatum-win64.md) |
| Persistent root disk staleness | Accepted trade-off of ADR-0012 (RISK-09); delete `atalanta-persist-root.img` to reformat | [`adr/0012-persistent-root-disk.md`](./adr/0012-persistent-root-disk.md) §3/§5, [`operations.md`](./operations.md) §3 |
| Compiler instrumentation and stack canary | Not supported by Matum's `x64-freestanding` target; manual `guard` remains the sanitizer equivalent | [`adr/0009-kernel-runtime-guards.md`](./adr/0009-kernel-runtime-guards.md) §2.5, §5 |
| Debugger monitor trust boundary | COM1 monitor has no authentication; trusted developer channel | [`security-privacy.md`](./security-privacy.md) §5, [`adr/0011-interactive-debugger.md`](./adr/0011-interactive-debugger.md) |
| Process/thread and wait limits | Fixed 4-slot process + 8-slot thread tables with 4 KiB per-thread stacks; blocking uses in-place `sti`/`hlt` parking on one core; one waiter per process, no zombie/status retention, no multiple waiters, no signals/Ctrl-C; no user process-creation or thread-creation syscall yet | [`adr/0039-blocking-scheduler-exit-status-and-handle-io-syscalls.md`](./adr/0039-blocking-scheduler-exit-status-and-handle-io-syscalls.md) §2.7/§3/§5 |
| Handle/I/O limits | 8 handle slots per process (fds 0/1/2 console, 3..7 read-only FAT32 files); `open` rejects files over 262144 bytes; `read`/`write` cap 4096 bytes per call; no writable files, seek, dup, directory handles, console stdin read (`-38`) or handle inheritance | [`adr/0039-blocking-scheduler-exit-status-and-handle-io-syscalls.md`](./adr/0039-blocking-scheduler-exit-status-and-handle-io-syscalls.md) §2.3/§2.7 |
| Disk KEX loading limits | Regular file 1..262144 bytes read into a heap buffer freed after loading; up to 16 argument words including `argv[0]`; `start` takes an explicit path (no PATH search); async `start` discards exit status, `start -w` foreground-waits and prints `wait ok id=<tid> exit=<code>` | [`adr/0038-disk-kex-loading-and-hermes-exec.md`](./adr/0038-disk-kex-loading-and-hermes-exec.md) §5, [`adr/0039-blocking-scheduler-exit-status-and-handle-io-syscalls.md`](./adr/0039-blocking-scheduler-exit-status-and-handle-io-syscalls.md) §2.2 |
| Kernel module layout | E1 split COM1/VGA, heap and ATA PIO into separate Matum units; core still owns capture, PMM/VMM, scheduler, FAT32/VFS, handles/syscalls and shell because Matum has no `extern` variables — further extraction needs exported accessor functions | [`high-level-design.md`](./high-level-design.md) §7, `TC-041` |
| Int 0x80 retirement | Removed; `syscall`/`sysret` is the single ring-3 entry path. Foreign legacy binaries using `int 0x80` fault | [`adr/0039-blocking-scheduler-exit-status-and-handle-io-syscalls.md`](./adr/0039-blocking-scheduler-exit-status-and-handle-io-syscalls.md) §2.6 |
| User runtime and Matum string ABI | `user/runtime.ttm` supplies `_start` and `sys_*` wrappers; Matum object-mode literal arguments must be bound to `pointer(u8)` locals before calling `extern` functions | [`adr/0039-blocking-scheduler-exit-status-and-handle-io-syscalls.md`](./adr/0039-blocking-scheduler-exit-status-and-handle-io-syscalls.md) §2.5/§6 |
| Capability-driven execution North Star | Non-binding; step 4 (capability tables, issuance and a trust root) is drafted in ADR-0041 `Proposed` with TC-044 `Draft`; steps 3 and 5 (object metadata, typed objects) remain P27 | [`adr/0032-strong-typed-objects-capability-driven-execution.md`](./adr/0032-strong-typed-objects-capability-driven-execution.md) §5, [`requirements.md`](./requirements.md) NFR-05 |

## Key numbers (measured 2026-12-25)

| Metric | Value |
| --- | --- |
| CTest cases registered | 6 (document gates) |
| Boot smoke checks | 43 (`build_os.py`: 1 build + 1 `persist_disk` + 41 boot); 44 with `--check-golden`; 3 with `--build-only --check-golden` |
| Requirements | 36 FR + 5 NFR (FR-01–FR-36 implemented; NFR-01–NFR-03 implemented; NFR-04 Windows done, cross-host deferred; NFR-05 deferred) |
| ADRs | 41 (38 Accepted + 3 Proposed) |
| Task cards | 44 (43 Done + 1 Draft) |
| Controlled documents | 74 scanned by `check_docs.py` (73 unique ids) |
| `AGENTS.md` size | within the 16 KB ceiling (`tools/check_context_budget.py`) |

## Document map and maintenance

- The map is maintained only in [`index.md`](./index.md) §1; navigation is in [`context-map.md`](./context-map.md).
- This file is rewritten in full after each batch and keeps only current facts.
- Size ceilings: status ≤ 24 KB, one handoff ≤ 8 KB, one card ≤ 24 KB, `AGENTS.md` ≤ 16 KB.
