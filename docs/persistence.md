# Persistence

Support for keeping changes across reboots, in three modes, chosen **at ISO build time** (per the project decisions in `PLAN.md`). Ephemeral is always the baseline.

> Status: **partition mode implemented and validated in QEMU 2026-09-27** (build flag, discovery hook, boot entry, marker survives reboot). Ventoy remains design-only. Phase 3 owns this document.

## Modes

| Mode | Build flag (proposed) | Behaviour | Boot entry |
| --- | --- | --- | --- |
| **Ephemeral** | `--persistence=none` (default) | Writes go to a RAM-backed overlay; lost at power-off | Desktop |
| **Partition** | `--persistence=partition` | A labelled partition on the USB (or a file on one) is used as the overlay upper/work | Desktop (persistent) |
| **Ventoy** | `--persistence=ventoy` | ISO runs as a file on a Ventoy stick; persistence is a Ventoy-managed data file/partition the live system discovers | Desktop (persistent) |

The build flag controls (a) whether persistent boot entries exist, (b) whether the initramfs/systemd persistence support is included, and (c) documentation of the required USB layout. A `none` build must not contain dead persistence machinery.

## Mechanism

archiso gives us a read-only squashfs root plus a writable **overlayfs**. By default its `upperdir`/`workdir` live on tmpfs (`cow_spacesize=` caps it). Persistence = put them on a real filesystem instead.

**archiso already supports this.** Its `archiso` initcpio hook accepts `cow_device`/`cow_label`: when set, it mounts the device at `/run/archiso/cowspace` and points the overlay at `<device>/${cow_directory}` (default `persistent_<isolabel>/<arch>`). We build on that rather than writing overlay plumbing:

- `configs-live-persist/airootfs/usr/lib/initcpio/hooks/omarchy-persist` runs immediately after `archiso` (HOOKS order) and, only when the boot entry passes `omarchy.persist=auto`, resolves `LABEL=OMARCHY-PERSIST` and sets `cow_device`/`cow_persistent`. Hooks run in order in one initramfs shell, so it sees and overrides archiso's parsed variables.
- If no such filesystem exists it prints a notice and leaves the tmpfs overlay in place — **boots ephemeral instead of dropping to an initramfs shell**, which is what a bare `cow_label=` would do.
- `build-iso.sh` installs this hook and injects the persistent menu entry **only on persistence builds**; ephemeral builds contain no persistence machinery.

Boot parameter: `omarchy.persist=auto` on the persistent entry; absent (every other entry) = ephemeral. An explicit `cow_device=`/`cow_label=` on the command line still wins.

## Partition mode

### Layout problem

Writing an ISO with `dd` to a device consumes the whole device (the hybrid image). To have a persistence partition you must either:

- **Add the partition after flashing** with a helper (proposed: `bin/omarchy-live-usb-persist /dev/sdX`) that uses the free space beyond the ISO's partitions (`sgdisk` create + `mkfs.ext4 -L OMARCHY-PERSIST`); or
- **Use a file-based scheme**: a second partition (e.g. exFAT, for cross-platform use) containing `omarchy-persist.img`, loop-mounted at boot.

Proposal for v1: both accepted — discovery order: partition label `OMARCHY-PERSIST` → file `/omarchy-persist.img` on any mounted FAT/exFAT partition → none (ephemeral with notice).

A device formatted ext4 and labelled `OMARCHY-PERSIST` (created by `bin/omarchy-live-usb-persist`) holds archiso's overlay directories:

```
/                        (ext4, LABEL=OMARCHY-PERSIST)
└── persistent_<isolabel>/
    └── <arch>/          e.g. persistent_OMARCHY_LIVE_202609/x86_64
        ├── upperdir/    # everything you changed: /home, /etc, /var, packages …
        └── workdir/     # overlay work dir (same filesystem)
```

ISO-version awareness comes from `<isolabel>` in the path: a different ISO label uses a different overlay directory, so a mismatched stick starts clean instead of mixing state. Deleting `persistent_<isolabel>/` resets persistence. A `meta.json` may be added later for explicit version messaging.

### Discovery

By filesystem label (not device path): labels survive re-plugging, Ventoy mapping, and multiple USB ports. `meta.json` records the ISO version so behaviour on mismatch can be defined instead of surprising users.

### Validated (QEMU, 2026-09-27)

