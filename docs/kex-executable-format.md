---
title: KEX v2 Executable Format Specification and Atalanta Design
doc_id: KEX-FORMAT
version: 0.8
status: Accepted
owner: funnyddq
last_reviewed: 2026-12-29
category: design
source_of_truth: false
---

# KEX v2 Executable Format Specification and Atalanta Design

> **Status note.** This accepted document defines the KEX v2 disk format. ADR-0036 defines the Atalanta implementation scope. The owner approved the 72-byte header and a dedicated ABI flag on 2026-12-25.

KEX (Kernel Executable) is an executable-file format designed for a modern self-hosted OS kernel, with no historical baggage. It absorbs the useful parts of ELF, PE and Mach-O into a three-layer layout — **fixed header + load segment table + extensible directory table** — to balance loader simplicity, runtime security and future backward compatibility.

## Core design philosophy

1. **Extensible directory table.** Extension features are not hard-coded into the header; they are attached through a PE-`DataDirectory`-style directory table. When compression, signing, debug or sandbox features are added later, an older kernel can safely skip unknown optional entries — giving **backward compatibility**.
2. **Load view vs. link/metadata view.** The load view (Segments) is strictly separated from the metadata/tool view (Directory / Extended Tables). The kernel loader parses only the former; the dynamic linker, debugger and packaging tools parse the latter.
3. **Native security and modern features.** W^X memory protection, PIE/ASLR, TLS (thread-local storage), dynamic linking/relocation, and digital signatures / capability manifests are first-class citizens.

## 1. File layout

Little-endian throughout. All core structures are naturally aligned to 8 bytes to avoid unaligned accesses.

```text
+--------------------------------------------------+  Offset: 0x0000
|             KEX File Header (72B)                |  Fixed: magic, arch, directory entry
+--------------------------------------------------+  Offset: 0x0048
|            Segment Table (N * 48B)               |  Load view: how the kernel mmaps pages
+--------------------------------------------------+
|           Directory Table (M * 24B)              |  Ext view: dynamic link, reloc, signature, metadata
+--------------------------------------------------+  (advised to align to page_size, e.g. 4KB)
|                                                  |
|        Loadable Raw Data (Code / Data)           |  .text, .rodata, .data binary contents
|                                                  |
+--------------------------------------------------+  (optional, 8B/16B aligned)
|    Extended Tables (DynSym, StrTab, Reloc, etc.) |  dynamic symbol, string, relocation tables
+--------------------------------------------------+
|    Optional Metadata (Debug, Signature, Cap)     |  debug info, signature, capability manifest
+--------------------------------------------------+
```

## 2. Core data structures (Matum)

The reference specification is written in C11/`stdint.h`; Atalanta expresses every structure as a Matum `struct` and every named constant as a Matum `let` binding (see [c-coding-style.md](c-coding-style.md) §2 for the naming rules). Field types map `uint8_t` → `u8`, `uint16_t` → `u16`, `uint32_t` → `u32`, `uint64_t` → `u64`, `int64_t` → `i64`.

### 2.1 File header (`KexHeader`)

