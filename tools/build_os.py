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
import boot_tests  # noqa: E402  (32 Bochs boot smoke rounds, TC-048)
from kex_fixtures import *  # noqa: E402,F403  (userland KEX sources, constants & manifest helpers, TC-048)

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
    # Compile all 19 independent KEX fixtures concurrently (TC-048), then run
    # deterministic directory injection and anchor sorting in fixed order.
    compile_jobs = [
        ("user", "hello", HELLO_SOURCE),
        ("user", "args", ARGS_SOURCE),
        ("runtime", "fileio", FILEIO_SOURCE),
        ("runtime", "iotest", IOTEST_SOURCE),
        ("runtime", "sleep", SLEEP_SOURCE),
        ("runtime", "capcon", CAPCON_SOURCE),
        ("runtime", "capfs", CAPFS_SOURCE),
        ("runtime", "capnone", CAPNONE_SOURCE),
        ("runtime", "capmem", CAPMEM_SOURCE),
        ("runtime", "wc", WC_SOURCE),
        ("runtime", "head", HEAD_SOURCE),
        ("runtime", "tail", TAIL_SOURCE),
        ("runtime", "scriptobj", P27_SCRIPT_NATIVE_SOURCE),
        ("runtime", "blob", kex_native_marker_source("blob-native-ran")),
        ("runtime", "untrusted", kex_native_marker_source("untrusted-native-ran")),
        ("runtime", "forged", kex_native_marker_source("forged-native-ran")),
        ("runtime", "legacy", kex_native_marker_source("legacy-native-ran")),
        ("runtime", "mismatch", kex_native_marker_source("mismatch-native-ran")),
        ("runtime", "badscript", P27_SCRIPT_NATIVE_SOURCE),
    ]
    rt_obj = tmp / "runtime.obj"

    def _compile_one(job):
        kind, name, source = job
        if kind == "user":
            return compile_user_kex(name, source, tmp / f"{name}.kex")
        return compile_runtime_kex(name, source, rt_obj, tmp / f"{name}.kex")

    build_workers = min(6, os.cpu_count() or 4)
    with ThreadPoolExecutor(max_workers=build_workers) as pool:
        results = list(pool.map(_compile_one, compile_jobs))
    if not all(results):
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
    for name in ("wc", "head", "tail"):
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
        ("blob", kex_object_payload(OBJECT_KIND_BLOB_DATA, TRUST_USER_TRUSTED,
                                    EXEC_POLICY_NONE, INTERP_NONE), None),
        ("untrusted", kex_object_payload(OBJECT_KIND_NATIVE_IMAGE, TRUST_UNTRUSTED_EXTERNAL,
                                         EXEC_POLICY_NATIVE_KEX, INTERP_NONE), None),
        ("forged", native_obj, None),
        ("legacy", None, CAP_CONSOLE),
        ("mismatch", kex_object_payload(OBJECT_KIND_NATIVE_IMAGE, TRUST_USER_TRUSTED,
                                        EXEC_POLICY_HERMES_SCRIPT, INTERP_HERMES_V1), None),
    ]
    neg_bytes = {}
    for name, obj_payload, cap_req in negative_native:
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

    # Kernel units (TC-041 / TC-048): compile each Matum unit concurrently into
    # unique scratch files, then link them in fixed deterministic order.
    kernel_units = [
        ("kernel", KERNEL_DIR / "kernel.mtm"),
        ("console", KERNEL_DIR / "console.mtm"),
        ("heap", KERNEL_DIR / "heap.mtm"),
        ("ata", KERNEL_DIR / "ata.mtm"),
        ("sha256", KERNEL_DIR / "sha256.mtm"),
    ]
    kernel_objs = []
    if ok:
        def _compile_unit(entry):
            unit_name, src = entry
            scratch_asm = MATUMC_DIR / f"atalanta_{unit_name}.asm"
            scratch_obj = MATUMC_DIR / f"atalanta_{unit_name}.obj"
            rc, out, _dur = run_tool([
                MATUMC, "--target=x64-freestanding", "--entry", "kernel_main",
                "-c", str(scratch_asm), "-o", str(scratch_obj), str(src),
            ])
            unit_ok = False
            if rc != 0 or not scratch_obj.is_file():
                print(f"  [build] {src.name} -> {unit_name}.obj failed (rc={rc})\n{out}", flush=True)
            else:
                try:
                    shutil.copyfile(scratch_obj, tmp / f"{unit_name}.obj")
                    print(f"  [build] {src.name} -> {unit_name}.obj ok", flush=True)
                    unit_ok = True
                except OSError as exc:
                    print(f"  [build] {src.name} -> {unit_name}.obj failed ({exc})", flush=True)
            for path in (scratch_asm, scratch_obj):
                try:
                    path.unlink()
                except OSError:
                    pass
            return unit_ok, tmp / f"{unit_name}.obj"

        with ThreadPoolExecutor(max_workers=len(kernel_units)) as pool:
            unit_results = list(pool.map(_compile_unit, kernel_units))
        if all(uok for uok, _ in unit_results):
            kernel_objs = [obj for _, obj in unit_results]
        else:
            ok = False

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


def main() -> int:
    boot_tests.configure(
        boot_and_drive_fn=boot_and_drive,
        pack_floppy_fn=pack_floppy,
        check_fn=check,
        emit_bytes_fn=emit_bytes,
    )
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
        for name, weight, is_fast, _ in boot_tests.BOOT_ROUNDS:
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

        selected = list(boot_tests.BOOT_ROUNDS)
        if fast_flag:
            selected = [r for r in boot_tests.BOOT_ROUNDS if r[2]]
        if only_rounds is not None:
            known = {r[0]: r for r in boot_tests.BOOT_ROUNDS}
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
