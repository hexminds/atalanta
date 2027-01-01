# Bug Ledger

> **Append-only**: entries are added, never rewritten. Register a defect as soon as its root cause is confirmed (or clearly marked "undetermined") instead of batching them.

## Recording rules

1. **When**: any real defect found in **already-committed repository code** — reported, self-found, or exposed by a gate — is recorded as `BUG-NNN` after the root cause is confirmed or explicitly marked unknown, whether fixed immediately (`Fixed` with commit/task-card reference) or deferred (`Open` / undetermined). Issues in **uncommitted new/in-progress code** introduced during the current task are fixed directly with no `BUG-NNN` entry required.
2. **Format**: one `## BUG-NNN` per entry with all six fields.
3. **Environment issues** (toolchain, build, injected variables) are recorded too, marked `Category: environment`.
4. **Handoffs** cite only `BUG-NNN` plus one sentence; details stay here.
5. **Forbidden**: deleting or rewriting an entry; leaving a defect as an unrecorded to-do.
6. **Timestamps** use ISO 8601 with seconds and offset.
7. **Numbering** increases by discovery time; numbers are never reused.

Fields:

```
Symptom / Trigger / Root cause / Fix / Verification / Lesson
```

## Known limitations (not bugs)

- NFR-04 cross-host byte-identity is deferred: the Windows host CI build and byte-compare are done (TC-003 / ADR-0003); Linux/macOS hosts wait on the Matum `x64-freestanding` port ([`docs/traceability.md`](../docs/traceability.md) NFR-04).
- A source-format gate for Matum/Tatum is not yet wired up; the former C11 `format.py` was removed with the scaffold. This is deferred, not a product defect.

---

## BUG-001

- **Symptom**: Bochs `>>PANIC<< image locked: root.img` on the second boot round of the FAT32 smoke test.
- **Trigger**: running multiple Bochs boot rounds against the same `root.img` path.
- **Root cause**: Bochs opens its disk images with an exclusive lock; the first round still held it when the second round tried to open the same file.
- **Fix**: `tools/build_os.py` copies a per-boot `root.img` into each round's working directory before launching Bochs.
- **Verification**: two consecutive boot rounds both pass; the `image locked` panic is gone.
- **Lesson**: Bochs disk images are opened exclusively; never share one image path across concurrent or back-to-back runs.

## BUG-002

- **Symptom**: Floppy boot crash `prefetch: EIP [00010000] > CS.limit [0000ffff]`.
- **Trigger**: the rewritten `boot/mbr.ttm` calling BIOS `int 0x13 AH=0x02` (CHS read).
- **Root cause**: BIOS `int 0x13 AH=0x02` reads the destination from `ES:BX`, not `ES:DI`; the buffer pointer had been placed in `DI`.
- **Fix**: add `mov bx, di` before the read call so the destination is in the register the BIOS expects.
- **Verification**: the floppy boots, the loader runs and the kernel reaches the FAT32 mount banner.
- **Lesson**: `int 0x13 AH=0x02` reads to `ES:BX`; a `DI`-based buffer must be copied to `BX` first.

## BUG-003

- **Symptom**: a lower-case directory created with `mkdir` (e.g. `mkdir /hello`) was created without its long file name — only the generated 8.3 alias appeared in `ls`.
- **Trigger**: `fat32_mkdir` on a name that needs an LFN entry, when the parent directory already contains long-named entries (e.g. the seeded `LongFileName.TXT` in `/`).
- **Root cause**: `fat32_mkdir` encoded the name to UTF-16 (`g_lfn_units`/`g_lfn_utf16`) *before* `lfn_generate_alias` and the parent-directory scan ran; those scans decode any pre-existing LFN entries and reset `g_lfn_units`/`g_lfn_utf16`, so the LFN entries were then written with a cleared unit count and the directory kept only its 8.3 alias.
- **Fix**: rebuild the LFN units after the alias/lookup scans (`g_lfn_units = 0; lfn_utf8_to_utf16()`), matching the order already used by `fat32_write_file`.
- **Verification**: a new boot check creates `mkdir /hello`, enters it and lists it back by its long name (`fat32_subdir` regression), and the floppy golden hash is refreshed (root image unchanged).
- **Lesson**: any scan that mutates the global LFN state (`g_lfn_units`/`g_lfn_utf16`) must be followed by rebuilding that state before LFN entries are written.

