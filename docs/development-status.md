---
title: Current Development Status
doc_id: STATUS
version: 0.62
status: Accepted
owner: funnyddq
last_reviewed: 2026-12-25
category: overview
source_of_truth: true
---

# Development Status

Current facts about project progress only; authoritative definitions live in `docs/charter.md`, the requirements specification, accepted ADRs, `high-level-design.md`, `kex-executable-format.md` and `testing.md`. Format rules follow `docs/index.md` §2; historical detail belongs in `docs/development-log.md` and `.ai/task-cards/*`.

## Current state

- **Development phase**: P27 complete (`TC-045` Done, ADR-0042 `Accepted` v0.2). `KEX_DIR_OBJECT` (type 11 `KexObjectMeta`), a kernel-resident SHA-256 trust anchor (`trust_anchors.obj` over final injected fixture bytes) and zero-guess dual-runtime dispatch (native KEX in ring 3 plus the built-in Hermes script runtime `INTERP_HERMES_V1` over `KEX_DIR_RESOURCES`) are implemented. ADR-0032 Steps 3, 4 and 5 now all have landed increments; ADR-0032 itself remains `Proposed` (non-binding North Star).
- **Completed phases (summary)**: project skeleton, continuous integration, deterministic floppy and FAT32 image, Bochs verification; M1–M4 single-core capabilities; P16A Hermes CLI, P16B TUI, P17 text rendering, P18 mouse input; P19 user runtime, P20 KEX loading, P21 FAT32 execution and full syscall table (ADR-0037–0039); P22 paging on demand (ADR-0040 — demand paging and kernel heap page-backed allocation verified; user stack grow-on-demand pages and unified kernel address space remain explicit non-goals of P22); P23 shell pipelines (`exec <cmd>` injects pipeline stdout as stdin); P24 input upgrade (`.env` and `$VAR` variables, `$PWD` cursor prompt, Up/Down arrow history, Tab completion); P25 framebuffer console hardening (`scroll` system-state and user-memory regression checks); P26 per-process capability rights (`TC-044` Done); P27 object metadata, trust anchor and zero-guess loader (`TC-045` Done, FR-38 and NFR-05 `Implemented`).
- **Implementation plan**: phases P25 (`kernel_multitask` and `kex_file_io` enabled by default, built-in `help` lists all built-in commands), P26 (capability classes `CAP_FS_READ`/`CAP_FS_WRITE`/`CAP_CONSOLE`/`CAP_SPAWN` = `1/2/4/8`, `getcaps`/`caps` and `start [--caps=<profile>]` with named profiles `default`/`console`/`none`) and P27 (`KEX_DIR_OBJECT` + kernel SHA-256 anchor + script runtime) are complete. `NFR-05` is `Implemented`; remaining non-goals and optional extensions are listed in the open-items table.
- **Kernel modules**: `kernel/kernel.mtm` (entry, memory paging/heap, task/process scheduler, keyboard/shell, FAT32 VFS, capability layer, P27 object admission/trust anchor lookup/Hermes script runner and syscall table), `kernel/console.mtm` (VGA text, framebuffer, theme and `serial_putc` primitives), `kernel/heap.mtm` (kernel heap), `kernel/ata.mtm` (ATA PIO and FAT32 read/write), `kernel/sha256.mtm` (new in P27: pure Matum FIPS-180-4 SHA-256 `sha256_digest` and `sha256_self_test`), `kernel/isr.ttm` (interrupt stubs and 64-bit syscall entry), plus generated build-time objects `font.obj`, `hello_kex.obj` and `trust_anchors.obj` (generated `trust_anchors.ttm` with 14 sorted digest/trust records and accessor functions `trust_anchor_table`/`trust_anchor_count`).
- **Boot chain and images**: `boot/mbr.ttm` (reads the loader via BIOS from floppy LBA 1–4 and kernel sectors from LBA 5+ by sector count into `0x10000`), `boot/loader.ttm` (VBE framebuffer, page tables, maps `kernel.exe` PE segments to `0x100000`, jumps to entry); `tools/fat32_format.py` formats FAT32 deterministically (total sectors = 131072 = 64 MiB, ESP `EFI BOOT BOOTX64.EFI`, 9 existing KEX seeds plus ten new P27 `/bin` fixtures = 19 `/bin` seeds via `format_fat32(kex_files)`); `tools/build_os.py` compiles and injects all KEX fixture directories before hashing, emits `trust_anchors.ttm`/`trust_anchors.obj`, links `kernel.exe` from `kernel.obj + console.obj + heap.obj + ata.obj + sha256.obj + isr.obj + font.obj + hello_kex.obj + trust_anchors.obj` (`kernel.exe` = 399872 bytes), packs `atalanta-floppy.img` (1.44 MiB) and `atalanta-root.img` (64 MiB FAT32) and supports `--build-only`, `--out`, `--check-golden` (verified against `tools/golden-images.sha256`) and `--run-gui [--persist]`.
- **Documents**: `check_docs.py` measured **76 docs, 75 unique ids, 481 links, 1585 id refs, 43 requirements traced, 42 ADRs, 18 indexed** (FR-01–FR-38 implemented, NFR-05 `Implemented`, NFR-04 and NFR-02/NFR-03 constraints still deferred per `docs/requirements.md`); 42 numbered ADRs (40 `Accepted` — ADR-0042 accepted by owner on 2026-12-25 — and 2 `Proposed`: ADR-0031 and ADR-0032); 45 task cards (`TC-001`–`TC-045`), all 45 `Done`. `tests/check_docs.py` validates links, requirement traceability, ADR index and metadata.
- **Verification and CI**: `.githooks/pre-commit` runs document, test-index, version and context-budget gates. CTest has **6 registered document-gate cases** (`docs/test-cases.md` generated and checked by `tests/gen_test_docs.py`): `python tools/build.py -c both --test` passed **6/6 in Debug and 6/6 in Release** (measured this round after index regeneration). `build_os.py` runs build + 28 boot smoke rounds (all 28 `boot_and_drive` rounds by default, including `kex_objects`; 45 checks total by default = 1 build + 1 `persist_disk` + 43 boot checks; **46 passed, 0 failed** measured with `--check-golden` on a quiet host, **3 passed, 0 failed** with `--build-only --check-golden` on two consecutive byte-identical builds). Latest measured Golden SHA-256 values (in `tools/golden-images.sha256`): `atalanta-floppy.img` = `6d005e1654adf645aa1d021a566ab96d3c173392e543c3cd2ab832b02f374ccd`, `atalanta-root.img` = `7913e8633909f6a3dc9ca8a96511cdd364133cc8fd83ef9636db2e21c8cd8af3`.

