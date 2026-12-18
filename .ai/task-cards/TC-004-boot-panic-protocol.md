---
card_id: TC-004
title: Boot-time panic report protocol (INV-06)
level: L2
status: Done
owner: funnyddq
created: 2026-12-18
related_adr: [ADR-0004]
related_inv: [INV-03, INV-06]
---

# TC-004 Boot-time panic report protocol (INV-06)

## Goal

`isr_dispatch` moves from the current one-line `EXC vec=… err=… rip=… cs=… rflags=…` to the stable panic report protocol defined by ADR-0004: a table-driven stable panic code, a full 15-GPR dump, and a fixed `key=value` field order. New panic contract tests assert the protocol fields.

## Basis

- Decision: [`docs/adr/0004-boot-panic-protocol.md`](../../docs/adr/0004-boot-panic-protocol.md)
- Invariants: INV-06 (panic carries a stable code; source location via `RIP` for now), INV-03 (vector→description mapping is table-driven)
- Upstream plan: [`docs/plan/roadmap.md`](../../docs/plan/roadmap.md) §3, P3 first item

## Change Level and Rationale

L2. The panic output is a machine-visible interface (AGENTS.md §3), so changing its shape changes a visible contract. INV-06 wording, invariants, the boot/handoff contract (INV-07) and dependencies (INV-05) are unchanged.

## Design Proposal (mandatory before coding)

1. **Change points**: `kernel/kernel.mtm` (table-driven code description + rewrite `isr_dispatch`), `tools/build_os.py` (Boot 2/3 smoke assertions), `docs/testing.md`, `docs/high-level-design.md`.
2. **Protocol shape** (fixed order, one field per line; `kput_u64` for `code`, `kput_hex` for the rest):
   ```
   PANIC code=<vec> desc=<name>
   r15=0x… … rax=0x…     (15 GPRs, r15 down to rax)
   vec=0x… err=0x… rip=0x… cs=0x… rflags=0x…
   cr2=0x…                (only for vec==14)
   ```
   `code` stays decimal (e.g. `code=6`, `code=14`) so the smoke test can match `code=6`; `desc` is the stable name (`#UD`, `#PF`, …).
3. **Stable code table** (INV-03): vector→description map for the named exceptions, default `?`.
4. **Compatibility/impact**: only the panic path changes; the shell CLI, banner, PMM/VMM self-test and halt/reboot output are untouched.
5. **Rejected alternatives**: full interactive debugger, reusing `tatum-dbg`, in-kernel symbol-table/CodeView parsing (see ADR-0004 §4).
6. **Verification**: build + boot smoke test (Boot 2/3 assert the new fields) + document gates.

## Files Allowed to Change (whitelist)

- `kernel/kernel.mtm`
- `tools/build_os.py`
- `docs/**`, `.ai/**`

## Explicitly Forbidden

- Changing INV-06 wording or any architecture invariant (L3)
- Third-party runtime dependencies (INV-05)
- Hand-edited generated artifacts (INV-02)
- Changing the boot/handoff contract (INV-07)

## Test Plan

- Red phase: update the Boot 2/3 smoke assertions to the new fields (`code=6`, `desc=#UD`, `code=14`, `desc=#PF`, `cr2=0xDEADBEEF`) before touching `isr_dispatch`; the old output fails them.
- Green phase: implement the protocol; the assertions pass.
- Failure paths: a missing or mis-ordered field fails the smoke check; a non-table-driven code map fails INV-03 review.

## Acceptance

- [x] `isr_dispatch` emits the stable `PANIC code=… desc=…` line, the full 15-GPR dump and the fixed `key=value` order
- [x] The vector→description mapping is table-driven (INV-03)
- [x] Boot 2/3 smoke assertions match the new protocol fields
- [x] `docs/testing.md` records the panic contract tests and `docs/high-level-design.md` documents the protocol shape
- [x] Document gates and `.ai` indexes pass with no diff
