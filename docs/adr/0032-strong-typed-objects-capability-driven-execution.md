---
title: "Strong-typed executable objects and capability-driven execution (North Star)"
adr_id: ADR-0032
version: 0.1
status: Proposed
owner: funnyddq
last_reviewed: 2026-12-23
deciders: funnyddq
date: 2026-12-23
category: adr
source_of_truth: false
---

# ADR-0032 Strong-typed executable objects and capability-driven execution (North Star)

## 1. Context

The current image is a single `kernel.exe` (PE64) loaded once at boot by `boot/loader.ttm`; there is no runtime loader. Shell commands are compiled into `kernel/kernel.mtm`, not loaded as external objects. The kernel has no processes - one global cwd suffices (the `// no processes` note in `kernel/kernel.mtm`) - and ADR-0026 schedules a fixed set of kernel tasks, not user processes. The filesystem is FAT32 (ADR-0006), whose directory entries carry only a standard FAT attribute byte (`fat32_write_dir_entry` in `kernel/kernel.mtm`); there is no per-object type, trust, or execution-policy field.

Against that baseline, a longer-horizon goal has been proposed: decouple the responsibilities that traditional systems entangle in file-name extensions, `#!` first lines and bare permission bits, into four orthogonal layers - naming, object typing, capability, and payload. The goal solves three real pain points (the extension/content split, the CLI/GUI judgment split, and the lack of auditable per-program authority) and is aligned with the project's INV security invariants and the ADR-0009 runtime guards.

This decision records that goal as a non-binding North Star and, more importantly, fixes the prerequisite ordering so future increments can be reviewed against it. It authorizes no kernel or filesystem change now: the current stage has none of the three foundations (process, address space, runtime loader) the goal assumes.

## 2. Decision

Adopt the following four-layer model as the long-term direction, but sequence any implementation strictly behind the three foundations below; start no implementation in this batch.

1. **Naming layer.** Object names are pure UTF-8 for human reading, search and path indexing; file-name extensions carry no semantic weight. Renaming a program to `notes.txt` changes nothing about how it is typed or executed.
2. **Object type layer.** Each object carries a strong `object_kind` in its metadata (e.g. `BLOB_DATA`, `NATIVE_IMAGE`, `SCRIPT_SOURCE`, `APP_BUNDLE`, `SYSTEM_DRIVER`) plus a `media_type` index for presentation, instead of inferring type from a suffix or by scanning content.
3. **Capability layer.** Execution is default-deny. Only an object that both carries an executable `object_kind` and holds a system-issued `ExecCapability` (or a user-authorized token) is handed to the loader. A `BLOB_DATA` or an `UNTRUSTED_EXTERNAL` object is refused without "guessing".
4. **Payload layer.** The loader reads a structured binary manifest or typed header to determine the entry point, the required runtime (`interpreter_id` for scripts) and the sandbox policy, never a `#!` first line.

The thin, non-implementation slice this ADR defines is the logical model only: an `object_kind` enum, a `trust_state` enum (`SYSTEM_SIGNED` / `USER_TRUSTED` / `UNTRUSTED_EXTERNAL`) and an `exec_policy` reference. Their concrete encoding (field widths, sidecar metadata block layout on FAT32 vs a future filesystem with native fields) is deferred to a later ADR once the foundations exist.

Prerequisite ordering (each step is its own L2/L3 decision; none may be skipped):

1. **Process + per-process address space.** The capability table and sandbox have nothing to attach to while the kernel runs a single ring-0 image with no user/kernel split.
2. **Runtime executable loader.** `kernel.exe` is boot-only today; loader take-over does not exist at runtime.
3. **Object metadata layer.** Either a sidecar metadata block on top of FAT32 or a successor filesystem with native `object_kind` / `trust_state` / `exec_policy` fields.
4. **Capability + sandbox.** Per-process capability tables, capability issuance and a trust root.
5. **Strong-typed executable objects + zero-guess loader.** The full four-layer model, only after steps 1-4.

## 3. Consequences

Positive:

- Future increments get a stable review target; a late, unplanned rewrite of the object/exec model is avoided.
- The four known hard problems (below) are recorded so they are not rediscovered.

Negative and accepted trade-offs:

- No implementation is authorized; the goal is far-horizon and changes nothing observable today.
- The logical model's concrete encoding is left open, so this ADR alone does not make the filesystem or the loader testable.

Obligations and things this decision makes harder:

- The goal cannot be reached without first landing process, address space and a runtime loader, each of which is a separate, non-trivial decision.
- Four hard problems must be resolved in their own ADRs before step 5: (a) capability issuance needs a kernel-held trust root, and "user explicitly authorizes" reintroduces prompt fatigue plus TOCTOU; (b) a content hash stored in the same writable metadata block as the payload is forgeable, so integrity needs a MAC or offline signature, not a plain hash; (c) `interpreter_id` requires a stable object identity independent of path (content- or capability-addressed), which is a new naming layer, not a suffix change; (d) `trust_state` must survive cross-device copy, which fails today whenever the receiving filesystem (e.g. FAT32 or external media) has no place to carry it - the `com.apple.quarantine` problem.

What must be updated in this batch: the ADR index only. No kernel, boot, filesystem, shell or tooling code changes.

## 4. Alternatives considered

| Alternative | Why it was rejected |
| --- | --- |
| Implement the model now (filesystem metadata + runtime loader + capability in one batch) | The kernel has no processes or runtime loader, so capability and sandbox have no mount point; replacing FAT32 breaks ADR-0006. |
| Reject the goal and stay on suffix-based byte streams | Loses a coherent target; the three pain points (extension/content split, CLI/GUI split, unauditable authority) are real and align with the INV invariants. |
| Adopt only "no file extensions" now | Cosmetic: without typing and capability it is pure renaming and adds no safety. |
| Resolve the four hard problems in this ADR | They depend on foundations that do not exist yet; resolving them now would be speculative. |

## 5. Review triggers

- Revisit when a process + per-process address-space model lands (then define the object metadata layer, step 3).
- Revisit when a runtime executable loader lands (then define capability issuance and the trust root, step 4).
- Revisit if ADR-0006 (FAT32) is ever replaced by a filesystem with native per-object metadata fields, which would make step 3 a native field instead of a sidecar.