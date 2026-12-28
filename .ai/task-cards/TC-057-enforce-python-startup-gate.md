---
card_id: TC-057
title: Enforce python>=3.10 startup gate in all tools entry points (sync matum ab8387f)
level: L1
status: Done
owner: funnyddq
created: 2026-12-28
related_fr: []
related_adr: []
related_task: [matum TC-0195, matum ab8387f]
---

# TC-057 Enforce python>=3.10 startup gate in all tools entry points

## Goal
移植 matum `ab8387f` 的「启动硬门禁」：Python 版本要求不在运行时才炸，而是
`tools/*.py` 一经启动立即校验，不满 3.10 直接退出（启动即检、不满足即退），
消除「跑着跑着才发现 Python 版本不对」的假象。

## Background
- hooks（pre-commit/commit-msg）已同步 `>= (3, 10)` 门槛；doctor.py 判 3.10 但
  中文注释仍写「Python >= 3.9」、报错文案仍为「Install Python 3.9+」（TC-056 同步残留）。
- `tools/env_config.py` 无模块级硬门禁，各工具入口导入覆盖率低（18 个仅 4 个）。
- `docs/process/environment-reproducibility.md` 残留「Python 3.9+」与「>= 3.9」，需对齐。
- matum `ab8387f` 已在本仓完成同款收口。

## Changes
- `tools/env_config.py`：`REPO_ROOT` 之后新增模块级门禁——`PYTHON_MIN = (3, 10)`，
  `sys.version_info < PYTHON_MIN` 时 stderr 输出 `[FATAL]` 并 `sys.exit(1)`
  （文案引用 `docs/process/environment-reproducibility.md`）。
- 补齐全部顶层 `tools/*.py` 入口的 `import env_config  # noqa: F401`。
- `tools/doctor.py`：注释「Python >= 3.9」->「Python >= 3.10」；报错文案
  「Install Python 3.9+」->「Install Python 3.10+」。
- `docs/process/environment-reproducibility.md`：`3.9+`/`>= 3.9` -> 3.10，version +0.1。

## Verification
- Python 3.9 下运行任一入口：立即输出 `[FATAL]` 且退出码 1，无中途执行。
- Python 3.10+ 下 `python tools/doctor.py`、`python tools/verify.py --docs-only` 通过。
- pre-commit 全部门禁绿色。

## Status Migration
- 2026-12-28: Draft -> In Progress（matum 侧发起，经用户授权直接落地 atalanta）。
- 2026-12-28: In Progress -> Done（3.10+ 门禁链全绿：pre-commit 6 项全通、3.9.8 下启动即退验证通过）。
