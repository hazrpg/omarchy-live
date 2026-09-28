# Plan: Omarchy Live — an unofficial live CD/USB for Omarchy

**Status:** pre-implementation (docs established) · **Started:** 2026-09-27 · **Owner:** hazlabs

## 1. Goal

Produce a **live ISO** for Omarchy: boot a fully working Omarchy desktop (Hyprland + omarchy-shell) from USB/optical media **without installing**, with an option to install afterwards. Ship it as an unofficial community fork of the official ISO builder.

### Success criteria

1. A single ISO that boots to a **working, ephemeral Omarchy desktop** on real hardware (UEFI + BIOS) and in VMs.
2. The **stock installer flow remains available and unmodified** — from the boot menu and from inside the live session.
3. **Persistence** (partition and Ventoy styles) available on builds configured for it; ephemeral by default.
4. Reproducible local builds and a GitHub Actions workflow that builds release ISOs.
5. Clear "unofficial community project" labelling everywhere — no trademark confusion.

## 2. Non-goals

- Not a replacement for the official installer ISO; not an official product; no implied endorsement.
- Not aiming for full GPU parity on all hardware in v1 (NVIDIA/Apple T2 have known constraints — see risks).
- No aarch64 in v1 (upstream itself only has a plan for it).
- No guarantee that live-session changes can be turned into an installed system ("persist to disk" style) — v1 installs fresh via the normal installer.
- Not a rescue/forensics distro — though a live shell comes for free.

## 3. Key findings (research summary)

Full notes with sources: [docs/upstream-research.md](docs/upstream-research.md).

- **The ISO is built in a separate repo.** `omacom/omarchy-iso` (not `omacom/omarchy`) builds the official ISO via `archiso` (`mkarchiso`) seeded from Arch's `releng` profile, inside a **privileged `archlinux:latest` Docker container**. Output lands in `release/`. → **Our fork target is `omacom/omarchy-iso`, branch `quattro`.**
- **The official ISO is already a live-boot environment — just not a desktop one.** archiso boots a squashfs `airootfs` with an overlay. Upstream's live root ships only the installer + an offline package mirror; the desktop is assembled **on disk** by the installer (pacstrap + chroot setup + `omarchy-setup-user`). → A live desktop means **adding the desktop into the live root and starting a session**, not inventing a new image format.
- **User provisioning is chrootable.** Upstream already runs system setup "in the chroot" during install, so provisioning outside a booted system is a proven pattern for most steps. Boot-time-only pieces (bootloader, LUKS, snapshots) get skipped in live mode.
- **Precedents exist.** ArchBang wired Omarchy into a live ISO; `omarchy-deck-iso` proves deep, rebasable forks of `omarchy-iso`; `tahayvr/omarchyiso` and `stevepresley/omarchy-advanced-iso` prove the fork/extension workflow. No one has shipped an Omarchy live desktop ISO yet, but all the load-bearing parts have been demonstrated separately.
- **Upstream won't build this themselves.** Issue #2408 → Discussion #4442 (49 👍): "commit or don't"; Mac/Windows get `try-omarchy` VMs, Linux users are told the installer ISO is the way in.

## 4. Decisions (locked)

From the scoping session:

| # | Question | Decision |
| --- | --- | --- |
| 1 | Boot behaviour | **Desktop by default** ("try it"), **installer option in the boot menu**, and **install-from-live** launcher inside the session |
| 2 | Persistence | Support **all three** (ephemeral, partition, Ventoy) selectable at **ISO build time** |
| 3 | Repo strategy | **Local worktree now**, local builds; an upstream-ready **GitHub Actions build workflow** included for later push |
| 4 | Build host | **Linux + Docker** |
| 5 | Upstream base | Builder tracks `upstream/quattro` tip; packages track the **stable** channel (= current release, 4.0.4). Upstream has no tags to pin to and the only post-release delta is a cosmetic installer commit — revisit if upstream starts tagging (see `docs/upstream-research.md` → "Release vs nightly") |

Working title: **Omarchy Live**. Proposed ISO naming: `omarchy-live-YYYY.MM.DD-x86_64[-<persistence>].iso`, label `OMARCHY_LIVE_YYYYMM`. Open question: final public name/repo name before first release (Phase 5).

## 5. Architecture at a glance

