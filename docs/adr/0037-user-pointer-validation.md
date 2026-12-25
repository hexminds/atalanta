---
title: User pointer validation for putstr
adr_id: ADR-0037
version: 0.2
status: Accepted
owner: funnyddq
last_reviewed: 2026-12-25
deciders: funnyddq
date: 2026-12-25
category: adr
source_of_truth: false
---

# ADR-0037 User pointer validation for putstr

## 1. Context

ADR-0034 through ADR-0036 introduced user mode, private user mappings and the syscall entry. The current `putstr` dispatcher passes the user address directly to `kputs`, which reads until a NUL byte. An invalid address or an unterminated string can therefore cause a kernel read outside the caller's user mappings. The security document still describes a kernel without a privilege boundary. The owner approved the validation contract before implementation.

## 2. Decision

Validate and copy the entire string from the current process's user mappings before emitting it. Check that each page is present and user-accessible at every paging level, and restrict addresses to the process's permitted user range. Reject address arithmetic overflow and stop at a maximum of 4096 bytes including the NUL terminator.

Return zero for success and a negative value represented in the 64-bit return register for failure. Use -14 for an invalid address and -36 when no NUL occurs within the limit. Emit no bytes on failure. Apply the same behavior to the syscall and interrupt entry paths. The owner approved these ABI values and the bound.

The current single-core syscall path must prevent a mapping change during validation and copying. Verify this property against the entry and scheduler code before implementation. The copy buffer must have kernel-owned storage and its lifetime must be safe across scheduling and nested entry.

## 3. Consequences

Invalid user pointers cannot cause an unchecked kernel string read through `putstr`. The bound and error values become part of the kernel/user ABI and require documentation and tests. A bounded kernel buffer consumes memory and introduces a copy for each successful call.

Update the security boundary description, syscall contract and tests together after acceptance. Boot handoff registers remain unchanged. Regenerate the floppy Golden hash if the kernel image changes.

## 4. Alternatives considered

| Alternative | Reason |
| --- | --- |
| Validate only the starting address | A string can cross into an unmapped or supervisor-only page. |
| Print while validating | A later invalid page would leave partial output. |
| Require a caller-supplied length | Changes the syscall arguments and existing callers. |

## 5. Review triggers

Revisit when address-space mappings can change concurrently, multiple CPUs are supported, or a length-bearing output syscall is introduced.