## Open items and limits

| Item | Status / limit | Next step |
| --- | --- | --- |
| `kex_caps` ASLR | Fixed `KEX_IMAGE_BASE` (`0x8000000000`), no ASLR (per `kex-executable-format.md`); ASLR remains optional hardening. | Optional future task card |
| `kex` memory and execution limits | `max_memory_bytes` manifest limit enforced at load (`capmem.kex` refused); `max_threads` validated only (`> 0` rejected by `kex_caps_read`? no, non-zero field tolerated, thread limit enforcement not implemented); `CAP_SPAWN` now checked on native `start` caller (Hermes pid 0 holds `CAP_ALL`, so all user profiles still lack it). | Explicit future task card if thread quotas or non-root spawn callers are needed |
| Capability limits | `CAP_FS_READ` gates `sys_open`/`sys_read` (on `/ETC/MOTD` etc. and directory `open`/`readdir`), `CAP_FS_WRITE` gates write/create; `start` options `--caps` (`default` = `0x5`, `console` = `0x4`, `none` = `0`) and `-w` behave per ADR-0041/0042; `--caps` missing arg is `start: bad option`. | None; behavior matches ADR-0041/0042 |
| North Star NFR-05 / ADR-0032 | `NFR-05` and `FR-38` are `Implemented` (ADR-0042); ADR-0032 overall is still `Proposed` (non-binding North Star) with non-goals such as capability-scoped IPC and full multi-runtime binding beyond P27's two triples still open. | Any further North Star phase requires its own ADR and owner approval |
| P22 remaining non-goals | On-demand user stack growth below initial stack and a single unified kernel address space (currently kernel half mapped per CR3). | Separate ADR before touching address-space invariants |
| User runtime / Matum ABI | `user/runtime.ttm` provides `_start` and syscall stubs; user `main(argc, argv, envp)` entry; compiler intrinsics and user stack size still fixed. P27 noted Matum pitfalls: inline `cast(u64, N)` argument expressions can mis-lower in repeated calls (bind pointer/length arguments to typed locals); `word` and `true` are reserved words; module-level initializers are dropped by Matum (initialize globals in `*_init()`). | Report upstream or bind typed locals |
| CI platform | CI runs document and build gates; Bochs smoke runs locally on Windows (in CI runs are unreliable under host timing jitter). | Keep local full-smoke runs alone on a quiet host |

## Next steps

1. Do not mark ADR-0032 `Accepted` without owner decision; NFR-05 is already `Implemented` via P26+P27. If the North Star's remaining non-goals are to be pursued (e.g. `CAP_SPAWN` for user profiles, thread quotas, or ASLR), propose an L2/L3 ADR and a fresh task card first.
2. Optional hardening within existing contracts: deterministic timer coalescing, ASLR (requires ADR), or host-side unit coverage for pure Matum helpers via the CTest harness.

## Key numbers (measured by command)

- Python check self-tests: `tests/check_docs.py --selftest` OK (8 error classes), `tests/doc_version.py --selftest` OK, `tests/gen_test_docs.py --check` OK (6 cases), `tests/check_context_budget.py` and `tools/check_context_budget.py --selftest` OK (run with the close-out gates).
- Task cards: 45 total (`TC-001`–`TC-045`), all 45 `Done` (measured by scanning `.ai/task-cards/TC-*.md` front matter).
- ADRs: 42 numbered ADRs, 40 `Accepted` and 2 `Proposed` (`ADR-0031`, `ADR-0032`); template `ADR-XXXX` excluded (measured by `adr_id` front matter).
- Requirements traced: 43 (`FR-01`–`FR-38` plus NFR/INV trace rows per `check_docs.py` counter); `FR-01`–`FR-38` all `Implemented`; `NFR-05` `Implemented`.
- Boot smoke: 28 boot rounds; 45 default checks, 46 with `--check-golden` (measured `46 passed, 0 failed`), 3 with `--build-only --check-golden` (measured `3 passed, 0 failed` twice on byte-identical images). Bootloader, INV-07 handoff contract, syscall numbers 0..10 and 37 built-in shell commands unchanged.
