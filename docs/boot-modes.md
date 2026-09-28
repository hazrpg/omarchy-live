# Boot modes

Design and status for the three ways to use the live ISO. The mode plumbing, menu and launcher are implemented (Phase 2); QEMU validation of the new menu entries is tracked in `TODO.md`.

## Mode selection

A single kernel parameter selects behaviour:

- `omarchy.mode=desktop` — **default** on live builds; boots the Omarchy desktop.
- `omarchy.mode=installer` — the stock upstream flow (configurator → dashboard → orchestrator). Behaviour must be byte-for-byte the upstream path where possible.
- No parameter → desktop (live builds) so any firmware that ignores our menu still lands in the right place.

`/root/.automated_script.sh` (tty1 entry) is a small dispatcher: it parses `omarchy.mode`, then either runs the upstream installer body (verbatim) or reports that the desktop is starting. The gate lives in one clearly-marked block at the top of the script; everything below it is untouched upstream code.

Two extra bits make the three paths behave:

- **In-session launcher**: `omarchy-live-install` sets `OMARCHY_LIVE_INSTALL=1`, which tells the same script to skip the tty1 guard and the desktop default and run the installer from the desktop terminal.
- **Display manager guard**: `omarchy-live-session.service` starts SDDM (via `systemctl start sddm.service`) when not in installer mode. SDDM is intentionally not enabled as the global `display-manager.service`: that alias pulls SDDM into the graphical target, and its `Conflicts=getty@tty1.service` then stops the tty1 root autologin even when SDDM itself is conditioned out — which left installer mode with a black screen and no installer (QEMU, 2026-09-27). Keeping SDDM out of the transaction in installer mode leaves tty1 to the stock installer.

## Menu design (implemented)

| # | Entry | Param | Notes |
| --- | --- | --- | --- |
| 1 | **Omarchy Live — Desktop** (default) | `omarchy.mode=desktop` | Ephemeral |
| 2 | **Omarchy Installer** | `omarchy.mode=installer` | Upstream wizard/installer |
| 3 | **Omarchy Installer (speech)** | `omarchy.mode=installer accessibility=on` | Preserve upstream accessibility entry |
| 4 | **Omarchy Live — Desktop (persistent)** | `omarchy.mode=desktop omarchy.persist=auto` | Only on `--persistence=partition` builds; overlay lands on `LABEL=OMARCHY-PERSIST` |
| 5 | *(optional)* **Desktop (copy to RAM)** | `… copytoram=y` | Plenty-of-RAM machines; faster after load |

The stock boot configs (`configs/grub/`, `configs/syslinux/`, `configs/efiboot/`) are **not modified** — a stock build still boots straight to the installer as upstream does. The live menu is an override layer under `configs-live/` (same paths), applied only when `build-iso.sh` runs with `OMARCHY_ISO_LIVE=1`:

- GRUB (UEFI): `configs-live/grub/grub.cfg` + `configs-live/grub/loopback.cfg` — a visible 15 s menu, desktop default
- syslinux (BIOS): `configs-live/syslinux/*.cfg` — desktop default, installer + speech labels
- EFI loader entries: `configs-live/efiboot/loader/entries/*` — kept in sync even though the current profiledef uses `uefi.grub`

`%INSTALL_DIR%`, `%ARCHISO_UUID%` and `%ARCH%` placeholders are preserved so archiso substitutes them normally.

## Desktop mode flow

