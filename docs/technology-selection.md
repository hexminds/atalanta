---
title: Technology Selection
doc_id: TECH
version: 0.5
status: Accepted
owner: funnyddq
last_reviewed: 2027-01-01
category: design
source_of_truth: true
---

# Technology Selection

> This file is the **single source of truth for language, toolchain and deferred choices**. A decision made here binds until an `Accepted` ADR changes it.

**Writing principles (ADR-0047)**: every key technical choice records the four elements — **background and problem**, **alternative comparison**, **conclusion and rationale**, and **complete positive/negative code examples**. A one-line pseudo-code row or a prose summary does not satisfy the rule, and code examples discussed in an ADR are never truncated when synced here. Each ADR numbered beyond the ADR-0047 grandfather allowlist (`ADR-0001`…`ADR-0046`) must carry a `Technology-selection sync:` line referencing one of the `§4.x` records below, or an explicit `N/A` exemption with a reason; `tools/check_docs.py` enforces this.

## 1. Decisions

| Concern | Choice | Reason |
| --- | --- | --- |
| Kernel language | Matum | Self-hosting systems language; targets x86 real-mode and CRT-free x86-64; has inline assembly and OS primitives. |
| Assembler / linker | Tatum | x86 assembler and linker producing flat `bin`, MBR and loadable images; no external toolchain needed. |
| Tatum assembly frontend | `lang` | The only Tatum frontend this project uses. Every `tatum` invocation passes `--frontend=lang`; the `preproc` and `asm` frontends are not used. |
| Host build driver | `matumc` + `tatum` / `tatum-link`, driven by `tools/build_os.py` | Single cross-platform entry point; deterministic output. |
| Host scripting | Python 3 standard library only | Documentation gates and generators stay dependency-free (INV-05). |
| Documentation site generator | VitePress (Node.js) | Optional derived view of `docs/`; build-isolated from the kernel build and the Python gates (ADR-0005). |
| Emulator (test only) | Bochs | Boot the image and assert a known post-boot state over `0xE9` and COM1 (ADR-0002); a test-time external tool, not a runtime dependency. |
| Test runner (host) | CTest until the kernel build owns its own runner | The document gates are already registered as CTest cases; the kernel boot smoke test is registered beside them. |

## 2. Explicitly not used

| Choice | Reason |
| --- | --- |
| C11 / CMake as the kernel build | Removed; the former C11 CLI scaffold was superseded by Matum + Tatum and has been deleted (ADR-0002). |
| A hosted libc in the kernel | The kernel links nothing external (INV-05). |
| A dynamic or interpreted runtime | The kernel is a static, self-contained image. |

## 3. Deferred items

| Item | Reason to defer |
| --- | --- |
| Sanitizer and fuzz targets | Meaningful once the kernel has a non-trivial input or memory surface. |
| A boot-time debugger protocol | Useful after interrupts and the console exist; a Tatum-side debugger already exists and may be reused. |

A deferred item is introduced only with an `Accepted` ADR; it never appears in code first.

## 4. ADR sync records

Four-elements records written at the `Proposed` -> `Accepted` moment (ADR-0047 layer 2). One `### 4.x` subsection per ADR; implementation close-out backfills final diagnostics, boundary differences and regression case paths.

### 4.1 Incremental technology-selection gate in `check_docs.py` (ADR-0047, TC-072)

**Background and problem**: the 2027-01-01 `matum` handoff requires that ADR discussion context (background, alternatives, trade-offs, full examples) is never lost between the ADR and the selection document. Before this record, `docs/technology-selection.md` held only three decision tables and nothing forced a new ADR to write its context here, so the context existed only in the ADR prose and could silently drift or disappear.

**Alternatives**: (a) enforce the rule retroactively on `ADR-0001`…`ADR-0046` — rejected, historical Accepted ADRs stay untouched; (b) document-only rule with no automation — rejected, the handoff's core requirement is automated leak prevention; (c) a standalone gate script — rejected, it duplicates the `check_docs.py` entry point, its `verify.py`/CTest/CI wiring and breaks the single-gate topology (ADR-0047 §4).

**Conclusion and rationale**: extend `tools/check_docs.py` with a grandfathered incremental gate (`ADR-0001`…`ADR-0046` allowlist). Every ADR beyond the allowlist must carry a `Technology-selection sync:` line — either a `§4.x` reference resolved against this document or an explicit `N/A` with a reason for governance/license ADRs — and the referenced section must carry the four element markers plus at least 2 fenced code blocks. Rationale: one stdlib script keeps INV-05, reuses the existing selftest fixture machinery, and the allowlist keeps historical records immutable.

Complete positive example — a technical ADR that passes the gate:

```markdown
Technology-selection sync: docs/technology-selection.md §4.1
```

Complete negative examples — all rejected by the gate:

```markdown
Technology-selection sync: N/A
Technology-selection sync: docs/technology-selection.md §9.99
```

The first negative has no reason after `N/A`; the second references a section that does not exist in this document. A referenced section with fewer than 2 fenced code blocks, or missing one of the background/alternatives/rationale/examples markers, is also an error.
