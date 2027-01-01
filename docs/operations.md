---
title: Operations
doc_id: OPERATIONS
version: 0.16
status: Accepted
owner: funnyddq
last_reviewed: 2027-01-01
category: process
source_of_truth: true
---

# Operations

> This file is the **single source of truth for environment requirements, build commands, environment limits and rollback**. Build outputs are never committed.

## 1. Environment

| Requirement | Minimum | Notes |
| --- | --- | --- |
| Matum | sibling repository `../matum` | Compiler for `kernel/**` sources. |
| Tatum | sibling repository `../tatum` | Assembler and linker producing the boot image. |
| Python | 3.10 | Build driver, documentation gates and generators; standard library only. Commit hooks and `tools/doctor.py` reject Python < 3.10. |
| CMake | 3.21 | Registers the CTest document gates and reads `CMakePresets.json` (schema version 3); both `CMakeLists.txt` and the presets file declare the same 3.21 floor. Not needed for `tools/build_os.py`. |
| Ninja | any current release | Generator named by the `debug` and `release` presets in `CMakePresets.json`. |
| Bochs | any current release | Boot smoke test only; a test-time external tool, not a runtime dependency (ADR-0002). |

The former C11 scaffold and its CMake/C-compiler requirements have been removed (ADR-0002).

**Host scope**: Windows is the only implemented and CI-verified host for deterministic image production (`FR-01`, `INV-08`, ADR-0003). macOS `arm64` (Apple Silicon) is approved in future host scope by ADR-0046, pending slice implementation and native verification; `macos-latest` CI currently runs CMake/CTest only, while the image build and Golden byte-compare job runs on `windows-latest`.

## 2. Build and test

The single build entry point is `tools/build_os.py` (supporting LPT parallel Bochs via `-j N`, targeted `--only R1,R2`, `--fast` and `--list`), and the unified tiered verification orchestrator is `tools/verify.py` (see [`process/dev-test-playbook.md`](process/dev-test-playbook.md)):

```sh
python tools/verify.py --docs-only            # T0: 7 document/index/budget gates only
python tools/verify.py --only fb_console      # T1: build + targeted Bochs round(s) (TDD loop)
python tools/verify.py --fast                 # T2: doc gates + core 6-round parallel smoke + Golden
python tools/verify.py                        # T3: doc gates + CTest + full 32-round parallel smoke + Golden
python tools/verify.py --determinism          # T4: T3 + 2x build-only byte-identity check
python tools/build_os.py --build-only         # build only, skip the boot smoke test
python tools/build_os.py --out DIR            # copy the image to DIR and print its sha256
python tools/build_os.py --run-gui --persist  # GUI run (VBE 1024x768x32) keeping FAT32 root disk across launches (ADR-0012)
```

`--persist` requires `--run-gui` (otherwise `[error] --persist requires --run-gui`, exit 2). With `--persist` the FAT32 root disk is `<out_dir>/atalanta-persist-root.img` (`out_dir` = `--out DIR` or `dist/`): created from the deterministic root template on first use, reused untouched afterwards and kept when Bochs exits; the floppy stays a per-launch copy. Delete the file to reformat it. Use `python tools/build_os.py --run-gui --persist` for interactive persistent sessions (root `.bat`/`.ps1`/`.sh` wrappers are not used).

The boot smoke test SKIPs when Bochs is not installed.

The build driver delegates environment sanitization (removing `http_proxy`/`https_proxy`/`PYTHONPATH`/`PYTHONHOME` and case variants) and tool discovery to `tools/env_config.py` with a deterministic 6-level precedence: (1) CLI override, (2) environment variables (`MATUMC`/`MATUM_COMPILER`, `MATUM_TATUM`, `MATUM_TATUM_LINK`, `MATUM_BOCHS`), (3) gitignored `.atalanta.local.json` (copy `.atalanta.local.example.json` to override paths per machine without touching system `PATH`), (4) `PATH`, (5) repo-local `.tools/bin` (for prebuilt toolchain bundles), and (6) sibling repositories `../matum` and `../tatum` (newest `mtime` first) / standard OS Bochs install paths. On any newly cloned machine, run `python tools/doctor.py` (`--json` / `--strict`) first to verify Python, Git hooks, CMake/Ninja, `matumc`, `tatum`, `tatum-link`, Bochs ROMs and duplicate-case env hazards (see [`process/environment-reproducibility.md`](process/environment-reproducibility.md) for the full five-layer defense model).

