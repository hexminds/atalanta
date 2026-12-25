---
card_id: TC-038
title: KEX v2 static loader, crt0 runtime stub and the syscall/sysret fast path
level: L2
status: Done
owner: funnyddq
created: 2026-12-24
related_adr: [ADR-0036]
related_inv: [INV-05, INV-07, INV-08]
---

# TC-038 KEX v2 static loader, crt0 ABI and the syscall/sysret fast path

## Goal

Replace the hand-assembled ring-3 machine-code blob with a KEX v2 static loader per ADR-0036 §2.2: parse a `KEX_TYPE_EXEC`/`KEX_FLAG_STATIC` image (validate `magic`/`major_ver`/`arch`/`header_crc32` and the segment + directory bounds), load `KEX_SEG_LOAD` segments (`file_size <= mem_size`, tail zero-filled) and the `KEX_SEG_STACK` hint under W^X/NX, and enter the crt0 stub at `entry_vaddr`. Land the crt0 + kernel/user ABI contract (initial user stack layout and the syscall register convention) per §2.6, and replace the `int 0x80` gate with the `syscall`/`sysret` fast path per §2.7 (`IA32_LSTAR`/`IA32_STAR`/`IA32_SFMASK`, `EFER.SCE`).

## Basis

- Decision: `docs/adr/0036-ring3-batch-c-process-thread-kex-loader.md` (`Accepted`).
- Format: `docs/kex-executable-format.md` (`KEX-FORMAT`, `Accepted`; owner approved the 72-byte header and ABI flag).
- Requirement: FR-32 in `docs/requirements.md` (static KEX loading and syscall fast path); FR-31 remains the process/thread model.
- Invariants: INV-05 (Matum/Tatum only), INV-07 (boot handoff unchanged), INV-08 (kernel image grows → regenerate the floppy golden hash).

## Change Level and Rationale

L2. A new artifact contract (KEX v2 load), a new public kernel/user ABI (crt0 initial stack + syscall register convention) and a change to the syscall entry path. ADR-0036 records the design.

## Design Proposal (mandatory before coding)

1. **Change points and files**: `kernel/kernel.mtm` (add the KEX header/segment/directory parser and the static load path, the crt0 initial-stack writer, and the `syscall`/`sysret` entry — configure the MSRs, save/restore user GPRs without an `iretq` frame — reusing the existing `syscall_dispatch` surface); `kernel/isr.ttm` (syscall entry/exit stubs); `boot/loader.ttm` (enable `EFER.SCE`); `tools/build_os.py` (add the `kex_load` boot-smoke step); `tools/golden-images.sha256` + golden images (regenerated, floppy only); `docs/*` sync.
2. **Approach**: First implement and test load-view validation using a synthetic header and segment table strictly for validation tests. Keep the existing demo until a genuine Tatum-produced KEX and Matum static PIC program are available. Then per ADR-0036 §2.2/§2.6/§2.7 — load view only, no relocation (pure RIP-relative PIC, `preferred_base`), unknown directory entries skipped unless `KEX_DIR_FLAG_REQUIRED`, code `U/S + R` and data/stack `U/S + R/W + NX`, crt0 reads `argc`/`argv`/`envp`/auxv then calls `main` and `exit`.
3. **Compatibility and impact**: the ring-3 `hello` program becomes a KEX image instead of a compiled-in blob; the observable `hello from ring 3` output is unchanged; `int 0x80` is superseded by `syscall`/`sysret` (whether to keep `int 0x80` during the transition is decided at implementation per ADR-0036 §2.7); the kernel image and floppy golden hash change (INV-08), the root image hash is unchanged.
4. **Rejected alternatives and why**: keeping `int 0x80` only (slower, and the fast path is part of the recorded Batch C scope); PE64 as the user format (no directory-table slot for ADR-0032 metadata); ELF via GCC/Clang + LLD (external toolchain and the SysV ABI in a Matum/Tatum-only project) — ADR-0036 §4.
5. **Verification method**: red phase — add the `kex_load` step and confirm it fails before the loader exists; green phase — a KEX-built `hello` image prints `hello from ring 3` through the `syscall` fast path and exits, `ps` shows it gone, and the existing `ring3_hello`/`kernel_multitask`/`per_task_pagetable` checks pass unchanged.

## Files Allowed to Change (whitelist)

