---
title: Development Roadmap
doc_id: PLAN-ROADMAP
version: 0.58
status: Accepted
owner: funnyddq
last_reviewed: 2027-01-01
category: plan
source_of_truth: true
---

# Development Roadmap

> This file is the **single source of truth for phases and acceptance**. The current state is in [`../development-status.md`](../development-status.md); execution rules are in [`../process/ai-workflow.md`](../process/ai-workflow.md).

## 1. Phase P1 — Foundation (complete)

| Task group | Content | Level | Acceptance |
| --- | --- | --- | --- |
| P1.1 | Documentation framework and gates | L1 | All gate scripts pass and self-test |
| P1.2 | `.ai` collaboration runtime (card, handoff, indexes) | L1 | Indexes regenerate with zero diff |
| P1.3 | CI matrix | L1 | Gates run on three platforms |

The C11 CLI scaffold built during the first P1 pass was removed with the P2 kernel (ADR-0002); see [`../technology-selection.md`](../technology-selection.md) §2. Acceptance evidence is recorded in [`../../tracking/development-log.md`](../../tracking/development-log.md) and measured in [`../development-status.md`](../development-status.md).

## 2. Phase P2 — First bootable kernel (complete)

Implemented per ADR-0002, which fixed the boot image format, the long-mode handoff and the Tatum-assembly bootloader. Evidence is recorded in TC-002 and [`../../tracking/development-log.md`](../../tracking/development-log.md); the acceptance cells below are met by `tools/build_os.py`.

| Task group | Content | Level | Acceptance |
| --- | --- | --- | --- |
| P2.1 | Boot image format and bootloader | L2 | Boot smoke test reaches the kernel entry (`matum> ` prompt) |
| P2.2 | Kernel entry + CPU init (stack, GDT, mode switch, IDT, minimal ISR) | L2 | Boot smoke test reaches post-init without faulting |
| P2.3 | VGA console driver (clear + write) | L2 | Console contract tests pass (`clear`/`echo` over COM1) |
| P2.4 | Deterministic build entry (`tools/`) producing a byte-identical image | L2 | Repeated builds compare equal; cross-platform comparison is NFR-04 |

Exit criteria for P2: requirements, design, the ADR, tests and documentation are all updated in the same batch; the boot smoke test passes under Bochs; and the superseded C11 scaffold is removed with its tests. All are met.

## 3. Phase P3 — Hardening (complete; cross-host byte-identity deferred)

| Item | Trigger |
| --- | --- |
| Boot-time debugger protocol | Done (TC-004 / ADR-0004): stable `PANIC code=… desc=…` protocol + 15-GPR dump; an interactive debugger is still deferred |
| Golden image comparison | Done (TC-007 / ADR-0007): a checked-in sha256 manifest (`tools/golden-images.sha256`) plus `--check-golden`; the CI `build-image` job checks the manifest on pass 1 and byte-compares both images across two passes |
| Sanitizer equivalents for Matum/Tatum | Done (TC-009 / ADR-0009): `guard(cond, desc)` panics with stable code `0x90`, three invariant sites are guarded and `santest` + `sanity_guard` make the path assertable; compiler instrumentation and a stack canary remain a non-goal until Matum gains an instrumentation pass |
| NFR-04 cross-host byte-identity (Linux/macOS) | When Matum's `x64-freestanding` target is ported to Linux/macOS; the Windows host CI build is done (TC-003 / ADR-0003) |
| Documentation site | Done (TC-005 / ADR-0005): VitePress renders `docs/**` as a derived view plus a compile/Bochs/boot getting-started guide |

| Task group | Content | Level | Acceptance |
| --- | --- | --- | --- |
| P3.1 | Hardening items (panic protocol, Golden image comparison, runtime guards, documentation site) | L2 | Listed Done items have measured evidence; only NFR-04 cross-host stays deferred |
| P3.2 | Sanitizer equivalents for Matum/Tatum | L2 | `build_os.py --check-golden` reports 14 passed / 0 failed including `sanity_guard` |

Exit criteria for P3: requirements, design, the ADR, tests and documentation are all updated in the same batch; the boot smoke test passes under Bochs. All non-deferred items are met.

## 4. Phase P4 — Filesystem (complete)

Implemented per ADR-0006 (read) and ADR-0008 (minimal single-cluster write), which split the boot medium from the data medium: a raw 1.44 MiB boot floppy plus a full-disk FAT32 data disk mounted at `/`. Evidence is recorded in TC-006, TC-008 and [`../../tracking/development-log.md`](../../tracking/development-log.md); the acceptance cells below are met by `tools/build_os.py`.

| Task group | Content | Level | Acceptance |
| --- | --- | --- | --- |
| P4.1 | Floppy boot + separate full-disk FAT32 data disk (superfloppy) | L2 | Bochs boots `floppya` with `ata0-master` attached (`fat32_mount` check) |
| P4.2 | ATA PIO block driver (LBA28, polled, no IRQ14) | L2 | The kernel reads the FAT32 volume off `ata0-master` (`fat32_mount` check) |
| P4.3 | Read-only FAT32 driver + single-mount VFS at `/` with `ls`/`cat` | L2 | `ls /` lists `HELLO.TXT` and `cat /HELLO.TXT` returns the expected bytes (`fat32_list`/`fat32_cat` checks) |
| P4.4 | Minimal FAT32 write + shell `>` redirection (`echo <text> > /NAME`) | L2 | A redirect creates a single-cluster file that `ls` lists and `cat` reads back; a second redirect to the same name reports `write: file exists` (`fat32_write` check) |

Exit criteria for P4: requirements, design, the ADR, tests and documentation are all updated in the same batch; the two-image build is deterministic (INV-08); and the boot smoke test passes under Bochs. All are met.

## 5. Phase P5 — FAT32 overwrite and interactive debugger (done)

P5.1 is implemented per ADR-0010 (TC-010); P5.2 is implemented per ADR-0011 (TC-011). Out of P5 scope and still deferred: delete, long file names, subdirectories, writable multi-cluster files and the `|` pipeline.

