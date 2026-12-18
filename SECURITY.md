# Security Policy

## Supported versions

The project is pre-release; only the latest commit on the default branch receives fixes.

## Reporting a vulnerability

Do not open a public issue for a suspected vulnerability. Report it privately to the project owner and include:

- the affected version or commit,
- a minimal reproduction (input, command line, observed result),
- the impact you believe is possible.

You will receive an acknowledgement and a decision on the next step. Please allow time for a fix before public disclosure.

## Scope

Atalanta is an x86 operating-system kernel with no filesystem and no network. It runs only what the boot image contains and processes no external input. The threat model, resource limits and known gaps are documented in [`docs/security-privacy.md`](docs/security-privacy.md).

## Security-relevant defects

Defects confirmed to be reproducible are recorded in [`.ai/bug-log.md`](.ai/bug-log.md) without embargoed details. Do not include exploit details in public commits before a fix is available.
