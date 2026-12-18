---
title: Atalanta
doc_id: README
version: 0.2
status: Accepted
owner: funnyddq
last_reviewed: 2026-12-18
source_of_truth: false
---

# Atalanta

Atalanta is a small x86 operating-system kernel written in [Matum](../matum) and assembled and linked by [Tatum](../tatum). It ships the development model used by this workspace — controlled documents, ADRs, task cards, handoffs, TDD and documentation gates — together with a bootable disk image produced deterministically from source.

## Status

The documentation has been repurposed from the former C11 CLI scaffold to the kernel target. The kernel itself is not implemented yet: the first kernel ADR and the bootloader/kernel/console are P2 work. The superseded C11 scaffold remains in the tree only until the owner authorizes its removal.

## What is in the box

| Path | Purpose |
| --- | --- |
| `AGENTS.md` | AI collaboration contract (read this first) |
| `docs/` | Controlled documentation: charter, requirements, design, plans, process, ADRs |
| `.ai/` | Task cards, session handoffs, bug ledger, handoff practice index |
| `kernel/` | Matum kernel sources (target; not created yet) |
| `boot/` | Bootloader sources (target; not created yet) |
| `tools/` | Build entry point, generators and gate scripts |
| `tests/` | Test registration, boot smoke test and documentation gate scripts |
| `.githooks/` | Local pre-commit gates |

## Documentation entry points

- [`docs/index.md`](docs/index.md) — document map and reading order.
- [`docs/development-status.md`](docs/development-status.md) — current state.
- [`docs/plan/roadmap.md`](docs/plan/roadmap.md) — phases and acceptance criteria.
- [`CONTRIBUTING.md`](CONTRIBUTING.md) — how to contribute.

## License

Proprietary; see [`LICENSE`](LICENSE).
