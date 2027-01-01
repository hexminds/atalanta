---
title: Glossary
doc_id: GLOSSARY
version: 0.32
status: Accepted
owner: funnyddq
last_reviewed: 2027-01-01
category: overview
source_of_truth: true
---

# Glossary

> This file is the **single source of truth for terminology**. Use these names everywhere: code, tests, documents, task cards and handoffs. A new term enters here first (L2, ADR required).

## 1. Process terms

| Term | Meaning | Do not call it |
| --- | --- | --- |
| **Controlled document** | A file under `docs/` or `AGENTS.md` that carries frontmatter and is checked by `check_docs.py` | "main doc", "spec file" |
| **Single source of truth** | The one document that decides a class of facts; listed in [`index.md`](index.md) §1 | "master document" |
| **ADR** | Architecture Decision Record under `docs/adr/`; only `Accepted` ADRs bind | "design note" |
| **Task card** | The authorization boundary of one task, under `tracking/task-cards/` | "ticket", "todo" |
| **Handoff record** | Per-session record under `.ai/sessions/` describing what actually happened | "session log" |
| **Change level** | L0–L3 classification that decides whether an ADR and a card are needed | "priority" |
| **Design proposal** | The five-element plan in a task card, written before code | "approach note" |

## 2. Verification terms

| Term | Meaning | Do not call it |
| --- | --- | --- |
| **Gate** | A script or check that must pass before a commit or in CTest | "check" (when it is a gate) |
| **Golden** | A checked-in expected output used as the reference in a comparison | "baseline", "reference" |
| **Generated artifact** | A file produced by a generator and verified with `--check`; never hand-edited | "auto file" |
| **Red phase** | The observed failing state of a test written before the implementation | — |
| **Green phase** | The passing state after the minimal implementation | — |
| **Verification matrix** | The table in [`testing.md`](testing.md) §1.1 that maps change type to required checks | "test plan" |
| **SKIP 77** | A CTest result meaning a required external dependency is missing | "pass" |

## 3. Kernel terms

