---
title: Object metadata layer, kernel trust anchor and zero-guess dual-runtime loader
adr_id: ADR-0042
version: 0.3
status: Accepted
owner: funnyddq
last_reviewed: 2027-01-01
deciders: funnyddq
date: 2026-12-25
category: adr
source_of_truth: false
---

# ADR-0042 Object metadata layer, kernel trust anchor and zero-guess dual-runtime loader

## 1. Context

P26 (ADR-0041) gave every user process a capability mask, default-deny handle installation and KEX `KEX_DIR_CAPABILITY` narrowing. It deliberately left the object layer open: the loader still decides whether a file is a program solely by running `kex_validate` on its bytes. Any syntactically valid KEX image on the FAT32 root disk executes when named in `start`, whatever its purpose, and nothing distinguishes a data blob, a script or a native program. ADR-0041 also left `trust_state` and `object_kind` explicitly to P27, and ADR-0032 (the North Star, `Proposed`) names step 3 (object metadata layer) and step 5 (strong-typed executable objects + zero-guess loader) as the remaining increments after step 4 landed in P26.

NFR-05 in `docs/requirements.md` states the acceptance condition directly: an object is loaded only when its object kind is executable and it holds a valid execution capability, and runtime binding reads a typed manifest rather than a file-name extension or a `#!` first line. Roadmap §28 (P27.1) sharpens that into measurable cases: renaming an executable object does not change its execution, and a `BLOB_DATA` or `UNTRUSTED_EXTERNAL` object is refused even with a `.kex` suffix.

Two constraints from ADR-0032's hard problems shape the design. Hard problem (b): a content hash or trust label stored in the same writable block as the payload is forgeable, so integrity and trust need an anchor outside the mutable metadata. Hard problem (d): sidecar metadata on a path does not reliably follow the payload across rename or byte-level copy. FAT32 directory entries themselves cannot carry these fields: the 32-byte entry's attribute byte is fully assigned, and byte 12 (`NTRes`) is used by FAT32 case-folding flags (`0x08`/`0x10`). The three design choices below (embedded KEX `KEX_DIR_OBJECT` record, kernel-resident SHA-256 digest trust anchor, dual native-plus-script runtime dispatch) were selected by the owner on 2026-12-25.

## 2. Decision

### 2.1 Object metadata carrier: embedded `KEX_DIR_OBJECT` (type 11)

Object metadata lives inside the KEX container in a new directory table entry of type **`KEX_DIR_OBJECT = 11`** (the next free value after `KEX_DIR_METADATA` = 10 in KEX v2 §2.3). Because the record travels inside the file's bytes:

- Renaming the file on FAT32 (for example `hello.kex` to `renamed.txt`) changes nothing about its type or trust; the loader never inspects the suffix.
- Byte-level copies to another FAT32 volume carry the metadata with the payload, avoiding sidecar orphaning and path-based metadata swap attacks (hard problem d).
- Non-KEX files on FAT32 (plain text, raw binaries) carry no `KEX_DIR_OBJECT` and are never executable by `start`.

`kex_validate` treats type 11 as a known directory: `KEX_DIR_FLAG_REQUIRED` (`1`) is permitted for types 7 and 11 only, and a type 11 entry must satisfy the existing bounds checks and `size >= 32`, otherwise `kex_validate` returns 4 (reported by `start` as `start: invalid image`). `kex_validate` stays a structural validator: synthetic self-test buffers in `kextest` without type 11 keep passing `kex_validate` and `kex_load_process`.

### 2.2 `KexObjectMeta` record (32 bytes)

