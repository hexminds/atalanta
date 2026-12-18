---
title: Documentation site with VitePress (optional derived view)
adr_id: ADR-0005
version: 0.1
status: Accepted
owner: funnyddq
last_reviewed: 2026-12-18
deciders: funnyddq
date: 2026-12-18
category: adr
source_of_truth: true
---

# ADR-0005 Documentation site with VitePress (optional derived view)

## 1. Context

P3 lists a "Documentation site" item ([`../plan/roadmap.md`](../plan/roadmap.md) §3) whose trigger — "the document count makes reading in the repository impractical" — the owner now judges met: the repository carries 35 controlled documents spread across `docs/`, `docs/plan/`, `docs/process/` and `docs/adr/`, navigated today only through [`../context-map.md`](../context-map.md) and [`../index.md`](../index.md). The owner has explicitly asked to build the documentation center with **VitePress**.

This request collides with the current dependency boundary. [`../charter.md`](../charter.md) §3 non-goal #4 states "no third-party runtime dependency: the kernel links nothing external; the host build depends only on Matum, Tatum and the Python 3 standard library", and §5 INV-05 repeats "scripts only on the Python 3 standard library". VitePress requires a Node.js runtime and npm packages, which are outside that boundary. This is therefore an L3 change ([`../process/change-control.md`](../process/change-control.md) §1: non-goals and architecture invariants), needing an ADR plus explicit owner approval, and an honest explanation of why the exception is worthwhile.

## 2. Decision

1. **Adopt VitePress as the documentation-site generator**, rendering the `docs/**` Markdown into a static site — a *derived view*, never a source of truth. The authoritative content remains the Markdown files themselves.
2. **Isolate the Node.js dependency from the kernel build.** VitePress and Node.js never enter `tools/build_os.py`, the deterministic image, or the boot smoke test. The site is built by a separate, optional command; a missing Node environment skips the site build without affecting the kernel image.
3. **Keep the documentation gates on Python stdlib.** `check_docs.py`, `doc_version.py`, `gen_ai_index.py`, `gen_context_map.py`, `gen_test_docs.py` and `check_context_budget.py` stay dependency-free (INV-05); none of them requires Node.
4. **Keep site output out of the image and out of the truth path.** Generated site files (e.g. `docs/.vitepress/dist/`) are derived artifacts, git-ignored where appropriate, and never registered as controlled documents.
5. **Narrow INV-05 and non-goal #4 to this one documented exception**, updating the wording as follows (charter §5 and §3):
   - INV-05 becomes: "The kernel links no third-party runtime; the host build depends only on Matum + Tatum and gate/build scripts only on the Python 3 standard library; the documentation site (an optional derived view of `docs/`) may use VitePress on Node.js, isolated from the kernel build."
   - Non-goal #4 gains: "The documentation site is an optional derived view and is exempt from this rule (ADR-0005)."

## 3. Consequences

Positive:

- A browsable, searchable documentation center improves the P3 reading experience without changing any source-of-truth document.
- The site is purely derived, so the document-driven-development workflow (spec → design → code → gate → handoff) is unchanged.

Negative and accepted trade-offs:

- Node.js + npm become a new host dependency for the optional site build, relaxing the literal wording of INV-05 for this one case.
- A `package.json` and a lockfile must be maintained, and CI or local builds gain an optional Node step.
- Site build failures must never block the kernel build or the document gates.

Obligations created by this decision:

- Update [`../charter.md`](../charter.md) §3 non-goal #4 and §5 INV-05 to the narrowed wording above.
- Add a "Documentation site generator: VitePress (Node.js, optional, build-isolated)" row to [`../technology-selection.md`](../technology-selection.md) §1.
- Register the site directory and its derived-output status in [`../index.md`](../index.md).
- Mark the P3 "Documentation site" item accordingly in [`../plan/roadmap.md`](../plan/roadmap.md).
- Create the site configuration (`docs/.vitepress/`, `package.json`, a nav/sidebar mapping over `docs/**`) and a task card (TC-005).

## 4. Alternatives considered

| Alternative | Why it was rejected |
| --- | --- |
| Python-standard-library static site generator | Zero dependencies and INV-05-clean, but lacks the search, theme and dev-server experience the owner wants; the owner explicitly selected VitePress. |
| MkDocs (Python) | Still needs pip third-party packages (a Markdown library and theme), which also break the stdlib boundary, and its ecosystem is heavier than VitePress for this project. |
| Docusaurus (Node) | Same Node dependency but a larger footprint; VitePress is lighter and Vite-based. |
| No site; keep navigating via `context-map.md` | The owner asked for a site, and P3 already lists the Documentation site item. |

## 5. Review triggers

- Revisit if the Node/VitePress dependency becomes a maintenance burden or the document count drops back to a size that is practical to read in the repository.
- Revisit if Matum or Tatum grows a documentation-rendering capability; then re-evaluate migrating off VitePress.
