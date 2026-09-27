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

> Fork addition: `bin/omarchy-iso-make` accepts `OMARCHY_ISO_OUT_DIR`, `OMARCHY_ISO_CACHE_DIR` and `OMARCHY_ISO_WORK_DIR` to redirect the heavy directories (defaults unchanged, see [testing.md](testing.md#build-directory-redirection)).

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
                         live desktop session ──▶ omarchy-live-install ─┘ (runs installer in a terminal)
```

## Provisioning options

How the live root gets a working `live` user + desktop. The Phase 1 spike picks one; the others remain documented alternatives.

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

System + packages + service enablement pre-baked (A); user-level provisioning on first boot (B). Likely the pragmatic winner if A's user setup proves brittle.

## Files we will modify (rebase map)

Keep this table current — it is the diff contract with upstream.

| Upstream file / dir | Our change | Nature |
| --- | --- | --- |
| `builder/build-iso.sh` | Add live variant: install desktop packages into `airootfs`; invoke provisioning; `--persistence` handling | Surgical additions behind flags |
| `bin/omarchy-iso-make` | New flags (`--live`, `--persistence=…`) passed through to the builder | Additive |
| `configs/profiledef.sh` | Live ISO name/label/publisher on live builds; `file_permissions` for new scripts | Conditional |
| `configs/airootfs/root/.automated_script.sh` | Become a mode dispatcher; installer branch = upstream code verbatim | Wrap, don't rewrite |
| `configs/grub/grub.cfg`, `configs/grub/loopback.cfg` | Live desktop entries + persistence entries | Additive |
| `configs/syslinux/*.cfg`, `configs/efiboot/loader/entries/*` | Same for BIOS/UEFI paths | Additive |
| `configs/airootfs/…` (new) | `omarchy-live-*` scripts, SDDM autologin, persistence units | New files |
| `builder/` (new) | Live package list, live provisioning scripts | New files |
| `test/` | `test/live.d/` live-boot checks; unit tests for new logic | New files |

## Constraints and gotchas

- **file_permissions**: any new executable in `airootfs` needs an entry in `profiledef.sh` (see above).
- **Kernel**: live currently boots `linux-t2`. The live default kernel is an open question (stock `linux` may be better for general hardware; keep T2 as an option).
- **Offline mirror placement**: it lives at `/var/cache/omarchy/mirror/offline` inside the squashfs, uncompressed; don't break that action when adding packages.
- **Squashfs + overlay**: the live root is read-only with a writable overlay (tmpfs by default). Anything that must persist across *boots* must go through the persistence design; anything that expects writes at build time must happen before squashfs creation.
- **Secure Boot**: unsigned media, same as upstream (Secure Boot/TPM off for install; live inherits this).
- **ISO label / search uuid**: keep `archisosearchuuid=%ARCHISO_UUID%` semantics intact when adding boot entries.
- **Upstream rebases**: after each rebase, rebuild a **stock** ISO and smoke-boot it before touching live specifics.