## BUG-004

- **Symptom**: after a relative `cd` from the root (`cd etc`), `pwd` printed `//etc` and the prompt showed `Hermes //etc> ` — a doubled leading slash.
- **Trigger**: a relative `cd` into a subdirectory while the current directory was the bare root `/` (i.e. `g_cwd_path` length == 1).
- **Root cause**: `cwd_apply` appended a `/` separator before every appended component unconditionally; when the string mirror was already the bare root `"/"` (len == 1), the separator produced `"//etc"`. Only the display path (`g_cwd_path`) was affected — the resolved cluster (`g_cwd_cluster`) stayed correct, so file operations were unaffected.
- **Fix**: special-case `len == 1` in `cwd_apply` to skip the separator (`if (len != 1)`), so `"/" + "etc"` becomes `"/etc"`. A fresh absolute path still starts at `len == 0` and keeps its leading slash.
- **Verification**: Boot 15 regression `shell_relative_cd_no_double_slash` covers relative `cd`, the `..` clamp at the root, and a write/read round-trip (`echo hi > ok.txt` then `cat /etc/ok.txt`); the full suite passes with no regression.
- **Lesson**: a string mirror of a resolved path must special-case the root's pre-existing trailing separator when appending a component; the root boundary is the one place where the path already ends in `/`, so only `len == 1` (not `len == 0`) should skip the separator.

## BUG-005

- **Symptom**: after `spawn worker` the system triple-faults (three consecutive resets in a row, each a full boot sequence); the worker never runs.
- **Trigger**: the first preemption (timer IRQ0) returning into a freshly spawned task via `iretq`.
- **Root cause**: the initial task frame seeded by `task_seed` held only 15 zero GPRs plus `rip`/`cs`/`rflags` (18 qwords). In 64-bit long mode `iretq` *always* pops five qwords — `rip`/`cs`/`rflags`/`rsp`/`ss` — even when the privilege level does not change, so it read the two uninitialized slots at `rsp+24` and `rsp+32` as zero and set the new task's `rsp` to 0; the first stack access then faulted (`3rd (14) exception`, fault address `0xfffffffffffffff8`) and the CPU reset.
- **Fix**: add `rsp`/`ss` to the `IrqContext` layout, move the seeded frame start down 16 bytes, and pre-fill `rsp` with the task's stack top and `ss` with the data segment selector `0x10`.
- **Verification**: `spawn worker` now prints `worker 0`..`worker 4` and the full boot-smoke suite (`kernel_multitask` check) passes with no reset; floppy golden hash regenerated.
- **Lesson**: a hand-seeded x86-64 task frame must contain the full 5-qword `iretq` frame (`rip`/`cs`/`rflags`/`rsp`/`ss`); long-mode `iretq` does not skip `rsp`/`ss` on a same-privilege return.

## BUG-006

- **Symptom**: dynamically created `foobar1.txt`/`foobar2.txt` were invisible to `ls` and to Tab completion — the directory walk stopped early and never reached them.
- **Trigger**: creating several files so their directory entries span a sector boundary (the `shell_tab_complete` check creates `aa1.txt`/`aa2.txt` and `foobar1.txt`/`foobar2.txt` after earlier fixtures fill the root directory across a sector).
- **Root cause**: three related defects in the FAT32 write path. `fat32_find_free_dir_entry` reset its consecutive-free counter at each sector boundary, so it could not find a free run spanning a sector boundary and instead left a mid-directory `0x00` terminator; `vfs_list` and the completion walk stop at the first `0x00`, hiding everything after the hole. `lfn_write_entries` and `fat32_create_new` also computed wrong per-entry LBA/offset for entries straddling a sector.
- **Fix**: rewrite `fat32_find_free_dir_entry` to keep a cross-sector/cross-cluster consecutive-free run, and fix `lfn_write_entries` + `fat32_create_new` to advance the per-entry LBA/offset by the 32-byte entry stride across sector boundaries.
- **Verification**: the `shell_tab_complete` boot check creates `aa1.txt`/`aa2.txt` and `foobar1.txt`/`foobar2.txt`, then lists and completes them; the full suite passes and the floppy golden hash is regenerated.
- **Lesson**: a free-directory-entry search must keep its consecutive-free run across sector (and cluster) boundaries, and per-entry LBA/offset arithmetic must advance by the entry stride rather than assume a single sector.


