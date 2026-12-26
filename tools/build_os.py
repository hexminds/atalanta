#!/usr/bin/env python3
"""Deterministic build entry point for the atalanta kernel.

Builds the bootloader (Tatum assembly) and the kernel (Matum
`--target=x64-freestanding` -> PE64), packs a 1.44 MiB boot floppy plus a
64 MiB FAT32 root disk (ADR-0006) and runs the Bochs boot smoke test.

Usage:
    python tools/build_os.py                 # build + boot smoke test
    python tools/build_os.py --build-only    # build, skip the boot smoke test
    python tools/build_os.py --out DIR       # copy the image to DIR + print sha256
    python tools/build_os.py --run-gui       # build + launch Bochs in a GUI window
    python tools/build_os.py --run-gui --persist  # keep the FAT32 root disk across launches
    python tools/build_os.py --check-golden  # also assert hashes against tools/golden-images.sha256

Toolchain resolution order for each tool (matumc, tatum, tatum-link, bochs):
    1. Environment override (MATUMC / MATUM_TATUM / MATUM_TATUM_LINK / MATUM_BOCHS).
    2. PATH.
    3. Sibling repositories: ../matum and ../tatum (relative path fallback).

Only the Python 3 standard library is used (INV-05).
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import os
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BOOT_DIR = ROOT / "boot"
KERNEL_DIR = ROOT / "kernel"
TOOLS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS_DIR))
import fat32_format  # noqa: E402  (local deterministic FAT32 formatter, stdlib-only)

# The host sandbox only lets matumc write inside its own repository, so the
# build workspace lives under a repo-local (gitignored) directory and matumc's
# intermediate outputs are staged next to the compiler binary (see build()).
TMP_BASE = ROOT / "tmp"

# One-click run output (--run-gui) lives in a repo-local, gitignored `dist/`
# directory: the GUI bochsrc, the COM1 serial.log and per-launch image copies.
DIST_DIR = ROOT / "dist"

# Fixed name of the persistent FAT32 root disk kept across --run-gui launches
# with --persist (ADR-0012). Never a build artifact: it holds guest state.
PERSIST_ROOT_NAME = "atalanta-persist-root.img"

passed = 0
failed = 0
_check_lock = threading.Lock()
_port_lock = threading.Lock()
_used_ports: set[int] = set()


def _alloc_port() -> int:
    """Allocate a localhost TCP port unique across all concurrent/sequential rounds."""
    with _port_lock:
        for _ in range(64):
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            try:
                s.bind(("127.0.0.1", 0))
                port = s.getsockname()[1]
            finally:
                s.close()
            if port not in _used_ports:
                _used_ports.add(port)
                return port
    raise RuntimeError("could not allocate a unique localhost port")

# Compiled by Matum into a static KEX using the sibling Tatum linker.
HELLO_SOURCE = '''let initialized: i64 = 7;
let counter: i64;
export function main(): i32 {
    counter = initialized;
    sys_putstr("hello from ring 3");
    return 0;
}
'''

# Second disk KEX fixture (ADR-0038): prints argc and every argv string received
# through the crt0 initial stack, proving real argument delivery.
ARGS_SOURCE = '''export unsafe function main(argc: i64, argv: pointer(pointer(u8)), envp: pointer(pointer(u8))): i32 {
    let digits: u8[4];
    let d: i64 = argc;
    let p: i64 = 3;
    digits[3] = cast(u8, 0);
    if (d == 0) {
        p = 2;
        digits[p] = cast(u8, 48);
    }
    while (d > 0) {
        p = p - 1;
        digits[p] = cast(u8, 48 + d - (d / 10) * 10);
        d = d / 10;
    }
    sys_putstr("argc=");
    sys_putstr(cast(pointer(u8), address(digits[0])) + p);
    sys_putstr(" argv:");
    let i: i64 = 0;
    while (i < argc) {
        sys_putstr(" ");
        sys_putstr(dereference(argv + i));
        i = i + 1;
    }
    sys_putstr("\\n");
    return 0;
}
'''


# P25 fixtures (ADR-0039 §2.5): compiled as Matum Win64 objects and linked
# with the Atalanta-owned user/runtime.ttm stub by tatum-link into static KEX
# v2 images. FILEIO reads /HELLO.TXT through open/read, closes it, writes the
# bytes to stdout and exits with the byte count.
FILEIO_SOURCE = """extern function sys_open(path: pointer(u8), flags: i64): i64;
extern function sys_read(fd: i64, buf: pointer(u8), len: i64): i64;
extern function sys_close(fd: i64): i64;
extern function sys_write(fd: i64, buf: pointer(u8), len: i64): i64;

export unsafe function main(): i32 {
    let buf: u8[64];
    let hello: pointer(u8) = "/HELLO.TXT";
    let fd: i64 = sys_open(hello, 0);
    if (fd < 0) { return 1; }
    let n: i64 = sys_read(fd, cast(pointer(u8), address(buf[0])), 64);
    sys_close(fd);
    if (n < 0) { return 2; }
    sys_write(1, cast(pointer(u8), address(buf[0])), n);
    return cast(i32, n);
}
"""

# Sleeps far longer than the smoke test so `ps` can observe a BLOCKED thread
# and `kill` can reclaim it.
SLEEP_SOURCE = """extern function sys_sleep(ms: i64): i64;

export unsafe function main(): i32 {
    sys_sleep(60000);
    return 0;
}
"""

# Exercises the ADR-0039 syscall table including every negative error path:
# invalid/free/out-of-range handles, kernel and unmapped user buffers,
# read-only code pages used as I/O buffers, bad lengths/flags and self/free
# wait targets. Prints "iotest: OK" and exits 0 when all 27 checks pass;
# otherwise exits with the number of checks that passed.
IOTEST_SOURCE = """extern function sys_putstr(s: pointer(u8)): i64;
extern function sys_getpid(): i64;
extern function sys_yield(): i64;
extern function sys_sleep(ms: i64): i64;
extern function sys_open(path: pointer(u8), flags: i64): i64;
extern function sys_read(fd: i64, buf: pointer(u8), len: i64): i64;
extern function sys_write(fd: i64, buf: pointer(u8), len: i64): i64;
extern function sys_close(fd: i64): i64;
extern function sys_wait(tid: i64): i64;

export unsafe function main(): i32 {
    let buf: u8[64];
    let b: pointer(u8) = cast(pointer(u8), address(buf[0]));
    let p_nope: pointer(u8) = "/NOPE.TXT";
    let p_hello: pointer(u8) = "/HELLO.TXT";
    let p_bin: pointer(u8) = "/bin";
    let p_big: pointer(u8) = "/bin/TOOLARGE.BIN";
    let p_ok: pointer(u8) = "iotest: OK\\n";
    let p_fail: pointer(u8) = "iotest: FAIL\\n";
    let ok: i64 = 0;
    if (sys_getpid() == 1) { ok = ok + 1; }
    if (sys_yield() == 0) { ok = ok + 1; }
    if (sys_sleep(0) == 0) { ok = ok + 1; }
    if (sys_wait(0) == cast(i64, -22)) { ok = ok + 1; }
    if (sys_wait(1) == cast(i64, -22)) { ok = ok + 1; }
    if (sys_wait(2) == cast(i64, -3)) { ok = ok + 1; }
    if (sys_wait(9) == cast(i64, -3)) { ok = ok + 1; }
    if (sys_open(p_nope, 0) == cast(i64, -2)) { ok = ok + 1; }
    if (sys_open(p_hello, 1) == cast(i64, -22)) { ok = ok + 1; }
    if (sys_open(p_bin, 0) == cast(i64, -21)) { ok = ok + 1; }
    if (sys_open(p_big, 0) == cast(i64, -27)) { ok = ok + 1; }
    let fd: i64 = sys_open(p_hello, 0);
    if (fd >= 0) { ok = ok + 1; }
    if (sys_read(fd, cast(pointer(u8), 0x1000), 8) == cast(i64, -14)) { ok = ok + 1; }
    if (sys_read(fd, cast(pointer(u8), 0x8020000000), 8) == cast(i64, -14)) { ok = ok + 1; }
    if (sys_read(fd, b, 5000) == cast(i64, -22)) { ok = ok + 1; }
    if (sys_read(fd + 100, b, 4) == cast(i64, -9)) { ok = ok + 1; }
    if (sys_write(0, b, 4) == cast(i64, -9)) { ok = ok + 1; }
    if (sys_write(fd, b, 4) == cast(i64, -9)) { ok = ok + 1; }
    if (sys_write(1, cast(pointer(u8), 0x1000), 4) == cast(i64, -14)) { ok = ok + 1; }
    if (sys_read(fd, p_hello, 4) == cast(i64, -14)) { ok = ok + 1; }
    if (sys_close(1) == cast(i64, -9)) { ok = ok + 1; }
    if (sys_read(0, b, 4) == cast(i64, -38)) { ok = ok + 1; }
    if (sys_read(1, b, 4) == cast(i64, -9)) { ok = ok + 1; }
    if (sys_write(1, b, 0) == 0) { ok = ok + 1; }
    if (sys_read(fd, b, 64) == 22) { ok = ok + 1; }
    if (sys_close(fd) == 0) { ok = ok + 1; }
    if (sys_close(fd) == cast(i64, -9)) { ok = ok + 1; }
    if (ok == 27) {
        sys_putstr(p_ok);
        return 0;
    }
    sys_putstr(p_fail);
    return cast(i32, ok);
}
"""


# P26 fixtures (ADR-0041 §2.6): user programs that carry a KEX v2 capability
# manifest. CAPCON declares only CAP_CONSOLE, so its `open` must be refused
# with -1 (EPERM); CAPFS declares CAP_CONSOLE|CAP_FS_READ and reads /HELLO.TXT
# whenever its effective mask still carries FS_READ (it reports the denial
# otherwise); CAPNONE declares nothing, so it owns no console at all and must
# end with exit code 7; CAPMEM declares a memory ceiling below its own image
# size, so the loader must refuse it with `start: not permitted`.
CAPCON_SOURCE = """extern function sys_open(path: pointer(u8), flags: i64): i64;
extern function sys_putstr(s: pointer(u8)): i64;

export unsafe function main(): i32 {
    let p_hello: pointer(u8) = "/HELLO.TXT";
    let p_denied: pointer(u8) = "capcon: denied\n";
    let p_fail: pointer(u8) = "capcon: FAIL\n";
    let fd: i64 = sys_open(p_hello, 0);
    if (fd != cast(i64, -1)) {
        sys_putstr(p_fail);
        return 1;
    }
    sys_putstr(p_denied);
    return 0;
}
"""

CAPFS_SOURCE = """extern function sys_getcaps(): i64;
extern function sys_open(path: pointer(u8), flags: i64): i64;
extern function sys_read(fd: i64, buf: pointer(u8), len: i64): i64;
extern function sys_write(fd: i64, buf: pointer(u8), len: i64): i64;
extern function sys_close(fd: i64): i64;
extern function sys_putstr(s: pointer(u8)): i64;

export unsafe function main(): i32 {
    let buf: u8[64];
    let b: pointer(u8) = cast(pointer(u8), address(buf[0]));
    let p_hello: pointer(u8) = "/HELLO.TXT";
    let p_denied: pointer(u8) = "capfs: denied\n";
    let p_ok: pointer(u8) = "capfs: read ok\n";
    let p_fail: pointer(u8) = "capfs: FAIL\n";
    let caps: i64 = sys_getcaps();
    let fd: i64 = sys_open(p_hello, 0);
    if ((caps & cast(i64, 1)) == cast(i64, 0)) {
        if (fd != cast(i64, -1)) {
            sys_putstr(p_fail);
            return 3;
        }
        sys_putstr(p_denied);
        return 0;
    }
    if (caps != cast(i64, 5)) {
        sys_putstr(p_fail);
        return 4;
    }
    if (fd < 0) {
        sys_putstr(p_fail);
        return 2;
    }
    let n: i64 = sys_read(fd, b, 64);
    sys_close(fd);
    if (n <= 0) {
        sys_putstr(p_fail);
        return 1;
    }
    sys_write(1, b, n);
    sys_putstr(p_ok);
    return 0;
}
"""

CAPNONE_SOURCE = """extern function sys_getcaps(): i64;
extern function sys_putstr(s: pointer(u8)): i64;
extern function sys_write(fd: i64, buf: pointer(u8), len: i64): i64;

export unsafe function main(): i32 {
    let one: u8[2];
    one[0] = cast(u8, 88);
    let p_msg: pointer(u8) = "capnone: denied\n";
    if (sys_getcaps() != cast(i64, 0)) { return 9; }
    if (sys_write(1, cast(pointer(u8), address(one[0])), 1) != cast(i64, -9)) { return 8; }
    if (sys_putstr(p_msg) != cast(i64, -1)) { return 6; }
    return 7;
}
"""

CAPMEM_SOURCE = """extern function sys_putstr(s: pointer(u8)): i64;

export unsafe function main(): i32 {
    let p_msg: pointer(u8) = "capmem: loaded\n";
    sys_putstr(p_msg);
    return 0;
}
"""

# Capability classes (ADR-0041 §2.1) and the KEX v2 capability manifest layout
# (KEX v2 §3.3). `kex_add_capability` appends a manifest to a built image: the
# directory table of a matumc or tatum-link image is empty and the bytes after
# it are free, so the 24-byte KexCapability payload and one KexDirEntry fit
# without touching the loadable segments. The header CRC-32 is CRC-32/IEEE,
# which zlib reproduces exactly, so the patched image stays byte-deterministic
# (INV-08) and the build keeps to the Python 3 standard library (INV-05).
CAP_FS_READ = 0x01
CAP_FS_WRITE = 0x02
CAP_CONSOLE = 0x04
CAP_SPAWN = 0x08
KEX_DIR_CAPABILITY = 7
KEX_DIR_RESOURCES = 9
KEX_DIR_OBJECT = 11
KEX_CAPABILITY_SIZE = 24
KEX_OBJECT_SIZE = 32
KEX_HEADER_SIZE = 72
KEX_DIR_ENTRY_SIZE = 24

OBJECT_KIND_BLOB_DATA = 1
OBJECT_KIND_NATIVE_IMAGE = 2
OBJECT_KIND_SCRIPT_SOURCE = 3
TRUST_UNTRUSTED_EXTERNAL = 0
TRUST_USER_TRUSTED = 1
TRUST_SYSTEM_SIGNED = 2
EXEC_POLICY_NONE = 0
EXEC_POLICY_NATIVE_KEX = 1
EXEC_POLICY_HERMES_SCRIPT = 2
INTERP_NONE = 0
INTERP_HERMES_V1 = 1

# Deterministic order of every build-seeded /bin fixture (ADR-0042 §2.8).
P27_DISK_FILES = [
    "hello.kex", "args.kex", "fileio.kex", "iotest.kex", "sleep.kex",
    "capcon.kex", "capfs.kex", "capnone.kex", "capmem.kex",
    "renamed.txt", "scriptobj.kex", "script.txt", "blob.kex",
    "untrusted.kex", "forged.kex", "plain.kex", "legacy.kex",
    "mismatch.kex", "badscript.kex",
    "wc.kex", "head.kex", "tail.kex",
]

P27_SCRIPT_TEXT = b"#! /bin/should-be-ignored\ncd /etc\npwd\necho script-alpha\necho script-beta\n"
P27_BAD_SCRIPT_TEXT = b"echo badscript-line-one\necho safe-stage | start /bin/hello.kex\n"


# P28 (ADR-0043 §2.4): ring-3 native replacements for Hermes wc/head/tail.
# Linked with unchanged user/runtime.ttm via compile_runtime_kex. Output uses
# sys_write(1, ...) only (plain LF on serial, pipeline capture and > redirect
# compatible, never sys_putstr). All read/write slices stay <= 4096 bytes.
WC_SOURCE = r"""extern function sys_open(path: pointer(u8), flags: i64): i64;
extern function sys_read(fd: i64, buf: pointer(u8), len: i64): i64;
extern function sys_write(fd: i64, buf: pointer(u8), len: i64): i64;
extern function sys_close(fd: i64): i64;

let wbuf: u8[1024];

unsafe function w_puts(s: pointer(u8)): void {
    let n: i64 = 0;
    while (dereference(s + n) != cast(u8, 0)) { n = n + 1; }
    sys_write(1, s, n);
}

unsafe function w_put_u64(v: u64): void {
    let d: u8[24];
    let i: i32 = 24;
    let x: u64 = v;
    if (x == cast(u64, 0)) {
        d[23] = cast(u8, 48);
        i = 23;
    }
    while (x > cast(u64, 0)) {
        i = i - 1;
        let q: u64 = x / cast(u64, 10);
        let r: u64 = x - q * cast(u64, 10);
        d[i] = cast(u8, r + cast(u64, 48));
        x = q;
    }
    let p: pointer(u8) = cast(pointer(u8), address(d[0])) + cast(i64, i);
    let n: i64 = cast(i64, 24 - i);
    sys_write(1, p, n);
}

