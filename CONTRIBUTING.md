# Contributing

Omarchy Live is an unofficial, community-built live edition of Omarchy. Read [AGENTS.md](AGENTS.md) first: it has the working rules, the upstream-sync workflow, and the non-negotiables (unofficial labelling, no secrets, never regress the stock installer).

## Before you start

- Open an issue or discussion before a large change, so nobody duplicates work.
- Keep the upstream diff small and rebasable. Put new behaviour in new files under `configs-live/` or `configs-live-persist/` where possible, and keep edits to upstream files surgical.
- Read [docs/branding-legal.md](docs/branding-legal.md) before changing any user-facing name, ISO metadata, or release copy.
- Never commit `user_configuration.json`, `user_credentials.json`, cidata content, LUKS passphrases, SSH keys, or Tailscale auth keys. Test fixtures belong in `test-runs/` or `/tmp`, both git-ignored.

## Build and test

```bash
./test/all                              # VM-free unit suite
./bin/omarchy-iso-make --live           # live ISO
./bin/omarchy-iso-make                  # stock installer ISO (regression baseline)
./bin/omarchy-live-boot <iso> <tag>     # headless QEMU boot with screendumps
./bin/omarchy-iso-test <iso>            # full installer acceptance test
```

The build needs Docker and roughly 40 GB of working space. See [docs/testing.md](docs/testing.md) for host setup, the Arch-container runner, and build-directory redirection.

## Pull requests

- One concern per commit, with a prefix such as `live:`, `persistence:`, `ci:`, or `docs:`.
- Say what you validated and how: unit tests, QEMU, or real hardware. Do not describe something as working when it is only coded.
- Update the relevant docs in the same change. `PLAN.md` status changes only on real progress.
- For boot-chain changes, prove both paths: the stock installer still boots and installs, and the live ISO still reaches the desktop.
- For new executables under `airootfs/`, add the matching `file_permissions` entry in `configs/profiledef.sh`.

## Licensing

By contributing, you agree that your work is licensed under the MIT licence in [LICENSE](LICENSE), with upstream attribution preserved.
