# Contributing to Atalanta

Read [`AGENTS.md`](AGENTS.md) first if you are an AI collaborator; it is the binding contract. Human contributors follow the same process.

## Before you start

1. Read [`AGENTS.md`](AGENTS.md), the auto-generated [`.ai/STATUS.md`](.ai/STATUS.md) board, and the latest record under `.ai/sessions/` (`docs/development-status.md` is a milestone-level snapshot read on demand).
2. Find the matching requirement in [`docs/requirements.md`](docs/requirements.md) and the planned work in [`docs/plan/roadmap.md`](docs/plan/roadmap.md).
3. Classify the change L0–L3 per [`docs/process/change-control.md`](docs/process/change-control.md). L2/L3 need an `Accepted` ADR. Yellow-zone work needs a `Confirmed` task card in `tracking/task-cards/`.
4. Write the design proposal into the card before writing code.

## Development loop

```sh
python tools/build.py -c debug --test
# Equivalent Ninja preset commands:
cmake --preset debug
cmake --build --preset debug
ctest --test-dir build/debug --output-on-failure
```

Write the failing test first, then the implementation, then the full suite. Documentation-only changes run the document gates instead of the build ([`docs/testing.md`](docs/testing.md) §1.1).

## Gates

```sh
python tools/check_docs.py --selftest
python tools/gen_test_docs.py --check
python tools/doc_version.py --check
python tools/gen_ai_index.py --check
python tools/check_context_budget.py
python tools/gen_context_map.py --check
```

The first `cmake -S . -B build` configure automatically sets local `core.hooksPath = .githooks` (Windows / Linux / macOS, including `git worktree` checkouts) without overwriting custom settings (`-DATALANTA_INSTALL_GIT_HOOKS=OFF` opts out). For doc-only or non-CMake workflows, enable or verify the local hook directly:

```sh
git clone -c core.hooksPath=.githooks <repo-url>   # on fresh clone
python tools/setup_hooks.py                        # or configure an existing clone (--check / --force)
```

Never bypass the hook with `--no-verify`; fix the content instead.

## Commits

Format: `<type>(<scope>): <anchor> <description>`, English, with a body that states what changed and how it was verified. Commit authorization is defined in [`AGENTS.md`](AGENTS.md) §9.

## Conduct

Participation is covered by [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md) and the channels listed in [`COMMUNITY.md`](COMMUNITY.md).
