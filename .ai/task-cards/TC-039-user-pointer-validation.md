---
card_id: TC-039
title: Validate user strings in the putstr syscall
level: L2
status: Done
owner: funnyddq
created: 2026-12-25
related_adr: [ADR-0037]
related_inv: [INV-05, INV-07, INV-08]
---

# TC-039 Validate user strings in the putstr syscall

## Goal

After owner approval, `putstr` returns a documented result for invalid or unterminated user strings and emits no partial output on failure.

## Basis

- Specification: ADR-0034 through ADR-0036 establish the privilege boundary and syscall entry.
- Decision: ADR-0037 is `Accepted` by the owner.
- Related invariant: INV-05, INV-07 and INV-08.

## Change Level and Rationale

L2 because the syscall error behavior and string limit define a public kernel/user ABI contract.

## Design Proposal (mandatory before coding)

1. **Change points and files**: `kernel/kernel.mtm` adds a bounded user-string copy and uses it in the dispatcher. `tools/build_os.py` adds boot-smoke cases. `docs/security-privacy.md` describes the approved trust boundary and remaining gaps. `docs/high-level-design.md` records the syscall contract. `docs/requirements.md` and `docs/traceability.md` record the approved acceptance criteria and coverage. `docs/testing.md` records test coverage. Status, log, handoff and generated indexes are synchronized.
2. **Approach**: Walk the current process's paging structures and verify present and user bits at every level before reading each page. Copy at most 4096 bytes including the terminator into kernel-owned storage. Reject overflow and invalid pages before printing. Return the proposed ABI result in the saved RAX for both entry paths. Establish safe buffer ownership and mapping stability before implementation.
3. **Compatibility and impact**: Existing valid strings retain their output. The proposed return values and maximum length become visible to user programs. The boot handoff remains unchanged. Regenerate the kernel image Golden hash and generated indexes using their generators.
4. **Rejected alternatives and why**: Checking only the first address misses page crossings. Streaming output can emit a prefix before encountering an invalid page. A length-bearing syscall changes the existing argument contract.
5. **Verification method**: Add `putstr_validation` boot-smoke coverage for valid strings, a page crossing, supervisor-only and unmapped addresses, overflow, and a missing terminator. Expected results follow the proposed ADR's error values and bound, with independently constructed page mappings. Check that rejected calls produce no string output.

## Files Allowed to Change (whitelist)

- `kernel/kernel.mtm`, `tools/build_os.py`
- `tools/golden-images.sha256` and regenerated Golden images
- `docs/security-privacy.md`, `docs/high-level-design.md`, `docs/requirements.md`, `docs/traceability.md`, `docs/testing.md`
- `docs/development-status.md`, `docs/development-log.md`, `docs/adr/0037-user-pointer-validation.md`, `docs/adr/README.md`
- `.ai/task-cards/TC-039-user-pointer-validation.md`, `.ai/sessions/SESSION-*.md`, `.ai/handoff-practices.md`, `.ai/bug-log.md`
- Generated `.ai/task-cards/INDEX.md`, `.ai/sessions/INDEX.md`, `docs/context-map.md` via their generators

## Explicitly Forbidden

- Implementation before ADR acceptance and card confirmation.
- Changes to the boot handoff, unrelated syscall behavior, or third-party dependencies.
- Hand-editing generated artifacts or Golden values.

## Test Plan

- Add a failing `putstr_validation` boot-smoke case before implementation.
- Record the red command and failure count, then the green command and pass count.
- Run module tests and the boot smoke test per the kernel logic verification row, plus Golden verification after regeneration.

## Acceptance

- [x] ADR accepted and card confirmed by the owner
- [x] Red and green evidence recorded
- [x] Module tests and boot smoke test pass
- [x] Golden and generated artifacts regenerated and checked
- [x] Controlled documents synchronized and versioned

## Documents to Sync

- [x] Status and development log
- [x] Security, design, requirements, traceability and testing

## Actual Changes / Deviations (fill in when done)

The current security document denies a user/privilege boundary, while accepted ADR-0034 and ADR-0035 establish one. ADR-0036 adds the syscall path. The accepted ADRs have priority for decisions, but the conflict requires an owner decision under AGENTS.md §10. Recommend accepting the proposed contract and authorizing the security document correction with implementation. No implementation has begun.

The owner accepted ADR-0037 and confirmed this card. The dispatcher now copies from validated user pages to a kernel buffer and returns the documented result. The shared buffer is protected by the interrupt-masked single-core entry paths. The security description and FR-33 are synchronized.

The red boot run had 37 passed and 1 failed at `putstr_validation` with the copy stub. The final `--check-golden` run passed 39 checks with 0 failures. Debug and Release each passed 6 CTest cases. The floppy Golden was regenerated; the root hash is unchanged.
