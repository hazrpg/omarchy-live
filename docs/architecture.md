# Architecture

How the official Omarchy ISO is built and booted, and exactly where the live mode plugs in. This is the reference for keeping our fork small and rebasable.

## Repositories and moving parts

| Piece | Where | Role |
| --- | --- | --- |
| Omarchy runtime | [`omacom/omarchy`](https://github.com/omacom/omarchy) (branch `quattro`) | Ships the distro as Arch packages (`omarchy`, `omarchy-settings`, `omarchy-nvim`) and the install/setup scripts under `install/` |
| ISO builder | [`omacom/omarchy-iso`](https://github.com/omacom/omarchy-iso) (branch `quattro`) | Builds the installer ISO; **this is what we fork** |
| `archiso` | git submodule inside omarchy-iso | Arch's live-image tooling (`mkarchiso`, releng profile) |
| Arch packages | Arch repos + Omarchy's own mirror (`stable`/`edge` channels) | Everything installed at build time and bundled offline |

The runtime package exposes `/usr/share/omarchy` inside the live root, containing the install scripts (`install/omarchy-base.packages`, `install/omarchy-other.packages`, `install/provisioning/setup-form.sh`, user setup under `install/user/`, login/display-manager setup under `install/login/`, etc.).

## Build pipeline (upstream)

```
host:  ./bin/omarchy-iso-make [--local-source …] [--edge|--dev|--rc]
          │  checks out archiso submodule, mounts dirs, runs privileged Docker
          ▼
container: archlinux:latest
          builder/build-iso.sh
          ├── pacman -Syu archiso grub … + omarchy-keyring (signed repo)
          ├── cp -r /archiso/configs/releng/*  → build tree
          ├── overlay /configs/*               (profiledef, grub/syslinux, mkinitcpio, airootfs)
          ├── embed runtime files (packages lists, setup form, build info)
          ├── download full offline package mirror  → airootfs/var/cache/omarchy/mirror/offline
          │     (pacman -Syw of releng + archinstall + omarchy base/other + runtime packages)
          ├── append live-environment packages (linux-t2 git gum jq … lvm2 cryptsetup parted)
          ├── remove stock `linux` + broadcom-wl (live boots linux-t2 only; T2 Mac support)
          └── mkarchiso -v -w …  -o /out/
          ▼
host:  release/omarchy-YYYY.MM.DD-x86_64-<ref>.iso (+ sidecars when released)
```

Notable build facts (from `builder/build-iso.sh`, `configs/profiledef.sh`):

> Fork addition: `bin/omarchy-iso-make` accepts `OMARCHY_ISO_OUT_DIR`, `OMARCHY_ISO_CACHE_DIR` and `OMARCHY_ISO_WORK_DIR` to redirect the heavy directories (defaults unchanged), set per machine in a git-ignored `.env` copied from `.env.example` and loaded automatically (see [testing.md](testing.md#build-directory-redirection)).

- **Live root packages** are distinct from the **offline mirror**: only a small set is installed *into* the live root; the mirror carries everything the installed system may need.
- `profiledef.sh`: `iso_name=omarchy`, `airootfs_image_type=squashfs` with **zstd level 19**, and the offline mirror stored **uncompressed inside the squashfs** (`-action uncompressed@subpathname(...)`) to speed up install-time decompression.
- Bootmodes: `bios.syslinux` + `uefi.grub`.
- The live kernel is **`linux-t2`** (Apple T2 Macs); stock `linux` and `broadcom-wl` are deliberately removed from the live packages.
- New executable files placed under `airootfs/` **must** be listed in `file_permissions` in `profiledef.sh`, or they ship mode 644 and won't execute. This is the #1 silent mistake for newcomers.
- `configs/airootfs/etc/pacman.d/hooks/` may contain build-time-only hooks (releng strips hooks marked "remove from airootfs").

## Boot chain (upstream)

```
firmware → syslinux (BIOS) / GRUB (UEFI)
   kernel: linux-t2  + archiso initramfs
   cmdline: archisobasedir=arch archisosearchuuid=… quiet splash …
      │
      ▼
archiso initramfs: locate medium → mount squashfs airootfs → overlayfs (tmpfs upper)
      │
      ▼
systemd in the live root
      │
      ▼
tty1 autologin as root → /root/.automated_script.sh
      │  (sets Tokyo Night palette, mirrors output to /var/log/omarchy-install.log)
      ├── omarchy-cidata-load?  (autoinstall from a `cidata` drive)  ── or ──  ./configurator (wizard)
      │
      ▼
/usr/local/bin/omarchy-install-dashboard  →  /usr/local/bin/omarchy-iso-install
      │   (Python orchestrator: configs/airootfs/usr/share/omarchy-iso/orchestrator/)
      │   archinstall → pacstrap packages from the bundled mirror → chroot setup
      │   → create user → `omarchy-setup-user` for that user
      ▼
prompt to reboot → installed system boots to SDDM → Hyprland (session `hyprland-uwsm.desktop`)
```

All the mechanics above are upstream's. Our live mode changes **what the live root contains and what it starts**, plus adds an installer option alongside it.

## Live mode: the change in one paragraph

The live root gains the Omarchy desktop (packages + a provisioned live user + display manager autologin) and boots into a session instead of the wizard. The installer path remains available (menu entry and in-session launcher). Everything else — archiso structure, squashfs, offline mirror, bootloaders, installer orchestrator — stays upstream.

```
                         ┌──────────────────────────────────────────────┐
 boot menu ─ omarchy.mode=desktop (default) ──▶ live root systemd ──▶ SDDM autologin ──▶ Hyprland
                         │                                             │
                         └─ omarchy.mode=installer ──▶ upstream tty1 path (configurator → installer)
                                                                       │
                         live desktop session ──▶ omarchy-live-welcome   (first-login welcome card)
                                                └─▶ omarchy-live-install (runs installer in a terminal)
```

## Provisioning options

How the live root gets a working `live` user + desktop. The Phase 1 spike evaluated all three; **Option A (build-time pre-bake) is implemented** — see below. B and C remain documented alternatives if A proves brittle.

### Chosen: Option A — build-time pre-bake (validated 2026-09-27)

`configs-live/airootfs/usr/local/bin/omarchy-live-provision` runs inside the pacstrap airootfs during the ISO build, triggered by a pacman `PostTransaction` hook (`configs-live/airootfs/etc/pacman.d/hooks/zzz-live-provision.hook`, self-removing so no runtime hook remains). It:

1. removes Limine's mkinitcpio wrapper + hook (they shadow the standard ones and empty `/boot` on media with no ESP) and rebuilds the archiso initramfs;
2. creates the passwordless `live` user (wheel + NOPASSWD sudo), nothing to type at SDDM or `sudo`;
3. runs the upstream `install/config/*` group minus `snapper` (snapshots are meaningless on squashfs) + `install/login/sddm.sh`;
4. runs `omarchy-provision-user --first-install` as `live`, with the AI/dev tool download (`install/user/mise.sh`) stubbed out on `PATH` so the build stays offline-fast — every tool installs on demand in the live session.

The live desktop also carries a first-login **welcome card** (`omarchy-live-welcome`, opened via `configs-live/airootfs/etc/xdg/autostart/omarchy-live-welcome.desktop`): a compact, centred `foot` window styled like the installer greeter — the green `OMARCHY` wordmark with a small right-aligned `LIVE` subtitle, the DHH tagline, a dimmed "Omarchy Live by hazrpg" note — with the wordmark animated by `ttfx` (a random effect per boot, screensaver-style) and a menu offering **Install Omarchy** / **Keep exploring** / **Show keyboard shortcuts** / **Remove "Welcome Menu" from the Super menu**. A specific effect can be pinned without a rebuild via QEMU `fw_cfg` (set by `start.sh`) or `OMARCHY_LIVE_WELCOME_EFFECT`; pressing **e** cycles effects and repaints the whole card. It is marked shown with `omarchy-done` so it appears once per boot (once ever on a partition-persistence build, where the marker lands on the overlay). uwsm activates `xdg-desktop-autostart.target`, so plain XDG autostart is the launch mechanism — no user-unit enablement needed. Provisioning also writes a **Super-menu user extension** (`~/.config/omarchy/extensions/omarchy-menu.jsonc`) adding **Welcome Menu** under **Learn** so the card can be reopened: it runs `omarchy-live-welcome --launch --force`, and option **4** hides it via the `live-welcome-removed` marker. Because the card is itself an XDG-autostart systemd unit (whose teardown would kill a launched installer), the card detaches launches into their own transient user unit (`systemd-run --user --collect`) and ships a `KillMode=process` drop-in for its autostart unit.

The only boot-time unit is `omarchy-live-session.service`: it starts SDDM (via `systemctl start sddm.service`) in desktop mode and is conditioned out when `omarchy.mode=installer`. SDDM is deliberately **not** enabled as the global `display-manager.service`, because that alias pulls it into the graphical target and its `Conflicts=getty@tty1.service` would then kill the tty1 root autologin even when SDDM is conditioned out — starving installer mode of its tty (found and fixed in QEMU, 2026-09-27). No first-boot provisioning wait.

### Option A — Pre-bake at build time (candidate preferred)

During `build-iso.sh`, after packages are installed and while still in the build container, run an adapted provisioning pass against the **build tree** (`work/airootfs`), mirroring the upstream chroot install steps:

- create the `live` user (wheel, passwordless sudo for live sessions), home seeded from the runtime's user configs;
- apply system config the desktop needs (SDDM autologin, portal/session services, plymouth, keyring behaviour);
- skip boot-only steps: bootloader, LUKS, btrfs/snapshots, firmware/UKI, machine-id/specifics.

*Pros:* boots fast and deterministically; no first-boot wait; failures surface at build time. *Cons:* needs care where upstream scripts assume a booted system (`systemctl` not running in the chroot; may need `systemctl --root` or offline enablement); must track upstream installer changes.

### Option B — Provision at first live boot

Ship the desktop packages baked, and have a guarded systemd oneshot (`omarchy-live-provision`) run before SDDM on the first boot: create the user, apply configs, enable services.

*Pros:* faithful runtime behaviour (systemd is live); easier to iterate; can lean on upstream scripts closer to their intent. *Cons:* first boot is slower (tens of seconds); failures are user-visible at boot; idempotency/marker logic needed (per boot for ephemeral, per volume for persistent).

### Option C — Hybrid

System + packages + service enablement pre-baked (A); user-level provisioning on first boot (B). Kept in reserve: A's user provisioning proved robust, so the extra first-boot path was not needed.

## Files we will modify (rebase map)

Keep this table current — it is the diff contract with upstream.

| Upstream file / dir | Our change | Nature |
| --- | --- | --- |
| `builder/build-iso.sh` | Live variant: desktop packages into the live root, `/configs-live` overlay, always-on build provenance | Surgical additions behind `OMARCHY_ISO_LIVE` |
| `bin/omarchy-iso-make` | `--live` and `--persistence=none|partition|ventoy` flags; external build-dir redirect env vars + optional `.env` auto-load | Additive |
| `configs/profiledef.sh` | Live ISO name/label/publisher; conditional `file_permissions` entries for the live launcher and welcome card | Conditional |
| `configs/airootfs/root/.automated_script.sh` | Mode gate (`omarchy.mode`), live-desktop default, `OMARCHY_LIVE_INSTALL` override for the in-session launcher; installer body is upstream verbatim | Wrap, don't rewrite |
| `configs/airootfs/usr/local/bin/omarchy-install-dashboard` | `reboot_prompt`: a live-gated branch (only when `OMARCHY_LIVE_INSTALL=1`) offering "Keep exploring" / "Reboot now"; tty1 installer keeps the upstream prompt | Surgical, gated |
| `configs/{grub,syslinux,efiboot}/…` | **Unchanged** — stock boot menu is byte-identical to upstream | None |
| `configs-live/{grub,syslinux,efiboot}/…` (new) | Live-only boot-menu overrides (desktop default + installer entries, live menu title) | New files; overlay only on live builds |
| `configs-live/airootfs/…` (new) | Build-time provisioning, SDDM autologin + installer mode guard, `omarchy-live-install` launcher + `.desktop`, `omarchy-live-welcome` + XDG-autostart entry, live-mode marker | New files |
| `test/live.d/`, `bin/omarchy-live-boot`, `bin/omarchy-live-usb-persist` | Headless QEMU boot harness, persisted-stick helper, and the live QEMU tests (`install_from_live_reboot.py`, `persistence_matrix.py`, `lib_qemu.py`) | New files |
| `bin/omarchy-iso-test` | Host portability (skip `omarchy-pkg-add` when absent; `OMARCHY_TEST_OVMF_CODE`/`OMARCHY_TEST_OVMF_VARS`/`OMARCHY_TEST_VGA` overrides) and an off-by-default `--boot-entry N` to pick a boot-menu entry before the installer | Additive, inert unless used |

## Constraints and gotchas

- **file_permissions**: any new executable in `airootfs` needs an entry in `profiledef.sh` (see above).
- **Kernel**: live boots `linux-t2` (upstream's live kernel). Decision (Phase 1 close-out): keep it for now; stock `linux` as a general-hardware default vs. T2 is deferred to the Phase 5 hardware matrix (risk R4).
- **Offline mirror placement**: it lives at `/var/cache/omarchy/mirror/offline` inside the squashfs, uncompressed; don't break that action when adding packages.
- **Squashfs + overlay**: the live root is read-only with a writable overlay (tmpfs by default). Anything that must persist across *boots* must go through the persistence design; anything that expects writes at build time must happen before squashfs creation.
- **Secure Boot**: unsigned media, same as upstream (Secure Boot/TPM off for install; live inherits this).
- **ISO label / search uuid**: keep `archisosearchuuid=%ARCHISO_UUID%` semantics intact when adding boot entries.
- **Upstream rebases**: after each rebase, rebuild a **stock** ISO and smoke-boot it before touching live specifics.
