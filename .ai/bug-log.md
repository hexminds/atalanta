# Bug Ledger

> **Append-only**: entries are added, never rewritten. Register a defect as soon as its root cause is confirmed (or clearly marked "undetermined") instead of batching them.

## Recording rules

1. **When**: any defect found during development — reported, self-found, or exposed by a gate — is recorded after the root cause is confirmed or explicitly marked unknown.
2. **Format**: one `## BUG-NNN` per entry with all six fields.
3. **Environment issues** (toolchain, build, injected variables) are recorded too, marked `Category: environment`.
4. **Handoffs** cite only `BUG-NNN` plus one sentence; details stay here.
5. **Forbidden**: deleting or rewriting an entry; leaving a defect as an unrecorded to-do.
6. **Timestamps** use ISO 8601 with seconds and offset.
7. **Numbering** increases by discovery time; numbers are never reused.

Fields:

```
Symptom / Trigger / Root cause / Fix / Verification / Lesson
```

## Known limitations (not bugs)

- NFR-04 cross-host byte-identity is deferred: the Windows host CI build and byte-compare are done (TC-003 / ADR-0003); Linux/macOS hosts wait on the Matum `x64-freestanding` port ([`docs/traceability.md`](../docs/traceability.md) NFR-04).
- A source-format gate for Matum/Tatum is not yet wired up; the former C11 `format.py` was removed with the scaffold. This is deferred, not a product defect.

---

No entries yet.
