---
title: Requirements
doc_id: REQ
version: 0.20
status: Accepted
owner: funnyddq
last_reviewed: 2026-12-20
category: overview
source_of_truth: true
---

# Requirements

> This file is the **single source of truth for requirement numbering and acceptance**. Every requirement has one row here and one row in [`traceability.md`](traceability.md). Status values: `Implemented`, `In progress`, `Not started`, `Deferred`.

## 1. Functional requirements

| ID | Requirement | Acceptance | Status |
| --- | --- | --- | --- |
| FR-01 | The project builds a bootable disk image from Matum sources using the Tatum toolchain on Windows (current host; Linux/macOS deferred, see NFR-04), with no third-party runtime dependency. | A clean Windows build produces the image and repeated builds are byte-identical. | Implemented |
| FR-02 | A real-mode bootloader locates the kernel and transfers control to it at a documented entry point. | The Bochs boot smoke test reaches the kernel entry (`matum> ` prompt). | Implemented |
| FR-03 | The kernel initializes the CPU: stack, GDT, protected/long mode, IDT and a minimal ISR. | Boot smoke test reaches a known post-init state without faulting. | Implemented |
| FR-04 | The kernel provides a VGA text console: clear the screen and write a NUL-terminated string. | Boot smoke test drives `clear`/`echo` over COM1 and asserts the console state after a write. | Implemented |
| FR-05 | The kernel handles interrupts through the IDT with a minimal ISR that returns safely. | Boot smoke test triggers `#UD`/`#PF` and observes the documented exception dispatch. | Implemented |
| FR-06 | The documentation framework is enforced by gates: frontmatter fields, unique IDs, contiguous ADR numbers, index coverage, version bumps and context budgets. | The gate scripts pass and their self-tests detect injected errors. | Implemented |
| FR-07 | Every yellow-zone change is authorized by a task card and recorded by a session handoff; defects are recorded in the bug ledger. | `.ai/` contains the card and handoff for the change; the gates verify the indexes. | Implemented |
| FR-08 | The kernel provides an ATA PIO block device driver that reads 512-byte sectors from the ATA primary master (LBA28, polled, no IRQ). | The boot smoke test mounts the `ata0-master` FAT32 volume and reads a known file from it, exercising a sector read. | Implemented |
| FR-09 | The kernel parses a full-disk FAT32 volume and exposes it read-only through a single-mount VFS at `/` that lists a directory and reads a file. | A FAT32 smoke test lists `/` and reads a known file (`/HELLO.TXT`) with the expected bytes. | Implemented |
| FR-10 | The shell redirects a command's stdout to a new file on the FAT32 volume (`echo <text> > /NAME`) using a minimal single-cluster write path (create only, no overwrite/delete). | The FAT32 smoke test redirects `echo` output to a new file and reads it back with `cat` in the same boot; a second redirect to the same name reports `write: file exists`. | Implemented |
| FR-11 | The shell's `>` redirection creates a new file or overwrites an existing single-cluster 8.3 file in place on the FAT32 volume, truncating or extending its content within the 4096-byte cluster and updating the directory-entry size; targets that are not single-cluster regular files are rejected without being modified. | A redirect to a new name prints `write ok`; a redirect to an existing single-cluster file prints `write ok` and `cat` returns the new (shorter or longer) content with no duplicate directory entry; a multi-cluster target prints `write: file too large` and `cat` still returns its original bytes. | Implemented |
| FR-12 | The kernel provides an interactive debugger monitor over COM1: the shell `dbg` command stops into it, `#BP`/`#DB` traps stop there instead of panicking, and the monitor prints the trap frame, reads/writes identity-mapped memory, sets/lists/clears software breakpoints, single-steps and continues with fixed `DEBUG stop=<reason> rip=0x<hex>` and `dbg> ` markers. | A boot smoke round enters the monitor via `dbg`, asserts the stop markers for entry, breakpoint and single-step, a memory write/read round-trip, breakpoint list/clear and the return to the shell; the panic and guard checks are unchanged. | Implemented |
| FR-13 | The build entry point supports an opt-in persistent FAT32 root disk for interactive Bochs runs (`--run-gui --persist`): the first launch creates `<out_dir>/atalanta-persist-root.img` from the deterministic root template, later launches reuse it untouched, it survives Bochs exit, and `run.bat` enables it. | `python tools/build_os.py` reports `[PASS] persist_disk`: non-persistent launches still remove both per-launch copies; the first persistent launch creates the disk from the root template and cleanup keeps it; a second launch reuses it without overwriting; an existing wrong-size disk is rejected untouched (`[error]`, exit 2); `--persist` without `--run-gui` exits 2 with `[error] --persist requires --run-gui`. | Implemented |
| FR-14 | The shell's `>>` redirection appends a command's captured stdout to the end of an existing single-cluster 8.3 file on the FAT32 volume, preserving the previous bytes and updating the directory-entry size; a missing name, a multi-cluster target, a non-regular entry or an append that would exceed one cluster is rejected with a stable `append: ...` message and the target is left unchanged. | A boot smoke round appends to a `>`-created file and to the pre-seeded `/HELLO.TXT` and reads back original+appended with `cat`; `echo x >> /MISSING.TXT` prints `append: no such file`; `echo x >> /BIG.TXT` prints `append: file too large` and `cat /BIG.TXT` returns its fixture marker (`fat32_append` check). | Implemented |
| FR-15 | The shell's `rm` command deletes an existing single-cluster or multi-cluster 8.3 regular file on the FAT32 volume — freeing its whole cluster chain in both FAT copies and tagging its directory entry as free — printing `rm ok`; a missing name prints `rm: no such file`, a directory or otherwise non-regular entry prints `rm: not a file`, and `rm` with no path prints `rm: missing path`. | A boot smoke round deletes a `>`-created single-cluster file and the pre-seeded two-cluster `/BIG.TXT` and reads back `cat: file not found` for each; `rm /MISSING.TXT` prints `rm: no such file`; a follow-up `echo ... > /REUSED.TXT` prints `write ok` and `cat` reads it back (`fat32_delete` check). | Implemented |
| FR-16 | The shell's `>` and `>>` redirections create, overwrite and append a regular 8.3 file up to four clusters (16384 bytes), not just a single cluster: `>` allocates, links, writes and zero-pads a multi-cluster chain (shrinking or growing an existing chain in place) and `>>` extends a chain by the appended bytes, each updating the directory-entry size; a write or append that would exceed 16384 bytes is rejected with a stable message and the target is left unchanged. | A boot smoke round uses the `emit <n>` command to create a two-cluster file (`emit 5000 > /MULTI.TXT` prints `write ok`, `cat /MULTI.TXT` reads back the pattern), shrink the two-cluster `/BIG.TXT` to one cluster (`echo tiny > /BIG.TXT` prints `write ok`), grow it to four clusters (`emit 16000 > /BIG.TXT` prints `write ok`, `cat /BIG.TXT` reads back the pattern), reject an oversized append (`emit 500 >> /BIG.TXT` prints `append: file too large` and `cat /BIG.TXT` is unchanged) and append across a cluster boundary (`emit 3200 >> /MULTI.TXT` prints `append ok`, `cat /MULTI.TXT` reads back the grown pattern) (`fat32_multicluster` check). | Implemented |
| FR-17 | The shell provides a FAT32 directory tree under `/`: `mkdir <path>` creates a directory (with `.`/`..` entries and attribute `0x10`), `cd <path>`/`cd ..`/`cd /` change a kernel-global current directory, `rmdir <path>` removes an empty directory, and `ls`/`cat`/`rm`/`>`/`>>` operate on nested absolute and relative paths; `rm` on a directory prints `rm: not a file` and `rmdir` on a non-empty directory prints `rmdir: not empty`, with stable messages and unchanged root-level single-component behavior. | A boot smoke round creates a directory at runtime (`mkdir /SUB` prints `mkdir ok`), writes into it (`echo hi > /SUB/INSIDE.TXT` prints `write ok`), lists it (`ls /SUB` lists `INSIDE.TXT`), reads it (`cat /SUB/INSIDE.TXT` prints `hi`), enters it (`cd /SUB`) and reads by relative name (`cat INSIDE.TXT` prints `hi`), returns (`cd ..`), nests and removes a directory (`mkdir /SUB/NEST` prints `mkdir ok`, `rmdir /SUB/NEST` prints `rmdir ok`), rejects a non-empty `rmdir` (`rmdir /SUB` prints `rmdir: not empty`) and a path through a missing directory (`cat /NOPE/X` prints `cat: file not found`) (`fat32_subdir` check). | Implemented |
| FR-18 | The shell supports FAT32 long file names (VFAT LFN) stored as UTF-8 in the kernel and UTF-16LE on disk, with a generated 8.3 short alias and checksum: `ls`/`cat`/`rm`/`rmdir`/`>`/`>>` read and write long names case-sensitively, and a name that fits 8.3 keeps the existing single short-entry behavior. | A boot smoke round seeds a long-named fixture in the root image, lists it (`ls /` shows the long name), reads it by its long name and by its 8.3 alias (`cat /LongFileName.TXT` and `cat /LONGFI~1.TXT` both return `This is a long file name.`), creates a long-named file at runtime (`echo lfn-write > /MyLongFile.TXT` prints `write ok`), reads it back by its long name and by its generated alias (`cat /MyLongFile.TXT` and `cat /MYLONG~1.TXT` both return `lfn-write`), and removes both files with `rm` (`rm ok`, then `cat: file not found`), with stable messages and unchanged 8.3 behavior (`fat32_lfn_read`/`fat32_lfn_write`/`fat32_lfn_delete` checks). | Implemented |
| FR-19 | The shell composes two commands through a single-stage `|` operator that feeds one command's captured stdout to a second command's stdin, with `cat` (no path) as the sole stdin consumer; chained `|` and `|` mixed with `>`/`>>` are rejected rather than interpreted. | A boot smoke round runs `echo hello | cat` (prints `hello`), `emit 5000 | cat` (prints the `emit` output) and `ls / | cat` (prints the root listing); a bare `cat` with no path and no pipe prints `cat: missing path`; `a | b > c` and `a | b | c` each print `pipeline: unsupported`; an empty left or right side prints `pipeline: missing command` (`shell_pipeline` check). | Not started |