1. archiso boots squashfs + overlay (upstream mechanics).
2. systemd starts; SDDM is enabled with autologin for the `live` user.
3. Session `hyprland-uwsm.desktop` starts (mirrors upstream's installed-system autologin config; upstream writes `/etc/sddm.conf.d/autologin.conf`).
4. Hyprland + omarchy-shell come up exactly as on an installed system (bar, keybinds, theme switching, terminal, agent setup).
5. First-run onboarding that assumes an installed machine should be suppressed or adapted (e.g. "set up your agent" may still be desirable; update prompts must not fight the read-only/squashfs root).

Open items:

- **Live user policy (decided, Phase 1 close-out):** the `live` user has no password and `NOPASSWD: ALL` sudo, scoped to the ephemeral live session. Necessary for install-from-live, package experiments and persistence setup; the tradeoff is documented for users. Persistence builds (Phase 3) may revisit this.
- **Welcome card (implemented 2026-09-27; animated like the installer/screensaver):** `omarchy-live-welcome` opens on first login (from `/etc/xdg/autostart/omarchy-live-welcome.desktop`) in a **compact, centred floating `foot` window**. It mirrors the Omarchy installer greeter — the green `OMARCHY` wordmark plus a small right-aligned `LIVE` subtitle (`logo.txt` + an embedded subtitle, drawn together via `gum style --foreground 2`) and the "Beautiful, Fun & Agentic Linux by DHH" tagline — and **animates the whole wordmark with `ttfx`**. The effect is **random per boot** (installer-style `colorshift` included): a one-shot effect plays and then a new random one starts, screensaver-style, and the whole card is repainted after each effect and on **`e`** (which cycles effects) so the menu is never left broken. Below the logo: a dimmed note — "Omarchy Live by hazrpg - unofficial, ephemeral; nothing is saved unless you install" — and a menu: **1** Install Omarchy / **2** Keep exploring (temporary session) / **3** Show keyboard shortcuts / **4** Remove "Welcome Menu" from the Super menu. A specific effect can be pinned without a rebuild via `start.sh` (QEMU `fw_cfg` `opt/omarchy/welcome_effect`) or `OMARCHY_LIVE_WELCOME_EFFECT`. Choosing install opens the stock installer in its own terminal window, not the card window: the command is detached into its own transient user unit (`systemd-run --user --collect`, with a `KillMode=process` drop-in on the card's autostart unit) so the card's own teardown can't kill it. Only a **lone** Escape closes the card (escape *sequences*, e.g. arrow/numpad keys, are ignored). Shows once per boot (once ever on a partition-persistence build). See also the Super-menu entry in the live-session section below.
- **Super-menu entry (implemented 2026-09-27):** the live desktop adds **Welcome Menu** under **Learn** in the Super menu, so the card can be reopened without a terminal. It is a **user extension** (`~/.config/omarchy/extensions/omarchy-menu.jsonc`, written at build time in `omarchy-live-provision`), so it is **live-only** — an installed system gets vanilla packages. It runs `omarchy-live-welcome --launch --force`. The card's option **4** writes `~/.local/state/omarchy/live-welcome-removed`, which the menu item's `when` checks to hide it (and which survives on a `--persistence` build). Validated in QEMU 2026-09-28: `Super+Space` → type `welcome` → **Welcome Menu** (under **Learn**) → Enter reopens the card (evidence `docs/images/live-session/super-menu.png`).
- Ensure `omarchy-update`-style flows degrade gracefully on read-only media (detect squashfs root, message instead of failure).

## Installer mode flow

Unchanged upstream: `.automated_script.sh` → cidata autoinstall check → configurator wizard → dashboard → `omarchy-iso-install` orchestrator → reboot prompt. Our only change is the dispatcher in front of it. Regression test: upstream's `./bin/omarchy-iso-test` acceptance harness must still pass.

## Install-from-live flow

Goal: from a running live desktop, install Omarchy to an internal disk without rebooting.

Implemented (Phase 2):

- `omarchy-live-install` — CLI in `/usr/local/bin`, plus `omarchy-live-install.desktop` so it appears in application launchers — runs `foot -e omarchy-live-install`.
- It re-runs the **stock** configurator → dashboard → orchestrator end to end (`/root/.automated_script.sh` with `OMARCHY_LIVE_INSTALL=1`); nothing is reimplemented. `sudo` is passwordless for the live user.
- If not root it re-execs itself under `sudo`; the wizard then runs in the terminal exactly as it does on tty1.

Install-target guard: the stock configurator **already excludes the boot medium** — `disk_form()` resolves `/run/archiso/bootmnt` up to its whole disk (`get_root_disk`) and filters that device out of the picker, so a normally `dd`'d USB is never offered as a target. Hardening the loop/loopback case (Ventoy file boot) is folded into the Phase 3 Ventoy work.

Post-install reboot choice (implemented and validated 2026-09-27): when `OMARCHY_LIVE_INSTALL=1` the dashboard's finish screen offers **Keep exploring** (default) / **Reboot now** via `gum choose`, instead of the stock single "Reboot Now" confirm. Choosing to stay exits the installer and leaves the live session running; the tty1 installer entry keeps the upstream prompt unchanged.

Still to verify:

- SDDM/logind vs. the installer's partitioning steps; logind's reaction to the installer unmounting devices; offline mirror availability from the squashfs during install.

Design intent (unchanged): reuse the stock installer UI paid once at boot, keep the live session alive afterwards, and never let the user wipe the running medium by accident.

## Edge cases

| Case | Expected behaviour |
| --- | --- |
| No display / headless | Desktop mode fails to start a GPU session → log it and drop to a root shell or VT with a clear message; installer mode still reachable from the menu |
| Low RAM (2–4 GB) | Ephemeral overlay is RAM-backed; document minimums; `cow_spacesize=` can cap; consider warning when `MemTotal` is small |
| NVIDIA/Apple GPU | Desktop must at least come up (nouveau/fallback); document degraded acceleration; see risk R3/R4 in `PLAN.md` |
| Multi-monitor / unusual keyboards | Inherit upstream behaviour; note Omarchy's super-key-heavy bindings in the README (one of the original live-ISO motivators was VM super-key conflicts) |
| VM | Should work under virtio-gpu and QXL; QEMU is the primary dev loop |
| Persistence build without a persistence device | `omarchy.persist=auto` finds nothing → boot ephemeral with a notice |
| Secure Boot enabled | Same as upstream: fails to boot unsigned media; documented requirement |
