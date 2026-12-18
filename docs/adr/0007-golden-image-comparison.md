---
title: Golden image comparison for build determinism
adr_id: ADR-0007
version: 0.3
status: Accepted
owner: funnyddq
last_reviewed: 2026-12-18
deciders: funnyddq
date: 2026-12-18
category: adr
source_of_truth: false
---

# ADR-0007 Golden image comparison for build determinism

## 1. Context

INV-08 requires deterministic builds. TC-003 (ADR-0003) added a two-pass byte-compare to the `build-image` CI job: build twice in one run and compare `atalanta-floppy.img`. That proves determinism *within a run*, but it does not prove that a commit produced the *intended* bytes — a silent source or toolchain change that keeps the build deterministic but alters the output passes the current gate unnoticed.

The image layout is now stable (ADR-0006): `atalanta-floppy.img` (1.44 MiB boot floppy) and `atalanta-root.img` (64 MiB full-disk FAT32), both with fixed geometry and a known sha256. The roadmap P3 item "Golden image comparison" is therefore triggered ("when the image layout is stable enough to byte-compare"), and [`testing.md`](../testing.md) §5 already states the golden policy: a golden image, "when introduced, is a checked-in expected output updated only when the behavior change is intended, and recorded in the same commit."

## 2. Decision

1. Introduce a checked-in golden manifest `tools/golden-images.sha256` with one `<sha256>  <name>` line per image (`atalanta-floppy.img`, `atalanta-root.img`). The manifest is the single source of the expected bytes; it is a ~140-byte text file, not a ~65 MB blob.
2. `tools/build_os.py` gains a `--check-golden` mode: after building and hashing both images, it compares each hash against the manifest and reports a single `golden_image` PASS/FAIL. On mismatch it names the drifted image and prints both the expected and actual hashes, and the build exits non-zero.
3. The `build-image` CI job runs `--check-golden` on its first build pass and keeps the existing second pass + byte-compare as the within-run determinism signal; the byte-compare is extended to cover `atalanta-root.img` as well as `atalanta-floppy.img`.
4. The golden manifest is updated only for intended behavior changes, in the same commit, so the hash diff is visible in review.

## 3. Consequences

- **Positive**: binary drift across commits becomes explicit; an unintended change that silently alters image bytes now fails CI with a named image and hash.
- **Positive**: the golden stays small and diff-friendly, unlike committing the full images.
- **Negative**: any intentional binary change must update the manifest in the same commit; forgetting it fails the gate (by design, not by accident).
- **Neutral**: the within-run two-pass byte-compare remains in CI alongside the golden, so the two signals stay complementary (drift vs. determinism).

## 4. Alternatives considered

- **Commit the full image binaries as the golden**: rejected — ~65 MB of binary bloat and noisy diffs.
- **Keep only the two-pass byte-compare**: rejected — it cannot catch drift from the known-good baseline.
- **Register a stdlib-only CTest gate that invokes the build**: rejected — the other CTest gates are quick, toolchain-free checks; the golden check needs matumc/tatum and belongs to `build_os.py` and the `build-image` CI job that already clones the toolchain.
- **A golden for the floppy only**: rejected — the FAT32 root image is part of the deterministic artifact set (INV-08) and must be covered too.

## 5. Review triggers

- Re-open when a new deterministic artifact is added to the build: it must be added to the manifest in the same commit.
- Re-open if INV-08 is re-scoped again (for example, cross-host byte-identity when Matum's `x64-freestanding` is ported to Linux/macOS).
