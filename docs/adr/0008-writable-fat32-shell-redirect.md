---
title: Shell output redirection to a file with minimal FAT32 write support
adr_id: ADR-0008
version: 0.2
status: Accepted
owner: funnyddq
last_reviewed: 2027-01-01
deciders: funnyddq
date: 2026-12-18
category: adr
source_of_truth: false
---

# ADR-0008 Shell output redirection to a file with minimal FAT32 write support

## 1. Context

ADR-0006 mounted a full-disk FAT32 volume read-only at `/` and explicitly deferred write/delete/LFN (`§4`, `§5`). The next shell capability requested is output redirection — `echo hi > /A` — which cannot exist without a minimal filesystem write path, so the two capabilities are introduced together in one batch.

The batch is bounded by a strict "minimal" scope: create a new file and write its contents. It does **not** cover overwriting an existing file, deleting, long filenames, subdirectories, appending (`>>`), or the `|` pipeline (the pipeline is a later, separate decision). Two constraints shape the design:

1. Determinism (INV-08): the two build images must stay byte-identical across builds. Runtime writes must therefore never mutate the build-time image template — the Bochs harness already boots from a per-launch copy (`boot_and_drive` copies the root disk before each boot), so a write is confined to that copy.
2. Minimal surface: the FAT32 driver remains a small, single-cluster writer. A single cluster is 8 sectors = 4096 bytes (fixed geometry from the in-repo formatter), so a file written this way is at most 4096 bytes.

## 2. Decision

1. **Block driver — add `ata_write_sector`.** Mirror the existing read path with the ATA `WRITE SECTORS` command (`0x30`): wait not-busy, program LBA28, wait DRQ, then write 256 words through `0x1F0`. Timeouts and errors reuse the stable ATA panic code (`0x80`). The new `outw` port primitive is added to `isr.ttm` alongside `outb`/`inb`/`inw`.

2. **FAT32 driver — minimal single-cluster create.** Three new helpers:
   - `fat32_alloc_cluster()` scans the FAT for the first free entry (value `0`) and returns it, or `0` when full;
   - `fat32_write_fat_entry(cluster, value)` read-modify-writes the entry in **both** FAT copies, preserving the top 4 bits;
   - `fat32_create_file(name11, content, size)` rejects an existing name (returns failure), allocates one cluster, marks it end-of-chain, zero-fills and writes the content across the cluster's sectors, locates a free directory entry (`0x00` or `0xE5`) in the root directory, and writes the 32-byte short entry (attr `0x20`, zero timestamps, cluster hi/lo, size). Writes go through the shared 512-byte sector buffer one read-modify-write at a time.

3. **Shell — `>` redirection via stdout capture.** The console's `kputc` gains a capture branch: when capture is on, bytes accumulate into a 4096-byte buffer instead of reaching the screen; otherwise behavior is unchanged. `shell_exec` splits on the first `>`, trims the command half, runs it under capture, then encodes the path half (leading `/` optional) and calls `fat32_create_file`. On success it prints `write ok`; on an existing name it prints `write: file exists`. The panic path clears capture so a fault still reports to the console.

4. **Tests.** The boot smoke test extends the FAT32 boot with `echo <text> > /WRITE.TXT`, `ls /` showing `WRITE.TXT`, `cat /WRITE.TXT` returning the text, and a second redirect to the same name returning `write: file exists`. A new `fat32_write` check asserts these markers; the existing read-only checks are unchanged and still run before the write steps.

## 3. Consequences

Positive:

- `echo <text> > /NAME` creates a real file on the FAT32 volume that `ls` and `cat` can observe in the same boot.
- The write path is the smallest possible (single cluster, create-only), so the read-only read path and its tests are untouched and stay the regression baseline.
- Determinism holds: writes are confined to the per-boot disk copy; the build-time images keep their fixed sha256.

Negative and accepted trade-offs:

- No overwrite, delete, LFN, subdirectory or multi-cluster files yet — a redirect to an existing name fails, and content is capped at 4096 bytes.
- `fat32_alloc_cluster` scans the FAT linearly and `fat32_create_file` walks the root directory linearly; both are fine at the current scale but are not optimized.
- The capture buffer (4096 bytes) grows the kernel's `.bss`, still far below the 1.44 MiB floppy ceiling.

Obligations created by this decision:

- Add `FR-10` to `requirements.md` and a matching row in `traceability.md`.
- Update `high-level-design.md` §1 (layers), §6 (module duties) and §9 (add an ADR-0008 section) to reflect write support and redirection.
- Add glossary terms (`output redirection`, `stdout capture`) and record the batch in `tracking/development-log.md` / `development-status.md`.
- Add the `outw` primitive to `isr.ttm` and keep the kernel within the floppy size ceiling.

## 4. Alternatives considered

| Alternative | Why it was rejected |
| --- | --- |
| Implement overwrite, delete and append in the same batch | Widens the acceptance surface and the risk of corrupting the volume; create-only is the smallest testable step. |
| Implement the `\|` pipeline instead of redirection first | The pipeline needs an in-memory producer/consumer buffer and no filesystem write; the requested redirection delivers a user-visible write path sooner and is a prerequisite for redirecting to a file. |
| Redirect by buffering inside each command rather than in `kputc` | Would require every command to opt in; capturing at the console boundary covers `echo` now and future commands for free. |
| A dedicated 4096-byte write buffer separate from the shared sector buffer | Unnecessary — each write is a single read-modify-write, so the shared 512-byte buffer suffices. |

## 5. Review triggers

Revisit when overwrite/delete, append (`>>`), long filenames, subdirectories, multi-cluster files, or the `|` pipeline are needed; or when the linear FAT/root-directory scans become a measured bottleneck.
