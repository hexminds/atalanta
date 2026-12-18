---
title: Boot-time panic report protocol
adr_id: ADR-0004
version: 0.1
status: Accepted
owner: funnyddq
last_reviewed: 2026-12-18
deciders: funnyddq
date: 2026-12-18
category: adr
source_of_truth: true
---

# ADR-0004 Boot-time panic report protocol

## 1. Context

P3's first item is the boot-time debugger protocol ([`../plan/roadmap.md`](../plan/roadmap.md) §3); its trigger condition — "interrupts and the console exist" — is already met by P2 (IDT/ISR + VGA + COM1).

The current exception path [`kernel/kernel.mtm`](../../kernel/kernel.mtm) `isr_dispatch` prints `EXC vec=… err=… rip=… cs=… rflags=…` and then halts. That output is not yet a protocol:

- It does not dump the 15 general-purpose registers, even though the `InterruptFrame` layout already carries them.
- It does not name a stable panic code — the exception vector is printed but not defined as a stable identifier.
- It has no fixed, testable shape, so it cannot be asserted by the panic contract tests that INV-06 promises.

INV-06 states "every kernel panic carries a source location and a stable panic code", guaranteed by panic contract tests, but [`../testing.md`](../testing.md) has no such tests today. Three constraints bound the design:

1. **No runtime file/line.** Matum's current `x64-freestanding` target has no runtime source-location primitive; `panic`/`#[panic_handler]` exists only in Matum's next-generation plan. The panic location is therefore only available as the runtime instruction address (`RIP`), not as `file:line`.
2. **Tatum's debugger is not reusable in-kernel.** `tatum-dbg` is a host-side debugger built on host OS services; the kernel has no such environment to run it in.
3. **INV-05.** The kernel links no third-party runtime and must not gain a dependency here.

## 2. Decision

1. Define a stable **boot-time panic report protocol** emitted over the existing COM1 serial (`serial_putc`, which also mirrors to the Bochs 0xE9 debug port). The protocol lands first; an interactive debugger is a later P3 step.
2. **Stable panic code.** The x86 exception vector is the stable panic code, mapped table-driven (INV-03) to a short description (e.g. `6` → `#UD`, `14` → `#PF`).
3. **Full register dump.** On panic, dump all 15 general-purpose registers plus `vec`, `err`, `rip`, `cs`, `rflags` (and `cr2` for `#PF`); the `InterruptFrame` already holds every field.
4. **Fixed shape.** One `key=value` field per line, in a fixed order, so the boot smoke test and the panic contract tests can assert each field.
5. **Source location.** Reported as `RIP` (runtime address) for now; `file:line` is honestly deferred until Matum gains a runtime source-location primitive (see §5).
6. **Interactive debugger deferred.** Read-memory / breakpoint / single-step commands wait until this protocol is stable and actually needed.

## 3. Consequences

Positive:

- INV-06 becomes testable: the stable code and the full machine state are emitted in a fixed shape, and panic contract tests can assert them.
- The protocol is the stable foundation for later P3 work (interactive debugger, golden-image debugging).
- It reuses the existing serial driver and `InterruptFrame`; no new dependency (INV-05 holds).

Negative and accepted trade-offs:

- The source location is still only `RIP`; `file:line` remains unreachable until Matum grows a runtime primitive, so the strict reading of INV-06's "source location" is temporarily unmet.
- No interactive debugging (memory inspection, breakpoints) is provided in this step.

Obligations created by this decision:

- Rewrite `isr_dispatch` in [`kernel/kernel.mtm`](../../kernel/kernel.mtm) to emit the protocol.
- Add panic contract tests to [`../testing.md`](../testing.md) and extend the boot smoke test to assert the protocol fields.
- Document the protocol shape in [`../high-level-design.md`](../high-level-design.md) and any security-privacy panic references.

## 4. Alternatives considered

| Alternative | Why it was rejected |
| --- | --- |
| Reuse `tatum-dbg` inside the kernel | It is a host-side debugger on host OS services; the kernel cannot run it. |
| Build a full interactive debugger now | Too large for the first P3 step; a stable report protocol must come first. |
| Embed a symbol table and parse CodeView/DWARF in-kernel for `file:line` | Complex and couples the kernel to Tatum's debug-info formats; out of scope for this step. |
| Only add a stable code without defining a protocol | Leaves the output unassertable and fails INV-06's testability promise. |

## 5. Review triggers

- Revisit when Matum lands a runtime `panic`/`#[panic_handler]` or a `file`/`line` diagnostic; then add `file:line` to the protocol.
- Revisit when the protocol is stable and interactive debugging is needed; then evaluate a COM1 interactive debugger.