```
upstream:  omacom/omarchy-iso  ──fork──▶  this repo
              │                             │
              │ build-iso.sh (Docker)       │ + live packages in airootfs
              ▼                             ▼
        archiso releng seed          archiso releng seed (+ live additions)
              │                             │
              ▼                             ▼
        mkarchiso ──▶ omarchy-*.iso   mkarchiso ──▶ omarchy-live-*.iso
              │                             │
              ▼                             ▼
        live root = installer         live root = Omarchy desktop
        boots to configurator         boots to SDDM autologin → Hyprland
                                      (menu also offers stock installer path)
```

Details in [docs/architecture.md](docs/architecture.md).

## 6. Phases

### Phase 0 — Baseline & environment

**Goal:** a known-good stock build and a safe place to iterate.

Tasks:
- [x] Establish the fork: `main` now sits on `upstream/quattro` + our project commits.
- [x] Add `upstream` remote; sync workflow documented (`AGENTS.md`).
- [x] Solve build storage: heavy dirs redirected to an external SSD (`cache/`, `work/`, `out/`) via `OMARCHY_ISO_CACHE_DIR` / `OMARCHY_ISO_WORK_DIR` / `OMARCHY_ISO_OUT_DIR` (patched into `bin/omarchy-iso-make`, defaults unchanged). Docker's own layer still needs ~10 GB free on the Docker filesystem.
- [x] Build the stock ISO with redirected dirs: 6.21 GB, 8m25s, 13 GB work dir / 4.4 GB cache on the external SSD.
- [x] Boot it in QEMU: UEFI greeter in <45 s, Return → configurator wizard; unit suite green via the Arch-container runner.
- [x] Record disk/time/artifacts in `docs/testing.md`.

**Acceptance:** ✅ met 2026-09-27. Also found and fixed (fork-level) the upstream `apple-bcm-firmware` rename that has broken upstream nightly builds since ~Sep 17 — see `docs/upstream-research.md`.

### Phase 1 — Spike: Omarchy desktop in the live root (highest risk)

**Goal:** prove a bootable live Omarchy desktop before building any polish.

