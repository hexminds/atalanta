---
card_id: TC-041
title: E1 split console, heap and ATA kernels units out of the monolith and remove legacy directories
level: L1
status: Done
owner: funnyddq
created: 2026-12-25
related_adr: []
related_inv: [INV-01, INV-02, INV-05, INV-08]
---

# TC-041 E1 split console, heap and ATA kernel units out of the monolith and remove legacy directories

## Goal

Begin the E1 engineering-health slot by proving a multi-object kernel build with the Matum C frontend and Tatum linker: move the COM1/VGA console driver, the kernel heap allocator and the ATA PIO block driver into separate Matum translation units (`kernel/console.mtm`, `kernel/heap.mtm`, `kernel/ata.mtm`), compile each unit separately, link all kernel objects together with the ISR and embedded hello-KEX objects, keep all runtime behavior and console/panic text identical, and remove the empty legacy `src/` and `include/` directories to close RISK-03.

## Basis

- Specification clause: [`docs/charter.md`](../../docs/charter.md) §5 invariants INV-01, INV-02, INV-05 and INV-08; [`docs/high-level-design.md`](../../docs/high-level-design.md) §6 module boundaries and §7 host build.
- Design section: [`docs/high-level-design.md`](../../docs/high-level-design.md) §4–§6 (console driver, ATA block driver, heap allocator duties).
- ADR: none required at L1 (internal restructuring that keeps all contracts); related accepted ADRs: ADR-0002, ADR-0006, ADR-0009, ADR-0033.
- Upstream plan item: [`docs/plan/roadmap.md`](../../docs/plan/roadmap.md) §26 E1 (engineering-health slot between P24 and P25); RISK-03 in [`docs/plan/risks.md`](../../docs/plan/risks.md).

## Change Level and Rationale

**L1**: the change moves existing code verbatim into separate kernel translation units and updates the host build script to compile and link them. No runtime behavior, shell command, message, panic code, boot/handoff contract, syscall ABI, generated-artifact format or verification matrix changes. The built kernel image bytes change because the objects are linked in a new layout, so the floppy Golden hash is regenerated (INV-08); no user-visible contract changes, so no ADR is required and the task card is the authorization boundary.

## Design Proposal (mandatory before coding)

1. **Change points and files**:
   - `kernel/console.mtm` (new): owns the COM1 serial routines (`serial_init`, `serial_putc`, `serial_has_rx`, `serial_getc`), the VGA text routines (`vga_set_cursor`, `vga_clear`, `vga_scroll`, `vga_putc`) and the `g_vga_row`/`g_vga_col` cursor globals moved verbatim from `kernel/kernel.mtm`; declares `extern function inb(...)`/`outb(...)` for the ISR port I/O helpers; exports the six entry points called from the core (`serial_init`, `serial_putc`, `serial_has_rx`, `serial_getc`, `vga_clear`, `vga_putc`).
   - `kernel/heap.mtm` (new): owns the boundary-tag first-fit heap allocator (`heap_init`, `kmalloc`, `kfree`, `heap_self_test` and the internal `heap_*` helpers) plus the `g_heap_base`/`g_heap_end`/`g_heap_cap`/`g_heap_free_head` globals moved verbatim; declares `extern function` for `pmm_alloc_page`, `pmm_free_page`, `vmm_map_page`, `guard` and `kputs`; exports the four entry points `heap_init`, `kmalloc`, `kfree`, `heap_self_test`.
   - `kernel/ata.mtm` (new): owns the polling LBA28 primary-master ATA PIO driver (`ata_wait_not_busy`, `ata_read_sector`, `ata_write_sector`) moved verbatim; declares `extern function` for `inb`/`inw`/`outb`/`outw` and `panic_storage`; exports `ata_read_sector` and `ata_write_sector`.
   - `kernel/kernel.mtm`: removes the moved function bodies and the moved globals; adds matching `extern function` declarations for the exported module entry points; marks the core functions called from the extracted units as exported (`export unsafe function kputs`, `pmm_alloc_page`, `pmm_free_page`, `vmm_map_page`, `guard`, `panic_storage`); keeps `g_ata_buf`, `kputc`/capture state and all other code untouched.
   - `tools/build_os.py`: compiles each kernel unit separately (`kernel.mtm`, `console.mtm`, `heap.mtm`, `ata.mtm`) with `matumc --target=x64-freestanding --entry kernel_main` into unique scratch outputs inside `MATUMC_DIR`, copies the four objects back into the temp workspace, and links `kernel.obj console.obj heap.obj ata.obj isr.obj hello_kex.obj` in that fixed order with `tatum-link --image-base 0x100000 -e kernel_main`; keeps cleanup of all scratch files and the same build log/driver contract.
   - `tools/golden-images.sha256`: regenerated floppy (and root if its measured hash changes) from the measured `--build-only` output, never hand-derived.
   - Empty legacy directories `src/` and `include/atalanta/` removed after verifying `git ls-files src include` is empty (RISK-03 closure); no tracked files are deleted.
   - Documents: [`docs/high-level-design.md`](../../docs/high-level-design.md) §6/§7 (kernel built as four Matum objects linked with ISR + embedded KEX; module ownership unchanged), [`docs/plan/roadmap.md`](../../docs/plan/roadmap.md) §26 (E1 complete), [`docs/plan/risks.md`](../../docs/plan/risks.md) (RISK-03 closed), `docs/development-status.md`, `docs/development-log.md`, `.ai/sessions/SESSION-20261225-08.md`, `.ai/handoff-practices.md`, and generated indexes via their generators.
