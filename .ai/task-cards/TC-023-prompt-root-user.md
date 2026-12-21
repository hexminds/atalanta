---
card_id: TC-023
title: Prompt shows the interactive user (root />) instead of the shell name
level: L2
status: Done
owner: funnyddq
created: 2026-12-21
related_adr: [ADR-0023]
related_inv: [INV-02, INV-05, INV-08]
---

# TC-023 Prompt shows the interactive user (`root /> `) instead of the shell name

## Goal

The shell prompt shows the interactive user — `root ` + current path + `> ` — instead of the shell name. At root it is `root /> `; after `cd /SUB` it is `root /SUB> `. The shell is still named **Hermes**: `$env:SHELL` still returns `Hermes`, and the OS boot banner and `info` stay `Matum x64 OS`. Only the prompt marker changes — FR-02's boot marker and FR-23's acceptance markers move from `Hermes /> ` / `Hermes /SUB> ` to `root /> ` / `root /SUB> `.

## Basis

- Decision: [`docs/adr/0023-prompt-root-user.md`](../../docs/adr/0023-prompt-root-user.md) (`Accepted`, L2), which amends ADR-0022 Decision 1 (the prompt string) and FR-02/FR-23 marker wording.
- Amendment note: [`docs/adr/0022-shell-variables-hermes-prompt.md`](../../docs/adr/0022-shell-variables-hermes-prompt.md) (top note names ADR-0023 as the amendment; ADR-0022 stays `Accepted` for its remaining decisions).
- Requirements: `FR-02` boot marker and `FR-23` acceptance markers in [`docs/requirements.md`](../../docs/requirements.md); test acceptance rows in [`docs/traceability.md`](../../docs/traceability.md).
- Invariants: INV-02 (generated artifacts named "generator + check script"; only source changes), INV-05 (Python 3 standard library only), INV-08 (the floppy hash moves with the kernel bytes; the root image and its hash are unchanged).
- Related defect: BUG-004 (a relative `cd` from the root produced `//etc`) and its Boot 15 regression check share this batch's test markers.

## Change Level and Rationale

L2. The prompt is a user-visible, boot-contract marker: the console string changes (`Hermes ...> ` -> `root ...> `), which amends FR-02's acceptance wording and FR-23's acceptance markers. It does not change the shell name (`Hermes`), `$env:SHELL` (`Hermes`), the OS banner/`info` (`Matum x64 OS`), any shell command, the FAT32 on-disk format, or any existing message other than the prompt. ADR-0023 is `Accepted` and this card is `Confirmed`.

## Design Proposal (mandatory before coding)

1. **Change points and files**:
   - `kernel/kernel.mtm`: replace the `Hermes ` prefix in `shell_loop` (line 3883) with `root `; keep `kputs(g_cwd_path)` and `kputs("> ")` unchanged.
   - `tools/build_os.py`: replace every `read_until("Hermes ...> ")` marker with the `root ...> ` form (`root /> ` at root, `root /SUB> `, `root /hello> `, `root /etc> `).
   - `tools/golden-images.sha256`: regenerate the floppy hash only; the root hash is unchanged (no new fixture).
   - `docs/adr/0023-prompt-root-user.md` (new), `docs/adr/0022-shell-variables-hermes-prompt.md` (amendment note), `docs/adr/README.md` (index row).
   - `docs/requirements.md` (FR-02 acceptance, FR-23 acceptance), `docs/traceability.md` (FR-02/FR-23 rows), `docs/high-level-design.md` §24, `docs/testing.md`, `docs/getting-started.md`, `docs/glossary.md`, `docs/plan/roadmap.md` (P16), `docs/development-status.md`, `docs/development-log.md`.
   - `.ai/task-cards/TC-023-prompt-root-user.md`, `.ai/task-cards/INDEX.md` (regenerated), `.ai/sessions/SESSION-*.md`, `.ai/sessions/INDEX.md` (regenerated), `docs/context-map.md` (regenerated).

2. **Approach**: a single string change in the prompt output plus the matching marker swap in the test driver. The shell name is an environment fact (`$env:SHELL` -> `Hermes`), not the prompt marker, so the `$env:SHELL` boot check is untouched.