The documentation gates remain registered as CTest cases driven by Ninja single-config presets (`CMakePresets.json`: `debug` → `build/debug`, `release` → `build/release`) via the cross-platform Python 3 entry point `tools/build.py` (which cleans proxy/`PYTHONPATH` variables and auto-locates Visual Studio-bundled CMake/Ninja on Windows):

```sh
python tools/build.py -c debug --test    # configure/build debug preset and run CTest
python tools/build.py -c both --test     # configure/build debug + release presets and run CTest
```

Equivalent direct CMake / CTest commands:

```sh
cmake --preset debug
cmake --build --preset debug
ctest --test-dir build/debug --output-on-failure
```

**Git commit hooks (Windows / Linux / macOS)**: the first `cmake` configure automatically sets local `core.hooksPath = .githooks` when `.git` is present (including `git worktree` checkouts), `CI` is unset, and `core.hooksPath` is not already configured; existing custom settings are left untouched, and `-DATALANTA_INSTALL_GIT_HOOKS=OFF` disables this behavior. For fresh clones before running CMake (or doc-only / `tools/build_os.py`-only workflows), either clone with `git clone -c core.hooksPath=.githooks <url>` or run `python tools/setup_hooks.py` (`--check` verifies, `--force` overrides an existing setting).

Outputs:

| Path | Content |
| --- | --- |
| `atalanta-floppy.img` + `atalanta-root.img` (via `--out DIR`) | 1.44 MiB boot floppy + 64 MiB FAT32 root disk; sha256 printed on every build |
| `<out_dir>/atalanta-persist-root.img` (with `--run-gui --persist`) | Persistent 64 MiB FAT32 root disk holding guest state; created on first persistent launch, reused untouched afterwards, never removed on exit; delete it to reformat |
| `<tmp>/mbr.bin`, `<tmp>/loader.bin`, `<tmp>/kernel.exe` | Intermediate Matum/Tatum outputs under a per-build temp dir, never committed |

## 3. Environment pitfalls

1. **Duplicated proxy variables in different cases** can break Windows build shells. Clear `https_proxy`, `HTTPS_PROXY`, `http_proxy` and `HTTP_PROXY` for the build shell.
2. **An injected `PYTHONPATH`** pointing at a sandbox shim can make Python gates fail on temporary file cleanup. Clear `PYTHONPATH` before running the gates.
3. **Missing `-C <Config>`** makes every multi-config CTest entry report `Not Run`; this is a usage error, not a regression.
4. **A stale image under `--out DIR`** may be from an older source; rebuild with `--out` to refresh it when behavior looks impossible.
5. **A persistent root disk that outlives fixture or format changes.** `--run-gui --persist` reuses `<out_dir>/atalanta-persist-root.img` across launches, so files seeded by an older `tools/fat32_format.py` are absent from it; a truncated or wrong-size file is rejected with `[error] ... delete it to reformat` and exit 2. Delete the file to reformat; a second concurrent Bochs using the same disk fails with `image locked` (BUG-001). Plain `--run-gui` without `--persist` remains ephemeral.

## 4. Temporary outputs

Build logs and ad-hoc reports go to `temp/`, which is ignored. Nothing under `temp/` is a source of truth.

## 5. Release and rollback

- The project is pre-release; there is no packaged release yet.
- A bad commit is rolled back with a new inverse commit, never `reset --hard`.
- A generated artifact is restored by regenerating it, never by hand.
- Document versions are not downgraded when code is rolled back; a note is added under the same ADR.

## 6. Backup and recovery

The repository history is the backup. The boot image is reproducible from source. There is no server, database or external state to back up.
