---
card_id: TC-043
title: VBE 1024x768x32 linear framebuffer console and full-screen Hermes TUI
level: L2
status: Done
owner: funnyddq
created: 2026-12-25
related_adr: [ADR-0040]
related_inv: [INV-01, INV-02, INV-03, INV-05, INV-07, INV-08]
---

# TC-043 VBE 1024x768x32 linear framebuffer console and full-screen Hermes TUI

## Goal

After owner approval of ADR-0040 and confirmation of this card, switch Bochs/BIOS boot to a 1024x768x32bpp VBE linear framebuffer, hand the framebuffer descriptor to the kernel via a backward-compatible `boot-info` extension at `0x5700`, map the framebuffer into kernel virtual memory, and render an Anthropic-inspired 128x48 TrueColor full-screen Hermes TUI (fixed header bar, 42-row scrollable viewport with welcome card, fixed bottom input box, fixed footer bar and semantic colors) while keeping COM1 plain-text output and all existing smoke checks unchanged.

## Basis

- Specification: ADR-0002 (boot contract), ADR-0040 (`Proposed`, pending owner acceptance).
- Related invariants: INV-01, INV-02, INV-03, INV-05, INV-07 (Red zone: boot handoff extension) and INV-08.

## Change Level and Rationale

L2 / Red zone because `boot/loader.ttm` extends the public bootloader-to-kernel `boot-info` handoff contract (`INV-07`) with `BootFbInfo` at `0x5700` and changes the interactive visual console from 80x25 VGA text mode to a 1024x768x32bpp framebuffer TUI.

## Design Proposal (mandatory before coding)

1. **Change points and files**: `boot/loader.ttm` probes VBE modes (`AX=0x4F00`/`0x4F01`/`0x4F02`) for 1024x768x32bpp LFB and writes `BootFbInfo` at `0x5700` (with graceful `magic = 0` fallback). `kernel/console.mtm` plus a read-only `kernel/font.ttm` 8x16 bitmap font table implement the framebuffer driver, dirty-cell 128x48 cache, Anthropic dark-theme RGB palette, 1px geometric dividers and four-region TUI renderer (`header`, `viewport`, `input box`, `footer`), falling back to `0xB8000` when `magic == 0`. `kernel/kernel.mtm` maps the LFB at virtual `0x30000000` (supervisor-only 2 MiB pages in `PD[384..387]`), initializes the framebuffer console after VMM init, adds `fbinfo`, and wires semantic colors and live input-bar/header updates into Hermes without changing COM1 output. `tools/build_os.py` adds `vga: extension=vbe` to Bochs configs, assembles `kernel/font.ttm` into `font.obj`, and adds the `fb_console` boot smoke check. `tools/golden-images.sha256` and controlled docs (`high-level-design.md`, `requirements.md`, `traceability.md`, `testing.md`, `development-status.md`, `development-log.md`, `docs/adr/0040-...`, `docs/adr/README.md`) are synchronized and generated indexes regenerated.
2. **Approach**: In 16-bit real mode, `boot/loader.ttm` walks the VBE mode list into scratch memory `0x6000` to find `1024x768x32bpp` with linear framebuffer support, sets the mode with bit 14 (`0x4000`), and records `{magic, width, height, pitch, bpp, reserved, phys_base}` at `0x5700`. In long mode, `kernel_main` reads `0x5700`, maps `ceil(pitch * height / 2MiB)` supervisor-only NX 2 MiB pages at `0x20000000` inside `PDPT[0]` (`0x92000`), and calls `fb_init(...)`. `kernel/console.mtm` keeps a `128 x 48` cell buffer (`char`, `fg`, `bg`, `dirty`) and blits only dirty 8x16 glyph cells to `0x20000000`. `kputc` continues to send plain ASCII to `serial_putc` while routing display output into the scrollable viewport (rows 2..43), and Hermes updates the fixed input row (row 45) and header/footer bars through display-only TUI helpers.
3. **Compatibility and impact**: Existing `boot-info` offsets `0x5000..0x5608` (E820 table) are untouched. COM1 output format is untouched, so all 42 existing Bochs smoke checks remain compatible. `atalanta-floppy.img` changes (loader + kernel), so the floppy Golden hash is regenerated; `atalanta-root.img` is unchanged.
4. **Rejected alternatives and why**: Legacy VGA 80x25 text mode with a custom DAC palette (Option A) was rejected because the owner requested high-resolution TrueColor screen utilization (Option B). Hardcoding a Bochs mode number was rejected for portability across VBE BIOSes. Mapping 768 individual 4 KiB pages was rejected in favor of two 2 MiB pages in `PD[256..257]` to avoid extra PT allocations.
5. **Verification method**: Add a failing `fb_console` boot smoke check first (TDD red run) that asserts `info` (or boot diagnostics) reports `FB 1024x768x32` with a valid non-zero physical LFB address mapped at `0x30000000`, verifies `clear` redraws the TUI frame without fault, and verifies a `fbtest` / console-state check confirms viewport scroll bounds and header/input-box preservation; then verify all 43+ checks pass under `python tools/build_os.py --check-golden` and 6/6 CTest gates pass under `python tools/build.py -c both --test`, plus visual verification in Bochs GUI.

