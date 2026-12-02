# Omarchy Live

An **unofficial, community-built live edition** of [Omarchy](https://omarchy.org) — boot a full Omarchy desktop (Hyprland + omarchy-shell) from a USB stick, try it on your hardware, install it when you're ready, and optionally keep your changes across reboots.

> [!WARNING]
> **Not affiliated with or endorsed by Omarchy, the Omacom Foundation, or 37signals.** "Omarchy" is a registered trademark of the Omacom Foundation (US Reg. No. 8250209). This project is an **unofficial community project**; see [docs/branding-legal.md](docs/branding-legal.md).

## Why this exists

Upstream ships an **installer ISO only**. It boots straight into the Omarchy installer, which wipes or partitions a real disk — there is no "try before you install" desktop mode. The community has asked repeatedly:

- [Discussion #4442 — \[Feature Request\] Omarchy Live ISO](https://github.com/omacom/omarchy/discussions/4442) (49 👍)
- [Issue #2408 — \[Feature Request\] Omarchy Live ISO](https://github.com/omacom/omarchy/issues/2408) (converted to the discussion above)

The position from the project is effectively "commit to installing it or don't", and upstream directs Linux users to the installer ISO ("On Linux, the ISO is the way in"). Mac and Windows users get [`try-omarchy`](https://github.com/omacom/try-omarchy) VMs; Linux users get nothing comparable. That's the gap this project fills.

A live ISO adds:

- **Try before you commit** — check hardware compatibility, Wi-Fi, GPU, trackpad, and the super-key-heavy workflow without touching a disk.
- **Ephemeral travel OS** — carry your environment on a stick; nothing is left behind on the host.
- **VM-safe exploration** — no partitioning, no dual-boot gymnastics, no bootloader risk.
- **Demos, demos stations, rescue-ish use** — boot a beautiful, working desktop on almost anything.

## What you get

One ISO, several boot paths:

| Boot menu entry | What it does | Kernel param |
| --- | --- | --- |
| **Omarchy Live — Desktop** (default) | Boots the full Omarchy desktop, ephemeral (RAM overlay) | `omarchy.mode=desktop` |
| **Omarchy Live — Desktop (persistent)** | Same, but changes survive reboots (on persistence-enabled builds) | `omarchy.mode=desktop omarchy.persist=auto` |
| **Omarchy Installer** | The stock, unmodified upstream install flow | `omarchy.mode=installer` |
| **Install Omarchy from the live desktop** | Launcher inside the running session that starts the installer | (in-session launcher) |

Persistence is a **build-time choice** (ephemeral / partition / Ventoy), so you can produce the ISO that fits your use case. See [docs/persistence.md](docs/persistence.md).

On first login the live desktop opens a **welcome card** — a short note that the session is temporary, with **Install Omarchy**, **Keep exploring** and **Show keyboard shortcuts** actions — so it's obvious you can either try the desktop or install it.

## Status

Building and working: Phases 0–2 are validated in QEMU, and Phase 3 partition persistence is validated in QEMU. No public release yet — build from source (below) until one is published.

| Phase | Description | Status |
| --- | --- | --- |
| 0 | Baseline: fork upstream, build the stock ISO locally, verify in QEMU | ✅ 2026-09-27 |
| 1 | Spike: boot the Omarchy desktop from the live root | ✅ 2026-09-27 |
| 2 | Boot modes: desktop / installer / install-from-live menu | ✅ 2026-09-27 |
| 3 | Persistence: ephemeral / partition / Ventoy | 🚧 partition ✅ in QEMU 2026-09-27; Ventoy pending |
| 4 | CI: GitHub Actions build workflow + release tooling | 🚧 workflow added; first CI run pending |
| 5 | Hardening: hardware matrix, docs, branding | ⏳ planned |
| 6 | Stretch: aarch64, encrypted persistence, more | ⏳ future |

Full details in **[PLAN.md](PLAN.md)**.

## Documentation

| Doc | Contents |
| --- | --- |
| [PLAN.md](PLAN.md) | Master plan: phases, decisions, risks, open questions |
| [TODO.md](TODO.md) | Live working checklist: done, in flight, next |
| [docs/architecture.md](docs/architecture.md) | How the upstream ISO is built/booted and where the live mode hooks in |
| [docs/boot-modes.md](docs/boot-modes.md) | Desktop / installer / install-from-live design |
| [docs/persistence.md](docs/persistence.md) | Ephemeral, partition, and Ventoy persistence design |
| [docs/testing.md](docs/testing.md) | Unit, QEMU, acceptance, and hardware test workflow |
| [docs/upstream-research.md](docs/upstream-research.md) | Research notes, upstream facts, precedents, references |
| [docs/branding-legal.md](docs/branding-legal.md) | Trademark, licensing, and naming rules for this project |
| [AGENTS.md](AGENTS.md) | Working rules for AI agents (and humans) in this repo |

## Building

```bash
# Clone the fork
git clone --recurse-submodules <this-repo> && cd omarchy-live

# Ephemeral live ISO (desktop default + installer entry)
./bin/omarchy-iso-make --live

# Live ISO whose boot menu also offers a persistent Desktop entry
./bin/omarchy-iso-make --live --persistence=partition

# Stock upstream installer ISO (regression baseline, no live changes)
./bin/omarchy-iso-make
```

The same variants build in CI via [`.github/workflows/build-iso.yml`](.github/workflows/build-iso.yml) (manual dispatch).

Requirements:

- Linux x86_64 host with **Docker** (the build runs a privileged Arch container)
- **Disk**: ~25–30 GB working space for a stock build, **40 GB recommended for the live variant** — the build downloads Omarchy's full offline package mirror and keeps uncompressed working copies, several times the ~6 GB final ISO. The heavy directories can be redirected off the build filesystem with `OMARCHY_ISO_CACHE_DIR` / `OMARCHY_ISO_WORK_DIR` / `OMARCHY_ISO_OUT_DIR` (set them in a git-ignored `.env`, copied from `.env.example`) — see [docs/testing.md](docs/testing.md#build-directory-redirection).
- **QEMU 8+** for local testing (optional but strongly recommended)
- An ~8 GB USB stick to write the resulting ISO (size estimate — the live variant carries the full desktop)

## Flash and boot

1. **Get an ISO** — build one (above) or download a release artifact. Verify it against `SHA256SUMS`.
2. **Write it to a USB stick (≥ 8 GB). This erases the stick.** Use the whole device, not a partition:
   ```bash
   sudo dd if=omarchy-live-*.iso of=/dev/sdX bs=4M status=progress oflag=sync
   ```
   (`balenaEtcher` and `caligula` work too.)
3. **Boot it.** **Secure Boot must be off** (the media is unsigned, same as upstream). GRUB defaults to **Omarchy Live — Desktop** after 15 s; choose **Omarchy Installer** to go straight to the installer, or boot the desktop and run `sudo omarchy-live-install` later.

### Persistence setup (partition builds only)

1. Flash the ISO as above.
2. Add an `OMARCHY-PERSIST` partition in the free space after the image:
   ```bash
   sudo bin/omarchy-live-usb-persist /dev/sdX
   ```
   *(Implemented and unit-checked; not yet validated on real hardware.)*
3. Boot **Omarchy Live — Desktop (persistent)**. Changes now survive reboots; the plain Desktop entry stays ephemeral.

Reset by deleting `persistent_<isolabel>/` from that partition. **The overlay is unencrypted** — shell history, SSH keys and tokens are stored in plaintext. See [docs/persistence.md](docs/persistence.md).

## Repository layout

A fork of [`omacom/omarchy-iso`](https://github.com/omacom/omarchy-iso): upstream's layout (`bin/`, `builder/`, `configs/`, `test/`) plus our live additions in clearly separated directories.

```
.
├── README.md / AGENTS.md / PLAN.md / TODO.md
├── bin/                     upstream tools + omarchy-live-boot, omarchy-live-usb-persist
├── builder/build-iso.sh     upstream builder (+ live package overlay, persistence injection)
├── configs/                 upstream archiso profile (stock boot configs stay untouched)
├── configs-live/            live-only boot menu, provisioning, launcher, SDDM session unit
├── configs-live-persist/    initramfs persistence hook + persistent boot entries
├── test/                    upstream tests (unit, integration)
└── docs/                    project docs
```

## Credits

- [Omarchy](https://omarchy.org) by DHH and contributors — the distro and its installer/runtime packages.
- [`omacom/omarchy-iso`](https://github.com/omacom/omarchy-iso) — the official ISO build system this project forks.
- [Arch `archiso`](https://gitlab.archlinux.org/archlinux/archiso) — the live-image tooling everything rests on.
- Prior art and inspiration: [ArchBang's Omarchy live experiment](https://archbang.org/2026/08/22/omarchy-running-as-a-live-iso/), [`28allday/omarchy-deck-iso`](https://github.com/28allday/omarchy-deck-iso), [`tahayvr/omarchyiso`](https://github.com/tahayvr/omarchyiso), [`stevepresley/omarchy-advanced-iso`](https://github.com/stevepresley/omarchy-advanced-iso).

## Trademark

Omarchy is a registered trademark of the Omacom Foundation (US Reg. No. 8250209, registered 2026-05-12, assigned from 37signals LLC on 2026-10-28). "Omarchy" is used here for identification purposes only and does not imply endorsement by or affiliation with the Omacom Foundation, 37signals LLC, or David Heinemeier Hansson. Omarchy Live is an unofficial, community-built live edition of Omarchy; the official project is <https://omarchy.org>.

## License

Upstream Omarchy and its ISO builder are MIT-licensed; this fork will carry the same MIT license with upstream attribution. Docs in this repository are MIT as well. See [docs/branding-legal.md](docs/branding-legal.md).
