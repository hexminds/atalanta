---
title: "Cross-host byte-identity: unify on the MASM backend and Tatum win64"
adr_id: ADR-0031
version: 0.2
status: Rejected
owner: funnyddq
last_reviewed: 2026-12-27
deciders: funnyddq
date: 2026-12-23
category: adr
source_of_truth: false
---

# ADR-0031 Cross-host byte-identity: unify on the MASM backend and Tatum win64

## Rejection note (2026-12-27)

**Rejected.** Sibling Matum accepted its ADR-0040 ("Linux C11 前端支持 x64-freestanding ELF64 目标"), which routes Linux `x64-freestanding` through Tatum's native `#` dialect and `-f elf64` (ELF64, SysV AMD64 ABI) instead of the MASM backend and `-f win64` proposed here. Matum ADR-0040 explicitly declines "POSIX 主机生成 MASM/COFF64" and states that determinism constrains repeated compilation of the **same target platform**, not byte-identity between MASM/COFF64 and ELF64.

Consequences of this rejection:

- **Cross-host byte-identity (NFR-04, roadmap P29) is dropped**; the three-host byte-identical CI matrix is cancelled.
- **Determinism is retained and unchanged**: `INV-08` and `NFR-01` still require the same sources to produce a byte-identical image across repeated builds on the same host (verified on Windows). The requirement that recompiling the same sources yields a consistent image ("再次编译出来的产物结果一致") is satisfied by `INV-08`/`NFR-01`, not by cross-host byte-identity.
- `NFR-04` stays `Deferred`; the Linux host now targets ELF64/SysV per Matum ADR-0040, so its image legitimately differs from the Windows COFF64 image.

## 1. Context

ADR-0003 deferred NFR-04 (same sources build the same image on Windows / Linux / macOS) because Matum's `x64-freestanding` target was implemented only on a Windows host, and it framed the un-defer condition as "porting `x64-freestanding` to Linux and macOS". A field check on the Ubuntu host (192.168.138.128, project at `~/src/hexminds`) re-examined what that port actually requires and found it smaller than ADR-0003 assumed.

- The assembler behind `x64-freestanding` is Tatum itself, not a platform-specific assembler: the Windows implementation routes freestanding code to the MASM backend and invokes `tatum --syntax=masm -f win64`. Tatum already builds on Linux (both `build/` and `build-release/` exist; the release binary is at `build-release/bin/Release/tatum`).
- The MASM backend emits deterministic assembly text from the IR, independent of the host. Cross-host byte-identity is therefore reachable by routing every host through the same MASM backend and the same Tatum `win64` object format, not by making the GAS backend emit bytes identical to the MASM backend.
- The actual gaps are small and enumerable: three Matum-side items (compile on Linux, route freestanding to the MASM backend on every host, implement the Tatum invocation on Linux) and one Atalanta-side item (the build driver's toolchain resolution).

This decision records the strategy and the split of work. It does not yet change NFR-04's `Deferred` status, which stays until the Matum side lands (review trigger below).

## 2. Decision

1. **Strategy.** Cross-host byte-identity is achieved by unifying all hosts on the MASM backend plus Tatum `--syntax=masm -f win64`. The GAS backend is not a parity target and is left as-is.
2. **Matum-side gaps (external dependency, handled in the Matum repository).** M1: make matumc compile on Linux (POSIX `strdup` declaration). M2: route `--target=x64-freestanding` to the MASM backend regardless of host (today the Linux codegen selection returns GAS). M3: implement `platform_assemble_freestanding` on Linux by invoking Tatum `--syntax=masm -f win64`, mirroring the Windows implementation.
3. **Atalanta-side gap (this repository).** Extend `tools/build_os.py` toolchain resolution with the extension-less sibling layouts the Linux/macOS builds produce: `../matum/build/matumc`, `../matum/build-release/matumc`, `../tatum/build-release/bin/Release/tatum`, `../tatum/build-release/bin/Release/tatum-link`, and the `../tatum/build/bin/Debug/` counterparts. The Linux layout keeps the `bin/<Config>/` directory and drops only the `.exe` extension (verified on the Ubuntu host).
4. **Acceptance.** A Linux `tools/build_os.py --build-only --check-golden` (or `--out DIR` + sha256) must equal the Windows golden hashes in `tools/golden-images.sha256`. The `--build-only` path already skips Bochs when it is absent and is the NFR-04 verifier.
5. **Residual risk.** Tatum's COFF emission must be byte-stable across hosts. This is verified empirically by the hash comparison, not assumed.
6. **Phasing.** (A) this ADR plus the Atalanta build-driver task card; (B) Matum M1-M3; (C) run the Linux build and compare against the Windows golden; (D) flip NFR-04 and widen INV-08 back to cross-host byte-identity.

## 3. Consequences

Positive:

- NFR-04 becomes reachable without GAS/MASM byte-parity, because a single code generator and a single object format serve every host.
- The un-defer condition in ADR-0003 becomes concrete and small, instead of an open-ended "port the target".

Negative and accepted trade-offs:

- Cross-host byte-identity remains unverified until Matum M1-M3 land; this ADR does not move NFR-04 off `Deferred`.
- The build driver gains a second host-layout resolution for the same three tools, which must be kept in sync with how Matum and Tatum lay out their binaries.

Obligations created by this decision:

- Update the ADR-0003 review trigger to point at this ADR's phasing.
- When phasing step C passes, update `charter.md` INV-08, `requirements.md` NFR-04 / FR-01, `traceability.md`, `high-level-design.md` section 7 and `operations.md` section 2 to restore the cross-host claim, and add a Linux CI build job.
- Keep the GAS backend untouched and not part of any parity guarantee.

## 4. Alternatives considered

| Alternative | Why it was rejected |
| --- | --- |
| Make the GAS backend emit bytes identical to the MASM backend | Two independent code generators must agree byte-for-byte; expensive and fragile when Tatum can emit `win64` on every host. |
| Wait for a full Matum Linux port before committing to any strategy | Leaves NFR-04's un-defer condition vague; the field check shows the port is small and enumerable. |
| Drop the cross-host goal | ADR-0003 already kept it as a later goal; NFR-04 stays `Deferred`, not removed. |
| Switch the boot/kernel images to a host-independent custom linker format | Out of scope; the boot contract and Tatum `win64` path already produce a deterministic image. |

## 5. Review triggers

Revisit when Matum M1-M3 land (then NFR-04 returns to `In progress` and this ADR is re-confirmed), and again when a Linux build matches the Windows golden (then NFR-04 becomes `Implemented` and INV-08 is widened back to cross-host byte-identity).
