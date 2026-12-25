# Cross-AI Handoff Practices

> **This file is not a source of truth.** Decisions live in `docs/adr/` (only `Accepted`), contracts in `docs/`, authorization in `.ai/task-cards/`, per-session facts in `.ai/sessions/`, defects in `.ai/bug-log.md`. This file indexes practical pitfalls that are easy to hit and hard to find in the authoritative documents.

Format per entry: trigger → symptom → criterion / investigation order → source.

## 1. Start, build and environment

- **Trigger**: building on Windows inside an injected host shell. **Symptom**: the build fails to find the Matum/Tatum toolchain although it is installed. **Criterion**: duplicated proxy variables that differ only in case break the build shell; clear `HTTPS_PROXY`/`https_proxy`/`HTTP_PROXY`/`http_proxy` before building. **Source**: `docs/operations.md` §3.

- **Trigger**: running Python gates inside a sandboxed host. **Symptom**: a gate fails while removing temporary files or exits before printing its summary. **Criterion**: clear `PYTHONPATH` before running the gates; the failure is environmental. **Source**: `docs/operations.md` §3.

- **Trigger**: running CTest on a multi-config generator. **Symptom**: every entry reports `Not Run`. **Criterion**: pass `-C <Config>`; this is a usage error, not a regression. **Source**: `docs/operations.md` §2.

## 2. Tests and gates

- **Trigger**: adding a CTest case. **Symptom**: `test_docs_sync` fails with "registered but has no description". **Criterion**: add a `atalanta_case_descr()` entry in `tests/test-cases.cmake`, regenerate `docs/test-cases.md`, then rerun `--check`. **Source**: `tests/gen_test_docs.py`, `docs/testing.md` §2.

- **Trigger**: hand-deriving an expected console or buffer boundary. **Symptom**: a test fails because the expected count ignores wrapping or the NUL byte. **Criterion**: count the literal characters, then add one for the NUL; test the failing capacity and the exact-fit capacity separately. **Source**: `docs/high-level-design.md` §4.

- **Trigger**: editing a controlled document. **Symptom**: `doc_version_check` fails with "body changed but version unchanged". **Criterion**: run `python tests/doc_version.py --bump <file>`; new files need no bump. **Source**: `docs/process/document-versioning.md` §4.

- **Trigger**: adding or renaming `.ai` records. **Symptom**: `ai_index_check` fails. **Criterion**: run `python tools/gen_ai_index.py`; never hand-edit the indexes. **Source**: `.ai/README.md`.

- **Trigger**: writing a generated document by hand. **Symptom**: the next regeneration overwrites the edit and `--check` fails. **Criterion**: change the generator, then regenerate. **Source**: `docs/index.md` §1.6.

- **Trigger**: waiting for a `cat`/command marker in the boot smoke test after a command echo or earlier step already printed similar text. **Symptom**: `read_until(marker)` returns immediately against the cumulative serial buffer without waiting for the new output. **Criterion**: pick a marker that only the awaited output contains (for example with a trailing `\n`, or a fresh sentinel command after the step) before asserting ordering. **Source**: `tools/build_os.py` `boot_and_drive`, TC-010 `fat32_overwrite`.

- **Trigger**: running two Bochs boot rounds against one disk image path. **Symptom**: Bochs `>>PANIC<< image locked: <img>`. **Criterion**: Bochs opens disk images exclusively; give each round its own copy. **Source**: `.ai/bug-log.md` BUG-001, `tools/build_os.py`.

- **Trigger**: expecting a file written in an interactive `--run-gui` Bochs session to survive a relaunch. **Symptom**: `/NAME` disappears after closing the window and starting the launcher again. **Criterion**: default interactive runs boot from per-launch root copies removed on exit; pass `--persist` (run.bat does) so `<out_dir>/atalanta-persist-root.img` is created once and reused, and delete that file to reformat; a leftover Bochs process holding it fails with `image locked` (BUG-001). **Source**: ADR-0012, `tools/build_os.py` `prepare_gui_disks`.

## 3. Kernel and boot

- **Trigger**: adding a boot-chain step. **Symptom**: the boot smoke test does not reach the expected post-boot state. **Criterion**: assert the documented post-boot console state; a fault must panic, not loop silently (INV-06). **Source**: `docs/high-level-design.md` §2–§3.

