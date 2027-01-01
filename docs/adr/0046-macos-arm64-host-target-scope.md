---
title: macOS arm64 (Apple Silicon) host target scope
adr_id: ADR-0046
version: 0.1
status: Proposed
owner: funnyddq
last_reviewed: 2027-01-01
deciders: funnyddq
date: 2027-01-01
category: adr
source_of_truth: false
---

# ADR-0046 macOS arm64 (Apple Silicon) host target scope

> **Draft proposal only.** `status: Proposed` does not bind until the owner accepts it. No requirement, platform scope or CI job has been changed by this ADR.

## 1. Context

`matum` revised its ADR 0054 to v0.3 on 2027-01-01, including macOS `arm64` (Apple Silicon) as a first-class hosted target: `x86_64` is delivered, `arm64` is approved and pending slice implementation, and the transition period runs `x86_64` Mach-O under Rosetta 2 on `macos-latest`. Apple Silicon is the mainstream macOS architecture and the default GitHub Actions macOS runner architecture; the older Intel `x86_64` Homebrew path has shown severe installation delays (`matum` CI run `53111714483`, `brew install` 31m44s). A cross-repo handoff (`MATUM-20270101-adr-macos-arm64-support.md`) asks `atalanta` to align its platform scope wording.

`atalanta`'s current host scope is narrower:

- `ADR-0003` (`Accepted`) keeps the host build Windows-first with Linux/macOS deferred; `INV-08` was re-scoped to per-platform byte-identity across repeated builds.
- `FR-01` is `Implemented` on Windows only; `NFR-04` (cross-host byte-identity) is `Deferred` / dropped per `ADR-0031` (`Rejected`) after `Matum` ADR 0040 moved Linux to ELF64/SysV.
- `.github/workflows/ci.yml` runs CMake configure/build/CTest on `macos-latest`, but the image build and Golden byte-compare job (`build-image`) runs on `windows-latest` only.
- `tools/build_os.py` resolves extension-less Linux/macOS sibling toolchain paths (`../matum/build/matumc`, `../tatum/build-release/bin/Release/tatum`, etc.), but no native macOS arm64 `matumc` image build or CI verification exists.

Claiming macOS arm64 support today would violate INV-01 (specification, implementation and tests describe the same behavior consistently).

## 2. Decision (proposed)

1. Include **macOS `arm64` (Apple Silicon)** in `atalanta`'s approved future host target scope, aligned with `matum` `matum` ADR 0054 v0.3.
2. Label its status explicitly as **Approved in scope — pending slice implementation and native verification**; do not describe it as delivered or CI-verified.
3. Windows remains the only implemented and CI-verified host for deterministic image production (`FR-01`, `INV-08`, `ADR-0003`).
4. Rosetta 2 `x86_64` execution on `macos-latest` is a `matum` toolchain concern whose binaries `atalanta` consumes; `atalanta` adds no Rosetta 2 or Homebrew steps to its own workflow for this scope statement.
5. If accepted, sync `FR-01`, `NFR-04`, `docs/charter.md` §2, `docs/requirements.md`, `docs/operations.md` §1–§3, `docs/adr/README.md` and `docs/index.md` in the same batch (controlled documents bumped once). This ADR itself changes no code, Golden baseline or CI job.

## 3. Consequences

- Positive: four-repo platform wording stays consistent with `matum` `matum` ADR 0054 v0.3, and the handoff has a traceable decision record.
- Negative: adding an approved-but-unimplemented host scope creates a status gap that must be kept explicit until native CI evidence exists.
- What becomes harder: any future statement about macOS support must distinguish approved scope from delivered host capability.
- What must be updated on acceptance: the controlled platform documents listed in §2.5, plus receipt to `matum/.ai/inbox/` citing `ADR-0046` and the current support status.

## 4. Alternatives considered

| Alternative | Why it was rejected |
| --- | --- |
| Declare macOS arm64 out of `atalanta` host scope entirely | Breaks four-repo platform alignment with `matum` `matum` ADR 0054 v0.3 and leaves the handoff unanswered. |
| Claim macOS arm64 is already supported because `ci.yml` uses `macos-latest` | Dishonest: `macos-latest` runs only CMake/CTest; the image build and Golden check are Windows-only, and no native arm64 `matumc` verification exists (INV-01). |
| Implement native arm64 CI in this batch | Requires `matum` to ship an arm64 `x64-freestanding` `matumc` first; out of scope for a scope-statement ADR. |

## 5. Review triggers

Revisit when `matum` ships a native macOS arm64 `matumc` (`x64-freestanding`) and `atalanta` passes a `macos-latest` arm64 image build plus Golden/boot verification; at that point `FR-01` and `NFR-04` may be updated from deferred scope to implemented capability. Also revisit if `matum` changes its ADR 0054 again.