export unsafe function main(argc: i64, argv: pointer(pointer(u8)), envp: pointer(pointer(u8))): i32 {
    let b: pointer(u8) = cast(pointer(u8), address(wbuf[0]));
    let fd: i64 = cast(i64, 0);
    let is_file: i32 = 0;
    if (argc >= 2) {
        let path: pointer(u8) = dereference(argv + 1);
        fd = sys_open(path, 0);
        if (fd < 0) {
            w_puts("wc: file not found\n");
            return 1;
        }
        is_file = 1;
    }
    let lines: u64 = cast(u64, 0);
    let words: u64 = cast(u64, 0);
    let bytes: u64 = cast(u64, 0);
    let in_word: i32 = 0;
    let n: i64 = sys_read(fd, b, 1024);
    if (is_file == 0 && n < 0) {
        w_puts("wc: missing input\n");
        return 1;
    }
    while (n > 0) {
        let i: i32 = 0;
        while (i < cast(i32, n)) {
            let c: u8 = wbuf[i];
            if (c == cast(u8, 10)) { lines = lines + cast(u64, 1); }
            if (c == cast(u8, 32) || c == cast(u8, 9) || c == cast(u8, 10)) {
                in_word = 0;
            } else {
                if (in_word == 0) {
                    words = words + cast(u64, 1);
                    in_word = 1;
                }
            }
            i = i + 1;
        }
        bytes = bytes + cast(u64, n);
        n = sys_read(fd, b, 1024);
    }
    if (is_file != 0) { sys_close(fd); }
    w_put_u64(lines);
    w_puts(" ");
    w_put_u64(words);
    w_puts(" ");
    w_put_u64(bytes);
    w_puts("\n");
    return 0;
}
"""

HEAD_SOURCE = r"""extern function sys_open(path: pointer(u8), flags: i64): i64;
extern function sys_read(fd: i64, buf: pointer(u8), len: i64): i64;
extern function sys_write(fd: i64, buf: pointer(u8), len: i64): i64;
extern function sys_close(fd: i64): i64;

let hbuf: u8[1024];

unsafe function h_puts(s: pointer(u8)): void {
    let n: i64 = 0;
    while (dereference(s + n) != cast(u8, 0)) { n = n + 1; }
    sys_write(1, s, n);
}

export unsafe function main(argc: i64, argv: pointer(pointer(u8)), envp: pointer(pointer(u8))): i32 {
    let b: pointer(u8) = cast(pointer(u8), address(hbuf[0]));
    let fd: i64 = cast(i64, 0);
    let is_file: i32 = 0;
    if (argc >= 2) {
        let path: pointer(u8) = dereference(argv + 1);
        fd = sys_open(path, 0);
        if (fd < 0) {
            h_puts("head: file not found\n");
            return 1;
        }
        is_file = 1;
    }
    let lines: i32 = 0;
    let n: i64 = sys_read(fd, b, 1024);
    if (is_file == 0 && n < 0) {
        h_puts("head: missing input\n");
        return 1;
    }
    while (n > 0 && lines < 10) {
        let i: i32 = 0;
        while (i < cast(i32, n) && lines < 10) {
            let start: i32 = i;
            while (i < cast(i32, n) && hbuf[i] != cast(u8, 10)) { i = i + 1; }
            if (i < cast(i32, n)) {
                i = i + 1;
                lines = lines + 1;
            }
            let sl: i64 = cast(i64, i - start);
            if (sl > 0) {
                let sp: pointer(u8) = b + cast(i64, start);
                sys_write(1, sp, sl);
            }
        }
        if (lines < 10) { n = sys_read(fd, b, 1024); }
    }
    if (is_file != 0) { sys_close(fd); }
    return 0;
}
"""

TAIL_SOURCE = r"""extern function sys_open(path: pointer(u8), flags: i64): i64;
extern function sys_read(fd: i64, buf: pointer(u8), len: i64): i64;
extern function sys_write(fd: i64, buf: pointer(u8), len: i64): i64;
extern function sys_close(fd: i64): i64;

let tbuf: u8[16384];

unsafe function t_puts(s: pointer(u8)): void {
    let n: i64 = 0;
    while (dereference(s + n) != cast(u8, 0)) { n = n + 1; }
    sys_write(1, s, n);
}

