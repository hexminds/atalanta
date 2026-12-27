---
card_id: TC-056
title: Sync python min version >=3.10 from matum TC-0195
level: L0
status: Done
owner: funnyddq
created: 2026-12-28
related_fr: []
related_adr: []
related_task: [matum TC-0195]
---

# TC-056 Sync python min version >=3.10 from matum TC-0195

## Goal
Align the pre-commit / commit-msg hook python probe and `tools/doctor.py` floor with matum TC-0195:
reject Python 2.x and <3.10, require 3.10+.

## Changes
- `.githooks/pre-commit`: candidate probe adds `>= (3, 10)` version gate; no 3.10+ found -> exit 1.
- `.githooks/commit-msg`: same version gate; no 3.10+ -> exit 1.
- `tools/doctor.py`: `py_ok = sys.version_info >= (3, 9)` -> `(3, 10)`.

## Verification
- `python3.10 tools/doctor.py` -> `[OK] python 3.10.0`.
- pre-commit gate passes with 3.10 on PATH.
- Commit `ece5089` signed, gates green.

## Status Migration
- 2026-12-28: Confirmed (方案来源 matum TC-0195 已 Draft->Confirmed->In Progress->Done 全流程批准，本卡为接收方执行记录).
- 2026-12-28: Done (commit `ece5089`，hook + doctor + 卡 + 索引一并提交).