```matum
let KEX_MAGIC: u32 = 0x58454B7F;   // little-endian bytes 7F 4B 45 58 = "\x7FKEX" (like ELF's \x7FELF)
let KEX_MAJOR_VER: u16 = 2;        // major version: bumped on incompatible change; old kernels refuse to load
let KEX_MINOR_VER: u16 = 0;        // minor version: bumped on backward-compatible additions

// KexArch — target ISA (stored as u16)
let KEX_ARCH_NONE: u16 = 0;
let KEX_ARCH_X86_64: u16 = 1;
let KEX_ARCH_AARCH64: u16 = 2;
let KEX_ARCH_RISCV64: u16 = 3;
let KEX_ARCH_LOONGARCH64: u16 = 4;

// KexAbi — ABI, endianness and word size
let KEX_ABI_SYSV: u16 = 0;
let KEX_ABI_CUSTOM: u16 = 1;

// KexType — file type
let KEX_TYPE_EXEC: u16 = 1;        // static/dynamic executable
let KEX_TYPE_DYN: u16 = 2;         // shared library (.kso) or fully position-independent executable (PIE)
let KEX_TYPE_REL: u16 = 3;         // relocatable object (.ko / kernel module)
let KEX_TYPE_CORE: u16 = 4;        // core dump

// global flags (u32)
let KEX_FLAG_PIE: u32 = 0x00000001;            // 1u << 0: position independent, kernel may enable ASLR
let KEX_FLAG_STATIC: u32 = 0x00000002;         // 1u << 1: fully static, no userland dynamic loader
let KEX_FLAG_SIGNED: u32 = 0x00000004;         // 1u << 2: carries a signature directory, kernel must verify
let KEX_FLAG_HAS_DEBUG: u32 = 0x00000008;      // 1u << 3: carries debug info
let KEX_FLAG_NO_EXEC_STACK: u32 = 0x00000010;  // 1u << 4: force a non-executable stack (NX stack)
let KEX_FLAG_ABI_CUSTOM: u32 = 0x00000020;     // 1u << 5: KEX_ABI_CUSTOM; clear means KEX_ABI_SYSV

struct KexHeader {
    magic: u32;              // 0x00, must equal KEX_MAGIC
    major_ver: u16;          // 0x04
    minor_ver: u16;          // 0x06
    arch: u16;               // 0x08, enum KexArch
    type: u16;               // 0x0A, enum KexType
    flags: u32;              // 0x0C, KEX_FLAG_*
    entry_vaddr: u64;        // 0x10, entry virtual address (relative to base when PIE)
    seg_table_off: u64;      // 0x18, segment table file offset
    seg_count: u32;          // 0x20, segment count
    seg_entry_size: u32;     // 0x24, sizeof(KexSegment) = 48
                             //       [upgrade key] when future segments grow, older kernels
                             //       stride by seg_entry_size and skip the extra bytes
    dir_table_off: u64;      // 0x28, directory table file offset
    dir_count: u32;          // 0x30, directory entry count
    dir_entry_size: u32;     // 0x34, sizeof(KexDirEntry) = 24
    preferred_base: u64;     // 0x38, preferred load base (must load here when not PIE)
    page_size_shift: u32;    // 0x40, minimum page alignment (12 = 4KB, 14 = 16KB, 16 = 64KB)
    header_crc32: u32;       // 0x44, header checksum (this field is zeroed while computing)
}
// field sum = 0x48 (72 bytes)
```

The header is exactly 72 bytes. The ABI is encoded in bit 5 of `flags`, with zero selecting `KEX_ABI_SYSV` and one selecting `KEX_ABI_CUSTOM`. Atalanta accepts only the custom ABI. Compute `header_crc32` over all 72 header bytes with bytes 0x44–0x47 zeroed, using the standard reflected CRC-32/IEEE polynomial 0xEDB88320, initial value 0xFFFFFFFF and final XOR 0xFFFFFFFF.

> **Backward-compatibility key.** Because `seg_entry_size` and `dir_entry_size` are stored explicitly, a future version that appends fields to these structures lets an older loader keep walking entries with `ptr += header.seg_entry_size` and ignore the new bytes instead of crashing.

### 2.2 Segment table entry (`KexSegment`, 48 bytes)

A segment maps directly onto the kernel's virtual-memory paging unit.

```matum
// KexSegType (u32)
let KEX_SEG_NULL: u32 = 0;            // empty segment, ignore
let KEX_SEG_LOAD: u32 = 1;            // loadable segment (code/data/BSS)
let KEX_SEG_TLS: u32 = 2;             // TLS template (.tdata + .tbss)
let KEX_SEG_STACK: u32 = 3;           // stack hint (mem_size = suggested initial stack size)
let KEX_SEG_INTERP: u32 = 4;          // dynamic loader path (e.g. "/lib/kld.kso")
let KEX_SEG_RO_AFTER_RELOC: u32 = 5;  // made read-only after relocation (GNU_RELRO analogue)

// permission and attribute flags (u32)
let KEX_PERM_R: u32 = 0x00000001;          // 1u << 0: readable
let KEX_PERM_W: u32 = 0x00000002;          // 1u << 1: writable
let KEX_PERM_X: u32 = 0x00000004;          // 1u << 2: executable
let KEX_SEG_COMPRESSED: u32 = 0x00000100;  // 1u << 8: file data compressed (e.g. LZ4/Zstd)
let KEX_SEG_SHARED: u32 = 0x00000200;      // 1u << 9: allow cross-process sharing of read-only pages
let KEX_SEG_HUGEPAGE: u32 = 0x00000400;    // 1u << 10: prefer huge pages (2MB/1GB)

struct KexSegment {
    type: u32;             // 0x00, enum KexSegType
    flags: u32;            // 0x04, KEX_PERM_* | KEX_SEG_*
    file_offset: u64;      // 0x08, data file offset (may be 0 for pure ZERO/BSS)
    vaddr: u64;            // 0x10, target virtual address (relative when PIE)
    file_size: u64;        // 0x18, bytes occupied in the file
    mem_size: u64;         // 0x20, bytes occupied in memory (mem_size >= file_size, excess zeroed)
    align: u64;            // 0x28, alignment (power of two, usually >= 1 << page_size_shift)
}
// field sum = 0x30 (48 bytes)
```

