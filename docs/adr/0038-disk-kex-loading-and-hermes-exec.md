---
title: Disk KEX loading, argc/argv stack setup and Hermes start
adr_id: ADR-0038
version: 0.3
status: Accepted
owner: funnyddq
last_reviewed: 2027-01-01
deciders: funnyddq
date: 2026-12-25
category: adr
source_of_truth: false
---

# ADR-0038 Disk KEX loading, argc/argv stack setup and Hermes start

## 1. Context

ADR-0036 (P23) landed the Windows-style process/thread model, the static KEX v2 loader (`kex_validate` / `kex_load_process`), W^X/NX enforcement and the `syscall`/`sysret` fast path. However, the only runnable KEX program (`hello`) is still compiled into an assembly blob (`hello_kex.obj`) linked directly into `kernel.exe` and launched via the hard-coded `spawn hello` command. `kex_load_process` also hardcodes `argc = 0` and an empty `argv` on the initial user stack, so user programs cannot receive command-line arguments.

To move from an embedded kernel demo to real userland executables without breaking existing boot checks or ADR-0037's `putstr` validation contract, the kernel needs a path to read KEX binaries from the FAT32 root filesystem, populate real `argc`/`argv` on the `crt0` stack, and launch them from Hermes. The shell verb is `start`, matching the ADR-0036 Windows NT `CreateProcess` model (a new process, never a POSIX `execve` replacement of the shell); an earlier draft called it `exec`, which was rejected as misleading.

## 2. Decision

### 2.1 Deterministic build-time KEX seeding into `atalanta-root.img`

`tools/build_os.py` builds static userland KEX v2 binaries with `matumc --target=x64-freestanding --format=kex --static --pie=no --no-relocations --entry=_start` and passes the resulting byte payloads into `tools/fat32_format.py`, which seeds a `/bin` directory on `atalanta-root.img` containing `/bin/hello.kex` and `/bin/args.kex`. All timestamps and cluster assignments in `tools/fat32_format.py` remain fixed constants so `atalanta-root.img` stays byte-identical across repeated builds (INV-08) with Python 3 standard library only (INV-05). The embedded `hello_kex.obj` and `spawn hello` remain intact so all prior `ring3_hello`, `kex_validation` and `kex_load` checks stay unchanged.

### 2.2 Bounded heap-backed FAT32 file load for KEX images

Add a kernel helper `vfs_read_file_alloc(path, out_size)` that resolves `path` via `vfs_resolve_path`, verifies it is a non-empty regular file whose size is at most `262144` bytes (256 KiB, within the 256-page per-process limit of ADR-0036), allocates a temporary buffer via `kmalloc` (ADR-0033), reads the full FAT32 cluster chain into it, and returns the pointer and size. The caller (`cmd_start`) passes this buffer to `kex_load_process` and frees it with `kfree` immediately after segment mapping finishes or on any validation/allocation failure. This avoids tying executable loading to the shell's 16 KiB `g_capture_buf`. A zero-length regular file is reported as `start: invalid image`.

### 2.3 Initial user stack `argc`/`argv` population

Extend `kex_load_process` to accept the argument list as a packed NUL-separated byte buffer plus its count (at most 16 arguments including `argv[0]`; total string bytes bounded by the 120-byte shell command buffer; more than 16 arguments is rejected as `start: too many arguments`). On the top page of the new process's user stack (`top = 0x8040000000`), copy each argument as a NUL-terminated string ending at `top`, compute each argument's user virtual address, align the pointer-table start down to a 16-byte boundary, and lay out `[argc, argv[0]..argv[argc-1], 0, 0 (envp), auxv pairs..., 0, 0]` per ADR-0036 §2.6 and [`../kex-executable-format.md`](../kex-executable-format.md) §4.4. `argv[0]` is the path token passed to `start`. Existing callers passing `argc = 0` keep the exact prior layout (the table start is `top - 128`).

### 2.4 Hermes `start` command and stable error contract

Add `start` to `shell_command_names()` (bringing the built-in command list to 35 commands, automatically covered by `help` and ADR-0029 command-name Tab completion) and `cmd_start`:

- Syntax: `start <path> [arg1 ...]` (whitespace-delimited tokens; variables already expanded by `shell_preprocess`, up to 16 arguments including `<path>`).
- Behavior: resolves `<path>` (absolute or relative to `g_cwd_cluster`), reads the KEX image into a heap buffer, validates and loads it into a new ring-3 process (slots 1..3) and primary thread (slots 1..7), sets `g_proc_cwd[pid] = g_cwd_cluster`, seeds the user thread at `entry_vaddr` with `g_proc_initial_rsp[pid]`, and emits `start ok id=<tid>\n` atomically under `cli`/`sti` (matching `BUG-008`). It is a Windows-style asynchronous `CreateProcess`, not a POSIX replacement of Hermes.
- Stable failure messages (emitted with no process/thread/heap leak):
  - `start: missing path`
  - `start: too many arguments`
  - `start: file not found`
  - `start: not a file`
  - `start: file too large`
  - `start: invalid image`
  - `start: table full` (thread table full)
  - `start: process table full` (process table full)
  - `start: no memory`

### 2.5 Non-goals (this increment)

- No foreground `wait` or `BLOCKED` thread state: `start` launches the process asynchronously like `spawn`; foreground waiting and exit-code collection belong to P25.
- No removal of the `int 0x80` transition gate: keeping it untouched preserves ADR-0037's `putstr_validation` dual-path test without churn; retirement is deferred to P25.
- No `$env:PATH` lookup or implicit `.kex` suffix resolution: `<path>` must name the file directly (aligned with ADR-0032's no-suffix-guessing principle).
- No shell quoting/escaping of spaces inside `start` arguments beyond existing whitespace tokenization.

## 3. Consequences

Positive:

- Userland KEX programs are loaded dynamically from FAT32 rather than compiled into `kernel.exe`, proving the full disk-to-ring-3 execution path.
- Real `argc`/`argv` delivery through `crt0` enables general-purpose userland utilities.
- Reusing `kmalloc`/`kfree` and `kex_load_process` keeps the loader modular and bounded with zero memory leaks on error paths.

Negative and accepted trade-offs:

- Loading an executable copies the file once into a temporary kernel heap buffer before copying loadable segments into user pages; for the 256 KiB cap this is simple and bounded, though not zero-copy.
- Without P25 `wait`, a disk KEX's output can interleave with the next shell prompt if not sequenced carefully in interactive or smoke runs.
- Both `atalanta-floppy.img` and `atalanta-root.img` change, so both hashes in `tools/golden-images.sha256` must be regenerated at implementation.

Obligations created by this decision (discharged at implementation):

- Add the new P24 functional requirement (added at implementation) to [`../requirements.md`](../requirements.md) and [`../traceability.md`](../traceability.md).
- Update [`../high-level-design.md`](../high-level-design.md), [`../testing.md`](../testing.md), [`../plan/roadmap.md`](../plan/roadmap.md), [`../development-status.md`](../development-status.md) and [`../../tracking/development-log.md`](../../tracking/development-log.md).
- Regenerate `tools/golden-images.sha256` and generated indexes.

## 4. Alternatives considered

| Alternative | Why it was rejected |
| --- | --- |
| Reuse `g_capture_buf` (16 KiB) to stage disk KEX files | Silently caps executables at 16 KiB and couples the loader to shell redirection state. |
| Extend `spawn` to accept file paths instead of adding `start` | Blurs built-in kernel demo tasks (`busy`/`worker`) with filesystem executables and complicates `spawn: bad name` compatibility. |
| Stream FAT32 sectors directly into user pages without a heap buffer | Requires multi-pass cluster walks to validate CRC32 and segment bounds before allocation, adding complexity with no benefit under the 256 KiB cap. |
| Retire `int 0x80` in the same batch | Forces modifying ADR-0037's `putstr_validation` dual-path test and mixes ABI removal with loader features. |

## 5. Review triggers

- Revisit when P25 adds `BLOCKED`/`wait`: make `start` optionally foreground-wait or add a wait primitive so interactive output does not interleave with the prompt.
- Revisit when P27 (ADR-0032 object metadata) lands: `start` must check `object_kind` and `ExecCapability` before reading the payload.
- Revisit the 256 KiB file cap when larger userland binaries or demand paging are introduced.