| Offset | Field | Type | Meaning and values |
| --- | --- | --- | --- |
| `0x00` | `object_kind` | `u32` | `0` `OBJECT_KIND_UNSPECIFIED`; `1` `OBJECT_KIND_BLOB_DATA`; `2` `OBJECT_KIND_NATIVE_IMAGE`; `3` `OBJECT_KIND_SCRIPT_SOURCE`; `4+` reserved, non-executable |
| `0x04` | `trust_state` | `u32` | Requested trust ceiling: `0` `TRUST_UNTRUSTED_EXTERNAL`, `1` `TRUST_USER_TRUSTED`, `2` `TRUST_SYSTEM_SIGNED` |
| `0x08` | `exec_policy` | `u32` | Requested runtime policy: `0` `EXEC_POLICY_NONE`, `1` `EXEC_POLICY_NATIVE_KEX`, `2` `EXEC_POLICY_HERMES_SCRIPT` |
| `0x0C` | `interpreter_id` | `u32` | Declared runtime identifier: `0` `INTERP_NONE`, `1` `INTERP_HERMES_V1` (built-in Hermes script interpreter v1) |
| `0x10` | `reserved0` | `u64` | `0` |
| `0x18` | `reserved1` | `u64` | `0` |

Object-record parsing (`kex_object_read`) rejects malformed records as `start: invalid image`: a missing `KEX_DIR_OBJECT` is *not* malformed but simply untyped (refused by policy in §2.5); duplicate type 11 entries or non-zero `reserved0`/`reserved1` are malformed (`start: invalid image`). `size >= 32` permits future record extensions without breaking this reader.

### 2.3 Trust root: kernel SHA-256 digest anchor and narrowing `trust_state`

A self-declared `trust_state` alone is forgeable, and a digest stored next to the payload cannot detect edits made together with the payload. P27 therefore anchors trust in a table inside the kernel image itself, which lives on the boot floppy rather than on the writable FAT32 data disk.

1. **Build-time digest computation, after all injections.** `tools/build_os.py` compiles each KEX fixture and appends all directory records (`kex_add_capability`, `kex_add_object`, and the script `KEX_DIR_RESOURCES` payload) first. Only then does it compute `hashlib.sha256(final_image_bytes).digest()` over the complete final file bytes. Hashing after every injection binds `object_kind`, `trust_state`, `exec_policy` and `requested_caps` to the payload: editing any of them invalidates the digest match.
2. **Kernel-resident trust table.** `build_os.py` emits a Tatum assembly unit (`trust_anchors.ttm`, assembled into `trust_anchors.obj` and linked into `kernel.exe`) exporting `trust_anchor_table()` (pointer to `N` records of 32 digest bytes followed by a 4-byte little-endian trust value, stride 36) and `trust_anchor_count()` (`u32`). This is pure `db`/`dd` data plus two tiny accessor functions, matching the existing `font.ttm` pattern and Matum's function-only cross-module linkage. Python uses only `hashlib` and `struct` (INV-05), and output is deterministic (INV-08).
3. **Pure Matum SHA-256.** A new kernel unit `kernel/sha256.mtm` exports `sha256_digest(data: pointer(u8), len: u64, out32: pointer(u8)): void` implementing FIPS-180-4 SHA-256 in pure Matum with no runtime dependencies. A boot self-test checks the FIPS-180 known answers (`""`, `"abc"`, and the 56-byte two-block vector) and reports failure through the existing self-test failure path.
4. **Effective trust formula.** For a loaded file buffer `image[0..size]`, the kernel computes `sha256_digest` and looks up `anchor_trust` in the trust table (`0` when the digest is absent):

   `effective_trust = min(anchor_trust, manifest.trust_state)`

   A `manifest.trust_state > 2` is refused. Execution requires `effective_trust >= TRUST_USER_TRUSTED` (`1`).

Consequently, an unapproved image claiming `TRUST_SYSTEM_SIGNED` gets `anchor_trust = 0` and effective trust `0` (refused), while an image whose digest is in the anchor table with trust `2` can still narrow itself to `TRUST_UNTRUSTED_EXTERNAL` and be refused (a manifest narrows trust, never grants it — the same rule as ADR-0041 capabilities). `TRUST_SYSTEM_SIGNED` in Atalanta P27 means "digest present in the kernel build-time trust anchor with level 2", not an on-disk PKI signature; `KEX_DIR_SIGNATURE` and `KEX_FLAG_SIGNED` remain unimplemented and rejected.

Hard problem (c) (`interpreter_id` path dependence) is answered for P27 by making `interpreter_id` a well-known numeric identifier of a **kernel built-in runtime**, not a filesystem path: `1` is `INTERP_HERMES_V1` inside `kernel.exe`. Dispatching an external interpreter binary by path or content digest is out of scope.

