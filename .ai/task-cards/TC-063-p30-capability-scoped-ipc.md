---
card_id: TC-063
title: P30 capability-scoped unidirectional IPC channels
level: L2
status: Done
owner: funnyddq
created: 2026-12-29
completed: 2026-12-29
related_fr: [FR-40]
related_adr: [ADR-0044]
related_task: []
---

# TC-063 P30 Capability-Scoped Unidirectional IPC Channels

## Goal

Implement minimal capability-scoped, directional, non-blocking byte-stream IPC channels (`CAP_IPC = 0x10`, `ipc` grant profile `0x15`, handle kinds `3`/`4`, fixed 4×256-byte pool, syscalls `11 ipc_create` and `12 ipc_grant`, and `read`/`write`/`close` extensions) as specified in `ADR-0044` (`Proposed`).

> [!IMPORTANT]
> Implementation code must NOT be written until the owner accepts `ADR-0044` (`Proposed` → `Accepted`) and confirms this task card (`Draft` → `Confirmed`).

## Design Proposal (5 Elements)

1. **Change points and files**:
   - `docs/adr/0044-capability-scoped-ipc-channels.md` and `docs/adr/README.md`: record the L2 decision (`Proposed`) and index it.
   - `kernel/kernel.mtm`: add `CAP_IPC` (`0x10`), bump `CAP_ALL` to `0x1F`, append `ipc 21` to `CAP_PROFILE_TABLE` and `ipc` to `CAP_CLASS_NAMES`, add the 4×256-byte channel pool globals and helpers (`ipc_init`, `ipc_create_pair`, `ipc_grant`, `ipc_read`, `ipc_write`, `ipc_close_handle`), hook `ipc_close_handle` into `proc_teardown`, and dispatch syscalls `11`/`12` plus handle kinds `3`/`4` in `syscall_dispatch` (`read`/`write`/`close`).
   - `user/runtime.ttm`: add syscall stubs for `ipc_create` (11) and `ipc_grant` (12).
   - `tools/kex_fixtures.py`: add IPC test fixture(s) exercising `ipc_create`, `ipc_grant`, `read`/`write`/`close`, directional errors, `EAGAIN`/`EPIPE`/EOF and `CAP_IPC` refusal, seeded into `/bin` with `KEX_DIR_OBJECT` + `KEX_DIR_CAPABILITY` and anchored in `trust_anchors.ttm`.
   - `tools/boot_tests.py`: register Boot 30 `ipc_caps` round covering positive and negative cases without changing any prior boot round's assertions.
   - `tools/golden-images.sha256`: regenerate from two deterministic `--build-only` builds after implementation.
   - Docs to sync at close-out: `docs/kex-executable-format.md`, `docs/high-level-design.md`, `docs/requirements.md`, `docs/traceability.md`, `docs/testing.md`, `docs/plan/roadmap.md`, `docs/context-map.md`, `.ai/STATUS.md`, `.ai/task-cards/INDEX.md`, `.ai/sessions/`.
2. **Approach**: reuse the existing 8-slot per-process handle table (`g_handle_kind` values `3` = recv, `4` = send; `g_handle_cluster` stores channel id `0..3`), `cap_check`, `user_buf_check` / copy helpers, and syscalls `3`/`4`/`5`. Add a static 1 KiB ring-buffer pool (4 channels × 256 bytes, ref-counted `readers`/`writers`). Both caller and target must hold `CAP_IPC` for `ipc_grant`. Non-blocking semantics return `-11` (`EAGAIN`) when empty-with-writers or full-with-readers and `-32` (`EPIPE`) when writing with zero readers.
3. **Compatibility and impact**: existing grant profiles (`default` `0x5`, `console` `0x4`, `none` `0x0`), existing syscalls `0..10`, existing `caps` lines, bootloader, INV-07 handoff contract, and all 32 existing boot rounds remain behaviorally unchanged (except `caps` gains a 4th `profile ipc` line if printed from `CAP_PROFILE_TABLE` — verify whether any existing test asserts exact `caps` line count during implementation). Both Golden image hashes will change because `kernel.exe` and `/bin` fixtures change.
4. **Rejected alternatives and why**:
   - **Global named channels**: introduces ambient authority and violates ADR-0032/ADR-0041 capability isolation.
   - **Blocking `read`/`write` in v1**: adds single-core deadlock hazards and new scheduler wait kinds before the core handle/capability contract is verified.
   - **Adding `CAP_IPC` to `default` profile**: weakens least-privilege for all existing binaries.