| Task group | Content | Level | Acceptance |
| --- | --- | --- | --- |
| P5.1 | FAT32 in-place overwrite through `>` redirection (TC-010 / ADR-0010) — Done: create-or-overwrite for single-cluster 8.3 files, stable failure messages, two-cluster `BIG.TXT` fixture | L2 | Overwriting an existing single-cluster file via `echo <text> > /NAME` prints `write ok`, `cat` returns the new content and the entry appears once; a multi-cluster target is rejected with `write: file too large` without changing its bytes (`fat32_overwrite` check) |
| P5.2 | Interactive debugger monitor over COM1 (TC-011 / ADR-0011) — Done: `dbg` stop hook, `#BP`/`#DB` stops, registers/memory/software breakpoints/single-step/continue | L2 | The boot smoke test enters the monitor via `dbg`, asserts `DEBUG stop=entry`/`stop=bp`/`stop=step`, a memory write/read round-trip, breakpoint list/clear and return to the shell (`interactive_debugger` check), with the existing boot checks unchanged |

Exit criteria for P5: requirements, design, ADRs, tests and documentation are all updated in the same batch; the two-image build stays deterministic (INV-08) with `tools/golden-images.sha256` regenerated; and the boot smoke test passes under Bochs. All are met.

## 6. Phase P6 — Persistent interactive root disk (complete)

P6.1 landed ahead of P5.2 per ADR-0012 (TC-012) so interactive `--run-gui --persist` sessions keep their FAT32 files across launches; P5.2 (TC-011 / ADR-0011) is now done.

| Task group | Content | Level | Acceptance |
| --- | --- | --- | --- |
| P6.1 | Persistent FAT32 root disk for interactive runs (TC-012 / ADR-0012) — Done: `--run-gui --persist` creates/reuses/keeps `<out_dir>/atalanta-persist-root.img`, `persist_disk` build check | L2 | `python tools/build_os.py --check-golden` reports `[PASS] persist_disk` with 18 passed / 0 failed; a non-persistent launch still removes both per-launch copies; golden image hashes are unchanged (`persist_disk` also passes under `--build-only --check-golden`, 3 passed / 0 failed) |

Exit criteria for P6: FR-13, the design documents, ADR-0012, the `persist_disk` check and the documentation are updated in the same batch; golden hashes are unchanged. All are met.

## 7. Phase P7 — FAT32 append (`>>`) redirection (done)

P7.1 is implemented per ADR-0013 (TC-013). Out of P7 scope and still deferred: delete, append to multi-cluster files, long file names, subdirectories, writable multi-cluster files and the `|` pipeline.

| Task group | Content | Level | Acceptance |
| --- | --- | --- | --- |
| P7.1 | FAT32 append through `>>` redirection (TC-013 / ADR-0013) — append to an existing single-cluster 8.3 file, stable `append ok`/`append: no such file`/`append: file too large`/`append: not a file` messages, no cluster allocation or FAT write | L2 | The boot smoke test appends to a `>`-created file and to `/HELLO.TXT` and reads back original+appended with `cat`; `>>` to a missing name, a multi-cluster target and a directory reports the stable messages; the `fat32_append` check passes and the existing boot checks stay unchanged |

Exit criteria for P7: FR-14, the design documents, ADR-0013, the `fat32_append` check and the documentation are updated in the same batch; the floppy golden hash is regenerated because the kernel changes (the root image hash is unchanged). All are met.

## 8. Phase P8 — FAT32 delete (`rm`) (done)

P8.1 is implemented per ADR-0014 (TC-014). Out of P8 scope and still deferred: append to multi-cluster files, long file names, subdirectories, writable multi-cluster files and the `|` pipeline.

| Task group | Content | Level | Acceptance |
| --- | --- | --- | --- |
| P8.1 | FAT32 delete through the `rm` shell command (TC-014 / ADR-0014) — delete an existing single-cluster or multi-cluster 8.3 regular file by freeing its whole cluster chain in both FAT copies and tagging its directory entry free, stable `rm ok`/`rm: no such file`/`rm: not a file`/`rm: missing path` messages, no FSInfo update | L2 | The boot smoke test deletes a `>`-created single-cluster file and the two-cluster `/BIG.TXT` (`rm ok` for both) and reads back `cat: file not found` for each; `rm /MISSING.TXT` reports `rm: no such file`; a follow-up `echo reuse-after-delete > /REUSED.TXT` prints `write ok` and `cat` reads it back; the `fat32_delete` check passes and the existing boot checks stay unchanged |

Exit criteria for P8: FR-15, the design documents, ADR-0014, the `fat32_delete` check and the documentation are updated in the same batch; the floppy golden hash is regenerated because the kernel changes (the root image hash is unchanged). All are met.

## 9. Phase P9 — Writable multi-cluster files (done)

P9.1 is implemented per ADR-0015 (TC-015). Out of P9 scope and still deferred: long file names and the `|` pipeline.

| Task group | Content | Level | Acceptance |
| --- | --- | --- | --- |
| P9.1 | Writable multi-cluster files through `>`/`>>` (TC-015 / ADR-0015) — the capture buffer grows to four clusters (`u8[16384]`), a new `emit <n>` shell command generates deterministic test content, and `>`/`>>` create, overwrite and append a regular 8.3 file up to four clusters by allocating, linking, zero-padding or freeing clusters to grow or shrink its chain; result code `5` maps to `append: no space` | L2 | The boot smoke test creates a two-cluster file (`emit 5000 > /MULTI.TXT` prints `write ok`), overwrite-shrinks the two-cluster `/BIG.TXT` to one cluster (`echo tiny > /BIG.TXT` prints `write ok`), overwrite-grows it to four clusters (`emit 16000 > /BIG.TXT` prints `write ok`), rejects an oversized append (`emit 500 >> /BIG.TXT` prints `append: file too large` with `cat` unchanged) and appends across a cluster boundary (`emit 3200 >> /MULTI.TXT` prints `append ok`); the `fat32_multicluster` check passes and the existing boot checks stay unchanged |

Exit criteria for P9: FR-16, the design documents, ADR-0015, the `fat32_multicluster` check and the documentation are updated in the same batch; the floppy golden hash is regenerated because the kernel changes (the root image hash is unchanged). All are met.

## 10. Phase P10 — FAT32 subdirectories (done)

P10.1 is implemented per ADR-0016 (TC-016). Out of P10 scope and still deferred: long file names and the `|` pipeline.

