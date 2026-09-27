# test/live.d — live-ISO QEMU tests

End-to-end tests that boot a **built live ISO** in QEMU and drive it the way a
user would, asserting live-specific behaviour. They are Python (stdlib only),
sharing `lib_qemu.py`; they mirror the approach of `bin/omarchy-iso-test`
(QMP screendumps + OCR + virtual keystrokes) but target the live modes.

| Script | What it proves |
| --- | --- |
| [`install_from_live_reboot.py`](install_from_live_reboot.py) | `omarchy-live-install` runs the stock wizard from a live session and the finish screen offers **Keep exploring / Reboot now** (not the upstream single "Reboot Now") |
| [`persistence_matrix.py`](persistence_matrix.py) | On a `--persistence=partition` ISO: the persistent entry puts the overlay on the `OMARCHY-PERSIST` disk and a marker survives a reboot, while the plain entry stays on tmpfs and never sees it |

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
  "magick ppm:- -colorspace gray -negate -resize 150% png:- | tesseract stdin - --psm 6 2>/dev/null"'
```

### Environment reference

| Variable | Default | Purpose |
| --- | --- | --- |
| `OMARCHY_LIVE_OCR` | host `magick` + `tesseract` | OCR command; reads PPM on stdin, writes text on stdout |
| `OMARCHY_LIVE_DISPLAY` | `none` | QEMU display backend (`none`, `gtk`, `sdl`) |
| `OMARCHY_LIVE_MEMORY` | `8192` | VM RAM (MB) |
| `OMARCHY_LIVE_OVMF_CODE` / `_VARS` | auto-detected | OVMF firmware paths |
| `OMARCHY_ISO_OUT_DIR` | `<repo>/release` | Where to find ISOs |

## Notes

- VMs are **daemonized** (`-daemonize`) — a non-daemonized graphical QEMU exits
  abruptly on this host.
- Screenshots and serial/QEMU logs land under `test-runs/live-<name>/`
  (git-ignored), one directory per boot for the persistence matrix.
- `install_from_live_reboot.py` drives the wizard from a **console TTY**
  (Ctrl+Alt+F2 → `root` → `omarchy-live-install`) rather than the desktop's foot
  window, because full-screen console text OCRs far more reliably than a small
  GUI window. It selects **English (UK)** at the keyboard step.
- Each script exits non-zero on failure.