Built `omarchy-2026.09.27-x86_64-quattro-live-partition.iso` (8.0 GB) and booted it three times in QEMU with a second ext4 disk labelled `OMARCHY-PERSIST` attached:

| Boot | Entry | `findmnt /run/archiso/cowspace` | marker (`/home/live/omarchy-persist-test`) |
| --- | --- | --- | --- |
| 1 | Desktop (persistent) | `/dev/vda` **ext4** | created |
| 2 | Desktop (persistent) | `/dev/vda` **ext4** | **survived the reboot** |
| 3 | Desktop (ephemeral) | `cowspace` **tmpfs** | absent (correctly isolated) |

`/dev/disk/by-label/OMARCHY-PERSIST` resolved to the second disk on the persistent boots, and the discovery hook never dropped to an initramfs shell. Full recipe and evidence frames in [docs/testing.md](testing.md#phase-3--partition-persistence-2026-09-27).

## Ventoy mode

Ventoy boots the ISO as a file from an exFAT partition. For persistence, Ventoy can expose a persistence data file/partition, but **support is distro-specific** — an Arch-based ISO is not on Ventoy's blessed list. Because our discovery is label-based, the plan is:

1. Document a Ventoy persistence file/partition carrying the `OMARCHY-PERSIST` filesystem.
2. Verify what Ventoy actually exposes to the booted ISO (block device vs file) and adapt discovery (loop-mount a file if needed).
3. If Ventoy cannot present anything usable, document Ventoy as *boot-only* (ephemeral) and keep partition mode for persistence. This is an explicit Phase 3 validation item, not an assumption.

Also verify plain "ISO as a file" booting on Ventoy works at all with the live ISO (hybrid ISO + Ventoy quirks).

## What persists, and what that means

Default: **full root upper** — `/home`, `/etc`, `/var`, installed packages, everything the live session writes. That is the most intuitive behaviour ("it's my OS on a stick") and matches common live-distro persistence.

Consequences to document and test:

- **Package updates vs. ISO snapshots**: a persistent volume carries state from wherever it was last used; mixing distro updates with a stale base squashfs is how "persistent live" setups break. Mitigation options for v1: record ISO version in `meta.json`, warn on mismatch, and keep an easy "reset persistence" path (delete `overlay/`).
- **Storage growth**: `overlay/` grows unbounded; document expected sizes and optionally warn when the partition is nearly full (and consider a `cow_spacesize`-style cap for ephemeral only).
- **Secrets**: the upperdir contains shell history, SSH keys, tokens, etc. — in plaintext. Document loudly. Stretch goal: LUKS-backed persistence partition unlocked at boot.
- **Privacy**: an ephemeral build leaves nothing on the host disk but does use RAM; switching machines with a persistent stick means carrying your session state — that's the point, but say it.

## Boot flow (persistent desktop)

```
firmware → boot entry (`omarchy.mode=desktop omarchy.persist=auto`)
   → archiso initramfs mounts squashfs
   → persistence discovery:
        found  → mount device → overlay upper/work on it → continue
        none   → tmpfs overlay + visible notice "persistence device not found"
   → systemd → SDDM autologin → desktop (writes land on the stick)
```

## Acceptance tests

- **Ephemeral**: create marker in `~/`; reboot; marker absent. RAM overlay sizing sane on a 4 GB VM.
- **Partition**: flash + add partition → boot persistent entry → marker survives reboot; second reboot keeps it; `meta.json` written; non-persistent entry on the **same build** still drops changes.
- **Reset**: deleting `overlay/` restores a clean live session.
- **ISO mismatch warning**: boot with `meta.json` version older than the ISO → user-visible, non-fatal notice.
- **Ventoy**: boot ISO as file (ephemeral) on real hardware; then the persistence variant per whatever Phase 3 validated — or explicitly document as unsupported.
- **No device present**: persistent entry on a stick without the partition → boots ephemeral with a notice, not a hang.

## Open questions

- Initramfs hook vs systemd remount (or both, with hook preferred).
- File-based persistence on exFAT: loop device + ext4 image (works cross-platform) vs dedicated partition (simpler, Linux-only). v1 proposal: partition preferred, file accepted.
- Whether to persist `/var/cache` and package DBs at all (updates on a stick) or exclude volatile paths to shrink growth.
- Encryption (LUKS) — stretch, but design the discovery layer so it can slot in.