Approach candidates (spike picks one; all documented in [docs/architecture.md](docs/architecture.md#provisioning-options)):
- **A. Pre-bake at build time** — install desktop packages into `airootfs` and run chroot-style provisioning during the ISO build (mirrors upstream's chroot install).
- **B. Provision at first live boot** — systemd oneshot creates the live user and applies configs into the writable overlay before SDDM starts.
- **C. Hybrid** — system/packages baked at build time, user provisioning at boot.

Tasks:
- [ ] Add desktop packages (`omarchy`, `omarchy-settings`, `omarchy-nvim`, deps) to the live root package list.
- [ ] Create the `live` user; enable SDDM autologin to `hyprland-uwsm.desktop` (mirror upstream's installed-system autologin config).
- [ ] Replace/extend `.automated_script.sh` with a mode dispatcher (`omarchy.mode=`) — installer mode must call the upstream path untouched.
- [ ] Boot in QEMU; iteratively fix session startup until the Omarchy desktop renders and core apps work.
- [ ] Document what provisioning steps had to be adapted/skipped (bootloader, snapshots, LUKS, etc.).

**Acceptance:** ✅ met 2026-09-27 — the live ISO boots in QEMU to the Omarchy desktop (SDDM autologin → Hyprland), with the bar/shell running, Super+Return opening foot and Super+Space opening the Omarchy Menu. Evidence: `docs/images/phase1/`. Remaining Phase 1 work: the Step 4 close-out decisions in `TODO.md`.

**Key risk:** `omarchy-setup-user`/system setup assuming a real installed system. Mitigation: adapt/skip, and fall back to boot-time provisioning (option B).

### Phase 2 — Boot modes & menu

**Goal:** one ISO, three paths: Desktop (default), Installer, Install-from-live.

Tasks:
- [x] `omarchy.mode=desktop|installer` kernel param wired through GRUB (UEFI) and syslinux (BIOS); efiboot entries kept in sync.
- [x] Menu entries + help text added as **live-only overrides under `configs-live/`** (stock boot configs stay byte-identical to upstream), defaulting to the desktop.
- [x] In-session `omarchy-live-install` launcher (CLI + `.desktop`) runs the stock configurator/orchestrator inside a terminal (validated in QEMU).
- [x] Install-target guard: the stock configurator already excludes the boot medium (`disk_form`/`get_root_disk`); Ventoy/loop hardening tracked under Phase 3.
- [x] Post-install reboot choice for install-from-live ("Keep exploring" / "Reboot now"): implemented and validated in QEMU (`test/live.d/install_from_live_reboot.py`).
- [x] QEMU validation of both menu entries on a Phase 2 build (desktop → desktop; installer → installer welcome).
- [x] Installer-mode regression: `./bin/omarchy-iso-test` passes on the live ISO (Installer entry; full wizard + acceptance suite) — run in an Arch container, see `docs/testing.md`.
- [x] First-login **welcome card** (`omarchy-live-welcome`, XDG autostart): installer-greeter styling (green OMARCHY wordmark + small `LIVE` subtitle + DHH tagline) animated by `ttfx`, with Install / Keep exploring / Keyboard shortcuts / Remove-from-menu; plus a Super-menu entry to reopen it. Implemented and validated 2026-09-27 (`test/live.d/welcome_card.py` PASS; menu reopen confirmed in QEMU). Effect selectable via `start.sh` (QEMU `fw_cfg`) or `e`.

**Acceptance:** all three paths verified in QEMU; installer regression suite passes. ✅ met 2026-09-27.

### Phase 3 — Persistence

**Goal:** ephemeral by default; build-time selection enables persistence.

Tasks:
- [x] `--persistence=none|partition|ventoy` build flag; boot entries and initramfs/systemd support only present on enabled builds.
- [x] Partition mode: labelled persistence partition (`OMARCHY-PERSIST`) or file-hosted ext4; overlay upper/work on it; helper to add the partition after flashing. **Validated in QEMU 2026-09-27** (marker survives reboot; ephemeral entry isolated on tmpfs).
- [ ] Ventoy mode: validate running as ISO-on-Ventoy and using a Ventoy-exposed persistence device; document exactly what works.
- [x] Persistence tests: marker file survives reboot; absent on ephemeral builds; ISO-version change behaviour documented. (QEMU; real-hardware pending.)
- [x] Security note: persistence is unencrypted by default (stretch: LUKS-backed).

**Acceptance:** a file written in a persistent session reappears after reboot; ephemeral build drops it; both verified in QEMU ✅ (2026-09-27); Ventoy path verified on real USB ⏳.

### Phase 4 — CI & release tooling

**Goal:** build ISOs without a local Docker host; prepare for GitHub.

Tasks:
- [x] `.github/workflows/build-iso.yml` modelled on upstream's `nightly-build.yml` (privileged nested Docker on an Ubuntu runner): `workflow_dispatch` inputs for variant (live/stock) and persistence; a unit-suite gate; ISO + `SHA256SUMS` artifact upload. *Implemented; first CI run pending (cannot be exercised without pushing to GitHub).*
- [ ] Release flow: versioning, checksums; signing optional (upstream uses 1Password — decide our own policy). (Checksums are generated in the workflow; versioning/signing still open.)
- [ ] Cache strategy for the offline mirror to keep CI builds tolerable.
- [ ] README badge/status once green.

**Acceptance:** workflow produces a bootable live ISO artifact from a clean checkout. (Steps mirror the locally-validated build; needs a live CI run to confirm.)

### Phase 5 — Hardening, hardware matrix, docs

**Goal:** something you'd hand to a stranger.

Tasks:
- [ ] Hardware matrix runs: T2 Mac, generic laptop (Intel/AMD), NVIDIA desktop, VM (virtio-gpu), BIOS + UEFI. Record results in `docs/testing.md`.
- [ ] Decide keyboard/kernel questions: stock `linux` vs `linux-t2` (upstream live boots `linux-t2`; a general live ISO may want stock as default with T2 as an option).
- [ ] ISO size measurement + trimming pass (live root + offline mirror are heavy; decide what the live build can drop).
- [ ] Branding/metadata audit per `docs/branding-legal.md`.
- [ ] User-facing docs: flashing, persistence setup, troubleshooting, FAQ.

**Acceptance:** test matrix documented; ISO labelled/attributed correctly; a fresh user can follow the README to flash and boot.

### Phase 6 — Stretch

- Encrypted persistence; "install to disk from live including my changes"; aarch64 (align with upstream's `plans/aarch64-support.md`); live snapshot/rollback; upstream contribution attempts where additive.

## 7. Risk register

| # | Risk | Likelihood | Impact | Mitigation | Phase |
| --- | --- | --- | --- | --- | --- |
| R1 | Omarchy provisioning assumes a real install (LUKS/btrfs/bootloader/user) and resists chroot/live adaptation | High | High | Multiple provisioning options (pre-bake → boot-time → hybrid); skip boot-only steps; document deltas | 1 |
| R2 | Perf/size: desktop in squeeze + offline mirror makes a very large ISO (deck ISO hit ~7.4 GB) | High | Medium | Build-time variant trims; measure early; drop/trim mirror for pure-live builds | 1–5 |
| R3 | NVIDIA/GPU on live media (no "install-time" driver selection) | Medium | High | Ship nouveau-capable fallback; document; optionally add nvidia entries later; test matrix | 1, 5 |
| R4 | Kernel choice: live boots `linux-t2` today; not ideal for all hardware | Medium | Medium | Evaluate stock `linux` as default live kernel with `linux-t2` as a menu option | 1, 5 |
| R5 | Persistence is not natively supported by archiso | Medium | Medium | Custom initramfs hook/systemd unit; label-based discovery; validate early; keep ephemeral default | 3 |
| R6 | Upstream drift makes rebases painful | Medium | Medium | Small diff, new-file-first policy, "files we modify" list, stock-build smoke after every rebase | continuous |
| R7 | Trademark/branding complaints | Low | High | Strict unofficial labelling, no upstream logos in metadata, attribution, review `docs/branding-legal.md` before release | 5 |
| R8 | Build host disk: work dir lives in Docker storage on a nearly-full `/` | Certain | High | **Mitigated in Phase 0**: cache/work/out redirected to external SSD via `OMARCHY_ISO_*_DIR` env vars; work dir cleaned in-container; residual Docker-layer usage ~10 GB transient | 0 |
| R9 | Secure Boot: upstream requires it off for install; live is unsigned too | High | Low | Document requirement; same expectation as upstream, no worse | 5 |

## 8. Open questions

| Question | Resolve in |
| --- | --- |
| Public name + repo slug (working title: Omarchy Live) | Phase 5 (before first release) |
| Live kernel default: `linux-t2` vs stock `linux` | Phase 5 (keep `linux-t2` meanwhile) |
| Pre-bake vs boot-time provisioning (or hybrid) | ✅ resolved Phase 1: Option A (build-time pre-bake) |
| Exact `--live`/`--persistence` flag surface | Phase 2 (`--live` done); Phase 3 (`--persistence`) |
| Live user policy: passwordless sudo scope, password, SSH defaults | ✅ resolved Phase 1: no password, NOPASSWD sudo, ephemeral scope |
| Does "install from live" keep the session alive after install? UX for reboot | Phase 2 (launcher done; guard + reboot choice pending) |
| What exactly Ventoy can persist for an Arch-based ISO | Phase 3 |
| Signing policy for our releases (upstream uses 1Password vault) | Phase 4 |
| ISO size budget / what to trim | Phase 3 |

## 9. Milestones

| Milestone | Definition | Phase | Status |
| --- | --- | --- | --- |
| M0 | Docs scaffolding complete (this repo) | — | ✅ |
| M1 | Stock ISO builds + boots locally | 0 | ✅ 2026-09-27 |
| M2 | Live desktop boots in QEMU | 1 | ✅ 2026-09-27 |
| M3 | Three boot paths on one ISO | 2 | ✅ 2026-09-27 |
| M4 | Persistence (partition + Ventoy) validated | 3 | ⏳ partition ✅ 2026-09-27; Ventoy pending |
| M5 | CI builds a live ISO artifact | 4 | 🚧 workflow added; first CI run pending |
| M6 | First public test ISO (unofficial release post) | 5 | ⏳ |

## 10. Immediate next actions

1. ✅ Phase 0 complete (2026-09-27): fork established, build storage solved, stock ISO built (6.21 GB, 8m25s) and boot-verified in QEMU (greeter → configurator); unit suite green via the Arch-container runner. Measurements in `docs/testing.md`.
2. ✅ Phase 1 complete (2026-09-27): the live ISO boots in QEMU to the Omarchy desktop; close-out decisions recorded in `TODO.md` Step 4. Evidence in `docs/images/phase1/`.
3. ✅ Phase 2 core complete (2026-09-27): `omarchy.mode` boot menu (live-only overrides) and the install-from-live launcher are validated in QEMU; all three boot paths work. Follow-ups: install-target guard, post-install reboot choice, `omarchy-iso-test` regression.
4. ✅ Phase 3 partition mode complete (2026-09-27): persistent entry lands the overlay on the labelled ext4 disk, marker survives reboot, ephemeral entry stays on tmpfs. Evidence in `docs/images/phase3/`. Remaining: Ventoy mode + real-hardware persistence check.
