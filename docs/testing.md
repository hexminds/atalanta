---
title: Testing Strategy
doc_id: TESTING
version: 0.38
status: Accepted
owner: funnyddq
last_reviewed: 2026-12-25
category: quality
source_of_truth: true
---

# Testing Strategy

> This file is the **single source of truth for test strategy and the verification matrix**. The process that surrounds it is in [`process/tdd-policy.md`](process/tdd-policy.md) and [`process/definition-of-done.md`](process/definition-of-done.md).

## 1. Strategy

- Tests describe behavior; they are not a snapshot of the implementation.
- The expected value comes from the specification, a manual derivation or an external reference — never from the implementation under test.
- A kernel behavior is verified in the cheapest environment that exercises it: pure Matum logic in a host unit test, machine state in the emulator boot smoke test.

### 1.1 Verification matrix

| Change type | Mandatory verification besides the build |
| --- | --- |
| Documentation / comments only | `check_docs.py`, `gen_test_docs.py --check`, `doc_version.py --check`; no build or ctest |
| Kernel logic (pure Matum) | Failing test first + boot smoke self-tests (`pmmtest`, `vmmtest`) |
| Bootloader / boot chain | Boot smoke test reaches the kernel entry (`root@hermes: /home/root #` prompt) |
| Console driver (clear/write) | Shell CLI `clear`/`echo` driven over COM1 in the boot smoke test |
| Adding or modifying CTest cases | Register in CMake + add a `test-cases.cmake` entry + regenerate `docs/test-cases.md` |
| Generated artifacts | Regenerate + the matching `--check` |
| Build configuration | Clean build in Debug and Release on at least one platform |

Changing tests, generated artifacts or configuration is not a documentation-only change.

## 2. Gates

| Gate | Command | CTest name |
| --- | --- | --- |
| Document framework | `python tests/check_docs.py --selftest` | `check_docs` |
| Test-case documentation sync | `python tests/gen_test_docs.py --check` | `test_docs_sync` |
| Document version lock | `python tests/doc_version.py --check` | `doc_version_check` |
| `.ai` index sync | `python tools/gen_ai_index.py --check` | `ai_index_check` |
| Context budgets | `python tools/check_context_budget.py` | `context_budget` |
| Context map sync | `python tools/gen_context_map.py --check` | `context_map_check` |

## 3. Tests