### 2.4 Script payload carrier (`KEX_DIR_RESOURCES`, type 9)

For `EXEC_POLICY_HERMES_SCRIPT` objects, the script source text lives in a `KEX_DIR_RESOURCES` directory entry (type 9, `flags = 0`, `1 <= size <= 4096`, one entry only). Type 9 already exists in KEX v2 for embedded resources, carries no `KEX_DIR_FLAG_REQUIRED`, and therefore passes `kex_validate` with its existing non-required rules and bounds checks.

A script fixture is still a structurally valid KEX container (built by the normal `compile_runtime_kex` helper, with a native `main` that would print a recognizable failure marker such as `script-native-should-not-run` if it were ever mapped and executed). The typed manifest selects the script runtime, so the native segments are never mapped or entered. This gives a direct runtime proof that dispatch followed `exec_policy` rather than the container format or file name.

### 2.5 Zero-guess admission and runtime dispatch table

All policy refusals after a structurally valid `kex_validate` print one stable line, **`start: not permitted`**, free the image buffer, and return to the prompt **before any page is allocated, any process or thread slot is taken, or any script line runs** (no side effects on refusal). Non-KEX files fail `kex_validate` first and keep the existing `start: invalid image` message. File lookup failure messages (`start: file not found`, `start: not a file`, `start: file too large`, `start: no memory`) are unchanged.

The admission gate (`kex_object_admit`) runs in `cmd_start` after `kex_validate` and before thread/process allocation, and is table-driven (INV-03). The dispatch table admits exactly two `(object_kind, exec_policy, interpreter_id)` triples with `effective_trust >= 1`:

| `object_kind` | `exec_policy` | `interpreter_id` | Bound runtime and execution context | Extra gate |
| --- | --- | --- | --- | --- |
| `2` `NATIVE_IMAGE` | `1` `EXEC_NATIVE_KEX` | `0` `INTERP_NONE` | Static KEX loader (`kex_load_process`) in a new ring-3 child process, existing `start` / `start -w` output contract | Caller must hold `CAP_SPAWN` in `g_proc_caps` (Hermes pid 0 holds all classes, so interactive `start` is unaffected); manifest `requested_caps` and `max_memory_bytes` rules from ADR-0041 apply unchanged |
| `3` `SCRIPT_SOURCE` | `2` `EXEC_HERMES_SCRIPT` | `1` `INTERP_HERMES_V1` | Built-in Hermes script runner in the shell context (synchronous, no ring-3 process created) | Pre-validation in §2.6 must pass in full before line 1 runs |

Every other combination — `BLOB_DATA`, `UNSPECIFIED`, reserved kinds, `exec_policy` 0 or unknown, `interpreter_id` mismatch, missing type 11 record — is refused with `start: not permitted`. Enforcing `CAP_SPAWN` for native child creation in `start` gives ADR-0041's declared `CAP_SPAWN` class its first concrete check without changing any profile grant (`default` profile passed to the child stays `0x5` unless `--caps=` overrides it).

`spawn hello` continues to load the kernel-embedded `hello.kex` blob, which `build_os.py` also post-processes to carry `KEX_DIR_OBJECT` so its embedded bytes and the disk `hello.kex` share the same object metadata.

### 2.6 Hermes script runtime (`INTERP_HERMES_V1`) semantics

The script runner executes Hermes command lines through the existing `shell_exec()` path (so variable expansion, pipelines and redirection behave identically to interactive Hermes) with strict pre-validation and state isolation:

- **Line rules**: the `KEX_DIR_RESOURCES` payload is split on `\n` (a preceding `\r` is stripped). Embedded NUL bytes are forbidden. Blank lines and lines whose first non-space byte is `#` are ignored as comments — a leading `#!...` line is therefore treated purely as a comment and never consulted for an interpreter path. At most **32** non-comment command lines are allowed, each at most **119** trimmed bytes (fits `g_cmd[128]` with margin).
- **Forbidden commands**: recursion and shell-lifetime control are blocked by a table of forbidden command names (`start`, `spawn`, `kill`, `halt`, `reboot`, `exit`, `dbg`). To close pipeline bypasses, each command line is split on `|` and the first whitespace-delimited token of **every** stage is checked against this table.
- **Pre-validation before side effects**: all lines are checked against the size, line-count, NUL and forbidden-command rules *before* executing line 1. If any check fails, `start` prints `start: not permitted` and executes **zero** lines.
- **State save and restore**: before executing, the runner saves `g_cmd` (128 bytes), `g_cmd_len`, `g_cwd_cluster`, the current cwd path buffer and `g_stdin_active`/`g_stdin_len`, and clears `g_stdin_active` during the script so an outer pipeline cannot feed stale stdin into script commands. After the last line it restores all saved state and prints **`script ok\n`** through `kputs`.
- **`-w` flag and output**: script execution is synchronous in the shell context, so `start <script>` and `start -w <script>` run identically and print the script command output followed by `script ok`. Neither `start ok id=...` nor `wait ok id=...` is printed for scripts because no thread is spawned. Individual command failures inside a pre-validated script emit that command's normal Hermes error text and the script proceeds to the next line, ending with `script ok`.

### 2.7 Build pipeline reordering and FAT32 seeding

Because the kernel binary embeds the SHA-256 digests of the final disk KEX fixtures, `build()` in `tools/build_os.py` reorders two independent steps: compile user KEX fixtures and inject capability/object/resource directories **before** compiling the kernel units, generate `trust_anchors.ttm` from those final fixture bytes, then compile kernel units (adding `kernel/sha256.mtm`) and link `trust_anchors.obj` alongside the existing objects. `hello.kex` receives its `KEX_DIR_OBJECT` before `build_hello_kex` embeds it. Neither `matumc`, `tatum` nor `tatum-link` changes. `tools/fat32_format.py` is expected to remain unchanged, with new files passed through the existing `format_fat32(kex_files)` parameter as in TC-044 (if a non-`/bin` seed path is needed, the card records it as a deviation).

Existing KEX fixtures (`hello`, `args`, `fileio`, `iotest`, `sleep`, `capcon`, `capfs`, `capnone`, `capmem`) all receive `KexObjectMeta` with `NATIVE_IMAGE`, `trust_state = SYSTEM_SIGNED`, `exec_policy = EXEC_NATIVE_KEX`, `interpreter_id = 0` and anchor trust level 2, so all 27 existing boot rounds and their expected outputs remain unchanged. `kex_add_capability` is generalized internally into a multi-directory injector (or paired with `kex_add_object` that appends into the same free area after the last directory payload, before file offset 4096 and before segment data) so an image carrying both a type 7 manifest and a type 11 object record never overwrites one with the other; both recompute `header_crc32` with `zlib.crc32` and bump `dir_count`.

### 2.8 New fixtures and observability

P27 seeds these additional `/bin` entries (exact expected strings are verified in the `kex_objects` boot round):

| Path | Object record and anchor state | Expected `start` behavior |
| --- | --- | --- |
| `/bin/renamed.txt` | Byte-identical copy of the final `hello.kex` (digest matches `hello.kex` anchor) | Runs as native KEX despite `.txt` suffix; output matches `hello` |
| `/bin/scriptobj.kex` | `SCRIPT_SOURCE`, manifest trust `USER_TRUSTED`, anchor trust `1`, `exec_policy = EXEC_HERMES_SCRIPT`, `interpreter_id = 1`, resource lines include a `#! ...` comment line and Hermes commands | Runs as script, ignores `#!` line as comment, prints script lines and `script ok`, never prints the native `main` marker |
| `/bin/script.txt` | Byte-identical copy of `scriptobj.kex` | Same script output and `script ok` despite `.txt` suffix |
| `/bin/blob.kex` | `object_kind = BLOB_DATA`, `exec_policy = EXEC_POLICY_NONE`, anchor trust `1` | `start: not permitted`, no child thread/process created |
| `/bin/untrusted.kex` | `NATIVE_IMAGE`, `trust_state = UNTRUSTED_EXTERNAL (0)`, digest present in anchor table at trust `2` (effective trust `min(2,0) = 0`) | `start: not permitted` |
| `/bin/forged.kex` | `NATIVE_IMAGE`, `trust_state = SYSTEM_SIGNED (2)`, but payload digest **not** in the anchor table | `start: not permitted` |
| `/bin/plain.kex` | Plain text bytes (not a KEX container) | `start: invalid image` (fails `kex_validate`) |
| `/bin/legacy.kex` | Valid KEX with capability manifest but **no** `KEX_DIR_OBJECT` | `start: not permitted` (default-deny on untyped KEX) |
| `/bin/mismatch.kex` | `object_kind = NATIVE_IMAGE` paired with `exec_policy = EXEC_HERMES_SCRIPT` and `interpreter_id = 1` | `start: not permitted` |
| `/bin/badscript.kex` | Valid `SCRIPT_SOURCE` whose resource text has a safe first command line and a later line invoking `start ...` (or a stage after `\|` invoking `start`) | `start: not permitted` from pre-validation, and the first safe line's output is **not** emitted (zero partial side effects) |