export unsafe function main(argc: i64, argv: pointer(pointer(u8)), envp: pointer(pointer(u8))): i32 {
    let tbase: pointer(u8) = cast(pointer(u8), address(tbuf[0]));
    let fd: i64 = cast(i64, 0);
    let is_file: i32 = 0;
    if (argc >= 2) {
        let path: pointer(u8) = dereference(argv + 1);
        fd = sys_open(path, 0);
        if (fd < 0) {
            t_puts("tail: file not found\n");
            return 1;
        }
        is_file = 1;
    }
    let len: i32 = 0;
    let failed_first: i32 = 0;
    while (len < 16384) {
        let want: i64 = 1024;
        let rem: i64 = cast(i64, 16384 - len);
        if (want > rem) { want = rem; }
        let dst: pointer(u8) = tbase + cast(i64, len);
        let n: i64 = sys_read(fd, dst, want);
        if (n < 0) {
            if (len == 0 && is_file == 0) { failed_first = 1; }
            break;
        }
        if (n == 0) { break; }
        len = len + cast(i32, n);
    }
    if (failed_first != 0) {
        t_puts("tail: missing input\n");
        return 1;
    }
    if (is_file != 0) { sys_close(fd); }
    let nl: i32 = 0;
    let i: i32 = 0;
    while (i < len) {
        if (tbuf[i] == cast(u8, 10)) { nl = nl + 1; }
        i = i + 1;
    }
    let total_lines: i32 = nl;
    if (len > 0 && tbuf[len - 1] != cast(u8, 10)) { total_lines = total_lines + 1; }
    let skip: i32 = 0;
    if (total_lines > 10) { skip = total_lines - 10; }
    let pos: i32 = 0;
    let skipped: i32 = 0;
    while (pos < len && skipped < skip) {
        if (tbuf[pos] == cast(u8, 10)) { skipped = skipped + 1; }
        pos = pos + 1;
    }
    while (pos < len) {
        let chunk: i64 = cast(i64, len - pos);
        if (chunk > 4096) { chunk = 4096; }
        let sp: pointer(u8) = tbase + cast(i64, pos);
        let w: i64 = sys_write(1, sp, chunk);
        if (w <= 0) { break; }
        pos = pos + cast(i32, w);
    }
    return 0;
}
"""
def kex_native_marker_source(marker: str, exit_code: int = 0) -> str:
    text = marker + "\n"
    return (
        "extern function sys_write(fd: i64, buf: pointer(u8), len: i64): i64;\n\n"
        "export unsafe function main(): i32 {\n"
        f'    let msg: pointer(u8) = "{text}";\n'
        f"    sys_write(1, msg, {len(text)});\n"
        f"    return {exit_code};\n"
        "}\n"
    )


P27_SCRIPT_NATIVE_SOURCE = kex_native_marker_source("script-native-should-not-run", 99)


def kex_object_payload(object_kind: int, trust_state: int, exec_policy: int,
                       interpreter_id: int) -> bytes:
    return struct.pack("<IIIIQQ", object_kind, trust_state, exec_policy,
                       interpreter_id, 0, 0)


def kex_capability_payload(requested_caps: int, max_memory_bytes: int = 0,
                           max_threads: int = 0) -> bytes:
    return struct.pack("<QQII", requested_caps, max_memory_bytes, max_threads, 0)


def kex_inject_dirs(image: bytes, entries: list[tuple[int, int, bytes]]) -> bytes:
    """Append multiple KexDirEntry records and their payloads without overlap.

    Entries are appended after existing directory entries and their payloads,
    and before both file end and the first loadable segment's file bytes. The
    header dir_count and header_crc32 are updated (ADR-0042 §2.7).
    """
    data = bytearray(image)
    if len(data) < KEX_HEADER_SIZE:
        raise ValueError("image is shorter than a KEX header")
    dir_off = struct.unpack_from("<Q", data, 40)[0]
    dir_count = struct.unpack_from("<I", data, 48)[0]
    dir_stride = struct.unpack_from("<I", data, 52)[0]
    if dir_stride != KEX_DIR_ENTRY_SIZE:
        raise ValueError(f"unexpected KEX directory stride {dir_stride}")
    seg_off = struct.unpack_from("<Q", data, 24)[0]
    seg_count = struct.unpack_from("<I", data, 32)[0]
    seg_stride = struct.unpack_from("<I", data, 36)[0]
    first_data = len(data)
    for i in range(seg_count):
        off = struct.unpack_from("<Q", data, seg_off + i * seg_stride + 8)[0]
        size = struct.unpack_from("<Q", data, seg_off + i * seg_stride + 24)[0]
        if size and off < first_data:
            first_data = off
    entry_off = dir_off + dir_count * dir_stride
    table_end = entry_off + len(entries) * dir_stride
    payload_off = table_end
    for i in range(dir_count):
        poff = struct.unpack_from("<Q", data, dir_off + i * dir_stride + 8)[0]
        plen = struct.unpack_from("<Q", data, dir_off + i * dir_stride + 16)[0]
        if poff + plen > payload_off:
            payload_off = poff + plen
    cursor = payload_off
    for _dtype, _flags, payload in entries:
        cursor += len(payload)
    limit = min(len(data), first_data)
    if table_end > limit or cursor > limit:
        raise ValueError("no room for KEX directory entries and payloads")

    payload_off = cursor - sum(len(p) for _d, _f, p in entries)
    for idx, (dtype, flags, payload) in enumerate(entries):
        struct.pack_into("<IIQQ", data, entry_off + idx * dir_stride, dtype, flags,
                         payload_off, len(payload))
        data[payload_off:payload_off + len(payload)] = payload
        payload_off += len(payload)
    struct.pack_into("<I", data, 48, dir_count + len(entries))
    header = bytearray(data[:KEX_HEADER_SIZE])
    header[68:72] = b"\x00\x00\x00\x00"
    struct.pack_into("<I", data, 68, zlib.crc32(bytes(header)))
    return bytes(data)


def kex_add_capability(image: bytes, requested_caps: int, max_memory_bytes: int = 0,
                       max_threads: int = 0) -> bytes:
    """Return `image` with a KEX v2 capability manifest appended."""
    payload = kex_capability_payload(requested_caps, max_memory_bytes, max_threads)
    return kex_inject_dirs(image, [(KEX_DIR_CAPABILITY, 0, payload)])


def inject_capability(path: Path, requested_caps: int, max_memory_bytes: int = 0) -> bool:
    """Add a KEX v2 capability manifest to a built fixture (ADR-0041 §2.7)."""
    try:
        data = kex_add_capability(path.read_bytes(), requested_caps, max_memory_bytes)
    except (OSError, ValueError) as exc:
        print(f"  [build] capability manifest failed for {path.name}: {exc}")
        return False
    path.write_bytes(data)
    print(f"  [build] {path.name} capability manifest ok (caps=0x{requested_caps:02x})")
    return True


def boot_step_segments(serial: str, prefix: str, count: int):
    """Split serial at expanded `Matum x64 OS-<prefix><i>\n` markers (1..count).

    Returns a 1-based list `segs[i]` = text between marker i-1 (or boot start
    for i == 1) and marker i, or None when any marker is missing or out of
    order. Typed input only echoes `echo $env:OS-<prefix><i>`, so the expanded
    marker occurs only in real command-completion output.
    """
    positions = []
    markers = []
    for i in range(1, count + 1):
        m = f"Matum x64 OS-{prefix}{i}\n"
        p = serial.find(m)
        if p < 0:
            return None
        if positions and p <= positions[-1]:
            return None
        positions.append(p)
        markers.append(m)
    segs = [None]
    for i, p in enumerate(positions):
        start = 0 if i == 0 else positions[i - 1] + len(markers[i - 1])
        segs.append(serial[start:p])
    return segs


def check(name: str, ok: bool, detail: str = "") -> None:
    global passed, failed
    with _check_lock:
        if ok:
            passed += 1
            print(f"  [PASS] {name}", flush=True)
        else:
            failed += 1
            suffix = f" ({detail})" if detail else ""
            print(f"  [FAIL] {name}{suffix}", flush=True)


def emit_bytes(n: int) -> str:
    """Deterministic byte pattern produced by `emit <n>` (ADR-0015)."""
    pattern = "0123456789ABCDEF"
    return (pattern * (n // 16)) + pattern[: n % 16]


def find_exe(env_names, candidates, fallback: str):
    for env_name in env_names:
        value = os.environ.get(env_name)
        if value and os.path.isfile(value):
            return value
    existing = [str(c) for c in candidates if os.path.isfile(c)]
    resolved = shutil.which(fallback)
    if resolved and os.path.isfile(resolved) and resolved not in existing:
        existing.append(resolved)
    if existing:
        existing.sort(key=lambda p: os.path.getmtime(p), reverse=True)
        return existing[0]
    return None


MATUMC = find_exe(
    ["MATUMC", "MATUM_COMPILER"],
    [ROOT / ".." / "matum" / "build" / "release" / "matumc.exe",
     ROOT / ".." / "matum" / "build" / "release" / "matumc",
     ROOT / ".." / "matum" / "build" / "matumc.exe",
     ROOT / ".." / "matum" / "build" / "matumc",
     ROOT / ".." / "matum" / "build" / "debug" / "matumc.exe",
     ROOT / ".." / "matum" / "build" / "debug" / "matumc",
     ROOT / ".." / "matum" / "build-release" / "matumc.exe",
     ROOT / ".." / "matum" / "build-release" / "matumc"],
    "matumc",
)

# matumc is sandboxed to write only inside its own repository, so its
# intermediate outputs are staged in its own directory and copied back.
MATUMC_DIR = Path(MATUMC).parent if MATUMC else None
TATUM = find_exe(
    ["MATUM_TATUM"],
    [ROOT / ".." / "tatum" / "build" / "release" / "bin" / "tatum.exe",
     ROOT / ".." / "tatum" / "build" / "release" / "bin" / "tatum",
     ROOT / ".." / "tatum" / "build" / "bin" / "tatum.exe",
     ROOT / ".." / "tatum" / "build" / "bin" / "tatum",
     ROOT / ".." / "tatum" / "build-release" / "bin" / "tatum.exe",
     ROOT / ".." / "tatum" / "build-release" / "bin" / "tatum",
     ROOT / ".." / "tatum" / "build-release" / "bin" / "Release" / "tatum.exe",
     ROOT / ".." / "tatum" / "build-release" / "bin" / "Release" / "tatum",
     ROOT / ".." / "tatum" / "build" / "bin" / "Release" / "tatum.exe",
     ROOT / ".." / "tatum" / "build" / "bin" / "Release" / "tatum",
     ROOT / ".." / "tatum" / "build" / "debug" / "bin" / "tatum.exe",
     ROOT / ".." / "tatum" / "build" / "debug" / "bin" / "tatum"],
    "tatum",
)
TATUM_LINK = find_exe(
    ["MATUM_TATUM_LINK"],
    [ROOT / ".." / "tatum" / "build" / "release" / "bin" / "tatum-link.exe",
     ROOT / ".." / "tatum" / "build" / "release" / "bin" / "tatum-link",
     ROOT / ".." / "tatum" / "build" / "bin" / "tatum-link.exe",
     ROOT / ".." / "tatum" / "build" / "bin" / "tatum-link",
     ROOT / ".." / "tatum" / "build-release" / "bin" / "tatum-link.exe",
     ROOT / ".." / "tatum" / "build-release" / "bin" / "tatum-link",
     ROOT / ".." / "tatum" / "build-release" / "bin" / "Release" / "tatum-link.exe",
     ROOT / ".." / "tatum" / "build-release" / "bin" / "Release" / "tatum-link",
     ROOT / ".." / "tatum" / "build" / "bin" / "Release" / "tatum-link.exe",
     ROOT / ".." / "tatum" / "build" / "bin" / "Release" / "tatum-link",
     ROOT / ".." / "tatum" / "build" / "debug" / "bin" / "tatum-link.exe",
     ROOT / ".." / "tatum" / "build" / "debug" / "bin" / "tatum-link"],
    "tatum-link",
)
BOCHS = find_exe(
    ["MATUM_BOCHS"],
    [r"C:\Program Files\Bochs-3.1\bochs.exe",
     r"C:\Program Files (x86)\Bochs-3.1\bochs.exe",
     "/usr/bin/bochs",
     "/usr/local/bin/bochs"],
    "bochs",
)


def no_window_kwargs():
    if os.name != "nt":
        return {}
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = subprocess.SW_HIDE
    return {
        "startupinfo": si,
        "creationflags": subprocess.CREATE_NO_WINDOW,
    }


def run_tool(args):
    t0 = time.time()
    p = subprocess.run(
        args,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        **no_window_kwargs(),
    )
    return p.returncode, (p.stdout or "") + (p.stderr or ""), time.time() - t0


def compile_user_kex(name: str, source_text: str, out_path: Path) -> bool:
    """Compile a Matum user program into a static KEX v2 fixture on disk."""
    with tempfile.TemporaryDirectory(prefix="atalanta_user_", dir=MATUMC_DIR) as scratch:
        work = Path(scratch)
        src, asm, image = work / f"{name}.mtm", work / f"{name}.asm", work / f"{name}.kex"
        src.write_text(source_text, encoding="utf-8")
        rc, out, _ = run_tool([
            MATUMC, "--target=x64-freestanding", "--format=kex", "--static",
            "--pie=no", "--no-relocations", "--entry=_start",
            "-c", str(asm), "-o", str(image), str(src),
        ])
        if rc != 0 or not image.is_file():
            print(f"  [build] {name} KEX failed (rc={rc})\n{out}")
            return False
        data = image.read_bytes()
    out_path.write_bytes(data)
    print(f"  [build] {name} KEX -> disk fixture ok ({len(data)} bytes)")
    return True


def build_user_runtime(tmp: Path) -> bool:
    """Assemble the Atalanta-owned user/runtime.ttm stub (ADR-0039 §2.5)."""
    out = tmp / "runtime.obj"
    rc, out_text, _ = run_tool([
        TATUM, "-f", "win64", "-o", str(out), str(ROOT / "user" / "runtime.ttm"),
    ])
    if rc != 0 or not out.is_file():
        print(f"  [build] user/runtime.ttm failed (rc={rc})\n{out_text}")
        return False
    print("  [build] user/runtime.ttm -> runtime.obj ok")
    return True


def compile_runtime_kex(name: str, source_text: str, runtime_obj: Path, out_path: Path) -> bool:
    """Compile a Matum object and link it with user/runtime.ttm into a KEX."""
    with tempfile.TemporaryDirectory(prefix="atalanta_rt_", dir=MATUMC_DIR) as scratch:
        work = Path(scratch)
        src, asm, obj = work / f"{name}.mtm", work / f"{name}.asm", work / f"{name}.obj"
        rt, image = work / "runtime.obj", work / f"{name}.kex"
        src.write_text(source_text, encoding="utf-8")
        rc, out, _ = run_tool([
            MATUMC, "--target=x64-freestanding", "--object-format=win64",
            "-c", str(asm), "-o", str(obj), str(src),
        ])
        if rc != 0 or not obj.is_file():
            print(f"  [build] {name} object failed (rc={rc})\n{out}")
            return False
        shutil.copyfile(runtime_obj, rt)
        rc, out, _ = run_tool([
            TATUM_LINK, "--target=kex", "--image-base=0x8000000000", "-e", "_start",
            "-o", str(image), str(obj), str(rt),
        ])
        if rc != 0 or not image.is_file():
            print(f"  [build] {name} KEX link failed (rc={rc})\n{out}")
            return False
        data = image.read_bytes()
    out_path.write_bytes(data)
    print(f"  [build] {name} KEX (runtime) -> disk fixture ok ({len(data)} bytes)")
    return True


def build_hello_kex(tmp: Path, data: bytes) -> bool:
    """Embed the compiled hello KEX bytes in a kernel object (spawn hello)."""
    source = tmp / "hello_kex.ttm"
    lines = [
        "bits 64", "section .text", "global kex_hello_data", "global kex_hello_size",
        "kex_hello_data:", "    lea rax, [rel kex_hello_bytes]", "    ret",
        "kex_hello_size:", f"    mov rax, {len(data)}", "    ret", "kex_hello_bytes:",
    ]
    lines.extend("    db " + ", ".join(str(b) for b in data[i:i + 16])
                 for i in range(0, len(data), 16))
    source.write_text("\n".join(lines) + "\n", encoding="utf-8")
    rc, out, _ = run_tool([TATUM, "-f", "win64", "-o", str(tmp / "hello_kex.obj"), str(source)])
    if rc != 0:
        print(f"  [build] hello KEX object failed (rc={rc})\n{out}")
        return False
    print(f"  [build] hello KEX -> kernel object ok ({len(data)} bytes)")
    return True


def build_trust_anchors(tmp: Path, anchors: list[tuple[bytes, int]]) -> bool:
    """Emit and assemble the kernel-resident SHA-256 trust table (ADR-0042 §2.3).

    Sorted by digest for byte determinism (INV-08); each record is 32 digest
    bytes followed by a 4-byte little-endian trust level (stride 36).
    """
    source = tmp / "trust_anchors.ttm"
    lines = [
        "bits 64", "section .text", "global trust_anchor_table",
        "global trust_anchor_count",
        "trust_anchor_table:", "    lea rax, [rel trust_anchor_bytes]", "    ret",
        "trust_anchor_count:", f"    mov eax, {len(anchors)}", "    ret",
        "trust_anchor_bytes:",
    ]
    for digest, trust in anchors:
        raw = digest + struct.pack("<I", trust)
        lines.append("    db " + ", ".join(str(b) for b in raw))
    source.write_text("\n".join(lines) + "\n", encoding="utf-8")
    rc, out, _ = run_tool([TATUM, "-f", "win64", "-o", str(tmp / "trust_anchors.obj"), str(source)])
    if rc != 0 or not (tmp / "trust_anchors.obj").is_file():
        print(f"  [build] trust_anchors.ttm failed (rc={rc})\n{out}")
        return False
    print(f"  [build] trust_anchors.ttm -> trust_anchors.obj ok ({len(anchors)} anchors)")
    return True


def build_disk_kex_fixtures(tmp: Path) -> list[tuple[bytes, int]] | None:
    """Compile KEX fixtures, inject capability/object/resource dirs and hash.

    Hashing runs strictly after all directory injections so the trust anchor
    binds object_kind, trust_state, exec_policy and requested_caps to payload
    bytes (ADR-0042 §2.3.1). Returns sorted (digest, trust) pairs or None.
    """
    runtime_ok = build_user_runtime(tmp)
    if not runtime_ok:
        return None
    simple = [
        ("hello", HELLO_SOURCE),
        ("args", ARGS_SOURCE),
    ]
    for name, source in simple:
        if not compile_user_kex(name, source, tmp / f"{name}.kex"):
            return None
    runtime_kex = [
        ("fileio", FILEIO_SOURCE),
        ("iotest", IOTEST_SOURCE),
        ("sleep", SLEEP_SOURCE),
        ("capcon", CAPCON_SOURCE),
        ("capfs", CAPFS_SOURCE),
        ("capnone", CAPNONE_SOURCE),
        ("capmem", CAPMEM_SOURCE),
    ]
    for name, source in runtime_kex:
        if not compile_runtime_kex(name, source, tmp / "runtime.obj", tmp / f"{name}.kex"):
            return None

    # Existing 9 native fixtures: all carry NATIVE_IMAGE / SYSTEM_SIGNED /
    # EXEC_NATIVE_KEX / INTERP_NONE and sit in the anchor at trust level 2.
    cap_manifests = {
        "capcon": CAP_CONSOLE,
        "capfs": CAP_CONSOLE | CAP_FS_READ,
        "capnone": 0,
        "capmem": CAP_CONSOLE | CAP_FS_READ,
    }
    native_obj = kex_object_payload(
        OBJECT_KIND_NATIVE_IMAGE, TRUST_SYSTEM_SIGNED, EXEC_POLICY_NATIVE_KEX, INTERP_NONE)
    for name in ["hello", "args", "fileio", "iotest", "sleep", "capcon", "capfs", "capnone", "capmem"]:
        entries = []
        if name in cap_manifests:
            cap_max = 16 if name == "capmem" else 0
            entries.append((KEX_DIR_CAPABILITY, 0,
                            kex_capability_payload(cap_manifests[name], cap_max)))
        entries.append((KEX_DIR_OBJECT, 0, native_obj))
        path = tmp / f"{name}.kex"
        path.write_bytes(kex_inject_dirs(path.read_bytes(), entries))

    # P28 (ADR-0043 §2.4/§2.5): native userland utilities wc/head/tail. Each
    # carries KEX_DIR_CAPABILITY (requested_caps=0x5, max_memory_bytes=0) and
    # KEX_DIR_OBJECT native triple injected in a single non-overlapping pass.
    util_sources = [
        ("wc", WC_SOURCE),
        ("head", HEAD_SOURCE),
        ("tail", TAIL_SOURCE),
    ]
    for name, source in util_sources:
        if not compile_runtime_kex(name, source, tmp / "runtime.obj", tmp / f"{name}.kex"):
            return None
        entries = [
            (KEX_DIR_CAPABILITY, 0,
             kex_capability_payload(CAP_CONSOLE | CAP_FS_READ, 0)),
            (KEX_DIR_OBJECT, 0, native_obj),
        ]
        path = tmp / f"{name}.kex"
        path.write_bytes(kex_inject_dirs(path.read_bytes(), entries))

    # Renamed copy is byte-identical to final hello.kex (ADR-0042 §2.8).
    hello_bytes = (tmp / "hello.kex").read_bytes()
    (tmp / "renamed.txt").write_bytes(hello_bytes)

    # Script positive fixtures: type 11 selects the built-in Hermes script
    # runtime even though the KEX native main would fail loudly if executed.
    if not compile_runtime_kex("scriptobj", P27_SCRIPT_NATIVE_SOURCE, tmp / "runtime.obj",
                               tmp / "scriptobj.kex"):
        return None
    script_obj = kex_object_payload(
        OBJECT_KIND_SCRIPT_SOURCE, TRUST_USER_TRUSTED, EXEC_POLICY_HERMES_SCRIPT, INTERP_HERMES_V1)
    script_bytes = kex_inject_dirs(
        (tmp / "scriptobj.kex").read_bytes(),
        [(KEX_DIR_OBJECT, 0, script_obj), (KEX_DIR_RESOURCES, 0, P27_SCRIPT_TEXT)],
    )
    (tmp / "scriptobj.kex").write_bytes(script_bytes)
    (tmp / "script.txt").write_bytes(script_bytes)

    # Negative fixtures (each object record differs from positive triples or
    # its trust / anchor membership fails policy).
    negative_native = [
        ("blob", "blob-native-ran", kex_object_payload(OBJECT_KIND_BLOB_DATA, TRUST_USER_TRUSTED,
                                                      EXEC_POLICY_NONE, INTERP_NONE), None),
        ("untrusted", "untrusted-native-ran", kex_object_payload(OBJECT_KIND_NATIVE_IMAGE, TRUST_UNTRUSTED_EXTERNAL,
                                                               EXEC_POLICY_NATIVE_KEX, INTERP_NONE), None),
        ("forged", "forged-native-ran", native_obj, None),
        ("legacy", "legacy-native-ran", None, CAP_CONSOLE),
        ("mismatch", "mismatch-native-ran", kex_object_payload(OBJECT_KIND_NATIVE_IMAGE, TRUST_USER_TRUSTED,
                                                             EXEC_POLICY_HERMES_SCRIPT, INTERP_HERMES_V1), None),
    ]
    neg_bytes = {}
    for name, marker, obj_payload, cap_req in negative_native:
        if not compile_runtime_kex(name, kex_native_marker_source(marker), tmp / "runtime.obj",
                                   tmp / f"{name}.kex"):
            return None
        raw = (tmp / f"{name}.kex").read_bytes()
        entries = []
        if cap_req is not None:
            entries.append((KEX_DIR_CAPABILITY, 0, kex_capability_payload(cap_req)))
        if obj_payload is not None:
            entries.append((KEX_DIR_OBJECT, 0, obj_payload))
        raw = kex_inject_dirs(raw, entries)
        (tmp / f"{name}.kex").write_bytes(raw)
        neg_bytes[name] = raw
    blob_bytes = neg_bytes["blob"]
    mismatch_bytes = neg_bytes["mismatch"]

    (tmp / "plain.kex").write_bytes(b"plain text, not a KEX container\n")

    if not compile_runtime_kex("badscript", P27_SCRIPT_NATIVE_SOURCE, tmp / "runtime.obj",
                               tmp / "badscript.kex"):
        return None
    badscript_bytes = kex_inject_dirs(
        (tmp / "badscript.kex").read_bytes(),
        [(KEX_DIR_OBJECT, 0, script_obj), (KEX_DIR_RESOURCES, 0, P27_BAD_SCRIPT_TEXT)])
    (tmp / "badscript.kex").write_bytes(badscript_bytes)

    # Anchor provisioning: 9 native fixtures + untrusted.kex at trust 2 (digest
    # present, narrowed to 0 by manifest); script, blob, mismatch and badscript
    # at trust 1. forged.kex and legacy.kex are deliberately not anchored.
    trust2_names = ["hello", "args", "fileio", "iotest", "sleep",
                    "capcon", "capfs", "capnone", "capmem", "untrusted",
                    "wc", "head", "tail"]
    trust1_bytes = [blob_bytes, script_bytes, mismatch_bytes, badscript_bytes]
    anchor_map: dict[bytes, int] = {}
    for name in trust2_names:
        anchor_map[hashlib.sha256((tmp / f"{name}.kex").read_bytes()).digest()] = TRUST_SYSTEM_SIGNED
    for raw in trust1_bytes:
        anchor_map[hashlib.sha256(raw).digest()] = TRUST_USER_TRUSTED
    return sorted(anchor_map.items(), key=lambda item: item[0])


def build(tmp: Path) -> bool:
    """Run the build pipeline; return True when all steps exit 0.

    matumc is sandboxed to write only inside its own repository, so its
    intermediate outputs are staged in MATUMC_DIR and the object is copied
    back into the local workspace before linking.
    """
    mbr_bin = tmp / "mbr.bin"
    ldr_bin = tmp / "loader.bin"
    isr_obj = tmp / "isr.obj"
    font_obj = tmp / "font.obj"
    krn_obj = tmp / "kernel.obj"
    krn_exe = tmp / "kernel.exe"

    steps = [
        ("mbr.ttm -> mbr.bin", [TATUM, "-f", "bin", "-o", str(mbr_bin), str(BOOT_DIR / "mbr.ttm")]),
        ("loader.ttm -> loader.bin", [TATUM, "-f", "bin", "-o", str(ldr_bin), str(BOOT_DIR / "loader.ttm")]),
        ("isr.ttm -> isr.obj", [TATUM, "-f", "win64", "-o", str(isr_obj), str(KERNEL_DIR / "isr.ttm")]),
        ("font.ttm -> font.obj", [TATUM, "-f", "win64", "-o", str(font_obj), str(KERNEL_DIR / "font.ttm")]),
    ]

    ok = True
    for name, cmd in steps:
        rc, out, _dur = run_tool(cmd)
        if rc != 0:
            ok = False
            print(f"  [build] {name} failed (rc={rc})")
            print(out)
        else:
            print(f"  [build] {name} ok")

    # P27 (ADR-0042 §2.7): compile and fully inject every user KEX fixture
    # first, compute final-byte SHA-256 trust anchors, assemble the Tatum trust
    # table and embed hello.kex before compiling kernel units (kernel.mtm does
    # not embed the fixtures, so it only depends on trust_anchors.obj at link).
    trust_obj = tmp / "trust_anchors.obj"
    anchors = None
    if ok:
        anchors = build_disk_kex_fixtures(tmp)
        if anchors is None:
            ok = False
    if ok:
        ok = build_trust_anchors(tmp, anchors)
    if ok:
        ok = build_hello_kex(tmp, (tmp / "hello.kex").read_bytes())

    # Kernel units (TC-041): compile each Matum unit to its own object, then
    # link them together with the ISR stubs and the embedded KEX object.
    kernel_units = [
        ("kernel", KERNEL_DIR / "kernel.mtm"),
        ("console", KERNEL_DIR / "console.mtm"),
        ("heap", KERNEL_DIR / "heap.mtm"),
        ("ata", KERNEL_DIR / "ata.mtm"),
        ("sha256", KERNEL_DIR / "sha256.mtm"),
    ]
    kernel_objs = []
    for unit_name, src in kernel_units:
        if not ok:
            break
        scratch_asm = MATUMC_DIR / f"atalanta_{unit_name}.asm"
        scratch_obj = MATUMC_DIR / f"atalanta_{unit_name}.obj"
        rc, out, _dur = run_tool([
            MATUMC, "--target=x64-freestanding", "--entry", "kernel_main",
            "-c", str(scratch_asm), "-o", str(scratch_obj), str(src),
        ])
        if rc != 0 or not scratch_obj.is_file():
            ok = False
            print(f"  [build] {src.name} -> {unit_name}.obj failed (rc={rc})")
            print(out)
        else:
            try:
                shutil.copyfile(scratch_obj, tmp / f"{unit_name}.obj")
                kernel_objs.append(tmp / f"{unit_name}.obj")
                print(f"  [build] {src.name} -> {unit_name}.obj ok")
            except OSError as exc:
                ok = False
                print(f"  [build] {src.name} -> {unit_name}.obj failed ({exc})")
        for path in (scratch_asm, scratch_obj):
            try:
                path.unlink()
            except OSError:
                pass

    # Link the kernel object with the ISR stubs into a PE64 executable.
    if ok:
        link_inputs = ([str(obj) for obj in kernel_objs] +
                       [str(isr_obj), str(font_obj), str(tmp / "hello_kex.obj"), str(trust_obj)])
        rc, out, _dur = run_tool(
            [TATUM_LINK, "--image-base", "0x100000", "-e", "kernel_main",
             "-o", str(krn_exe)] + link_inputs,
        )
        if rc != 0:
            ok = False
            print(f"  [build] link -> kernel.exe (PE64) failed (rc={rc})")
            print(out)
        else:
            print("  [build] link -> kernel.exe (PE64) ok")

    if ok:
        print(f"  [build] kernel.exe size = {krn_exe.stat().st_size} bytes")


    if ok and not krn_exe.is_file():
        ok = False
        print("  [build] kernel.exe was not produced")
    return ok


def pack_floppy(tmp: Path, mbr_bin, ldr_bin, krn_exe, name: str = "atalanta-floppy.img") -> Path:
    """Pack a 1.44 MiB boot floppy image (C=80, H=2, S=18, 2880 sectors).

    Sector layout is unchanged: LBA 0 = MBR, LBA 1..4 = loader, LBA 5.. = kernel
    PE64. The MBR loads the kernel by the sector count patched here at offset
    0x1FC (2 bytes, little-endian), so the kernel is never capped by a fixed
    sector count — the only bounds are the floppy kernel area and the raw-image
    load region (0x10000..0x90000).
    """
    with open(mbr_bin, "rb") as f:
        mbr_bytes = bytearray(f.read())
    with open(ldr_bin, "rb") as f:
        ldr_bytes = f.read()
    with open(krn_exe, "rb") as f:
        krn_bytes = f.read()

    kernel_sectors = (len(krn_bytes) + 511) // 512
    mbr_bytes[0x1FC:0x1FE] = kernel_sectors.to_bytes(2, "little")

    img_size = 80 * 2 * 18 * 512
    img = bytearray(img_size)
    img[0:len(mbr_bytes)] = mbr_bytes
    img[512:512 + len(ldr_bytes)] = ldr_bytes
    img[5 * 512:5 * 512 + len(krn_bytes)] = krn_bytes
    os_img = tmp / name
    with open(os_img, "wb") as f:
        f.write(img)
    return os_img


def bochs_roms():
    """Return (bios_rom, vga_rom) living next to the resolved Bochs binary."""
    bochs_dir = os.path.dirname(BOCHS)
    bios_rom = os.path.join(bochs_dir, "BIOS-bochs-latest")
    vga_rom = os.path.join(bochs_dir, "VGABIOS-lgpl-latest.bin")
    if not os.path.isfile(vga_rom):
        vga_rom = os.path.join(bochs_dir, "VGABIOS-lgpl-latest")
    return bios_rom, vga_rom


def boot_and_drive(
    tmp: Path,
    os_img: Path,
    root_img: Path,
    steps,
    *,
    tag: str = "boot",
    vbe: bool = False,
):
    """Boot os_img (floppy) with root_img (FAT32) on ata0-master in Bochs.

    Each invocation runs in its own isolated subdirectory with dedicated floppy
    and root copies, bochsrc, log file and localhost TCP port so multiple rounds
    can run concurrently without lock or file contention. `vbe=False` skips VBE
    in nogui mode (faster boot + exercises the ADR-0040 VGA text fallback); pass
    `vbe=True` for framebuffer verification.
    """
    for attempt in range(2):
        port = _alloc_port()
        round_dir = Path(tempfile.mkdtemp(prefix=f"r_{tag}_{port}_", dir=tmp))
        try:
            boot_floppy = round_dir / "floppy.img"
            boot_root = round_dir / "root.img"
            shutil.copyfile(os_img, boot_floppy)
            shutil.copyfile(root_img, boot_root)

            bios_rom, vga_rom = bochs_roms()

            bochs_log = round_dir / "bochs.log"
            bochsrc = round_dir / "atalanta.bochsrc"
            vbe_line = "vga: extension=vbe\n" if vbe else ""
            with open(bochsrc, "w", encoding="utf-8") as f:
                f.write(
                    f"memory: guest=32, host=32\n"
                    f"romimage: file=\"{bios_rom}\"\n"
                    f"vgaromimage: file=\"{vga_rom}\"\n"
                    f"{vbe_line}"
                    f"floppya: 1_44=\"{boot_floppy}\", status=inserted\n"
                    f"ata0: enabled=1, ioaddr1=0x1f0, ioaddr2=0x3f0, irq=14\n"
                    f"ata0-master: type=disk, path=\"{boot_root}\", mode=flat, cylinders=256, heads=16, spt=32\n"
                    f"boot: floppy\n"
                    f"com1: enabled=1, mode=socket-server, dev=127.0.0.1:{port}\n"
                    f"port_e9_hack: enabled=1, all_rings=1\n"
                    f"display_library: nogui\n"
                    f"panic: action=fatal\n"
                    f"error: action=report\n"
                    f"info: action=ignore\n"
                    f"debug: action=ignore\n"
                    f"log: \"{bochs_log}\"\n"
                )

            proc = subprocess.Popen(
                [BOCHS, "-q", "-f", str(bochsrc)],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL,
                **no_window_kwargs(),
            )

            e9_chunks = []

            def drain_e9():
                try:
                    while True:
                        chunk = proc.stdout.read(256)
                        if not chunk:
                            break
                        e9_chunks.append(chunk.decode("utf-8", errors="replace"))
                except Exception:
                    pass

            t_e9 = threading.Thread(target=drain_e9, daemon=True)
            t_e9.start()

            serial_out = ""

            def read_until(marker, timeout_s=8.0):
                nonlocal serial_out
                end_t = time.time() + timeout_s
                while time.time() < end_t:
                    if marker in serial_out:
                        return True
                    try:
                        data = sock.recv(4096)
                        if data:
                            serial_out += data.decode("utf-8", errors="replace")
                        else:
                            time.sleep(0.02)
                    except socket.timeout:
                        pass
                return marker in serial_out

            sock = None
            deadline = time.time() + 10.0
            while time.time() < deadline:
                try:
                    sock = socket.create_connection(("127.0.0.1", port), timeout=1.0)
                    break
                except OSError:
                    if proc.poll() is not None:
                        break
                    time.sleep(0.05)

            booted = False
            retry_bind = False
            if sock is None:
                log_tail = ""
                try:
                    with open(bochs_log, "r", encoding="utf-8", errors="replace") as lf:
                        log_tail = lf.read()[-400:]
                except Exception:
                    log_tail = "<log-read-error>"
                if attempt == 0 and "bind() or listen() failed" in log_tail:
                    retry_bind = True
                else:
                    print(f"  [boot:{tag}] could not connect to COM1 (proc_exit={proc.poll()}) log={log_tail!r}", flush=True)
            else:
                sock.settimeout(0.2)
                booted = read_until("root@hermes: /home/root #", 10.0)
                if booted:
                    for send, marker, timeout in steps:
                        sock.sendall(send)
                        read_until(marker, timeout)
                else:
                    log_tail = ""
                    try:
                        with open(bochs_log, "r", encoding="utf-8", errors="replace") as lf:
                            log_tail = lf.read()[-400:]
                    except Exception:
                        log_tail = "<log-read-error>"
                    print(f"  [boot:{tag}] no 'root@hermes: /home/root #' prompt, log={log_tail!r}", flush=True)

            try:
                proc.kill()
                proc.wait(timeout=3)
            except Exception:
                pass
            if sock is not None:
                try:
                    sock.close()
                except Exception:
                    pass
            t_e9.join(timeout=1.0)
            if retry_bind:
                continue
            e9_text = "".join(e9_chunks)
            return serial_out, e9_text, booted
        finally:
            shutil.rmtree(round_dir, ignore_errors=True)
    return "", "", False


def prepare_gui_disks(out_dir: Path, os_img: Path, root_img: Path, persist: bool = False):
    """Prepare the images for a --run-gui launch; return (floppy, root, created).

    Bochs takes an exclusive lock on every image it opens (BUG-001), so the
    boot floppy is always a per-launch copy. Without ``persist`` the FAT32 root
    disk is a per-launch copy too (removed on exit). With ``persist`` (ADR-0012)
    the root disk is the fixed ``atalanta-persist-root.img`` under ``out_dir``:
    created from the freshly built root template on first use, then reused
    untouched on later launches after its size is checked against the template.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    tag = f"run_{os.getpid()}"
    launch_os = out_dir / f"{tag}_atalanta-floppy.img"
    if persist:
        launch_root = out_dir / PERSIST_ROOT_NAME
        if launch_root.exists():
            expected = root_img.stat().st_size
            actual = launch_root.stat().st_size
            if actual != expected:
                raise ValueError(
                    f"persistent root disk {launch_root} has size {actual}, "
                    f"expected {expected}; delete it to reformat"
                )
            shutil.copyfile(os_img, launch_os)
            return launch_os, launch_root, False
        shutil.copyfile(root_img, launch_root)
        shutil.copyfile(os_img, launch_os)
        return launch_os, launch_root, True
    launch_root = out_dir / f"{tag}_atalanta-root.img"
    shutil.copyfile(os_img, launch_os)
    shutil.copyfile(root_img, launch_root)
    return launch_os, launch_root, False


