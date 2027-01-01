---
title: Interactive debugger monitor over COM1
adr_id: ADR-0011
version: 0.4
status: Accepted
owner: funnyddq
last_reviewed: 2027-01-01
deciders: funnyddq
date: 2026-12-19
category: adr
source_of_truth: false
---

# ADR-0011 Interactive debugger monitor over COM1

## 1. Context

ADR-0004 defined the boot-time panic report protocol (`PANIC code=<vec> desc=<name>`, 15-GPR dump, `vec`/`err`/`rip`/`cs`/`rflags`, `cr2` for `#PF`) and deferred the interactive debugger — memory inspection, breakpoints and single-step — until that protocol was stable and needed, naming "evaluate a COM1 interactive debugger" as its review trigger. P3 hardening is now complete (TC-004, TC-009), so the trigger is met and P5 planning takes the debugger as P5.2 ([`../plan/roadmap.md`](../plan/roadmap.md) §5).

The current code fixes the constraints:

- `kernel/isr.ttm` has uniform stubs for vectors 0–31 that push a trap frame matching `InterruptFrame` (`kernel/kernel.mtm`): 15 GPRs plus `vec`, `err`, `rip`, `cs`, `rflags`. Same-privilege exceptions do not push RSP, so the frame has no RSP field. `isr_common_stub` calls `isr_dispatch(frame)` and then restores the GPRs and executes `iretq`; `isr_dispatch` currently always prints the panic report and calls `cpu_halt_loop()`.
- The IDT gates are interrupt gates, so IF is cleared while a handler runs; a monitor running inside `isr_dispatch` cannot receive IRQ1 keyboard input. `kgetc` already polls the COM1 receive register (`serial_has_rx`/`serial_getc`), and `kputc` mirrors output to both COM1 and VGA — the same channel the boot smoke test drives.
- `guard(cond, desc)` (ADR-0009) is available for bounds checks. Matum has no runtime source-location or symbol primitive (ADR-0004 §1), so debugging is address-based (`RIP` only).
- Constraints: no third-party runtime or dynamic allocation (INV-05); deterministic image bytes (INV-08) — kernel changes move the floppy hash, so `tools/golden-images.sha256` is regenerated; the existing panic protocol, shell output and 12 boot checks must keep passing.

## 2. Decision

Add an **interactive debugger monitor** hosted on COM1, entered from two non-panic exception vectors and from a shell command, with a fixed machine-assertable line protocol.

1. **Stops and activation.**
   - `#BP` (vector 3, from `int3`/`0xCC`) and `#DB` (vector 1, from the trap flag TF) are debugger stops: in `isr_dispatch`, a stop prints the stop line and runs the monitor loop, then returns; the existing stub executes `iretq` with the (possibly modified) frame. All other vectors keep the ADR-0004 panic path unchanged, still ending in `PANIC ...` and `cpu_halt_loop()`.
   - The shell gains `dbg`, which calls a new `trigger_int3()` helper in `kernel/isr.ttm` (`int3; ret`). The resulting `#BP` trap frame becomes the stopped context, so the monitor always works on a real `InterruptFrame` and `continue` returns to the shell after the `int3`.
   - `panic_desc_init` gains table entries for vector 1 (`#DB`) and vector 3 (`#BP`) (INV-03), keeping the panic description table complete even though these vectors normally stop in the debugger.

2. **State (fixed globals, no allocation).**
   - `g_dbg_frame: pointer(InterruptFrame)` — the stopped trap frame (`null` when inactive).
   - `g_dbg_at_bp: u64` — the breakpoint address currently stopped at (saved `rip` points at the temporarily restored instruction), `0` otherwise.
   - `g_dbg_stepping: i32` — internal single-step-over-breakpoint flag.
   - Fixed 8-entry breakpoint table: `g_dbg_bp_addr[8]`, `g_dbg_bp_byte[8]` (original byte), `g_dbg_bp_active[8]`.
   - Memory window: identity-mapped physical `[0x00000000, 0x01000000)` (16 MiB per ADR-0002). Every examined, written or patched address is range-checked before dereference; outside returns `ERR range` instead of faulting.

