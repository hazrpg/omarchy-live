# TODO

Live working checklist for in-flight work. The strategic plan lives in [PLAN.md](PLAN.md);
this file tracks what is done, what is in flight, and what is next. Items are ticked only
when **validated** (built/booted/measured), not when merely coded.

## Current focus: Phase 1 — live desktop spike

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

### Step 4 — close out the spike

- [ ] Decide live-user policy details (passwordless sudo scope, no password)
- [ ] Decide what to do with the Limine/snapper packages remaining in the live root
- [ ] Decide live kernel posture (`linux-t2` default vs stock `linux` for general hardware)
- [ ] Update `docs/architecture.md` (files-we-modify table, chosen provisioning option)
- [ ] Update `PLAN.md` Phase 1 acceptance + milestone M2
- [ ] Record build provenance per build (upstream commit + Omarchy package versions)

## Next up (from PLAN.md)

- [ ] Phase 2: kernel-param boot menu (`omarchy.mode=desktop|installer`) across grub/syslinux/efiboot
- [ ] Phase 2: "install from live" launcher (terminal wrapper around `omarchy-iso-install`)
- [ ] Phase 3: persistence build flag (`--persistence=partition|ventoy`) + validation
- [ ] Phase 4: GitHub Actions ISO build workflow
- [ ] User-facing flashing/usage guide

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
