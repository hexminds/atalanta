---
card_id: TC-001
title: Bootstrap the Atalanta project (kernel target)
level: L1
status: Done
owner: funnyddq
created: 2026-12-18
related_adr: [ADR-0001]
related_inv: [INV-01, INV-02, INV-05, INV-07]
---

# TC-001 Bootstrap the Atalanta project (kernel target)

## Goal

Create the durable foundation for a Matum+Tatum x86 kernel: a controlled documentation framework, task cards and handoffs, and gates that fail when the framework drifts. A temporary C11 scaffold kept the framework verifiable end to end and is superseded by the kernel target.

## Basis

- Specification clause: [`docs/charter.md`](../../docs/charter.md) §2 and §5
- Design section: [`docs/high-level-design.md`](../../docs/high-level-design.md) §1–§3
- ADR: [`ADR-0001`](../../docs/adr/0001-document-driven-development.md) (Accepted)
- Upstream plan item: [`docs/plan/roadmap.md`](../../docs/plan/roadmap.md) P1

## Change Level and Rationale

L1: this establishes the internal project structure and the framework later L2 changes use; ADR-0001 records the decision to adopt that framework.

## Design Proposal

1. **Change points and files**: create the root governance files, `docs/` framework, `docs/process/`, `docs/adr/`, `docs/plan/`, `.ai/`, `src/`, `tests/`, `tools/`, `.githooks/` and `.github/`.
2. **Approach**: the durable parts are the documentation framework, the `.ai` runtime and the Python 3 standard-library gates registered as CTest cases; generated documents come from generators with `--check`. The C11 build (`atalanta_core` + `atalanta`) was the temporary harness that made the framework verifiable and is superseded by the kernel.
3. **Compatibility and impact**: greenfield, so no existing bytes or contracts are affected. The kernel contract (bootloader→kernel handoff, INV-07) is defined later by the first kernel ADR.
4. **Rejected alternatives and why**: a code-only repository without gates was rejected because the framework would depend on discipline alone (ADR-0001); an immediate kernel build was rejected because the toolchain and boot image format require the first kernel ADR first.
5. **Verification method**: the document gates check the framework itself; `test_core` and `test_opts` checked the temporary scaffold against values derived from the then-CLI contract.

## Files Allowed to Change (whitelist)

- Repository root configuration and front-door files
- `docs/**`, `.ai/**`, `src/**`, `tests/**`, `tools/**`, `.githooks/**`, `.github/**`

## Explicitly Forbidden

- Any kernel implementation beyond the approved plan (the first kernel ADR is a prerequisite)
- Hand-edited generated artifacts (see `AGENTS.md` §8)
- Third-party dependencies (INV-05)

## Test Plan

- Tests added: `tests/unit/test_core.c`, `tests/unit/test_opts.c` (temporary scaffold)
- Red-phase command and expected failure: build with stub functions, then `ctest -R "test_core|test_opts"` reports failed assertions
- Failure paths: buffer overflow, missing name, unknown option, extra argument

## Acceptance

- [x] Red phase observed and recorded
- [x] Green phase observed and recorded
- [x] Verification row from `AGENTS.md` §2.2 applied (the then-current core code and CLI rows)
- [x] Generated artifacts regenerated and checked
- [x] Controlled documents bumped once
- [x] Commit message carries a type prefix and an anchor (commit is deferred; user has not authorized one)
- [x] No new compiler warnings

## Documents to Sync

- [x] `docs/development-status.md`
- [x] `docs/development-log.md`
- [x] Design/specification sections and traceability rows

## Actual Changes / Deviations

- Created the whole scaffold. The temporary C11 CLI was limited to `--help`, `--version` and the placeholder `greet` command so the contract is testable end to end.
- Red evidence: with stub implementations, `test_core` and `test_opts` failed their assertions; the exact counts are recorded in the session handoff.
- Green evidence: the full Debug and Release CTest suites pass; the document gates pass.
- Deviation: on 2026-12-18 the project was re-targeted from the C11 CLI to a Matum+Tatum kernel. The durable framework (docs, `.ai`, gates) is retained; the C11 scaffold is superseded and awaits owner authorization for removal.
