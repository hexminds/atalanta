---
title: Kernel runtime guards as sanitizer equivalents
adr_id: ADR-0009
version: 0.2
status: Accepted
owner: funnyddq
last_reviewed: 2026-12-18
deciders: funnyddq
date: 2026-12-18
category: adr
source_of_truth: false
---

# ADR-0009 Kernel runtime guards as sanitizer equivalents

## 1. Context

P3's last hardening item is "Sanitizer equivalents for Matum/Tatum" ([`../plan/roadmap.md`](../plan/roadmap.md) §3). Its trigger — "a non-trivial input or memory surface" — is now met: the kernel has a shell CLI over PS/2 + serial, an ATA PIO driver, a FAT32 driver with a single-cluster write path, and a set of fixed global buffers (`g_cmd[128]`, `g_kbd_buf[256]`, `g_ata_buf[512]`, `g_capture_buf[4096]`, `g_fat32_target[11]`, `g_pmm_bitmap[2048]`).

Three constraints bound the design:

1. **No compiler instrumentation.** True ASan/stack-canary checks must be emitted by the Matum compiler; Matum's `x64-freestanding` target has no such pass today (its `panic`/`#[panic_handler]` exists only in the next-generation plan, see ADR-0004 §1). The kernel therefore cannot rely on instrumented code.
2. **INV-05 / INV-06.** The kernel links no third-party runtime, and every panic must carry a stable code and be testable. Any guard must reuse the existing panic machinery, not introduce a dependency.
3. **Stable panic-code space.** The code space already spans x86 vectors (0–31, ADR-0004) and storage codes (`0x80` ATA / `0x81` FAT32, ADR-0006). A guard needs its own stable code, not a collision.

## 2. Decision

1. **Guard primitive.** Add `guard(cond: i32, desc: pointer(u8)): void` — when `cond == 0` it reports `PANIC code=0x90 desc=<desc>` in the existing stable panic shape and halts. `0x90` (144) is the new stable "guard" code. Guards express invariants that must always hold; they are the in-kernel equivalent of a sanitizer trap.

2. **Guarded invariants.** Add guards at the invariants most exposed to the input/memory surface, without changing any existing silent-truncation behavior:
   - `g_cmd_len < 128` before appending a shell command byte;
   - `frame < g_pmm_total_frames` inside `pmm_alloc_page`'s bitmap scan (a frame past the bitmap is a memory-safety bug, not a valid "no free frame" result);
   - the FAT32 root-directory-entry offset `ent_off + 32 <= 512` in the directory walk;
   - `g_capture_len < 4096` is already enforced by a silent truncation in `kputc`; no guard is added there (that would change ADR-0008's documented truncation), but the invariant is documented.

3. **Test hook.** Add a `santest` shell command that calls `guard(0, "santest")` — a deliberate, self-inflicted guard failure — mirroring the existing `ud`/`pf` hooks. It exists only to make the guard path assertable.

4. **Tests.** Add one boot-smoke check `sanity_guard` that runs `santest` and asserts `PANIC code=144 desc=santest` over COM1. The existing 12 checks are unchanged and still run first.

5. **No stack canary.** A real stack canary requires per-function prologue/epilogue instrumentation from the compiler, which is out of scope; this is recorded as an explicit non-goal and revisited when Matum gains instrumentation (§5).

## 3. Consequences

Positive:

- The kernel gains a detectable, stable trap for violated invariants — the sanitizer "equivalent" — testable through the same panic-contract machinery as `#UD`/`#PF`.
- The guard code `0x90` joins the stable panic-code space, so a violated invariant is distinguishable from an exception or a storage fault.
- No new dependency (INV-05); the guard reuses the existing `PANIC code=… desc=…` shape and `cpu_halt_loop`.

Negative and accepted trade-offs:

- Guards catch only the invariants that are explicitly written; they are not automatic instrumentation, so coverage is limited to the guarded sites.
- The stack canary is absent (no compiler support); a stack-buffer overflow still surfaces as a `#PF`/`#GP` rather than a dedicated canary report.
- The `santest` command exists solely as a test hook and is a small extra shell surface.

Obligations created by this decision:

- Implement `guard`, the guarded sites and `santest` in [`kernel/kernel.mtm`](../../kernel/kernel.mtm).
- Add the `sanity_guard` check and the `santest` boot step to [`tools/build_os.py`](../../tools/build_os.py); update [`testing.md`](../testing.md) §3 and the panic-contract wording to include code `0x90`.
- Update [`high-level-design.md`](../high-level-design.md) (kernel contract), [`glossary.md`](../glossary.md) (guard), the roadmap P3 item and the status/log/task-card set.
- Regenerate [`tools/golden-images.sha256`](../../tools/golden-images.sha256) in the same commit, because the image bytes change.

## 4. Alternatives considered

| Alternative | Why it was rejected |
| --- | --- |
| Compiler-emitted ASan / stack canary via Matum instrumentation | Matum's `x64-freestanding` target has no instrumentation pass; adding one is a Matum-repo change, out of scope for this kernel batch. |
| Change every silent truncation (e.g. capture 4096) into a guard | Would alter ADR-0008's documented truncation contract and widen the behavior change; the guards instead target invariants that are currently un-checked. |
| Introduce a third-party sanitizer runtime in-kernel | Violates INV-05 (no external runtime). |
| Skip the item | The trigger is met and the roadmap marks it; deferring would leave P3 hardening incomplete. |

## 5. Review triggers

- Revisit when Matum lands an instrumentation pass (stack canary / bounds checks); then replace the manual guards with compiler-emitted checks and add a real stack canary.
- Revisit when a guard needs finer-grained reporting (e.g. splitting `0x90` into sub-codes).