| Term | Meaning | Do not call it |
| --- | --- | --- |
| **Kernel** | The Matum code that initializes the CPU and owns the console; the body of the boot image | "core", "engine" |
| **Bootloader** | The first-stage real-mode loader that locates the kernel and jumps to its entry point | "loader", "stub" |
| **Boot chain** | The ordered handoff bootloader → kernel entry → init → console | "startup sequence" |
| **Console driver** | The kernel module that owns the VGA text framebuffer and exposes clear/write | "tty", "screen" |
| **Boot image** | The deterministic, byte-identical output `atalanta-floppy.img` produced from source | "binary", "ROM" |
| **Panic** | A fatal, deliberately encoded stop that prints a source location and a stable code | "crash", "hang" |
| **Guard** | A runtime invariant check that emits the panic report with stable code `0x90` and halts when its condition is false (ADR-0009) | "assertion macro", "crash check" |
| **Handoff state** | The documented register/segment contract passed from bootloader to kernel (INV-07) | "entry args" |
| **Stdout** | The console output stream of a command; `>` redirects it into a capture buffer | "screen output", "console echo" |
| **Output capture** | The `kputc` branch that accumulates bytes into a 16384-byte buffer (four clusters) while redirection is active | "pipe buffer", "tee" |
| **stdin** | The input stream a command reads; for the `|` pipeline it is the previous stage's captured stdout handed off into `g_stdin_buf` for the next stage's bare `cat`, `wc`, `head` or `tail` to consume through the single `stdin_getc()` streaming stdin source (ADR-0020, ADR-0021); a non-final stage carrying `>`/`>>` writes its stdout to a file and hands the next stage empty stdin (ADR-0021) | "keyboard stream" (the shell prompt reads PS/2 + serial input, not stdin) |
| **streaming stdin** | The single byte-oriented input path `stdin_getc()` that the four stdin consumers `cat`/`wc`/`head`/`tail` share; it selects a source — none, the `g_stdin_buf` piped buffer, or a FAT32 file walked cluster-by-cluster through `g_ata_buf` — and returns one byte (or end-of-input) per call, replacing each consumer's duplicated file-vs-buffer branch with unchanged output (ADR-0021) | "input abstraction" (when naming the concrete reader) |
| **pipe** | The shell `|` operator that feeds one command's captured stdout to the next command's stdin (`cat` with no path, `wc`, `head` or `tail`); chained across any number of stages and composed with `>`/`>>` on the final command with POSIX semantics (ADR-0019), and `>`/`>>` in a non-final stage redirects that stage's stdout to a file and feeds empty stdin to the next stage (ADR-0021) | "redirection" |
| **emit** | The shell command `emit <n>` that prints exactly `n` bytes (0–65535) of the repeating 16-byte pattern `0123456789ABCDEF` with no trailing newline, used to generate deterministic multi-cluster test content (ADR-0015) | "pattern writer", "random data generator" |
| **wc** | The shell command `wc [path]` that prints `<lines> <words> <bytes>` for a file path or the piped stdin — a `\n`-terminated line, a maximal run of non-space/tab/newline bytes as a word, and the input length in bytes — and prints `wc: missing input` with no path and no pipe (ADR-0020) | "word count", "line count" |
| **head** | The shell command `head [path]` that prints the first 10 lines of a file path or the piped stdin verbatim (no count flag), and prints `head: missing input` with no path and no pipe (ADR-0020) | "first lines", "top" |
| **tail** | The shell command `tail [path]` that prints the last 10 lines of a file path or the piped stdin verbatim (buffering the ≤ 16384-byte input in `g_stdin_buf`, no count flag), and prints `tail: missing input` with no path and no pipe (ADR-0020) | "last lines", "bottom" |
| **Debugger monitor** | The interactive COM1 command loop entered on a debugger stop (`dbg`, `#BP`, `#DB`) with prompt `dbg> `, responding `OK` or `ERR <reason>` (ADR-0011) | "debug shell", "gdb" |
| **Debugger stop** | The transition from executing code into the monitor, reported as `DEBUG stop=<entry\|bp\|step> rip=0x<hex>` (ADR-0011) | "break", "trap" |
| **Breakpoint** | A software breakpoint that replaces the first byte of an address with `0xCC` (`int3`) and restores it while stopped (ADR-0011) | "watchpoint", "hardware breakpoint" |
| **Single-step** | Resuming one instruction by setting RFLAGS.TF so `#DB` re-enters the monitor with `stop=step` (ADR-0011) | "step into", "trace" |
| **Hermes** | The name of the interactive shell; its prompt is `root@hermes: ` + current path + ` #`, and the boot banner and `info` still report `Matum x64 OS` (the shell name is not the OS name) (ADR-0022, ADR-0023, ADR-0024) | "Matum shell", "matum" |
| **prompt** | The shell's per-line prefix `root@hermes: <path> #` that shows the current path (`root@hermes: /home/root #` at the default working directory, `root@hermes: /SUB #` after `cd /SUB`) and is printed before each input line (ADR-0022, ADR-0023, ADR-0024) | "PS1", "command prompt" |
| **Shell variable** | A PowerShell-style `$name` binding set with `$name = "value"`, `$name = 1` or `$name = $other` (silent; an undefined reference prints `var: not found`, anything else prints `set: expected quoted value`), stored in a fixed 16-entry user table and expanded by `shell_preprocess()` into `g_cmd2` before dispatch; `$PWD` is a read-only built-in that expands to the current path, assigning to it prints `set: read-only`, and a 17th distinct variable prints `var: table full` (ADR-0022, ADR-0028) | "user variable" (when naming the whole mechanism), "export" |
| **Environment variable** | A read-only `$env:NAME` entry resolved by name from the kernel's own boot identity — exactly `OS` (`Matum x64 OS`), `ARCH` (`x64`) and `SHELL` (`Hermes`) — expanded by `shell_preprocess()`; there is no mutable environment, no inheritance and no `$env:PATH`/`$env:HOME` (ADR-0022) | "process environment", "PATH variable" |
| **task** | The historical generic name for an independently scheduled kernel execution context, superseded by the **process**/**thread** split (ADR-0036): the old flat 8-slot task table is replaced by a 4-slot process table plus an 8-slot thread table, and "task" survives only where the shell output (`ps`) and the pre-ADR-0036 ADRs still say it (ADR-0026, ADR-0035, ADR-0036) | "process", "thread" (when naming the two current object kinds) |
| **process** | The object that owns an address space and code image, not a scheduling state (Windows NT `CreateProcess` semantics): a fixed 4-slot entry holds the `CR3` (a private page table from ADR-0035), the ring-3 image frames and the working directory; process 0 is the permanent kernel process that hosts the `main`/shell thread and the built-in `busy`/`worker` kernel threads, and a ring-3 `hello` process plus its primary thread is created by `spawn` (ADR-0036) | "task" (when meaning the address-space owner), "program" |
| **thread** | The scheduling unit that owns the execution context (Windows NT `CreateThread` semantics): a fixed 8-slot entry holds the saved 15-GPR `rsp` frame, a kernel stack and a ring-3 user stack plus a link to its owning process; threads of one process share that process's `CR3`, the scheduler round-robins threads rather than processes, and the last thread's exit tears down its process (ADR-0036) | "task" (when meaning the scheduling unit), "lightweight process" |
| **task table** | (Replaced) The old fixed 8-slot table of tasks — each slot holding a used flag, a name, a saved `rsp` and a stack page — over which the scheduler advanced its round-robin cursor; replaced in ADR-0036 by the 4-slot **process table** plus the 8-slot **thread table** (ADR-0026, ADR-0036) | "process table", "thread table" (when naming the current tables), "task list" |
| **scheduler** | The timer-driven dispatcher that, on each tick, stores the current thread's `rsp`, sends EOI, advances the cursor over the 8-slot thread table's `RUNNABLE` slots, reloads `CR3` (through `load_cr3`) only when the next thread belongs to a different process than the current one, writes `TSS.RSP0` to the next thread's kernel-stack top, and returns the next thread's `rsp` in `rax` for the ISR stub to swap in (ADR-0026, ADR-0036) | "dispatcher", "task manager" |
| **context switch** | The save/restore of the 15 GPRs plus the full 64-bit `iretq` frame (`rip`/`cs`/`rflags`/`rsp`/`ss`) around a swap of `rsp`, plus a `mov cr3` to the incoming process's page table only when the incoming thread belongs to a different process, and a `TSS.RSP0` write to the incoming thread's kernel-stack top on every switch; `iretq` always pops five qwords in 64-bit mode even at the same privilege level, so a fresh thread stack pre-seeds all five (ADR-0026, ADR-0035, ADR-0036) | "task switch", "process switch" |
| **process address space** | A ring-3 process's private 4-level page table (the pre-ADR-0036 name was "per-task address space"): a fresh 4 KiB `PML4` whose `PML4[0]` points at the shared supervisor-only kernel mapping (`0x91003`) and whose `PML4[1]` points at a private `U/S`-marked `PDPT`/`PD` subtree mapping only that process's KEX image and user stack in the first 1 GiB of the private subtree; kernel threads keep the boot table (`CR3 = 0x90000`) and never get a `PML4[1]`; every thread of the process shares this single `CR3` (ADR-0035, ADR-0036) | "per-task address space" (the old name), "page-table copy" (the kernel mapping is shared by reference, not replicated) |
| **W^X / NX** | Write-XOR-Execute enforced through the NX PTE bit: `EFER.NXE` (bit 11) enables the NX bit (PTE bit 63), so user code pages map `U/S + R` (NX clear — executable, not writable) and user data/stack pages map `U/S + R/W + NX` (NX set — writable, not executable); a page is never both writable and executable (ADR-0036) | "DEP", "no-execute" (prefer NX/W^X) |
| **PIT** | The 8253 programmable interval timer, programmed on channel 0 in mode 3 with divisor 11932 (~100 Hz) and unmasked on IRQ0 to drive preemption through IDT vector 0x20 (ADR-0026) | "APIC timer", "system clock" (it is a tick source, not a wall clock) |
| **preemption** | A running task being interrupted by the timer tick, its state saved on its stack, and resumed when the round-robin cursor reaches it again; this is what keeps a CPU-bound task from stalling the shell (ADR-0026) | "timeslice", "yield" (tasks are preempted, not cooperative) |
| **worker** | The built-in demo task that prints `worker 0`..`worker 4` (each line emitted atomically between `cli`/`sti`) and then idles in a `hlt` loop until killed (ADR-0026) | "demo task" (when naming the concrete task) |
| **busy** | The built-in demo task that spins silently forever, used by the smoke test to prove preemption lets the shell keep answering (ADR-0026) | "spin task", "CPU burner" |
| **spawn** | The shell command `spawn <name>` that creates a built-in kernel thread (`busy`/`worker`, in kernel process 0) or a ring-3 process plus its primary thread (`hello`): it allocates the thread's kernel stack and the process-owned user stack and pre-seeds the `iretq` frame and, for a ring-3 process, allocates a process-table slot with a private page table and KEX image, printing `spawn ok id=<n>`, `spawn: missing name`, `spawn: bad name`, `spawn: table full` or `spawn: process table full` (ADR-0026, ADR-0036) | "start task", "fork" (there is no fork/exec) |
| **ps** | The shell command that prints one `<id> <name> <running\|runnable>` line per non-free thread-table slot (ADR-0026, ADR-0036) | "task list command", "process list" (it lists threads, not processes) |
| **kill** | The shell command `kill <id>` that frees a thread's stacks and marks its slot free — and, when the thread was the last of a non-kernel process, tears down that process's page table and code image — printing `kill ok` or `kill: bad id`; thread 0 cannot be killed (ADR-0026, ADR-0036) | "stop task", "terminate process" |
| **Tab completion** | The shell line-editor feature (ADR-0027, ADR-0029, ADR-0030) where pressing Tab (PS/2 scancode 0x0F, mapped to ASCII 9) completes a directory or file name — and, when the cursor is on the first whitespace-delimited token of a line with no `/`, a built-in command name, or a variable name (when the current name component begins with `$`, drawn from `$PWD`/`$env:OS`/`$env:ARCH`/`$env:SHELL` and the ≤16 `$name` user variables) — the editor splits the last token at its final `/` into a directory and a name prefix, walks that directory with the same VFAT-LFN/8.3 logic as `vfs_list`, and completes a single match in place (directories gain a trailing `/`, commands and variables do not), extends the longest common prefix for multiple matches, or lists the candidates and redraws the prompt when no further prefix exists; command completion reads the one static space-separated list that `help` also prints and variable completion matches case-sensitively like `var_find`/`env_lookup`; matches are capped at 32 and completion never overflows the 120-byte command buffer | "autocomplete" (when naming the shell keybinding), "path guessing" |

## 4. Storage and filesystem terms

| Term | Meaning | Do not call it |
| --- | --- | --- |
| **Boot medium** | The 1.44 MB raw floppy that carries the boot chain and the kernel; not FAT12-formatted | "boot disk", "system floppy" |
| **Data medium** | The 64 MB full-disk FAT32 volume mounted at the path root `/` | "data disk" (when contrasting with the boot floppy), "drive" |
| **Block device driver** | The kernel module that reads/writes 512-byte sectors from the ATA primary master via PIO | "disk driver", "IDE driver" |
| **FAT32 driver** | The kernel module that parses the FAT32 on-disk format (BPB, FAT, clusters), reads files, creates/overwrites/appends a single-cluster or multi-cluster file (up to four clusters), deletes files, and creates/removes directories and looks up entries in any directory cluster (ADR-0016) | "filesystem module", "fs layer" |
| **Output redirection** | The shell `>` syntax that captures a command's stdout and writes it to a new or existing 8.3 file (up to four clusters) on the FAT32 volume | "pipe to file" |
| **Single-cluster file** | A file whose data fits in one cluster (4096 bytes) | "big file", "streamed file" |
| **Multi-cluster write** | The `>`/`>>` path that creates, overwrites or appends an 8.3 file by allocating, linking, zero-padding or freeing clusters to grow or shrink its chain up to four clusters (ADR-0015) | "big write", "stream write" |
| **Overwrite** | The `>` path that replaces the content of an existing 8.3 file in place, growing or shrinking its cluster chain (allocating/linking or freeing tail clusters) and updating its directory-entry size (ADR-0010, ADR-0015) | "delete+create", "recreate" |
| **Append** | The `>>` path that writes captured stdout to the end of an existing 8.3 file, extending its cluster chain when the appended bytes cross a cluster boundary and updating the directory-entry size without truncating the existing bytes (ADR-0013, ADR-0015) | "add to file" (it does not create a missing file), "write at end" |
| **Delete** | The `rm` path that removes an existing single-cluster or multi-cluster 8.3 regular file by freeing its whole cluster chain in both FAT copies and tagging its directory entry free (ADR-0014) | "erase" (the data bytes are not zeroed; only the FAT chain is freed and the entry is tagged free) |
| **Multi-cluster file** | A file whose FAT32 cluster chain has more than one cluster, up to four clusters (16384 bytes); `cat` reads it and `>`/`>>` can create, overwrite and append it (ADR-0015) | "chained file", "large file" |
| **VFS** | The single-mount layer that maps the FAT32 root directory to the path root `/` and resolves absolute or relative 8.3 paths component-wise with a kernel-global current directory (ADR-0016); a naming convention, not POSIX | "path layer", "mount manager" |
| **Mount** | The one mapping of the FAT32 root directory to `/`; there is exactly one | "attach", "assign drive letter" |
| **Root directory** | The FAT32 root directory, stored at the root cluster (cluster 2) | "top folder", "C:\" |
| **Directory** | A FAT32 directory entry with attribute `0x10` whose cluster chain holds 32-byte entries; the first two are `.` (own cluster) and `..` (parent cluster) (ADR-0016) | "folder" |
| **Current directory** | The kernel-global `g_cwd_cluster` that a relative path resolves from; it starts at the root and `cd` changes it (ADR-0016) | "working directory", "cwd" |
| **mkdir** | The shell command that creates a directory at an absolute or relative path — allocating one cluster, writing the `.`/`..` entries and a `0x10` entry in the parent — printing `mkdir ok` (ADR-0016) | "make directory", "create folder" |
| **cd** | The shell command that changes the current directory to an absolute or relative directory path, silently on success (`cd` with no argument returns to the root) (ADR-0016) | "chdir" |
| **rmdir** | The shell command that removes an empty directory — freeing its single cluster and tagging its parent entry free — printing `rmdir ok` (ADR-0016) | "remove directory", "delete folder" |
| **Path** | A `/`-separated sequence of 8.3 components resolved from the root (a leading `/`) or the current directory, e.g. `/SUB/INSIDE.TXT` (ADR-0016) | "file address", "full path" (it is not a POSIX path) |
| **LFN** | A FAT32 VFAT long file name stored as a chain of 32-byte directory entries with attribute `0x0F` that precede the short entry; each entry carries a sequence byte (bit `0x40` marks the last, stored first), 13 UTF-16LE code units and the short-entry checksum, and the driver accepts the assembled name only when the checksum matches, else falls back to the 8.3 name (ADR-0017) | "long filename block", "extended name" |
| **UTF-16LE** | The 16-bit little-endian encoding used on disk for VFAT long names; the kernel converts UTF-8 <-> UTF-16LE at the directory-entry boundary (BMP code points map to 1-3 UTF-8 bytes, non-BMP use surrogate pairs) (ADR-0017) | "wide string", "widechar name" |
| **Short alias** | The mandatory 8.3 short entry that carries the real cluster, size and attributes and whose 11 bytes define the checksum linking the LFN entries; generated by uppercasing the ASCII subset, stripping `" * / : < > ? \ |`, splitting at the last dot, keeping up to 6 base characters + `~N` and up to 3 extension characters, and dropping non-ASCII characters (ADR-0017) | "8.3 name" (when it is the generated alias of an LFN), "fallback name" |
| **Superfloppy** | A full-disk FAT32 volume whose very first sector is the BPB (no MBR partition table) | "partitionless disk", "raw FAT" |
| **Persistent root disk** | The fixed FAT32 data-disk image `<out_dir>/atalanta-persist-root.img` created from the deterministic root template on the first `--run-gui --persist` launch, reused untouched on later launches and kept after Bochs exits; deleting it is the reformat action (ADR-0012) | "save disk", "root snapshot", "disk override" |
| **KEX** | Kernel Executable, the executable format specified in [KEX-FORMAT](kex-executable-format.md); the static v2 subset contains a 72-byte header, load segments and an optional directory table (ADR-0036) | "ELF", "COFF" (when naming the on-disk KEX image) |
| **crt0** | The user runtime entry stub at the KEX entry address, which reads the initial stack, calls main using the Win64 convention and exits with its return value (ADR-0036) | "kernel entry" |
| **syscall/sysret fast path** | The x86-64 system-call entry and return using the configured MSRs and a kernel stack; RAX carries the syscall number and RDI the first argument (ADR-0036) | "interrupt gate" (when referring to the fast path) |

| **`BLOCKED` state** | A thread state (`g_thread_state = 2`) that keeps the thread's slot, stacks and mapping while omitting it from scheduling; set by `wait`/`sleep` or a kernel foreground wait and cleared by `sched_wake` (ADR-0039) | "zombie" (a process state, not a thread state) |
| **Handle table** | A per-process fixed 8-slot table (`pid*8 + fd`): fds 0/1/2 are permanent console handles and 3..7 are read-only FAT32 file handles opened through `open` (ADR-0039) | "file descriptor" (POSIX wording) |
| **`start -w`** | Hermes foreground process creation: `start -w <path> [args...]` registers the shell as the child's waiter, blocks until exit and prints `wait ok id=<tid> exit=<code>` after `start ok id=<tid>` (ADR-0039) | "run", "exec" |
| **User runtime stub** | `user/runtime.ttm`, the Atalanta-owned Tatum assembly `_start` plus `sys_*` syscall wrappers linked into static KEX v2 user programs (ADR-0039) | "libc" |
## 5. Naming rules

1. One concept has one name in all documents and code.
2. A deprecated name is replaced in the glossary, not silently kept in parallel.
3. If two documents use different names for the same concept, stop and record the conflict per [`AGENTS.md`](../AGENTS.md) §10.