## 2. Non-functional requirements

| ID | Requirement | Acceptance | Status |
| --- | --- | --- | --- |
| NFR-01 | The build is deterministic: identical sources produce a byte-identical image. | Repeated builds on one host compare equal (sha256). | Implemented |
| NFR-02 | The kernel performs no network access, no host filesystem access and links nothing external. | Code review; no such API or dependency is used. | Implemented |
| NFR-03 | A clean build plus the boot smoke test complete within a bounded time on a normal desktop. | Measured locally; recorded in [`development-status.md`](development-status.md). | Implemented |
| NFR-04 | The same sources build the same image on Windows, Linux and macOS. | The CI matrix builds and compares the image on all three hosts. | Deferred |

## 3. Users

| Role | Focus |
| --- | --- |
| Kernel contributor | A documented boot chain, a testable contract and gates that fail loudly. |
| Host-toolchain integrator | A build that needs nothing beyond Matum, Tatum and the Python 3 standard library. |
| Emulator tester | A boot image and a boot smoke test with a known expected state. |

## 4. Rules

1. Requirement IDs are never reused. Removing a requirement marks it `Deferred` and keeps the row.
2. A new requirement is added here and to [`traceability.md`](traceability.md) in the same batch.
3. Acceptance must be decidable by a command or a document check, not by opinion.
4. Changing an `Implemented` requirement's meaning is L2 and needs an `Accepted` ADR.
