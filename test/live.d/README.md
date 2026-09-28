# test/live.d — live-ISO QEMU tests

End-to-end tests that boot a **built live ISO** in QEMU and drive it the way a
user would, asserting live-specific behaviour. They are Python (stdlib only),
sharing `lib_qemu.py`; they mirror the approach of `bin/omarchy-iso-test`
(QMP screendumps + OCR + virtual keystrokes) but target the live modes.

| Script | What it proves |
| --- | --- |
| [`install_from_live_reboot.py`](install_from_live_reboot.py) | From the **running desktop** (Super+Return → `omarchy-live-install`), the stock wizard completes and the finish screen offers **Keep exploring / Reboot now** (not the upstream single "Reboot Now"). The realistic user path. |
| [`install_from_live_via_tty_reboot.py`](install_from_live_via_tty_reboot.py) | The same assertion, driven from a **console TTY** (Ctrl+Alt+F2 → root → `omarchy-live-install`). Kept as the deterministic-OCR reference. |
| [`persistence_matrix.py`](persistence_matrix.py) | On a `--persistence=partition` ISO: the persistent entry puts the overlay on the `OMARCHY-PERSIST` disk and a marker survives a reboot, while the plain entry stays on tmpfs and never sees it |
| [`welcome_card.py`](welcome_card.py) | The first-login welcome card appears with its **Install Omarchy** action, and dismissing it leaves the desktop usable |

## Prerequisites

- Linux x86_64 with **KVM** and `qemu-system-x86_64` (QEMU 8+).
- **OVMF** (UEFI firmware). Arch: `edk2-ovmf`; Debian/Ubuntu: `ovmf`. Paths are
  auto-detected; override with `OMARCHY_LIVE_OVMF_CODE` / `OMARCHY_LIVE_OVMF_VARS`.
- **OCR**: `magick` + `tesseract` on the host, *or* delegate via `OMARCHY_LIVE_OCR`
  (see below). `mkfs.ext4` (e2fsprogs) for the persistence test.
- The ISO under test. Pass a path, or point `OMARCHY_ISO_OUT_DIR` at a directory
  of ISOs (`install_from_live_reboot.py` uses the newest; `persistence_matrix.py`
  looks for a `*-partition.iso`).

## Running

```bash
# Headless (default), host OCR:
test/live.d/install_from_live_reboot.py release/omarchy-live-*.iso
test/live.d/persistence_matrix.py release/omarchy-live-*-partition.iso

# Watch it in a QEMU window:
OMARCHY_LIVE_DISPLAY=gtk test/live.d/install_from_live_reboot.py
```

### OCR on a host without tesseract

The dev host for this project has Docker but no `tesseract`, so OCR is delegated
to the Arch container used for other tests. Frames are piped on stdin, so no
path translation is needed:

```bash
export OMARCHY_LIVE_OCR='docker exec -i omarchy-iso-test bash -c \
  "magick ppm:- -channel B -separate -negate -resize 200% png:- | tesseract stdin - --psm 11 2>/dev/null"'
```

(The default is the same preprocessing on the host. Isolating the blue channel
keeps Omarchy's blue/purple text — `Username:`, the `cheatsheet` notice — which a
grayscale conversion washes out; `--psm 6` also misses the field labels.)

### Environment reference

| Variable | Default | Purpose |
| --- | --- | --- |
| `OMARCHY_LIVE_OCR` | host `magick` + `tesseract` | OCR command; reads PPM on stdin, writes text on stdout |
| `OMARCHY_LIVE_DISPLAY` | `none` | QEMU display backend (`none`, `gtk`, `sdl`) |
| `OMARCHY_LIVE_MEMORY` | `8192` | VM RAM (MB) |
| `OMARCHY_LIVE_OVMF_CODE` / `_VARS` | auto-detected | OVMF firmware paths |
| `OMARCHY_ISO_OUT_DIR` | `<repo>/release` | Where to find ISOs |

Any of these can also be set in a git-ignored `.env` at the repo root (copy
`.env.example`); `lib_qemu.py` loads it automatically, and an explicit
environment variable still takes precedence over the file.

## Notes

- VMs are **daemonized** (`-daemonize`) — a non-daemonized graphical QEMU exits
  abruptly on this host.
- Artifacts land under `test-runs/live-<name>/` (git-ignored): `<tag>.ppm` frames,
  `qemu.log`, and **`ocr.log`** — every OCR read, timestamped with its frame tag, so
  a run can be watched live:
  ```bash
  tail -f test-runs/live-install-from-live/ocr.log
  ```
- Both install variants poll the screen (no fixed "wait until ready" sleeps):
  the desktop one opens a terminal (Super+Return) and runs `omarchy-live-install`;
  the tty one logs in on tty2. They select **English (UK)** at the keyboard step.
- **Keyboard layout for typing:** selecting UK only `loadkeys` a real console — the
  GUI session stays US. So the scripted `@` is **US Shift+2** on the desktop path
  and **UK Shift+`'`** on the tty path; `lib_qemu` maps it from the VM's `layout`
  attribute. Getting this wrong types a `"` and the review table reports
  `invalid data provided`.
- Each script exits non-zero on failure.