## Files Allowed to Change (whitelist)

- `boot/loader.ttm`
- `kernel/console.mtm`, `kernel/font.ttm` (new), `kernel/kernel.mtm`
- `tools/build_os.py`, `tools/golden-images.sha256`
- `docs/adr/0040-vbe-framebuffer-console-and-hermes-tui.md`, `docs/adr/README.md`
- `docs/high-level-design.md`, `docs/requirements.md`, `docs/traceability.md`, `docs/testing.md`, `docs/development-status.md`, `docs/development-log.md`
- `.ai/task-cards/TC-043-vbe-framebuffer-console-and-hermes-tui.md`, `.ai/sessions/SESSION-*.md`, `.ai/handoff-practices.md`, `.ai/bug-log.md`
- Generated `.ai/task-cards/INDEX.md`, `.ai/sessions/INDEX.md`, `docs/context-map.md` via their generators

## Explicitly Forbidden

- Writing implementation code before ADR-0040 is `Accepted` and TC-043 is `Confirmed` (Red-zone `INV-07` change).
- Emitting ANSI escape codes or TUI box-drawing chrome to COM1 (`0x3F8`) that breaks existing smoke assertions.
- Exceeding `boot/loader.ttm`'s 2048-byte (4-sector) size limit without a separate ADR amending ADR-0002.
- Hand-editing generated artifacts or Golden sha256 values.

## Test Plan

- Add the failing `fb_console` boot-smoke check before implementation (record red command and failure count).
- Implement VBE probe in `boot/loader.ttm`, LFB mapping in `kernel/kernel.mtm`, 8x16 font + dirty-cell framebuffer TUI in `kernel/console.mtm` (+ `kernel/font.mtm`), and Hermes TUI integration.
- Run `python tools/build_os.py --update-golden` then `python tools/build_os.py --check-golden` (all checks pass, byte-identical across repeated builds).
- Run `python tools/build.py -c both --test` (6/6 CTest document gates pass in Debug and Release).

## Acceptance

- [x] ADR-0040 accepted and TC-043 confirmed by the owner (Red-zone `INV-07` approval)
- [x] Red and green test evidence recorded
- [x] `fb_console` and all 42 prior boot smoke checks pass with `--check-golden`
- [x] Floppy Golden hash and generated indexes regenerated and verified
- [x] Controlled documents synchronized and version-bumped

## Documents to Sync

- [x] `docs/high-level-design.md` (§3 INV-07 handoff contract, §4 console driver)
- [x] `docs/requirements.md` (new functional requirement) and `docs/traceability.md`
- [x] `docs/testing.md`, `docs/development-status.md` and `docs/development-log.md`

## Actual Changes / Deviations (fill in when done)

- Deviation 1 (proposal updated before finishing): moved the 8x16 bitmap font from `kernel/font.mtm` to read-only Tatum assembly `kernel/font.ttm` (`font.obj`), matching `kernel/isr.ttm` and `hello_kex.ttm` without 1,520 runtime Matum array assignments.
- Deviation 2 (proposal updated before finishing): relocated the supervisor-only LFB virtual window from `0x20000000` (`PD[256..259]`) to `0x30000000` (`PD[384..387]`) because `0x20000000` is used by `g_heap_base` (`kernel/heap.mtm`) and `vmm_self_test`.
- TDD red: `python tools/build_os.py` reported 42 passed, 1 failed (`fb_console`: `Unknown command: fbinfo`).
- Green: all 43 build/boot checks (including `fb_console`) passed; `tools/golden-images.sha256` updated for `atalanta-floppy.img` (`c8806ef16d9d7434533cfb1fb28f601f2de8d10ad60f52816dcd2cccc2b8de85`, root unchanged); `python tools/build_os.py --build-only --check-golden` passed 3/3; Debug and Release CTest passed 6/6 each.