| Task group | Content | Level | Acceptance |
| --- | --- | --- | --- |
| P10.1 | FAT32 subdirectories through `mkdir`/`cd`/`rmdir` (TC-016 / ADR-0016) — a kernel-global current directory (`g_cwd_cluster`, initialized to the root cluster), component-wise path resolution that walks `.`/`..` and 8.3 directory entries, and the directory primitives generalized to take a `dir_cluster`; `mkdir`/`cd`/`rmdir` create, enter and remove an empty directory (writing `.`/`..` dot entries with attribute `0x10`), while `ls`/`cat`/`rm`/`>`/`>>` operate on nested absolute and relative paths | L2 | The boot smoke test creates a directory at runtime (`mkdir /SUB` prints `mkdir ok`), writes into it (`echo hi > /SUB/INSIDE.TXT` prints `write ok`), lists it (`ls /SUB` lists `INSIDE.TXT`), reads it (`cat /SUB/INSIDE.TXT` prints `hi`), enters it (`cd /SUB`) and reads by relative name (`cat INSIDE.TXT` prints `hi`), returns (`cd ..`), nests and removes a directory (`mkdir /SUB/NEST` prints `mkdir ok`, `rmdir /SUB/NEST` prints `rmdir ok`), rejects a non-empty `rmdir` (`rmdir /SUB` prints `rmdir: not empty`) and a path through a missing directory (`cat /NOPE/X` prints `cat: file not found`); the `fat32_subdir` check passes and the existing boot checks stay unchanged |

Exit criteria for P10: FR-17, the design documents, ADR-0016, the `fat32_subdir` check and the documentation are updated in the same batch; the floppy golden hash is regenerated because the kernel changes (the root image hash is unchanged). All are met.

## 11. Phase P11 — FAT32 long file names (done)

P11.1 is implemented per ADR-0017 (TC-017). Out of P11 scope and still deferred: the `|` pipeline.

| Task group | Content | Level | Acceptance |
| --- | --- | --- | --- |
| P11.1 | FAT32 VFAT long file names through `ls`/`cat`/`rm`/`>`/`>>`/`mkdir`/`rmdir` (TC-017 / ADR-0017) — long names stored as UTF-8 in the kernel and UTF-16LE on disk, a generated 8.3 short alias with a checksum, and an LFN-aware delete that frees the LFN entries together with the short entry; `tools/fat32_format.py` seeds a long-named fixture so the read path is verified against a reference implementation | L2 | The boot smoke test lists `LongFileName.TXT` (`ls /`), reads it by its long name and its alias (`cat /LongFileName.TXT` and `cat /LONGFI~1.TXT` both return `This is a long file name.`), creates a long-named file (`echo lfn-write > /MyLongFile.TXT` prints `write ok`), reads it back through both names, and deletes both files (`rm` -> `rm ok`, then `cat: file not found`); the `fat32_lfn_read`/`fat32_lfn_write`/`fat32_lfn_delete` checks pass and the existing boot checks stay unchanged |

Exit criteria for P11: FR-18, the design documents, ADR-0017, the three `fat32_lfn_*` checks and the documentation are updated in the same batch; both golden hashes are regenerated (the kernel changed and the root image gained the long-named fixture). All are met.

## 12. Phase P12 — Shell `|` pipeline (done)

P12.1 is implemented per ADR-0018 (TC-018). Chained `|` and `|` composed with `>`/`>>` were out of P12 scope and are composed per P13 (ADR-0019 / TC-019); still deferred: any stdin consumer other than bare `cat`.

| Task group | Content | Level | Acceptance |
| --- | --- | --- | --- |
| P12.1 | Single-stage `|` pipeline through the shell (TC-018 / ADR-0018) — a single `|` splits a line into a left and right command, the left command's captured stdout (`g_capture_buf`) is promoted to the right command's stdin (`g_stdin_active`/`g_stdin_len`), and bare `cat` echoes that stdin; stable `pipeline: unsupported` / `pipeline: missing command` messages | L2 | The boot smoke test runs `echo hello | cat` (prints `hello`), `emit 5000 | cat` (prints the `emit` output) and `ls / | cat` (prints the root listing); a bare `cat` with no pipe prints `cat: missing path`; the `shell_pipeline` check passes and the existing boot checks stay unchanged |

Exit criteria for P12: FR-19, the design documents, ADR-0018, the `shell_pipeline` check and the documentation are updated in the same batch; the floppy golden hash is regenerated because the kernel changes (the root image hash is unchanged). All are met.

## 13. Phase P13 — Shell chained `|` pipeline with `>`/`>>` composition (done)

P13.1 is implemented per ADR-0019 (TC-019). Out of P13 scope and still deferred: additional stdin consumers (`wc`/`head`/`tail`), `>`/`>>` in a non-final stage, and a general streaming stdin abstraction.

| Task group | Content | Level | Acceptance |
| --- | --- | --- | --- |
| P13.1 | Chained `|` and `|` + `>`/`>>` composition through the shell (TC-019 / ADR-0019) — a line splits on `|` into N stages run left-to-right; each non-final stage's captured stdout is copied into a second `g_stdin_buf` for the next stage, bare `cat` echoes that stdin, and a `>`/`>>` on the final command redirects its stdout with POSIX semantics; stable `pipeline: unsupported` / `pipeline: missing command` messages | L2 | The boot smoke test runs `echo hello | cat | cat` (prints `hello`), `ls / | cat | cat` (prints the root listing), `echo hi | cat > /PIPE.TXT` (prints `write ok`, then `cat /PIPE.TXT` returns `hi`) and `emit 1000 | cat >> /PIPE.TXT` (prints `append ok`); a `>`/`>>` in a non-final stage (`echo a | b > c | d`) prints `pipeline: unsupported`; an empty stage (`echo a | | cat`) prints `pipeline: missing command`; the `shell_pipeline` check passes and the existing boot checks stay unchanged |

Exit criteria for P13: FR-20, the design documents, ADR-0019, the `shell_pipeline` check and the documentation are updated in the same batch; the floppy golden hash is regenerated because the kernel changes (the root image hash is unchanged). All are met.

## 14. Phase P14 — Shell stdin consumers `wc`/`head`/`tail` (done)

P14.1 is implemented per ADR-0020 (TC-020). Out of P14 scope and still deferred: `>`/`>>` in a non-final stage, and a general streaming stdin abstraction.

