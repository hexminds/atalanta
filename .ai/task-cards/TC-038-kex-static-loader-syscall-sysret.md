---
card_id: TC-038
title: KEX v2 static loader, crt0 runtime stub and the syscall/sysret fast path
level: L2
status: Confirmed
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
- Requirement: FR-31 in `docs/requirements.md` (`Not started`; added at implementation).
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

- [ ] ADR-0036 `Accepted` and this card `Confirmed`
- [ ] Red phase observed and recorded
- [ ] Green phase observed and recorded; `kex_load` passes; prior checks unchanged
- [ ] KEX v2 format document promoted to `Accepted`
- [ ] Floppy golden image regenerated and `--check-golden` passes (INV-08)
- [ ] Verification row from AGENTS.md §2.2 applied; document gates green
- [ ] No new compiler warnings

## Documents to Sync

- [ ] `docs/kex-executable-format.md` (`Accepted`), `docs/requirements.md` (FR-31) + `docs/traceability.md`
- [ ] `docs/high-level-design.md` (new §33), `docs/testing.md`, `docs/getting-started.md`, `docs/glossary.md`, `docs/plan/roadmap.md`
- [ ] `docs/adr/0036-*.md` (`Accepted`), `docs/adr/README.md`
- [ ] `docs/development-status.md`, `docs/development-log.md`
- [ ] Generated artifacts regenerated (`.ai` indexes, `docs/context-map.md`)

## Actual Changes / Deviations (fill in when done)

In progress. The owner approved the 72-byte header and dedicated ABI flag. KEX-FORMAT specifies bit 5, CRC-32/IEEE and the static entry ABI. The kernel now validates and maps static load views, owns and tears down mapped frames, and constructs the initial stack. The synthetic `kex_validation` test failed before implementation (35 passed, 1 failed) and passed afterward (36 passed, 0 failed). The floppy hash was regenerated.

The genuine Tatum KEX output, Matum crt0 execution, spawn integration and syscall/sysret fast path remain pending. The installed Tatum linker has no KEX target. The existing hello remains in place. No acceptance boxes are marked complete.