def cleanup_gui_disks(launch_os: Path, launch_root: Path, persist: bool = False) -> None:
    """Remove the per-launch copies; with ``persist`` the root disk is kept."""
    paths = (launch_os,) if persist else (launch_os, launch_root)
    for path in paths:
        try:
            path.unlink()
        except OSError:
            pass


def check_persist_disk(tmp: Path, os_img: Path, root_img: Path) -> tuple[bool, str]:
    """Verify the interactive launcher disk lifecycle without Bochs (ADR-0012)."""
    work = tmp / "persist_check"
    if work.exists():
        shutil.rmtree(work)
    try:
        # (a) non-persistent run: per-launch copies, both removed on cleanup
        a_os, a_root, a_created = prepare_gui_disks(work, os_img, root_img, False)
        if a_created or not a_os.is_file() or not a_root.is_file():
            return False, "non-persist: per-launch copies missing"
        if a_root.name == PERSIST_ROOT_NAME:
            return False, "non-persist: root disk reused the persistent path"
        cleanup_gui_disks(a_os, a_root, False)
        if a_os.exists() or a_root.exists():
            return False, "non-persist: cleanup left copies"

        # (b) first persistent run: created from the template, only floppy removed
        b_os, b_root, b_created = prepare_gui_disks(work, os_img, root_img, True)
        if not b_created or b_root != work / PERSIST_ROOT_NAME or not b_root.is_file():
            return False, "persist: first run did not create the persistent disk"
        if b_root.read_bytes() != root_img.read_bytes():
            return False, "persist: created disk differs from the root template"
        marker = b"PERSIST-MARKER"
        with open(b_root, "r+b") as handle:  # simulate a guest write
            handle.seek(0)
            handle.write(marker)
        cleanup_gui_disks(b_os, b_root, True)
        if b_os.exists() or not b_root.is_file():
            return False, "persist: cleanup removed the persistent disk"

        # (c) second persistent run: the existing disk is reused untouched
        c_os, c_root, c_created = prepare_gui_disks(work, os_img, root_img, True)
        if c_created or c_root != b_root or not c_root.is_file():
            return False, "persist: second run did not reuse the disk"
        with open(c_root, "rb") as handle:
            head = handle.read(len(marker))
        cleanup_gui_disks(c_os, c_root, True)
        if head != marker:
            return False, "persist: second run overwrote the persistent disk"

        # (d) wrong-size existing persistent disk is rejected untouched
        b_root.write_bytes(b"broken")
        try:
            prepare_gui_disks(work, os_img, root_img, True)
        except ValueError:
            pass
        else:
            return False, "persist: wrong-size disk was not rejected"
        if b_root.read_bytes() != b"broken":
            return False, "persist: wrong-size disk was rewritten"
        return True, ""
    finally:
        shutil.rmtree(work, ignore_errors=True)


def run_gui(out_dir, os_img: Path, root_img: Path, persist: bool = False) -> int:
    """Launch Bochs with a GUI from per-launch floppy copies and a data disk.

    Bochs takes an exclusive lock on every image it opens (BUG-001), so each
    launch gets its own floppy copy. By default the FAT32 root disk is a
    per-launch copy removed on exit; with ``persist`` (ADR-0012) the fixed
    ``atalanta-persist-root.img`` under ``out_dir`` is created from the root
    template on first use, reused untouched afterwards and kept on exit.
    """
    if out_dir is None:
        out_dir = DIST_DIR
    try:
        launch_os, launch_root, root_created = prepare_gui_disks(
            out_dir, os_img, root_img, persist
        )
    except (OSError, ValueError) as exc:
        print(f"[error] {exc}")
        return 2

    bios_rom, vga_rom = bochs_roms()
    serial_log = out_dir / "serial.log"
    bochsrc = out_dir / "bochsrc"
    with open(bochsrc, "w", encoding="utf-8") as f:
        f.write(
            f"memory: guest=32, host=32\n"
            f"romimage: file=\"{bios_rom}\"\n"
            f"vgaromimage: file=\"{vga_rom}\"\n"
            f"vga: extension=vbe\n"
            f"floppya: 1_44=\"{launch_os}\", status=inserted\n"
            f"ata0: enabled=1, ioaddr1=0x1f0, ioaddr2=0x3f0, irq=14\n"
            f"ata0-master: type=disk, path=\"{launch_root}\", mode=flat, cylinders=256, heads=16, spt=32\n"
            f"boot: floppy\n"
            f"com1: enabled=1, mode=file, dev=\"{serial_log}\"\n"
            f"port_e9_hack: enabled=1, all_rings=1\n"
        )
    print(f"[run-gui] images -> {out_dir}")
    if persist:
        state = "created" if root_created else "reused"
        print(f"[run-gui] persistent root disk {state}: {launch_root}")
    print("[run-gui] launching Bochs GUI (close the window or run 'halt' to exit)")
    try:
        rc = subprocess.run([BOCHS, "-q", "-f", str(bochsrc)]).returncode
    finally:
        cleanup_gui_disks(launch_os, launch_root, persist)
    if rc != 0 and persist:
        print(f"[run-gui] Bochs exited with code {rc}; persistent root disk kept at {launch_root}")
    return rc


def check_golden(images):
    """Assert image sha256 values against tools/golden-images.sha256.

    ``images`` maps an image basename to its lowercase hex sha256. Returns
    ``(ok, detail)``: ok is True only when every image is listed in the
    manifest with a matching digest and the manifest names no unknown image
    (ADR-0007; INV-05 stdlib only).
    """
    manifest = TOOLS_DIR / "golden-images.sha256"
    try:
        lines = manifest.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        return False, f"manifest unreadable: {manifest.name} ({exc})"

    expected = {}
    problems = []
    for raw in lines:
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) != 2:
            problems.append(f"malformed manifest line: {line!r}")
            continue
        digest, name = parts
        if name not in images:
            problems.append(f"unknown image in manifest: {name}")
            continue
        expected[name] = digest

    for name, actual in images.items():
        if name not in expected:
            problems.append(f"missing from manifest: {name}")
        elif expected[name].lower() != actual.lower():
            problems.append(f"{name} mismatch: manifest={expected[name]} actual={actual}")

    return (False, "; ".join(problems)) if problems else (True, "")


