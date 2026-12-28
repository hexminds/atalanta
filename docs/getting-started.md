---
title: Getting Started — compile, configure Bochs, boot
doc_id: GETTING-STARTED
version: 0.20
status: Accepted
owner: funnyddq
last_reviewed: 2026-12-28
category: overview
source_of_truth: false
---

# Getting Started — compile, configure Bochs, boot

> This is a beginner-oriented walkthrough. The single source of truth for environment requirements, build commands and pitfalls is [`operations.md`](operations.md); the disk geometry and the Bochs wiring are encoded in [`tools/build_os.py`](../tools/build_os.py). Where the two disagree, follow `operations.md`.

## 1. Prerequisites

| Tool | Minimum | Notes |
| --- | --- | --- |
| Matum | sibling repository `../matum` | Compiler for `kernel/**` sources. |
| Tatum | sibling repository `../tatum` | Assembler and linker that produce the boot image. |
| Python | 3.10 | Build driver and documentation gates; standard library only. |
| Bochs | any current release | Boot smoke test and interactive run; a test-time tool, not a runtime dependency (ADR-0002). |

The build driver resolves Matum, Tatum and Bochs in this order: the environment variables `MATUMC`, `MATUM_TATUM`, `MATUM_TATUM_LINK`, `MATUM_BOCHS`, then the sibling repositories `../matum` and `../tatum`, then `PATH`.

## 2. Build

The single build entry point is `tools/build_os.py`:

```sh
python tools/build_os.py              # compile, assemble, link, pack, then run the boot smoke test
python tools/build_os.py --build-only # build only, skip the boot smoke test
python tools/build_os.py --out DIR    # copy the images to DIR + print their sha256
python tools/build_os.py --run-gui    # build + launch Bochs in a GUI window (one-click run)
python tools/build_os.py --run-gui --persist  # same, but keep the FAT32 root disk across launches
```

It compiles the kernel with Matum, assembles and links the MBR, loader and kernel with Tatum, and packs two deterministic images (ADR-0006): a **1.44 MiB boot floppy** (`atalanta-floppy.img`, C=80 H=2 S=18) and a **64 MiB FAT32 root disk** (`atalanta-root.img`, C=256 H=16 S=32). A per-build temp directory holds `mbr.bin`, `loader.bin` and `kernel.exe`; only the two final images are of interest.

The build is deterministic: the same sources produce a byte-identical image (INV-08), and `--out` prints the sha256 on every build.

## 3. Boot smoke test

`python tools/build_os.py` ends by booting the image in Bochs headlessly and driving the console over COM1 and the `0xE9` debug port. Success looks like the banner `Matum x64 OS booted in 64-bit Long Mode!` followed by a `root@hermes: /home/root #` prompt. If Bochs is not installed, the smoke test SKIPs and the command still reports a successful build.

## 4. Run interactively in Bochs (GUI)

The smoke test runs headless (`display_library: nogui`). To watch the kernel boot in a window, use the one-click launcher:

```sh
python tools/build_os.py --run-gui
python tools/build_os.py --run-gui --persist
```

Pass `--persist` (`python tools/build_os.py --run-gui --persist`) to keep the FAT32 root disk across launches. Each launch builds the two images, writes a GUI `bochsrc` under `dist/` and launches Bochs in the foreground; COM1 output is recorded to `dist/serial.log`.

By default `--run-gui` boots from per-launch copies of both images and removes them when Bochs exits, so files written in the guest are discarded. With `--persist` the boot floppy stays a per-launch copy but the FAT32 root disk becomes the fixed `dist/atalanta-persist-root.img` (or `<DIR>/atalanta-persist-root.img` with `--out DIR`): the first persistent launch creates it from the freshly formatted root template, later launches reuse it untouched and it is kept after Bochs exits, so files created with `echo <text> > /NAME` are still there on the next launch. Delete `atalanta-persist-root.img` to return to a pristine root disk; `--persist` without `--run-gui` is an error.

The `--run-gui` configuration is `floppya` = the per-launch floppy copy, `ata0-master` = the per-launch root copy (or `atalanta-persist-root.img` with `--persist`, C=256 H=16 S=32), `boot: floppy`. It differs from the smoke-test configuration only in two ways: it keeps the GUI (no `display_library: nogui`) and it records COM1 to a file instead of a socket.

The kernel boots from the floppy, mounts the FAT32 root at `/`, prints the banner to the VGA console and the COM1 log, and drops to the `root@hermes: /home/root #` prompt. `help`, `info`, `mem`, `echo`, `ls`, `cat`, `cd`, `pwd`, `mkdir`, `rm`, `rmdir`, `wc`, `head`, `tail`, `spawn`, `ps`, `kill`, `exit` and `halt` are available at the prompt, plus PowerShell-style shell variables (`$name = "value"`, `$name = 1` or `$name = $other`, `$PWD`) and the read-only `$env:OS`/`$env:ARCH`/`$env:SHELL` entries. `spawn worker` / `spawn busy` start a built-in kernel thread (in kernel process 0) on the preemptive round-robin scheduler, `ps` lists the thread table, and `kill <id>` removes a thread. `spawn hello` creates a ring-3 process plus its primary thread (Windows NT `CreateProcess`/`CreateThread` semantics): the process owns a private 4-level page table — whose `PML4[0]` shares the supervisor-only kernel mapping and whose `PML4[1]` maps the process's user code/stack with `U/S` set — and an executable code image, while its thread owns the saved context and kernel stack and the process owns the user stack; the process loads the embedded static KEX image, prints `hello from ring 3` through the `syscall` `putstr` path and then exits, freeing its thread and tearing down the process (ADR-0034, ADR-0035, ADR-0036). Pressing the power button, running `exit` or running `halt` ends the session. Pressing Tab completes directory and file names, built-in command names when the cursor is on the first token of a line, and variable names (`$PWD`, `$env:OS`/`$env:ARCH`/`$env:SHELL`, and the `$name` user variables) when the current token begins with `$`: a single match is completed in place (directories gain a trailing `/`, commands and variables do not), multiple matches extend their common prefix, and a second Tab lists the candidates (ADR-0027, ADR-0029, ADR-0030).

## 5. First kernel or userland KEX change walkthrough

To make and verify your first change quickly without waiting for all 32 Bochs rounds, follow this targeted loop:

1. **Check environment**: run `python tools/doctor.py --strict` to confirm `tatum`, `matumc`, and Bochs ROMs are healthy.
2. **Locate the subsystem**: boot assembly lives in `boot/` (`mbr.ttm`, `loader.ttm`, `isr.ttm`), kernel Matum units live in `kernel/` (`kernel.mtm`, `console.mtm`, `heap.mtm`, `ata.mtm`, `sha256.mtm`), userland KEX fixtures live in `tools/kex_fixtures.py`, and Bochs smoke rounds live in `tools/boot_tests.py`.
3. **Write a failing test first (TDD)**: add or extend a check in `tools/boot_tests.py` (list all 32 rounds with `python tools/build_os.py --list`) and run `python tools/verify.py --only <round>` (~8–11s) to observe the expected failure.
4. **Implement and re-run**: edit the target `.mtm` / `.ttm` file, re-run `python tools/verify.py --only <round>` until green, then run `python tools/verify.py` (or `--determinism` if image bytes changed) once at close-out.

## 6. Troubleshooting

See [`operations.md`](operations.md) §3 for the known pitfalls, including duplicated proxy variables that break Windows build shells, an injected `PYTHONPATH`, and a stale image under `--out DIR`. For a bad commit, roll back with a new inverse commit, never `reset --hard`.