- **Trigger**: writing into a console or framebuffer region. **Symptom**: out-of-bounds write or truncated output reported as success. **Criterion**: check the region bound, wrap at the edge, and never write past the framebuffer. **Source**: `docs/high-level-design.md` §4.

- **Trigger**: a real-mode floppy CHS read. **Symptom**: boot crash `prefetch: EIP [00010000] > CS.limit [0000ffff]`. **Criterion**: `int 0x13 AH=0x02` reads to `ES:BX`, not `ES:DI`; copy the buffer pointer into `BX` first. **Source**: `.ai/bug-log.md` BUG-002, `boot/mbr.ttm`.

- **Trigger**: passing a comparison of `u64` values to an `i32` parameter in Matum. **Symptom**: type mismatch at compile time; the `u64` comparison yields `i64`. **Criterion**: wrap it in `cast(i32, a < b)` (i32 comparisons already yield i32). **Source**: `matum/src/ir/irgen.c` comparison typing, `kernel/kernel.mtm` `guard` call sites.

- **Trigger**: asserting a new panic path in the boot smoke test. **Symptom**: the marker is never found because the boot halts at the panic line. **Criterion**: drive the trigger over COM1, read until the panic `desc` marker, and assert the exact `PANIC code=<decimal> desc=<name>` line; validate the red phase first with a deliberately wrong expectation. **Source**: `docs/testing.md` §3, `tools/build_os.py` `sanity_guard`.

- **Trigger**: printing multi-call console output in a preemptible context that can switch to another output-writing task (e.g. a `spawn` confirmation after marking a task runnable). **Symptom**: the Boot 16 `kernel_multitask` marker count fails intermittently on a first build while the same image passes on re-run. **Criterion**: wrap any multi-`kputs`/`kput_u64` sequence that must stay on one line in `cpu_cli()`/`cpu_sti()` (as `task_worker` already does), so a PIT tick cannot interleave another task's output mid-line. **Source**: `.ai/bug-log.md` BUG-008, `kernel/kernel.mtm` `cmd_spawn`/`task_worker`.

## 4. Documents and handoff

- **Trigger**: writing a new document. **Symptom**: `check_docs` reports a missing registration or a missing frontmatter field. **Criterion**: register the file in `docs/index.md` §1 and add the seven frontmatter fields. **Source**: `docs/index.md` §4.

- **Trigger**: writing prose on Windows. **Symptom**: `git diff` reports CRLF on files that must be LF. **Criterion**: write with `newline="\n"` or read/write bytes; `.gitattributes` enforces LF. **Source**: `.gitattributes`.

- **Trigger**: writing an example id in a template or document code fence. **Symptom**: `check_docs` reports a reference to an undefined `SESSION-` / `ADR-` / `BUG-` id. **Criterion**: use a placeholder that cannot match the reference regex (for example `SESSION-<YYYYMMDD>-<NN>`), or create the referenced record. **Source**: `docs/process/session-handoff.md` §4, `tests/check_docs.py`.

- **Trigger**: ending a session. **Symptom**: the next session cannot tell what is done or why. **Criterion**: write the handoff, update the status and log, and sync this file. **Source**: `docs/process/session-handoff.md`.

- **Trigger**: committing code and an `Accepted` ADR without rewriting `development-status.md`, `development-log.md` and `plan/roadmap.md`. **Symptom**: the tracking documents still say the phase is "not started" while the code and requirements are `Implemented`; the mechanical gates pass because they check structure, not prose. **Criterion**: before closing a session, reconcile the status snapshot, the roadmap phase and the `.ai` cards/handoffs with the committed reality. **Source**: `docs/process/session-handoff.md`, `docs/process/change-control.md`.

## 5. Maintenance

- Add an entry when this session hit a pitfall that the next session will likely hit again.
- Do not add runtime numbers, task status, commit hashes or personal paths.
- When this file conflicts with an authoritative source, the source wins; record the conflict in a handoff instead of "fixing" it here.

## 6. User-mode security boundary

- **Trigger**: reviewing syscall safety after a privilege-boundary change. **Symptom**: the security document may still describe the earlier boot-only boundary. **Criterion**: compare the security document with accepted ADRs and record conflicts before implementation. **Source**: `docs/process/change-control.md` §4.

## 7. Matum KEX fixtures and toolchain pitfalls

