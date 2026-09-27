# Omarchy Live

An **unofficial, community-built live edition** of [Omarchy](https://omarchy.org) — boot a full Omarchy desktop (Hyprland + omarchy-shell) from a USB stick, try it on your hardware, install it when you're ready, and optionally keep your changes across reboots.

> [!WARNING]
> **Not affiliated with or endorsed by Omarchy or Omacom.** "Omarchy" is a pending trademark of the Omarchy project. This project must always identify itself as an **unofficial community project** — see [docs/branding-legal.md](docs/branding-legal.md).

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

## What you'll get (planned)

One ISO, several boot paths (final naming is part of Phase 2):

| Boot menu entry | What it does | Kernel param |
| --- | --- | --- |
| **Omarchy Live — Desktop** (default) | Boots the full Omarchy desktop, ephemeral (RAM overlay) | `omarchy.mode=desktop` |
| **Omarchy Live — Desktop (persistent)** | Same, but changes survive reboots (on persistence-enabled builds) | `omarchy.mode=desktop omarchy.persist=auto` |
| **Omarchy Installer** | The stock, unmodified upstream install flow | `omarchy.mode=installer` |
| **Install Omarchy from the live desktop** | Launcher inside the running session that starts the installer | (in-session launcher) |

Persistence is a **build-time choice** (ephemeral / partition / Ventoy), so you can produce the ISO that fits your use case. See [docs/persistence.md](docs/persistence.md).

## Status

Building and working: Phases 0–2 are validated in QEMU, and Phase 3 partition persistence is validated in QEMU. No public release yet.

| Phase | Description | Status |
| --- | --- | --- |
| 0 | Baseline: fork upstream, build the stock ISO locally, verify in QEMU | ✅ 2026-09-27 |
| 1 | Spike: boot the Omarchy desktop from the live root | ✅ 2026-09-27 |
| 2 | Boot modes: desktop / installer / install-from-live menu | ✅ core 2026-09-27 (guard + installer regression pending) |
| 3 | Persistence: ephemeral / partition / Ventoy | 🚧 partition ✅ in QEMU 2026-09-27; Ventoy pending |
| 4 | CI: GitHub Actions build workflow + release tooling | ⏳ planned |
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

## Building (planned interface)

> The flags below are the proposed interface; they will be finalised in Phase 2 and are not implemented yet.

```bash
# One-time: clone the fork (this repo will become a fork of omacom/omarchy-iso)
git clone <this-repo> && cd omarchy-live

# Build a live ISO (ephemeral, desktop + installer modes)
./bin/omarchy-iso-make --live

# Build a live ISO with partition persistence support
./bin/omarchy-iso-make --live --persistence=partition
```

Requirements:

- Linux x86_64 host with **Docker** (the build runs a privileged Arch container)
- **Disk**: ~25–30 GB working space for a stock build, **40 GB recommended for the live variant** — the build downloads Omarchy's full offline package mirror and keeps uncompressed working copies, several times the ~6 GB final ISO. The heavy directories can be redirected off the build filesystem with `OMARCHY_ISO_CACHE_DIR` / `OMARCHY_ISO_WORK_DIR` / `OMARCHY_ISO_OUT_DIR` — see [docs/testing.md](docs/testing.md#build-directory-redirection).
- **QEMU 8+** for local testing (optional but strongly recommended)
- An ~8 GB USB stick to write the resulting ISO (size estimate — the live variant carries the full desktop)

## Repository layout

Current (docs phase):

```
.
├── README.md               ← you are here
├── AGENTS.md               ← agent/human working rules
├── PLAN.md                 ← master plan
└── docs/
    ├── architecture.md
    ├── boot-modes.md
    ├── branding-legal.md
    ├── persistence.md
    ├── testing.md
    └── upstream-research.md
```

Later (after Phase 0), this repo becomes a fork of [`omacom/omarchy-iso`](https://github.com/omacom/omarchy-iso), keeping upstream's layout (`bin/`, `builder/`, `configs/`, `test/`) with our live additions in clearly separated directories so upstream merges stay cheap.

## Credits

- [Omarchy](https://omarchy.org) by DHH and contributors — the distro and its installer/runtime packages.
- [`omacom/omarchy-iso`](https://github.com/omacom/omarchy-iso) — the official ISO build system this project forks.
- [Arch `archiso`](https://gitlab.archlinux.org/archlinux/archiso) — the live-image tooling everything rests on.
- Prior art and inspiration: [ArchBang's Omarchy live experiment](https://archbang.org/2026/08/22/omarchy-running-as-a-live-iso/), [`28allday/omarchy-deck-iso`](https://github.com/28allday/omarchy-deck-iso), [`tahayvr/omarchyiso`](https://github.com/tahayvr/omarchyiso), [`stevepresley/omarchy-advanced-iso`](https://github.com/stevepresley/omarchy-advanced-iso).

## License

Upstream Omarchy and its ISO builder are MIT-licensed; this fork will carry the same MIT license with upstream attribution. Docs in this repository are MIT as well. See [docs/branding-legal.md](docs/branding-legal.md).
