---
title: Risk Register
doc_id: PLAN-RISKS
version: 0.5
status: Accepted
owner: funnyddq
last_reviewed: 2026-12-25
category: plan
source_of_truth: true
---

# Risk Register

> Risks are reviewed when a batch touches a related area. State values: `Active`, `Mitigated`, `Closed`. New risks are appended; identifiers are never reused.

| ID | Risk | Impact | Mitigation | State |
| --- | --- | --- | --- | --- |
| RISK-01 | The process overhead discourages small fixes, so work happens without cards and drifts from the documents. | Medium | Keep L0/L1 cheap; the card and gates are lightweight; review the process if it blocks an L0 fix. | Active |
| RISK-02 | Document and code drift because a gate covers only part of the framework. | High | Each rule names its gate; adding a rule adds a self-test; traceability is checked. | Active |
| RISK-03 | The superseded C11 scaffold survives into the kernel and confuses contributors about the real scope. | Medium | Closed by E1 / TC-041 (2026-12-25): the empty legacy `src/` and `include/atalanta/` directories were removed after `git ls-files src include` confirmed no tracked files; no tracked source references them. | Closed |
| RISK-04 | Matum/Tatum lack a capability the kernel needs mid-flight, stalling a task group. | High | The first kernel ADR validates the boot format and mode against the toolchains before code; gaps are recorded as an ADR, not papered over. | Active |
| RISK-05 | The boot smoke test cannot assert machine state, so a silent fault passes unnoticed. | High | The smoke test asserts a known post-boot console state; a panic must be visible (INV-06). | Active |
| RISK-06 | Cross-platform determinism of the image fails only in CI, not locally. | Medium | Byte-compare the image as part of the matrix; local deterministic-build check covers the common path. | Active |
| RISK-07 | Version bumps become mechanical and stop carrying meaning. | Low | The bump rule is deliberately binary; `last_reviewed` records actual review. | Mitigated |
| RISK-08 | The interactive debugger adds `#BP`/`#DB` branches to the exception path and patches kernel text, which can destabilize exception handling or drift the golden bytes. | Medium | Only vectors 1 and 3 divert to the monitor; panic/guard vectors keep the ADR-0004 path and the existing 12 boot checks run unchanged; memory commands range-check before dereference; the golden floppy hash is regenerated in the same batch (ADR-0011). | Active |
| RISK-09 | The persistent root disk outlives fixture or format changes, so an interactive `--persist` run sees stale content that no longer matches `tools/fat32_format.py`, or a second concurrent instance fails on the locked image. | Medium | The size check rejects truncated/corrupt disks with a delete-to-reformat message; operations and getting-started document deletion as the reset; the smoke test and golden checks keep using per-boot copies; review trigger in ADR-0012 §5. | Active |

## Review rules

1. A batch that changes a risk's trigger or mitigation updates the row in the same batch.
2. A risk that has not been relevant for two phases is either closed with a reason or kept `Active` with an explanation.
3. The register is not a task list; concrete work is tracked in the roadmap and task cards.