| Task group | Content | Level | Acceptance |
| --- | --- | --- | --- |
| P14.1 | Three stdin consumers `wc`/`head`/`tail` through the shell (TC-020 / ADR-0020) — each reads a file path or (with no path) the piped stdin from `g_stdin_buf`; `wc` prints `<lines> <words> <bytes>` (whitespace-split words), `head`/`tail` print the first/last 10 lines (no flags), `tail` buffers the whole ≤ 16384-byte input in the reused `g_stdin_buf`; stable `<cmd>: missing input` / `<cmd>: file not found` messages | L2 | The boot smoke test runs `wc /HELLO.TXT` (prints `1 3 22`), `wc /BIG.TXT` (prints `0 1 5000`), `head /HELLO.TXT` and `tail /HELLO.TXT` (print `Hello Atalanta FAT32!`), `echo hello world | wc` (prints `1 2 12`), `echo hello | head` and `echo hello | tail` (print `hello`) and `ls / | wc` (prints `5 5 44`); a bare `wc`/`head`/`tail` prints `<cmd>: missing input` and `wc /MISSING.TXT` prints `wc: file not found`; the `stdin_consumers` check passes and the existing boot checks stay unchanged |

Exit criteria for P14: FR-21, the design documents, ADR-0020, the `stdin_consumers` check and the documentation are updated in the same batch; the floppy golden hash is regenerated because the kernel changes (the root image hash is unchanged). All are met.

## 15. Phase P15 — Shell pipeline completion (done)

P15.1 is implemented per ADR-0021 (TC-021) and covers the two items left on ADR-0019 §5: `>`/`>>` in a non-final stage and a general streaming stdin abstraction. Out of P15 scope and still deferred: none of the ADR-0019 §5 items remain; a true concurrent streaming model stays a non-goal until the kernel gains multitasking.

| Task group | Content | Level | Acceptance |
| --- | --- | --- | --- |
| P15.1 | Non-final `>`/`>>` redirection plus a streaming stdin abstraction through the shell (TC-021 / ADR-0021) — a non-final stage carrying `>`/`>>` runs the existing redirection path and feeds empty stdin to the next stage (POSIX `a > f | b`), `pipeline: unsupported` is retired, and `cat`/`wc`/`head`/`tail` share one `stdin_getc()` byte-reader over a buffer-or-file source with unchanged output | L2 | The boot smoke test runs `echo saved > /FILE.TXT | wc` (prints `write ok` then `0 0 0`, then `cat /FILE.TXT` prints `saved`), `echo x >> /FILE.TXT | wc` (prints `append ok` then `0 0 0`) and `echo a | wc > /COUNT.TXT | head` (prints `write ok`, then `cat /COUNT.TXT` prints `1 1 2`); an empty stage still prints `pipeline: missing command`; the existing `shell_pipeline`/`stdin_consumers` checks stay unchanged (the `pipeline_redirect` check) |

Exit criteria for P15: FR-22, the design documents, ADR-0021, the `pipeline_redirect` check and the documentation are updated in the same batch; the floppy golden hash is regenerated because the kernel changes (the root image hash is unchanged). All are met.

## 16. Phase P16 — Hermes shell variables, `$env:` and prompt (done)

P16.1 is implemented per ADR-0022 (TC-022), with the prompt marker amended by ADR-0023 (TC-023), superseded by ADR-0024 (TC-024), and the assignment value narrowed to double-quoted strings or bare decimal literals by ADR-0025 (TC-025), then extended to accept a variable reference by ADR-0028 (TC-028): the shell is renamed **Hermes** with a UNIX-style root prompt carrying the working directory (`root@hermes: /home/root #` at boot), PowerShell-style shell variables (`$name = "value"` or `$name = 1`, `$PWD`, a fixed 16-entry user table, read-only `$PWD`/`$env:`), a read-only three-entry `$env:` namespace (`OS`/`ARCH`/`SHELL`), and `pwd`/`exit` commands. Out of P16 scope and still deferred: a mutable environment, variable inheritance, and `$env:PATH`/`$env:HOME`-style entries stay non-goals by design.

| Task group | Content | Level | Acceptance |
| --- | --- | --- | --- |
| P16.1 | Hermes prompt, PowerShell-style shell variables, a read-only `$env:` namespace and `pwd`/`exit` (TC-022 / ADR-0022) — `shell_preprocess()` expands `$name`/`$env:NAME` before dispatch; `$name = "value"`, a bare decimal literal, or a variable reference (`$name = $other`, `$name = $PWD`, `$name = $env:NAME`) stores a user variable (silent), an undefined reference prints `var: not found`, any other value prints `set: expected quoted value`, `$PWD`/`$env:*` are read-only (`set: read-only`), an undefined variable prints `var: not found` and runs nothing, a 17th distinct variable prints `var: table full`; `cwd_apply()` keeps `g_cwd_path` in sync with `cd` | L2 | The boot smoke test assigns `$x = "hello"` (silent), echoes `$x` (`hello`), assigns `$n = 42` (silent) and echoes `$n` (`42`), assigns `$b = $x` (silent) and echoes `$b` (`hello`), assigns `$c = $n` (silent) and echoes `$c` (`42`), assigns `$d = $PWD` (silent) and echoes `$d` (`/home/root`), assigns `$os = $env:OS` (silent) and echoes `$os` (`Matum x64 OS`), rejects `$miss = $nope` (`var: not found`), assigns `$e = ""` (silent), rejects `$bad = OK` and `$u = "oops` (`set: expected quoted value`), rejects `$PWD = x` (`set: read-only`), echoes `$PWD` (`/home/root`), runs `pwd` (`/home/root`), echoes `$env:OS`/`$env:ARCH`/`$env:SHELL` (`Matum x64 OS`/`x64`/`Hermes`), rejects `$env:OS = x` (`set: read-only`), prints `var: not found` for `echo $env:NOPE` and `echo $nope`, then `mkdir /SUB`, `cd /SUB` (prompt `root@hermes: /SUB #`), `pwd`/`echo $PWD` (`/SUB`), `cd ..` (prompt `root@hermes: / #`) and `exit` (`System halted.`); a 17th distinct variable prints `var: table full` (the `shell_vars`/`shell_var_table_full` checks) |

Exit criteria for P16: FR-23, the design documents, ADR-0022, the `shell_vars`/`shell_var_table_full` checks and the documentation are updated in the same batch; the floppy golden hash is regenerated because the kernel changes (the root image hash is unchanged). All are met.