No new Hermes built-in command and no new syscall number are added; `caps` and `getcaps` are unchanged.

### 2.9 Non-goals (this increment)

- No PKI signature verification (`KEX_DIR_SIGNATURE` / Ed25519 / ECDSA) and no change to `KEX_FLAG_SIGNED` rejection; the kernel trust anchor is a build-time SHA-256 digest table on the boot floppy.
- No FAT32 on-disk format change, sidecar metadata files or custom FAT32 directory entry attributes.
- No external interpreter object loaded from disk by path or content address; `interpreter_id` names only kernel built-in runtimes (`INTERP_HERMES_V1`).
- No execution of `BLOB_DATA`, `APP_BUNDLE` or `SYSTEM_DRIVER` objects; `APP_BUNDLE` and `SYSTEM_DRIVER` names are not even admitted enum values in §2.2.
- No user thread-creation syscall and therefore no new runtime `max_threads` enforcement beyond ADR-0041's existing record handling (see §5); `CAP_FS_WRITE` remains ungranted and file handles remain read-only.
- No change to `boot/`, `kernel/isr.ttm`, the boot/handoff contract (INV-07) or COM1 console formatting rules.

## 3. Consequences

Positive:

- Execution becomes default-deny with respect to typed object identity: an unlabelled `.kex` file, a data blob with a `.kex` name, an untrusted or forged image, and a plain text file all fail without guessing or side effects.
- Renaming files does not change execution, and byte-level copies keep their type and trust binding (solves ADR-0032 hard problem d for byte copies).
- Trust is anchored in the kernel image on the boot floppy, and hashing after all manifest injections prevents post-hash metadata tampering (solves hard problem b for a build-provisioned root of trust without PKI).
- Two real runtimes (`EXEC_NATIVE_KEX` and `EXEC_HERMES_SCRIPT`) share one typed dispatch table, proving NFR-05's "manifest-bound object is dispatched to its declared runtime" with positive native and script examples and a negative `#!`-independence example. On implementation, NFR-05 moves to `Implemented` and a new P27 functional requirement (numbered at implementation) covers P27.

Negative and accepted trade-offs:

- Legacy third-party KEX images without `KEX_DIR_OBJECT` stop being launchable via `start` from disk until a tool injects the record (intentional default-deny break; `start` on such files prints `start: not permitted`).
- The build pipeline order changes and `kernel.exe` now depends on fixture bytes, so every fixture change rebuilds and re-hashes into the kernel; floppy image hash and size change accordingly (still byte-deterministic, INV-08).
- SHA-256 over a fixture on load costs CPU cycles in Bochs (tens of KiB per launch, small compared with FAT32 cluster reads and process setup), and each `start` of a trusted disk KEX runs the digest pass.
- `SYSTEM_SIGNED` trust is only as strong as the boot floppy build; it is not a vendor PKI chain and does not protect against an attacker who replaces the boot floppy image itself.
- Scripts run in the shell context, so a pre-validated script's non-forbidden commands can still modify files via redirection or variables within Hermes's existing limits; state restore protects command buffer and cwd, not file writes made by script commands.

Obligations created by this decision (discharged at implementation):