2. **Approach**:
   - The Matum C frontend compiles one `.mtm` input per invocation and supports cross-object function linkage through `export` (emits `PUBLIC`) plus `extern function` declarations (emits `EXTERN`), as verified by a probe: two separately compiled objects linked with `tatum-link` resolve an exported helper; `extern let` is rejected by the parser, so the split uses **function exports only** and each unit keeps its own file-local globals.
   - Console, heap and ATA are the three units whose state is already private to their module (`g_vga_*` used only by VGA; `g_heap_*` used only by heap; ATA functions use no module globals), so they can move with zero accessor changes. Their only cross-module calls are the exported functions listed above; all are added with matching signatures in the consumer's `extern function` declarations.
   - `kputc`/`kputs` stay in the core because `kputc` reads the shell capture state; `g_ata_buf` stays in the core because it is the shared FAT32/VFS sector buffer passed to ATA, not ATA-driver state.
   - Build: factor a small helper in `tools/build_os.py` (`compile_kernel_unit(name, source)`) that stages `atalanta_<name>.asm`/`.obj` under `MATUMC_DIR`, runs `MATUMC` with the same freestanding flags per unit, copies the object into `tmp/<name>.obj`, removes the scratch files, and fails fast with the unit name on a non-zero exit or missing object.
3. **Compatibility and impact**:
   - All shell commands, messages (`start: ...`, `Heap self-test: OK`, panic codes `0x80`/`0x81`/`0x90`/`0x90` guard text, `PANIC code=... desc=...`), boot chain handoff (INV-07), page tables, KEX ABI, syscall paths and `int 0x80` gate are byte-for-byte semantically unchanged; console and heap/ATA call sequences are moved verbatim.
   - Build contract (`python tools/build_os.py`, its flags `--build-only`, `--check-golden`, `--out`, `--run-gui`, `--persist`, and its `N passed, M failed` summary) is unchanged; only internal compilation objects and link inputs change.
   - `atalanta-floppy.img` bytes change because kernel code layout changes, so its Golden hash in `tools/golden-images.sha256` is regenerated; `atalanta-root.img` contains only the deterministic FAT32 fixtures and is expected unchanged, but its hash is re-measured and updated only if measured different.
   - Existing boot smoke checks (`kex_disk_exec` and all 38 prior checks, 40 with `golden_image`) and the six CTest document gates are the regression tests; no test or acceptance assertion is weakened.
   - The move changes no generated artifact format; the `.ai` indexes and `docs/context-map.md` are regenerated through `tools/gen_ai_index.py` and `tools/gen_context_map.py`.