## 17. Phase P17 — Kernel multitasking (done)

P17.1 is implemented per ADR-0026 (TC-026): a timer-driven preemptive round-robin scheduler over a fixed table of at most 8 kernel tasks (ring 0, shared identity-mapped address space). Task 0 is the main/shell task; `spawn`, `ps` and `kill` create, list and remove built-in demo tasks (`worker`, `busy`). A CPU-bound task no longer stalls the shell. Out of P17 scope and still deferred: user mode, a TSS, per-task address spaces, and blocking/synchronization primitives.

| Task group | Content | Level | Acceptance |
| --- | --- | --- | --- |
| P17.1 | 8253 PIT channel 0 (IRQ0) timer + preemptive round-robin scheduler + 15-GPR save/restore context switch + `spawn`/`ps`/`kill` over a fixed 8-slot task table (TC-026 / ADR-0026) | L2 | The boot smoke test `ps` shows `0 main running`; `spawn busy` prints `spawn ok id=1` and the shell still answers (preemption of a spinning task); `kill 1` prints `kill ok`; `spawn worker` prints `spawn ok id=1` then `worker 0`..`worker 4`; `spawn` prints `spawn: missing name`, `spawn nope` prints `spawn: bad name`, `kill 0` prints `kill: bad id`; final `ps` shows only task 0 (the `kernel_multitask` check) |

Exit criteria for P17: FR-24, the design documents, ADR-0026, the `kernel_multitask` check and the documentation are updated in the same batch; the floppy golden hash is regenerated because the kernel changes (the root image hash is unchanged). All are met.

## 18. Phase P18 — Shell Tab completion (done)

P18.1 is implemented per ADR-0027 (TC-027): the shell line editor completes directory and file names when Tab is pressed — the Tab scancode (0x0F) maps to ASCII 9, the editor splits the last token at its final `/` and walks that directory with the same VFAT-LFN/8.3 logic as `vfs_list`, completing a single match (with a trailing `/` for a directory), extending the common prefix for multiple matches, or listing candidates. Command-name completion, originally out of P18 scope, landed as a continuation per ADR-0029 (TC-029). Out of P18 scope and still deferred: variable-name completion and case-insensitive matching.

| Task group | Content | Level | Acceptance |
| --- | --- | --- | --- |
| P18.1 | Shell line-editor Tab completion (TC-027 / ADR-0027) — `scancode_to_ascii` maps 0x0F to ASCII 9, `shell_loop` dispatches it to `shell_tab_complete`, and the new `shell_complete_collect`/`fat32_short_name_copy`/`shell_prompt` helpers reuse the `vfs_list` LFN/8.3 walk over fixed 32-entry flat tables (`g_comp_names`/`g_comp_len`/`g_comp_is_dir`/`g_comp_count`); also fixes three cross-sector FAT32 directory-entry defects (BUG-006) | L2 | The boot smoke test completes `cat /HEL<Tab>` to `cat /HELLO.TXT` (prints `Hello Atalanta FAT32!`), `cd /ho<Tab>` to `cd /home/` (prompt `root@hermes: /home #`), lists both candidates `aa1.txt`/`aa2.txt` for `ls /aa<Tab><Tab>`, and extends the common prefix for `ls /foo<Tab>` to `ls /foobar` after creating `foobar1.txt`/`foobar2.txt` (the `shell_tab_complete` check) |

Exit criteria for P18: FR-25, the design documents, ADR-0027, the `shell_tab_complete` check and the documentation are updated in the same batch; the floppy golden hash is regenerated because the kernel changes (the root image hash is unchanged). All are met.

## 19. Phase P19 — Shell variable-name Tab completion (done)

P19.1 is implemented per ADR-0030 (TC-030): on Tab, when the current name component begins with `$`, the editor completes a variable name against the read-only built-ins (`$PWD`, `$env:OS`, `$env:ARCH`, `$env:SHELL`) and the ≤16 `$name` user variables in the fixed variable table, reusing the single-match/common-prefix/candidate-list code paths with case-sensitive byte-wise matching. Out of P19 scope and still deferred: case-insensitive matching.

| Task group | Content | Level | Acceptance |
| --- | --- | --- | --- |
| P19.1 | Shell variable-name Tab completion (TC-030 / ADR-0030) — a `$`-trigger branch before the command-position and directory/file branches calls `shell_var_collect`, which fills the fixed completion tables with the `$`-prefixed built-ins (`$PWD` via `g_cwd_path`, `$env:OS`/`$env:ARCH`/`$env:SHELL` via `env_lookup`) and the ≤16 user variables from `g_var_name`; matching is case-sensitive byte-wise and agrees with `var_find`/`env_lookup`/`shell_expand` | L2 | The boot smoke test assigns `$color = "red"` and `$count = "7"` (silent), then completes `echo $P<Tab>` to `echo $PWD` (Enter prints the current path), `echo $env:O<Tab>` to `echo $env:OS` (Enter prints `Matum x64 OS`), `echo $colo<Tab>` to `echo $color` (Enter prints `red`) and `echo $c<Tab><Tab>` to the `$color`/`$count` candidate list; the existing command-name and directory/file cases are unchanged (`shell_tab_complete` check) |

Exit criteria for P19: FR-27, the design documents, ADR-0030, the extended `shell_tab_complete` check and the documentation are updated in the same batch; the floppy golden hash is regenerated because the kernel changes (the root image hash is unchanged).

## 20. Phase P20 — Kernel heap allocator (done)

P20.1 is implemented per ADR-0033 (TC-033). Out of P20 scope and still deferred: locking (single-core, no allocation from interrupt context) and fragmentation measurement.

| Task group | Content | Level | Acceptance |
| --- | --- | --- | --- |
| P20.1 | General-purpose kernel heap (TC-033 / ADR-0033) — `heap_init`/`kmalloc`/`kfree` with a first-fit boundary-tag free list, 16-byte alignment, immediate forward/backward coalescing, 4 KiB PMM-backed arena growth, and a deterministic `heap` self-test command; a double free trips the guard panic `PANIC code=144 desc=kfree: double free` | L2 | The boot smoke test drives `heap` and asserts the deterministic transcript plus the double-free panic; the `heap_self_test` check passes and the existing boot checks stay unchanged |