- Update [`../kex-executable-format.md`](../kex-executable-format.md): §2.3 `KEX_DIR_OBJECT` (11), §3.4 `KexObjectMeta` layout/validation and script resource convention, §4 loader contract steps 2–3 object admission and runtime dispatch, and §4.1 notes (syscall table unchanged).
- Add the P27 functional requirement (new FR number allocated at implementation) to [`../requirements.md`](../requirements.md) and [`../traceability.md`](../traceability.md), and move NFR-05 to `Implemented` with measured evidence links.
- Update [`../high-level-design.md`](../high-level-design.md) (object metadata, trust anchor, `sha256.mtm` unit, dual-runtime dispatch and script runner), [`../testing.md`](../testing.md) (Boot 28 `kex_objects`, 28 boot rounds, updated check counts), [`../plan/roadmap.md`](../plan/roadmap.md) §28, [`../development-status.md`](../development-status.md) and [`../../tracking/development-log.md`](../../tracking/development-log.md).
- Regenerate `tools/golden-images.sha256` from measured deterministic builds (both images change: kernel grows with SHA-256 and trust table and gains `KEX_DIR_OBJECT`-bearing fixtures) and regenerate `docs/context-map.md` and `.ai` indexes.

## 4. Alternatives considered

| Alternative | Why it was rejected |
| --- | --- |
| FAT32 sidecar metadata files per object | Path-bound sidecars separate from the payload on rename or byte-copy (hard problem d), can be swapped onto another payload or orphaned, and clutter `ls`. ADR-0041 already rejected encoding policy in sidecars/names. |
| Custom bytes in FAT32 directory entries | No unallocated custom field exists in a standard 32-byte entry (`attr` byte 11 fully assigned; byte 12 `NTRes` carries case-folding flags); non-standard entries risk breaking FAT32 tooling. |
| Self-declared `trust_state` without a kernel digest anchor | A forged image simply writes `trust_state = SYSTEM_SIGNED`; the label has no security force (hard problem b). |
| Plain content hash stored in the object metadata block | Hash and payload live in the same writable container, so an attacker replaces both; ADR-0032 hard problem (b) explicitly warns against this. Hashing in the kernel trust table avoids it. |
| Full `KEX_DIR_SIGNATURE` Ed25519 verification now | Requires a new pure-Matum asymmetric verifier and key/certificate handling with no third-party runtime (INV-05); disproportionate risk for P27 when a kernel-resident digest allowlist already anchors trust deterministically. Revisit as a later ADR. |
| Compute trust digest before appending object/capability directories | Leaves `trust_state`, `exec_policy` and `requested_caps` outside the hashed bytes, so an attacker can flip them without invalidating the digest. The digest must cover the final file bytes after all injections. |
| Single native runtime only, `SCRIPT_SOURCE` refused | Passes rename/refusal tests but has only one bound runtime, leaving NFR-05's "dispatched to its declared runtime" without a positive cross-runtime dispatch proof. |
| Execute script lines streaming without pre-validation or without saving shell state | A forbidden line late in the script would leave partial effects from earlier lines, and `g_cmd`/cwd mutation would corrupt the interactive shell session. |
| Put object admission inside `kex_load_process` | Would break `kextest` synthetic 196-byte test images that legitimately test the structural KEX loader; admission belongs in the `cmd_start` policy layer while `kex_validate` checks type 11 bounds. |

## 5. Review triggers

- Revisit when an Ed25519/PKI signer and pure-Matum verifier land: replace or augment the build-time digest allowlist with `KEX_DIR_SIGNATURE` verification and `trust_state` bound to signer identity, and revisit `KEX_FLAG_SIGNED`.
- Revisit when an external interpreter object (e.g. a language runtime KEX) needs loading: replace or extend numeric built-in `interpreter_id` with content-addressed interpreter identity to address ADR-0032 hard problem (c) for external runtimes.
- Revisit when a user-mode thread-creation syscall lands: enforce `KexCapability.max_threads` against per-process live thread counts (P27 has no thread-creation syscall, so a non-zero `max_threads` check on the mandatory single main thread would be vacuous and is deliberately not faked).
- Revisit when `USER_TRUSTED` issuance needs operator-scoped management beyond build-time anchor levels: define a persistent trust store or operator trust command with explicit lifetime rules.
