# TODO

Live working checklist for in-flight work. The strategic plan lives in [PLAN.md](PLAN.md);
this file tracks what is done, what is in flight, and what is next. Items are ticked only
when **validated** (built/booted/measured), not when merely coded.

## Phase 1 — live desktop spike (done 2026-09-27)

### Step 1 — desktop packages in the live root

- [x] `--live` build flag (`bin/omarchy-iso-make`) + desktop package set + `configs-live/` overlay
- [x] Build-time provisioning hook (pacman PostTransaction) creates the `live` user
- [x] SDDM autologin drop-in (`hyprland-uwsm.desktop`)
- [x] Live ISO #1 built (7.9 GB) — boots, but stays on the tty1 console
- [x] Diagnosed: SDDM was never enabled, and the installer entrypoint was removed outright

### Step 2 — real Omarchy provisioning (build failed at ISO assembly; fixed, awaiting rebuild)

- [x] `omarchy` runtime package added to the live root
- [x] `install/config` group (minus snapper) + `login/sddm.sh` run in the chroot
- [x] `omarchy-provision-user --first-install` completed (`User finalization complete`)
- [x] Mode gate in `.automated_script.sh`: desktop default, `omarchy.mode=installer` runs upstream verbatim
- [x] SDDM enabled (`display-manager.service`)
- [x] Diagnosed: runtime deps pulled Limine; its `mkinitcpio` wrapper + pacman hook gutted `/boot`
- [x] Fix validated in an arch-chroot against the failed build tree (`initramfs-linux-t2.img` builds)

### Step 3 — prove the desktop (done 2026-09-27)

- [x] Live ISO #3 built with the Limine fix — 13m34s, 8.0 GB (`omarchy-2026.09.27-x86_64-quattro-live.iso`)
- [x] Boots in QEMU (UEFI, `-vga std`) → SDDM autologin → Hyprland desktop in under 45 s
- [x] Evidence + measurements recorded in `docs/testing.md` and `docs/images/phase1/`
- [x] Hyprland keybinds verified live: Super+Return (foot terminal), Super+Space (Omarchy Menu)
- [x] Diagnosed: QEMU `virtio-vga`/`virtio-vga-gl` render black; `-vga std` works (guest userspace healthy either way)

### Step 4 — close out the spike (done 2026-09-27)