## BUG-007

- **Symptom**: pressing Tab after a command whose last token has no `/` did nothing (e.g. at the root, `cat HEL<Tab>` left the line unchanged); only tokens containing a slash (e.g. `cat /HEL<Tab>`) completed.
- **Trigger**: Tab after a name prefix with no `/` separator, where the directory should default to the current working directory.
- **Root cause**: `shell_tab_complete` initialised `last_slash` to `-1` and computed `name_start = last_slash + 1`, which is `0` when there is no slash. The prefix pointer then pointed at the start of the command (`c` of `cat`) instead of the start of the name token (`H` of `HEL`), so `shell_complete_collect` matched the whole `cat HEL` line against every entry and never matched anything.
- **Fix**: initialise `name_start` to `ws` (the offset just after the last space) and only advance it to `last_slash + 1` when a slash is actually present, so a slash-less token resolves against the current directory with the correct name prefix.
- **Verification**: Boot 17 `shell_tab_complete` gained a no-slash case — `cd /` then `cat HEL<Tab>` completes to `cat HELLO.TXT` and prints `Hello Atalanta FAT32!`; the check also asserts `"cat HELLO.TXT"` in the serial dump. The full suite passes (31 passed, 0 failed) and the floppy golden hash is regenerated (`1f5af978…` -> `bac7ca35…`).
- **Lesson**: a "last separator" sentinel defaulting to `-1` must not be used in `start = separator + 1` arithmetic; compute the start from the token boundary first and only adjust it when the separator really exists.

## BUG-008

- **Symptom**: the Boot 16 `kernel_multitask` check failed intermittently on a first-round build — the serial dump lacked a contiguous `spawn ok id=1` marker, so `serial_mt.count("spawn ok id=1") == 2` held only sometimes; the very same image passed on a re-run.
- **Trigger**: `spawn worker` in the boot check, when the first 100 Hz PIT tick lands between the three `kputs`/`kput_u64` calls that print `spawn ok id=<id>\n`.
- **Root cause**: `cmd_spawn` marked the new slot runnable (`g_task_used[id] = 1`) and then printed the confirmation with interrupts enabled. The next timer IRQ0 could preempt the shell, round-robin into the just-activated worker, and its `worker 0` output split the `spawn ok id=<id>` line, corrupting the marker the check counts. The race is timing-only — re-running the same image passes — so it is a scheduling/atomicity defect, not a logic error.
- **Fix**: wrap the `spawn ok id=<id>\n` confirmation in `cpu_cli()`/`cpu_sti()` so it is emitted as one atomic line, matching the idiom `task_worker` already uses for its own output.
- **Verification**: `python tools/build_os.py --check-golden` reports 32 passed, 0 failed across repeated runs (including `kernel_multitask` and `golden_image`); the floppy golden hash is regenerated (`95285b13…` -> `92a22883…`, root image unchanged).
- **Lesson**: any multi-call console emission that follows "make a task runnable" (or otherwise shares the console with a preemptible peer) must be made atomic with `cpu_cli`/`cpu_sti`; a `count("<marker>")` assertion is only deterministic when the marker is printed as one uninterrupted line.

## BUG-009