3. **I/O and response contract.**
   - Stop line: `DEBUG stop=<reason> rip=0x<hex>` followed by prompt `dbg> `; reason is `entry` (from `dbg`), `bp` (`0xCC` hit) or `step` (`#DB` single-step). Output goes through `kputc` (COM1 + VGA; capture is off while stopped).
   - Line input uses the existing polled `kgetc`, which reads both the COM1 receive register and the PS/2 keyboard ring buffer. On entry the monitor re-enables interrupts (`cpu_sti`) so IRQ1 keeps filling the ring buffer while stopped; the stop still arrived through an interrupt gate, but the saved `rflags` is left untouched so `continue`/`single-step` restore the original IF. CR or LF ends a line; 8/127 erases; printable 32–126 appends to a 128-byte line buffer (`g_dbg_line`, `g_dbg_len`) guarded by `guard(g_dbg_len < 128, ...)`; input is echoed.
   - Every command prints zero or more data lines and finishes with `OK` on success or `ERR <reason>` on failure; reasons are `unknown`, `range`, `bp-full`, `bp-dup`, `bp-missing`, `syntax`.

4. **Commands.**

   | Command | Behavior |
   | --- | --- |
   | `help` | List the commands |
   | `regs` | Print the saved frame in ADR-0004 field order and format (`r15=0x…` … `rax=0x…`, `vec`, `err`, `rip`, `cs`, `rflags`, plus `cr2` only for `#PF`); read-only |
   | `x <addr> [count]` | Print `count` bytes (default 16, max 64) as lowercase two-digit hex separated by single spaces after `<hex-addr>: ` |
   | `w <addr> <byte> [byte …]` | Write 1–16 hex bytes starting at `addr` |
   | `bp [addr]` | Install a software breakpoint at `addr` (default: current saved `rip`): save the original byte and write `0xCC` |
   | `bc [addr]` | Clear the breakpoint at `addr` (default: current saved `rip`): restore the original byte if it is currently patched and free the slot |
   | `bl` | List active breakpoints, one `<hex-addr> <hex-byte>` line each |
   | `si` | Single-step one instruction (rule 5) |
   | `c` | Continue execution (rule 5) |
   | `halt` | Stop the machine permanently via `cpu_halt_loop()` |

5. **Breakpoint and single-step rules.**
   - On a `#BP` whose `rip - 1` matches a breakpoint, `isr_dispatch` restores the original byte at that address, rewinds the saved `rip` to it, records `g_dbg_at_bp`, and stops with reason `bp`. An unrelated `#BP` (no matching table entry) is still a debugger stop with the saved `rip` unchanged.
   - `si` sets TF (bit 8) in the saved `rflags` and returns to `isr_dispatch`/`iretq`. If stopped at a breakpoint (`g_dbg_at_bp` set), the byte is already restored; the next `#DB` re-enters with reason `step`, clears TF in the frame and re-patches the saved breakpoint before reporting.
   - `c` clears TF. When `g_dbg_at_bp` is set, it performs an internal single-step over the breakpoint first (leaving that byte unpatched), then re-patches all active breakpoints and resumes without reporting the intermediate `#DB`. Otherwise it re-patches all active breakpoints and resumes immediately.
   - Breakpoints live in kernel text, which the current loader identity mapping leaves writable; the stop path only fires on vectors 3 and 1, never on the panic vectors.

6. **Shell and tests.**
   - `dbg` is appended to the shell `help` list (the existing `Commands: help clear echo mem info halt reboot` assertion keeps matching because the check looks for that prefix).
   - Boot 8 of `tools/build_os.py` drives the monitor over COM1: `dbg` (assert `DEBUG stop=entry` and `dbg> `), `regs` (`rflags=0x`, `rip=0x`), `w 0x9000 41 42 43 44` then `x 0x9000 4` (`41 42 43 44`), `bp` then `c` (assert `DEBUG stop=bp`), `bl`, `bc`, `si` (assert `DEBUG stop=step`), `c` (returns to the shell), `halt` (`System halted.`); a new `interactive_debugger` check asserts these markers. The scratch address `0x9000` is reserved for this test inside the 16 MiB window (boot info is at `0x5000`, the kernel at image base `0x100000`, the stack at `0x200000`).
   - The existing 12 boot checks (including `exception_ud`, `exception_pf`, `sanity_guard`) remain unchanged.

## 3. Consequences

Positive:

- The kernel gains interactive inspection over the same COM1 channel the smoke test already uses: stop, examine, modify, single-step, continue — with no host-side debugger or new dependency.
- Reuses the `InterruptFrame` layout, the ADR-0004 field names/format, `kgetc`/`kputc` and `guard`; `#BP`/`#DB` become non-fatal stops while panic vectors stay exactly as tested.
- The fixed stop/response grammar (`DEBUG stop=…`, `dbg> `, `OK`/`ERR <reason>`) makes the debugger assertable in the reproducible boot smoke test.

Negative and accepted trade-offs:

- Debugging is address-based only: no symbols or `file:line` (Matum has no runtime primitive), no register writes, no hardware breakpoints or watchpoints, no post-mortem stop on panic — the panic path still halts after its report.
- While stopped, the monitor re-enables interrupts so both COM1 and the PS/2 keyboard are serviced. This is safe because the IRQ1 handler only appends to its own ring buffer (the consumer `kgetc` only advances the tail) and never re-enters the monitor.
- `bp`/`bc` patch kernel text in place, which relies on the identity mapping being writable; if text becomes read-only the breakpoint mechanism must change.
- Adding the monitor changes kernel bytes, so the floppy image hash in `tools/golden-images.sha256` is regenerated; the root image is unchanged.
- A debugger bug could fault inside the trap path; the line-buffer guard and the address range check bound the two user-controlled inputs.

Obligations created by this decision:

- Add `FR-12` (recorded as `Not started` in [`../requirements.md`](../requirements.md) and [`../traceability.md`](../traceability.md) during planning) and move it to `Implemented` when the batch lands.
- Update [`../high-level-design.md`](../high-level-design.md) §1/§6 (debugger monitor duty), §3 (note that `#BP`/`#DB` stop in the monitor while the panic protocol is unchanged) and add a decision section for ADR-0011.
- Update [`../testing.md`](../testing.md) §3, [`../glossary.md`](../glossary.md) (`Debugger monitor`, `Debugger stop`, `Breakpoint`, `Single-step`), [`../security-privacy.md`](../security-privacy.md) §5 (the debugger gap states the address-based monitor exists, has no auth and is for the local emulator), [`../plan/roadmap.md`](../plan/roadmap.md) (P5.2), [`../development-status.md`](../development-status.md) and [`../../tracking/development-log.md`](../../tracking/development-log.md).
- Regenerate `tools/golden-images.sha256` (floppy image) and the derived `.ai` indexes / `context-map.md`; keep INV-05.

## 4. Alternatives considered

| Alternative | Why it was rejected |
| --- | --- |
| Stop in the monitor on panic (post-mortem debugging) | Changes the accepted panic contract tests, which assert the report and halt; panic behavior stays unchanged in this batch. Revisit as an explicit switch if post-mortem inspection is needed. |
| Hardware breakpoints via DR0–DR3 and `#DB` | Needs debug-register setup/teardown asm and more state for no capability the tests need; `0xCC` software breakpoints are simpler and already exercise `#BP`. |
| Reuse the shell command loop as the monitor | The shell loop is tied to `g_cmd_len`, its prompt and capture state; a separate small loop with its own 128-byte line buffer keeps both contracts independent and avoids capture interference. |
| Keyboard + serial input while stopped via IRQ1 | Interrupt gates clear IF, so IRQ1 cannot fire while stopped; polling the keyboard controller from the monitor adds a second input path. COM1 polling is the harness channel and already exists. |
| In-kernel symbol table or `file:line` support | Matum exposes no runtime symbols or source locations (ADR-0004 §1); address-based debugging is the honest scope. |
| Rely on the Bochs built-in debugger instead of an in-kernel monitor | The requested feature is an in-kernel interactive debugger that the in-repo boot smoke test can drive and assert; an emulator-side debugger is not testable from `build_os.py`. |

## 5. Review triggers

- Revisit when post-mortem (stop-on-panic) debugging is wanted, or when a runtime symbol/`file:line` primitive lands in Matum.
- Revisit if kernel text becomes read-only or mapped differently (breakpoint patching and the 16 MiB identity window both depend on the current mapping).
- Revisit when register writes, watchpoints or port I/O commands are requested.
- Revisit if a debugger test needs more than the fixed 8-entry breakpoint table or a larger memory window than 16 MiB.
