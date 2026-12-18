---
title: Testing Strategy
doc_id: TESTING
version: 0.2
status: Accepted
owner: funnyddq
last_reviewed: 2026-12-18
category: quality
source_of_truth: true
---

# Testing Strategy

> This file is the **single source of truth for test strategy and the verification matrix**. The process that surrounds it is in [`process/tdd-policy.md`](process/tdd-policy.md) and [`process/definition-of-done.md`](process/definition-of-done.md).

## 1. Strategy

- Tests describe behavior; they are not a snapshot of the implementation.
- The expected value comes from the specification, a manual derivation or an external reference — never from the implementation under test.
- A kernel behavior is verified in the cheapest environment that exercises it: pure Matum logic in a host unit test, machine state in the emulator boot smoke test.

### 1.1 Verification matrix

| Change type | Mandatory verification besides the build |
| --- | --- |
| Documentation / comments only | `check_docs.py`, `gen_test_docs.py --check`, `doc_version.py --check`; no build or ctest |
| Kernel logic (pure Matum) | Failing test first + module tests + boot smoke test |
| Bootloader / boot chain | Boot smoke test reaches the kernel entry |
| Console driver (clear/write) | Console contract tests + boot smoke test |
| Adding or modifying CTest cases | Register in CMake + add a `test-cases.cmake` entry + regenerate `docs/test-cases.md` |
| Generated artifacts | Regenerate + the matching `--check` |
| Build configuration | Clean build in Debug and Release on at least one platform |

Changing tests, generated artifacts or configuration is not a documentation-only change.

## 2. Gates

| Gate | Command | CTest name |
| --- | --- | --- |
| Document framework | `python tests/check_docs.py --selftest` | `check_docs` |
| Test-case documentation sync | `python tests/gen_test_docs.py --check` | `test_docs_sync` |
| Document version lock | `python tests/doc_version.py --check` | `doc_version_check` |
| `.ai` index sync | `python tools/gen_ai_index.py --check` | `ai_index_check` |
| Context budgets | `python tools/check_context_budget.py` | `context_budget` |
| Context map sync | `python tools/gen_context_map.py --check` | `context_map_check` |
| Source formatting | `python tools/format.py --check` | `format_check` |

`format_check` reports SKIP 2 when the configured formatter is not installed; the commit hook treats that as a failure so formatting is never silently skipped.

## 3. Tests

| Test | Covers |
| --- | --- |
| Console contract tests | `clear` and `write` against a model framebuffer; normal and edge cases |
| Boot smoke test | Boot `atalanta.img` in QEMU; assert the console shows the expected output |
| Deterministic-build check | Byte-compare two builds of the same sources |

Each host test prints `N checks, M failures`; a non-zero exit code means failure. New behavior needs at least one normal-path and one error-path case.

## 4. External dependencies

The kernel links nothing external (INV-05). QEMU is the only test-time external tool; a boot smoke test that needs an absent QEMU exits 77 (SKIP) and says why. SKIP is not a pass.

## 5. Golden policy

The deterministic-build check compares the boot image byte-for-byte against the same sources rebuilt, not against a hand-kept blob. A Golden image, when introduced, is a checked-in expected output updated only when the behavior change is intended, and recorded in the same commit.

## 6. Test data

Test data lives beside the test that consumes it and is read-only. Generated test data is produced at run time in the build directory.

## 7. Forbidden practices

- Using the implementation's own output as the expected value.
- Changing an assertion, deleting a case or skipping a suite to make a run green.
- Reporting a test as run when it was not.
- Treating SKIP 77 as success.

## 8. Reporting

Test reports follow [`process/definition-of-done.md`](process/definition-of-done.md) §7 and contain measured numbers: pass count, fail count and any SKIP with its reason.
