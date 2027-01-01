---
title: Capability rights masks, default-deny handle inheritance and KEX capability manifest enforcement
adr_id: ADR-0041
version: 0.3
status: Accepted
owner: funnyddq
last_reviewed: 2027-01-01
deciders: funnyddq
date: 2026-12-25
category: adr
source_of_truth: false
---

# ADR-0041 Capability rights masks, default-deny handle inheritance and KEX capability manifest enforcement

## 1. Context

P25 (ADR-0039) gave every user process a fixed 8-slot handle table (`0/1/2` console, `3..7` read-only FAT32 files) and the validated syscalls 2..9 with a stable negative error table. That table is a *kind* table, not an *authority* table: `proc_handles_init` installs the console handles for every new process unconditionally, `handle_open` hands a read-only file handle to any process that names a path, and the kind checks (`kind == 1` console, `kind == 2` file) are the only access control in `kernel/kernel.mtm`. Every process therefore exercises exactly the same authority, and nothing in the kernel records what a given image is allowed to do.

ADR-0032 (North Star, `Proposed`) sequences the remaining work and makes step 4 - "Capability + sandbox: per-process capability tables, capability issuance and a trust root" - a precondition of step 5 (strong-typed executable objects and a zero-guess loader). Step 4 has no mount point today: there is no per-process rights state, no issuance point and no trust root, so "default-deny" cannot be expressed at all.

The KEX v2 format already reserves the hook. [`../kex-executable-format.md`](../kex-executable-format.md) §3.3 defines `KEX_DIR_CAPABILITY` (directory type 7) and the 24-byte `KexCapability` record with `requested_caps`, `max_memory_bytes` and `max_threads`. The kernel loader ignores directory types and rejects *every* directory entry that carries `KEX_DIR_FLAG_REQUIRED` (`kex_validate` returns 4), so a capability manifest is neither honored nor specifically refused today: the reserved type is a specification-only hook.

Two measured facts make the manifest usable without touching the toolchain. A `matumc`-produced static image has a 72-byte header, the segment table at offset 72, an *empty* directory table at offset 120 and its first loadable bytes at file offset 4096; a `tatum-link`-produced image has the same shape with the directory table at offset 168. The 72-byte header checksum is CRC-32/IEEE with the checksum field zeroed, which the Python standard library reproduces exactly (`zlib.crc32` over the first 72 bytes with bytes 68..71 cleared equals the stored `header_crc32` of both image kinds). A build-time post-processor can therefore append a directory entry and a manifest payload into the free area, bump `dir_count` and recompute the checksum - with the Python standard library only (INV-05) and byte-deterministic output (INV-08).

This ADR decides the P26 shape: what a capability is, where it lives, who issues it, how an image narrows it, and how the kernel refuses a call that exceeds it. It does not introduce object metadata, trust states or a typed loader; those are P27 (ADR-0032 steps 3 and 5).

## 2. Decision

### 2.1 Capability classes

A capability is one bit of a 64-bit mask. Atalanta defines four classes in P26.

| Class | Bit | Meaning | Usable in P26 |
| --- | --- | --- | --- |
| `CAP_FS_READ` | `0x0000000000000001` | Open a regular FAT32 file for reading and read from it | yes |
| `CAP_FS_WRITE` | `0x0000000000000002` | Open a regular file for writing and write to it | declared, reserved (no writable handle exists) |
| `CAP_CONSOLE` | `0x0000000000000004` | Use the console handles (stdin/stdout/stderr) and `putstr` | yes |
| `CAP_SPAWN` | `0x0000000000000008` | Create a child process | declared, reserved (no process-creation syscall exists) |

Bits outside this table are reserved. A request that names a reserved bit never widens authority: the kernel ignores unknown bits. The `KexCapability.reserved` field keeps its documented meaning; P26 does not repurpose it.

### 2.2 Per-process capability table

Each process slot carries one 64-bit effective mask `g_proc_caps[pid]` (4 process slots, ADR-0036). The mask is written once at process creation and never changes while the process lives. P26 adds no syscall that changes it.

### 2.3 Issuance: trust root, grant profile, manifest intersection

Three inputs decide the effective mask.

1. **Trust root.** The kernel holds the root of trust: the Hermes shell process (pid 0) holds every defined class. A child can never hold a class its creator does not hold.
2. **Grant profile.** The creator selects a named profile from a fixed table. `start` selects it with `--caps=<profile>`; `spawn hello` uses `default`.

   | Profile | Mask | Classes |
   | --- | --- | --- |
   | `default` | `0x0000000000000005` (`CAP_FS_READ \| CAP_CONSOLE`) | file read, console |
   | `console` | `0x0000000000000004` (`CAP_CONSOLE`) | console |
   | `none` | `0x0000000000000000` | none |