- **Trigger**: writing a Matum user program that receives command-line arguments. **Symptom**: `matumc` reports `error: static user program requires main returning i32 with zero or three parameters`, or `dereference` requires an unsafe context. **Criterion**: declare `export unsafe function main(argc: i64, argv: pointer(pointer(u8)), envp: pointer(pointer(u8))): i32` (all three parameters; two parameters are rejected) and build with `--target=x64-freestanding --format=kex --static --pie=no --no-relocations --entry=_start`. **Source**: `tools/build_os.py` `ARGS_SOURCE`/`compile_user_kex`.
- **Trigger**: running `matumc` on a probe file outside the Matum repository. **Symptom**: the compiler cannot write its output there. **Criterion**: stage probes in a temporary directory inside the sibling `../matum` checkout (or use a `TemporaryDirectory(dir=MATUMC_DIR)` as `build_os.py` does); clean up afterwards. **Source**: Matum toolchain sandboxing, `tools/build_os.py`.
- **Trigger**: running a shell heredoc such as `python - <<'PY'` whose script text contains single quotes. **Symptom**: bash reports `unexpected EOF while looking for matching`. **Criterion**: write the patch script to a file under `tmp/` with the Write tool and run `python tmp/<script>.py`. **Source**: Git Bash shell quoting in this workspace.
- **Trigger**: expecting `python tools/build_os.py --update-golden` to refresh `tools/golden-images.sha256`. **Symptom**: the flag is silently ignored (unknown flags are not parsed) and the manifest keeps the old hash, so `--check-golden` fails. **Criterion**: `build_os.py` only implements `--check-golden`; after an intended image change, read the measured `[image] ... sha256=` lines, write both hashes into `tools/golden-images.sha256`, and verify with `--check-golden`. **Source**: `tools/build_os.py` `main()`.
- **Trigger**: adding a fixture to the FAT32 root image (for example the `/bin` directory with `/bin/*.kex`). **Symptom**: existing checks that count root entries (`ls / | wc` in `stdin_consumers`) fail or assert stale numbers. **Criterion**: search `tools/build_os.py`, `docs/requirements.md` and `docs/testing.md` for `ls / | wc` and entry counts and update them in the same batch. **Source**: TC-040 (`5 5 44` -> `6 6 48`).

## 8. Split kernel units (Matum multi-object build)

- **Trigger**: moving kernel functions into a new `.mtm` unit and calling them from `kernel/kernel.mtm` (or vice versa). **Symptom**: `tatum-link` reports `undefined symbol '<name>'` even though the function is defined in another object, or `matumc` rejects `extern let g_name: u64;` with `expected function, got 'let'`. **Criterion**: Matum's C frontend exports functions across objects only when the definition is marked `export unsafe function ...` (emits `PUBLIC`); the consumer declares `extern function name(params): ret;` (emits `EXTERN`). It has no `extern` variable declaration: each unit must own its file-local globals and use exported accessor functions if state must be shared. **Source**: `kernel/console.mtm`, `kernel/heap.mtm`, `kernel/ata.mtm`, `tools/build_os.py` (TC-041).

- **Trigger**: compiling several kernel units with `matumc` in one build. **Symptom**: scratch outputs collide or a unit fails the entry check. **Criterion**: stage unique scratch names per unit inside `MATUMC_DIR` (`atalanta_<unit>.asm/.obj`), pass the same `--target=x64-freestanding --entry kernel_main` flags to every unit (a non-entry unit still compiles with `--entry kernel_main` without defining it), copy each `.obj` back to the build temp dir, delete scratch files, and link the objects in a fixed order with `tatum-link`. **Source**: `tools/build_os.py` `compile_kernel_unit` logic, TC-041.

- **Trigger**: verifying that an internal code-motion refactor changed nothing. **Symptom**: all boot smoke checks pass but `golden_image` fails because the linked kernel layout changed the floppy image hash. **Criterion**: measure the new hash with `--build-only`, write it to `tools/golden-images.sha256` only if the layout change is intended, then re-run `--check-golden`; confirm root image hash separately (it may stay unchanged when only the kernel changes). **Source**: TC-041 (`d6b6d2a8…` → `54e15d30…`, root `3bc53712…` unchanged).

## 9. User runtime and ADR drafting pitfalls