### 2.3 Directory entry (`KexDirEntry`, 24 bytes)

Every feature beyond "basic memory loading" is attached through the directory table.

```matum
// KexDirType (u32)
let KEX_DIR_NONE: u32 = 0;
let KEX_DIR_DYNAMIC: u32 = 1;         // dynamic-link config (dependency list, INIT/FINI hooks)
let KEX_DIR_DYNSYM: u32 = 2;          // dynamic symbol table (exported/imported functions, variables)
let KEX_DIR_STRTAB: u32 = 3;          // string table (for symbols and dependency names)
let KEX_DIR_RELOC: u32 = 4;           // relocation table (supports ASLR and dynamic libs)
let KEX_DIR_HASH: u32 = 5;            // symbol hash table (speeds up dynamic linking)
let KEX_DIR_SIGNATURE: u32 = 6;       // digital signature and certificate chain (e.g. Ed25519 + SHA-256)
let KEX_DIR_CAPABILITY: u32 = 7;      // sandbox capability manifest (syscalls / hardware / network)
let KEX_DIR_DEBUG_INFO: u32 = 8;      // debug info (DWARF or a minimal custom line table)
let KEX_DIR_RESOURCES: u32 = 9;       // embedded resources (icons, config, localisation text)
let KEX_DIR_METADATA: u32 = 10;       // program metadata (version, author, package name, key/value)
let KEX_DIR_OBJECT: u32 = 11;         // typed object metadata (KexObjectMeta: kind, trust ceiling, exec policy, interpreter id)

// 0x80000000 and above are reserved for vendor/third-party extensions
let KEX_DIR_VENDOR_BASE: u32 = 0x80000000;

// directory flags (u32)
let KEX_DIR_FLAG_REQUIRED: u32 = 0x00000001;  // 1u << 0: refuse to load if the type is unknown

struct KexDirEntry {
    type: u32;             // 0x00, enum KexDirType
    flags: u32;            // 0x04, KEX_DIR_FLAG_REQUIRED
    file_offset: u64;      // 0x08, file offset of this table
    size: u64;             // 0x10, total bytes of this table
}
// field sum = 0x18 (24 bytes)
```

## 3. Extended sub-tables (enabled on demand)

### 3.1 Dynamic linking and relocation (`KEX_DIR_DYNSYM` / `KEX_DIR_RELOC`)

Relocations use explicit-addend (`RELA`) style, uniformly supporting PIE/ASLR and shared libraries (`.kso`).

```matum
// dynamic symbol entry (24 bytes)
struct KexSymbol {
    name_off: u32;         // 0x00, symbol name offset into KEX_DIR_STRTAB
    type: u8;              // 0x04, 0: undefined(import), 1: function, 2: data object, 3: TLS
    bind: u8;              // 0x05, 0: local, 1: global, 2: weak
    section_idx: u16;      // 0x06, owning segment index
    value: u64;            // 0x08, virtual address or offset
    size: u64;             // 0x10, symbol size
}

// KexRelocType (u32)
let KEX_RELOC_NONE: u32 = 0;
let KEX_RELOC_RELATIVE: u32 = 1;   // *(base + offset) = base + addend  (ASLR core, fastest)
let KEX_RELOC_ABS64: u32 = 2;      // *(base + offset) = sym_addr + addend
let KEX_RELOC_JUMP_SLOT: u32 = 3;  // lazy-binding function slot (PLT/GOT)
let KEX_RELOC_GLOB_DAT: u32 = 4;   // global data pointer (GOT)

// relocation entry (24 bytes)
struct KexReloc {
    offset: u64;           // 0x00, target virtual address to patch (relative to base)
    type: u32;             // 0x08, enum KexRelocType
    sym_idx: u32;          // 0x0C, index into KEX_DIR_DYNSYM (0 for RELATIVE)
    addend: i64;           // 0x10, explicit addend
}
```

