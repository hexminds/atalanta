---
title: Operations
doc_id: OPERATIONS
version: 0.3
status: Accepted
owner: funnyddq
last_reviewed: 2026-12-18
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
| Python | 3.9 | Build driver, documentation gates and generators; standard library only. |
| Bochs | any current release | Boot smoke test only; a test-time external tool, not a runtime dependency (ADR-0002). |

The former C11 scaffold and its CMake/C-compiler requirements have been removed (ADR-0002).

## 2. Build and test

The single build entry point is `tools/build_os.py`:

```sh
python tools/build_os.py            # compile, assemble, link and pack build/atalanta.img

# Boot smoke test (SKIPs when Bochs is not installed)
python tools/build_os.py --smoke
```

The build driver locates Matum, Tatum and Bochs in this order: environment variables, sibling repositories `../matum` and `../tatum`, then `PATH`. It produces a deterministic 10 MiB flat disk image and runs the Bochs boot smoke test over the `0xE9` debug port and COM1 (ADR-0002).

The documentation gates remain registered as CTest cases:

```sh
ctest --test-dir build -C Debug --output-on-failure
```

Outputs:

| Path | Content |
| --- | --- |
| `build/atalanta.img` | Bootable disk image, byte-identical across platforms |
| `build/*.asm`, `build/*.o`, `build/*.obj` | Intermediate Matum-generated assembly and Tatum objects |

## 3. Environment pitfalls

1. **Duplicated proxy variables in different cases** can break Windows build shells. Clear `https_proxy`, `HTTPS_PROXY`, `http_proxy` and `HTTP_PROXY` for the build shell.
2. **An injected `PYTHONPATH`** pointing at a sandbox shim can make Python gates fail on temporary file cleanup. Clear `PYTHONPATH` before running the gates.
3. **Missing `-C <Config>`** makes every multi-config CTest entry report `Not Run`; this is a usage error, not a regression.
4. **A stale `build/atalanta.img`** may be from an older source; delete the build tree and rebuild when behavior looks impossible.

## 4. Temporary outputs

Build logs and ad-hoc reports go to `temp/`, which is ignored. Nothing under `temp/` is a source of truth.

## 5. Release and rollback

- The project is pre-release; there is no packaged release yet.
- A bad commit is rolled back with a new inverse commit, never `reset --hard`.
- A generated artifact is restored by regenerating it, never by hand.
- Document versions are not downgraded when code is rolled back; a note is added under the same ADR.

## 6. Backup and recovery

The repository history is the backup. The boot image is reproducible from source. There is no server, database or external state to back up.
