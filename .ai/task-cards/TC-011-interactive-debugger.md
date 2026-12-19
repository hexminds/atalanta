---
card_id: TC-011
title: Interactive debugger monitor over COM1 (breakpoints, single-step, memory)
level: L2
status: Done
owner: funnyddq
created: 2026-12-19
related_adr: [ADR-0011]
related_inv: [INV-01, INV-03, INV-05, INV-06, INV-08]
---

# TC-011 Interactive debugger monitor over COM1 (breakpoints, single-step, memory)

## Goal

The kernel gains a COM1 interactive debugger monitor: the shell `dbg` command stops into it via `int3`, `#BP`/`#DB` traps stop in the monitor instead of panicking, and the monitor exposes `regs`, `x`/`w` (memory read/write within the 16 MiB identity map), `bp`/`bc`/`bl` (software breakpoints), `si` (single-step), `c` (continue) and `help`/`halt`, with a fixed `DEBUG stop=<reason> rip=0x<hex>` / `dbg> ` / `OK`/`ERR <reason>` contract. The panic protocol and the existing 12 boot checks stay unchanged.

## Basis

- Decision: [`docs/adr/0011-interactive-debugger.md`](../../docs/adr/0011-interactive-debugger.md) (Accepted, L2)
- Predecessor: ADR-0004 panic report protocol (§2.6 deferred the interactive debugger; §5 names this COM1 debugger as the review trigger)
- Invariants honored: INV-01, INV-03 (`#DB`/`#BP` descriptions and panic codes stay table-driven), INV-05 (no third-party runtime), INV-06 (stable debug/panic codes), INV-08 (image determinism; golden floppy hash regenerated)
- Upstream plan: [`docs/plan/roadmap.md`](../../docs/plan/roadmap.md) §5 — P5.2
- Requirement: `FR-12` in [`docs/requirements.md`](../../docs/requirements.md) (`Not started` until this card lands)

## Change Level and Rationale

L2. The change adds a user-visible debugging interface and new console output contract, extends exception dispatch for vectors 1 and 3, and extends the verification matrix with a new boot-smoke round. It does not alter the boot chain, the INV-07 handoff or the panic vectors. ADR-0011 is `Accepted` and the owner confirmed this card on 2026-12-19; implementation starts after P5.1 (TC-010).

## Design Proposal (mandatory before coding)

1. **Change points and files**:
   - `kernel/isr.ttm`: add the `trigger_int3` helper (`int3; ret`) and export it.
   - `kernel/kernel.mtm`: add debugger globals (`g_dbg_frame`, `g_dbg_at_bp`, `g_dbg_stepping`, 8-entry `g_dbg_bp_addr`/`g_dbg_bp_byte`/`g_dbg_bp_active`, `g_dbg_line[128]`, `g_dbg_len`); add `#DB`/`#BP` entries to `panic_desc_init`; branch vectors 1 and 3 in `isr_dispatch` to `debugger_handle_stop(frame)` (clearing TF for `#DB`, matching/handling `#BP`), leaving all other vectors on the panic path; implement the monitor (`debugger_line_read`, `debugger_loop`, command handlers `regs`, `x`, `w`, `bp`, `bc`, `bl`, `si`, `c`, `help`, `halt`, hex parsing, range checks, `OK`/`ERR <reason>` responses); add the `dbg` shell command (`trigger_int3()`) and append `dbg` to the `help` output.
   - `tools/build_os.py`: add Boot 8 (`dbg` round over COM1) and the `interactive_debugger` check.
   - `tools/golden-images.sha256`: regenerate the floppy-image hash (kernel bytes change); root image unchanged.
   - Docs and records: `docs/requirements.md` (`FR-12` -> `Implemented`), `docs/traceability.md`, `docs/high-level-design.md` §1/§3/§6 + ADR-0011 decision section, `docs/glossary.md` (debugger terms), `docs/testing.md` §3 + verification matrix row, `docs/security-privacy.md` §5, `docs/plan/roadmap.md` P5.2, `docs/development-status.md`, `docs/development-log.md`, `docs/adr/0011-interactive-debugger.md` (Accepted) + `docs/adr/README.md`, `.ai/task-cards/TC-011...`, `.ai/task-cards/INDEX.md` (regenerated), `.ai/sessions/**`.