### 3.2 Digital signature and integrity (`KEX_DIR_SIGNATURE`)

Used for secure boot, user-program integrity checking and kernel-module admission control.

```matum
struct KexSignatureHeader {
    hash_algo: u32;        // 0x00, 1: SHA-256, 2: BLAKE3
    sig_algo: u32;         // 0x04, 1: Ed25519, 2: ECDSA-P256
    file_digest: u8[32];   // 0x08, hash of the whole file excluding the Signature directory itself
    sig_len: u32;          // 0x28, signature byte count (e.g. 64 for Ed25519)
    cert_len: u32;         // 0x2C, embedded public key / certificate chain length
}
// followed by u8 signature[sig_len] and u8 cert[cert_len]
```

### 3.3 Sandbox capability manifest (`KEX_DIR_CAPABILITY`)

For microkernel or sandbox permission management, letting an executable declare its minimum privilege set at load time.

```matum
struct KexCapability {
    requested_caps: u64;   // 0x00, bitmask: allow network, allow specific devices, allow fork, ...
    max_memory_bytes: u64; // 0x08, maximum memory the process may allocate (0 = unlimited)
    max_threads: u32;      // 0x10, maximum thread count
    reserved: u32;         // 0x14
}
```

**Atalanta static KEX capability contract (ADR-0041 §2.1/§2.3/§2.6):**

| Bit of `requested_caps` | Name | Meaning | Enforced in P26 |
| --- | --- | --- | --- |
| `0x0000000000000001` | `CAP_FS_READ` | `open` of a regular FAT32 file for reading and `read` on file handles | yes |
| `0x0000000000000002` | `CAP_FS_WRITE` | Open/write regular FAT32 8.3 files for writing (handle kind `5`, `fsrw` profile) | yes (P31, ADR-0045) |
| `0x0000000000000004` | `CAP_CONSOLE` | Console handles `0/1/2` and `putstr` | yes |
| `0x0000000000000008` | `CAP_SPAWN` | Create a child process via `start` (kernel-internal `spawn` is not a user syscall) | checked on native `start` caller since P27 (ADR-0042); not granted by any profile |

- Bits outside this table are ignored by the capability gate: the effective mask is `profile_mask AND requested_caps` where the grant profile comes from the creator (`default` `0x5`, `console` `0x4`, `none` `0x0`), so an image manifest can only narrow the grant, never widen it. An image without a manifest receives the full grant profile.
- Validation and directory rules: a `KEX_DIR_CAPABILITY` (type 7) entry is a known directory and is accepted even with `KEX_DIR_FLAG_REQUIRED`; `KEX_DIR_OBJECT` (type 11, §3.4) is the other known type allowed to carry `KEX_DIR_FLAG_REQUIRED`. Every other directory type with `KEX_DIR_FLAG_REQUIRED` is still rejected. Bounds checks (`file_offset <= size`, `entry_size <= file_size - file_offset`) are unchanged, and the manifest entry must have `size >= 24` for the full `KexCapability` record, otherwise the image is invalid.

### 3.4 Typed object metadata (`KEX_DIR_OBJECT`) and script resources

For P27 (ADR-0042), an executable object's identity, trust ceiling and runtime binding travel inside the KEX container rather than in its file name or first line.

```matum
// KexObjectMeta (32 bytes, carried by KEX_DIR_OBJECT = 11)
struct KexObjectMeta {
    object_kind: u32;       // 0x00: 0 UNSPECIFIED, 1 BLOB_DATA, 2 NATIVE_IMAGE, 3 SCRIPT_SOURCE (4+ reserved, non-executable)
    trust_state: u32;       // 0x04: requested trust ceiling: 0 UNTRUSTED_EXTERNAL, 1 USER_TRUSTED, 2 SYSTEM_SIGNED
    exec_policy: u32;       // 0x08: 0 EXEC_POLICY_NONE, 1 EXEC_NATIVE_KEX, 2 EXEC_HERMES_SCRIPT
    interpreter_id: u32;    // 0x0C: 0 INTERP_NONE, 1 INTERP_HERMES_V1 (built-in Hermes script interpreter inside kernel.exe)
    reserved0: u64;         // 0x10: must be 0
    reserved1: u64;         // 0x18: must be 0
}
```

