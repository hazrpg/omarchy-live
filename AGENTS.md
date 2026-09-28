# AGENTS.md

Working rules for AI agents (and humans) contributing to **Omarchy Live** — an unofficial live CD/USB edition of Omarchy, built by forking [`omacom/omarchy-iso`](https://github.com/omacom/omarchy-iso) (which itself builds on Arch's `archiso`).

Read this file before making changes. It exists so parallel agents don't fight each other, regress upstream behaviour, or step on trademarks.

## Current repository status

This repo is a **fork of `omacom/omarchy-iso`** (branch `quattro`): `main` contains upstream history plus our project commits (`README.md`, `AGENTS.md`, `PLAN.md`, `docs/`, the build-dir redirect patch in `bin/omarchy-iso-make`, and a temporary `apple-bcm-firmware` rename mapping in `builder/build-iso.sh` — drop that at rebase once upstream PR #196 merges).

Phase 0 baseline is **verified** (2026-09-27): the stock ISO builds (6.21 GB, 8m25s with external build dirs) and boots in QEMU to the greeter and configurator; the unit suite runs green via the documented Arch-container runner (`docs/testing.md`).

Phase 1 (live desktop) is **proven as of 2026-09-27**: the live ISO boots in QEMU to the Omarchy desktop (SDDM autologin → Hyprland; Super+Return terminal; Super+Space Omarchy Menu). Evidence in `docs/images/phase1/`; close-out decisions recorded in `TODO.md` Step 4.

Phase 2 (boot modes & menu) is **validated in QEMU (2026-09-27)**: the live-only boot menu boots either to the Omarchy desktop or to the stock installer, and `omarchy-live-install` starts the installer from the running session. Stock boot configs stay byte-identical to upstream. SDDM is started by a desktop-only unit (`omarchy-live-session.service`) so installer mode keeps `getty@tty1`. The `omarchy-iso-test` installer regression now **passes on the live ISO** (run in an Arch container with `--boot-entry 2`; full wizard + acceptance suite) — see `docs/testing.md`. The install-target guard is confirmed present upstream (`disk_form`/`get_root_disk` excludes the boot disk), and install-from-live's post-install **Keep exploring / Reboot now** choice is **validated in QEMU** (`test/live.d/install_from_live_reboot.py`). See `TODO.md`.

Phase 3 partition persistence is **validated in QEMU (2026-09-27)**: `--persistence=partition` builds add a persistent GRUB/syslinux entry, and the `omarchy-persist` initramfs hook resolves `LABEL=OMARCHY-PERSIST` so archiso's overlay lands on that ext4 device — a marker file survives reboot, while the plain entry stays RAM-backed (tmpfs) and never sees it. Evidence in `docs/images/phase3/`; mechanism in `docs/persistence.md`. Ventoy mode is still design-only.

- Release channel: builds use `OMARCHY_MIRROR=stable` = the published Omarchy release (4.0.4 as of 2026-09-27); builder code tracks `upstream/quattro` tip. Rationale in `docs/upstream-research.md` → "Release vs nightly".
- Build artifacts: the heavy directories (`cache/`, `work/`, `out/`) can be redirected off the Docker filesystem by copying `.env.example` to `.env` (git-ignored) and setting `OMARCHY_ISO_{CACHE,WORK,OUT}_DIR`; `bin/omarchy-iso-make`, `bin/omarchy-live-boot`, `start.sh` and the live tests load `.env` automatically. On this dev host they live on an external SSD. Logs for the current run: `/tmp/opencode/omarchy-build-*.log`.
- Planning documents: `PLAN.md`, `TODO.md`, `docs/*.md` — keep them truthful and up to date as work lands. `TODO.md` is the working checklist; tick items only when validated.
- Upstream sync workflow: see below.

## Non-negotiable rules

1. **Unofficial, always.** Never present this project, its ISOs, or its metadata as official Omarchy. No upstream logos, wordmarks, or "Omarchy" plain-name branding in ISO metadata; use "Omarchy Live (unofficial community project)" or similar. See [docs/branding-legal.md](docs/branding-legal.md).
2. **Never regress the stock installer path.** The upstream installer flow (`omarchy.mode=installer`, `.automated_script.sh` → configurator → dashboard → orchestrator) must keep working exactly as upstream does. Live mode is *additive*. Any change to shared files must be proven not to alter the installer path (see Definition of Done).
3. **Keep the upstream diff small and rebasable.** Prefer new files in clearly named directories (e.g. `live/`, `configs-live/` or upstream-compatible `configs/` additions) and surgical edits to upstream files. Every upstream file we touch must be listed in `docs/architecture.md` ("files we modify") so rebases are mechanical.
4. **No secrets, ever.** Never commit `user_configuration.json`, `user_credentials.json`, cidata content, LUKS passphrases, SSH keys, or Tailscale auth keys — upstream autoinstall configs contain plaintext secrets. If a test needs them, generate into `test-runs/` or `/tmp` and keep them git-ignored.
5. **Don't claim what hasn't been tested.** Docs and commit messages must distinguish *planned*, *implemented*, and *validated in QEMU / on hardware*. Update the Status tables in `README.md` and `PLAN.md` when something actually works.
6. **MIT obligations.** Keep upstream `LICENSE` and attribution; state modifications in file headers where meaningful.

## Where changes go (planned map)

| Area | Location | Notes |
| --- | --- | --- |
| Live provisioning (user creation, config seeding) | new: `live/provisioning/` (name TBC in Phase 1) | Runs either at build-time in the mkarchiso container or at first live boot — decision in Phase 1 spike |
| Live-only airootfs files (SDDM autologin, boot dispatcher) | `configs/airootfs/...` additions | New executables **must** be added to `file_permissions` in `configs/profiledef.sh` or they land mode 644 and won't run |
| Boot mode plumbing | `configs/grub/`, `configs/syslinux/`, `configs/efiboot/` | Add entries for all firmware paths; keep `%INSTALL_DIR%` / `%ARCHISO_UUID%` placeholders |
| Build orchestration | `bin/omarchy-iso-make`, `builder/build-iso.sh` | Live flags (`--live`, `--persistence=…`); build-dir redirect env vars already added (`OMARCHY_ISO_{CACHE,WORK,OUT}_DIR`); default behaviour stays upstream-stock so sync tests are trivial |
| Live-specific package selection | `builder/` package lists | Desktop packages go into the **live root**, not only the offline mirror |
| Persistence | new initramfs hook / systemd unit | See `docs/persistence.md`; validate before claiming support |
| Tests | `test/unit/`, `test/integration.d/`, new `test/live.d/` | Reuse the existing QMP screendump + OCR harness |

## Build & test commands

Upstream commands (available after Phase 0; verify against the fork's script headers — they are the source of truth):

```bash
./bin/omarchy-iso-make                 # stock upstream build (regression baseline)
./bin/omarchy-iso-boot release/*.iso   # boot an ISO in QEMU
./test/all                             # fast VM-free unit tests
./bin/omarchy-iso-test release/*.iso   # full install acceptance test (headless VM, OCR-driven)
./test/integration release/*.iso       # integration scenarios
```

Live-build additions (this fork):

```bash
./bin/omarchy-iso-make --live                     # live desktop ISO (Phase 1 proven)
./bin/omarchy-live-boot <iso> <tag> [qcode+chord] # headless QEMU boot + screendumps
./bin/omarchy-iso-make --live --persistence=partition   # planned (Phase 3)
```

Environment notes:

- The build needs **Docker** (privileged container) and disk: ~25–30 GB for a stock build, 40 GB recommended once the live variant lands.
- Heavy build dirs can be redirected off the Docker filesystem: `OMARCHY_ISO_CACHE_DIR`, `OMARCHY_ISO_WORK_DIR`, `OMARCHY_ISO_OUT_DIR` (patched into `bin/omarchy-iso-make`; defaults preserve upstream behaviour). Set them in a git-ignored `.env` copied from `.env.example` — the scripts load it automatically. This dev host uses an external SSD — see [docs/testing.md](docs/testing.md#build-directory-redirection).
- The external filesystem must stay mounted for the whole build; work-dir leftovers are root-owned by design and cleaned in-container at the next build.
- Don't run privileged Docker builds concurrently with other disk-hungry work; builds are I/O heavy.
- On hosts without a pacman package cache (e.g. Ubuntu), pass `--keep-pkg-cache` so the script skips its interactive `sudo rm -rf /var/cache/pacman/pkg/*`.
- Record any new host dependency in `docs/testing.md`.

## Conventions

- **Bash**: `#!/bin/bash` or `#!/usr/bin/env bash`, `set -euo pipefail`, shellcheck-clean where the file already opts in.
- **Python** (orchestrator): match the existing stdlib-only style in `configs/airootfs/usr/share/omarchy-iso/orchestrator/`.
- **Naming**: new commands use the `omarchy-live-*` prefix; kernel params use the `omarchy.` namespace (`omarchy.mode=`, `omarchy.persist=`).
- **Comments** explain *why*, not *what*; upstream code is heavily commented for maintainers — match that bar for non-obvious decisions.
- **Commits**: small, focused, one concern each. Prefix with the area touched (`live:`, `persistence:`, `ci:`, `docs:`).
- **Docs**: any behaviour change updates the relevant doc in the same commit. `PLAN.md` status columns change only on real progress.

## Upstream sync workflow

1. Add upstream: `git remote add upstream https://github.com/omacom/omarchy-iso.git`
2. Track branch `quattro` (upstream's active branch).
3. Keep our work on the `live/quattro` branch and rebase onto `upstream/quattro` regularly; resolve conflicts per the "files we modify" map. (`main` mirrors `upstream/quattro` and carries no project commits.)
4. After every rebase: build a **stock** ISO (`./bin/omarchy-iso-make`) and smoke-boot it. That is the cheapest insurance against silent divergence.

## Definition of done

A change is done when:

- [ ] `./test/all` passes.
- [ ] For boot-chain changes: a stock-installer ISO still boots and installs in QEMU, and a live ISO still boots to the desktop (as applicable).
- [ ] For new executables under `airootfs/`: `file_permissions` entries added.
- [ ] Docs updated (`PLAN.md` status, relevant `docs/` file).
- [ ] No secrets or generated artifacts added to git (`release/`, `work/`, `test-runs/`, `*.iso` are ignored).
- [ ] Commit message says what was validated and how.

## Useful context

- Upstream ISO builder: <https://github.com/omacom/omarchy-iso> (see `builder/build-iso.sh`, `configs/profiledef.sh`, `bin/omarchy-iso-make`).
- Upstream runtime/installer: <https://github.com/omacom/omarchy> (`install/`, branch `quattro`).
- ArchISO profile docs: <https://wiki.archlinux.org/title/Archiso> and `/usr/share/doc/archiso/README.profile.rst`.
- Why a live ISO, community demand: <https://github.com/omacom/omarchy/discussions/4442>.
- Research notes and precedents: [docs/upstream-research.md](docs/upstream-research.md).
