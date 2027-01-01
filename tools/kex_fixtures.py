#!/usr/bin/env python3

# Copyright (c) 2026 Hexminds Technology Co., Ltd.
# SPDX-License-Identifier: Apache-2.0

"""Userland Matum KEX v2 fixture sources and manifest injection helpers.

Extracted from tools/build_os.py (TC-048). Python 3 standard library only
(INV-05); all payloads and CRC-32/IEEE headers are deterministic (INV-08).
"""

from __future__ import annotations

import struct
import zlib
from pathlib import Path

import env_config  # noqa: F401

# Compiled by Matum into a static KEX using the sibling Tatum linker.
HELLO_SOURCE = '''let initialized: i64 = 7;
let counter: i64;
export function main(): i32 {
    unsafe {
        counter = initialized;
    }
    sys_putstr("hello from ring 3");
    return 0;
}
'''

# Second disk KEX fixture (ADR-0038): prints argc and every argv string received
# through the crt0 initial stack, proving real argument delivery.
ARGS_SOURCE = '''#[panic_handler]
unsafe function on_panic(msg: String): never {
    while (1 == 1) {}
}

export unsafe function main(argc: i64, argv: pointer(pointer(u8)), envp: pointer(pointer(u8))): i32 {
    let out: u8[256];
    let o: i64 = 0;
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
    let s1: pointer(u8) = "argc=";
    let k: i64 = 0;
    while (dereference(s1 + k) != cast(u8, 0) && o < 254) {
        out[o] = dereference(s1 + k);
        o = o + 1;
        k = k + 1;
    }
    let dp: pointer(u8) = cast(pointer(u8), address(digits[0])) + p;
    k = 0;
    while (dereference(dp + k) != cast(u8, 0) && o < 254) {
        out[o] = dereference(dp + k);
        o = o + 1;
        k = k + 1;
    }
    let s2: pointer(u8) = " argv:";
    k = 0;
    while (dereference(s2 + k) != cast(u8, 0) && o < 254) {
        out[o] = dereference(s2 + k);
        o = o + 1;
        k = k + 1;
    }
    let i: i64 = 0;
    while (i < argc) {
        if (o < 254) {
            out[o] = cast(u8, 32);
            o = o + 1;
        }
        let arg: pointer(u8) = dereference(argv + i);
        k = 0;
        while (dereference(arg + k) != cast(u8, 0) && o < 254) {
            out[o] = dereference(arg + k);
            o = o + 1;
            k = k + 1;
        }
        i = i + 1;
    }
    out[o] = cast(u8, 10);
    out[o + 1] = cast(u8, 0);
    sys_putstr(cast(pointer(u8), address(out[0])));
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
    if (sys_open(p_hello, 16) == cast(i64, -22)) { ok = ok + 1; }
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
CAP_IPC = 0x10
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
    "ipctest.kex", "ipcrecv.kex",
    "fwtest.kex",
]

# P30 (ADR-0044): capability-scoped IPC test fixtures.
IPCTEST_SOURCE = """extern function sys_putstr(s: pointer(u8)): i64;
extern function sys_getcaps(): i64;
extern function sys_read(fd: i64, buf: pointer(u8), len: i64): i64;
extern function sys_write(fd: i64, buf: pointer(u8), len: i64): i64;
extern function sys_close(fd: i64): i64;
extern function sys_ipc_create(out_fds: pointer(i32)): i64;
extern function sys_ipc_grant(target_tid: i64, fd: i64): i64;

export unsafe function main(argc: i64, argv: pointer(pointer(u8)), envp: pointer(pointer(u8))): i32 {
    let fds: i32[2];
    let buf: u8[260];
    let fds_p: pointer(i32) = cast(pointer(i32), address(fds[0]));
    let b: pointer(u8) = cast(pointer(u8), address(buf[0]));
    if (argc >= 2) {
        let arg1: pointer(u8) = dereference(argv + 1);
        let target: i64 = cast(i64, dereference(arg1) - cast(u8, 48));
        if (sys_ipc_create(fds_p) != 0) {
            sys_putstr("ipcgrant: create-fail\\n");
            return 1;
        }
        let gr: i64 = sys_ipc_grant(target, cast(i64, fds[0]));
        if (gr == cast(i64, -1)) {
            sys_close(cast(i64, fds[0]));
            sys_close(cast(i64, fds[1]));
            sys_putstr("ipcgrant: denied\\n");
            return 0;
        }
        if (gr >= 0) {
            let msg: pointer(u8) = "ipc-xf";
            let wr: i64 = sys_write(cast(i64, fds[1]), msg, 6);
            sys_close(cast(i64, fds[0]));
            sys_close(cast(i64, fds[1]));
            if (wr == 6) {
                sys_putstr("ipcgrant: sent\\n");
                return 0;
            }
        } else {
            sys_close(cast(i64, fds[0]));
            sys_close(cast(i64, fds[1]));
        }
        sys_putstr("ipcgrant: FAIL\\n");
        return 1;
    }
    if ((sys_getcaps() & cast(i64, 16)) == 0) {
        if (sys_ipc_create(fds_p) == cast(i64, -1)) {
            sys_putstr("ipctest: no-ipc-denied\\n");
            return 0;
        }
        sys_putstr("ipctest: no-ipc-FAIL\\n");
        return 1;
    }
    let ok: i64 = 0;
    if (sys_ipc_create(fds_p) == 0 && fds[0] != fds[1]) { ok = ok + 1; }
    let rfd: i64 = cast(i64, fds[0]);
    let wfd: i64 = cast(i64, fds[1]);
    if (sys_read(rfd, b, 8) == cast(i64, -11)) { ok = ok + 1; }
    if (sys_write(rfd, b, 1) == cast(i64, -9)) { ok = ok + 1; }
    if (sys_read(wfd, b, 1) == cast(i64, -9)) { ok = ok + 1; }
    let hi: pointer(u8) = "hi!";
    if (sys_write(wfd, hi, 3) == 3) { ok = ok + 1; }
    if (sys_read(rfd, b, 8) == 3 && buf[0] == cast(u8, 104) && buf[1] == cast(u8, 105) && buf[2] == cast(u8, 33)) { ok = ok + 1; }
    if (sys_close(wfd) == 0 && sys_read(rfd, b, 8) == 0) { ok = ok + 1; }
    if (sys_close(rfd) == 0) { ok = ok + 1; }
    if (sys_ipc_create(fds_p) == 0) {
        rfd = cast(i64, fds[0]);
        wfd = cast(i64, fds[1]);
        if (sys_close(rfd) == 0 && sys_write(wfd, hi, 1) == cast(i64, -32)) { ok = ok + 1; }
        sys_close(wfd);
    }
    let loops: i64 = 0;
    let reuse_ok: i64 = 1;
    while (loops < 6) {
        if (sys_ipc_create(fds_p) != 0) { reuse_ok = 0; }
        else {
            sys_close(cast(i64, fds[0]));
            sys_close(cast(i64, fds[1]));
        }
        loops = loops + 1;
    }
    if (reuse_ok == 1) { ok = ok + 1; }
    if (sys_ipc_create(fds_p) == 0) {
        rfd = cast(i64, fds[0]);
        wfd = cast(i64, fds[1]);
        if (sys_ipc_grant(0, wfd) == cast(i64, -22)) { ok = ok + 1; }
        if (sys_ipc_grant(9, wfd) == cast(i64, -3)) { ok = ok + 1; }
        if (sys_ipc_grant(1, 1) == cast(i64, -9)) { ok = ok + 1; }
        let full: i64 = sys_write(wfd, b, 256);
        let over: i64 = sys_write(wfd, b, 1);
        if (full == 256 && over == cast(i64, -11)) { ok = ok + 1; }
        sys_close(rfd);
        sys_close(wfd);
    }
    if (ok == 14) {
        sys_putstr("ipctest: OK\\n");
        return 0;
    }
    sys_putstr("ipctest: FAIL\\n");
    return cast(i32, ok);
}
"""

IPCRECV_SOURCE = """extern function sys_putstr(s: pointer(u8)): i64;
extern function sys_read(fd: i64, buf: pointer(u8), len: i64): i64;
extern function sys_write(fd: i64, buf: pointer(u8), len: i64): i64;
extern function sys_close(fd: i64): i64;
extern function sys_sleep(ms: i64): i64;

export unsafe function main(): i32 {
    let buf: u8[32];
    let b: pointer(u8) = cast(pointer(u8), address(buf[0]));
    let tries: i64 = 0;
    while (tries < 150) {
        let n: i64 = sys_read(3, b, 32);
        if (n > 0) {
            sys_write(1, b, n);
            sys_putstr("\\nipcrecv: OK\\n");
            sys_close(3);
            return 0;
        }
        sys_sleep(10);
        tries = tries + 1;
    }
    sys_putstr("ipcrecv: FAIL\\n");
    return 1;
}
"""

# P31 (ADR-0045): capability-scoped writable file handle test fixture.
FWTEST_SOURCE = """extern function sys_putstr(s: pointer(u8)): i64;
extern function sys_getcaps(): i64;
extern function sys_open(path: pointer(u8), flags: i64): i64;
extern function sys_read(fd: i64, buf: pointer(u8), len: i64): i64;
extern function sys_write(fd: i64, buf: pointer(u8), len: i64): i64;
extern function sys_close(fd: i64): i64;

#[panic_handler]
unsafe function on_panic(msg: String): never {
    while (1 == 1) {}
}

export unsafe function main(argc: i64, argv: pointer(pointer(u8)), envp: pointer(pointer(u8))): i32 {
    let buf: u8[32];
    let big: u8[2048];
    let b: pointer(u8) = cast(pointer(u8), address(buf[0]));
    let bigp: pointer(u8) = cast(pointer(u8), address(big[0]));
    if ((sys_getcaps() & cast(i64, 2)) == 0) {
        if (sys_open("/FW.TXT", 7) == cast(i64, -1)) {
            sys_putstr("fwtest: no-write-denied\\n");
            return 0;
        }
        sys_putstr("fwtest: no-write-FAIL\\n");
        return 1;
    }
    if (argc >= 2) {
        let dfd: i64 = sys_open("/FW.TXT", 7);
        if (dfd >= 0) {
            let dirty: pointer(u8) = "DIRTY";
            sys_write(dfd, dirty, 5);
            sys_putstr("fwtest: dirty-exit\\n");
            return 0;
        }
        sys_putstr("fwtest: dirty-FAIL\\n");
        return 1;
    }
    let ok: i64 = 0;
    let res: u8[16];
    let p_fw: pointer(u8) = "/FW.TXT";
    let p_bin: pointer(u8) = "/bin";
    let p_nope: pointer(u8) = "/NOPE.TXT";
    let p_big: pointer(u8) = "/FWBIG.TXT";
    let ri: i64 = 0;
    while (ri < 13) { res[ri] = cast(u8, 46); ri = ri + 1; }
    res[13] = cast(u8, 10);
    res[14] = cast(u8, 0);
    if (sys_open(p_fw, 16) == cast(i64, -22)) { ok = ok + 1; res[0] = cast(u8, 80); }
    if (sys_open(p_fw, 2) == cast(i64, -22)) { ok = ok + 1; res[1] = cast(u8, 80); }
    if (sys_open(p_fw, 13) == cast(i64, -22)) { ok = ok + 1; res[2] = cast(u8, 80); }
    if (sys_open(p_bin, 5) == cast(i64, -21)) { ok = ok + 1; res[3] = cast(u8, 80); }
    if (sys_open(p_nope, 1) == cast(i64, -2)) { ok = ok + 1; res[4] = cast(u8, 80); }
    let wfd: i64 = sys_open(p_fw, 7);
    if (wfd >= 3) {
        if (sys_read(wfd, b, 4) == cast(i64, -9)) { ok = ok + 1; res[5] = cast(u8, 80); }
        if (sys_write(wfd, cast(pointer(u8), 0), 4) == cast(i64, -14)) { ok = ok + 1; res[6] = cast(u8, 80); }
        let msg: pointer(u8) = "hello-fw";
        if (sys_write(wfd, msg, 8) == 8 && sys_close(wfd) == 0) { ok = ok + 1; res[7] = cast(u8, 80); }
    }
    let rfd: i64 = sys_open(p_fw, 0);
    if (rfd >= 3) {
        let x: pointer(u8) = "x";
        if (sys_write(rfd, x, 1) == cast(i64, -9)) { ok = ok + 1; res[8] = cast(u8, 80); }
        let n: i64 = sys_read(rfd, b, 16);
        if (n == 8 && buf[0] == cast(u8, 104) && buf[7] == cast(u8, 119)) { ok = ok + 1; res[9] = cast(u8, 80); }
        sys_close(rfd);
    }
    let afd: i64 = sys_open(p_fw, 9);
    if (afd >= 3) {
        let app: pointer(u8) = "-app";
        if (sys_write(afd, app, 4) == 4 && sys_close(afd) == 0) {
            let r2: i64 = sys_open(p_fw, 0);
            if (r2 >= 3) {
                let n2: i64 = sys_read(r2, b, 16);
                if (n2 == 12 && buf[8] == cast(u8, 45) && buf[11] == cast(u8, 112)) { ok = ok + 1; res[10] = cast(u8, 80); }
                sys_close(r2);
            }
        }
    }
    let tfd: i64 = sys_open(p_fw, 7);
    if (tfd >= 3) {
        let two: pointer(u8) = "ok";
        if (sys_write(tfd, two, 2) == 2 && sys_close(tfd) == 0) {
            let r3: i64 = sys_open(p_fw, 0);
            if (r3 >= 3) {
                let n3: i64 = sys_read(r3, b, 16);
                if (n3 == 2 && buf[0] == cast(u8, 111) && buf[1] == cast(u8, 107)) { ok = ok + 1; res[11] = cast(u8, 80); }
                sys_close(r3);
            }
        }
    }
    let bfd: i64 = sys_open(p_big, 7);
    if (bfd >= 3) {
        let i: i64 = 0;
        let wsum: i64 = 0;
        while (i < 8) {
            let wr: i64 = sys_write(bfd, bigp, 2048);
            if (wr == 2048) { wsum = wsum + 1; }
            i = i + 1;
        }
        let over: i64 = sys_write(bfd, b, 1);
        if (wsum == 8 && over == cast(i64, -27) && sys_close(bfd) == 0) { ok = ok + 1; res[12] = cast(u8, 80); }
        else { sys_close(bfd); }
    }
    if (ok == 13) {
        sys_putstr("fwtest: OK\\n");
        return 0;
    }
    sys_putstr(cast(pointer(u8), address(res[0])));
    sys_putstr("fwtest: FAIL\\n");
    return cast(i32, ok);
}
"""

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

#[panic_handler]
unsafe function on_panic(msg: String): never {
    while (1 == 1) {}
}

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

#[panic_handler]
unsafe function on_panic(msg: String): never {
    while (1 == 1) {}
}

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

#[panic_handler]
unsafe function on_panic(msg: String): never {
    while (1 == 1) {}
}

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