4. **Rejected alternatives and why**:
   - **Keep the single `kernel/kernel.mtm` and only delete the empty legacy directories**: passes the cleanup half but leaves the 6,107-line single translation unit and does not evaluate or establish the Matum multi-object build the slot is for.
   - **Split all modules (shell, FAT32/VFS, PMM/VMM, scheduler, KEX loader) in one batch**: the Matum C frontend rejects `extern let`, so every shared global (`g_fat32_*`, `g_cmd*`, `g_proc_*`, `g_thread_*`, `g_pmm_*`, capture buffers) would need accessor functions or parameter threading in the same change. That is a high-risk rewrite of most of the kernel and not appropriate for an L1 health slot before P25; the three zero-state modules prove the pipeline and can be followed by further extractions under separate cards.
   - **Use Matum `module`/`import` merge in the C frontend**: it merges imports into one compilation unit, so it neither reduces the single-object build nor establishes separate object compilation; the bootstrap `matumc` frontend used by the build does not support `module`/`import` at all.
   - **Split at assembly level with `%include`/multiple `.ttm` assembled by Tatum**: moves code out of the Matum language and bypasses the Matum compiler boundary in the design, so it does not evaluate the intended toolchain path.
   - **Hard-code new hashes or skip Golden verification because behavior is unchanged**: violates INV-02/INV-08; both images must be measured and checked through `--check-golden`.
5. **Verification method**:
   - Baseline before edits: `python tools/build_os.py --check-golden` must report `40 passed, 0 failed` (current snapshot, floppy `d6b6d2a8...`, root `3bc53712...`).
   - After the split: build with `python tools/build_os.py --build-only`, read the measured `[image] atalanta-floppy.img sha256=...` and `atalanta-root.img sha256=...` lines, update `tools/golden-images.sha256` with the measured values, then run `python tools/build_os.py --check-golden` expecting `40 passed, 0 failed` (all 37 boot checks including `kex_disk_exec`, plus `build_image`, `golden_image`, `persist_disk`); run `python tools/build_os.py --build-only --check-golden` expecting `3 passed, 0 failed`, twice to confirm deterministic hashes.
   - Run `python tools/build.py -c both --test` expecting 6 of 6 CTest gates passed in Debug and 6 of 6 in Release; run `git diff --check`; verify the legacy dirs are gone (`test ! -e src && test ! -e include/atalanta`).
   - Expected values for all console/boot assertions come from the unchanged specification (existing `tools/build_os.py` checks and ADR-0004/0006/0009/0033); no new expected output is invented.
   - Confirm the three modules are actually linked (not dead code absorbed into core): check that the objects exist in the temp build, `kernel.exe` size changes and the `tatum-link` command lists the four kernel objects plus `isr.obj` and `hello_kex.obj`, and a missing module symbol would fail the link step.

## Files Allowed to Change (whitelist)

- `kernel/kernel.mtm`, `kernel/console.mtm`, `kernel/heap.mtm`, `kernel/ata.mtm`
- `tools/build_os.py`, `tools/golden-images.sha256`
- `docs/high-level-design.md`, `docs/plan/roadmap.md`, `docs/plan/risks.md`, `docs/development-status.md`, `docs/development-log.md`
- `.ai/task-cards/TC-041-kernel-module-split-e1.md`, `.ai/sessions/SESSION-20261225-08.md`, `.ai/handoff-practices.md`, `.ai/bug-log.md`
- Generated `.ai/task-cards/INDEX.md`, `.ai/sessions/INDEX.md`, `docs/context-map.md` via their generators
- Local empty directories `src/` and `include/atalanta/` (removal only)

## Explicitly Forbidden

