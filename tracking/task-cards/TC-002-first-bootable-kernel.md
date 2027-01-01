---
card_id: TC-002
title: First bootable kernel (boot chain, kernel entry, console, deterministic image)
level: L2
status: Done
owner: funnyddq
created: 2026-12-18
related_adr: [ADR-0002]
related_inv: [INV-05, INV-06, INV-07, INV-08]
---

# TC-002 First bootable kernel (boot chain, kernel entry, console, deterministic image)

## Goal

`python tools/build_os.py` compiles, assembles, links and packs a deterministic `atalanta.img`; the Bochs boot smoke test reaches the kernel shell (`matum> `) and drives `help`/`info`/`mem`/`echo`/`halt`, `#UD`/`#PF` dispatch and the PMM/VMM self-tests, all green.

## Basis

- Specification clause: [`docs/high-level-design.md`](../../docs/high-level-design.md) §2–§6
- ADR: [`ADR-0002`](../../docs/adr/0002-first-kernel-boot-contract.md) (Accepted)
- Upstream plan item: [`docs/plan/roadmap.md`](../../docs/plan/roadmap.md) P2.1–P2.4

## Change Level and Rationale

L2: language-visible behavior (boot contract, kernel entry), the public boot/handoff contract (INV-07) and a new artifact contract (the disk image layout). ADR-0002 was Accepted first and fixes the open items that P2.1–P2.4 implement.

## Design Proposal (mandatory before coding)

1. **Change points and files**: `boot/mbr.ttm` (real-mode MBR: LBA reads + jump), `boot/loader.ttm` (Stage2: E820, A20, 32-bit PM, long-mode page tables, PE64 mapping, call kernel_main), `kernel/kernel.mtm` (kernel entry, VGA/serial console, PMM/VMM, IDT/ISR wiring, shell), `kernel/isr.ttm` (exception stubs, IRQ1, spurious), `tools/build_os.py` (build pipeline + Bochs smoke test). The C11 scaffold (`src/`, `include/`, `tests/unit/`) is removed.
2. **Approach**: boot chain `MBR → Stage2 → PE64` per ADR-0002; the loader builds the 4-level identity map and hands off via the Win64 ABI (`kernel_main(RCX=boot-info@0x5000)`); the kernel initializes VGA/COM1, PIC+IDT, PMM/VMM and runs the shell.
3. **Compatibility and impact**: greenfield kernel; the superseded C11 scaffold is deleted (no longer traced). The boot contract and image layout are public and tested.
4. **Rejected alternatives and why**: 32-bit PM handoff, QEMU, a Matum-written bootloader, and an ELF/flat kernel — all rejected in ADR-0002 §4.
5. **Verification method**: `tools/build_os.py` boot smoke test (Bochs, `0xE9` + COM1) — expected output per ADR-0002 §2 and the shell contract in the source.

## Files Allowed to Change (whitelist)

- `boot/**`
- `kernel/**`
- `tools/build_os.py`, `tools/README.md`
- `docs/**`, `.ai/**` (traceability, HLD, operations, testing, ADR-0002)
- `tests/**`, `CMakeLists.txt` (remove the C11 scaffold cases)

## Explicitly Forbidden

- Third-party runtime dependencies (INV-05)
- Hand-edited generated artifacts (INV-02)
- Changes to the boot/handoff contract outside ADR-0002

## Test Plan

- Tests added/modified: `tools/build_os.py` boot smoke test (build + 7 boot checks), document gates re-registered in CTest after removing `test_core`/`test_opts`.
- Red-phase command and expected failure: `ud`/`pf` trigger `#UD` (vec=6) and `#PF` (vec=14, cr2) dispatch; before ISR wiring the shell faulted without the documented output.
- Failure paths: disk read error (`!` marker), unknown command, full ring buffer, exception halt.

## Acceptance

- [x] Red phase observed and recorded
- [x] Green phase observed and recorded
- [x] Verification row from `AGENTS.md` §2.2 applied (boot chain / console / kernel logic)
- [x] Generated artifacts regenerated and checked
- [x] Controlled documents bumped once
- [x] Commit message carries a type prefix and an anchor (`feat(boot): ...`)
- [x] No new compiler warnings

## Documents to Sync

- [x] `docs/development-status.md`
- [x] `docs/development-log.md`
- [x] Design/specification sections and traceability rows (`high-level-design.md` §2–§8, `requirements.md` FR-01–FR-05, `traceability.md`)

## Actual Changes / Deviations

- Implemented the full boot chain and kernel per ADR-0002; committed as `feat(boot): INV-07 ...` (a363e62) and `feat(boot): migrate assembly ...` (9b34d2d).
- Converted boot/isr sources to the Tatum `lang` frontend (`.asm` → `.ttm`).
- Removed the C11 scaffold and its unit tests; CTest now registers 6 document gates.
- `tools/build_os.py` reports 8 passed / 0 failed (build + 7 boot smoke checks) under Bochs.
- Deviation: this card is recorded after the implementation to close the FR-07 record gap left by the previous sessions; the design itself follows Accepted ADR-0002 and was not back-filled from code.