5. **Verification method**:
   - Failing test first: add `ipc_caps` boot round before implementing syscalls `11`/`12` and confirm it fails under `python tools/verify.py --only ipc_caps`.
   - After implementation: `python tools/verify.py --only ipc_caps` passes (checks `ipc_create`, `read`/`write` FIFO order, directional `-9`, `EAGAIN` `-11`, `EPIPE` `-32`, EOF `0`, channel reuse after `close`, `CAP_IPC` denial `-1` under `default`/`console`, and `ipc_grant` success/denial).
   - Full close-out: `python tools/verify.py --determinism` (T4: doc gates + CTest + all Bochs rounds + Golden + 2× SHA-256 byte-identity).

## Files Allowed to Change (Whitelist)

- `docs/adr/0044-capability-scoped-ipc-channels.md`
- `docs/adr/README.md`
- `kernel/kernel.mtm`
- `user/runtime.ttm`
- `tools/kex_fixtures.py`
- `tools/boot_tests.py`
- `tools/golden-images.sha256`
- `docs/kex-executable-format.md`
- `docs/high-level-design.md`
- `docs/requirements.md`
- `docs/traceability.md`
- `docs/testing.md`
- `docs/plan/roadmap.md`
- `docs/context-map.md`
- `.ai/task-cards/TC-063-p30-capability-scoped-ipc.md`
- `.ai/task-cards/INDEX.md`
- `.ai/STATUS.md`
- `.ai/sessions/`

## Acceptance

- [x] `ADR-0044` is `Accepted` by the owner and `TC-063` is `Confirmed` before implementation begins
- [x] `ipc_create` (11), `ipc_grant` (12), and `read`/`write`/`close` on handle kinds `3`/`4` enforce `CAP_IPC` default-deny and directional access
- [x] `proc_teardown` closes open IPC handles without leaking channel slots or stranding EOF
- [x] `ipc_caps` boot round passes alongside all prior boot rounds with `--check-golden`
- [x] `python tools/verify.py --determinism` exits 0

## Actual Changes / Deviations (fill in when done)

- `docs/adr/0044-capability-scoped-ipc-channels.md` (0.1 `Proposed` -> 0.2 `Accepted`), `docs/adr/README.md` (0.62 -> 0.63).
- `kernel/kernel.mtm`: added `CAP_IPC = 0x10`, `CAP_ALL = 0x1F`, `ipc 21` profile, 4x256-byte static FIFO ring-buffer pool, `ipc_close_handle`, `ipc_create_pair`, `ipc_grant`, `ipc_read`, `ipc_write`, syscalls `11`/`12`, `proc_teardown` cleanup, and fixed `cap_print_classes` loop bound from `4` to `5` bits.
- `user/runtime.ttm`: added `sys_ipc_create` (11) and `sys_ipc_grant` (12).
- `tools/kex_fixtures.py`, `tools/build_os.py`, `tools/boot_tests.py`: added `ipctest.kex`/`ipcrecv.kex` (24 `/bin` seeds, 19 trust anchors) and Boot 30 `ipc_caps` (33 registered boot rounds).
- `tools/golden-images.sha256`: regenerated from deterministic build (`atalanta-floppy.img` = `3929369d...`, `atalanta-root.img` = `008a512b...`, `kernel.exe` = `411136` bytes).
- Synced `docs/requirements.md` (0.56, `FR-40`), `docs/traceability.md` (0.56), `docs/kex-executable-format.md` (0.7), `docs/testing.md` (0.46), `docs/plan/roadmap.md` (0.56, §31), `docs/high-level-design.md` (0.46, §39).
- Deviation: placed `ipc 21` before `none 0` in `CAP_PROFILE_TABLE` so Boot 27's `caps` expect trigger (`profile none ...`) stays untouched.