The sibling toolchains now support static KEX. For the remaining integration, `tools/build_os.py` will compile the Matum hello source and embed the resulting KEX in a temporary Tatum object linked with the kernel. `cmd_spawn` will load this image and seed its initial RSP on a kernel-owned context frame. KEX owns its user stack frames through the process page list. The GDT will place kernel data after kernel code and user data/code in SYSRET order, moving the TSS selector. The syscall entry will switch to the current thread's kernel stack, build the existing dispatcher frame and use SYSRET for a returning user call, with IRET for a switch to a saved scheduler frame. The old interrupt gate remains available during transition. The new boot check will require the toolchain-built hello to print and exit, with the process gone afterward.

The validation self-test uses a synthetic header with a CRC independently derived by Python's standard library. It does not replace the required toolchain-built hello acceptance case. The loader will track owned frames per process, limit the total to 256 pages, map only the private first 1 GiB of PML4[1], and reserve the top of that range for the stack. Validate all ranges before allocation and unwind frames and page tables on failure. The initial stack contains argc, null-terminated argv and envp, then auxiliary type/value pairs and a terminating zero pair, aligned to 16 bytes. The static subset supplies base, entry and page size, with no TLS template or random seed available.

- `kernel/kernel.mtm`, `kernel/isr.ttm`, `boot/loader.ttm`
- `tools/build_os.py`, `tools/golden-images.sha256` + regenerated golden images
- `docs/kex-executable-format.md` (promote to `Accepted`), `docs/requirements.md`, `docs/traceability.md`, `docs/high-level-design.md`, `docs/testing.md`, `docs/getting-started.md`, `docs/glossary.md`, `docs/plan/roadmap.md`, `docs/adr/0036-*.md`, `docs/adr/README.md`, `docs/development-status.md`, `docs/development-log.md`
- `.ai/task-cards/TC-038-*.md`, `.ai/task-cards/INDEX.md`, `.ai/sessions/SESSION-*.md`, `.ai/sessions/INDEX.md`, `docs/context-map.md` (regenerated)

## Explicitly Forbidden

- Any third-party dependency (INV-05); changing the boot handoff (INV-07); hand-editing generated artifacts (INV-02)
- Dynamic linking/shared libraries, TLS segments, `SIGNATURE`/`CAPABILITY` directories, ASLR/PIE, a per-process handle table, a `BLOCKED` state (ADR-0036 §2.8 non-goals)

## Test Plan

- Tests added/modified: `tools/build_os.py` — the `kex_validation` boot-smoke step for valid and malformed synthetic headers, followed by `kex_load` for the toolchain-built program; the existing `ring3_hello`/`kernel_multitask`/`per_task_pagetable` checks stay unchanged.
- Red-phase command and expected failure: `python tools/build_os.py` — `kex_validation` fails before the validation implementation exists. The separate `kex_load` red phase remains pending.
- Failure paths: a malformed header (bad `magic`/`arch`/`header_crc32`), an out-of-bounds segment or directory table, a `W`-and-`X` segment, an unknown `KEX_DIR_FLAG_REQUIRED` entry and an oversized image are refused with stable messages.

## Acceptance

- [x] ADR-0036 `Accepted` and this card `Confirmed`
- [x] Red phase observed and recorded
- [x] Green phase observed and recorded; `kex_load` passes; prior checks unchanged
- [x] KEX v2 format document promoted to `Accepted`
- [x] Floppy golden image regenerated and `--check-golden` passes (INV-08)
- [x] Verification row from AGENTS.md §2.2 applied; document gates green
- [x] No new compiler warnings

## Documents to Sync

- [x] `docs/kex-executable-format.md` (`Accepted`), `docs/requirements.md` (FR-32) + `docs/traceability.md`
- [x] `docs/high-level-design.md` (new §33), `docs/testing.md`, `docs/getting-started.md`, `docs/glossary.md`, `docs/plan/roadmap.md`
- [x] `docs/adr/0036-*.md` (`Accepted`), `docs/adr/README.md`
- [x] `docs/development-status.md`, `docs/development-log.md`
- [x] Generated artifacts regenerated (`.ai` indexes, `docs/context-map.md`)

## Actual Changes / Deviations (fill in when done)

The linked Matum/Tatum hello replaced the machine-code blob. The kernel enters KEX crt0 and uses the syscall/sysret fast path, retaining the interrupt gate during transition. The build embeds the toolchain-produced KEX in a temporary object. The loader owns its mapped frames and initial stack.

The integration red run had 36 passed and 1 failed; the green run had 37 passed and 0 failed. The golden run had 38 passed and 0 failed. Debug and Release each passed 6 CTest cases. The linked image's RX/R/RW permissions, BSS zero-fill and stack mapping are checked by `kextest`.

The original card named FR-31 as unstarted, conflicting with the implemented process/thread requirement. Following the owner continuation and the recorded recommendation, FR-32 covers this increment as required by ADR-0036. FR-31 is unchanged.
