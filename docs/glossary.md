---
title: Glossary
doc_id: GLOSSARY
version: 0.2
status: Accepted
owner: funnyddq
last_reviewed: 2026-12-18
category: overview
source_of_truth: true
---

# Glossary

> This file is the **single source of truth for terminology**. Use these names everywhere: code, tests, documents, task cards and handoffs. A new term enters here first (L2, ADR required).

## 1. Process terms

| Term | Meaning | Do not call it |
| --- | --- | --- |
| **Controlled document** | A file under `docs/` or `AGENTS.md` that carries frontmatter and is checked by `check_docs.py` | "main doc", "spec file" |
| **Single source of truth** | The one document that decides a class of facts; listed in [`index.md`](index.md) §1 | "master document" |
| **ADR** | Architecture Decision Record under `docs/adr/`; only `Accepted` ADRs bind | "design note" |
| **Task card** | The authorization boundary of one task, under `.ai/task-cards/` | "ticket", "todo" |
| **Handoff record** | Per-session record under `.ai/sessions/` describing what actually happened | "session log" |
| **Change level** | L0–L3 classification that decides whether an ADR and a card are needed | "priority" |
| **Design proposal** | The five-element plan in a task card, written before code | "approach note" |

## 2. Verification terms

| Term | Meaning | Do not call it |
| --- | --- | --- |
| **Gate** | A script or check that must pass before a commit or in CTest | "check" (when it is a gate) |
| **Golden** | A checked-in expected output used as the reference in a comparison | "baseline", "reference" |
| **Generated artifact** | A file produced by a generator and verified with `--check`; never hand-edited | "auto file" |
| **Red phase** | The observed failing state of a test written before the implementation | — |
| **Green phase** | The passing state after the minimal implementation | — |
| **Verification matrix** | The table in [`testing.md`](testing.md) §1.1 that maps change type to required checks | "test plan" |
| **SKIP 77** | A CTest result meaning a required external dependency is missing | "pass" |

## 3. Kernel terms

| Term | Meaning | Do not call it |
| --- | --- | --- |
| **Kernel** | The Matum code that initializes the CPU and owns the console; the body of the boot image | "core", "engine" |
| **Bootloader** | The first-stage real-mode loader that locates the kernel and jumps to its entry point | "loader", "stub" |
| **Boot chain** | The ordered handoff bootloader → kernel entry → init → console | "startup sequence" |
| **Console driver** | The kernel module that owns the VGA text framebuffer and exposes clear/write | "tty", "screen" |
| **Boot image** | The deterministic, byte-identical output `atalanta.img` produced from source | "binary", "ROM" |
| **Panic** | A fatal, deliberately encoded stop that prints a source location and a stable code | "crash", "hang" |
| **Handoff state** | The documented register/segment contract passed from bootloader to kernel (INV-07) | "entry args" |

## 4. Naming rules

1. One concept has one name in all documents and code.
2. A deprecated name is replaced in the glossary, not silently kept in parallel.
3. If two documents use different names for the same concept, stop and record the conflict per [`AGENTS.md`](../AGENTS.md) §10.
