# Upstream research notes

Findings gathered 2026-09-26/27, ahead of the Phase 0/1 work. Sources are linked inline; claims are grouped by confidence.

## 1. The official position on a live ISO

- **Request:** [Discussion #4442 "\[Feature Request\] Omarchy Live ISO"](https://github.com/omacom/omarchy/discussions/4442) (converted from [Issue #2408](https://github.com/omacom/omarchy/issues/2408), Feb 2026). 49 👍, 14 replies, participants repeatedly ask for try-before-install, hardware compatibility checks, ephemeral travel use, and Ventoy persistence.
- **Response pattern:** no upstream commitment. A participant reports DHH answering in Discord: *"either commit to installing omarchy or not"*. The manual directs Linux users to the installer ISO; the website's "Try it first" section offers **Mac and Windows VM builds only** (`omacom/try-omarchy`, `omacom/try-omarchy-windows`), with "On Linux, the ISO is the way in."
- **Takeaway:** upstream is not going to ship this. A community fork is the viable path — and precisely the motivating gap for this project.

## 2. The official ISO builder (`omacom/omarchy-iso`)

Repo: <https://github.com/omacom/omarchy-iso> · branch `quattro` · MIT · ~287 ★ / 156 forks (2026-09).

| Fact | Detail | Source |
| --- | --- | --- |
| Separate repo | ISO building is **not** in `omacom/omarchy` | repo listing |
| Tooling | Arch `archiso` (`mkarchiso`), seeded from the `releng` profile; `archiso` is a git submodule | `builder/build-iso.sh`, `.gitmodules` |
| Build isolation | `bin/omarchy-iso-make` runs `archlinux:archlinux:latest` **privileged** Docker; packages `archiso git sudo base-devel jq grub imagemagick neovim nodejs npm tree-sitter-cli` | `builder/build-iso.sh` |
| Build flags | `--no-cache`, `--no-boot-offer`, `--local-source`, plus channel flags (`--edge`, `--dev`, `--rc`) | `README.md` |
| Live root packages | small set: `linux-t2 git gum jq openssl plymouth ttfx tzupdate omarchy-keyring omarchy-settings lvm2 cryptsetup parted` (+ releng) | `builder/build-iso.sh` |
| Kernel | live boots **`linux-t2`**; stock `linux` and `broadcom-wl` explicitly removed | `builder/build-iso.sh` |
| Offline mirror | full package mirror bundled at `airootfs/var/cache/omarchy/mirror/offline`, stored uncompressed inside squashfs; ~3 GB read during an install | `builder/build-iso.sh`, `.automated_script.sh` |
| Squashfs | zstd level 19, 1M blocks | `configs/profiledef.sh` |
| Bootmodes | `bios.syslinux`, `uefi.grub` | `configs/profiledef.sh` |
| Live entrypoint | tty1 → `configs/airootfs/root/.automated_script.sh` → cidata check → configurator → dashboard → `omarchy-iso-install` | `.automated_script.sh` |
| Installer orchestration | Python orchestrator in `airootfs/usr/share/omarchy-iso/orchestrator/` (archinstall adapter, phases, context) | repo tree |
| Autoinstall | a `cidata` drive (cloud-init NoCloud label) with `user_configuration.json` + `user_credentials.json` skips the wizard; optional `authorized_keys`, `tailscale_authkey`; encryption passphrase lives in the config in plaintext | `README.md` |
| Testing | `bin/omarchy-iso-boot` (QEMU), `bin/omarchy-iso-test` (headless OCR-driven full install acceptance), `test/integration`, `test/unit`, `test/all` | `README.md` |
| Release | `bin/omarchy-iso-release VERSION` = create + test + **sign** (1Password-managed key) + upload (rclone) | `README.md` |
| Nightly CI | `.github/workflows/nightly-build.yml`, cron `1 0 * * *`, nested privileged containers, artifact retention 30 days | workflow file / DeepWiki |
| ISO metadata | `iso_name=omarchy`, `iso_application="Omarchy Installer"`, label `OMARCHY_YYYYMM` | `configs/profiledef.sh` |
| Current release | Omarchy 4.0.4 ISO published at `iso.omarchy.org` (with `.sha256` + `.sig`) | omarchy.org |

### What install actually does

Upstream README (verbatim summary): *"ships the Omarchy Configurator, installs Arch Linux, installs the Omarchy packages from the bundled mirror, runs target system setup in the chroot, creates the user, and runs `omarchy-setup-user` for that user."*

That "runs setup in the chroot" line is important: **provisioning outside a booted system is already the norm for the installer**, which de-risks build-time or boot-time provisioning for the live root (see `docs/architecture.md`).

### Release vs nightly — what this fork builds

- **No tags, no GitHub releases**: `omarchy-iso` publishes point-in-time ISOs from the `quattro` branch; the nightly CI builds that same branch daily.
- The current release is **Omarchy 4.0.4** (ISO published 2026-09-15 21:35 UTC, 6.19 GB). The branch tip at that date was `7cfb711`; the only later change is [PR #198](https://github.com/omacom/omarchy-iso/pull/198) — installer dashboard icon progress, one file (`configs/airootfs/usr/local/bin/omarchy-install-dashboard`), no effect on live desktop mode.
- This fork builds against the **stable package channel** (`OMARCHY_MIRROR=stable`), which serves `omarchy-4.0.4` / `omarchy-settings-4.0.4` — the same runtime as the downloadable ISO. Our stock rebuild: 6.21 GB vs the official 6.19 GB.
- **Decision (2026-09-27):** builder code tracks the `quattro` tip (there is no release point to pin to; the delta is cosmetic) and packages track the stable channel (= current release). Provenance (upstream commit + Omarchy package versions) should be recorded per build — tracked in `TODO.md`.

## 3. The runtime side (`omacom/omarchy`)

| Fact | Detail |
| --- | --- |
| Packaging | Omarchy is delivered as Arch packages (`omarchy`, `omarchy-settings`, `omarchy-nvim`; dev variants `omarchy-dev`, `omarchy-settings-dev`) from Omarchy's own mirror (stable/edge) |
| Runtime path | `/usr/share/omarchy` (install scripts, packages lists, provisioning) |
| Package lists | `install/omarchy-base.packages`, `install/omarchy-other.packages` |
| Setup-form | `install/provisioning/setup-form.sh` — the configurator's prompt definitions, shipped in the runtime package so installer and first-boot setup agree |
| User provisioning | `install/user/*` (git, theme, keyring, mise, chromium, xcompose, first-run/) |
| Display manager | SDDM; autologin config at `/etc/sddm.conf.d/autologin.conf`; session `hyprland-uwsm.desktop` (see issues around session naming — use the `.desktop` suffix) |
| Keyring behaviour | `install/login/sddm.sh` strips `pam_gnome_keyring` lines from `/etc/pam.d/sddm` so logins don't create an encrypted keyring that conflicts with Omarchy's passwordless default keyring |
| Desktop | Hyprland + omarchy-shell (Quickshell), keyboard-first, super-key-heavy bindings |

## 4. Precedents

| Project | What it demonstrates | Caveats |
| --- | --- | --- |
| [ArchBang — "Omarchy running as a live iso……"](https://archbang.org/2026/08/22/omarchy-running-as-a-live-iso/) (Aug 2026) | Someone already wired Omarchy into a **live** ISO ("did not take long"); critiques upstream's ISO as huge and install-only | Built on ArchBang's base, not omarchy-iso; small blog post, no repo |
| [`28allday/omarchy-deck-iso`](https://github.com/28allday/omarchy-deck-iso) | Deep, **rebasable** fork of `omacom-io/omarchy-iso`: patches the builder, injects packages into the offline mirror, points the build at a thin runtime fork; ~7.4 GB ISO | Still an **installer** ISO; "boots into the desktop" refers to the installed system; proof of build-fork mechanics more than live mode |
| [`tahayvr/omarchyiso`](https://github.com/tahayvr/omarchyiso) | Rust TUI wrapping a fork of omarchy-iso to inject dotfiles/packages | Installer-focused |
| [`stevepresley/omarchy-advanced-iso`](https://github.com/stevepresley/omarchy-advanced-iso) | Fork of omarchy-iso for VM install options (e.g. bypass encryption) | Installer-focused |
| [`omacom/try-omarchy`](https://github.com/omacom/try-omarchy) (+ `-windows`) | Upstream's own "try it" for Mac/Windows — VM images, **not** Linux | Confirms demand for try-before-install |

## 5. Reference material

- ArchISO: <https://wiki.archlinux.org/title/Archiso> · profile reference: `/usr/share/doc/archiso/README.profile.rst` · DeepWiki: <https://deepwiki.com/archlinux/archiso>
- omarchy-iso DeepWiki (build architecture, orchestration, nightly CI): <https://deepwiki.com/omacom-io/omarchy-iso>
- Omarchy manual (install requirements, manual Arch install path): <https://learn.omacom.io/2/the-omarchy-manual> and <https://omarchy.org/manual>
- Trademark/brand: <https://omarchy.org/brand/> still says "pending trademark" (stale). USPTO shows `OMARCHY` registered as US Reg. No. 8250209 (2026-05-12), now owned by the Omacom Foundation after an assignment recorded 2026-10-28: <https://tsdr.uspto.gov/statusview/sn99322411>. See `docs/branding-legal.md`.

## 6. Current upstream status (live notes)

- **2026-09-27 — upstream nightly ISO builds are broken since ~Sep 17.** The `arch-mact2` repo dropped `apple-bcm-firmware` on 2026-09-16 in favour of `apple-bcm-firmware-fetcher` (which conflicts with, rather than replaces, the old name), so the offline-mirror download fails with `target not found: apple-bcm-firmware`. Upstream fix is [PR #196](https://github.com/omacom/omarchy-iso/pull/196) (open, unmerged as of this writing); our fork carries the same mapping in `builder/build-iso.sh` so it can be dropped at rebase once merged.
- **2026-09-27 — cosmetic mkinitcpio hook error in the stock build.** pacman hook 16/24 fails building `/etc/mkinitcpio.d/linux.preset` (`/boot/vmlinuz-linux ... must be readable`) because the build removes stock `linux` while `omarchy-settings` ships the preset; the ISO still builds and boots fine (the live environment boots `linux-t2`). Believed pre-existing upstream; confirm against upstream logs when convenient.

## 7. Open unknowns (to resolve in Phase 1/3)

1. Can upstream's user/system setup scripts run against the build tree (chroot-like) or a live overlay without a booted installed system — and which steps must be skipped? (Phase 1 spike, the big one.)
2. Real ISO size/time for a live variant with the desktop in the root **and** the offline mirror — and what to trim. (Phase 1–3.)
3. Does the live desktop work acceptably on NVIDIA and mixed-GPU machines with nouveau/nv auto-detection? (Phase 1/5.)
4. Which kernel should a general-purpose live ISO boot: `linux-t2` (upstream live choice, T2 Mac support) or stock `linux` (broader defaults), and can we offer both? (Phase 1/5.)
5. Exactly what Ventoy exposes to a booted Arch ISO for persistence, and whether a label-based discovery layer can use it. (Phase 3.)
6. How `omarchy-update`/upgrade flows behave on a read-only squashfs root and what messaging is needed. (Phase 1/2.)
