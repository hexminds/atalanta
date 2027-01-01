#!/usr/bin/env python3

# Copyright (c) 2026 Hexminds Technology Co., Ltd.
# SPDX-License-Identifier: Apache-2.0

"""Bochs boot smoke test rounds and LPT-ordered BOOT_ROUNDS registry.

Extracted from tools/build_os.py (TC-048). Bound to build_os runtime primitives
via configure(...) to avoid circular imports. Python 3 standard library only
(INV-05).
"""

from __future__ import annotations

from pathlib import Path
import fat32_format

import env_config  # noqa: F401

# Runtime hooks injected by tools/build_os.py via configure().
boot_and_drive = None
pack_floppy = None
check = None
emit_bytes = None


def configure(*, boot_and_drive_fn, pack_floppy_fn, check_fn, emit_bytes_fn) -> None:
    """Bind build_os runtime helpers before executing boot rounds."""
    global boot_and_drive, pack_floppy, check, emit_bytes
    boot_and_drive = boot_and_drive_fn
    pack_floppy = pack_floppy_fn
    check = check_fn
    emit_bytes = emit_bytes_fn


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

def _round_ipc_caps(tmp: Path, mbr_bin: Path, ldr_bin: Path, krn_exe: Path, os_img: Path, root_img: Path) -> None:
    # Boot 30: P30 capability-scoped IPC channels (ADR-0044).
    os_ipc = pack_floppy(tmp, mbr_bin, ldr_bin, krn_exe, "os_ipc.img")
    serial_ipc, _, _ = boot_and_drive(tmp, os_ipc, root_img, [
        (b"start -w /bin/ipctest.kex\n", "ipctest: no-ipc-denied\nwait ok id=1 exit=0\n", 6.0),
        (b"start --caps=ipc -w /bin/ipctest.kex\n", "ipctest: OK\nwait ok id=1 exit=0\n", 6.0),
        (b"start /bin/sleep.kex\n", "start ok id=1\n", 4.0),
        (b"start --caps=ipc -w /bin/ipctest.kex 1\n", "ipcgrant: denied\nwait ok id=2 exit=0\n", 6.0),
        (b"kill 1\n", "kill ok\n", 4.0),
        (b"start --caps=ipc /bin/ipcrecv.kex\n", "start ok id=1\n", 4.0),
        (b"start --caps=ipc -w /bin/ipctest.kex 1\n", "ipcrecv: OK\n", 8.0),
        (b"caps\n", "profile ipc mask=0x0000000000000015 classes=fs_read,console,ipc\n", 4.0),
    ])
    check("ipc_caps",
          "ipctest: no-ipc-denied\nwait ok id=1 exit=0\n" in serial_ipc
          and "ipctest: OK\nwait ok id=1 exit=0\n" in serial_ipc
          and "ipcgrant: denied\nwait ok id=2 exit=0\n" in serial_ipc
          and "ipcgrant: sent" in serial_ipc
          and "ipc-xf\nipcrecv: OK" in serial_ipc
          and "profile ipc mask=0x0000000000000015 classes=fs_read,console,ipc\n" in serial_ipc
          and "ipctest: FAIL" not in serial_ipc
          and "ipctest: no-ipc-FAIL" not in serial_ipc
          and "ipcgrant: FAIL" not in serial_ipc
          and "ipcrecv: FAIL" not in serial_ipc
          and "PANIC" not in serial_ipc,
          f"serial={serial_ipc[:4000]!r}")

def _round_kex_file_write(tmp: Path, mbr_bin: Path, ldr_bin: Path, krn_exe: Path, os_img: Path, root_img: Path) -> None:
    # Boot 31: P31 capability-scoped writable file handles (ADR-0045).
    os_fw = pack_floppy(tmp, mbr_bin, ldr_bin, krn_exe, "os_fw.img")
    serial_fw, _, _ = boot_and_drive(tmp, os_fw, root_img, [
        (b"start -w /bin/fwtest.kex\n", "fwtest: no-write-denied\nwait ok id=1 exit=0\n", 6.0),
        (b"start --caps=fsrw -w /bin/fwtest.kex\n", "fwtest: OK\nwait ok id=1 exit=0\n", 8.0),
        (b"start --caps=fsrw -w /bin/fwtest.kex dirty\n", "fwtest: dirty-exit\nwait ok id=1 exit=0\n", 6.0),
        (b"cat /FW.TXT\n", "ok\n", 4.0),
        (b"caps\n", "profile fsrw mask=0x0000000000000007 classes=fs_read,fs_write,console\n", 4.0),
    ])
    check("kex_file_write",
          "fwtest: no-write-denied\nwait ok id=1 exit=0\n" in serial_fw
          and "fwtest: OK\nwait ok id=1 exit=0\n" in serial_fw
          and "fwtest: dirty-exit\nwait ok id=1 exit=0\n" in serial_fw
          and "DIRTY" not in serial_fw
          and "profile fsrw mask=0x0000000000000007 classes=fs_read,fs_write,console\n" in serial_fw
          and "fwtest: FAIL" not in serial_fw
          and "fwtest: no-write-FAIL" not in serial_fw
          and "fwtest: dirty-FAIL" not in serial_fw
          and "PANIC" not in serial_fw,
          f"serial={serial_fw[:4000]!r}")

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
    ('ipc_caps', 88, True, _round_ipc_caps),
    ('kex_file_write', 86, True, _round_kex_file_write),
]