def run_boot29_userland_utils(tmp: Path, mbr_bin: Path, ldr_bin: Path, krn_exe: Path, root_img: Path) -> bool:
    """Run Boot 29 (userland_utils), record check result and return ok."""
    # Boot 29: P28 userland utility migration and piped fd 0 sys_read
    # (ADR-0043 / TC-046). Steps u1..u12 are the thin built-in forwarders
    # (must produce FR-21/FR-22 outputs with zero start/wait banners);
    # u13..u17 run /bin/wc.kex directly under start --caps profiles and
    # re-test iotest after piped runs; u18 checks ps; u19 runs kextest.
    os_uutil = pack_floppy(tmp, mbr_bin, ldr_bin, krn_exe, "os_uutil.img")
    uutil_commands = [
        "wc /HELLO.TXT",
        "wc /BIG.TXT",
        "echo hello world | wc",
        "echo one two | wc | cat",
        "echo saved > /UTILF.TXT | wc",
        "cat /UTILF.TXT",
        "wc",
        "wc /MISSING.TXT",
        "head /HELLO.TXT",
        "tail /HELLO.TXT",
        "head",
        "tail",
        "start -w /bin/wc.kex /HELLO.TXT",
        "echo one two | start -w /bin/wc.kex",
        "start --caps=console -w /bin/wc.kex /HELLO.TXT",
        "start --caps=none -w /bin/wc.kex /HELLO.TXT",
        "start -w /bin/iotest.kex",
        "ps",
        "kextest",
    ]
    uutil_steps = []
    for idx, command in enumerate(uutil_commands, start=1):
        tag = f"u{idx}"
        uutil_steps.append((
            f"{command}\necho $env:OS-{tag}\n".encode("ascii"),
            f"Matum x64 OS-{tag}\n",
            20.0 if command in ("start -w /bin/iotest.kex", "kextest") else 12.0,
        ))
    serial_u, _, booted_u = boot_and_drive(tmp, os_uutil, root_img, uutil_steps)
    u_segs = boot_step_segments(serial_u, "u", len(uutil_commands))
    fwd_expected = {
        1: "1 3 22",
        2: "0 1 5000",
        3: "1 2 12",
        4: "1 2 8",
        5: "0 0 0",
        6: "saved\n",
        7: "wc: missing input",
        8: "wc: file not found",
        9: "Hello Atalanta FAT32!",
        10: "Hello Atalanta FAT32!",
        11: "head: missing input",
        12: "tail: missing input",
    }
    fwd_ok = u_segs is not None
    if u_segs is not None:
        for idx, want in fwd_expected.items():
            seg = u_segs[idx]
            if want not in seg or "start ok" in seg or "wait ok" in seg:
                fwd_ok = False
        if ("wc: missing input" in u_segs[5] or "0 0 0" not in u_segs[5]):
            fwd_ok = False

    s13 = u_segs[13] if u_segs is not None else ""
    s14 = u_segs[14] if u_segs is not None else ""
    s15 = u_segs[15] if u_segs is not None else ""
    s16 = u_segs[16] if u_segs is not None else ""
    s17 = u_segs[17] if u_segs is not None else ""
    s18 = u_segs[18] if u_segs is not None else ""
    s19 = u_segs[19] if u_segs is not None else ""
    direct_ok = (
        "start ok id=1\n1 3 22\nwait ok id=1 exit=0\n" in s13
        and "start ok id=1" in s14 and "1 2 8\n" in s14 and "wait ok id=1 exit=0" in s14
        and "start ok id=1" in s15 and "wc: file not found" in s15
        and "wait ok id=1 exit=1" in s15 and "1 3 22" not in s15
        and "start ok id=1" in s16 and "wait ok id=1 exit=1" in s16
        and "wc:" not in s16 and "1 3 22" not in s16
        and "iotest: OK" in s17 and "iotest: FAIL" not in s17
        and "wait ok id=1 exit=0" in s17
        and "0 main running" in s18 and s18.count("running") == 1
        and "kex validation: OK" in s19 and "kex validation: FAIL" not in s19
    )
    totals_ok = (
        serial_u.count("start ok id=") == 5
        and serial_u.count("wait ok id=") == 5
        and serial_u.count("wait ok id=1 exit=0") == 3
        and serial_u.count("wait ok id=1 exit=1") == 2
        and serial_u.count("1 3 22") == 2
        and serial_u.count("1 2 8") == 2
        and serial_u.count("0 0 0") == 1
        and serial_u.count("wc: missing input") == 1
        and serial_u.count("wc: file not found") == 2
    )
    uutil_ok = (
        booted_u and u_segs is not None and fwd_ok and direct_ok and totals_ok
        and "PANIC" not in serial_u
    )
    check("userland_utils", uutil_ok,
          f"fwd_ok={fwd_ok} direct_ok={direct_ok} totals_ok={totals_ok} "
          f"markers_ok={u_segs is not None} booted={booted_u} serial={serial_u[-7000:]!r}")


def _round_boot_cli(tmp: Path, mbr_bin: Path, ldr_bin: Path, krn_exe: Path, os_img: Path, root_img: Path) -> None:
    # Boot 1: shell CLI + long mode banner + PMM stats.
    serial, e9_text, booted = boot_and_drive(tmp, os_img, root_img, [
        (b"help\n", "Commands: help clear echo emit mem info halt reboot", 3.0),
        (b"help \n", "Commands: help clear echo emit mem info halt reboot", 3.0),
        (b" help\n", "Commands: help clear echo emit mem info halt reboot", 3.0),
        (b"info\n", "Long Mode (64-bit)", 3.0),
        (b"mem\n", "PMM free memory:", 3.0),
        (b"echo hello_atalanta_x64\n", "hello_atalanta_x64", 3.0),
        (b"halt\n", "System halted.", 3.0),
    ])
    check("boot_long_mode", "Matum x64 OS booted in 64-bit Long Mode!" in serial,
          f"serial={serial[:300]!r} e9={e9_text!r}" if not booted else "")
    cli_ok = (
        "Commands: help clear echo emit mem info halt reboot" in serial
        and "Long Mode (64-bit)" in serial
        and "Usable RAM:" in serial
        and "hello_atalanta_x64" in serial
        and "System halted." in serial
    )
    check("shell_cli", cli_ok, f"serial={serial[:300]!r}")
    pmm_ok = (
        "PMM total frames:" in serial
        and "PMM used frames:" in serial
        and "PMM free frames:" in serial
        and "PMM free memory:" in serial
    )
    check("pmm_mem_stats", pmm_ok, f"serial={serial[:300]!r}")

def _round_exception_ud(tmp: Path, mbr_bin: Path, ldr_bin: Path, krn_exe: Path, os_img: Path, root_img: Path) -> None:
    # Boot 2: #UD exception via 'ud'.
    os_ud = pack_floppy(tmp, mbr_bin, ldr_bin, krn_exe, "os_ud.img")
    serial_ud, _, _ = boot_and_drive(tmp, os_ud, root_img, [(b"ud\n", "desc=#UD", 3.0)])
    check("exception_ud", "code=6" in serial_ud and "desc=#UD" in serial_ud,
          f"serial={serial_ud[:300]!r}")

def _round_exception_pf(tmp: Path, mbr_bin: Path, ldr_bin: Path, krn_exe: Path, os_img: Path, root_img: Path) -> None:
    # Boot 3: #PF exception via 'pf'.
    os_pf = pack_floppy(tmp, mbr_bin, ldr_bin, krn_exe, "os_pf.img")
    serial_pf, _, _ = boot_and_drive(tmp, os_pf, root_img, [(b"pf\n", "cr2=0xDEADBEEF", 3.0)])
    check("exception_pf",
          "code=14" in serial_pf and "desc=#PF" in serial_pf and "cr2=0xDEADBEEF" in serial_pf,
          f"serial={serial_pf[:300]!r}")

def _round_pmm_self_test(tmp: Path, mbr_bin: Path, ldr_bin: Path, krn_exe: Path, os_img: Path, root_img: Path) -> None:
    # Boot 4: PMM self-test via 'pmmtest'.
    os_pmm = pack_floppy(tmp, mbr_bin, ldr_bin, krn_exe, "os_pmm.img")
    serial_pmm, _, _ = boot_and_drive(tmp, os_pmm, root_img, [(b"pmmtest\n", "PMM self-test: OK", 3.0)])
    check("pmm_self_test", "PMM self-test: OK" in serial_pmm, f"serial={serial_pmm[:300]!r}")

def _round_vmm_self_test(tmp: Path, mbr_bin: Path, ldr_bin: Path, krn_exe: Path, os_img: Path, root_img: Path) -> None:
    # Boot 5: VMM self-test via 'vmmtest'.
    os_vmm = pack_floppy(tmp, mbr_bin, ldr_bin, krn_exe, "os_vmm.img")
    serial_vmm, _, _ = boot_and_drive(tmp, os_vmm, root_img, [(b"vmmtest\n", "VMM self-test: OK", 5.0)])
    check("vmm_self_test",
          "VMM map/verify: OK" in serial_vmm and "VMM self-test: OK" in serial_vmm,
          f"serial={serial_vmm[:300]!r}")

def _round_fat32(tmp: Path, mbr_bin: Path, ldr_bin: Path, krn_exe: Path, os_img: Path, root_img: Path) -> None:
    # Boot 6: FAT32 read-only volume at / (ADR-0006, FR-08/FR-09).
    os_fat = pack_floppy(tmp, mbr_bin, ldr_bin, krn_exe, "os_fat.img")
    serial_fat, _, _ = boot_and_drive(tmp, os_fat, root_img, [
        (b"ls /\n", "HELLO.TXT", 3.0),
        (b"ls /\n", "BIG.TXT", 3.0),
        (b"cat /HELLO.TXT\n", "Hello Atalanta FAT32!", 3.0),
        (b"cat /hello.txt\n", "cat: file not found", 3.0),
        (b"cat /MISSING.TXT\n", "cat: file not found", 3.0),
        (b"cat /BIG.TXT\n", "BIGEND", 5.0),
        (b"echo hello-write > /WRITE.TXT\n", "write ok", 3.0),
        (b"ls /\n", "WRITE.TXT", 3.0),
        (b"cat /WRITE.TXT\n", "hello-write\n", 3.0),
        (b"echo trimmed-ok > /WRITE.TXT\n", "write ok", 3.0),
        (b"cat /WRITE.TXT\n", "trimmed-ok\n", 3.0),
        (b"echo longer-second-content > /WRITE.TXT\n", "write ok", 3.0),
        (b"cat /WRITE.TXT\n", "longer-second-content\n", 3.0),
        (b"ls /\n", "WRITE.TXT", 3.0),
        (b"echo replaced-hello > /HELLO.TXT\n", "write ok", 3.0),
        (b"cat /HELLO.TXT\n", "replaced-hello\n", 3.0),
        (b"emit 5000 > /MULTI.TXT\n", "write ok", 3.0),
        (b"cat /MULTI.TXT\n", "01234567\n", 5.0),
        (b"echo tiny > /BIG.TXT\n", "write ok", 3.0),
        (b"cat /BIG.TXT\n", "tiny\n", 3.0),
        (b"emit 16000 > /BIG.TXT\n", "write ok", 5.0),
        (b"cat /BIG.TXT\n", "0123456789ABCDEF\n", 8.0),
        (b"emit 500 >> /BIG.TXT\n", "append: file too large", 3.0),
        (b"cat /BIG.TXT\n", "0123456789ABCDEF\n", 8.0),
        (b"echo -more >> /WRITE.TXT\n", "append ok", 3.0),
        (b"cat /WRITE.TXT\n", "longer-second-content\n-more\n", 3.0),
        (b"echo -tail >> /HELLO.TXT\n", "append ok", 3.0),
        (b"cat /HELLO.TXT\n", "replaced-hello\n-tail\n", 3.0),
        (b"echo x >> /MISSING.TXT\n", "append: no such file", 3.0),
        (b"emit 3200 >> /MULTI.TXT\n", "append ok", 3.0),
        (b"cat /MULTI.TXT\n", "0123456789ABCDEF\n", 8.0),
        (b"mkdir /SUB\n", "mkdir ok", 3.0),
        (b"echo hi > /SUB/INSIDE.TXT\n", "write ok", 3.0),
        (b"cat /SUB/INSIDE.TXT\n", "hi\n", 5.0),
        (b"cd /SUB\n", "root@hermes: /SUB #", 3.0),
        (b"cat INSIDE.TXT\n", "hi\n", 5.0),
        (b"cd ..\n", "root@hermes: / #", 3.0),
        (b"mkdir /SUB/NEST\n", "mkdir ok", 3.0),
        (b"rmdir /SUB/NEST\n", "rmdir ok", 3.0),
        (b"rmdir /SUB\n", "rmdir: not empty", 3.0),
        (b"cat /NOPE/X\n", "cat: file not found", 3.0),
        (b"rm /WRITE.TXT\n", "rm ok", 3.0),
        (b"cat /WRITE.TXT\n", "cat: file not found", 3.0),
        (b"rm /BIG.TXT\n", "rm ok", 3.0),
        (b"cat /BIG.TXT\n", "cat: file not found", 3.0),
        (b"ls /SUB\n", "INSIDE.TXT", 3.0),
        (b"mkdir /hello\n", "mkdir ok", 3.0),
        (b"echo ok > /hello/ok.txt\n", "write ok", 3.0),
        (b"cat /hello/ok.txt\n", "ok\n", 3.0),
        (b"cd /hello\n", "root@hermes: /hello #", 3.0),
        (b"ls\n", "ok.txt", 3.0),
        (b"cd ..\n", "root@hermes: / #", 3.0),
        (b"rm /MISSING.TXT\n", "rm: no such file", 3.0),
        (b"echo reuse-after-delete > /REUSED.TXT\n", "write ok", 3.0),
        (b"cat /REUSED.TXT\n", "reuse-after-delete\n", 3.0),
        (b"halt\n", "System halted.", 3.0),
    ])
    check("fat32_mount", "Mounted FAT32 volume at / (read-write)" in serial_fat,
          f"serial={serial_fat[:400]!r}")
    check("fat32_list",
          "HELLO.TXT" in serial_fat and "BIG.TXT" in serial_fat
          and "Hello Atalanta FAT32!" in serial_fat,
          f"serial={serial_fat[:400]!r}")
    check("fat32_cat",
          "Hello Atalanta FAT32!" in serial_fat and "cat: file not found" in serial_fat
          and "BIGSTART:" in serial_fat and "BIGEND" in serial_fat,
          f"serial={serial_fat[:400]!r}")
    check("fat32_write",
          "write ok" in serial_fat and "\nWRITE.TXT\n" in serial_fat
          and "hello-write\n" in serial_fat,
          f"serial={serial_fat[:400]!r}")
    fat_overwrite_ok = (
        "trimmed-ok\n" in serial_fat
        and "longer-second-content\n" in serial_fat
        and "replaced-hello\n" in serial_fat
        and serial_fat.count("\nWRITE.TXT\n") == 2
        and "tiny\n" in serial_fat
        and emit_bytes(16000) + "\n" in serial_fat
    )
    check("fat32_overwrite", fat_overwrite_ok,
          f"serial_tail={serial_fat[-600:]!r}")
    fat_append_ok = (
        "append ok" in serial_fat
        and "longer-second-content\n-more\n" in serial_fat
        and "replaced-hello\n-tail\n" in serial_fat
        and "append: no such file" in serial_fat
        and "append: file too large" in serial_fat
        and emit_bytes(5000) + emit_bytes(3200) + "\n" in serial_fat
    )
    check("fat32_append", fat_append_ok,
          f"serial_tail={serial_fat[-600:]!r}")
    fat_multicluster_ok = (
        emit_bytes(5000) + "\n" in serial_fat
        and "tiny\n" in serial_fat
        and emit_bytes(16000) + "\n" in serial_fat
        and emit_bytes(5000) + emit_bytes(3200) + "\n" in serial_fat
        and "append: file too large" in serial_fat
        and "append ok" in serial_fat
        and "write ok" in serial_fat
    )
    check("fat32_multicluster", fat_multicluster_ok,
          f"serial_tail={serial_fat[-600:]!r}")
    rm_at = serial_fat.find("rm ok")
    after_rm = serial_fat[rm_at:] if rm_at >= 0 else ""
    fat_delete_ok = (
        rm_at >= 0
        and after_rm.count("rm ok") == 2
        and after_rm.count("cat: file not found") == 2
        and "rm: no such file" in after_rm
        and "reuse-after-delete\n" in after_rm
    )
    check("fat32_delete", fat_delete_ok,
          f"serial_tail={serial_fat[-600:]!r}")
    fat_subdir_ok = (
        "mkdir ok" in serial_fat
        and "ls /SUB\nINSIDE.TXT\n" in serial_fat
        and serial_fat.count("hi\n") >= 2
        and "rmdir ok" in serial_fat
        and "rmdir: not empty" in serial_fat
        and "ls\nok.txt\n" in serial_fat
    )
    check("fat32_subdir", fat_subdir_ok,
          f"serial_tail={serial_fat[-600:]!r}")

def _round_sanity_guard(tmp: Path, mbr_bin: Path, ldr_bin: Path, krn_exe: Path, os_img: Path, root_img: Path) -> None:
    # Boot 7: runtime guard panic via 'santest' (ADR-0009).
    os_guard = pack_floppy(tmp, mbr_bin, ldr_bin, krn_exe, "os_guard.img")
    serial_guard, _, _ = boot_and_drive(tmp, os_guard, root_img, [
        (b"santest\n", "desc=santest", 3.0),
    ])
    check("sanity_guard",
          "PANIC code=144 desc=santest" in serial_guard,
          f"serial={serial_guard[:300]!r}")

