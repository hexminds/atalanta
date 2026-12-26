# Changelog

All notable product changes to **Atalanta** are documented in this file.
This project follows [Semantic Versioning](https://semver.org/) (`MAJOR.MINOR.PATCH`) for OS image/kernel releases (distinct from controlled-document revision locks `0.1 -> 0.2`).

## [Unreleased]

### Added
- Tri-repo native governance alignment (`TC-050`, `TC-051`): upstream `matumc` / `tatum` capability probes in `tools/doctor.py`, `tools/notify.py`, `tools/check_commit_msg.py`, `.githooks/commit-msg`, `README.zh-Hans.md`, and `tools/` gate script consolidation.

## [0.1.0] - 2026-12-26

### Summary
- Initial SemVer baseline for the Atalanta OS (16->32->64-bit boot chain, freestanding Matum kernel, KEX userland format, 32-round parallel Bochs smoke/Golden verification, and deterministic image SHA-256 checks).