Exit criteria for P20: FR-28, the design documents, ADR-0033, the `heap_self_test` check and the documentation are updated in the same batch; the floppy golden hash is regenerated because the kernel changes (the root image hash is unchanged). All are met.

## 21. Phase P21 — Ring-3 user-mode privilege infrastructure (done)

P21.1 is implemented per ADR-0034 (TC-035). Out of P21 scope and still deferred: per-process address spaces (Batch B / P22), a runtime loader, fork/exec, a `BLOCKED` state and the `syscall`/`sysret` fast path.

| Task group | Content | Level | Acceptance |
| --- | --- | --- | --- |
| P21.1 | Ring-3 privilege boundary (TC-035 / ADR-0034) — a 104-byte TSS with `RSP0` at a per-task kernel stack, a kernel-owned GDT adding ring-3 code `0x20`/data `0x28` segments and a TSS descriptor, a DPL-3 `int 0x80` syscall gate with a minimal `putstr`/`exit` surface, and the ring-3 `hello` demo task | L2 | `spawn hello` prints `hello from ring 3` through the `int 0x80` `putstr` syscall, then `ps` shows the `hello` task gone after `exit`; the `ring3_hello` check passes and the existing boot checks stay unchanged |

Exit criteria for P21: FR-29, the design documents, ADR-0034, the `ring3_hello` check and the documentation are updated in the same batch; the floppy golden hash is regenerated because the kernel changes (the root image hash is unchanged). All are met.

## 22. Phase P22 — Ring-3 per-process address spaces (done)

P22.1 is implemented per ADR-0035 (TC-036). Out of P22 scope and still deferred: a runtime loader, fork/exec, a `BLOCKED` state and the `syscall`/`sysret` fast path (Batch C).

| Task group | Content | Level | Acceptance |
| --- | --- | --- | --- |
| P22.1 | Per-process address spaces (TC-036 / ADR-0035) — per-task page tables sharing a supervisor-only kernel mapping under `PML4[0]` and mapping only the task's own `U/S` user code/stack under `PML4[1]`, `vmm_new_table`/`vmm_free_table` allocation, generalized `vmm_map_page`/`vmm_unmap_page`/`vmm_lookup_pte` with a `root` CR3 parameter, `CR3` + `TSS.RSP0` switching in the scheduler, and the removal of the temporary 2 MiB `U/S` marking | L2 | The boot smoke test asserts the `per_task_pagetable` self-test (the per-task table maps the kernel supervisor-only and only the owner's code/stack user-accessible); `spawn hello` still prints `hello from ring 3` and `ps` shows the `hello` task gone; the `ring3_hello`/`kernel_multitask` checks pass unchanged |

Exit criteria for P22: FR-30, the design documents, ADR-0035, the `per_task_pagetable` check and the documentation are updated in the same batch; the floppy golden hash is regenerated because the kernel changes (the root image hash is unchanged). All are met.

## 23. Phase P23 — Ring-3 Batch C: Windows-style process/thread model, KEX static loader and the syscall/sysret fast path (complete)

P23.1 is implemented per ADR-0036 §2.1/§2.5 (TC-037 `Done`): the flat 8-slot task table is split into a fixed 4-slot process table and a fixed 8-slot thread table, the scheduler round-robins threads with per-process `CR3` / per-thread `TSS.RSP0` switching, and `EFER.NXE` plus the NX PTE bit enforce W^X; the `process_thread` check passes and the floppy golden hash is regenerated. P23.2 is implemented with the static KEX loader, crt0 ABI and syscall/sysret fast path (TC-038). The `kex_validation` and `kex_load` checks pass.

P23 implements ADR-0036 (`Accepted`; TC-037 `Done`, TC-038 `Done`). It replaces the `fork`/`exec` half of the ADR-0035 §2.6/§5 Batch C scope with the Windows NT process/thread model, fixes the user-executable format as KEX v2 (the [`../kex-executable-format.md`](../kex-executable-format.md) is `Accepted`), and lands the `syscall`/`sysret` fast path. The toolchain half — a Tatum KEX backend (`tatum-link --target=kex`) and pure RIP-relative PIC in Matum — is an external prerequisite coordinated with the sibling `matum`/`tatum` repositories (out of Atalanta scope, ADR-0036 §2.3/§2.4).

| Task group | Content | Level | Acceptance |
| --- | --- | --- | --- |
| P23.1 | Windows NT process/thread model plus W^X/NX (TC-037 / ADR-0036 §2.1/§2.5) — split the flat 8-slot task table into a fixed process table and a fixed thread table with `CreateProcess`/`CreateThread` semantics (no `fork`, no copy-on-write, no frame reference counting); a process owns `CR3` + page tables and a thread owns the execution context; `CR3` is per process, `TSS.RSP0` is per thread; enable `EFER.NXE` and honor the NX PTE bit so user code is `U/S + R` and user data/stack are `U/S + R/W + NX` | L2 | `spawn`/`ps`/`kill` operate on processes and threads with stable `table full`/`bad id`/`bad name` messages; threads of one process share the process `CR3` while a CPU-bound thread does not stall the shell (the `process_thread` check) |
| P23.2 | KEX v2 static loader, crt0 ABI and the `syscall`/`sysret` fast path (TC-038 / ADR-0036 §2.2/§2.6/§2.7) — parse and validate a `KEX_TYPE_EXEC`/`KEX_FLAG_STATIC` image (header, segment and directory bounds), load `KEX_SEG_LOAD`/`KEX_SEG_STACK` under W^X, enter the crt0 stub via `entry_vaddr` with the agreed initial stack and syscall register convention, and use `syscall`/`sysret` for the fast path while retaining the interrupt gate during transition (`IA32_LSTAR`/`IA32_STAR`/`IA32_SFMASK`, `EFER.SCE`) | L2 | a KEX-built `hello` image prints `hello from ring 3` through the `syscall` fast path and exits; malformed or W-and-X images are refused; the existing `ring3_hello`/`kernel_multitask`/`per_task_pagetable` checks pass unchanged (the `kex_load` check) |

Exit criteria for P23: the new Batch C functional requirement (added at implementation), the design documents, [`../kex-executable-format.md`](../kex-executable-format.md) (`Accepted`), ADR-0036 (`Accepted`), the `process_thread`/`kex_load` checks and the documentation are updated in the same batch; the floppy golden hash is regenerated because the kernel changes (the root image hash is unchanged).

