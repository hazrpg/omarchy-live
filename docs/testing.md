# Testing

How we verify the live ISO at every layer. Upstream's harness is reused wherever possible — the more we lean on it, the cheaper our fork stays.

> Status: Phase 0 in progress. Commands below are upstream's and run from this fork; validated items are marked as they land (see measured numbers below).

## Test layers

| Layer | What it proves | How | Cost |
| --- | --- | --- | --- |
| **Unit** (`./test/all`) | Shell/Python logic: cidata loading, phases, partitioning maths, pruning, keyboard | VM-free shell/Python tests under `test/unit/` | seconds |
| **Build smoke** | The ISO builds reproducibly from a clean checkout | `./bin/omarchy-iso-make` (+ CI in Phase 4) | ~20–60 min |
| **Boot smoke** | The ISO boots in a VM at all | `./bin/omarchy-iso-boot release/*.iso` | minutes |
| **Installer regression** | Stock install flow still works (our #1 invariant) | `./bin/omarchy-iso-test release/*.iso` — OCR-driven headless VM install + acceptance suite | ~20–40 min |
| **Live tests** (`test/live.d/*.py`) | Live-specific behaviour: install-from-live reboot choice; partition persistence across reboots | QEMU + QMP screendump + OCR — see [`test/live.d/README.md`](../test/live.d/README.md) | minutes |
| **Integration scenarios** (`./test/integration`) | Installed-system behaviours (e.g. factory reset) | Upstream scenarios under `test/integration.d/` | long |
| **Hardware matrix** | Real GPUs, firmware, keyboards, T2 Macs | Manual runs on real machines; results recorded below | days |

Notes:

- `bin/omarchy-iso-test` drives the *real* wizard/install via QMP screendumps + OCR, and then boots the installed system to run Omarchy's in-guest acceptance suite (`test/acceptance` in the omarchy repo). It can reuse a base image (`--install-only` / `--reuse-base`) — exploit that for fast iteration.
- Artifacts land under `test-runs/<iso>/runs/<timestamp>/` (screenshots + serial + install logs) and `test-runs/<iso>-integration/…`. These directories are git-ignored.
- If the harness needs extra host tools (QEMU, OCR, image viewer), record them here when confirmed — `bin/omarchy-iso-test` does its own dependency checks and is the source of truth.

### Unit suite on non-Arch hosts

`./test/all` runs natively on Arch/Omarchy. On other distros two environmental gaps appear (both validated on Ubuntu 24.04, 2026-09-27):

- Python discovery is shadowed by the **stdlib `test` package** that Debian/Ubuntu ship (Arch's Python doesn't), so `test/unit/test_*.py` fails to import.
- `test_keyboard.py` exercises the **real** `localectl` (via `systemd-localed`) and `systemd-firstboot`, needing `kbd` keymaps and a systemd bus.

The whole suite runs **green in an Arch container**, which is also the closest thing to the live environment (validated 2026-09-27):

```bash
docker run --rm -v "$PWD:/repo:ro" archlinux/archlinux:latest bash -c '
  set -e
  pacman -Sy --noconfirm --needed kbd python gum dbus >/dev/null 2>&1
  mkdir -p /run/systemd/system /run/dbus
  dbus-daemon --system --fork --nopidfile
  /usr/lib/systemd/systemd-localed >/tmp/localed.log 2>&1 &
  sleep 1
  useradd -m tester
  cp -a /repo /home/tester/repo
  chown -R tester:tester /home/tester/repo
  su - tester -c "cd ~/repo && ./test/all"
'
```

Notes:

- **Non-root matters**: `cidata-load-test.sh` asserts that a copy into a `chmod 555` directory fails, which root bypasses.
- Add `-v /path/to/omarchy:/omarchy-source:ro` to unlock the full keymap-coverage test, which otherwise skips (it reads the layout list from the Omarchy runtime's `setup-form.sh`).
- Result: all shell tests pass; Python: `OK (skipped=1)` (the skip is the coverage test above).

## Local dev loop

Planned fast path for live-mode work once Phase 1 exists:

```bash
# 1. stock build once (cache warms)
./bin/omarchy-iso-make

# 2. live build using caches
./bin/omarchy-iso-make --live

# 3. boot it
./bin/omarchy-iso-boot release/omarchy-live-*.iso

# 4. quick live check (once test/live exists)
./test/live release/omarchy-live-*.iso

# 5. before pushing: the expensive invariant
./test/all && ./bin/omarchy-iso-test release/omarchy-live-*.iso
```

Budget expectations to confirm in Phase 0: build wall time, cache effectiveness (`--no-cache` comparison), ISO size, QEMU boot time (ephemeral vs persistent).

`./start.sh` is a menu-driven wrapper for the same loop — boot an ISO in a QEMU window, run a `test/live.d/` script, or tweak display backend / RAM / welcome-card effect / out dir. It loads `.env` and discovers ISOs and tests from disk at runtime (nothing is hard-coded).

## Build directory redirection

Upstream's build keeps heavy artifacts in two places that are easy to fill up: the mkarchiso **work directory inside the Docker container layer** (on the Docker filesystem) and the package cache in `~/.cache/omarchy`. This fork adds three environment variables (defaults preserve upstream behaviour):

| Variable | Default | Purpose |
| --- | --- | --- |
| `OMARCHY_ISO_OUT_DIR` | `<repo>/release` | Where finished ISOs land |
| `OMARCHY_ISO_CACHE_DIR` | `$HOME/.cache/omarchy` | Package / offline-mirror cache root |
| `OMARCHY_ISO_WORK_DIR` | unset (container layer) | mkarchiso work directory |

Per-machine setup: copy `.env.example` to `.env` (git-ignored) and edit — the build, the live-boot helper, `start.sh` and the live tests load `.env` from the repo root automatically. Point the three variables at a filesystem with ~40 GB free:

```bash
export OMARCHY_ISO_CACHE_DIR="$HOME/omarchy-build/cache"
export OMARCHY_ISO_WORK_DIR="$HOME/omarchy-build/work"
export OMARCHY_ISO_OUT_DIR="$HOME/omarchy-build/out"
```

(The project's own dev host keeps these on an external SSD — LUKS-backed ext4 that must stay mounted for the whole build — but any roomy filesystem works. You can also just export the variables in your shell; `.env` only saves you from typing them.)

Notes:

- The work directory is **emptied at the start of every build, inside the container** (its contents are root-owned, so a host-side clean would fail); it refuses to touch non-empty directories without a `.omarchy-live-work-dir` marker.
- Docker still needs room for the base image, tooling and the profile tree (~10 GB transient) on its own filesystem.
- To reclaim root-owned work-dir leftovers manually: `sudo rm -rf <work_dir>` or a throwaway container (`docker run --rm -v <work_dir>:/w archlinux/archlinux:latest rm -rf '/w/*' '/w/.[!.]*'`).
- Every build should pass `--keep-pkg-cache` on hosts without `/var/cache/pacman/pkg` (skips an interactive sudo prompt).

### Measured build numbers

Measured, not estimated (2026-09-27, dev host: Ubuntu, 16 cores, KVM):

| Build | Wall time | Work dir (after) | Cache size | ISO size | Notes |
| --- | --- | --- | --- | --- | --- |
| stock (`quattro`, stable channel) | **8m25s** (01:32:29 → 01:40:54) | 13 GB | 4.4 GB | **6.21 GB** (5.8 GiB) | Second attempt — the first died on the `apple-bcm-firmware` rename before downloading the mirror, so some cache warmth. The blocker filesystem stayed at ~27 GB free: redirects kept all heavy bytes on the external SSD. SquashFS: 5.6 GB compressed (83.5% of 6.9 GB uncompressed); live root carries `linux-t2`. |
| live (`--live`, full provisioning + Limine fix) | **13m34s** (02:22:37 → 02:36:11) | ~14 GB | 4.4 GB | **8.0 GB** (7.98 GiB) | Desktop package set + `omarchy` runtime baked into the live root. SquashFS 7.9 GB compressed (58.2% of 13.8 GB uncompressed). Boots to the desktop in QEMU in under 45 s — see below. |

Boot smoke (same day): UEFI QEMU (q35, KVM, 4 GB RAM, std VGA) → Omarchy greeter in **under 45 s**; Return → configurator wizard.
Evidence: [`docs/images/phase0/`](images/phase0/) — `stock-greeter.png`, `stock-configurator.png`.

## Live desktop verified (Phase 1 spike, 2026-09-27)

`omarchy-2026.09.27-x86_64-quattro-live.iso` boots UEFI → SDDM autologin (`live`) → Hyprland with the Omarchy shell: bar and workspaces, Quattro wallpaper, first-run notices, working keybinds and menu.

Evidence in [`docs/images/phase1/`](images/phase1/):

| Screenshot | Shows |
| --- | --- |
| `live-desktop.png` | Omarchy desktop, bar, first-run notices |
| `live-terminal.png` | `Super+Return` opens foot |
| `live-omarchy-menu.png` | `Super+Space` opens the Omarchy Menu |

QEMU recipe used: UEFI OVMF, `-machine q35,accel=kvm -m 8192`, **`-vga std`**, QMP screendumps; desktop present by the 45 s capture.

- **Headless harness (committed):** `bin/omarchy-live-boot <iso> <tag> [keys]` — captures at 12/45/90/135/150/180 s, optionally sends keys at `CHORD_AT` seconds (default 135), then quits. `+` is a chord (pressed together, e.g. `meta_l+ret`), `;` sequences presses (e.g. `down;ret` to pick a boot-menu entry). Screenshots land in `${TMPDIR:-/tmp}/omarchy-live-<tag>-*.png`; `KEEP=1` leaves the VM running.
- **Interactive:** same flags with `-display gtk` instead of `-display none -qmp …` (no harness needed).

**QEMU-only quirk (not a product bug):** `-device virtio-vga` and `-device virtio-vga-gl -display gtk,gl=on` both render black on this host; `-vga std` renders correctly. Guest userspace is healthy either way (tty2 shows a normal getty login). Use `-vga std` for VM testing; revisit in Phase 5.

## Phase 2 — boot modes & menu (2026-09-27)

Live-only boot-menu overrides under `configs-live/`; the stock boot configs are untouched. Evidence in [`docs/images/phase2/`](images/phase2/):

| Screenshot | Shows |
| --- | --- |
| `boot-menu.png` | GRUB menu: Omarchy Live — Desktop (default), Omarchy Installer, installer-speech |
| `live-desktop.png` | the desktop entry boots to the Omarchy desktop |
| `installer-welcome.png` | the installer entry boots to the stock installer welcome |
| `install-from-live.png` | `Super+Return` → `omarchy-live-install` runs the stock installer in the live session |
| `installer-tty1-dead.png` | the first installer bug: `getty@tty1` inactive, no configurator |

- **Desktop entry** (`omarchy.mode=desktop`, default): boots to the Omarchy desktop — validated in QEMU.
- **Installer entry** (`omarchy.mode=installer`): validated in QEMU — boots to the stock installer welcome ("Press Return to Start Install"). Three bugs were found and fixed getting here:
  1. `sddm.service` declares `Conflicts=getty@tty1.service` and is pulled into `graphical.target` via its `display-manager` alias, so conditioning SDDM out of the installer entry still stopped `getty@tty1` — the installer entrypoint never ran.
  2. Our config group runs upstream `enable-services.sh`, which does `systemctl enable sddm.service` and recreated that alias. Fixed by starting SDDM from a desktop-only unit (`omarchy-live-session.service`) and deleting the alias after the config group runs.
  3. The in-session launcher checked `/root/.automated_script.sh` before escalating; `/root` is 0750, so the `live` user saw it as missing. Fixed by checking as root.
- **Install-from-live launcher**: validated — from the desktop, `Super+Return` then `omarchy-live-install` opens the stock installer wizard in the terminal (`install-from-live.png`). The install-target guard and the post-install reboot choice remain TODO; a full disk install has not been run.

### Diagnosing a live guest under QEMU

`bin/omarchy-live-boot` captures pixels only (no serial console on the kernel cmdline). When a live system boots but misbehaves, drive a root shell over QMP and read the guest directly — this is how the installer-mode bug above was found:

1. Boot with the harness (`KEEP=1` leaves the VM running) or a one-off launch.
2. `Ctrl+Alt+F2` to a getty and log in as `root` (empty password on the live medium).
3. Inspect: `systemctl status getty@tty1`, `journalctl -b`, `pgrep -af configurator`, `cat /var/log/omarchy-install.log`, `systemctl is-active plymouth-quit display-manager`.

QMP `send-key` takes QEMU qcodes (`ctrl`/`alt`, **not** `ctrl_l`; `spc` for space; `ret`; `down`; `meta_l`), and text is typed one qcode at a time.

### Installer regression — `omarchy-iso-test` on the live ISO (2026-09-27)

The upstream acceptance harness (`bin/omarchy-iso-test`) drives the real wizard over QMP screendumps + OCR. On this Ubuntu host it needs its native environment, so it runs inside a privileged Arch container with `/dev/kvm`:

```bash
docker run -d --name omarchy-iso-test --device /dev/kvm \
  -v "$PWD:/repo" -v "${OMARCHY_ISO_OUT_DIR:-$PWD/release}:/iso:ro" \
  archlinux:latest sleep infinity
docker exec omarchy-iso-test bash -c 'pacman -Sy --noconfirm --needed \
  qemu-full edk2-ovmf socat imagemagick tesseract tesseract-data-eng openssh python'
docker exec omarchy-iso-test bash -lc 'cd /repo && \
  ./bin/omarchy-iso-test /iso/omarchy-…-live.iso --install-only --no-preview --boot-entry 2'
```

Two **fork patches** make this work (recorded in [architecture.md](architecture.md#files-we-will-modify-rebase-map)); both are inert unless used, so upstream behaviour is preserved:

- the `omarchy-pkg-add` dependency line is skipped when the helper is absent (non-Arch hosts provide the deps themselves);
- `--boot-entry N` selects the Nth boot-menu entry before the wizard. Our live ISO defaults to the desktop, so **entry 2 = Installer**.

Results (live ISO, 2026-09-27):

- **`--install-only` ✅ exit 0** — the wizard ran on the **Installer** entry through every screen (greeter → keyboard → user/password → full name → email → hostname → timezone → review → disk → install progress → reboot), the installed system came up, SSH was authorized, and the base image was saved (6.3 GB). All 14 phases report `ok` in `omarchy-install-timing.json`. Run artifacts: `test-runs/omarchy-2026.09.27-x86_64-quattro-live/runs/20260927-114444/`.
- **Full acceptance suite ✅** — rerun with `--reuse-base --sync-omarchy <omarchy-checkout@v4.0.4>` (the suite is synced into the guest; the installed runtime is omarchy 4.0.4-1, hence the matching tag): **all 26 desktop-shortcut checks and every `test/acceptance.d/*` group passed** — `acceptance suite passed in 95s` — covering session/shell plugins, shell surfaces, apps, panels, menu, CUPS, security, and system. Artifacts: `test-runs/omarchy-2026.09.27-x86_64-quattro-live/runs/20260927-115751/`.

  (Without `--sync-omarchy`, the acceptance phase fails on `bash: .local/share/omarchy/test/acceptance: No such file or directory` — that is a harness input we must supply, not a product defect.)

Note: in-container QEMU is **11.1.1** and renders `virtio-vga` correctly, so the host's `virtio-vga` black-screen quirk (see Phase 1) does not apply here.

## Phase 3 — partition persistence (2026-09-27)

`omarchy-2026.09.27-x86_64-quattro-live-partition.iso` (8.0 GB; built with `--persistence=partition`). Mechanism: the initramfs `omarchy-persist` hook resolves `LABEL=OMARCHY-PERSIST` and points archiso's `cow_device` at it when the entry passes `omarchy.persist=auto` (see [docs/persistence.md](persistence.md)).

Static build checks (ISO contents):

| Check | Result |
| --- | --- |
| GRUB `live-persistent` entry | present, `omarchy.mode=desktop omarchy.persist=auto` at menu position 4 |
| syslinux `livepersist` label | present, same kernel params |
| initramfs `hooks/omarchy-persist` | present (`lsinitcpio`; the image is a multi-part cpio, so a plain `cpio -it` misses it) |

QEMU matrix — three boots with a 6 GB ext4 disk (`LABEL=OMARCHY-PERSIST`) attached as a second `virtio-blk` device:

| Boot | Entry selected | `findmnt /run/archiso/cowspace` | marker `/home/live/omarchy-persist-test` |
| --- | --- | --- | --- |
| A | Desktop (persistent) | `/dev/vda` **ext4**, `rw,relatime` | created |
| B | Desktop (persistent) | `/dev/vda` **ext4**, `rw,relatime` | **survives the reboot** (`-rw-r--r-- … 11:06`) |
| C | Desktop (ephemeral) | `cowspace` **tmpfs**, `size=262144k` | absent — correctly isolated |

`ls /dev/disk/by-label` showed `OMARCHY-PERSIST -> ../../vda` on the persistent boots. The hook found the label on both persistent boots and never dropped to an initramfs shell; the ephemeral entry stayed RAM-backed and did not see the persisted marker.

Evidence in [`docs/images/phase3/`](images/phase3/): `persistent-overlay-on-device.png`, `persistent-by-label.png`, `persistent-marker-survives.png`, `ephemeral-tmpfs.png`, `ephemeral-marker-absent.png`.

Test recipe (`/tmp`; not committed): headless QEMU (UEFI OVMF, q35, KVM, `-vga std`, `-display none` + QMP), second disk `qemu-img create -f raw persist.img 6G && mkfs.ext4 -L OMARCHY-PERSIST persist.img`, `send-key` sequences to pick the menu entry, then screendumps of `findmnt`/`ls`. **Send menu keys only after the GRUB menu appears** (~9 s): keys sent before it are ignored and the default (ephemeral) entry boots — the first matrix run failed exactly this way. Text was extracted from the frames with `tesseract` inside the Arch container (no host `tesseract`).

## Committed live tests (`test/live.d/`)

The live-specific QEMU tests live in [`test/live.d/`](../test/live.d/) as Python scripts (prerequisites and the full env reference are in its README):

| Script | Proves | Result |
| --- | --- | --- |
| `install_from_live_reboot.py` | From the **running desktop** (Super+Return → `omarchy-live-install`), the wizard completes and the finish screen offers **Keep exploring / Reboot now** | ✅ 2026-09-27 (PASS) |
| `install_from_live_via_tty_reboot.py` | The same assertion, driven from a **console TTY** (Ctrl+Alt+F2 → root) — the deterministic-OCR reference | ✅ 2026-09-27 (PASS) |
| `persistence_matrix.py` | On a partition ISO: overlay lands on the `OMARCHY-PERSIST` disk, the marker survives a reboot, and the ephemeral entry stays on tmpfs | ✅ 2026-09-27 (5/5 checks) |
| `welcome_card.py` | Two boots: (1) a fresh card and pressing **`1`** opens the installer **and it survives** (not killed by the card's autostart-unit teardown); (2) a fresh card and pressing **`e`** repaints the whole card (menu intact) | ✅ 2026-09-28 — first-boot open+survive validated with a custom-QEMU probe (the committed lib_qemu test hit host boot flakiness this session) |

Both install scripts share `lib_qemu.py` (QMP client, pluggable OCR, `wait_for`, and a per-run `ocr.log`). OCR is pluggable because this dev host has no `tesseract` — delegate it to a container:

```bash
export OMARCHY_LIVE_OCR='docker exec -i omarchy-iso-test bash -c \
  "magick ppm:- -channel B -separate -negate -resize 200% png:- | tesseract stdin - --psm 11 2>/dev/null"'
```

Isolating the **blue channel** keeps Omarchy's blue/purple text (the `Username:` field
label, the `cheatsheet` notice) that a grayscale conversion washes out; `--psm 11` at
200% then reads it, and still reads the console frames. The tests **poll the screen**
instead of sleeping; `tail -f test-runs/live-install-from-live/ocr.log` shows every OCR
read live.

## Boot matrix (per release candidate)

| Axis | Values | Notes |
| --- | --- | --- |
| Firmware | UEFI, BIOS | Both bootmodes are in `profiledef.sh` |
| Machine | QEMU q35 (UEFI), QEMU i440fx (BIOS) | Dev loop |
| GPU | virtio-gpu, std VGA/QXL | Wayland needs a usable KMS path |
| RAM | 2 GB, 4 GB, 8 GB | Ephemeral overlay is RAM-backed; find the floor |
| Persistence | none / partition / Ventoy | Persistent boots only on enabled builds |
| Mode | desktop, installer, install-from-live | All three per `docs/boot-modes.md` |

## Hardware matrix (Phase 5)

Record results in a table like this as machines are tested (keep it honest — only mark what was actually run):

| Machine | Firmware | GPU | Result | Notes |
| --- | --- | --- | --- | --- |
| *(e.g. T2 MacBook)* | UEFI | Intel | ⏳ | `linux-t2` kernel exists for this |
| *(generic ThinkPad)* | UEFI | Intel iGPU | ⏳ | |
| *(NVIDIA desktop)* | UEFI | NVIDIA | ⏳ | nouveau vs nvidia — see risks R3 |
| *(VM: QEMU)* | UEFI/BIOS | virtio | ⏳ | primary dev target |

## USB / real-media checks (Phase 3+)

- Flash with `dd`/balenaEtcher/caligula; boot on real hardware (not just QEMU).
- Persistence partition creation helper: run it, boot the persistent entry, verify `meta.json` and overlay writes.
- Ventoy: ISO-as-file boot; persistence per whatever Phase 3 validates.
- Re-plug on a different port/machine: discovery must be label-based.

## CI (Phase 4)

- `.github/workflows/build-iso.yml` mirrors upstream's `nightly-build.yml` pattern: privileged nested Docker on an Ubuntu runner, artifact upload.
- CI proves *buildability*, not hardware compatibility. Keep unit tests + a build + (if feasible) a headless boot smoke in CI; keep QEMU desktop checks local.

## Repository hygiene

- **Keep device-specific paths out of the tree.** Build directories belong in a git-ignored `.env` (see [Build directory redirection](#build-directory-redirection)); docs use `$HOME/omarchy-build` placeholders so a fresh clone runs with the upstream defaults and never sees another machine's paths.
- **History scrub (2026-09-28).** An earlier revision committed an absolute host build path (a `/media/…` directory) in `AGENTS.md` and this file. It was rewritten out of history with `git filter-repo`, mapping the old path prefix to `$HOME/omarchy-build`:

  ```bash
  pacman -S git-filter-repo            # one-off host dependency; not needed to build
  git filter-repo --force --replace-text \
    <(printf '%s==>$HOME/omarchy-build\n' "$OLD_BUILD_PREFIX")
  # filter-repo drops remotes; re-add and force-push the fork branch:
  git remote add origin   <origin-url>
  git remote add upstream https://github.com/omacom/omarchy-iso.git
  git push --force-with-lease origin live/quattro
  ```

  Only fork commits that carried the string changed hash; upstream commits are byte-identical, so `main` still tracks `upstream/quattro` and future rebases keep working.

## What we deliberately don't test

- Exhaustive GPU/game compatibility — out of scope for v1 (documented in `PLAN.md` §2).
- Secure Boot boot — not supported (same as upstream).
- x86 32-bit, aarch64 — out of scope.