- **Directory and structural rules**: `KEX_DIR_OBJECT` (type 11) is a known directory type; `KEX_DIR_FLAG_REQUIRED` is permitted for types 7 and 11 only, and type 11 must satisfy bounds checks with `size >= 32`, otherwise `kex_validate` rejects the image (code 4, reported by `start` as `start: invalid image`). `size >= 32` permits future record extensions. At admission (`kex_object_read`), duplicate type 11 entries or non-zero `reserved0`/`reserved1` are malformed (`start: invalid image`); a missing type 11 entry is untyped and refused by policy (`start: not permitted`), never guessed.
- **Trust root and effective trust**: `tools/build_os.py` computes `hashlib.sha256` over the complete final image bytes *after* all directory injections (capability, object and script resource) and emits a kernel-resident Tatum table (`trust_anchors.obj`, stride 36: 32 digest bytes + little-endian `u32` trust level, sorted by digest) linked into `kernel.exe` on the boot floppy. The kernel hashes the loaded image with pure Matum `kernel/sha256.mtm` and looks up `anchor_trust` (`0` when absent). `effective_trust = min(anchor_trust, manifest.trust_state)`; `trust_state > 2` is refused and execution requires `effective_trust >= 1` (`USER_TRUSTED`). A manifest narrows trust but never grants it; `SYSTEM_SIGNED` here means digest provisioned in the kernel build-time trust anchor at level 2, not an on-disk PKI signature (`KEX_FLAG_SIGNED` and `KEX_DIR_SIGNATURE` remain unimplemented and rejected).
- **Script payload carrier**: a `SCRIPT_SOURCE` object executed under `EXEC_HERMES_SCRIPT` / `INTERP_HERMES_V1` stores its Hermes command text in a unique `KEX_DIR_RESOURCES` (type 9, `flags = 0`, `1 <= size <= 4096`) payload. Lines split on `\n` (preceding `\r` stripped, outer spaces trimmed); embedded NUL bytes are forbidden; blank lines and lines whose first non-space byte is `#` (including `#!`) are comments and never name an interpreter path. At most 32 command lines of at most 119 trimmed bytes each are allowed, and the first whitespace-delimited token of every `|`-separated stage must not be in `{start, spawn, kill, halt, reboot, exit, dbg}`. Every line is validated before line 1 runs; pre-validation failure produces `start: not permitted` with zero commands executed and no shell state touched.
- **Script execution semantics**: after pre-validation succeeds, the runner saves `g_cmd[128]`, `g_cmd_len`, `g_cwd_cluster`, `g_cwd_path[128]` and `g_stdin_active`/`g_stdin_len`, clears stdin state, runs each command line synchronously through `shell_exec()`, restores all saved state and prints `script ok\n` via `kputs`. Individual command errors inside a script print their normal Hermes messages and the script proceeds to `script ok`. Because execution is synchronous in the shell context, neither `start ok id=...` nor `wait ok id=...` is printed for scripts and `start` vs `start -w` behave identically.
- `max_memory_bytes`: when non-zero, the sum of `mem_size` over all `KEX_SEG_LOAD` and `KEX_SEG_STACK` segments must not exceed it; otherwise loading is refused with `start: not permitted` and no process runs. `0` means unlimited. `max_threads` is recorded but not enforced (P26 has no thread-creation syscall) and `reserved` keeps its reserved meaning. `tools/build_os.py` writes manifests into built KEX fixtures with a stdlib-only post-processor (`kex_add_capability`) that appends the `KexDirEntry` and 24-byte payload into the free area after the directory table and recomputes `header_crc32` with CRC-32/IEEE (`zlib.crc32`).

## 4. Loader contract