def _round_interactive_debugger(tmp: Path, mbr_bin: Path, ldr_bin: Path, krn_exe: Path, os_img: Path, root_img: Path) -> None:
    # Boot 8: interactive COM1 debugger monitor (ADR-0011 / FR-12).
    os_dbg = pack_floppy(tmp, mbr_bin, ldr_bin, krn_exe, "os_dbg.img")
    serial_dbg, _, _ = boot_and_drive(tmp, os_dbg, root_img, [
        (b"dbg\n", "DEBUG stop=entry", 3.0),
        (b"regs\n", "rflags=0x", 3.0),
        (b"bogus\n", "ERR unknown", 3.0),
        (b"x 0x1000000 1\n", "ERR range", 3.0),
        (b"w 0x9000 41 42 43 44\n", "OK", 3.0),
        (b"x 0x9000 4\n", "41 42 43 44", 3.0),
        (b"bp\n", "OK", 3.0),
        (b"c\n", "DEBUG stop=bp", 3.0),
        (b"bl\n", "OK", 3.0),
        (b"bc\n", "OK", 3.0),
        (b"si\n", "DEBUG stop=step", 3.0),
        (b"c\n", "root@hermes: /home/root #", 3.0),
        (b"halt\n", "System halted.", 3.0),
    ])
    check("interactive_debugger",
          "DEBUG stop=entry" in serial_dbg
          and "dbg> " in serial_dbg
          and "rip=0x" in serial_dbg
          and "rflags=0x" in serial_dbg
          and "ERR unknown" in serial_dbg
          and "ERR range" in serial_dbg
          and "41 42 43 44" in serial_dbg
          and "DEBUG stop=bp" in serial_dbg
          and "DEBUG stop=step" in serial_dbg
          and "System halted." in serial_dbg,
          f"serial={serial_dbg[:400]!r}")

def _round_fat32_lfn(tmp: Path, mbr_bin: Path, ldr_bin: Path, krn_exe: Path, os_img: Path, root_img: Path) -> None:
    # Boot 9: VFAT long file names (ADR-0017 / FR-18): the pre-seeded
    # LongFileName.TXT is readable by its long name and by its 8.3 alias
    # (LONGFI~1.TXT); a newly created long name is listed, read via both
    # names, then both files are deleted (which releases their LFN entries).
    os_lfn = pack_floppy(tmp, mbr_bin, ldr_bin, krn_exe, "os_lfn.img")
    serial_lfn, _, _ = boot_and_drive(tmp, os_lfn, root_img, [
        (b"ls /\n", "LongFileName.TXT", 3.0),
        (b"cat /LongFileName.TXT\n", "This is a long file name.", 3.0),
        (b"cat /LONGFI~1.TXT\n", "This is a long file name.", 3.0),
        (b"echo lfn-write > /MyLongFile.TXT\n", "write ok", 3.0),
        (b"ls /\n", "MyLongFile.TXT", 3.0),
        (b"cat /MyLongFile.TXT\n", "lfn-write\n", 3.0),
        (b"cat /MYLONG~1.TXT\n", "lfn-write\n", 3.0),
        (b"rm /MyLongFile.TXT\n", "rm ok", 3.0),
        (b"cat /MyLongFile.TXT\n", "cat: file not found", 3.0),
        (b"rm /LongFileName.TXT\n", "rm ok", 3.0),
        (b"cat /LongFileName.TXT\n", "cat: file not found", 3.0),
        (b"halt\n", "System halted.", 3.0),
    ])
    check("fat32_lfn_read",
          "LongFileName.TXT" in serial_lfn
          and serial_lfn.count("This is a long file name.") >= 2,
          f"serial={serial_lfn[:400]!r}")
    check("fat32_lfn_write",
          "MyLongFile.TXT" in serial_lfn
          and serial_lfn.count("lfn-write\n") >= 2,
          f"serial={serial_lfn[:400]!r}")
    check("fat32_lfn_delete",
          serial_lfn.count("rm ok") >= 2
          and serial_lfn.count("cat: file not found") >= 2,
          f"serial={serial_lfn[:400]!r}")

def _round_shell_pipeline(tmp: Path, mbr_bin: Path, ldr_bin: Path, krn_exe: Path, os_img: Path, root_img: Path) -> None:
    # Boot 10: chained `|` pipeline with `>`/`>>` composition (ADR-0019 /
    # FR-20): stages run left-to-right; `>`/`>>` binds to the final stage;
    # an empty stage is rejected. (Non-final `>`/`>>` moved to Boot 12.)
    os_pipe = pack_floppy(tmp, mbr_bin, ldr_bin, krn_exe, "os_pipe.img")
    serial_pipe, _, _ = boot_and_drive(tmp, os_pipe, root_img, [
        (b"echo hello | cat\n", "hello\n", 3.0),
        (b"emit 5000 | cat\n", emit_bytes(5000), 3.0),
        (b"ls / | cat\n", "HELLO.TXT", 3.0),
        (b"echo hello | cat | cat\n", "hello\n", 3.0),
        (b"ls / | cat | cat\n", "HELLO.TXT", 3.0),
        (b"echo hi | cat > /PIPE.TXT\n", "write ok", 3.0),
        (b"cat /PIPE.TXT\n", "hi\n", 3.0),
        (b"emit 1000 | cat >> /PIPE.TXT\n", "append ok", 3.0),
        (b"cat\n", "cat: missing path", 3.0),
        (b"echo a | | cat\n", "pipeline: missing command", 3.0),
        (b"| cat\n", "pipeline: missing command", 3.0),
        (b"echo a |\n", "pipeline: missing command", 3.0),
        (b"halt\n", "System halted.", 3.0),
    ])
    check("shell_pipeline",
          "hello\n" in serial_pipe
          and emit_bytes(5000) in serial_pipe
          and "HELLO.TXT" in serial_pipe
          and serial_pipe.count("hello\n") >= 2
          and serial_pipe.count("HELLO.TXT") >= 2
          and "write ok" in serial_pipe
          and "hi\n" in serial_pipe
          and "append ok" in serial_pipe
          and "cat: missing path" in serial_pipe
          and serial_pipe.count("pipeline: missing command") == 3,
          f"serial={serial_pipe[:500]!r}")

def _round_stdin_consumers(tmp: Path, mbr_bin: Path, ldr_bin: Path, krn_exe: Path, os_img: Path, root_img: Path) -> None:
    # Boot 11: stdin consumers wc/head/tail (ADR-0020 / FR-21): each reads
    # a file path or the piped stdin; a bare command with no path and no
    # pipe prints "<cmd>: missing input"; a missing path prints
    # "<cmd>: file not found".
    os_stdin = pack_floppy(tmp, mbr_bin, ldr_bin, krn_exe, "os_stdin.img")
    serial_stdin, _, _ = boot_and_drive(tmp, os_stdin, root_img, [
        (b"wc /HELLO.TXT\n", "1 3 22", 3.0),
        (b"wc /BIG.TXT\n", "0 1 5000", 3.0),
        (b"head /HELLO.TXT\n", "Hello Atalanta FAT32!", 3.0),
        (b"tail /HELLO.TXT\n", "Hello Atalanta FAT32!", 3.0),
        (b"echo hello world | wc\n", "1 2 12", 3.0),
        (b"echo hello | head\n", "hello\n", 3.0),
        (b"echo hello | tail\n", "hello\n", 3.0),
        (b"ls / | wc\n", "6 6 48", 3.0),
        (b"wc\n", "wc: missing input", 3.0),
        (b"head\n", "head: missing input", 3.0),
        (b"tail\n", "tail: missing input", 3.0),
        (b"wc /MISSING.TXT\n", "wc: file not found", 3.0),
        (b"halt\n", "System halted.", 3.0),
    ])
    check("stdin_consumers",
          "1 3 22" in serial_stdin
          and "0 1 5000" in serial_stdin
          and "Hello Atalanta FAT32!" in serial_stdin
          and "1 2 12" in serial_stdin
          and "6 6 48" in serial_stdin
          and "wc: missing input" in serial_stdin
          and "head: missing input" in serial_stdin
          and "tail: missing input" in serial_stdin
          and "wc: file not found" in serial_stdin,
          f"serial={serial_stdin[:500]!r}")

def _round_pipeline_redirect(tmp: Path, mbr_bin: Path, ldr_bin: Path, krn_exe: Path, os_img: Path, root_img: Path) -> None:
    # Boot 12: non-final `>`/`>>` redirection (ADR-0021 / FR-22): a stage
    # that redirects to a file feeds empty stdin to the next stage; the
    # retired `pipeline: unsupported` message no longer appears.
    os_pr = pack_floppy(tmp, mbr_bin, ldr_bin, krn_exe, "os_pr.img")
    serial_pr, _, _ = boot_and_drive(tmp, os_pr, root_img, [
        (b"echo saved > /FILE.TXT | wc\n", "0 0 0", 3.0),
        (b"cat /FILE.TXT\n", "saved\n", 3.0),
        (b"echo x >> /FILE.TXT | wc\n", "0 0 0", 3.0),
        (b"echo a | wc > /COUNT.TXT | head\n", "write ok", 3.0),
        (b"cat /COUNT.TXT\n", "1 1 2", 3.0),
        (b"echo a | b > c | d\n", "Unknown command: d", 3.0),
        (b"echo a | | cat\n", "pipeline: missing command", 3.0),
        (b"halt\n", "System halted.", 3.0),
    ])
    check("pipeline_redirect",
          "write ok" in serial_pr
          and "append ok" in serial_pr
          and serial_pr.count("0 0 0") >= 2
          and "saved\n" in serial_pr
          and "1 1 2" in serial_pr
          and "Unknown command: d" in serial_pr
          and "pipeline: unsupported" not in serial_pr
          and "pipeline: missing command" in serial_pr,
          f"serial={serial_pr[:500]!r}")

def _round_shell_vars(tmp: Path, mbr_bin: Path, ldr_bin: Path, krn_exe: Path, os_img: Path, root_img: Path) -> None:
    # Boot 13: Hermes shell variables, the read-only $env: namespace, and
    # the cwd-aware prompt / pwd / exit commands (ADR-0022 / FR-23).
    os_vars = pack_floppy(tmp, mbr_bin, ldr_bin, krn_exe, "os_vars.img")
    serial_vars, _, _ = boot_and_drive(tmp, os_vars, root_img, [
        (b"$x = \"hello\"\n", "root@hermes: /home/root #", 3.0),
        (b"echo $x\n", "hello\n", 3.0),
        (b"$n = 42\n", "root@hermes: /home/root #", 3.0),
        (b"echo $n\n", "42\n", 3.0),
        (b"$e = \"\"\n", "root@hermes: /home/root #", 3.0),
        (b"$b = $x\n", "root@hermes: /home/root #", 3.0),
        (b"echo $b\n", "hello\n", 3.0),
        (b"$c = $n\n", "root@hermes: /home/root #", 3.0),
        (b"echo $c\n", "42\n", 3.0),
        (b"$d = $PWD\n", "root@hermes: /home/root #", 3.0),
        (b"echo $d\n", "/home/root\n", 3.0),
        (b"$os = $env:OS\n", "root@hermes: /home/root #", 3.0),
        (b"echo $os\n", "Matum x64 OS\n", 3.0),
        (b"$miss = $nope\n", "var: not found", 3.0),
        (b"$bad = OK\n", "set: expected quoted value", 3.0),
        (b"$u = \"oops\n", "set: expected quoted value", 3.0),
        (b"$PWD = x\n", "set: read-only", 3.0),
        (b"echo $PWD\n", "root@hermes: /home/root #", 3.0),
        (b"pwd\n", "root@hermes: /home/root #", 3.0),
        (b"echo $env:OS\n", "Matum x64 OS\n", 3.0),
        (b"echo $env:ARCH\n", "x64\n", 3.0),
        (b"echo $env:SHELL\n", "Hermes\n", 3.0),
        (b"$env:OS = x\n", "set: read-only", 3.0),
        (b"echo $env:NOPE\n", "var: not found", 3.0),
        (b"echo $nope\n", "var: not found", 3.0),
        (b"mkdir /SUB\n", "mkdir ok", 3.0),
        (b"cd /SUB\n", "root@hermes: /SUB #", 3.0),
        (b"pwd\n", "root@hermes: /SUB #", 3.0),
        (b"echo $PWD\n", "root@hermes: /SUB #", 3.0),
        (b"cd ..\n", "root@hermes: / #", 3.0),
        (b"exit\n", "System halted.", 3.0),
    ])
    check("shell_vars",
          "hello\n" in serial_vars
          and "echo $n\n42\n" in serial_vars
          and serial_vars.count("set: expected quoted value") == 2
          and serial_vars.count("set: read-only") == 2
          and "Matum x64 OS\n" in serial_vars
          and "x64\n" in serial_vars
          and "Hermes\n" in serial_vars
          and "echo $b\nhello\n" in serial_vars
          and "echo $c\n42\n" in serial_vars
          and "echo $d\n/home/root\n" in serial_vars
          and "echo $os\nMatum x64 OS\n" in serial_vars
          and serial_vars.count("var: not found") == 3
          and "echo $PWD\n/home/root\n" in serial_vars
          and "pwd\n/home/root\n" in serial_vars
          and "root@hermes: /SUB #" in serial_vars
          and "pwd\n/SUB\n" in serial_vars
          and "echo $PWD\n/SUB\n" in serial_vars
          and "cd ..\nroot@hermes: / #" in serial_vars
          and "System halted." in serial_vars,
          f"serial={serial_vars[:600]!r}")

def _round_shell_var_table_full(tmp: Path, mbr_bin: Path, ldr_bin: Path, krn_exe: Path, os_img: Path, root_img: Path) -> None:
    # Boot 14: the 17th distinct variable name fills the 16-slot table and
    # prints "var: table full" (ADR-0022 / FR-23).
    var_assigns = [(f"$v{i} = \"x\"\n".encode(), "root@hermes: /home/root #", 3.0) for i in range(16)]
    var_assigns.append((b"$v16 = \"x\"\n", "var: table full", 3.0))
    os_tbl = pack_floppy(tmp, mbr_bin, ldr_bin, krn_exe, "os_tbl.img")
    serial_tbl, _, _ = boot_and_drive(tmp, os_tbl, root_img, var_assigns)
    check("shell_var_table_full",
          "var: table full" in serial_tbl,
          f"serial={serial_tbl[:600]!r}")

def _round_shell_relative_cd(tmp: Path, mbr_bin: Path, ldr_bin: Path, krn_exe: Path, os_img: Path, root_img: Path) -> None:
    # Boot 15: relative `cd` from the root must not produce a doubled
    # leading slash. The default cwd is /home/root, so `cd /` first anchors
    # to the root; `cd etc` -> prompt "/etc", pwd -> "/etc" (not "//etc"),
    # `cd ..` pops to "/" and a second `..` stays clamped at "/". The
    # pre-seeded /etc/ok.txt (ADR-0024) is readable via an absolute path.
    os_cd = pack_floppy(tmp, mbr_bin, ldr_bin, krn_exe, "os_cd.img")
    serial_cd, _, _ = boot_and_drive(tmp, os_cd, root_img, [
        (b"cd /\n", "root@hermes: / #", 3.0),
        (b"cd etc\n", "root@hermes: /etc #", 3.0),
        (b"pwd\n", "/etc\n", 3.0),
        (b"cat /etc/ok.txt\n", "ok\n\n", 6.0),
        (b"cd ..\n", "root@hermes: / #", 3.0),
        (b"cd ..\n", "root@hermes: / #", 3.0),
        (b"cd /etc\n", "root@hermes: /etc #", 3.0),
        (b"pwd\n", "/etc\n", 3.0),
        (b"halt\n", "System halted.", 3.0),
    ])
    check("shell_relative_cd_no_double_slash",
          "cd /\nroot@hermes: / #" in serial_cd
          and "cd etc\nroot@hermes: /etc #" in serial_cd
          and "pwd\n/etc\n" in serial_cd
          and "//etc" not in serial_cd
          and "cd ..\nroot@hermes: / #" in serial_cd
          and serial_cd.count("root@hermes: / #") >= 3
          and "ok\n\n" in serial_cd
          and "System halted." in serial_cd,
          f"serial={serial_cd[:600]!r}")

