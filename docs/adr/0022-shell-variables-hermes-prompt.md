---
title: Shell variables, environment variables, pwd/exit, and the Hermes PowerShell-style prompt
adr_id: ADR-0022
version: 0.6
status: Accepted
owner: funnyddq
last_reviewed: 2027-01-01
deciders: funnyddq
date: 2026-12-21
category: adr
source_of_truth: false
---

# ADR-0022 Shell variables, environment variables, `pwd`/`exit`, and the Hermes PowerShell-style prompt

> **Amended by [ADR-0023](0023-prompt-root-user.md)**: the prompt marker changed from `Hermes ` + path + `> ` to `root ` + path + `> ` (`root /> ` at root). The shell name, `$env:SHELL` (`Hermes`) and the OS banner are unchanged.
>
> **Amended by [ADR-0024](0024-prompt-root-at-hermes-default-cwd.md)**: the prompt marker is now `root@hermes: ` + path + ` #` (`root@hermes: /home/root #` at the default working directory) and the default working directory is `/home/root`, not `/`. The shell name, `$env:SHELL` (`Hermes`) and the OS banner are unchanged.
>
> **Amended by [ADR-0025](0025-shell-assignment-quoted-strings.md)**: assignment values now have two legal forms — a double-quoted string (`$a = "OK"`, empty allowed, no escapes) or a bare non-empty decimal literal (`$a = 1`); anything else prints `set: expected quoted value` and does not assign. The `$PWD`/`$env:` read-only behavior, expansion and the 16-slot table are unchanged.
>
> **Amended by [ADR-0028](0028-shell-assignment-variable-reference.md)**: assignment values gain a third legal form — a `$`-prefixed variable reference (`$b = $a`, `$b = $PWD`, `$b = $env:OS`) resolved exactly like `shell_expand` and copied verbatim; an undefined reference prints `var: not found` and assigns nothing. The quoted-string and numeric-literal forms, the read-only behavior, expansion and the 16-slot table are unchanged.

## 1. Context

The shell is still a fixed-prompt interpreter: the prompt is a static `matum> ` string, `cd` only mutates the kernel-global `g_cwd_cluster` silently and there is no `pwd` or `exit`, and the shell has no variables. The owner wants to converge on a complete kernel plus a PowerShell-like shell.

Four owner constraints shape this decision:

1. Adopt PowerShell's `$name` variable syntax, but do **not** copy PowerShell's built-in variable set (`$PSVersionTable`, `$?`, `$LASTEXITCODE`, `$null`, ...). The built-in set must stay minimal to the kernel's own needs.
2. No Linux-side freestanding work is required for this; it proceeds independently of NFR-04.
3. The shell is named **Hermes**.
4. Add a minimal environment-variable namespace (`$env:`) that exposes the kernel's own boot identity (OS, architecture, shell name), kept read-only and limited to what the kernel actually knows at boot.

Two prior decisions must be revisited. ADR-0016 §4 explicitly deferred two things — showing the working directory in the prompt (rejected there as "breaks the boot-smoke console contract") and `pwd` (deferred, with `cd` kept silent). This ADR reverses that deferral. Separately, FR-02's acceptance and the boot smoke test use `matum> ` as the kernel-entry marker, so changing the prompt is a boot/console contract change (L2).

## 2. Decision

### Decision 1 — the shell is named Hermes and the prompt shows the working directory (L2, boot/console contract)

1. The interactive shell is named **Hermes**. The OS boot banner and the `info` command stay OS-level (`Matum x64 OS`) and are unchanged.
2. The prompt becomes `Hermes ` + current-directory path + `> ` (PowerShell style: a short marker, then the location, then `> `). At root it is `Hermes /> `; in a subdirectory it is, for example, `Hermes /SUB> `.
3. The working directory shown is a new kernel string `g_cwd_path` maintained by `cd` (Decision 3). The static `matum> ` prompt is removed.
4. This supersedes ADR-0016 §4's deferral of "show the working directory in the prompt" and changes the FR-02 boot marker from `matum> ` to `Hermes /> `; every `read_until("matum> ")` in `tools/build_os.py` moves to the Hermes prompt.

### Decision 2 — shell variables (L2)

1. **Syntax.** PowerShell-style `$name`. Assignment is a statement of the form `$name = value` (a line whose first non-space byte is `$`); it is silent on success. `name` matches `[A-Za-z_][A-Za-z0-9_]*`.
2. **Expansion.** Before command dispatch, every `$name` token in the line is replaced by its value. `$PWD` expands to the current path. A `$` not followed by a name byte stays literal. An undefined `$name` prints `var: not found` and the line is not executed.
3. **Built-ins.** Only `$PWD` (read-only; equals the `pwd` output). Assigning to it prints `set: read-only`. There is deliberately no `$PSVersionTable`, `$?`, `$LASTEXITCODE` or `$null`; the environment namespace is `$env:` (Decision 5).
4. **Storage.** A fixed table of up to 16 variables, name at most 15 bytes and value at most 63 bytes (both NUL-terminated). Defining a 17th distinct name prints `var: table full`.

### Decision 3 — `pwd` (L2)