3. **Image manifest.** If the image carries a `KEX_DIR_CAPABILITY` directory, its `requested_caps` is read and the effective mask is the **intersection** of the grant profile and the request. A manifest can only narrow the grant; it can never widen it. An image without a manifest keeps the full grant profile.

`effective = profile_mask AND (manifest_present ? manifest.requested_caps : ALL_DEFINED)`

The manifest is a *restriction*, never a grant. This is the concrete answer to ADR-0032's hard problem (a): there is no user prompt and no TOCTOU window between a prompt and the load. The kernel is the trust root, the operator picks the profile at the shell, and the image may only take authority away from itself.

### 2.4 Default-deny handle installation

The handle table stays 8 slots per process, but installation becomes conditional.

- Console handles `0` (stdin), `1` (stdout) and `2` (stderr) are installed **only** when `CAP_CONSOLE` is in the effective mask. A process without it owns no console handle at all, so `write(1, ...)` fails with the existing `-9` (bad descriptor) because the slot is free.
- File handles are **never** inherited: a child starts with no open file. Inheriting an open file needs a process-creation syscall, which P26 does not have.
- A denied capability has no side effect: no handle is installed, no page is mapped, no byte is written.

### 2.5 Syscall to capability class mapping and the new error code

The capability gate runs after the existing handle checks and before the operation. Class-less syscalls stay unconditional.

| Syscall | Class required | Note |
| --- | --- | --- |
| 0 `putstr` | `CAP_CONSOLE` | direct console write, no handle involved |
| 1 `exit` | none | |
| 2 `open` | `CAP_FS_READ` | P26 opens read-only only |
| 3 `read` | `CAP_FS_READ` (file handle) or `CAP_CONSOLE` (console handle) | the class follows the handle kind |
| 4 `write` | `CAP_FS_WRITE` (file handle) or `CAP_CONSOLE` (console handle) | |
| 5 `close` | none | releasing one's own handle |
| 6 `wait` | none | observing a child's exit code |
| 7 `getpid` | none | |
| 8 `yield` | none | |
| 9 `sleep` | none | |
| 10 `getcaps` (new) | none | returns the caller's effective mask |

A syscall whose class is missing from the effective mask returns **`-1` (EPERM)**. This is the only new error code in P26. The ADR-0039 table (`-2`, `-3`, `-9`, `-12`, `-14`, `-16`, `-21`, `-22`, `-24`, `-27`, `-36`, `-38`) is unchanged, and handle-level denials keep their existing codes, so the `iotest` fixture's 27 expectations stay valid.

For `open` the class check runs before the path is resolved, so a process without `CAP_FS_READ` learns nothing about the filesystem: it receives `-1` for every path, existing or not.

### 2.6 KEX capability manifest parsing

The loader treats `KEX_DIR_CAPABILITY` (type 7) as a known directory.

- `kex_validate` accepts a directory entry of type 7 even when it carries `KEX_DIR_FLAG_REQUIRED`; every other type with the required flag is still rejected with the existing code 4. The directory bounds checks are unchanged.
- The manifest record is the 24-byte `KexCapability` of KEX v2 §3.3 located at the entry's `file_offset`, with `size >= 24`. A short or out-of-bounds record makes the image invalid.
- `requested_caps` is the image's request (§2.3). `max_memory_bytes` is enforced: when non-zero, the image's total loadable memory (the sum of the `KEX_SEG_LOAD` and `KEX_SEG_STACK` `mem_size` values) must not exceed it, otherwise the load is refused with `start: not permitted`. `max_threads` is recorded but not enforced, because P26 has no thread-creation syscall; it becomes enforceable in P27.

The manifest is read while the image buffer is still alive, so `kex_load_process` computes and stores the effective mask itself.

### 2.7 Build-time manifest generation

`tools/build_os.py` post-processes a compiled KEX image to add a manifest, using the Python standard library only.

1. Write the 24-byte `KexCapability` payload into the free area directly after the directory table.
2. Write a `KexDirEntry` (type 7, flags 0, `file_offset`, `size = 24`) at the end of the directory table.
3. Set `dir_count` in the header.
4. Recompute `header_crc32` over the 72-byte header with the checksum field zeroed (CRC-32/IEEE, identical to `zlib.crc32`).

The image bytes stay deterministic (INV-08) and no Matum or Tatum change is needed. A manifest-bearing fixture is seeded into `/bin` by `tools/fat32_format.py` exactly like the current KEX fixtures.

### 2.8 Introspection

- **Syscall 10 `getcaps()`** returns the caller's effective mask as a 64-bit value, sign-extended into RAX like the other syscalls.
- **Hermes command `caps`** prints the grant profile table so an operator can see the ceiling before launching anything:

```
profile default mask=0x0000000000000005 classes=fs_read,console
profile console mask=0x0000000000000004 classes=console
profile none mask=0x0000000000000000 classes=none
```