| Test | Covers |
| --- | --- |
| Boot smoke test | `tools/build_os.py` boots `atalanta-floppy.img` in Bochs and drives the shell over COM1 in twenty-two independent rounds: long-mode banner + shell CLI (`help`/`info`/`mem`/`echo`/`halt`), `#UD` panic, `#PF` panic, PMM self-test, VMM self-test, the FAT32 read + write round, the runtime guard panic via `santest`, the interactive debugger round (`dbg` -> `halt`), the VFAT long-file-name round (list, read, write and delete through both the long name and the 8.3 alias) and the shell `|` pipeline round (`echo hello | cat`, `emit 5000 | cat`, `ls / | cat`, bare `cat`, chained/mixed `|` composition and empty-side rejection), the shell stdin-consumers round (`wc`/`head`/`tail` file and pipeline cases) and the shell pipeline-redirect round (non-final `>`/`>>` redirection with empty-stdin hand-off), the shell-variables round (`$name = "value"` / `$name = 1` assignment, expansion, read-only `$PWD`/`$env:`, `pwd`/`exit`, `var: table full`), the relative-`cd` round (no `//etc` double slash) and the kernel-multitasking round (`spawn`/`ps`/`kill` plus timer preemption) and the shell Tab-completion round (command-name completion `hel<Tab>`/`in<Tab>`/`s<Tab><Tab>`, variable-name completion `echo $P<Tab>`/`echo $env:O<Tab>`/`echo $colo<Tab>`/`echo $c<Tab><Tab>`, plus `cat /HEL<Tab>` -> `cat /HELLO.TXT`, `cd /ho<Tab>` -> `cd /home/`, candidate listing and common-prefix extension), the kernel-heap-allocator self-test round (`heap` -> `Heap self-test: OK` plus the double-free guard panic) and the ring-3 user-mode round (`spawn hello` -> `hello from ring 3`, then `ps` shows the `hello` task gone after exit) and the per-task page-table isolation self-test round (`ptptest` -> `per-task pagetable: OK`) and the process/thread split self-test round (`proctest` -> `process/thread: OK`) and the disk KEX loading round (`start /bin/hello.kex` -> `hello from ring 3`, `start /bin/args.kex alpha beta` -> `argc=3 argv: /bin/args.kex alpha beta`, the `start: ...` rejection cases) |
| FAT32 read/write tests | The FAT32 round asserts the mount banner, `ls`/`cat` of the pre-seeded `HELLO.TXT` and the two-cluster `BIG.TXT` (`cat /BIG.TXT` spans the cluster chain 4 -> 5), a missing file (`cat: file not found`), and the create-or-overwrite path: `echo <text> > /WRITE.TXT` creates (`write ok`), a second and third redirect overwrite the same entry in place with shorter then longer content (both read back by `cat`) while `ls` still lists exactly one `WRITE.TXT`, and overwriting `/HELLO.TXT` replaces its content (`write ok` + `cat`); the multi-cluster round then creates a two-cluster file (`emit 5000 > /MULTI.TXT` prints `write ok`, `cat /MULTI.TXT` reads back the pattern), overwrite-shrinks the two-cluster `/BIG.TXT` to one cluster (`echo tiny > /BIG.TXT` prints `write ok`, `cat /BIG.TXT` returns `tiny`), overwrite-grows it to four clusters (`emit 16000 > /BIG.TXT` prints `write ok`, `cat /BIG.TXT` reads back the four-cluster pattern), rejects an oversized append (`emit 500 >> /BIG.TXT` prints `append: file too large` with `cat /BIG.TXT` unchanged) and appends across a cluster boundary (`emit 3200 >> /MULTI.TXT` prints `append ok`, `cat /MULTI.TXT` reads back the grown pattern); the append path then appends with `>>` to the `>`-created `/WRITE.TXT` and to `/HELLO.TXT` (`append ok` + `cat` returns original+appended) and `echo x >> /MISSING.TXT` reports `append: no such file`; the delete path then runs `rm /WRITE.TXT` and `rm /BIG.TXT` (`rm ok` for both) with `cat` reporting `cat: file not found` for each, `rm /MISSING.TXT` reports `rm: no such file`, and a follow-up `echo reuse-after-delete > /REUSED.TXT` prints `write ok` and reads back (`fat32_delete` check); the subdirectory round then creates a directory at runtime (`mkdir /SUB` prints `mkdir ok`), writes into it (`echo hi > /SUB/INSIDE.TXT` prints `write ok`), lists it (`ls /SUB` lists `INSIDE.TXT`), reads it (`cat /SUB/INSIDE.TXT` prints `hi`), enters it (`cd /SUB`) and reads by relative name (`cat INSIDE.TXT` prints `hi`), returns (`cd ..`), nests and removes a directory (`mkdir /SUB/NEST` prints `mkdir ok`, `rmdir /SUB/NEST` prints `rmdir ok`), rejects a non-empty `rmdir` (`rmdir /SUB` prints `rmdir: not empty`) and a path through a missing directory (`cat /NOPE/X` prints `cat: file not found`) (`fat32_subdir` check); the long-file-name round then seeds a long-named fixture `LongFileName.TXT` (alias `LONGFI~1.TXT`) in the root image, lists it (`ls /` shows `LongFileName.TXT`), reads it by its long name and by its alias (`cat /LongFileName.TXT` and `cat /LONGFI~1.TXT` both return `This is a long file name.`), creates a long-named file (`echo lfn-write > /MyLongFile.TXT` prints `write ok`), reads it back through both names (`cat /MyLongFile.TXT` and `cat /MYLONG~1.TXT` both return `lfn-write`) and deletes both files (`rm` -> `rm ok`, then `cat: file not found`) (`fat32_lfn_read`/`fat32_lfn_write`/`fat32_lfn_delete` checks) |
| Panic contract tests | Boot 2/3/7 of the smoke test assert the ADR-0004 panic fields in order: a `PANIC code=<code> desc=<name>` first line, then for exceptions the 15-GPR dump, `vec`/`err`/`rip`/`cs`/`rflags`, and `cr2` only for `#PF` (`code=6 desc=#UD` for `ud`; `code=14 desc=#PF cr2=0xDEADBEEF` for `pf`); storage errors and runtime guard violations reuse the same line with stable codes (`0x80` ATA, `0x81` FAT32, `0x90` guard) |
| Runtime guard test | Boot 7 runs `santest`, which calls `guard(0, "santest")`, and asserts `PANIC code=144 desc=santest` over COM1 (ADR-0009); the three defensive guards (shell command buffer, PMM frame scan, FAT32 directory-entry offset) are not triggered by the smoke test |
| Interactive debugger test | Boot 8 sends `dbg` over COM1 and asserts `DEBUG stop=entry` + `dbg> `; `regs` prints `rip=0x` and `rflags=0x`; `w 0x9000 41 42 43 44` -> `OK` and `x 0x9000 4` -> `41 42 43 44`; `bp` + `c` -> `DEBUG stop=bp`; `bl`/`bc` -> `OK`; `si` -> `DEBUG stop=step`; `c` returns to the shell prompt; `halt` -> `System halted.`; error paths assert `ERR range` and `ERR unknown` (ADR-0011, `interactive_debugger` check) |
| Shell `|` pipeline test | Boot 10 of the smoke test runs the single-stage and chained `|` operator plus `|` composed with `>`/`>>` on the final stage (ADR-0018, ADR-0019): `echo hello | cat` prints `hello`, `emit 5000 | cat` prints the `emit` pattern, `ls / | cat` prints the root listing, `echo hello | cat | cat` prints `hello`, `ls / | cat | cat` prints the root listing, `echo hi | cat > /PIPE.TXT` prints `write ok` and a follow-up `cat /PIPE.TXT` returns `hi`, `emit 1000 | cat >> /PIPE.TXT` prints `append ok`, a bare `cat` with no pipe prints `cat: missing path`, and an empty stage (`echo a | | cat`, `| cat`, `echo a |`) prints `pipeline: missing command` (`shell_pipeline` check) |
| Shell stdin consumers test | Boot 11 of the smoke test runs the three stdin consumers `wc`/`head`/`tail` (ADR-0020): `wc /HELLO.TXT` prints `1 3 22`, `wc /BIG.TXT` prints `0 1 5000`, `head /HELLO.TXT` and `tail /HELLO.TXT` print `Hello Atalanta FAT32!`, `echo hello world | wc` prints `1 2 12`, `echo hello | head` and `echo hello | tail` print `hello`, and `ls / | wc` prints `6 6 48`; a bare `wc`/`head`/`tail` with no path and no pipe prints `<cmd>: missing input`; `wc /MISSING.TXT` prints `wc: file not found` (`stdin_consumers` check) |
| Shell pipeline-redirect test | Boot 12 of the smoke test runs non-final `>`/`>>` redirection and the streaming stdin hand-off (ADR-0021): `echo saved > /FILE.TXT | wc` prints `write ok` then `0 0 0` and a follow-up `cat /FILE.TXT` prints `saved`, `echo x >> /FILE.TXT | wc` prints `append ok` then `0 0 0`, `echo a | wc > /COUNT.TXT | head` prints `write ok` and a follow-up `cat /COUNT.TXT` prints `1 1 2`; the retired `pipeline: unsupported` message is asserted absent on a former `echo a | b > c | d`-style line, and an empty stage still prints `pipeline: missing command` (`pipeline_redirect` check) |
| Shell variables test | Boot 13/14 of the smoke test run the shell-variable assignment, expansion, read-only/table-full semantics and variable-reference assignment (ADR-0022, amended by ADR-0025, ADR-0028): `$x = "hello"` then `echo $x` prints `hello`, `$n = 42` then `echo $n` prints `42`, `$b = $x` then `echo $b` prints `hello`, `$c = $n` then `echo $c` prints `42`, `$d = $PWD` then `echo $d` prints `/home/root`, `$os = $env:OS` then `echo $os` prints `Matum x64 OS`, `$miss = $nope` prints `var: not found`, `$e = ""` is silent, `$bad = OK` and `$u = "oops` each print `set: expected quoted value`, `$PWD = x` and `$env:OS = x` print `set: read-only`, `echo $env:NOPE`/`echo $nope` print `var: not found`, `pwd`/`echo $PWD` print `/home/root` (then `/SUB` after `cd /SUB`), and a 17th distinct variable prints `var: table full` (`shell_vars`, `shell_var_table_full` checks) |
| Kernel multitasking test | Boot 16 of the smoke test runs the preemptive round-robin scheduler (ADR-0026): `ps` shows `0 main running`; `spawn busy` prints `spawn ok id=1` and the shell still answers (a CPU-bound task does not stall it), then `ps` lists `1 busy runnable` and `kill 1` prints `kill ok`; `spawn worker` prints `spawn ok id=1` then reads `worker 0`..`worker 4` before `kill 1` prints `kill ok`; the final `ps` shows only task 0; `spawn` prints `spawn: missing name`, `spawn nope` prints `spawn: bad name`, and `kill 0` prints `kill: bad id` (`kernel_multitask` check) |
| Shell Tab completion test | Boot 17 of the smoke test runs the line-editor Tab completion (ADR-0027, ADR-0029, ADR-0030): `cd /` then `$color = "red"` and `$count = "7"` (silent), `echo $P<Tab>` completes to `echo $PWD` (Enter prints the current path), `echo $env:O<Tab>` completes to `echo $env:OS` (Enter prints `Matum x64 OS`), `echo $colo<Tab>` completes to `echo $color` (Enter prints `red`), `echo $c<Tab><Tab>` extends `$c` to `$co` and lists the `$color`/`$count` candidates, `hel<Tab>` completes to `help` (Enter prints `Commands: help clear`), `in<Tab>` completes to `info` (Enter prints `Matum x64 OS | Long Mode`), `s<Tab><Tab>` lists the `santest`/`spawn` candidates (Enter on the uncompleted `s` prints `Unknown command: s`), `cat HEL<Tab>` completes to `cat HELLO.TXT` (prints `Hello Atalanta FAT32!`), `cat /HEL<Tab>` completes to `cat /HELLO.TXT`, and `cd /ho<Tab>` completes to `cd /home/` (prompt `root@hermes: /home #`), `ls /aa<Tab><Tab>` after creating `aa1.txt`/`aa2.txt` lists both candidates, and `ls /foo<Tab>` after creating `foobar1.txt`/`foobar2.txt` extends the common prefix to `ls /foobar` (`shell_tab_complete` check) |
| Ring-3 user mode test | Boot 19 of the smoke test runs the ring-3 privilege boundary (ADR-0034): `spawn hello` prints `spawn ok id=1` and reads `hello from ring 3` over COM1 (printed through the `syscall` `putstr` path), then `ps` lists only `0 main running` (the `hello` task freed its slot and its kernel + user stacks through the `exit` syscall) and `halt` prints `System halted.`; the existing `kernel_multitask` check and all prior checks still pass (`ring3_hello` check) |
| Ring-3 per-process address spaces test | Boot 20 of the smoke test runs the per-task page-table isolation self-test (ADR-0035, TC-036): `ptptest` walks the kernel mapping (`PML4[0]`/`PDPT[0]`/`PD[0]`) and asserts the kernel image is supervisor-only (`U/S` clear) and prints `per-task pagetable: OK`; the existing `ring3_hello`, `kernel_multitask` and all prior checks still pass (`per_task_pagetable` check) |
| Static KEX execution | The `kex_load` boot check runs `spawn hello` from the Matum/Tatum-built image, checks the output and process exit, and verifies two fast syscalls through `kexstat` (TC-038). |
| Disk KEX loading and `start` | Boot 22 of the smoke test runs `kex_disk_exec` (ADR-0038, TC-040): `start /bin/hello.kex` prints `start ok id=1` then the process prints `hello from ring 3`; `start /bin/args.kex alpha beta` prints `start ok id=1` then `argc=3 argv: /bin/args.kex alpha beta`; each run is followed by `ps` showing only `0 main running` (the exited process was reclaimed); `start` prints `start: missing path`, `start /bin/missing.kex` prints `start: file not found`, `start /bin` prints `start: not a file`, `start /bin/TOOLARGE.BIN` prints `start: file too large`, `start /HELLO.TXT` and `start /BIG.TXT` print `start: invalid image`, and a 17-argument line prints `start: too many arguments`; the existing `heap` self-test still passes (`kex_disk_exec` check) |
| User string validation | The `putstr_validation` boot check runs `putstrtest` against synthetic user mappings, including page crossings, invalid addresses, permission failures, the 4096-byte bound and dispatcher errors (TC-039). |
| KEX load-view validation | The `kex_validation` boot check runs `kextest` on a synthetic header and verifies CRC, malformed ranges, W^X and required directory rejection, page permissions, zero-filled memory and initial stack layout. The linked KEX is also checked for RX/R/RW permissions and BSS zero-fill (TC-038). |
| Process/thread model test | Boot 21 of the smoke test runs the process/thread split self-test (ADR-0036, TC-037): `proctest` asserts a ring-3 process owns a private `CR3` plus an executable code page (W^X, NX clear) while its threads share that `CR3` and map non-executable (NX) user stacks, then prints `process/thread: OK`; `spawn hello` still prints `hello from ring 3` and `ps` shows the `hello` task gone; the existing `ring3_hello`, `per_task_pagetable`, `kernel_multitask` and all prior checks still pass (`process_thread` check) |
| Build determinism | `pack_floppy` + `fat32_format.format_fat32()` write two fixed images — a 1.44 MiB boot floppy and a 64 MiB FAT32 root — byte-identical across identical sources (INV-08) |
| Persistent root disk launcher check | `persist_disk` (no Bochs) exercises `prepare_gui_disks`/`cleanup_gui_disks` per ADR-0012 in a temp directory: a non-persistent launch creates both per-launch copies and removes them on cleanup; the first `--persist` launch creates `atalanta-persist-root.img` from the root template and cleanup keeps it; a simulated guest write survives a second prepare and cleanup; an existing wrong-size disk raises `ValueError` and stays unchanged. It counts toward the build checks: 39 passed by default (build + persist + 37 boot), 40 with `--check-golden`, 3 with `--build-only --check-golden` |
| Golden image comparison | `build_os.py --check-golden` parses the checked-in `tools/golden-images.sha256` manifest and fails on a missing manifest, an unknown image name or a hash mismatch (ADR-0007) |

The build driver prints `N passed, M failed`; a non-zero exit code means failure. New behavior needs at least one normal-path and one error-path case.

## 4. External dependencies

The kernel links nothing external (INV-05). Bochs is the only test-time external tool; when Bochs is absent the build driver reports `[skip] bochs not found` and falls back to build-only. A missing toolchain (Matum or Tatum) fails the build; SKIP is not a pass.

## 5. Golden policy

Build determinism is a property of the fixed image layout, not a hand-kept blob: identical sources always produce the same bytes. The Golden comparison (ADR-0007) is a checked-in sha256 manifest (`tools/golden-images.sha256`), not full image blobs: `build_os.py --check-golden` asserts the freshly built images against it, and the manifest is updated in the same commit only when the layout change is intended.

## 6. Test data

Test data lives beside the test that consumes it and is read-only. Generated test data is produced at run time in the build directory.

## 7. Forbidden practices

- Using the implementation's own output as the expected value.
- Changing an assertion, deleting a case or skipping a suite to make a run green.
- Reporting a test as run when it was not.
- Treating SKIP 77 as success.

## 8. Reporting

Test reports follow [`process/definition-of-done.md`](process/definition-of-done.md) §7 and contain measured numbers: pass count, fail count and any SKIP with its reason.