- `pwd` prints `g_cwd_path` (a `/`-prefixed path; `/` at root) followed by `\n`. The path is maintained in `cmd_cd` by a `cwd_apply(path, n)` helper that normalizes components with the same semantics `vfs_resolve_path` uses (absolute reset to `/`, skip `.`/empty, pop on `..`, append a name otherwise), so the string and the resolved cluster agree; the boot check asserts this agreement.

### Decision 4 — `exit` (L2)

- `exit` is an alias for `halt`: it prints the stable `System halted.` and halts; an optional numeric argument is ignored. PowerShell `exit` returns to its host, but a single-address-space kernel has no host to return to, so halt is the natural mapping.

### Decision 5 — environment variables (L2)

1. **Namespace.** PowerShell-style `$env:NAME` reads an environment variable; `NAME` matches `[A-Za-z_][A-Za-z0-9_]*`. It is distinct from shell variables: `$env` alone is an ordinary user shell-variable name, and `$env:NAME` is only special when the `:` immediately follows.
2. **Set.** Three read-only variables expose the kernel's own boot identity, resolved by name from hardcoded strings (no table): `$env:OS` = `Matum x64 OS`, `$env:ARCH` = `x64`, `$env:SHELL` = `Hermes`. This is the entire environment — the kernel keeps it to what it actually knows at boot.
3. **Read-only.** `$env:X = value` prints `set: read-only`. An unknown `$env:NOPE` prints `var: not found` (and the line is not executed). There is deliberately no mutable environment and no `$env:PATH`/`$env:HOME` (no process model or home directory to inherit or set).
4. **Expansion.** The `$`-scan in `shell_preprocess` handles `$env:NAME` before a plain `$name`; expansion is identical to shell variables (a value is substituted into the line before the `|`/`>`/`>>` split).

## 3. Consequences

Positive:

- The shell gains a PowerShell-like identity (the Hermes name and the working directory in the prompt), variables (`$name` / `$PWD`) and `pwd`/`exit`, matching the owner's goal.
- The prompt doubles as a current-directory indicator, so `cd` is no longer silent: every prompt change reflects the working directory.
- The read-only `$env:` namespace exposes the kernel's boot identity (`OS`, `ARCH`, `SHELL`) to the shell, distinct from user shell variables.

Negative and accepted trade-offs:

- Reverses ADR-0016 §4's explicit deferral (cwd in the prompt and `pwd`). ADR-0016 stays historical and is not edited; this ADR records the supersession.
- The `matum> ` boot marker is removed, so FR-02's acceptance wording and the boot-smoke marker strings change (a boot/console contract change).
- The kernel grows (variable table, path string, `cwd_apply`, the `shell_preprocess` expansion pass and two commands), so the floppy golden hash moves with the kernel bytes (INV-08); the root image and its hash are unchanged (no new fixture).
- Values are expanded before the `|`/`>`/`>>` split, so a value containing an operator would be re-interpreted as an operator — a documented limitation (values are opaque text and should not embed operators).

Obligations created by this decision:

- Add `FR-23` (recorded `Not started` in `../requirements.md` and `../traceability.md` during planning, then `Implemented`) and amend FR-02's acceptance (`matum> ` -> `Hermes /> `). FR-23 covers shell variables, environment variables, the prompt, `pwd` and `exit`.
- Update `../high-level-design.md` (§1/§6 plus a new shell-variables/prompt section), `../testing.md` (§3 and the `matum> ` references), `../glossary.md` (`Hermes`, `shell variable`, `environment variable`, `prompt`), `../getting-started.md` (`matum> ` -> Hermes prompt), `../plan/roadmap.md` (P16), `../development-status.md`, `../../tracking/development-log.md` and `../context-map.md` (regenerated).
- Register this ADR in `README.md`; regenerate `tools/golden-images.sha256` (floppy only); keep INV-05 (no new runtime or script dependency).

## 4. Alternatives considered

| Alternative | Why it was rejected |
| --- | --- |
| Copy PowerShell's built-in variables (`$PSVersionTable`, `$?`, `$LASTEXITCODE`, `$null`, ...) | Rejected by the owner: do not blindly copy PowerShell; the built-in set must stay minimal to the kernel's needs (`$PWD`, a minimal read-only `$env:` set, plus user variables). |
| A full mutable environment (settable `$env:`, `$env:PATH`, inheritance to child processes) | Rejected: there is no process model or home directory, so `$env:` is a read-only, fixed 3-variable boot-identity namespace. |
| Keep the static `matum> ` prompt and add `pwd` only | Rejected: the owner asked for a PowerShell-style prompt and to name the shell; ADR-0016 §4's cwd-in-prompt deferral is reversed now. |
| Reconstruct `pwd` by walking the FAT32 `..` entries each time | Rejected: extra I/O and a reverse name lookup per display; `cd` is the only mutator of the working directory, so a maintained `g_cwd_path` string is simpler and deterministic, with agreement enforced by the boot check. |
| POSIX `$VAR` without the `$`-prefixed assignment statement, or `%VAR%` | Rejected: the target is PowerShell-style `$name` syntax. |
| A full object pipeline (`$_.`, cmdlets) in this batch | Rejected: too large for one slice; variables, the prompt and `pwd`/`exit` land first. |

## 5. Review triggers

- Revisit when a home directory or a multi-process/job model arrives (the `exit`-halts and `cd`-no-argument semantics may change, and a mutable/inherited environment would then be worth adding), or when the variable table (16 × 63-byte values) proves too small.
