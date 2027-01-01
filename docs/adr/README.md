---
title: ADR Rules and Index
doc_id: ADR-INDEX
version: 0.68
status: Accepted
owner: funnyddq
last_reviewed: 2027-01-01
category: adr
source_of_truth: false
---

# Architecture Decision Records

## 1. When an ADR is required

An ADR is required for every L2 and L3 change ([`../process/change-control.md`](../process/change-control.md) §1). Typical L2 triggers: user-visible behavior, public API or boot contract, new artifact contracts, new runtime dependencies, verification-matrix changes.

## 2. States

| State | Meaning |
| --- | --- |
| `Proposed` | Drafted, not binding; implementation may start only after `Accepted` |
| `Accepted` | Binding. Changing the decision requires a new ADR that supersedes it |
| `Superseded` | Replaced by another ADR; the replacement is named at the top |
| `Deprecated` | No longer applicable, kept for history |
| `Rejected` | Considered and declined; the reason stays on record |

Only `Accepted` ADRs bind. The status in the file's frontmatter is authoritative; this index is the lookup entry.

## 3. Format

- File: `NNNN-kebab-slug.md`, four-digit number, never reused.
- Frontmatter: `title`, `adr_id` (`ADR-NNNN`), `version`, `status`, `owner`, `last_reviewed`, `deciders`, `date`, `source_of_truth`.
- Body: Context, Decision, Consequences (including negative ones), Alternatives considered, and review triggers when the decision is time-limited.
- Numbers are contiguous from 0001; gaps fail `tests/check_docs.py`.

## 4. Index

