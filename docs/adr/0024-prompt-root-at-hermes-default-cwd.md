---
title: Prompt shows root@hermes with a # terminator and a /home/root default working directory
adr_id: ADR-0024
version: 0.2
status: Accepted
owner: funnyddq
last_reviewed: 2027-01-01
deciders: funnyddq
date: 2026-12-21
category: adr
source_of_truth: false
---

# ADR-0024 Prompt shows `root@hermes` with a `#` terminator and a `/home/root` default working directory

## 1. Context

ADR-0023 set the prompt to `root ` + path + `> ` (`root /> ` at the root). The owner now wants a conventional UNIX-style root prompt — `root@hermes: ` + path + ` #` — where `root` is the user, `hermes` is the host, `: ` separates host from path, and ` #` is the root terminator. The owner also wants the shell to start in `/home/root` (a real home directory), not `/`, so the image must seed that directory and the kernel must initialize the working directory to it at mount time.

Two related observations are folded into the same batch because they share the boot markers:

- The boot banner still said `Mounted read-only FAT32 volume at /`, which is stale: the volume has been read-write since ADR-0008 (write) and ADR-0015 (multi-cluster). It is corrected to `Mounted FAT32 volume at / (read-write)`.
- `cat /etc/ok.txt` failed with `cat: file not found` on a fresh image because `/etc/ok.txt` did not exist; the Boot 15 round-trip only worked after a manual `mkdir /etc` plus a write. The image now pre-seeds `/etc/ok.txt` (content `ok`) so the fixture is readable out of the box.

All three are user-visible boot/console-contract changes, so this is L2 and amends ADR-0023 Decision 1 (and, through it, the ADR-0022 prompt marker).

## 2. Decision

1. The prompt becomes `root@hermes: ` + current-directory path + ` #`. At the default working directory it is `root@hermes: /home/root #`; after `cd /` it is `root@hermes: / #`; in a subdirectory it is, for example, `root@hermes: /SUB #`.
2. The default working directory at boot is `/home/root`, not `/`. After mounting, the kernel resolves `/home/root` and applies it to `g_cwd_cluster`/`g_cwd_path`, so `pwd` and `$PWD` print `/home/root` at boot.
3. The mount message changes from `Mounted read-only FAT32 volume at /` to `Mounted FAT32 volume at / (read-write)`, matching the read-write reality (ADR-0008/ADR-0015).
4. The deterministic image pre-seeds four fixtures in `tools/fat32_format.py`: `/etc` (directory, cluster 7), `/etc/ok.txt` (file, cluster 8, content `ok`, 8.3 alias `OK.TXT`), `/home` (directory, cluster 9) and `/home/root` (directory, cluster 10, empty). This is the first root-image fixture change since ADR-0017.
5. This supersedes ADR-0023 Decision 1 point 1 (the prompt string) and again amends ADR-0022 Decision 1 point 2. ADR-0022 and ADR-0023 stay `Accepted`; a note at the top of each names this ADR. The shell is still named Hermes (`$env:SHELL` still returns `Hermes`) and the OS banner is unchanged.
6. FR-02's boot marker and FR-23's acceptance markers change to `root@hermes: /home/root #` / `root@hermes: /SUB #`; `pwd`/`echo $PWD` at boot now print `/home/root`, not `/`. Every `read_until("root ...> ")` marker in `tools/build_os.py` moves to the `root@hermes: ... #` form.

## 3. Consequences

Positive:

- The prompt now looks like a conventional UNIX root prompt (`user@host:path #`) and the shell starts in a real home directory, matching the owner's request.
- The boot banner no longer misstates read-only; `/etc/ok.txt` is readable without manual setup.

Negative and accepted trade-offs:

- The boot/console marker changes again (`root /> ` -> `root@hermes: /home/root #`), so FR-02/FR-23 acceptance wording and every boot-smoke marker string change (an L2 boot-contract change).
- Both golden hashes move (INV-08): the floppy hash with the kernel bytes (prompt + default working directory + mount message) and the root hash with the new fixtures.
- The prompt contains `hermes` again (as the host part of `root@hermes`), reversing ADR-0023's rejection of the combined form.

Obligations created by this decision:

- Amend FR-02's acceptance and FR-23's acceptance markers; update `../testing.md`, `../getting-started.md`, `../glossary.md`, `../high-level-design.md` §24, `../plan/roadmap.md` P16, `../development-status.md`, `../../tracking/development-log.md` and `../traceability.md`; regenerate `../context-map.md`.
- Register this ADR in `README.md`; add the amendment notes to `0022-shell-variables-hermes-prompt.md` and `0023-prompt-root-user.md`; regenerate `tools/golden-images.sha256` (both hashes).

## 4. Alternatives considered

| Alternative | Why it was rejected |
| --- | --- |
| Keep `root /> ` | Rejected by the owner, who asked for `root@hermes: /home/root #`. |
| Adopt the user@host form but keep the default working directory at `/` | Rejected: the owner asked for `/home/root` as the default working directory. |
| Keep the `Mounted read-only ...` message | Rejected: it is factually wrong; the volume is read-write since ADR-0008. |
| Require a manual `mkdir /etc` + write before `cat /etc/ok.txt` works | Rejected: the fixture should be pre-seeded so it is readable out of the box. |
| Edit ADR-0023 in place | Rejected: ADR-0023 is `Accepted`; changing an accepted decision requires a new ADR that supersedes it (ADR rules §2). |

## 5. Review triggers

- Revisit when a real user/login or hostname concept arrives (then `root` and `hermes` become genuine accounts/hostnames rather than hardcoded markers), or if the owner changes the desired prompt or home directory again.