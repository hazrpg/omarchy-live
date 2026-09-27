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

### Step 3 — prove the desktop

- [ ] Live ISO #3 build with the Limine fix (running as of `b66cd46`; log `/tmp/opencode/omarchy-build-live-3.log`)
- [ ] Boot in QEMU (virtio-gpu) → SDDM autologin → Hyprland desktop on screen
- [ ] Screenshot evidence + measurements recorded in `docs/testing.md`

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
