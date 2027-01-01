---
title: VBE 1024x768x32 linear framebuffer console and full-screen Hermes TUI
adr_id: ADR-0040
version: 0.3
status: Accepted
owner: funnyddq
last_reviewed: 2027-01-01
deciders: funnyddq
date: 2026-12-25
category: adr
source_of_truth: false
---

# ADR-0040 VBE 1024x768x32 linear framebuffer console and full-screen Hermes TUI

## 1. Context

Atalanta's visual console (`kernel/console.mtm`) currently writes monochrome bright-white characters (`0x0F`) to legacy 80x25 VGA text memory (`0xB8000`), scrolling the whole screen on every line. In interactive Bochs sessions (`run.bat` / `--run-gui`), this wastes screen space, offers no visual hierarchy or semantic color, and makes multi-line command output and prompts hard to scan.

At the same time, all 42 Bochs boot smoke checks assert plain-text markers over COM1 (`0x3F8`) and `0xE9`, and INV-07 fixes the bootloader-to-kernel handoff at `0x5000` as a public contract. Upgrading the interactive display to a high-resolution TrueColor framebuffer with a full-screen TUI therefore requires an explicit, backward-compatible extension to the boot handoff contract and strict isolation between graphical screen chrome and the COM1 plain-text contract.

## 2. Decision

### 2.1 Backward-compatible `boot-info` framebuffer extension (INV-07)

Keep all existing `boot-info` fields at `0x5000` untouched (`e820_count` at `+0`, `reserved` at `+4`, up to 64 E820 entries at `+8..+0x608`). Append an optional 32-byte `BootFbInfo` block at fixed offset `0x700` (`0x5700`):

- `+0` (`u32`): `magic` — `0x46425631` (`"FBV1"`) when a 32bpp linear framebuffer is active, or `0` when text mode remains active.
- `+4` (`u32`): `width` (target `1024`).
- `+8` (`u32`): `height` (target `768`).
- `+12` (`u32`): `pitch` (bytes per scanline, e.g. `4096`).
- `+16` (`u32`): `bpp` (`32`).
- `+20` (`u32`): `reserved` (`0`).
- `+24` (`u64`): `phys_base` (physical linear framebuffer address).

In `boot/loader.ttm` (16-bit real mode, before entering protected mode), query VBE controller info (`int 0x10`, `AX = 0x4F00`) and walk the BIOS mode list with `AX = 0x4F01` to select the first linear-framebuffer mode (`ModeAttributes & 0x90 == 0x90`) matching `1024x768x32bpp`, then activate it via `AX = 0x4F02` (`BX = mode | 0x4000`) and populate `0x5700`. If VBE is absent or no matching mode exists, write `magic = 0` and leave legacy 80x25 VGA text mode active so boot never fails. Update `tools/build_os.py`'s Bochs configurations to declare `vga: extension=vbe`.

### 2.2 Framebuffer virtual mapping and software rendering

During kernel VMM initialization, when `BootFbInfo.magic == 0x46425631`, map the linear framebuffer (`pitch * height` bytes, capped at 8 MiB / four 2 MiB pages) into a dedicated supervisor-only virtual window at `0x30000000` (`PDPT[0]` / `PD[384..387]`, `Present | Write | PS | NX`, `U/S = 0`) so it is automatically shared across all processes through `PML4[0]` without touching user space (`PML4[1]`), the kernel heap (`0x20000000`) or exhausting 4 KiB PT frames.

Provide an embedded 8x16 ASCII bitmap font (table-driven, INV-03, no external runtime, INV-05) yielding a **128-column x 48-row** text grid at `1024x768`. Maintain an in-RAM cell buffer (`128 x 48` character + foreground RGB + background RGB) and blit only changed cells to the framebuffer so scrolling and redraws stay fast in Bochs.

### 2.3 Anthropic-inspired full-screen Hermes TUI layout and theme

Define a table-driven 32-bit RGB palette (warm charcoal canvas `#191815`, elevated surface `#22201C`, crisp 1px pixel dividers `#3D3A34`, warm ivory primary text `#EAE6DF`, muted secondary text `#8E887E`, terracotta brand accent `#D97757`, soft blue directories `#7AA2F7`, sage green executables/success `#8AB878`, warm amber warnings/variables `#E0AF68`, coral red errors `#E06C75`) and partition the 128x48 screen into four regions:

1. **Fixed Header Bar (row 0)** + 1px divider (row 1): `ATALANTA · Hermes`, current working directory, video mode (`1024x768x32`) and active thread count.
2. **Independent Scrollable Output Viewport (rows 2..43, 42 rows)**: starts with a framed welcome card on boot; command output and Tab-completion listings scroll strictly within rows 2..43 without disturbing the header or input box.
3. **Fixed Input Box (rows 44..46)**: top and bottom 1px dividers enclosing an elevated input line (`row 45`) with a terracotta prompt, live line editing and a visible block cursor.
4. **Fixed Footer Status Bar (row 47)**: concise shell shortcuts (`Tab complete · clear · ps · start · dbg · halt`) and live status.

Semantic color helpers (`console_set_color`, `console_reset_color`, `console_tui_refresh`) live in the console unit so Hermes can colorize prompts, errors, directory listings and status messages cleanly.

### 2.4 COM1 protocol isolation (zero smoke-test regression)

All TUI chrome (header bar, footer bar, pixel borders, welcome frame, RGB colors and input-box redraws) is strictly display-only (framebuffer / VGA). `serial_putc` continues to emit the exact existing plain-text protocol (boot banner, `root@hermes: <path> # `, command outputs, panic and debugger markers) with no ANSI escape codes or box-drawing chrome, preserving all existing Bochs smoke checks unchanged.

### 2.5 Non-goals (this increment)

- No mouse cursor, window manager or GUI compositor.
- No Unicode/CJK glyph rasterization (printable ASCII 0x20..0x7E plus box/UI primitives drawn geometrically).
- No runtime resolution switching after boot.
- No user-space framebuffer mmap syscall (the framebuffer remains supervisor-only).

## 3. Consequences

Positive:

- Interactive Bochs sessions gain a 128x48 TrueColor full-screen terminal with persistent header/footer/input-box chrome and warm semantic colors instead of raw 80x25 monochrome text.
- The `BootFbInfo` extension at `0x5700` is strictly additive and falls back cleanly to legacy VGA text mode when VBE is unavailable.
- Existing COM1-based boot smoke tests remain 100% compatible.

Negative and accepted trade-offs:

- `boot/loader.ttm` (4 sectors / 2048 bytes) grows to accommodate the real-mode VBE probe; if it approaches 2048 bytes, care is needed to keep it compact within 4 sectors (avoiding an MBR sector-count layout change).
- Software blitting of a 128x48 viewport in Bochs costs more CPU cycles than writing 4000 bytes to `0xB8000`; dirty-cell caching mitigates this.
- Changes both `boot/loader.ttm` and `kernel.exe`, so the floppy Golden hash in `tools/golden-images.sha256` must be regenerated.

Obligations created by this decision (discharged at implementation):

- Update [`../high-level-design.md`](../high-level-design.md) §3 (INV-07 boot handoff contract) and §4 (console driver).
- Add the new functional requirement to [`../requirements.md`](../requirements.md) and [`../traceability.md`](../traceability.md).
- Add a framebuffer/TUI boot smoke check (`fb_console`) verifying `BootFbInfo` detection (`1024x768x32`), LFB mapping and TUI viewport rendering without regressing any existing check.
- Update [`../testing.md`](../testing.md), [`../development-status.md`](../development-status.md), [`../../tracking/development-log.md`](../../tracking/development-log.md) and regenerate the floppy Golden hash.

## 4. Alternatives considered

| Alternative | Why it was rejected |
| --- | --- |
| Legacy VGA 80x25 text mode with custom DAC palette (Option A) | Faster to implement, but remains limited to 80x25 cells and 16 colors; the owner explicitly selected high-resolution TrueColor framebuffer (Option B). |
| Hardcode a Bochs-specific VBE mode number (e.g. `0x118`) | Mode numbers are not standardized across VBE 2.0+ BIOSes; walking the VBE mode list is portable and only ~40 bytes of assembly. |
| Map the LFB using 4 KiB pages via `vmm_map_page` | Requires 768 PTE writes and 2 extra PT frames; two 2 MiB huge pages in `PD[256..257]` are simpler, faster and zero-allocation. |
| Emit ANSI color codes to COM1 as well | Would break existing plain-text string assertions in 40+ Bochs smoke checks. |

## 5. Review triggers

- Revisit if `boot/loader.ttm` outgrows its 4-sector (2048-byte) slot.
- Revisit if user-space graphics or a compositor is later introduced (requiring a capability-gated framebuffer handle per ADR-0032).
- Revisit if UTF-8 / CJK glyph rendering is needed on the visual console.
