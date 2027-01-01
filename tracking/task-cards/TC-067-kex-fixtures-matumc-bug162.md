---
card_id: TC-067
title: Update KEX fixtures for matumc BUG-162 strict diag_error exit
level: L0
status: Done
owner: funnyddq
created: 2027-01-01
related_fr: []
related_adr: []
related_task: []
---

# TC-067 · Update KEX Fixtures for `matumc` `BUG-162`

## Goal

Update the 6 userland KEX fixtures in `tools/kex_fixtures.py` (`hello`, `args`, `fwtest`, `wc`, `head`, `tail`) that fail to compile after upstream `matumc` commit `026885a` (`BUG-162 count diag_error calls and exit non-zero`).

## Design proposal

1. **Change points and files**:
   - `tools/kex_fixtures.py`: wrap mutable global access in `HELLO_SOURCE` in `unsafe { ... }`, and add a minimal freestanding `#[panic_handler] unsafe function on_panic(msg: String): never { while (1 == 1) {} }` to `ARGS_SOURCE`, `FWTEST_SOURCE`, `WC_SOURCE`, `HEAD_SOURCE`, and `TAIL_SOURCE`.
   - `kernel/sha256.mtm`, `kernel/console.mtm`, `kernel/kernel.mtm`: add minimal non-exported freestanding `#[panic_handler]` functions (`sha256_on_panic`, `console_on_panic`, `kernel_on_panic`) required by `matumc` `BUG-162` on freestanding compilation units.
   - `tools/golden-images.sha256`: update only if the compiled image hashes change due to the added `#[panic_handler]` / `unsafe` code (otherwise keep untouched).
   - `.ai/task-cards/TC-067-kex-fixtures-matumc-bug162.md`: task card record.
2. **Approach**: match the exact `#[panic_handler]` signature verified in `../matum/tests/utf8_types/test_str_freestanding.mtm` and Matum's mutable-global `unsafe` rule.
3. **Compatibility and impact**: only the 6 userland KEX fixture sources change; runtime behavior on happy paths is unchanged. Golden hashes will be checked by `python tools/verify.py`.
4. **Rejected alternatives and why**:
   - *Downgrading or modifying `../matum`*: prohibited by `AGENTS.md` §8 (sibling repos are read-only) and hides real diagnostics.
   - *Adding a panic handler to `user/runtime.ttm`*: `ARGS_SOURCE` compiles standalone via `compile_user_kex` without `user/runtime.ttm`.
5. **Verification method**: `python tools/verify.py` (all 8 doc gates + 6/6 CTest Debug + all 34 Bochs boot rounds + Golden check).

## Files Allowed to Change (Whitelist)

- `.ai/task-cards/TC-067-kex-fixtures-matumc-bug162.md`
- `tools/kex_fixtures.py`
- `kernel/sha256.mtm`
- `kernel/console.mtm`
- `kernel/kernel.mtm`
- `tools/golden-images.sha256` (only if required and verified)

## Actual changes / deviations

- Updated `tools/kex_fixtures.py`: wrapped mutable global assignment in `HELLO_SOURCE` in `unsafe { ... }`; added minimal `#[panic_handler] unsafe function on_panic(msg: String): never { while (1 == 1) {} }` to `ARGS_SOURCE`, `FWTEST_SOURCE`, `WC_SOURCE`, `HEAD_SOURCE`, and `TAIL_SOURCE`.
- Updated `kernel/sha256.mtm`, `kernel/console.mtm`, and `kernel/kernel.mtm`: added minimal non-exported freestanding `#[panic_handler]` functions (`sha256_on_panic`, `console_on_panic`, `kernel_on_panic`).
- Deviation (during TDD): `ARGS_SOURCE` previously issued multiple `sys_putstr` calls and got preempted mid-line by the shell prompt in `kex_disk_exec` once `kernel.exe` shrank from `420352` to `414208` bytes under the newer `matumc.exe`. Updated `ARGS_SOURCE` to format into a `u8[256]` stack buffer and emit in one `sys_putstr` call (no assertion loosened in `tools/boot_tests.py`).
- Updated `tools/golden-images.sha256`: `atalanta-floppy.img` = `c2762e7ac720f201a9482788f41c79070c6435503caae33c5565fe67cb76321d`, `atalanta-root.img` = `c7a9a999d9cfaaa149225a6e03ab156efab15c218fe1af12d5260d2d2c3a5bef`.
- Verification: `python tools/verify.py --force` → **PASS** (exit 0, `62.81s`): 8/8 doc gates (`3.36s`), 6/6 CTest Debug (`2.77s`), 49/49 `build_os` checks (all 34 Bochs rounds + `build_image` + `golden_image` + `persist_disk`, `56.17s`).