- Changing runtime behavior, shell command text, panic wording/codes, syscall ABI, boot/handoff contract or KEX format.
- Modifying `boot/mbr.ttm`, `boot/loader.ttm`, `kernel/isr.ttm`, or any test assertion/boot check logic.
- Hand-editing Golden hash values without measuring them, skipping `--check-golden`, or deleting/weakening tests.
- Adding non-stdlib Python dependencies or third-party kernel runtime code.
- Touching files outside the whitelist; leaving scratch files or stale empty legacy directories behind.

## Test Plan

- Tests added/modified: none (existing boot smoke checks and CTest gates are the regression suite); expected new Golden floppy hash recorded from the measured build.
- Red-phase / baseline command and expected state: `python tools/build_os.py --check-golden` baseline before the split (40 passed, 0 failed); after implementing the split with the old manifest, expect `golden_image` to fail on the floppy hash until the measured hash is written, demonstrating the Golden gate is active (record red count and diff detail).
- Failure paths covered: missing exported symbol fails `tatum-link` (link error); missing module object or `matumc` compile error fails the build step and reports the unit name; wrong Golden hash fails `golden_image`; legacy dir removal verified by absence check.

## Acceptance

- [x] Baseline 40/0 recorded and red Golden failure observed on the new measured floppy hash before manifest update
- [x] Green phase recorded (`--check-golden` 40/0, `--build-only --check-golden` 3/0 repeated, CTest 6/6 Debug and Release)
- [x] Verification row from AGENTS.md §2.2 applied (kernel code move + boot smoke + generated artifact check)
- [x] All four kernel objects linked (build command/log evidence) and no runtime output changed
- [x] `src/` and `include/atalanta/` removed and RISK-03 closed in docs
- [x] Generated indexes regenerated and checked; controlled documents bumped once
- [x] Commit message carries type prefix and anchor (TC-041 / E1 / INV-08)
- [x] No new compiler warnings

## Documents to Sync

- [x] `docs/high-level-design.md` §6/§7 (multi-object kernel build and module boundaries)
- [x] `docs/plan/roadmap.md` §26 (E1 complete) and `docs/plan/risks.md` (RISK-03 closed)
- [x] `docs/development-status.md` and `docs/development-log.md`
- [x] `.ai/sessions/SESSION-20261225-08.md`, `.ai/handoff-practices.md`, generated indexes

## Actual Changes / Deviations (fill in when done)

Owner confirmed TC-041 on 2026-12-25. Implemented in the same batch: `kernel/console.mtm` (COM1/VGA, exports six entry points; owns `g_vga_row`/`g_vga_col`), `kernel/heap.mtm` (heap allocator, exports `heap_init`/`kmalloc`/`kfree`/`heap_self_test`; owns `g_heap_*`), `kernel/ata.mtm` (ATA PIO, exports `ata_read_sector`/`ata_write_sector`); `kernel/kernel.mtm` (5,655 lines) exports `kputs`/`pmm_alloc_page`/`pmm_free_page`/`vmm_map_page`/`guard`/`panic_storage` and declares the module entry points `extern function`; `tools/build_os.py` builds four objects with unique scratch names in `MATUMC_DIR` and links `kernel.obj console.obj heap.obj ata.obj isr.obj hello_kex.obj`; floppy Golden regenerated to `54e15d30d1ea933d1265f62e431cb1f1ed347280f1b640e7bfb878b2254af4b5` (root unchanged `3bc53712…`); empty `src/` and `include/atalanta/` removed and RISK-03 closed.

Deviations: none from the proposal. Feasibility note recorded for future extractions: the Matum C frontend accepts `export unsafe function` + `extern function` across objects but rejects `extern let`, so each unit keeps file-local globals; only the three zero-shared-state modules were extracted, leaving the core as a single unit (documented in the status open items). Evidence: baseline `--check-golden` 40/0; with old manifest post-split full run `39 passed, 1 failed` (`golden_image` floppy mismatch) and `--build-only --check-golden` `2 passed, 1 failed`; after updating the measured hash `--check-golden` `40 passed, 0 failed` and `--build-only --check-golden` `3 passed, 0 failed` twice with identical hashes; `build.py -c both --test` 6/6 in Debug and Release.