## 24. Phase P24 — Disk KEX loading and Hermes `start` (complete)

P24 upgrades the KEX v2 static loader from the embedded `hello` demo to loading real userland KEX executables from the FAT32 root disk (`/bin/...`), passing real `argc`/`argv` through the `crt0` initial stack, and running them from Hermes via `start <path> [args...]`. Recorded by ADR-0038 (`Accepted`) and TC-040 (`Done`). The shell verb is `start` (not `exec`), matching ADR-0036's Windows NT `CreateProcess` model; the transition `int 0x80` gate stays in place until P25.

| Task group | Content | Level | Acceptance |
| --- | --- | --- | --- |
| P24.1 | Build-time KEX seeding into `atalanta-root.img` (`/bin/hello.kex`, `/bin/args.kex`), bounded (≤ 256 KiB) VFS file read into a heap-allocated KEX buffer, `start <path> [args...]` shell command populating `argc`/`argv` on the initial user stack (TC-040 / ADR-0038) | L2 | `start /bin/hello.kex` prints `hello from ring 3` through `syscall`/`sysret` and exits; `start /bin/args.kex alpha beta` prints its arguments from the `crt0` stack; missing paths, non-files, oversized files, more than 16 arguments, corrupt KEX headers and W+X segments are rejected with stable `start: ...` messages (`kex_disk_exec` check); existing boot checks and `--check-golden` pass |

Exit criteria for P24: the new P24 functional requirement (added at implementation), the design documents, ADR-0038 (`Accepted`), TC-040 (`Done`), the `kex_disk_exec` check and the documentation are updated in the same batch; both golden hashes are regenerated because the kernel and the FAT32 root fixtures change. All are met.

## 25. Phase P25 — Blocking scheduler (`BLOCKED` state) and minimal handle/I/O syscalls (complete)

P25 added a `BLOCKED` thread state with `wait`/`sleep`/`yield` and a 64-bit tick counter, per-process exit codes delivered through a single registered waiter with immediate reaping (no zombie state), a per-process fixed 8-slot handle table (`0=stdin`, `1=stdout`, `2=stderr`, `3..7` read-only FAT32 files), validated syscalls 2..9 (`open`/`read`/`write`/`close`/`wait`/`getpid`/`yield`/`sleep`) with a stable negative error table reusing the ADR-0037 page-permission validation model, the Atalanta-owned `user/runtime.ttm` runtime stub, Hermes foreground `start -w <path> [args...]` (`wait ok id=<tid> exit=<code>`), and retirement of the `int 0x80` gate. Implemented as ADR-0039 (`Accepted`) / TC-042 (`Done`).

| Task group | Content | Level | Acceptance |
| --- | --- | --- | --- |
| P25.1 | `BLOCKED` thread state, `wait`/`sleep`/`yield` scheduling, per-process handle table and validated file/console I/O syscalls, Hermes foreground `start -w`, and retirement of the `int 0x80` transition gate (ADR-0039 `Accepted` / TC-042 `Done`) | L2 | A disk KEX reads a FAT32 file through `open`/`read`, writes through `write` and returns an exit code collected by `wait`; invalid handles and unmapped/kernel user buffers return negative error codes without panicking |

Exit criteria for P25: FR-35, ADR-0039 (`Accepted`), TC-042 (`Done`), the `kex_file_io`, `kex_blocked_sleep` and `kex_syscall_errors` boot checks and synchronized documentation; floppy and root golden hashes regenerated — all met.

## 26. Engineering health slot — Kernel modularization and legacy cleanup (complete)

[`kernel/kernel.mtm`](../../kernel/kernel.mtm) has grown past 5,800 lines in a single translation unit, and empty legacy `src/` and `include/atalanta/` directories keep RISK-03 open. Before P25 adds blocking scheduling and handle tables, evaluate Matum multi-file compilation/linking to split the kernel along the [`../high-level-design.md`](../high-level-design.md) §6 module boundaries, remove the empty legacy directories and close RISK-03. Result (TC-041 `Done`): `kernel/console.mtm` (COM1/VGA), `kernel/heap.mtm` (heap allocator) and `kernel/ata.mtm` (ATA PIO) are separate Matum units compiled with `matumc` and linked by `tatum-link` with the core `kernel/kernel.mtm` object, the ISR object and the embedded hello-KEX object; `matumc` supports cross-unit calls through `export`/`extern function` but has no `extern` variables, so the three settled modules were extracted first and the core keeps its shared state. The empty legacy `src/` and `include/atalanta/` directories were removed (no tracked files) and RISK-03 is `Closed`. All are met.

| Task group | Content | Level | Acceptance |
| --- | --- | --- | --- |
| E1 | Kernel module split along design boundaries and removal of empty legacy `src/`/`include/` directories (TC-041; L1 internal only) | L1 | All boot smoke checks, CTest document gates and deterministic golden verification pass with unchanged runtime behavior; RISK-03 closed |

## 27. Phase P26 — Capability handles and per-process rights boundary (complete)

P26 turns the P25 handle table into a capability-carrying table with explicit per-process capability masks (`CAP_FS_READ`/`CAP_FS_WRITE`/`CAP_CONSOLE`/`CAP_SPAWN`), default-deny handle installation (console handles only under `CAP_CONSOLE`, no file handle inheritance), KEX v2 `KEX_DIR_CAPABILITY` manifest intersection and `max_memory_bytes` enforcement, the `getcaps` syscall and the Hermes `caps` and `start --caps=<profile>` interfaces. The decision is fixed in ADR-0041 (`Accepted`) and implemented by TC-044 (`Done`).

| Task group | Content | Level | Acceptance |
| --- | --- | --- | --- |
| P26.1 | Per-process capability rights masks, default-deny handle installation and `KEX_DIR_CAPABILITY` enforcement (ADR-0041 `Accepted` / TC-044 `Done`) | L2 | A restricted KEX attempting an unauthorized file read or console write is refused by the kernel with `-1` (`EPERM`) and no side effects; verified by the `kex_caps` boot check |

Exit criteria for P26: FR-37, ADR-0041 (`Accepted`), TC-044 (`Done`), the `kex_caps` boot check passing alongside all prior checks with `--check-golden` and both golden hashes regenerated — all met. `CAP_FS_WRITE` and `CAP_SPAWN` remain declared but ungranted in P26 (no writable handle and no process-creation syscall); per-object policies belong to P27.