- **Trigger**: writing a Matum KEX user program that needs a syscall other than `sys_putstr`/`sys_exit`. **Symptom**: `matumc --format=kex` implies `--user-program`, which rejects `extern function` ("external symbols are not supported in static user programs"), inline assembly and heap intrinsics, and special-cases only the two built-in wrappers in its C backend. **Criterion**: compile the user program with `--target=x64-freestanding --object-format=win64` (object mode permits `extern function` and `export`), assemble an Atalanta-owned runtime object with `tatum -f win64` (declare `extern main` in the `.ttm`; `_start` plus `sys_*` wrappers set `RAX` and execute `syscall`, preserving Win64 callee-saved `RDI`/`RSI`), then link both with `tatum-link --target=kex --image-base=0x8000000000 -e _start`. **Source**: Matum `src/backend/x64_ir.c` `g_user_program` special cases; ADR-0039 drafting probe (4,360-byte KEX v2, flags `0x32`).

- **Trigger**: an ADR obligation names a requirement or card id that will only be created at implementation. **Symptom**: `python tests/check_docs.py --selftest` fails with `reference to undefined FR-35`. **Criterion**: refer to "the new P25 functional requirement (numbered at implementation)" until `docs/requirements.md` adds the id; do not name future FR/TC ids in draft ADRs. **Source**: ADR-0039 drafting gate run.

## 8. Matum object-mode string ABI, waiter ids and P25 smoke markers

- **Trigger**: calling an `extern function path: pointer(u8)` from a Matum program compiled with `--object-format=win64` and passing a string literal directly (for example `sys_open("/HELLO.TXT", 0)`). **Symptom**: the runtime wrapper receives the literal's length in place of the next argument and the call fails or writes the wrong byte count; inspection of the emitted assembly shows the literal expanded into a two-slot `String {ptr, len}` pair that shifts every following Win64 argument register. **Criterion**: bind the literal to a `pointer(u8)` local first (`let p: pointer(u8) = "/HELLO.TXT";` then `sys_open(p, 0)`); a stored `pointer(u8)` lowers to a single register slot. **Source**: TC-042 `iotest.kex`/`fileio.kex`, Matum C11 frontend object mode.
- **Trigger**: a thread waits or sleeps and is woken by `sched_wake(tid, result)`. **Symptom**: `start -w` hangs after `start ok id=1` because thread 0 (the shell waiter) is silently rejected by an idle-membership guard like `if (tid <= 0) return;`. **Criterion**: thread 0 is the fixed shell thread and a valid waiter; use `tid < 0 || tid >= 8` for the invalid-id check and start sleep-wakeup scans at thread 1. **Source**: TC-042 bring-up defect fixed before commit.
- **Trigger**: reusing a marker string from an earlier boot step in a later `boot_and_drive` step (for example sending `ps` twice and waiting for `"0 main running"` both times). **Symptom**: `read_until` checks the whole accumulated serial buffer, so the second wait returns immediately before the second output arrives and a `count(...) == 2` assertion flakes. **Criterion**: wait for a fresh, distinct marker per step or assert the final count once after a unique marker. **Source**: TC-042 `kex_file_io` check.
- **Trigger**: linking a Matum user object with the Atalanta runtime. **Symptom**: `matumc --format=kex` injects only the built-in syscall wrappers and rejects new ones; direct object-mode compile with `--object-format=win64` plus `tatum -f win64` (`user/runtime.ttm`) and `tatum-link --target=kex --image-base=0x8000000000 -e _start` yields a valid static KEX v2 (header flags `0x32`) without touching Matum. **Criterion**: keep the runtime stub in `user/runtime.ttm`, assemble it once per build into `tmp/runtime.obj`, and stage Matum scratch objects inside `MATUMC_DIR` as the existing build helpers do. **Source**: TC-042 `tools/build_os.py`.
- **Trigger**: mapping a new fixed kernel MMIO/framebuffer window into `PD` (`0x92000`). **Symptom**: `vmm_self_test` fails (`VMM map/verify: FAIL`) and `heap` panics (`PANIC code=144 desc=heap: alloc p1`). **Criterion**: `0x20000000` (`PD[256]`) is already reserved for `g_heap_base` (`kernel/heap.mtm`) and `vmm_self_test`; place new fixed MMIO windows at a non-overlapping PD range such as `0x30000000` (`PD[384..387]`). **Source**: TC-043 / ADR-0040 (`fb_boot_init`).
- **Trigger**: writing 16-bit segment-override memory operands or comments in Tatum `.ttm` assembly. **Symptom**: `AS029` ("segment override must be written outside the brackets") or `LX004` on semicolon comments. **Criterion**: write `fs:[si]` (not `[fs:si]`) and use `//` for comments with ASCII-only characters. **Source**: TC-043 (`boot/loader.ttm`, `kernel/font.ttm`).