3. **Compatibility and impact**: the `Hermes ...> ` prompt marker is retired (FR-02's boot marker and every boot marker string change); the OS banner/`info`, `$env:SHELL` and all other shell messages are unchanged; the root image and its hash are unchanged; the floppy hash moves with the kernel bytes. No new runtime or script dependency (INV-05). No new check is added by this card (the Boot 15 check belongs to the BUG-004 fix already in HEAD 671d7df), so the pass counts stay at 29 default / 30 with `--check-golden`.

4. **Rejected alternatives and why**: keep `Hermes ` in the prompt (rejected by the owner); rename the shell to `root` (rejected — the shell name and the interactive user are distinct concepts; renaming would ripple through `$env:SHELL`, the glossary and ADR-0022 for no value); show both (`Hermes(root)> ` / `root@Hermes> `) (rejected — clutter); edit ADR-0022 in place (rejected — an accepted ADR is amended by a new ADR, not rewritten). All rejected in ADR-0023 §4.

5. **Verification method**: the existing boot checks, whose prompt markers move to the `root ...> ` form; the `$env:SHELL` check still asserts `Hermes`.

## Files Allowed to Change (whitelist)

- `kernel/kernel.mtm`
- `tools/build_os.py`, `tools/golden-images.sha256` (regenerated floppy hash)
- `docs/adr/0023-prompt-root-user.md` (new), `docs/adr/0022-shell-variables-hermes-prompt.md` (amendment note), `docs/adr/README.md`
- `docs/requirements.md`, `docs/traceability.md`, `docs/high-level-design.md`, `docs/testing.md`, `docs/getting-started.md`, `docs/glossary.md`, `docs/plan/roadmap.md`, `docs/development-status.md`, `docs/development-log.md`, `docs/context-map.md` (regenerated)
- `.ai/task-cards/TC-023-prompt-root-user.md`, `.ai/task-cards/INDEX.md` (regenerated), `.ai/sessions/SESSION-*.md`, `.ai/sessions/INDEX.md` (regenerated)

## Explicitly Forbidden

- Renaming the shell itself (`Hermes` -> anything) or changing `$env:SHELL`
- Changing the OS boot banner or the `info` output (they stay `Matum x64 OS`)
- Changing any shell command, variable, `$env:` entry, or message other than the prompt
- Changing the FAT32 on-disk format or the VFS mount contract
- Adding third-party runtime or script dependencies (INV-05)
- Hand-editing generated artifacts (INV-02): only `gen_ai_index.py`, the context-map generator and the golden-images regeneration run the writes
- Writing implementation code before ADR-0023 is `Accepted` and this card is `Confirmed`

## Test Plan

- Tests modified: `tools/build_os.py` — replace the `Hermes ...> ` prompt markers with the `root ...> ` form throughout; the Boot 15 `shell_relative_cd_no_double_slash` check (BUG-004) already uses the path-specific prompt markers.
- Red-phase command and expected failure: `python tools/build_os.py` with the marker swap in place but the kernel unchanged -> every prompt-based check fails (the old `Hermes /> ` prompt appears).
- Failure paths: the `$env:SHELL` check still returns `Hermes` (unchanged); the prompt shows `root ` + path + `> `.

## Acceptance

- [x] Red phase observed and recorded
- [x] Green phase observed and recorded
- [x] Verification row from AGENTS.md §2.2 applied
- [x] Generated artifacts regenerated and checked
- [x] Controlled documents bumped once
- [x] Commit message carries a type prefix and an anchor
- [x] No new compiler warnings

## Documents to Sync

- [x] docs/requirements.md (FR-02 acceptance, FR-23 acceptance), docs/traceability.md (FR-02/FR-23 rows)
- [x] docs/high-level-design.md §24, docs/testing.md, docs/getting-started.md, docs/glossary.md, docs/plan/roadmap.md (P16)
- [x] docs/development-status.md, docs/development-log.md, docs/context-map.md (regenerated)
- [x] docs/adr/0023-prompt-root-user.md (`Accepted`), docs/adr/0022-shell-variables-hermes-prompt.md (amendment note), docs/adr/README.md
- [x] `.ai` card/index/session

## Actual Changes / Deviations

- Implemented as designed: `shell_loop` now prints `root ` + `g_cwd_path` + `> `; the shell name, `$env:SHELL` (`Hermes`) and the OS banner are unchanged.
- `tools/build_os.py`: every `Hermes ...> ` prompt marker moved to the `root ...> ` form (`root /> `, `root /SUB> `, `root /hello> `, `root /etc> `).
- `tools/golden-images.sha256`: floppy hash regenerated (`13d7fa7b…` -> `0073c123…`); root hash unchanged.
- Deviations: none. The Boot 15 check is owned by the BUG-004 fix (HEAD 671d7df) and shares this batch's markers, so this card adds no new check and the pass counts stay 29 default / 30 `--check-golden`.