1. **Strict validation (zero-trust).**
   - Validate `magic`, `major_ver == 2`, `arch`, `header_crc32`.
   - Validate `seg_table_off + seg_count * seg_entry_size` does not overflow and stays below the file size (same for the directory table).
   - Validate every `KEX_SEG_LOAD` segment: `vaddr + mem_size` does not overflow, does not overlap, and never intrudes into the kernel's high-half address space.
   - Enforce **W^X**: refuse to load a segment that carries both `KEX_PERM_W` and `KEX_PERM_X`.
2. **Directory-table scan.**
   - Walk `KexDirEntry`. If an unknown `type` carries `KEX_DIR_FLAG_REQUIRED`, **reject immediately**; otherwise skip silently. Known types with `KEX_DIR_FLAG_REQUIRED` allowed are type 7 (`size >= 24`) and type 11 (`size >= 32`).
   - If `KEX_FLAG_SIGNED` is set, verify `KEX_DIR_SIGNATURE` before mapping.
3. **Object admission and memory mapping.**
   - For Hermes `start` targets, object admission (`kex_object_admit`, ADR-0042 §2.5) runs after `kex_validate` and **before any thread/process slot or page is allocated**: `effective_trust = min(anchor_trust, trust_state)` must be `>= 1` (`trust_state <= 2`) and the `(object_kind, exec_policy, interpreter_id)` triple must match the dispatch table — `(2, 1, 0)` `NATIVE_IMAGE`/`EXEC_NATIVE_KEX`/`INTERP_NONE` (native `kex_load_process` path plus caller `CAP_SPAWN` check in `g_proc_caps`; `manifest.requested_caps` and `max_memory_bytes` narrowing unchanged) or `(3, 2, 1)` `SCRIPT_SOURCE`/`EXEC_HERMES_SCRIPT`/`INTERP_HERMES_V1` (built-in Hermes script runtime, §3.4). Every other triple or missing type 11 is refused with `start: not permitted` after freeing the image with zero side effects; malformed type 11 records print `start: invalid image` and non-KEX bytes keep `start: invalid image` from `kex_validate`. Structural `kex_validate`/`kex_load_process` semantics and kernel-internal `spawn hello` loading are unchanged.
   - If a `KEX_SEG_INTERP` (dynamic loader) is present, the kernel maps both the program and the `interp` (e.g. `/lib/kld.kso`) and hands control to `interp`, which parses `DYNAMIC`/`DYNSYM`/`RELOC`; for a fully static link (`KEX_FLAG_STATIC`), start directly at `entry_vaddr`.
   - Record the `KEX_SEG_TLS` template address and size so the main thread, and later child threads, can allocate a thread control block (TCB).
4. **Auxiliary vector (auxv).**
   - Push `argc`, `argv`, `envp` and a compact `KexAuxv` array on the user stack, passing the program's `base_addr`, `entry_vaddr`, `page_size`, `tls_template` and a random seed (`AT_RANDOM`) to the user runtime (CRT) or dynamic loader.

### 4.1 Atalanta static entry ABI

The initial RSP is 16-byte aligned. Eight-byte words contain argc, the argv pointers and a zero terminator, the envp pointers and a zero terminator, then auxiliary type/value pairs terminated by a zero pair. The auxiliary types are 1 for base address, 2 for entry address, 3 for page size, 4 for the TLS template and 5 for the random seed address. Types 4 and 5 have value zero in this increment. The crt0 stub calls main(argc, argv, envp) with Win64 stack alignment and 32 bytes of shadow space, then calls exit with the return value.

