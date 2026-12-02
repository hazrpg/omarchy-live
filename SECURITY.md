# Security policy

## Supported versions

Omarchy Live has no public release yet. Security fixes land on `main`; older builds and local forks are not supported.

## Reporting a vulnerability

Do not open a public issue. Use GitHub's private vulnerability reporting (Security, then Advisories, then Report a vulnerability) or email <haz@hazrpg.co.uk>.

Please include:

- the affected commit or ISO build, and how it was produced;
- steps to reproduce, or a proof of concept;
- the impact you believe it has;
- any suggested fix or mitigation.

You will get an acknowledgement, and credit in the fix notes unless you ask to stay anonymous.

## Scope

In scope: the build scripts, live provisioning, persistence hook, boot configurations, and live session units in this repository.

Out of scope: vulnerabilities in upstream Omarchy, Arch packages, the Linux kernel, or third-party applications shipped in the ISO. Report those to their own projects. If a live-mode integration makes an upstream issue worse, say so and we will treat it as in scope.

## Known design choices

The live session runs passwordless sudo for the ephemeral `live` user. That is deliberate, scoped to a session that is discarded on reboot, and documented in [docs/boot-modes.md](docs/boot-modes.md). The partition-persistence overlay is unencrypted; see [docs/persistence.md](docs/persistence.md). Neither is treated as a vulnerability on its own, but bypasses or unexpected persistence are.