`caps` joins the built-in command list (37 commands; `shell_command_names()` holds 36 today), which is covered by `help` and by the ADR-0029 command-name Tab completion.

### 2.9 Hermes `start` syntax

```
start [--caps=<profile>] [-w] <path> [args...]
```

The option tokens before the path are parsed in any order. `-w` keeps its meaning. `--caps=<profile>` selects the grant profile (`default`, `console`, `none`); an unknown profile is refused with `start: bad profile`, and an unknown option with `start: bad option`. Without `--caps=` the profile is `default`. The image's manifest still narrows the result, so `start --caps=console /bin/x.kex` cannot grant more than the console class even if the image asks for file access.

### 2.10 Non-goals (this increment)

- No object metadata, `object_kind`, `trust_state` or `exec_policy`; those are P27 (ADR-0032 steps 3 and 5).
- No user-mode process-creation syscall; handle inheritance beyond the console trio is therefore not expressible in P26.
- No writable file handles: `CAP_FS_WRITE` is declared but nothing grants it.
- No signature verification (`KEX_DIR_SIGNATURE`) and no MAC or offline signature; ADR-0032's hard problem (b) stays open.
- No change to the KEX v2 format itself and no change to the existing `user/runtime.ttm` wrappers; `getcaps` is added to the runtime stub.
- No change to the bootloader, the boot and handoff contract (INV-07) or the COM1 console output contract.

## 3. Consequences

Positive:

- The kernel records what each process may do, and an image can confine itself by its own manifest without any shell change.
- The trust root is explicit and prompt-free: the operator picks the profile, the image may only narrow it.
- The reserved KEX capability directory stops being a specification-only hook and becomes load-time policy.
- NFR-05 moves from "no implementation" to "step 4 of 5 implemented"; it stays `Deferred` as a whole.

Negative and accepted trade-offs:

- The mask is flat: every class is equally trusted and there is no per-object right. A file opened by a capable process is not itself restricted, so "this process may read /etc but not /home" is not expressible in P26; that needs P27's object metadata layer.
- The profile names are coarse. An operator cannot express a per-path policy without P27.
- The manifest is produced by a build-time post-processor, so the toolchain does not own it yet. A hand-written image can understate its request, but because a manifest is a restriction and never a grant, a lying image can only lose authority, never gain it.
- `caps` and `getcaps` extend the syscall table and the built-in command list.

Obligations created by this decision (discharged at implementation):

- Add the new P26 functional requirement (numbered at implementation) to [`../requirements.md`](../requirements.md) and [`../traceability.md`](../traceability.md).
- Give [`../kex-executable-format.md`](../kex-executable-format.md) §3.3 the concrete Atalanta bit encoding of `requested_caps` and the manifest validation rules.
- Update [`../high-level-design.md`](../high-level-design.md), [`../testing.md`](../testing.md), [`../plan/roadmap.md`](../plan/roadmap.md) §27, [`../development-status.md`](../development-status.md) and [`../../tracking/development-log.md`](../../tracking/development-log.md).
- Regenerate `tools/golden-images.sha256` (both images change: the kernel and the new fixtures) and the generated indexes.

## 4. Alternatives considered

| Alternative | Why it was rejected |
| --- | --- |
| Keep the kind table and add a per-process "restricted" boolean | A boolean cannot express "console but no file read"; every new right would need a new flag and a new branch in the syscall path. |
| Let the manifest grant authority (effective = profile OR manifest) | The image could then widen its own authority, which is exactly the trust inversion ADR-0032 rejects; the kernel would trust the payload it is about to run. |
| Ask the operator to confirm each launch ("may this program read files?") | Prompt fatigue plus a TOCTOU window between the prompt and the load - ADR-0032's hard problem (a). |
| Encode the capability set in the file name or in a sidecar file | Reintroduces name-based typing, which the North Star removes. |
| Make the trust root per-user instead of per-process | The kernel has no user accounts; the shell process is the only issuer today, and a user concept belongs to P27's trust model. |
| Enforce the manifest in the shell instead of in the kernel | The shell is not a security boundary: a user program must not reach an object the kernel refuses. |
| Give every process the full class set and rely on the manifest to narrow it | Equivalent to `default` with extra steps, but it makes the issuer's grant invisible and lets a future non-shell creator inherit authority by accident. |

## 5. Review triggers

- Revisit when P27 introduces the object metadata layer: the per-path restriction that P26 cannot express lands there, and `CAP_SPAWN` and `CAP_FS_WRITE` may become enforceable.
- Revisit when a user-mode process-creation syscall appears: handle inheritance beyond the console trio becomes expressible and the "no inheritance" rule of §2.4 must be revisited.
- Revisit when Matum or Tatum own the KEX directory table: the build-time post-processor (§2.7) can move into the toolchain.
- Revisit if the ADR-0032 step-5 review changes the class list or the trust model.