The syscall number and return value use RAX. Arguments use RDI, RSI, RDX, R10, R8 and R9; a negative result is an error. Syscalls 0..10: 0 `putstr(s)`, 1 `exit(status)`, 2 `open(path, flags)`, 3 `read(fd, buf, len)`, 4 `write(fd, buf, len)`, 5 `close(fd)`, 6 `wait(tid)`, 7 `getpid()`, 8 `yield()`, 9 `sleep(ms)` (ADR-0039), and 10 `getcaps()` returning the caller's effective capability mask (ADR-0041); unknown numbers return -38. Capability-class violations return `-1` (`EPERM`), with handle-level errors unchanged (ADR-0041 §2.5). RCX and R11 are clobbered by the instruction. An Atalanta-owned `user/runtime.ttm` stub provides `_start` and the `sys_*` wrappers; Matum user programs compile as Win64 objects and link with it via `tatum-link --target=kex --image-base=0x8000000000 -e _start` (ADR-0039 §2.5). P27 (ADR-0042) adds no syscall numbers (still 0..10) and no built-in Hermes commands (still 37); script objects execute synchronously in the shell and create no ring-3 thread. P28 (ADR-0043) adds `/bin/wc.kex`, `/bin/head.kex` and `/bin/tail.kex` as ring-3 programs linked with the same `user/runtime.ttm`, but still no syscall numbers (0..10) and no new built-in command names (37): their forwarders pack the image path as `argv[0]` and the trimmed tail as a single `argv[1]`, and fd 0 `read` serves a per-process piped-stdin snapshot (`has`/`len`/`pos`) with `-38` only when no pipe was active at launch and `0` at EOF for an empty pipe. P30 (ADR-0044) adds `CAP_IPC` (`0x10`, `ipc` profile `0x15`), handle kinds `3` (`ipc_recv`) and `4` (`ipc_send`), two new syscalls — `11 ipc_create(out_fds)` and `12 ipc_grant(target_tid, fd)` — plus `read`/`write`/`close` extensions for IPC handles and error codes `-11` (`EAGAIN`) and `-32` (`EPIPE`). P31 (ADR-0045) wires `CAP_FS_WRITE` (`0x2`, `fsrw` profile `0x7`) into `open` write flags (`O_WRONLY=0x1`, `O_CREAT=0x2`, `O_TRUNC=0x4`, `O_APPEND=0x8`), handle kind `5` (`fs_write`), `write`/`close` commit-on-close staging (2×16384 bytes), discard-on-`proc_teardown`, and error code `-28` (`ENOSPC`).

## 5. Toolchain guidance

> **Original specification guidance (preserved for reference; overridden for Atalanta by Section 9.3 / ADR-0036).**

The original spec recommends not writing a compiler or linker from scratch in the early days, and instead reusing GCC/Clang + LLD:

1. Use a custom linker script `linker.ld` to compile user programs into a standard ELF (keeping segments 4 KB-aligned and code/data separated).
2. Write a conversion script (e.g. `elf2kex.py`) that parses the ELF `PT_LOAD`/`PT_TLS`/`PT_INTERP` segments and dynamic entries, packages them into a conforming `.kex` and computes `header_crc32`.

Atalanta rejects this path: the project is Matum/Tatum-only with no external toolchain (see Section 9.3).

## 6. Evolution and compatibility matrix

| Future need | How to upgrade (no `major_ver` change) | Older-kernel behaviour |
| :--- | :--- | :--- |
| Add an attribute to `KexSegment` | Append a field, raise `seg_entry_size`, `minor_ver++` | Stride by `seg_entry_size`, ignore the new field |
| Add binary compression or encryption | Set a `flags` bit, add a new `KexDirType` | Reject safely if `REQUIRED`, else ignore |
| Support a new CPU architecture | Allocate a new `KexArch` value | `arch` mismatch returns `ENOEXEC` |
| Support plugins / kernel modules (`.ko`) | `type = KEX_TYPE_REL` + `KEX_DIR_DYNSYM` + `KEX_DIR_RELOC` | Parsed by a separate module loader, same data structures |
| Support multi-arch fat binaries | Wrap in a minimal `KEXF` container header listing each `arch` sub-file offset and size | Jump to the matching `arch` sub-file offset |

## 7. Atalanta scope for Batch C

This section records the decisions from [ADR-0036](adr/0036-ring3-batch-c-process-thread-kex-loader.md). It is the format-level statement of what the Batch C loader will and will not implement; ADR-0036 remains the decision authority.

### 7.1 Process/thread model (Windows NT style, no `fork`/`exec`)

Atalanta adopts `CreateProcess` / `CreateThread` semantics. A **process** owns the address space (per-process `CR3` from [ADR-0035](adr/0035-ring3-batch-b-per-process-address-spaces.md)), the loaded KEX image and the working directory; a **thread** owns an execution context (saved GPRs, kernel stack, user stack, TCB). There is no `fork`, hence no copy-on-write and no physical-frame reference counting. The loader creates a process from a KEX image and a first thread from its `entry_vaddr`.

### 7.2 Static subset (what Batch C accepts)