def _round_kernel_multitask(tmp: Path, mbr_bin: Path, ldr_bin: Path, krn_exe: Path, os_img: Path, root_img: Path) -> None:
    # Boot 16: preemptive round-robin multitasking (ADR-0026 / FR-24).
    # Task 0 is the shell; `spawn busy` must not stall it (preemption),
    # `spawn worker` prints worker 0..4 then idles, and `kill` reclaims
    # the slot so the final `ps` lists only task 0 again.
    os_mt = pack_floppy(tmp, mbr_bin, ldr_bin, krn_exe, "os_mt.img")
    serial_mt, _, _ = boot_and_drive(tmp, os_mt, root_img, [
        (b"ps\n", "0 main running", 3.0),
        (b"spawn busy\n", "spawn ok id=1", 3.0),
        (b"ps\n", "1 busy runnable", 3.0),
        (b"kill 1\n", "kill ok", 3.0),
        (b"spawn worker\n", "spawn ok id=1", 3.0),
        (b"", "worker 4", 6.0),
        (b"kill 1\n", "kill ok", 3.0),
        (b"ps\n", "0 main running", 3.0),
        (b"spawn\n", "spawn: missing name", 3.0),
        (b"spawn nope\n", "spawn: bad name", 3.0),
        (b"kill 0\n", "kill: bad id", 3.0),
        (b"halt\n", "System halted.", 3.0),
    ])
    check("kernel_multitask",
          serial_mt.count("0 main running") == 3
          and "1 busy runnable" in serial_mt
          and serial_mt.count("spawn ok id=1") == 2
          and serial_mt.count("kill ok") == 2
          and all(f"worker {i}" in serial_mt for i in range(5))
          and "spawn: missing name" in serial_mt
          and "spawn: bad name" in serial_mt
          and "kill: bad id" in serial_mt
          and "System halted." in serial_mt,
          f"serial={serial_mt[:800]!r}")

def _round_shell_tab_complete(tmp: Path, mbr_bin: Path, ldr_bin: Path, krn_exe: Path, os_img: Path, root_img: Path) -> None:
    # Boot 17: shell Tab completion. A single file match is completed in
    # place, a single directory match gains a trailing slash, multiple
    # matches extend their common prefix, and files with no further common
    # prefix are listed before the command continues.
    os_tab = pack_floppy(tmp, mbr_bin, ldr_bin, krn_exe, "os_tab.img")
    serial_tab, _, _ = boot_and_drive(tmp, os_tab, root_img, [
        (b"cd /\n", "root@hermes: / #", 3.0),
        (b"hel\t\n", "Commands: help clear", 3.0),
        (b"in\t\n", "Matum x64 OS | Long Mode", 3.0),
        (b"s\t\t\n", "Unknown command: s", 3.0),
        (b"cat HEL\t\n", "Hello Atalanta FAT32!", 3.0),
        (b"cat /HEL\t\n", "Hello Atalanta FAT32!", 3.0),
        (b"cd /ho\t\n", "root@hermes: /home #", 3.0),
        (b"cd /\n", "root@hermes: / #", 3.0),
        (b"echo one > /aa1.txt\n", "write ok", 3.0),
        (b"echo two > /aa2.txt\n", "write ok", 3.0),
        (b"ls /aa\t\t\n", "ls: no such directory", 3.0),
        (b"echo x > /foobar1.txt\n", "write ok", 3.0),
        (b"echo y > /foobar2.txt\n", "write ok", 3.0),
        (b"ls /foo\t\n", "ls /foobar", 3.0),
        (b"$color = \"red\"\n", "root@hermes: / #", 3.0),
        (b"$count = \"7\"\n", "root@hermes: / #", 3.0),
        (b"echo $P\t\n", "echo $PWD", 3.0),
        (b"echo $env:O\t\n", "echo $env:OS", 3.0),
        (b"echo $colo\t\n", "echo $color", 3.0),
        (b"echo $c\t\t\n", "var: not found", 3.0),
        (b"halt\n", "System halted.", 3.0),
    ])
    check("shell_tab_complete",
          "cat /HELLO.TXT" in serial_tab
          and "cat HELLO.TXT" in serial_tab
          and "Hello Atalanta FAT32!" in serial_tab
          and "cd /home/" in serial_tab
          and "root@hermes: /home #" in serial_tab
          and "aa1.txt\naa2.txt" in serial_tab
          and "ls /foobar" in serial_tab
          and "Commands: help clear" in serial_tab
          and "Matum x64 OS | Long Mode" in serial_tab
          and "santest\nspawn" in serial_tab
          and "Unknown command: s" in serial_tab
          and "echo $PWD" in serial_tab
          and "echo $env:OS" in serial_tab
          and "Matum x64 OS\n" in serial_tab
          and "echo $color" in serial_tab
          and "red\n" in serial_tab
          and "$color\n$count" in serial_tab
          and "var: not found" in serial_tab
          and "System halted." in serial_tab,
          f"serial={serial_tab[:8000]!r}")

def _round_heap_self_test(tmp: Path, mbr_bin: Path, ldr_bin: Path, krn_exe: Path, os_img: Path, root_img: Path) -> None:
    # Boot 18: kernel heap allocator self-test (ADR-0033 / FR-28). The
    # `heap` command drives alloc/free/coalescing/alignment/out-of-memory
    # and prints "Heap self-test: OK", then trips the double-free guard.
    os_heap = pack_floppy(tmp, mbr_bin, ldr_bin, krn_exe, "os_heap.img")
    serial_heap, _, _ = boot_and_drive(tmp, os_heap, root_img, [
        (b"heap\n", "desc=kfree: double free", 8.0),
    ])
    check("heap_self_test",
          "Heap self-test: OK" in serial_heap
          and "PANIC code=144 desc=kfree: double free" in serial_heap,
          f"serial={serial_heap[:500]!r}")

def _round_ring3_hello(tmp: Path, mbr_bin: Path, ldr_bin: Path, krn_exe: Path, os_img: Path, root_img: Path) -> None:
    # Boot 19: ring-3 user mode (ADR-0034 / FR-29). `spawn hello` runs the
    # built-in ring-3 entry task_hello, which prints "hello from ring 3"
    # through an int 0x80 putstr syscall and then exits back to the shell,
    # reclaiming its kernel + user stacks so `ps` lists only task 0 again.
    os_ring3 = pack_floppy(tmp, mbr_bin, ldr_bin, krn_exe, "os_ring3.img")
    serial_ring3, _, _ = boot_and_drive(tmp, os_ring3, root_img, [
        (b"spawn hello\n", "spawn ok id=1", 3.0),
        (b"", "hello from ring 3", 6.0),
        (b"ps\n", "0 main running", 3.0),
        (b"halt\n", "System halted.", 3.0),
    ])
    check("ring3_hello",
          "spawn ok id=1" in serial_ring3
          and "hello from ring 3" in serial_ring3
          and "System halted." in serial_ring3,
          f"serial={serial_ring3[:800]!r}")

def _round_per_task_pagetable(tmp: Path, mbr_bin: Path, ldr_bin: Path, krn_exe: Path, os_img: Path, root_img: Path) -> None:
    # Boot 20: per-task page-table isolation (ADR-0035 / TC-036). `ptptest`
    # asserts the kernel image is supervisor-only (U/S clear at PML4[0]/
    # PDPT[0]/PD[0]); this fails in the red phase while vmm_mark_user_2m is
    # still active and passes once Batch B per-task tables replace it.
    os_ptp = pack_floppy(tmp, mbr_bin, ldr_bin, krn_exe, "os_ptp.img")
    serial_ptp, _, _ = boot_and_drive(tmp, os_ptp, root_img, [
        (b"ptptest\n", "per-task pagetable: OK", 3.0),
    ])
    check("per_task_pagetable",
          "per-task pagetable: OK" in serial_ptp,
          f"serial={serial_ptp[:800]!r}")

def _round_process_thread(tmp: Path, mbr_bin: Path, ldr_bin: Path, krn_exe: Path, os_img: Path, root_img: Path) -> None:
    # Boot 21: Windows-style process/thread split (ADR-0036 / TC-037).
    # `proctest` asserts a ring-3 process owns a private CR3 plus code
    # (W^X, executable) while two of its threads share that CR3 and map
    # non-executable (NX) user stacks. Fails in the red phase while the
    # kernel still exposes a flat 8-slot task table and no `proctest`.
    os_proc = pack_floppy(tmp, mbr_bin, ldr_bin, krn_exe, "os_proc.img")
    serial_proc, _, _ = boot_and_drive(tmp, os_proc, root_img, [
        (b"proctest\n", "process/thread: OK", 3.0),
    ])
    check("process_thread",
          "process/thread: OK" in serial_proc,
          f"serial={serial_proc[:800]!r}")

def _round_kex_validation(tmp: Path, mbr_bin: Path, ldr_bin: Path, krn_exe: Path, os_img: Path, root_img: Path) -> None:
    # Validate the KEX load view against independently specified headers.
    os_kex = pack_floppy(tmp, mbr_bin, ldr_bin, krn_exe, "os_kex.img")
    serial_kex, _, _ = boot_and_drive(tmp, os_kex, root_img, [
        (b"kextest\n", "kex validation: OK", 3.0),
    ])
    check("kex_validation",
          "kex validation: OK" in serial_kex,
          f"serial={serial_kex[:800]!r}")

def _round_putstr_validation(tmp: Path, mbr_bin: Path, ldr_bin: Path, krn_exe: Path, os_img: Path, root_img: Path) -> None:
    os_putstr = pack_floppy(tmp, mbr_bin, ldr_bin, krn_exe, "os_putstr.img")
    serial_putstr, _, _ = boot_and_drive(tmp, os_putstr, root_img, [
        (b"putstrtest\n", "putstr validation: OK", 3.0),
    ])
    check("putstr_validation", "putstr validation: OK" in serial_putstr
          and "PUTSTR_LEAK" not in serial_putstr,
          f"serial={serial_putstr[:800]!r}")

def _round_kex_load(tmp: Path, mbr_bin: Path, ldr_bin: Path, krn_exe: Path, os_img: Path, root_img: Path) -> None:
    # The linked KEX must enter through crt0 and use the fast syscall path.
    os_run = pack_floppy(tmp, mbr_bin, ldr_bin, krn_exe, "os_kex_run.img")
    serial_run, _, _ = boot_and_drive(tmp, os_run, root_img, [
        (b"spawn hello\n", "hello from ring 3", 5.0),
        (b"ps\n", "0 main running", 3.0),
        (b"kexstat\n", "kex syscalls: 2", 3.0),
    ])
    check("kex_load",
          "hello from ring 3" in serial_run
          and "kex syscalls: 2" in serial_run
          and "hello runnable" not in serial_run,
          f"serial={serial_run[:800]!r}")

def _round_kex_disk_exec(tmp: Path, mbr_bin: Path, ldr_bin: Path, krn_exe: Path, os_img: Path, root_img: Path) -> None:
    # Boot 22: disk KEX loading and Hermes `start` (ADR-0038 / TC-040).
    # The root disk carries /bin/hello.kex and /bin/args.kex built at build
    # time; `start` loads them through the bounded heap-backed VFS reader,
    # fills the crt0 initial stack with real argc/argv and runs them in a
    # new ring-3 process. Every error path reports a stable `start: ...`
    # message; the heap self-test still passes, so the load buffers were
    # freed on every path.
    os_disk = pack_floppy(tmp, mbr_bin, ldr_bin, krn_exe, "os_kex_disk.img")
    serial_disk, _, _ = boot_and_drive(tmp, os_disk, root_img, [
        (b"start /bin/hello.kex\n", "start ok id=1", 5.0),
        (b"", "hello from ring 3", 5.0),
        (b"ps\n", "0 main running", 3.0),
        (b"start /bin/args.kex alpha beta\n", "start ok id=1", 5.0),
        (b"", "argc=3 argv: /bin/args.kex alpha beta", 5.0),
        (b"ps\n", "0 main running", 3.0),
        (b"start\n", "start: missing path", 3.0),
        (b"start /bin/missing.kex\n", "start: file not found", 3.0),
        (b"start /bin\n", "start: not a file", 3.0),
        (b"start /bin/TOOLARGE.BIN\n", "start: file too large", 3.0),
        (b"start /HELLO.TXT\n", "start: invalid image", 3.0),
        (b"start /BIG.TXT\n", "start: invalid image", 3.0),
        (b"start /bin/args.kex a b c d e f g h i j k l m n o p\n",
         "start: too many arguments", 3.0),
        (b"heap\n", "Heap self-test: OK", 8.0),
        (b"", "PANIC code=144 desc=kfree: double free", 8.0),
    ])
    check("kex_disk_exec",
          serial_disk.count("start ok id=1") == 2
          and "hello from ring 3" in serial_disk
          and "argc=3 argv: /bin/args.kex alpha beta" in serial_disk
          and serial_disk.count("0 main running") == 2
          and " runnable" not in serial_disk
          and "start: missing path" in serial_disk
          and "start: file not found" in serial_disk
          and "start: not a file" in serial_disk
          and "start: file too large" in serial_disk
          and serial_disk.count("start: invalid image") == 2
          and "start: too many arguments" in serial_disk
          and "Heap self-test: OK" in serial_disk
          and "PANIC code=144 desc=kfree: double free" in serial_disk,
          f"serial={serial_disk[:1600]!r}")

def _round_kex_file_io(tmp: Path, mbr_bin: Path, ldr_bin: Path, krn_exe: Path, os_img: Path, root_img: Path) -> None:
    # Boot 23: P25 handle file I/O and foreground `start -w` (ADR-0039).
    # /bin/fileio.kex opens /HELLO.TXT, reads it through the validated
    # handle table, closes it, writes the bytes to stdout and exits with
    # the byte count. `start -w` registers the shell as waiter before the
    # child runs, emits `start ok`, blocks until exit, then atomically
    # emits `wait ok ... exit=22`; `-w` is never passed to argv.
    os_fileio = pack_floppy(tmp, mbr_bin, ldr_bin, krn_exe, "os_fileio.img")
    serial_fileio, _, _ = boot_and_drive(tmp, os_fileio, root_img, [
        (b"start -w /bin/fileio.kex\n", "wait ok id=1 exit=22", 6.0),
        (b"start -w /bin/args.kex one two\n", "argc=3 argv: /bin/args.kex one two", 6.0),
        (b"", "wait ok id=1 exit=0", 5.0),
        (b"start -w\n", "start: missing path", 3.0),
        (b"ps\n", "0 main running", 3.0),
    ])
    check("kex_file_io",
          "start ok id=1\nHello Atalanta FAT32!\nwait ok id=1 exit=22\n" in serial_fileio
          and "argc=3 argv: /bin/args.kex one two" in serial_fileio
          and "wait ok id=1 exit=0" in serial_fileio
          and "start: missing path" in serial_fileio
          and serial_fileio.count("0 main running") == 1
          and " runnable" not in serial_fileio
          and " blocked" not in serial_fileio,
          f"serial={serial_fileio[:2000]!r}")

def _round_kex_blocked_sleep(tmp: Path, mbr_bin: Path, ldr_bin: Path, krn_exe: Path, os_img: Path, root_img: Path) -> None:
    # Boot 24: P25 blocking sleep/kill (ADR-0039 §2.1). /bin/sleep.kex
    # calls sleep(60000); after a short settle `ps` shows thread 1 as
    # `blocked`, and `kill 1` reclaims the blocked thread and process.
    os_blocked = pack_floppy(tmp, mbr_bin, ldr_bin, krn_exe, "os_blocked.img")
    serial_blocked, _, _ = boot_and_drive(tmp, os_blocked, root_img, [
        (b"start /bin/sleep.kex\n", "start ok id=1", 4.0),
        (b"", "NO_WAIT_MARKER", 0.8),
        (b"ps\n", "1 /bin/sleep.kex blocked", 3.0),
        (b"kill 1\n", "kill ok", 3.0),
        (b"ps\n", "0 main running", 3.0),
    ])
    check("kex_blocked_sleep",
          "1 /bin/sleep.kex blocked" in serial_blocked
          and "kill ok" in serial_blocked
          and serial_blocked.count("0 main running") == 1
          and "/bin/sleep.kex runnable" not in serial_blocked,
          f"serial={serial_blocked[:1600]!r}")

def _round_kex_syscall_errors(tmp: Path, mbr_bin: Path, ldr_bin: Path, krn_exe: Path, os_img: Path, root_img: Path) -> None:
    # Boot 25: P25 syscall error paths (ADR-0039 §2.4). /bin/iotest.kex
    # runs 27 checks covering getpid/yield/sleep(0), wait errors, open
    # errors (ENOENT/EINVAL/EISDIR/EFBIG), read/write validation of bad
    # handles, kernel/unmapped/read-only user buffers, bad lengths and
    # close semantics; exit code 0 means every check returned the
    # documented value.
    os_iotest = pack_floppy(tmp, mbr_bin, ldr_bin, krn_exe, "os_iotest.img")
    serial_iotest, _, _ = boot_and_drive(tmp, os_iotest, root_img, [
        (b"start -w /bin/iotest.kex\n", "start ok id=1", 6.0),
        (b"", "wait ok id=1 exit=0", 6.0),
        (b"ps\n", "0 main running", 3.0),
    ])
    check("kex_syscall_errors",
          "iotest: OK" in serial_iotest
          and "wait ok id=1 exit=0" in serial_iotest
          and "0 main running" in serial_iotest
          and "iotest: FAIL" not in serial_iotest,
          f"serial={serial_iotest[:2000]!r}")