- **Recorded**: 2026-12-25T08:17:19+08:00
- **Symptom**: code inspection shows that `putstr` can read beyond the caller's user mappings.
- **Trigger**: a caller supplies an invalid pointer or a string without a reachable terminator.
- **Root cause**: `syscall_dispatch` passes the supplied address directly to `kputs` without validating mappings or bounding the read.
- **Fix**: pending owner review of ADR-0037 and TC-039.
- **Verification**: code inspection only; no runtime reproduction or fix verified.
- **Lesson**: validate every user page touched by a kernel string read.

### BUG-009 resolution

TC-039 replaced the unchecked read with a bounded copy after page-permission validation. The final `putstr_validation` and `kex_load` boot checks passed, with 39 total checks including Golden verification.

## BUG-010

- **Recorded**: 2026-12-25 (TC-042 bring-up)
- **Symptom**: `start -w /bin/fileio.kex` printed `start ok id=1` and then hung forever; the same happened for `start -w /bin/iotest.kex` (which still printed its own output) while `kex_blocked_sleep` and all existing checks passed.
- **Trigger**: any foreground `start -w` whose child exits through syscall 1 while the shell (thread 0) is parked in `kernel_wait_proc`.
- **Root cause**: `sched_wake` treated `tid <= 0` as invalid, so the registered waiter `g_proc_waiter[proc] = 0` was never woken; the child was reaped and the shell went back to `hlt` with `wake_pending == 0`.
- **Fix**: `sched_wake` now accepts `tid >= 0` (`if (tid < 0 || tid >= 8) return;`); the timer sleep-wakeup scan still starts at thread 1.
- **Verification**: `python tools/build_os.py --check-golden` = `43 passed, 0 failed`, with `kex_file_io` asserting `wait ok id=1 exit=22` and `exit=0` for args; both golden hashes regenerated from measured output.
- **Lesson**: the fixed shell thread (id 0) is a legitimate waiter; validity checks on wake targets must distinguish `-1`/unused slots from thread 0.

## BUG-011

- **Recorded**: 2026-12-25 (TC-042 bring-up)
- **Symptom**: `fileio.kex` could not open `/HELLO.TXT` and `iotest.kex` wrote a 10-byte string when asked for 4 bytes (`/HELLO.TXT` appeared on COM1).
- **Trigger**: passing a Matum string literal directly to an `extern function(path: pointer(u8), ...)` in object mode.
- **Root cause**: the Matum C11 frontend lowers string literals as a two-slot `String {ptr, len}` value; passing one to an `extern` function expands it into two argument slots, shifting `flags`/`len` into the wrong registers.
- **Fix**: fixtures bind each literal to `let p: pointer(u8) = "...";` before calling `sys_open`/`sys_putstr`/etc.; the runtime stub register mapping is unchanged.
- **Verification**: `kex_file_io` (exit 22, `Hello Atalanta FAT32!`) and `kex_syscall_errors` (`iotest: OK`, exit 0) passed in the full `--check-golden` run.
- **Lesson**: document the object-mode literal lowering rule for all future user fixtures; prefer a bound `pointer(u8)` local for every extern call with a literal.

## BUG-012

