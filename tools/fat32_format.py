#!/usr/bin/env python3

# Copyright (c) 2026 Hexminds Technology Co., Ltd.
# SPDX-License-Identifier: Apache-2.0

"""Deterministic full-disk FAT32 formatter (superfloppy, no MBR).

Produces a byte-identical 64 MiB FAT32 volume for the atalanta data disk.
Only the Python 3 standard library is used (INV-05); all on-disk fields are
written with fixed constants so repeated runs produce identical bytes (INV-08).

Usage:
    python tools/fat32_format.py OUT.img        # write the volume + print sha256
"""

from __future__ import annotations

import hashlib
import struct
import sys
from pathlib import Path

import env_config  # noqa: F401

SECTOR = 512
BYTES_PER_SECTOR = 512
SECTORS_PER_CLUSTER = 8
TOTAL_SECTORS = 131072          # 64 MiB
RESERVED_SECTORS = 32
NUM_FATS = 2
ROOT_CLUSTER = 2
VOLUME_ID = 0x4154414C          # "ATAL" (fixed for determinism)
VOLUME_LABEL = b"ATALANTA   "   # 11 bytes
FS_TYPE = b"FAT32   "           # 8 bytes

# Deterministic fixtures placed on the volume at format time; the boot smoke
# test asserts that the kernel can list and read them and rejects overwriting
# the multi-cluster BIG.TXT (ADR-0010).
FILE_NAME = b"HELLO   TXT"      # 8.3 encoding of "HELLO.TXT"
FILE_CONTENT = b"Hello Atalanta FAT32!\n"
FILE_CLUSTER = 3
BIG_NAME = b"BIG     TXT"       # 8.3 encoding of "BIG.TXT"
BIG_CLUSTER = 4                 # two-cluster chain: 4 -> 5
BIG_SECOND_CLUSTER = 5
BIG_SIZE = 5000                 # spans two 4096-byte clusters
_BIG_BODY_LEN = BIG_SIZE - len(b"BIGSTART:") - len(b":BIGEND")
BIG_CONTENT = (
    b"BIGSTART:"
    + (b"0123456789abcdef" * (_BIG_BODY_LEN // 16 + 1))[:_BIG_BODY_LEN]
    + b":BIGEND"
)

# VFAT long-file-name fixture (ADR-0017 / FR-18): a 16-character name that
# cannot fit in 8.3, so the volume carries two LFN entries followed by its
# 8.3 alias. The alias and checksum use the same rules as the kernel (ASCII
# letters/digits only, upper-cased, "~1" suffix).
LFN_FILE_NAME = "LongFileName.TXT"
LFN_SHORT_NAME = b"LONGFI~1TXT"       # 11-byte 8.3 alias of LFN_FILE_NAME
LFN_FILE_CONTENT = b"This is a long file name.\n"
LFN_CLUSTER = 6

# Unix-like boot fixtures (ADR-0024): a pre-seeded /etc directory holding a
# readable ok.txt, plus a /home/root directory that is the root user's home and
# the shell's default working directory. Each subdirectory carries the standard
# "." / ".." entries; /home/root holds no files at format time.
ETC_NAME = b"ETC        "             # 8.3 alias of "etc"
ETC_CLUSTER = 7
ETC_OK_NAME = b"OK      TXT"          # 8.3 alias of "ok.txt"
ETC_OK_CONTENT = b"ok\n"
ETC_OK_CLUSTER = 8
HOME_NAME = b"HOME       "            # 8.3 alias of "home"
HOME_CLUSTER = 9
HOME_ROOT_NAME = b"ROOT       "       # 8.3 alias of "root"
HOME_ROOT_CLUSTER = 10
# P24 disk KEX fixtures (ADR-0038): /bin holds the build-seeded executables
# hello.kex and args.kex (payloads supplied by build_os.py) plus a deterministic
# oversized file just above the 256 KiB loader cap so the `start: file too large`
# branch has a real FAT32 file to reject.
BIN_NAME = b"BIN        "              # 8.3 alias of "bin"
BIN_CLUSTER = 11
FIRST_FREE_CLUSTER = 12
TOOLARGE_FILE_NAME = "TOOLARGE.BIN"    # valid 8.3 name, no LFN entries needed
TOOLARGE_NAME = b"TOOLARGEBIN"         # 8.3 encoding of "TOOLARGE.BIN"
TOOLARGE_SIZE = 262145                 # 256 KiB + 1 byte: over the start cap
TOOLARGE_CHAIN_START = 12              # unused when KEX files are supplied

# Bochs ata0-master flat geometry (256 * 16 * 32 == 131072 sectors) is mirrored
# in the BPB so the CHS fields agree with the LBA geometry.
SECTORS_PER_TRACK = 32
NUMBER_OF_HEADS = 16


def _fat_size() -> int:
    """Solve FATSize32 for the fixed geometry.

    FATSize32 (in sectors) = ceil((cluster_count + 2) * 4 / 512). Cluster
    entries 0 and 1 are reserved, hence the "+ 2". With the fixed geometry the
    answer converges to 128 sectors (128 entries per sector).
    """
    fat_size = 1
    while True:
        data_sectors = TOTAL_SECTORS - RESERVED_SECTORS - NUM_FATS * fat_size
        cluster_count = data_sectors // SECTORS_PER_CLUSTER
        needed = (cluster_count + 2 + (SECTOR // 4) - 1) // (SECTOR // 4)
        if needed <= fat_size:
            return fat_size
        fat_size = needed


FAT_SIZE = _fat_size()
FIRST_DATA_SECTOR = RESERVED_SECTORS + NUM_FATS * FAT_SIZE
DATA_SECTORS = TOTAL_SECTORS - FIRST_DATA_SECTOR
CLUSTER_COUNT = DATA_SECTORS // SECTORS_PER_CLUSTER


def _cluster_to_lba(cluster: int) -> int:
    return FIRST_DATA_SECTOR + (cluster - 2) * SECTORS_PER_CLUSTER


def _dir_entry(name11: bytes, attr: int, cluster: int, size: int) -> bytes:
    """Build a 32-byte short directory entry (all timestamps zero)."""
    entry = bytearray(32)
    entry[0:11] = name11
    entry[11] = attr
    entry[20:22] = struct.pack("<H", (cluster >> 16) & 0xFFFF)  # FstClusHI
    entry[26:28] = struct.pack("<H", cluster & 0xFFFF)          # FstClusLO
    entry[28:32] = struct.pack("<I", size)
    return bytes(entry)


def _vfat_checksum(name11: bytes) -> int:
    """VFAT short-name checksum: rotate-and-add over the 11-byte name."""
    s = 0
    for b in name11:
        s = ((s & 1) << 7) + (s >> 1) + b
        s &= 0xFF
    return s


def _lfn_entry(seq: int, units: bytes, checksum: int) -> bytes:
    """Build one 32-byte VFAT LFN entry from up to 13 UTF-16LE code units.

    `seq` is the 1-based sequence number with bit 0x40 set on the final entry.
    `units` holds this entry's code units (<= 26 bytes); unused slots are
    filled with 0xFFFF. The 13 code units are split 5 / 6 / 2 across offsets
    1, 14 and 28, exactly as the kernel's LFN reader expects.
    """
    entry = bytearray(32)
    entry[0] = seq & 0xFF
    entry[11] = 0x0F
    entry[13] = checksum
    entry[26:28] = b"\x00\x00"
    for i in range(13):
        if i * 2 + 1 < len(units):
            cu = units[i * 2:i * 2 + 2]
        else:
            cu = b"\xff\xff"
        if i < 5:
            entry[1 + i * 2:1 + i * 2 + 2] = cu
        elif i < 11:
            j = i - 5
            entry[14 + j * 2:14 + j * 2 + 2] = cu
        else:
            j = i - 11
            entry[28 + j * 2:28 + j * 2 + 2] = cu
    return bytes(entry)


def _lfn_entries(name: str, short11: bytes) -> bytes:
    """Return the concatenated VFAT LFN entries (disk order: last first) for
    `name`, whose 8.3 alias is the 11-byte `short11`."""
    units = name.encode("utf-16-le")
    n_entries = (len(units) + 25) // 26          # 13 code units per entry
    checksum = _vfat_checksum(short11)
    out = bytearray()
    for seq in range(n_entries, 0, -1):
        chunk = units[(seq - 1) * 26:seq * 26]
        out += _lfn_entry(seq | (0x40 if seq == n_entries else 0), chunk, checksum)
    return bytes(out)

def _short_alias(name: str) -> bytes:
    """Derive the deterministic uppercase 8.3 alias of a simple fixture name."""
    base, _, ext = name.upper().partition(".")
    return (base[:8].ljust(8) + ext[:3].ljust(3)).encode("ascii")


def format_fat32(kex_files=None) -> bytes:
    """Return the full 64 MiB FAT32 volume as bytes.

    `kex_files` is an ordered sequence of (name, payload bytes) pairs seeded
    under /bin as VFAT names with deterministic 8.3 aliases. Allocation is a
    fixed sequential walk from BIN_CLUSTER so identical inputs always produce
    identical bytes (INV-08).
    """
    kex_files = list(kex_files) if kex_files is not None else []
    cluster_bytes = SECTORS_PER_CLUSTER * SECTOR

    # Sequential deterministic cluster assignment: /bin directory at cluster 11,
    # then every KEX payload chain, then the oversized fixture.
    next_cluster = FIRST_FREE_CLUSTER
    chains = []
    for name, content in kex_files:
        if not content:
            raise ValueError(f"KEX fixture {name!r} is empty")
        n_clusters = (len(content) + cluster_bytes - 1) // cluster_bytes
        chain = list(range(next_cluster, next_cluster + n_clusters))
        next_cluster = next_cluster + n_clusters
        chains.append((name, content, chain))
    toolarge_clusters = (TOOLARGE_SIZE + cluster_bytes - 1) // cluster_bytes
    toolarge_chain = list(range(next_cluster, next_cluster + toolarge_clusters))
    next_cluster = next_cluster + toolarge_clusters

    used_clusters = 10 + sum(len(chain) for _, _, chain in chains) + len(toolarge_chain)
    img = bytearray(TOTAL_SECTORS * SECTOR)

    # --- Sector 0: BPB ---
    boot = bytearray(SECTOR)
    boot[0:3] = b"\xEB\x3C\x90"
    boot[3:11] = b"ATALANTA"                    # OEM name (8 bytes)
    struct.pack_into("<H", boot, 11, BYTES_PER_SECTOR)
    boot[13] = SECTORS_PER_CLUSTER
    struct.pack_into("<H", boot, 14, RESERVED_SECTORS)
    boot[16] = NUM_FATS
    struct.pack_into("<H", boot, 17, 0)         # RootEntryCount = 0 (FAT32)
    struct.pack_into("<H", boot, 19, 0)         # TotalSectors16 = 0 (FAT32)
    boot[21] = 0xF8                              # Media descriptor
    struct.pack_into("<H", boot, 22, 0)         # FATSize16 = 0 (FAT32)
    struct.pack_into("<H", boot, 24, SECTORS_PER_TRACK)
    struct.pack_into("<H", boot, 26, NUMBER_OF_HEADS)
    struct.pack_into("<I", boot, 28, 0)         # HiddenSectors = 0 (superfloppy)
    struct.pack_into("<I", boot, 32, TOTAL_SECTORS)
    struct.pack_into("<I", boot, 36, FAT_SIZE)
    struct.pack_into("<H", boot, 40, 0)         # ExtFlags
    struct.pack_into("<H", boot, 42, 0)         # FSVersion
    struct.pack_into("<I", boot, 44, ROOT_CLUSTER)
    struct.pack_into("<H", boot, 48, 1)         # FSInfo sector
    struct.pack_into("<H", boot, 50, 6)         # BackupBootSector
    boot[64] = 0x80                              # DriveNumber
    boot[66] = 0x29                              # BootSignature
    struct.pack_into("<I", boot, 67, VOLUME_ID)
    boot[71:82] = VOLUME_LABEL
    boot[82:90] = FS_TYPE
    boot[510:512] = b"\x55\xAA"
    img[0:SECTOR] = boot

    # --- Sector 1: FSInfo ---
    fsi = bytearray(SECTOR)
    struct.pack_into("<I", fsi, 0, 0x41615252)   # LeadSig
    struct.pack_into("<I", fsi, 484, 0x61417272)  # StructSig
    free_count = CLUSTER_COUNT - used_clusters
    struct.pack_into("<I", fsi, 488, free_count)
    struct.pack_into("<I", fsi, 492, next_cluster)  # NextFree hint
    struct.pack_into("<I", fsi, 508, 0xAA550000)  # TrailSig
    img[SECTOR:2 * SECTOR] = fsi

    # --- FATs (two identical copies) ---
    fat = bytearray(FAT_SIZE * SECTOR)
    fat_entries = {
        0: 0x0FFFFFF8,   # cluster 0: media
        1: 0x0FFFFFFF,   # cluster 1: EOC
        2: 0x0FFFFFFF,   # root dir: EOC
        3: 0x0FFFFFFF,   # HELLO.TXT cluster: EOC
        4: BIG_SECOND_CLUSTER,  # BIG.TXT: 4 -> 5
        5: 0x0FFFFFFF,   # BIG.TXT second cluster: EOC
        6: 0x0FFFFFFF,   # LFN file cluster: EOC
        7: 0x0FFFFFFF,   # /etc dir: EOC
        8: 0x0FFFFFFF,   # /etc/ok.txt: EOC
        9: 0x0FFFFFFF,   # /home dir: EOC
        10: 0x0FFFFFFF,  # /home/root dir: EOC
        BIN_CLUSTER: 0x0FFFFFFF,  # /bin dir: EOC
    }

    def _link_chain(chain: list[int]) -> None:
        for cur, nxt in zip(chain, chain[1:]):
            fat_entries[cur] = nxt
        fat_entries[chain[-1]] = 0x0FFFFFFF

    for _name, _content, chain in chains:
        _link_chain(chain)
    _link_chain(toolarge_chain)
    for cluster, value in fat_entries.items():
        struct.pack_into("<I", fat, cluster * 4, value)
    for fat_idx in range(NUM_FATS):
        off = (RESERVED_SECTORS + fat_idx * FAT_SIZE) * SECTOR
        img[off:off + len(fat)] = fat

    # --- Root directory (cluster 2) ---
    root = bytearray(SECTORS_PER_CLUSTER * SECTOR)
    root[0:32] = _dir_entry(b".          ", 0x10, ROOT_CLUSTER, 0)
    root[32:64] = _dir_entry(b"..         ", 0x10, 0, 0)
    root[64:96] = _dir_entry(FILE_NAME, 0x20, FILE_CLUSTER, len(FILE_CONTENT))
    root[96:128] = _dir_entry(BIG_NAME, 0x20, BIG_CLUSTER, len(BIG_CONTENT))
    lfn_blob = _lfn_entries(LFN_FILE_NAME, LFN_SHORT_NAME)
    lfn_off = 128
    root[lfn_off:lfn_off + len(lfn_blob)] = lfn_blob
    short_off = lfn_off + len(lfn_blob)
    root[short_off:short_off + 32] = _dir_entry(
        LFN_SHORT_NAME, 0x20, LFN_CLUSTER, len(LFN_FILE_CONTENT))
    etc_blob = _lfn_entries("etc", ETC_NAME)
    etc_off = short_off + 32
    root[etc_off:etc_off + len(etc_blob)] = etc_blob
    etc_short_off = etc_off + len(etc_blob)
    root[etc_short_off:etc_short_off + 32] = _dir_entry(ETC_NAME, 0x10, ETC_CLUSTER, 0)
    home_blob = _lfn_entries("home", HOME_NAME)
    home_off = etc_short_off + 32
    root[home_off:home_off + len(home_blob)] = home_blob
    home_short_off = home_off + len(home_blob)
    root[home_short_off:home_short_off + 32] = _dir_entry(HOME_NAME, 0x10, HOME_CLUSTER, 0)
    bin_blob = _lfn_entries("bin", BIN_NAME)
    bin_off = home_short_off + 32
    root[bin_off:bin_off + len(bin_blob)] = bin_blob
    bin_short_off = bin_off + len(bin_blob)
    root[bin_short_off:bin_short_off + 32] = _dir_entry(BIN_NAME, 0x10, BIN_CLUSTER, 0)
    root_lba = _cluster_to_lba(ROOT_CLUSTER)
    img[root_lba * SECTOR:(root_lba + SECTORS_PER_CLUSTER) * SECTOR] = root

    # --- File data (cluster 3) ---
    file_lba = _cluster_to_lba(FILE_CLUSTER)
    img[file_lba * SECTOR:file_lba * SECTOR + len(FILE_CONTENT)] = FILE_CONTENT

    # --- BIG.TXT data (chain 4 -> 5; clusters are contiguous in the image) ---
    big_lba = _cluster_to_lba(BIG_CLUSTER)
    img[big_lba * SECTOR:big_lba * SECTOR + len(BIG_CONTENT)] = BIG_CONTENT

    # --- LFN file data (cluster 6) ---
    lfn_lba = _cluster_to_lba(LFN_CLUSTER)
    img[lfn_lba * SECTOR:lfn_lba * SECTOR + len(LFN_FILE_CONTENT)] = LFN_FILE_CONTENT

    # --- /etc directory (cluster 7): "." + ".." + ok.txt ---
    etc_dir = bytearray(SECTORS_PER_CLUSTER * SECTOR)
    etc_dir[0:32] = _dir_entry(b".          ", 0x10, ETC_CLUSTER, 0)
    etc_dir[32:64] = _dir_entry(b"..         ", 0x10, ROOT_CLUSTER, 0)
    ok_blob = _lfn_entries("ok.txt", ETC_OK_NAME)
    ok_off = 64
    etc_dir[ok_off:ok_off + len(ok_blob)] = ok_blob
    ok_short_off = ok_off + len(ok_blob)
    etc_dir[ok_short_off:ok_short_off + 32] = _dir_entry(ETC_OK_NAME, 0x20, ETC_OK_CLUSTER, len(ETC_OK_CONTENT))
    etc_lba = _cluster_to_lba(ETC_CLUSTER)
    img[etc_lba * SECTOR:(etc_lba + SECTORS_PER_CLUSTER) * SECTOR] = etc_dir

    # --- /home directory (cluster 9): "." + ".." + root ---
    home_dir = bytearray(SECTORS_PER_CLUSTER * SECTOR)
    home_dir[0:32] = _dir_entry(b".          ", 0x10, HOME_CLUSTER, 0)
    home_dir[32:64] = _dir_entry(b"..         ", 0x10, ROOT_CLUSTER, 0)
    root_blob = _lfn_entries("root", HOME_ROOT_NAME)
    root_off = 64
    home_dir[root_off:root_off + len(root_blob)] = root_blob
    root_short_off = root_off + len(root_blob)
    home_dir[root_short_off:root_short_off + 32] = _dir_entry(HOME_ROOT_NAME, 0x10, HOME_ROOT_CLUSTER, 0)
    home_lba = _cluster_to_lba(HOME_CLUSTER)
    img[home_lba * SECTOR:(home_lba + SECTORS_PER_CLUSTER) * SECTOR] = home_dir

    # --- /home/root directory (cluster 10): "." + ".." (empty home) ---
    home_root_dir = bytearray(SECTORS_PER_CLUSTER * SECTOR)
    home_root_dir[0:32] = _dir_entry(b".          ", 0x10, HOME_ROOT_CLUSTER, 0)
    home_root_dir[32:64] = _dir_entry(b"..         ", 0x10, HOME_CLUSTER, 0)
    home_root_lba = _cluster_to_lba(HOME_ROOT_CLUSTER)
    img[home_root_lba * SECTOR:(home_root_lba + SECTORS_PER_CLUSTER) * SECTOR] = home_root_dir

    # --- /etc/ok.txt data (cluster 8) ---
    ok_lba = _cluster_to_lba(ETC_OK_CLUSTER)
    img[ok_lba * SECTOR:ok_lba * SECTOR + len(ETC_OK_CONTENT)] = ETC_OK_CONTENT

    # --- /bin directory (cluster 11): "." + ".." + seeded KEX fixtures + TOOLARGE.BIN ---
    bin_dir = bytearray(cluster_bytes)
    bin_dir[0:32] = _dir_entry(b".          ", 0x10, BIN_CLUSTER, 0)
    bin_dir[32:64] = _dir_entry(b"..         ", 0x10, ROOT_CLUSTER, 0)
    off = 64
    for name, content, chain in chains:
        short11 = _short_alias(name)
        blob = _lfn_entries(name, short11)
        bin_dir[off:off + len(blob)] = blob
        off += len(blob)
        bin_dir[off:off + 32] = _dir_entry(short11, 0x20, chain[0], len(content))
        off += 32
    bin_dir[off:off + 32] = _dir_entry(TOOLARGE_NAME, 0x20, toolarge_chain[0], TOOLARGE_SIZE)
    bin_lba = _cluster_to_lba(BIN_CLUSTER)
    img[bin_lba * SECTOR:(bin_lba + SECTORS_PER_CLUSTER) * SECTOR] = bin_dir

    # --- /bin fixture data (contiguous chains assigned above) ---
    for _name, content, chain in chains:
        base = _cluster_to_lba(chain[0]) * SECTOR
        img[base:base + len(content)] = content

    return bytes(img)


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: python tools/fat32_format.py OUT.img")
        return 2
    out = Path(argv[1])
    data = format_fat32()
    out.write_bytes(data)
    print(f"fat32_format: wrote {out} ({len(data)} bytes) sha256={hashlib.sha256(data).hexdigest()}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