- [x] Live-user policy: no password, `NOPASSWD: ALL` sudo (wheel group), scoped to the ephemeral live session — needed for install-from-live and package experiments; tradeoff documented in `docs/boot-modes.md`
- [x] Limine/snapper packages: left installed, their mkinitcpio hooks neutralized at build time; package removal deferred to the Phase 5 size-trim pass
- [x] Live kernel posture: keep `linux-t2` (upstream's live kernel); stock-`linux` default to be decided with the Phase 5 hardware matrix
- [x] `docs/architecture.md`: provisioning Option A (build-time pre-bake) chosen and documented; rebase map updated
- [x] `PLAN.md` Phase 1 acceptance + milestone M2 marked met
- [x] Build provenance: `builder/build-iso.sh` now writes `/usr/share/omarchy-iso/build-info` on every build (ref, mirror, live flag, package names, archiso commit)

## Phase 2 — boot modes & menu

- [x] `omarchy.mode=desktop|installer` wired through GRUB (UEFI) and syslinux (BIOS); efiboot entries kept in sync
- [x] Live-only boot-menu overrides under `configs-live/`; stock boot configs stay byte-identical to upstream
- [x] Both menu entries validated in QEMU: desktop → Omarchy desktop; installer → stock installer welcome
- [x] SDDM started from a desktop-only unit (`omarchy-live-session.service`) so installer mode keeps tty1 — three QEMU-found bugs fixed: SDDM `Conflicts=getty@tty1`, `enable-services.sh` re-enabling SDDM via the `display-manager` alias, and the launcher's `/root` (0750) check running before sudo
- [x] Install-from-live launcher starts the stock installer from the desktop terminal (evidence: `docs/images/phase2/install-from-live.png`; full disk install not run)
- [x] Installer-mode regression: `./bin/omarchy-iso-test` **passes on the live ISO** (2026-09-27) — `--install-only` drove the Installer entry through the full wizard (all 14 phases `ok`) and the full acceptance suite passed (26 shortcuts + every `acceptance.d` group, 95 s) via an Arch container + `--boot-entry 2`. See `docs/testing.md`.
- [x] Install-target guard: confirmed the stock configurator already excludes the boot medium (`disk_form`/`get_root_disk` filter the boot disk out of the picker); loop/Ventoy hardening is folded into Phase 3
- [x] Post-install reboot choice ("Keep exploring" / "Reboot now") in install-from-live: implemented and **validated in QEMU 2026-09-27** — `test/live.d/install_from_live_reboot.py` PASS (evidence `docs/images/phase2/reboot-choice.png`)

## Phase 3 — persistence

- [x] `--persistence=none|partition|ventoy` build flag (default `none`); persistent boot entries + initramfs support only present on enabled builds
- [x] Partition mode: `omarchy-persist` initramfs hook resolves `LABEL=OMARCHY-PERSIST` → archiso `cow_device`; GRUB + syslinux persistent entries; `bin/omarchy-live-usb-persist` helper to add the partition after flashing
- [x] Partition ISO built (`…-live-partition.iso`, 8.0 GB) and **validated in QEMU 2026-09-27**: overlay lands on the ext4 persist disk (`/dev/vda`), marker survives a reboot, and the ephemeral entry stays on tmpfs and never sees it (evidence `docs/images/phase3/`; recipe in `docs/testing.md`)
- [x] Build-time static checks: persistent entry in GRUB + syslinux and `hooks/omarchy-persist` in the initramfs
- [ ] Ventoy mode: ISO-as-file boot + persistence discovery validated on real USB (design only so far)
- [ ] File-based persistence on exFAT (`/omarchy-persist.img`) discovery path
- [ ] Real-hardware persistence check (`bin/omarchy-live-usb-persist` on a physical stick)
- [ ] Reset/security docs for users (plaintext upper; delete `persistent_<isolabel>/`) — mechanism documented in `docs/persistence.md`, user docs in Phase 5

## Next up (from PLAN.md)

- [x] Phase 2 leftovers: install-target guard confirmed present; post-install reboot choice validated (see Phase 2)
- [x] First-login welcome card (`omarchy-live-welcome` + XDG autostart): installer-greeter styling — green `OMARCHY` wordmark + small right-aligned `LIVE` subtitle, DHH tagline, "Omarchy Live by hazrpg" note — animated by `ttfx`; menu = Install / Keep exploring / Keyboard shortcuts / Remove from Super menu. Effect selectable via `start.sh` (QEMU `fw_cfg`) or `e`. Super-menu entry nested under **Learn** as **"Welcome Menu"** (written by provisioning). Card launches (install/shortcuts) are **detached** (`systemd-run --user --collect` + a `KillMode=process` drop-in) so the installer survives the card's autostart-unit teardown — the first-boot `1` bug. **Validated 2026-09-28** (custom-QEMU probe): first-boot `1` opens the installer and it survives 10s; `Super+Space` → **Learn** → **Welcome Menu** reopens the card.
- [ ] Phase 3 leftovers: Ventoy mode, exFAT file-based discovery, real-hardware persistence
- [ ] Phase 4: CI workflow implemented (`build-iso.yml`); needs a first CI run + offline-mirror cache strategy
- [ ] Phase 5: hardware matrix, stock-vs-T2 kernel decision, size/branding pass, user docs

## Known issues / debts

- [ ] QEMU-only: `virtio-vga`/`virtio-vga-gl` render black (use `-vga std`); revisit Phase 5
- [ ] ISO >8 GB crosses the isohybrid 1024-cylinder limit — xorriso warns BIOS/MBR boot may fail on old firmware; UEFI unaffected
- [ ] Limine/snapper packages remain installed in the live root (hooks neutralized by live provisioning)
- [ ] Cosmetic build noise: stock-kernel `mkinitcpio.d/linux.preset` error (upstream quirk; live removes it)
- [ ] `install: invalid group 'cups'` during omarchy-settings install (upstream ordering quirk)
- [ ] `((: < 0` scriptlet error from a package `.INSTALL` during pacstrap (upstream quirk)
- [ ] External SSD must stay mounted/unlocked for builds (documented in `docs/testing.md`)

## Done

- [x] Docs scaffolding: README, AGENTS.md, PLAN.md, `docs/` (architecture, boot-modes, persistence, testing, upstream-research, branding-legal)
- [x] Fork based on `upstream/quattro`; `upstream` remote wired; sync workflow documented
- [x] Heavy build dirs redirected to the external SSD (`OMARCHY_ISO_{CACHE,WORK,OUT}_DIR`)
- [x] Upstream `apple-bcm-firmware` breakage fixed (same change as upstream PR #196)
- [x] Phase 0: stock ISO builds (6.21 GB, 8m25s) and boots to greeter → configurator in QEMU
- [x] Unit-suite runner for non-Arch hosts (Arch container recipe) documented and green
- [x] Headless QEMU boot harness (QMP screendumps + key injection) for repeatable boot tests
- [x] Committed live QEMU tests under `test/live.d/`: `install_from_live_reboot.py` (desktop path, validated) + `install_from_live_via_tty_reboot.py` (console path, validated) + `persistence_matrix.py` (Phase 3) + shared `lib_qemu.py`
