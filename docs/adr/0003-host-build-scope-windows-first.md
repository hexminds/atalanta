---
title: "Host build scope: Windows-first with Linux/macOS deferred"
adr_id: ADR-0003
version: 0.2
status: Accepted
owner: funnyddq
last_reviewed: 2026-12-18
deciders: funnyddq
date: 2026-12-18
category: adr
source_of_truth: true
---

# ADR-0003 Host build scope: Windows-first with Linux/macOS deferred

## 1. Context

INV-08 stated "the same sources produce a byte-identical image on Windows / Linux / macOS", and FR-01 / NFR-01 / NFR-04 repeated the three-host claim. The toolchain makes that claim unreachable today: Matum's `x64-freestanding` target is implemented only on a Windows host (`src/platform/linux/platform_linux.c` errors out on Linux), while Tatum builds on any CMake host. The project is an x64 kernel; the host OS is a build-time concern, not a target-architecture concern.

Claiming three-host byte-identity in the invariants and an `Implemented`/`In progress` requirement while the CI matrix cannot build the image on Linux/macOS is dishonest. The owner decided to keep the Linux/macOS host support as a later goal (not delete it) and to land the Windows host build first.

## 2. Decision

1. **INV-08 is re-scoped** from "byte-identical on Windows / Linux / macOS" to "the same sources produce a byte-identical image across repeated builds". The verifier is the deterministic build (`tools/build_os.py` prints a sha256 on every build) plus a CI byte-compare of two consecutive builds.
2. **FR-01** now names **Windows as the current host** and defers Linux/macOS to NFR-04.
3. **NFR-01** drops the cross-platform clause; cross-host byte-identity belongs to NFR-04 alone.
4. **NFR-04** (same sources build the same image on all three hosts) is marked **Deferred**, not `In progress`: the Windows host is implemented, Linux/macOS wait on the Matum `x64-freestanding` port.
5. **CI** gains a `build-image` job on `windows-latest` that clones the sibling `matum`/`tatum` toolchain, builds it, builds the image twice and asserts the two images are byte-identical. The three-platform document-gate matrix is unchanged.

## 3. Consequences

Positive:

- The invariants and requirements now describe exactly what the project can verify, so a CI failure is a real regression and never a false alarm from an unreachable matrix.
- The byte-identical guarantee is anchored to a concrete, runnable check (`--out DIR` + sha256) instead of an aspirational three-host claim.

Negative and accepted trade-offs:

- Cross-host byte-identity is no longer a binding invariant until the Matum port lands; a Linux/macOS build is therefore unverifiable in the meantime.
- The Windows-only CI build cannot catch a regression that is specific to a future Linux/macOS port.

Obligations created by this decision:

- [`../charter.md`](../charter.md) INV-08 and the deterministic-build success metric are rewritten.
- [`../requirements.md`](../requirements.md) FR-01 / NFR-01 / NFR-04 and [`../traceability.md`](../traceability.md) NFR-04 are updated.
- [`../high-level-design.md`](../high-level-design.md) §7 and [`../operations.md`](../operations.md) §2 drop the three-host claim and document the Windows-first build.
- [`../security-privacy.md`](../security-privacy.md) T-03/T-04 mitigations are updated.

## 4. Alternatives considered

| Alternative | Why it was rejected |
| --- | --- |
| Keep the three-host INV-08 claim | It is not reachable today (Matum `x64-freestanding` is Windows-only); the CI would be unable to verify it. |
| Delete the Linux/macOS host target entirely | The owner chose to keep it as a later goal; NFR-04 stays as `Deferred` rather than removed. |
| Build Linux/macOS hosts now | Requires porting Matum's `x64-freestanding` target to those hosts first; out of scope for this batch. |

## 5. Review triggers

Revisit when Matum's `x64-freestanding` target is ported to Linux and macOS; at that point NFR-04 returns to `In progress` and INV-08 may be widened back to cross-host byte-identity.