2. **Approach**: the monitor always operates on a real `InterruptFrame` (`isr_dispatch`'s argument, stored in `g_dbg_frame`). `#BP` (vector 3) either matches `rip - 1` in the 8-entry table (restore original byte, rewind saved `rip`, set `g_dbg_at_bp`, reason `bp`) or stops with reason `bp` at the saved `rip`; `#DB` (vector 1) clears TF in the frame and stops with reason `step`. The monitor loop prints the stop line and `dbg> `, reads lines through polled `kgetc` into a guarded 128-byte buffer, executes one command, prints data lines and `OK`/`ERR <reason>`. `regs` prints the frame with the ADR-0004 helpers; `x`/`w` range-check `[0, 0x01000000)` before dereference; `bp`/`bc` write/restore `0xCC` while saving the original byte; `si` sets TF (bit 8) and resumes via the existing `iretq`; `c` clears TF, handles stepping over a breakpoint at `g_dbg_at_bp` and re-patches active breakpoints. Line-buffer append is guarded with `guard(..., "debugger line buffer")` (code `0x90`).

3. **Compatibility and impact**: panic vectors (6, 14, guard `0x90`, storage `0x80`/`0x81`) still print the ADR-0004 report and halt; existing panic and guard checks are untouched. Shell `help` only gains `dbg` at the end, so the existing prefix assertion still matches; other commands are unchanged. The floppy image hash changes, so `tools/golden-images.sha256` is regenerated in the batch; the root image and FAT32 fixture are unchanged. Determinism (INV-08) holds: the monitor adds fixed globals/bytes only.

4. **Rejected alternatives and why**: stop-on-panic, hardware breakpoints (DR0–DR3), reusing the shell command loop, IRQ1 keyboard input while stopped, an in-kernel symbol table, and relying on the Bochs built-in debugger — all rejected in ADR-0011 §4.

5. **Verification method**: red phase = add Boot 8 and the `interactive_debugger` check with one expectation seeded to a wrong marker (e.g. `DEBUG stop=bogus`) so `python tools/build_os.py` reports `[FAIL] interactive_debugger`; green phase = correct it and observe `[PASS] interactive_debugger` in a full `python tools/build_os.py --check-golden` run. Expected final count: 15 passed / 0 failed (`build_image`, `golden_image`, 13 boot checks including `interactive_debugger`), with the existing 12 boot checks unchanged.

## Files Allowed to Change (whitelist)

- `kernel/kernel.mtm`, `kernel/isr.ttm`
- `tools/build_os.py`, `tools/golden-images.sha256`
- `docs/requirements.md`, `docs/traceability.md`, `docs/high-level-design.md`, `docs/glossary.md`, `docs/testing.md`, `docs/security-privacy.md`, `docs/plan/roadmap.md`, `docs/development-status.md`, `docs/development-log.md`, `docs/adr/0011-interactive-debugger.md`, `docs/adr/README.md`, `docs/context-map.md` (regenerated)
- `.ai/task-cards/TC-011-interactive-debugger.md`, `.ai/task-cards/INDEX.md` (regenerated), `.ai/sessions/**`

## Explicitly Forbidden

- Changing the panic report protocol, panic/guard codes, the boot chain, the INV-07 handoff or the root-image fixture (out of scope)
- Stopping in the monitor on panic, hardware breakpoints, register writes, port I/O commands, symbol/`file:line` support
- Third-party runtime dependencies (INV-05)
- Hand-editing generated artifacts (INV-02)
- Demoting or deleting any of the existing 12 boot-smoke checks

## Test Plan

- Tests added/modified: `tools/build_os.py` Boot 8 driving `dbg` over COM1 plus the `interactive_debugger` check; no CTest case changes.
- Red-phase command and expected failure: `python tools/build_os.py` with an expectation seeded to `DEBUG stop=bogus` -> `[FAIL] interactive_debugger`.
- Expected Boot 8 markers: `DEBUG stop=entry` + `dbg> `; `regs` output containing `rip=0x` and `rflags=0x`; `w 0x9000 41 42 43 44` -> `OK`; `x 0x9000 4` -> `41 42 43 44`; `bp` then `c` -> `DEBUG stop=bp`; `bl`/`bc` -> `OK`; `si` -> `DEBUG stop=step`; `c` -> shell prompt; `halt` -> `System halted.`.
- Failure paths: `x`/`w`/`bp` with an out-of-window address -> `ERR range`; unknown command -> `ERR unknown`; malformed hex -> `ERR syntax`; full table -> `ERR bp-full`; duplicate `bp` -> `ERR bp-dup`; clearing a missing breakpoint -> `ERR bp-missing` (smoke asserts the in-window happy path plus at least one `ERR range` / `ERR unknown`).

## Acceptance

- [x] Red phase observed and recorded
- [x] Green phase observed and recorded
- [x] Verification row from AGENTS.md §2.2 applied (kernel logic: failing test first + boot smoke + console contract)
- [x] Generated artifacts regenerated and checked (golden manifest floppy hash; `.ai` indexes; context map)
- [x] Controlled documents bumped once
- [ ] Commit message carries a type prefix and an anchor (pending owner authorization to commit)
- [x] No new compiler warnings

## Documents to Sync

- [x] `docs/requirements.md` (`FR-12`), `docs/traceability.md` (`FR-12`)
- [x] `docs/high-level-design.md` §1/§3/§6 + ADR-0011 decision section
- [x] `docs/glossary.md` (Debugger monitor, Debugger stop, Breakpoint, Single-step), `docs/testing.md` §3, `docs/security-privacy.md` §5
- [x] `docs/plan/roadmap.md` (P5.2 done), `docs/development-status.md`, `docs/development-log.md`
- [x] `docs/adr/0011-interactive-debugger.md` (Accepted), `docs/adr/README.md`; `.ai` task card + indexes; handoff

## Actual Changes / Deviations (fill in when done)

Implemented per the design proposal. `kernel/isr.ttm` gained `trigger_int3`; `kernel/kernel.mtm` gained the debugger globals, the COM1 monitor loop with `regs`/`x`/`w`/`bp`/`bc`/`bl`/`si`/`c`/`help`/`halt`, the `#DB`/`#BP` branches in `isr_dispatch`, and the `dbg` shell command; `tools/build_os.py` gained Boot 8 and the `interactive_debugger` check; the floppy golden hash was regenerated (`d53206f1…` -> `a30ed59e…`).

**Deviation (recorded)**: the debugger grew the PE64 kernel from 62976 to 80896 bytes, exceeding the 128-sector (64 KiB) MBR load window and causing a `#GP` triple-fault reset. On the owner's direction the fixed sector-count cap was removed entirely rather than widened: `boot/mbr.ttm` now reads the kernel by a sector count patched into the boot sector at offset `0x1FC` (`kernel_sectors`), `tools/build_os.py` writes that count from the kernel's actual byte size, and ADR-0002 was bumped to 0.4. This touched files outside the card whitelist (`boot/mbr.ttm`, `docs/adr/0002-first-kernel-boot-contract.md`) and is recorded as a deviation (the owner explicitly asked not to limit the kernel size).

**Verification**: red phase — Boot 8 + `interactive_debugger` with a seeded wrong marker failed before the kernel change. Green phase — `python tools/build_os.py --check-golden` reported `17 passed, 0 failed` (1 build + 1 `persist_disk` + 14 boot + `golden_image`), including `interactive_debugger`; the default flow is `16 passed, 0 failed` and `--build-only --check-golden` stays `3 passed, 0 failed`. The floppy hash reproduces across a second `--build-only` run.