| ADR | Title | Status |
| --- | --- | --- |
| [ADR-0001](0001-document-driven-development.md) | Adopt document-driven development with ADRs, task cards and gates | Accepted |
| [ADR-0002](0002-first-kernel-boot-contract.md) | First kernel boot contract (x86-64 long mode, Bochs) | Accepted |
| [ADR-0003](0003-host-build-scope-windows-first.md) | Host build scope: Windows-first with Linux/macOS deferred | Accepted |
| [ADR-0004](0004-boot-panic-protocol.md) | Boot-time panic report protocol | Accepted |
| [ADR-0005](0005-documentation-site-vitepress.md) | Documentation site with VitePress (optional derived view) | Accepted |
| [ADR-0006](0006-floppy-boot-fat32-root.md) | Floppy boot with a full-disk FAT32 root mounted at / | Accepted |
| [ADR-0007](0007-golden-image-comparison.md) | Golden image comparison for build determinism | Accepted |
| [ADR-0008](0008-writable-fat32-shell-redirect.md) | Shell output redirection to a file with minimal FAT32 write support | Accepted |
| [ADR-0009](0009-kernel-runtime-guards.md) | Kernel runtime guards as sanitizer equivalents | Accepted |
| [ADR-0010](0010-fat32-overwrite.md) | In-place overwrite of a single-cluster FAT32 file through shell redirection | Accepted |
| [ADR-0011](0011-interactive-debugger.md) | Interactive debugger monitor over COM1 | Accepted |
| [ADR-0012](0012-persistent-root-disk.md) | Persistent FAT32 root disk for interactive runs | Accepted |
| [ADR-0013](0013-fat32-append.md) | Append to a single-cluster FAT32 file through shell redirection | Accepted |
| [ADR-0014](0014-fat32-delete.md) | Delete a FAT32 file through the shell rm command | Accepted |
| [ADR-0015](0015-writable-multicluster-fat32.md) | Writable multi-cluster 8.3 files through the shell > and >> redirection | Accepted |
| [ADR-0016](0016-fat32-subdirectories.md) | FAT32 subdirectories through the shell mkdir, cd and rmdir commands | Accepted |
| [ADR-0017](0017-fat32-long-file-names.md) | FAT32 long file names (VFAT LFN) with UTF-8 names and short-name aliases | Accepted |
| [ADR-0018](0018-shell-pipeline.md) | Shell `|` pipeline (single-stage stdout-to-stdin) | Accepted |
| [ADR-0019](0019-shell-chained-pipeline.md) | Shell chained `|` pipeline with `>`/`>>` composition | Accepted |
| [ADR-0020](0020-shell-stdin-consumers.md) | Shell stdin consumers: `wc`, `head` and `tail` | Accepted |
| [ADR-0021](0021-shell-pipeline-completion.md) | Shell pipeline completion: non-final `>`/`>>` redirection and a streaming stdin abstraction | Accepted |
| [ADR-0022](0022-shell-variables-hermes-prompt.md) | Shell variables, environment variables, pwd/exit, and the Hermes PowerShell-style prompt | Accepted |
| [ADR-0023](0023-prompt-root-user.md) | Prompt shows the interactive user, not the shell name (root />) | Accepted |
| [ADR-0024](0024-prompt-root-at-hermes-default-cwd.md) | Prompt shows root@hermes with a # terminator and a /home/root default working directory | Accepted |
| [ADR-0025](0025-shell-assignment-quoted-strings.md) | Shell variable assignment requires double-quoted strings (numeric literals unquoted) | Accepted |
| [ADR-0026](0026-kernel-multitasking-round-robin.md) | Kernel multitasking — preemptive round-robin among a fixed set of kernel tasks | Accepted |
| [ADR-0027](0027-shell-tab-completion.md) | Shell Tab completion of directory and file names | Accepted |
| [ADR-0028](0028-shell-assignment-variable-reference.md) | Shell variable assignment accepts a variable reference | Accepted |
| [ADR-0029](0029-shell-command-name-completion.md) | Shell command-name Tab completion | Accepted |
| [ADR-0030](0030-shell-variable-name-completion.md) | Shell variable-name Tab completion | Accepted |
| [ADR-0031](0031-cross-host-byte-identity-masm-tatum-win64.md) | Cross-host byte-identity: unify on the MASM backend and Tatum win64 | Rejected |
| [ADR-0032](0032-strong-typed-objects-capability-driven-execution.md) | Strong-typed executable objects and capability-driven execution (North Star) | Proposed |
| [ADR-0033](0033-kernel-heap-allocator.md) | Kernel heap allocator (kmalloc/kfree) | Accepted |
| [ADR-0034](0034-user-mode-ring3-privilege-infrastructure.md) | User mode (ring 3) — privilege-level infrastructure: TSS, user GDT segments and a syscall entry | Accepted |
| [ADR-0035](0035-ring3-batch-b-per-process-address-spaces.md) | Ring 3 — per-process address spaces: per-task page tables, CR3 switching and TSS.RSP0 update | Accepted |
| [ADR-0036](0036-ring3-batch-c-process-thread-kex-loader.md) | Ring 3 Batch C — Windows-style process/thread model, KEX static loader and the syscall/sysret fast path | Accepted |
| [ADR-0037](0037-user-pointer-validation.md) | User pointer validation for putstr | Accepted |
| [ADR-0038](0038-disk-kex-loading-and-hermes-exec.md) | Disk KEX loading, argc/argv stack setup and Hermes start | Accepted |
| [ADR-0039](0039-blocking-scheduler-exit-status-and-handle-io-syscalls.md) | Blocking scheduler, exit status and handle I/O syscalls | Accepted |
| [ADR-0040](0040-vbe-framebuffer-console-and-hermes-tui.md) | VBE 1024x768x32 linear framebuffer console and full-screen Hermes TUI | Accepted |
| [ADR-0041](0041-capability-rights-and-default-deny-handle-inheritance.md) | Capability rights masks, default-deny handle inheritance and KEX capability manifest enforcement | Accepted |
| [ADR-0042](0042-object-metadata-trust-anchor-and-zero-guess-loader.md) | Object metadata layer, kernel trust anchor and zero-guess dual-runtime loader | Accepted |
| [ADR-0043](0043-userland-utility-migration-and-piped-stdin.md) | Userland utility migration (wc, head, tail) and ring-3 piped stdin read | Accepted |
| [ADR-0044](0044-capability-scoped-ipc-channels.md) | Capability-scoped unidirectional IPC channels | Accepted |
| [ADR-0045](0045-capability-scoped-writable-file-handles.md) | Capability-scoped writable file handles | Accepted |
| [ADR-0046](0046-macos-arm64-host-target-scope.md) | macOS arm64 (Apple Silicon) host target scope | Accepted |
| [ADR-0047](0047-tech-selection-four-elements-gate.md) | Technology-selection four-elements gate for newly accepted ADRs | Accepted |
| [ADR-0048](0048-tracking-directory-boundary.md) | Adopt the tracking/ directory boundary for uncontrolled project records | Accepted |
| [ADR-XXXX](0000-template.md) | Template (not a decision) | Proposed |

New rows are appended to this table in the same batch that adds the ADR file.