## 28. Phase P27 — Object metadata layer and zero-guess loader (complete)

P27 implements the object-metadata and typed-execution increments of the ADR-0032 North Star (Steps 3 and 5, NFR-05): an embedded `KEX_DIR_OBJECT` directory record (type 11 `KexObjectMeta` carrying `object_kind`, `trust_state`, `exec_policy` and `interpreter_id`), a kernel-resident SHA-256 digest trust anchor computed after all directory injections, and a zero-guess dispatch table binding native KEX or the built-in Hermes script runtime without inspecting file-name suffixes or `#!` lines.

| Task group | Content | Level | Acceptance |
| --- | --- | --- | --- |
| P27.1 | Object metadata layer, trust-root verification and zero-guess loader enforcing NFR-05 (ADR-0042 `Accepted` / TC-045 `Done`) | L2 | Renaming an executable object does not change its execution; a `BLOB_DATA` or `UNTRUSTED_EXTERNAL` object is refused even with a `.kex` suffix; NFR-05 moves to `Implemented` |

Exit criteria for P27: FR-38 `Implemented`, NFR-05 `Implemented`, ADR-0042 `Accepted`, TC-045 `Done`, the `kex_objects` boot check passing alongside all prior checks with `--check-golden` and both golden hashes regenerated — all met (measured in `docs/development-status.md` and `tracking/task-cards/TC-045-p27-object-metadata-and-zero-guess-loader.md`).

## 29. Phase P28 — Userland utility migration and ring-3 piped stdin (ADR accepted / complete)

P28 migrates Hermes's `wc`, `head` and `tail` text utilities out of ring-0 kernel loops into three native ring-3 KEX programs (`/bin/wc.kex`, `/bin/head.kex`, `/bin/tail.kex`) granted `default` profile capabilities (`0x5 = CAP_FS_READ | CAP_CONSOLE`), while keeping `wc`/`head`/`tail` as thin Hermes built-in forwarders so FR-21/FR-22 output, error strings, pipeline/redirection behavior and the 37 built-in command count stay unchanged. It also fulfills the ADR-0039 §5 review trigger by letting `sys_read(0, ...)` read a per-process snapshot descriptor of shell piped stdin (returning `-38` only when no pipe was active at launch, preserving `iotest.kex`). Cross-host byte-identity is dropped (ADR-0031 `Rejected`; Matum ADR-0040 routes Linux to ELF64/SysV); case-insensitive Tab completion is dropped because ADR-0017/0027/0029 rejected case folding.

| Task group | Content | Level | Acceptance |
| --- | --- | --- | --- |
| P28.1 | Userland migration of `wc`/`head`/`tail` to ring-3 KEX programs and piped fd 0 `sys_read` (ADR-0043 `Accepted` v0.3 / TC-046 `Done`) | L2 | `wc`/`head`/`tail` built-ins produce unchanged FR-21/FR-22 results without launcher banners while running `/bin/*.kex` in ring 3; piped `sys_read(0)` returns snapshot bytes (and `0` at EOF) vs `-38` when unpiped; Boot 29 `userland_utils` passes alongside all prior checks with `--check-golden` after regenerating both golden hashes — all met |

Exit criteria for P28 are met (2026-12-26): FR-39 `Implemented`, FR-21/FR-22/FR-35/FR-37 remain `Implemented`, ADR-0043 `Accepted` v0.3, TC-046 `Done`, Boot 29 `userland_utils` and all 28 prior boot checks pass with `--check-golden` (`47 passed, 0 failed`), and both golden hashes are regenerated from two byte-identical `--build-only --check-golden` builds (`3 passed, 0 failed` each).

## 30. Phase P29 — Cross-host byte-identity and three-host CI matrix (dropped)

Dropped (2026-12-27): ADR-0031 is `Rejected` and sibling Matum ADR-0040 (`Accepted`) routes Linux `x64-freestanding` to ELF64/SysV (Tatum native `#` dialect, `-f elf64`) instead of the MASM backend + Tatum `win64` objects, so the three-host image byte-compare matrix is cancelled and NFR-04 stays `Deferred`. Determinism is unchanged: INV-08/NFR-01 still require byte-identical repeated builds on the same host (verified on Windows). A future cross-host parity decision, if ever desired, requires a new ADR and Matum coordination.

## 31. Phase P30 — Capability-scoped unidirectional IPC channels (complete)

P30 implements capability-scoped, directional, non-blocking byte-stream IPC channels (`ADR-0044` `Accepted` / `TC-063` `Done` / `FR-40` `Implemented`): `CAP_IPC = 0x10` (`CAP_ALL = 0x1F`), new grant profile `ipc` (`0x15`, leaving `default`/`console`/`none` unchanged), handle kinds `3` (`ipc_recv`) and `4` (`ipc_send`), a bounded 4x256-byte static ring-buffer pool, syscalls `11 ipc_create(out_fds)` and `12 ipc_grant(target_tid, fd)`, `read`/`write`/`close` extensions with `-11` (`EAGAIN`) and `-32` (`EPIPE`), `proc_teardown` handle cleanup, and Boot 30 `ipc_caps`.

## 32. Phase P31 — Capability-scoped writable file handles (complete)

P31 wires `CAP_FS_WRITE` (`0x2`) into user-mode file I/O (`ADR-0045` `Accepted` / `TC-064` `Done` / `FR-41` `Implemented`): new grant profile `fsrw` (`0x7`, leaving `default`/`console`/`ipc`/`none` unchanged), handle kind `5` (`fs_write`), bounded 2×16384-byte static write-staging pool, `open` write flags `O_WRONLY`/`O_CREAT`/`O_TRUNC`/`O_APPEND`, commit-on-`close` via `fat32_write_file`/`fat32_append_file`, discard-on-`proc_teardown`, error code `-28` (`ENOSPC`), and Boot 31 `kex_file_write`.

## 33. Sequencing rules

1. An ADR precedes L2 implementation.
2. A `Confirmed` task card precedes yellow-zone code.
3. Requirements and traceability are updated before the implementation is declared complete.
4. A phase is complete only when its acceptance criteria have measured evidence and the owner has accepted them.
5. A planned phase records its ADRs as `Proposed` and its cards as `Draft`; implementation starts only after the owner accepts the ADRs and confirms the cards.
