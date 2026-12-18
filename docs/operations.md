---
title: Operations
doc_id: OPERATIONS
version: 0.2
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
| Matum | sibling repository `../matum` | Compiler for `kernel/**` and `boot/**` sources. |
| Tatum | sibling repository `../tatum` | Assembler and linker producing the boot image. |
| Python | 3.9 | Documentation gates and generators only; standard library only. |
| QEMU | any current release | Boot smoke test only; a test-time external tool, not a runtime dependency. |

The C11 scaffold's former CMake/C-compiler requirements are superseded and remain only until the owner authorizes their removal.

## 2. Build and test

The single build entry point lives under `tools/` and is a P2 deliverable. Target command shapes (provisional until the entry point exists):

```sh
# Compile Matum sources to x86 assembly, assemble and link into a bootable image.
# Exact invocations are fixed by the first kernel ADR and recorded here when they exist.
tools/build.py            # or the root build script: sources -> atalanta.img

# Boot smoke test (SKIP 77 when QEMU is not installed)
ctest -R boot_smoke --output-on-failure
```

Until the kernel build owns its own runner, the existing documentation gates remain registered as CTest cases and run unchanged:

```sh
ctest --test-dir build -C Debug --output-on-failure
```

Outputs (target, P2):

| Path | Content |
| --- | --- |
| `build/atalanta.img` | Bootable disk image, byte-identical across platforms |
| `build/*.asm`, `build/*.o` | Intermediate Matum-generated assembly and Tatum objects |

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