## 10. KEX capability manifest and capability-gate pitfalls

- **Trigger**: adding a `KEX_DIR_CAPABILITY` directory to a KEX image at build time, or gating an existing syscall behind a per-process capability. **Symptom**: the image is refused with `start: invalid image` although the header is intact, or an existing syscall fixture (`iotest.kex`) starts failing on error codes it never asserted. **Criterion**: a `matumc` image has an empty directory table at offset 120 and a `tatum-link` image at offset 168, both with free bytes up to file offset 4096 - append the 24-byte `KexCapability` payload there, append a `KexDirEntry` (type 7) at the end of the directory table, bump `dir_count` at header offset 48, and recompute `header_crc32` as `zlib.crc32(header[0:72] with bytes 68..71 zeroed)`; the loader must accept the REQUIRED flag for the known type 7 only. For the syscall side, run the capability gate **after** the existing handle checks so handle-level denials keep their ADR-0039 codes and only the class denial adds a new code. **Source**: ADR-0041 drafting probe (`matumc` image dir table 120, `tatum-link` image 168, CRC reproduced).
- **Trigger**: letting an executable declare the authority it wants. **Symptom**: a hand-written or hostile image widens its own rights and the kernel trusts the payload it is about to run. **Criterion**: the effective mask is always `grant_profile AND manifest.requested_caps`; the manifest can only remove authority, the trust root stays in the kernel, and no prompt is involved. **Source**: ADR-0041 §2.3.

- **Trigger**: running `start -w` with a child that exits quickly (e.g., an early syscall denial followed by immediate `exit`). **Symptom**: child output appears, then `wait ok ...` never prints and the shell never prompts again (`serial` freezes after the child's last line). **Criterion**: do not `cpu_sti()` between setting the child `RUNNABLE` and `kernel_wait_proc`'s `cpu_cli()`; keep interrupts masked (`cpu_cli()`) across child activation and `kernel_wait_proc` entry so `sched_wake` always observes thread 0 as `BLOCKED` (BUG-012). **Source**: `.ai/bug-log.md` BUG-012, `kernel/kernel.mtm` `cmd_start`.

- **Trigger**: asserting exact COM1 transcripts that mix `sys_putstr` output with `sys_write` or shell `start ok`/`wait ok` lines. **Symptom**: contiguous substring check fails even though every expected text line appears on screen. **Criterion**: `sys_putstr` goes through kernel `kputs`, which expands `\n` to `\r\n` on serial, whereas `sys_write` (`user_console_write` -> `kputc`) and shell confirmation lines emit plain `\n`; write `\r\n` after `sys_putstr` text in exact-match strings and pick per-step markers that never appeared in earlier output of the same boot round. **Source**: `tools/build_os.py` Boot 27 (`kex_caps`), `kernel/kernel.mtm` `kputs`.

- **Trigger**: initializing capability/profile tables or string pointer globals at module scope in Matum. **Symptom**: globals are zero on first use even though string initializers were written (or module-level initializers are dropped). **Criterion**: Matum places module-level globals in `.data?` without emitting initializers; assign string tables and class constants inside a boot-time init function (`cap_init()`) called from `kernel_main`. **Source**: `kernel/kernel.mtm` `cap_init` (TC-044).

- **Trigger**: running `build_os.py` Bochs smoke tests while external host processes heavily load the disk or CPU (e.g. ~130% `% Disk Time` from non-project processes). **Symptom**: many unrelated rounds fail together with `no 'root@hermes: /home/root #' prompt` and `serial=''`, including a control build of unmodified `HEAD` kernel, while a single unhurried VM reaches the prompt after ~13 s (past the 8 s prompt timeout). **Criterion**: check `Get-Counter '\PhysicalDisk(_Total)\% Disk Time'` and concurrent Bochs/VM processes, wait for external load to subside and run `python tools/build_os.py --check-golden` alone in the foreground; never loosen the test timeout or change expected output to mask host contention. **Source**: TC-044 handover verification, `tools/build_os.py` `boot_and_drive`.
