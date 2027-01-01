#!/usr/bin/env python3

# Copyright (c) 2026 Hexminds Technology Co., Ltd.
# SPDX-License-Identifier: Apache-2.0

"""Atalanta audio cue utility (docs/process/notification-protocol.md, INV-05).

  done       ascending two-tone   880 -> 1174 Hz         task completed
  attention  descending tri-tone  660 -> 523 -> 440 Hz   paused for interaction
  fail       low two-tone         330 -> 220 Hz          gate or verification failed

Usage:
  python tools/notify.py --type done
  python tools/notify.py --type attention --dry-run
  python tools/notify.py --type fail --strict    # exit non-zero if playback fails

Playback failures degrade gracefully to terminal BEL and exit 0 (unless --strict).
This is a collaboration cue, never a verification criterion.
"""

from __future__ import annotations

import argparse
import math
import os
import platform
import shutil
import struct
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import env_config  # noqa: F401

SAMPLE_RATE = 44100
NOTE_SECONDS = 0.16
GAP_SECONDS = 0.04
VOLUME = 0.35
FADE_SECONDS = 0.012

PATTERNS: dict[str, list[float]] = {
    "done": [880.0, 1174.0],
    "attention": [660.0, 523.25, 440.0],
    "fail": [330.0, 220.0],
}


def tone(freq: float, seconds: float) -> list[int]:
    total = int(SAMPLE_RATE * seconds)
    fade = max(1, int(SAMPLE_RATE * FADE_SECONDS))
    samples: list[int] = []
    for i in range(total):
        envelope = 1.0
        if i < fade:
            envelope = i / fade
        elif i > total - fade:
            envelope = max(0.0, (total - i) / fade)
        value = VOLUME * envelope * math.sin(2.0 * math.pi * freq * i / SAMPLE_RATE)
        samples.append(int(value * 32767))
    return samples


def synth(kind: str) -> list[int]:
    gap = [0] * int(SAMPLE_RATE * GAP_SECONDS)
    out: list[int] = []
    for index, freq in enumerate(PATTERNS[kind]):
        if index:
            out.extend(gap)
        out.extend(tone(freq, NOTE_SECONDS))
    return out


def write_wav(samples: list[int], path: Path) -> None:
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(SAMPLE_RATE)
        wav.writeframes(b"".join(struct.pack("<h", s) for s in samples))


def play(path: Path) -> tuple[bool, str]:
    system = platform.system()
    try:
        if system == "Windows":
            ps = shutil.which("powershell") or shutil.which("pwsh")
            if not ps:
                return False, "powershell not found"
            cmd = [
                ps,
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                f"(New-Object Media.SoundPlayer '{path}').PlaySync()",
            ]
            proc = subprocess.run(cmd, capture_output=True, timeout=15)
            return proc.returncode == 0, f"powershell rc={proc.returncode}"
        if system == "Darwin":
            if not shutil.which("afplay"):
                return False, "afplay not found"
            proc = subprocess.run(["afplay", str(path)], capture_output=True, timeout=15)
            return proc.returncode == 0, f"afplay rc={proc.returncode}"
        if shutil.which("aplay"):
            proc = subprocess.run(["aplay", "-q", str(path)], capture_output=True, timeout=15)
            return proc.returncode == 0, f"aplay rc={proc.returncode}"
        if shutil.which("paplay"):
            proc = subprocess.run(["paplay", str(path)], capture_output=True, timeout=15)
            return proc.returncode == 0, f"paplay rc={proc.returncode}"
        return False, "no audio player found (aplay/paplay)"
    except Exception as exc:
        return False, f"{type(exc).__name__}: {exc}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Atalanta audio cue utility")
    parser.add_argument(
        "--type",
        required=True,
        choices=sorted(PATTERNS),
        help="cue type: done, attention, or fail",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="synthesize samples without playing audio (CI / unattended)",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="exit non-zero if audio playback fails",
    )
    args = parser.parse_args(argv)

    samples = synth(args.type)
    if args.dry_run:
        print(f"[dry-run] {args.type}: {len(samples)} samples / {len(samples) / SAMPLE_RATE:.2f}s")
        return 0

    fd, name = tempfile.mkstemp(prefix="atalanta-cue-", suffix=".wav")
    os.close(fd)
    path = Path(name)
    try:
        write_wav(samples, path)
        ok, detail = play(path)
    finally:
        try:
            path.unlink()
        except OSError:
            pass

    if ok:
        print(f"notify: {args.type} played ({detail})")
        return 0

    sys.stdout.write("\a")
    sys.stdout.flush()
    print(f"notify: {args.type} playback failed ({detail}); fell back to terminal BEL")
    return 1 if args.strict else 0


if __name__ == "__main__":
    sys.exit(main())