- **Recorded**: 2026-12-25 (TC-044 bring-up)
- **Symptom**: `start --caps=console -w /bin/capfs.kex` printed `start ok id=1` and the child's `capfs: denied` output, then hung indefinitely without printing `wait ok ...`; the shell (thread 0) never returned a prompt. Reproduced on a minimal single-boot transcript and deterministically exposed by capability-denied fast-exiting fixtures (asynchronous `start` without `-w` exited cleanly and left `0 main running`).
- **Trigger**: a foreground `start -w` whose child exits quickly enough to run on a PIT tick between `cmd_start`'s `cpu_sti()` and `kernel_wait_proc`'s `cpu_cli()`.
- **Root cause**: `cmd_start` set `g_thread_state[tid] = 1` with interrupts enabled and later executed `cpu_sti()` immediately before `kernel_wait_proc(pid)` (which starts with `cpu_cli()`). A timer IRQ in that `sti` window switched onto thread 0's kernel stack to run the child; the child called `exit`, which set `g_proc_waiter[proc] = -1` and called `sched_wake(0, code)`. `sched_wake` returns without doing anything when `g_thread_state[0] != 2` (thread 0 was still `RUNNABLE`, not yet `BLOCKED`). Execution then resumed thread 0 into `kernel_wait_proc`, which set `BLOCKED` with `wake_pending == 0` for a child that had already exited — a classic lost wakeup.
- **Fix**: in `cmd_start`, call `cpu_cli()` before setting `g_thread_state[tid] = 1` and remove the premature `cpu_sti()` before `kernel_wait_proc(pid)`, so the transition from child activation to thread 0 being `BLOCKED` happens atomically with respect to interrupts; interrupts are re-enabled inside `kernel_wait_proc`'s `sti; hlt; cli` loop (and `kernel_wait_proc` still ends with `cpu_sti()`, matching the existing `wait ok` atomic print that follows).
- **Verification**: `python tools/build_os.py --check-golden` passed `45 passed, 0 failed` on the final code (including `kex_caps` with four `start -w` runs and `kex_file_io`/`kex_syscall_errors`).
- **Lesson**: once a new thread is made runnable, interrupts must stay masked continuously until the waiting thread has entered its `BLOCKED` state and registered its wake token; `sti` + immediate `cli` pairs are not atomic when a preemptible wakeup depends on the `BLOCKED` state.
## BUG-013

- **Recorded**: 2026-12-26 (TC-046 bring-up)
- **Symptom**: newly generated `/bin/wc.kex`, `/bin/head.kex` and `/bin/tail.kex` were rejected by `kex_validate` with `start: invalid image`; the TC-046 red phase therefore failed before any forwarder ran.
- **Trigger**: a LOAD segment with `file == 0` (pure BSS) whose `off` cursor lies at or past EOF, or a zero-sized file with a non-zero offset.
- **Root cause**: validation applied file-bounds checks to zero-size segments and treated `file == 0` as an unmapped/invalid pointer, so a BSS segment with no file bytes but a cursor past EOF was rejected.
- **Fix**: exempt `file == 0` from `off > size` / `file > size - off`; require `file > mem || mem == 0` to reject only an oversized file size or a zero-memory segment; keep the normal `off > size` and `file > size - off` checks for nonzero file sizes.
- **Verification**: TC-046 green `passed=1, failed=0`; full `--check-golden` `47 passed, 0 failed`.
- **Lesson**: distinguish a present zero-size BSS segment from an absent segment; a zero file size is valid when memory size is nonzero, and its offset is only a cursor.

## BUG-014

- **Recorded**: 2026-12-26 (TC-046 bring-up)
- **Symptom**: `wc`/`head`/`tail` forwarders could build an argv larger than the 256-byte `g_start_args` span for long utility arguments, causing truncation or an out-of-bounds write.
- **Trigger**: a shell command whose utility argument tail exceeds the remaining capacity of `g_start_args`.
- **Root cause**: the forwarder copied the entire `g_cmd` tail into `g_start_args` without checking the remaining capacity against image length and argc overhead.
- **Fix**: check `buf_pos + tlen + 1 > 256`, reject with `utility: too many arguments`, cap `argc` at 16, and retain the entire tail as one `argv[1]` only when it fits.
- **Verification**: TC-046 green `passed=1, failed=0`; full `--check-golden` `47 passed, 0 failed`.
- **Lesson**: every helper that serializes a variable-length argv into a fixed 256-byte buffer must check remaining capacity before copying.

## BUG-015

- **Recorded**: 2026-12-26 (TC-046 bring-up)
- **Symptom**: `python tools/build_os.py --help` (and `-h`) did not print usage; it fell through to the full build/boot suite and appeared hung.
- **Trigger**: invoking the build entry with only `--help` or `-h`.
- **Root cause**: argument parsing had no help branch and no early return before dispatching long-running work.
- **Fix**: detect `-h`/`--help` before other flags, print usage, and return 0; enable line-buffered stdout.
- **Verification**: `python tools/build_os.py --help` exits 0 and prints usage; `--build-only --check-golden` still passes (`3 passed, 0 failed`).
- **Lesson**: every CLI entry point must handle help before dispatching to long-running work.
