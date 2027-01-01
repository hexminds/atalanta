---
card_id: TC-005
title: Documentation site with VitePress plus a build/Bochs/run getting-started guide
level: L3
status: Done
owner: funnyddq
created: 2026-12-18
related_adr: [ADR-0005]
related_inv: [INV-05]
---

# TC-005 Documentation site with VitePress plus a build/Bochs/run getting-started guide

## Goal

The `docs/**` Markdown becomes browsable through a VitePress static site (an optional, build-isolated derived view), and a new `docs/getting-started.md` guide explains how to compile Atalanta, configure Bochs and boot the image. The kernel build path and the documentation gates are untouched.

## Basis

- Decision: [`docs/adr/0005-documentation-site-vitepress.md`](../../docs/adr/0005-documentation-site-vitepress.md) (Accepted, L3)
- Invariant narrowed: INV-05 (charter §5) gains the documentation-site exception
- Upstream plan: [`docs/plan/roadmap.md`](../../docs/plan/roadmap.md) §3, "Documentation site" item

## Change Level and Rationale

L3. Introducing VitePress adds a Node.js host dependency, which touches non-goal #4 and INV-05 in [`docs/charter.md`](../../docs/charter.md). The exception is scoped to the documentation site and never enters the kernel build.

## Design Proposal (mandatory before coding)

1. **Change points and files**: root `package.json` (VitePress dependency + `docs:dev`/`docs:build` scripts), `docs/.vitepress/config.mjs` (site config, nav and sidebar over `docs/**`), `docs/getting-started.md` (the new guide), `docs/charter.md`, `docs/technology-selection.md`, `docs/index.md`, `docs/plan/roadmap.md`, `docs/development-status.md`, `docs/development-log.md`, `.gitignore`.
2. **Approach**: VitePress serves `docs/` as its content root with a hand-written nav/sidebar that maps the baseline, decision, plan and process documents; the guide reuses the single source of truth in `operations.md` and the facts encoded in `tools/build_os.py` (geometry `cylinders=20, heads=16, spt=63`, COM1, `0xE9` port), citing rather than duplicating them.
3. **Compatibility and impact**: no change to `tools/build_os.py`, the deterministic image, or the boot smoke test; site output (`docs/.vitepress/dist/`, `node_modules/`) is derived and git-ignored; INV-05 wording is narrowed in charter §5 and non-goal #4.
4. **Rejected alternatives and why**: Python-stdlib generator, MkDocs, Docusaurus and "no site" — all rejected in ADR-0005 §4.
5. **Verification method**: `npm run docs:build` completes and emits the static site; the full document gate set (`check_docs.py`, `doc_version.py --check`, the `--check` generators) stays green; the guide is registered in `docs/index.md` §1.

## Files Allowed to Change (whitelist)

- `package.json`, `package-lock.json`
- `docs/.vitepress/**`
- `docs/getting-started.md`
- `docs/charter.md`, `docs/technology-selection.md`, `docs/index.md`, `docs/plan/roadmap.md`, `docs/development-status.md`, `docs/development-log.md`
- `docs/adr/0000-template.md`, `docs/adr/0003-host-build-scope-windows-first.md` (added as a deviation to fix VitePress parsing)
- `.gitignore`

## Explicitly Forbidden

- Changing `tools/build_os.py`, `kernel/**`, `boot/**`, or the deterministic image (INV-07, INV-08)
- Making the documentation gates depend on Node (INV-05 core)
- Hand-editing generated artifacts (INV-02): `docs/context-map.md`, `docs/test-cases.md`, `.ai/*/INDEX.md`
- Registering site output as a controlled document

## Test Plan

- Tests added/modified: no code tests; the site build itself (`npm run docs:build`) is the acceptance evidence, alongside the unchanged document gates.
- Red-phase command and expected failure: not applicable to a documentation-only change; verification is green-only.
- Failure paths: a missing guide registration fails `check_docs.py`; an un-bumped controlled document fails `doc_version.py --check`; a broken sidebar link fails `npm run docs:build`.

## Acceptance

- [x] `npm run docs:build` succeeds and emits the static site from `docs/**`
- [x] `docs/getting-started.md` covers compile, Bochs configuration and boot, citing `operations.md` and `build_os.py` facts
- [x] INV-05 and non-goal #4 wording narrowed in `docs/charter.md`, with `docs/technology-selection.md` §1 updated
- [x] The guide and the site directory are registered in `docs/index.md`; the roadmap P3 item is updated
- [x] Document gates, `.ai` indexes and generated views pass with no diff

## Documents to Sync

- [x] docs/development-status.md
- [x] docs/development-log.md
- [x] docs/index.md, docs/charter.md, docs/technology-selection.md, docs/plan/roadmap.md

## Actual Changes / Deviations (fill in when done)

- Added `package.json` (`docs:dev` / `docs:build` / `docs:preview`) and `docs/.vitepress/config.mjs` (nav + sidebar, `cleanUrls`, `ignoreDeadLinks` for repository links outside the site root).
- Added `docs/getting-started.md`: prerequisites, `tools/build_os.py` build commands, the boot smoke test, an interactive Bochs `bochsrc` (`cylinders=20, heads=16, spt=63`) and troubleshooting pointers to `operations.md`.
- Narrowed INV-05 and non-goal #4 in `docs/charter.md` (0.4→0.5); added the generator row to `docs/technology-selection.md` (0.3→0.4); registered the guide and the site directory in `docs/index.md` (0.3→0.4).
- Marked the P3 "Documentation site" item done in `docs/plan/roadmap.md` (0.5→0.6); updated `docs/development-status.md` (0.7→0.8) and appended the batch to `docs/development-log.md` (0.6→0.7).
- Deviation: `docs/adr/0000-template.md` (0.1→0.2, backticked `<title>`/`<option>`/`<reason>`) and `docs/adr/0003-host-build-scope-windows-first.md` (0.1→0.2, quoted the `title:` YAML value) were edited beyond the original whitelist because VitePress parsed the raw `<...>` placeholders as HTML tags and the unquoted `:` as a YAML mapping key, failing the build. No content semantics changed.
- Ignored `node_modules/`, `docs/.vitepress/dist/` and `docs/.vitepress/cache/` in `.gitignore`.

**Verification**: `npm run docs:build` completes (1.71s); `check_docs.py`, `doc_version.py --check`, `gen_ai_index.py --check`, `gen_context_map.py --check` and `gen_test_docs.py --check` all green.