def _round_fb_console(tmp: Path, mbr_bin: Path, ldr_bin: Path, krn_exe: Path, os_img: Path, root_img: Path) -> None:
    # Boot 26: VBE 1024x768x32 linear framebuffer + full-screen Hermes TUI
    # (ADR-0040 / TC-043). `fbinfo` prints the detected BootFbInfo geometry,
    # mapped virtual address and TUI grid health over COM1; `clear` redraws
    # the TUI viewport without disturbing the framebuffer state.
    os_fb = pack_floppy(tmp, mbr_bin, ldr_bin, krn_exe, "os_fb.img")
    serial_fb, _, _ = boot_and_drive(tmp, os_fb, root_img, [
        (b"fbinfo\n", "tui=ok\nroot@hermes: /home/root # ", 4.0),
        (b"clear\n", "clear\nroot@hermes: /home/root # ", 4.0),
        (b"echo fb_clear_ok\n", "fb_clear_ok\nroot@hermes: /home/root # ", 4.0),
    ])
    check("fb_console",
          "FB 1024x768x32" in serial_fb
          and "cols=128 rows=48" in serial_fb
          and "virt=0x30000000" in serial_fb
          and "tui=ok" in serial_fb
          and "clear\nroot@hermes: /home/root # " in serial_fb
          and "fb_clear_ok" in serial_fb,
          f"serial={serial_fb[:1600]!r}")

def _round_kex_caps(tmp: Path, mbr_bin: Path, ldr_bin: Path, krn_exe: Path, os_img: Path, root_img: Path) -> None:
    # Boot 27: P26 capability rights (ADR-0041 §2.3-§2.6). /bin/capcon.kex
    # declares only CAP_CONSOLE, so its `open` must be refused with -1;
    # /bin/capfs.kex declares CAP_CONSOLE|CAP_FS_READ and reads /HELLO.TXT
    # while its effective mask still carries FS_READ; `start --caps=console`
    # shows the trust-root ceiling (a manifest cannot widen the grant);
    # /bin/capnone.kex declares nothing, owns no console and must exit with
    # code 7; /bin/capmem.kex declares a memory ceiling below its own image
    # size and must be refused with `start: not permitted`.
    os_caps = pack_floppy(tmp, mbr_bin, ldr_bin, krn_exe, "os_caps.img")
    serial_caps, _, _ = boot_and_drive(tmp, os_caps, root_img, [
        (b"start -w /bin/capcon.kex\n", "capcon: denied\r\nwait ok id=1 exit=0\n", 6.0),
        (b"start -w /bin/capfs.kex\n", "capfs: read ok\r\nwait ok id=1 exit=0\n", 6.0),
        (b"start --caps=console -w /bin/capfs.kex\n", "capfs: denied\r\nwait ok id=1 exit=0\n", 6.0),
        (b"start -w /bin/capnone.kex\n", "wait ok id=1 exit=7\n", 6.0),
        (b"start /bin/capmem.kex\n", "start: not permitted", 6.0),
        (b"start --caps=bogus /bin/capcon.kex\n", "start: bad profile", 3.0),
        (b"start --bogus /bin/capcon.kex\n", "start: bad option", 3.0),
        (b"start --caps=console -w\n", "start: missing path", 3.0),
        (b"caps\n", "profile none mask=0x0000000000000000 classes=none\nroot@hermes: /home/root # ", 4.0),
    ])
    check("kex_caps",
          "start ok id=1\ncapcon: denied\r\nwait ok id=1 exit=0\n" in serial_caps
          and "start ok id=1\nHello Atalanta FAT32!\ncapfs: read ok\r\nwait ok id=1 exit=0\n" in serial_caps
          and "start ok id=1\ncapfs: denied\r\nwait ok id=1 exit=0\n" in serial_caps
          and serial_caps.count("capfs: read ok") == 1
          and serial_caps.count("capfs: denied") == 1
          and "start ok id=1\nwait ok id=1 exit=7\n" in serial_caps
          and "start: not permitted" in serial_caps
          and "start: bad profile" in serial_caps
          and "start: bad option" in serial_caps
          and "start: missing path" in serial_caps
          and "profile default mask=0x0000000000000005 classes=fs_read,console\n" in serial_caps
          and "profile console mask=0x0000000000000004 classes=console\n" in serial_caps
          and "profile none mask=0x0000000000000000 classes=none\n" in serial_caps
          and "capcon: FAIL" not in serial_caps
          and "capfs: FAIL" not in serial_caps
          and "capmem: loaded" not in serial_caps
          and "PANIC" not in serial_caps,
          f"serial={serial_caps[:4000]!r}")

def _round_kex_objects(tmp: Path, mbr_bin: Path, ldr_bin: Path, krn_exe: Path, os_img: Path, root_img: Path) -> None:
    # Boot 28: P27 object metadata, kernel SHA-256 trust anchor and
    # zero-guess dual-runtime dispatch (ADR-0042 / FR-38 / NFR-05). Every
    # step finishes with an expanded `$env:OS` marker so cumulative serial
    # matching never returns before the command has actually completed.
    os_obj = pack_floppy(tmp, mbr_bin, ldr_bin, krn_exe, "os_obj.img")
    obj_steps = []
    obj_commands = [
        "start -w /bin/renamed.txt",
        "start /bin/scriptobj.kex",
        "start -w /bin/script.txt",
        "pwd",
        "start /bin/blob.kex",
        "start /bin/untrusted.kex",
        "start /bin/forged.kex",
        "start /bin/plain.kex",
        "start /bin/legacy.kex",
        "start /bin/mismatch.kex",
        "start /bin/badscript.kex",
        "ps",
        "kextest",
    ]
    for idx, command in enumerate(obj_commands, start=1):
        tag = f"r{idx}"
        obj_steps.append((
            f"{command}\necho $env:OS-{tag}\n".encode("ascii"),
            f"Matum x64 OS-{tag}\n",
            15.0 if command == "kextest" else 8.0,
        ))
    serial_obj, _, booted_obj = boot_and_drive(tmp, os_obj, root_img, obj_steps)
    markers_ok = booted_obj and all(
        f"Matum x64 OS-r{idx}\n" in serial_obj for idx in range(1, len(obj_commands) + 1)
    )
    obj_ok = (
        markers_ok
        and serial_obj.count("start ok id=") == 1
        and serial_obj.count("wait ok id=") == 1
        and "hello from ring 3" in serial_obj
        and serial_obj.count("script-beta\nscript ok\n") == 2
        and serial_obj.count("script-alpha\nscript-beta\n") == 2
        and serial_obj.count("script ok\nroot@hermes: /home/root #") == 2
        and serial_obj.count("/etc\n") == 2
        and "/home/root\n" in serial_obj
        and serial_obj.count("start: not permitted") == 6
        and serial_obj.count("start: invalid image") == 1
        and "script-native-should-not-run" not in serial_obj
        and "badscript-line-one" not in serial_obj
        and "blob-native-ran" not in serial_obj
        and "untrusted-native-ran" not in serial_obj
        and "forged-native-ran" not in serial_obj
        and "mismatch-native-ran" not in serial_obj
        and "legacy-native-ran" not in serial_obj
        and "kex validation: OK" in serial_obj
        and "kex validation: FAIL" not in serial_obj
        and serial_obj.count("0 main running") >= 1
        and "PANIC" not in serial_obj
    )
    check("kex_objects", obj_ok,
          f"serial_tail={serial_obj[-5000:]!r}")

def _round_userland_utils(tmp: Path, mbr_bin: Path, ldr_bin: Path, krn_exe: Path, os_img: Path, root_img: Path) -> None:
    run_boot29_userland_utils(tmp, mbr_bin, ldr_bin, krn_exe, root_img)

# Structured boot smoke round registry: (name, lpt_weight, is_fast, runner).
# Higher lpt_weight starts earlier under ThreadPoolExecutor to minimize tail latency.
BOOT_ROUNDS = [
    ('boot_cli', 50, True, _round_boot_cli),
    ('exception_ud', 40, False, _round_exception_ud),
    ('exception_pf', 40, False, _round_exception_pf),
    ('pmm_self_test', 40, False, _round_pmm_self_test),
    ('vmm_self_test', 40, False, _round_vmm_self_test),
    ('fat32', 95, False, _round_fat32),
    ('sanity_guard', 40, False, _round_sanity_guard),
    ('interactive_debugger', 45, False, _round_interactive_debugger),
    ('fat32_lfn', 55, True, _round_fat32_lfn),
    ('shell_pipeline', 60, False, _round_shell_pipeline),
    ('stdin_consumers', 55, False, _round_stdin_consumers),
    ('pipeline_redirect', 50, False, _round_pipeline_redirect),
    ('shell_vars', 60, False, _round_shell_vars),
    ('shell_var_table_full', 50, False, _round_shell_var_table_full),
    ('shell_relative_cd', 45, False, _round_shell_relative_cd),
    ('kernel_multitask', 45, False, _round_kernel_multitask),
    ('shell_tab_complete', 60, False, _round_shell_tab_complete),
    ('heap_self_test', 40, False, _round_heap_self_test),
    ('ring3_hello', 40, False, _round_ring3_hello),
    ('per_task_pagetable', 40, False, _round_per_task_pagetable),
    ('process_thread', 40, False, _round_process_thread),
    ('kex_validation', 65, False, _round_kex_validation),
    ('putstr_validation', 65, False, _round_putstr_validation),
    ('kex_load', 68, False, _round_kex_load),
    ('kex_disk_exec', 80, True, _round_kex_disk_exec),
    ('kex_file_io', 72, False, _round_kex_file_io),
    ('kex_blocked_sleep', 74, False, _round_kex_blocked_sleep),
    ('kex_syscall_errors', 70, False, _round_kex_syscall_errors),
    ('fb_console', 75, True, _round_fb_console),
    ('kex_caps', 85, False, _round_kex_caps),
    ('kex_objects', 90, True, _round_kex_objects),
    ('userland_utils', 100, True, _round_userland_utils),
]

def main() -> int:
    t_start = time.time()
    argv = sys.argv[1:]
    if "--help" in argv or "-h" in argv:
        print("usage: python tools/build_os.py [options]")
        print("  --build-only        build images and skip the boot smoke suite")
        print("  --check-golden      assert built image hashes against tools/golden-images.sha256")
        print("  --run-gui           launch the built image in Bochs (VBE 1024x768x32)")
        print("  --persist           keep FAT32 root disk across --run-gui launches")
        print("  --out DIR           copy the built images to DIR")
        print("  --list              list all registered boot smoke rounds and exit")
        print("  --fast              run only the core representative boot smoke subset")
        print("  --only R1,R2,...    run only the named boot smoke round(s)")
        print("  -j N, --jobs N      parallel Bochs workers (default min(6, cpu_count); 1=serial)")
        return 0
    if "--list" in argv:
        for name, weight, is_fast, _ in BOOT_ROUNDS:
            tag = "fast" if is_fast else "full"
            print(f"{name:24s}  [{tag}]  weight={weight}")
        return 0
    try:
        sys.stdout.reconfigure(line_buffering=True)
    except AttributeError:
        pass
    build_only = "--build-only" in argv
    run_gui_flag = "--run-gui" in argv
    persist_flag = "--persist" in argv
    check_golden_flag = "--check-golden" in argv
    fast_flag = "--fast" in argv
    if persist_flag and not run_gui_flag:
        print("[error] --persist requires --run-gui")
        return 2
    out_dir = None
    if "--out" in argv:
        idx = argv.index("--out")
        if idx + 1 >= len(argv):
            print("[error] --out requires a directory argument")
            return 2
        out_dir = Path(argv[idx + 1])
    only_rounds = None
    if "--only" in argv:
        idx = argv.index("--only")
        if idx + 1 >= len(argv):
            print("[error] --only requires a comma-separated round list")
            return 2
        only_rounds = [r.strip() for r in argv[idx + 1].split(",") if r.strip()]
    jobs = min(6, os.cpu_count() or 4)
    for flag in ("-j", "--jobs"):
        if flag in argv:
            idx = argv.index(flag)
            if idx + 1 >= len(argv):
                print(f"[error] {flag} requires an integer argument")
                return 2
            try:
                jobs = int(argv[idx + 1])
            except ValueError:
                print(f"[error] invalid {flag} value: {argv[idx + 1]}")
                return 2
            if jobs < 1:
                print(f"[error] {flag} must be >= 1")
                return 2

    missing = [name for name, tool in
               (("matumc", MATUMC), ("tatum", TATUM), ("tatum-link", TATUM_LINK))
               if not tool]
    if missing:
        print(f"[error] missing toolchain: {', '.join(missing)}")
        print("        set MATUMC / MATUM_TATUM / MATUM_TATUM_LINK or put them in ../matum and ../tatum")
        return 2
    if not BOCHS and not build_only:
        print("[skip] bochs not found; build only (no boot smoke test)")

    TMP_BASE.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="os_", dir=TMP_BASE) as tmp_s:
        tmp = Path(tmp_s)
        print(f"[build] temp dir {tmp}")
        ok = build(tmp)
        check("build_image", ok)
        if not ok:
            return 1

        mbr_bin = tmp / "mbr.bin"
        ldr_bin = tmp / "loader.bin"
        krn_exe = tmp / "kernel.exe"

        # Deterministic images + hashes (INV-08): pack once for every build so
        # identical sources can be compared byte-for-byte across runs/hosts.
        os_img = pack_floppy(tmp, mbr_bin, ldr_bin, krn_exe)
        sha = hashlib.sha256(os_img.read_bytes()).hexdigest()
        print(f"[image] {os_img.name} sha256={sha}")

        root_img = tmp / "atalanta-root.img"
        root_img.write_bytes(fat32_format.format_fat32([
            (name, (tmp / name).read_bytes()) for name in P27_DISK_FILES
        ]))
        root_sha = hashlib.sha256(root_img.read_bytes()).hexdigest()
        print(f"[image] {root_img.name} sha256={root_sha}")

        if check_golden_flag:
            ok, detail = check_golden({os_img.name: sha, root_img.name: root_sha})
            check("golden_image", ok, detail)

        if out_dir is not None:
            out_dir.mkdir(parents=True, exist_ok=True)
            for img in (os_img, root_img):
                dest = out_dir / img.name
                shutil.copyfile(img, dest)
                print(f"[image] copied to {dest}")

        if run_gui_flag:
            if not BOCHS:
                print("[error] --run-gui requires Bochs (set MATUM_BOCHS or install Bochs)")
                return 2
            return run_gui(out_dir, os_img, root_img, persist=persist_flag)

        # Launcher disk lifecycle (ADR-0012): per-launch copies vs persistent root.
        ok_persist, persist_detail = check_persist_disk(tmp, os_img, root_img)
        check("persist_disk", ok_persist, persist_detail)

        if build_only:
            print(f"build_os: {passed} passed, {failed} failed")
            return 0 if failed == 0 else 1
        if not BOCHS:
            print(f"build_os: {passed} passed, {failed} failed")
            return 0 if failed == 0 else 1

        # Each boot gets its own floppy image so a freshly-killed VM cannot
        # block the next; the shared root_img is read-only.

        selected = list(BOOT_ROUNDS)
        if fast_flag:
            selected = [r for r in BOOT_ROUNDS if r[2]]
        if only_rounds is not None:
            known = {r[0]: r for r in BOOT_ROUNDS}
            unknown = [n for n in only_rounds if n not in known]
            if unknown:
                print(f"[error] unknown boot round(s): {', '.join(unknown)}")
                print(f"        run --list to see valid rounds")
                return 2
            selected = [known[n] for n in only_rounds]

        # Schedule slowest rounds first (LPT) so parallel workers finish together.
        ordered = sorted(selected, key=lambda r: r[1], reverse=True) if jobs > 1 else selected
        print(f"[smoke] running {len(ordered)} boot round(s) with jobs={jobs}", flush=True)
        smoke_t0 = time.time()

        def _exec_round(entry):
            rname, _w, _f, fn = entry
            rt0 = time.time()
            try:
                fn(tmp, mbr_bin, ldr_bin, krn_exe, os_img, root_img)
            except Exception as exc:
                check(f"{rname}_exception", False, f"{type(exc).__name__}: {exc}")
            return rname, time.time() - rt0

        if jobs <= 1 or len(ordered) <= 1:
            for entry in ordered:
                rname, rdur = _exec_round(entry)
                print(f"  [round] {rname} ({rdur:.2f}s)", flush=True)
        else:
            with ThreadPoolExecutor(max_workers=jobs) as pool:
                futs = [pool.submit(_exec_round, entry) for entry in ordered]
                for fut in as_completed(futs):
                    rname, rdur = fut.result()
                    print(f"  [round] {rname} ({rdur:.2f}s)", flush=True)

        smoke_dur = time.time() - smoke_t0
        print(f"[smoke] {len(ordered)} round(s) finished in {smoke_dur:.2f}s (jobs={jobs})", flush=True)

    total_dur = time.time() - t_start
    print(f"build_os: {passed} passed, {failed} failed ({total_dur:.2f}s)", flush=True)
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
