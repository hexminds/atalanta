---
title: Getting Started — compile, configure Bochs, boot
doc_id: GETTING-STARTED
version: 0.1
status: Accepted
owner: funnyddq
last_reviewed: 2026-12-18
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
| Python | 3.9 | Build driver and documentation gates; standard library only. |
| Bochs | any current release | Boot smoke test and interactive run; a test-time tool, not a runtime dependency (ADR-0002). |

The build driver resolves Matum, Tatum and Bochs in this order: the environment variables `MATUMC`, `MATUM_TATUM`, `MATUM_TATUM_LINK`, `MATUM_BOCHS`, then the sibling repositories `../matum` and `../tatum`, then `PATH`.

## 2. Build

The single build entry point is `tools/build_os.py`:

```sh
python tools/build_os.py              # compile, assemble, link, pack, then run the boot smoke test
python tools/build_os.py --build-only # build only, skip the boot smoke test
python tools/build_os.py --out DIR    # copy the image to DIR and print its sha256
```

It compiles the kernel with Matum, assembles and links the MBR, loader and kernel with Tatum, and packs a deterministic **10 MiB flat disk image**. The image geometry is fixed at `cylinders=20, heads=16, spt=63` (20 × 16 × 63 × 512 bytes ≈ 10 MiB). A per-build temp directory holds `mbr.bin`, `loader.bin` and `kernel.exe`; only the final image is of interest.

The build is deterministic: the same sources produce a byte-identical image (INV-08), and `--out` prints the sha256 on every build.

## 3. Boot smoke test

`python tools/build_os.py` ends by booting the image in Bochs headlessly and driving the console over COM1 and the `0xE9` debug port. Success looks like the banner `Matum x64 OS booted in 64-bit Long Mode!` followed by a `matum> ` prompt. If Bochs is not installed, the smoke test SKIPs and the command still reports a successful build.

## 4. Run interactively in Bochs (GUI)

The smoke test runs headless (`display_library: nogui`). To watch the kernel boot in a window, write a small `bochsrc` that reuses the same geometry and points at the image you produced with `--out`:

### 4.1 Write a `bochsrc`

```ini
memory: guest=32, host=32
romimage: file="<BochsDir>/BIOS-bochs-latest"
vgaromimage: file="<BochsDir>/VGABIOS-lgpl-latest"
ata0: enabled=1, ioaddr1=0x1f0, ioaddr2=0x3f0, irq=14
ata0-master: type=disk, path="atalanta.img", mode=flat, cylinders=20, heads=16, spt=63
boot: disk
com1: enabled=1, mode=file, dev=serial.log
port_e9_hack: enabled=1
```

Replace `<BochsDir>` with the directory that contains `BIOS-bochs-latest` and `VGABIOS-lgpl-latest`, and `atalanta.img` with the path produced by `python tools/build_os.py --out DIR`. This differs from the smoke-test configuration only in two ways: it keeps the GUI (no `display_library: nogui`) and it records COM1 to `serial.log` instead of a socket.

### 4.2 Boot

```sh
bochs -q -f bochsrc
```

The kernel boots from the disk image, prints the banner to the VGA console and the COM1 log, and drops to the `matum> ` prompt. `help`, `info`, `mem`, `echo` and `halt` are available at the prompt. Pressing the power button or running `halt` ends the session.

## 5. Troubleshooting

See [`operations.md`](operations.md) §3 for the known pitfalls, including duplicated proxy variables that break Windows build shells, an injected `PYTHONPATH`, and a stale image under `--out DIR`. For a bad commit, roll back with a new inverse commit, never `reset --hard`.