- Header: `type == KEX_TYPE_EXEC`, `flags` includes `KEX_FLAG_STATIC` (and, for user programs, `KEX_FLAG_NO_EXEC_STACK`).
- Segments: `KEX_SEG_LOAD` (with `file_size <= mem_size`, tail zero-filled as BSS) and `KEX_SEG_STACK` as the initial-stack hint.
- Directory: scan-only compatibility. Unknown `type` without `KEX_DIR_FLAG_REQUIRED` is skipped; a `REQUIRED` unknown type rejects the load.
- Deferred (rejected if `REQUIRED`, ignored otherwise): `KEX_TYPE_DYN`/`KEX_TYPE_REL`, `KEX_SEG_TLS`/`KEX_SEG_INTERP`/`KEX_SEG_RO_AFTER_RELOC`, and directories `DYNAMIC`/`DYNSYM`/`STRTAB`/`RELOC`/`HASH`/`SIGNATURE`/`CAPABILITY`/`DEBUG_INFO`/`RESOURCES`/`METADATA` (`CAPABILITY` was subsequently implemented for static images by ADR-0041; see §3.3).

### 7.3 Matum is the only userland source language

User programs are Matum, encoded as `KEX_ABI_CUSTOM`. Tatum gains a KEX backend (`tatum-link --target=kex`) that emits the header, segment table and raw code/data and computes `header_crc32`. The Section 5 GCC/Clang + `elf2kex.py` path is not used. See also [technology-selection.md](technology-selection.md).

### 7.4 Position-independent Matum code (no loader relocation in this batch)

Matum emits pure `rip`-relative PIC (like the current ring-3 demo blob's `lea rdi,[rip+disp]`), so the loader performs **no relocation** in Batch C. A `KEX_DIR_RELOC` directory marked `REQUIRED` is refused. `KEX_FLAG_PIE` is not set: processes load at `preferred_base`, which is safe because each process has its own address space (ADR-0035).

### 7.5 W^X and NX are prerequisites

To honour KEX's W^X and `KEX_FLAG_NO_EXEC_STACK`, Batch C includes two required changes before any load:

1. Enable `EFER.NXE` in `boot/loader.ttm` (today only `EFER.LME` is set).
2. Extend `vmm_map_page`'s `flags` handling with the NX bit (PTE bit 63).

User mappings become: code `U/S + R` (executable, not writable), data and stack `U/S + R/W + NX` (not executable). The loader rejects any `KEX_SEG_LOAD` carrying both `KEX_PERM_W` and `KEX_PERM_X` (Section 4.1).

### 7.6 Runtime stub (`crt0`) and the kernel/user ABI

Every KEX links a small Matum + assembly `_start` stub that the kernel enters at `entry_vaddr`. The stub reads the initial user stack, calls the user `main`, and calls `exit` when `main` returns. Two contracts are fixed:

1. **Initial user stack layout** — the kernel pushes `argc`, the `argv`/`envp` pointer arrays and an auxv array (`base_addr` = `preferred_base`, `entry_vaddr`, `page_size` = `1 << page_size_shift`, `tls_template` deferred) before entering the stub.
2. **Syscall ABI** — the register convention for the syscall number, arguments and return value, aligned with Matum's calling convention and exposed through thin wrappers (`sys_putstr`, `sys_exit`, …).

### 7.7 `syscall`/`sysret` fast path

The `int 0x80` path is replaced with `syscall`/`sysret`: configure `IA32_LSTAR`, `IA32_STAR`, `IA32_SFMASK` and enable `EFER.SCE`; the kernel saves/restores user registers itself. The existing `syscall_dispatch` surface (`putstr`/`exit`) is reused.

### 7.8 Non-goals (this increment)

No dynamic linking / shared libraries, no TLS / TCB allocation, no `SIGNATURE` directories, no ASLR/PIE. The per-process handle table and `BLOCKED` state originally deferred here were implemented for static KEX v2 by ADR-0039, and `KEX_DIR_CAPABILITY` manifest parsing and narrowing were implemented by ADR-0041 (§3.3).

## 8. Resolved format decisions

The 72-byte header includes `page_size_shift` and `header_crc32` at offsets 0x40 and 0x44. The ABI flag and checksum algorithm are defined in §2.1. These decisions were approved by the owner on 2026-12-25.
