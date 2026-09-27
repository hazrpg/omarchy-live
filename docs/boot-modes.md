# Boot modes

Design for the three ways to use the live ISO. Final naming/menu wording lands in Phase 2; this document is the contract.

## Mode selection

A single kernel parameter selects behaviour:

- `omarchy.mode=desktop` — **default** on live builds; boots the Omarchy desktop.
- `omarchy.mode=installer` — the stock upstream flow (configurator → dashboard → orchestrator). Behaviour must be byte-for-byte the upstream path where possible.
- No parameter → desktop (live builds) so any firmware that ignores our menu still lands in the right place.

`/root/.automated_script.sh` (tty1 entry) becomes a small dispatcher: parse `omarchy.mode`, then either `exec` the upstream script unchanged (installer) or start/bring up the desktop path (desktop). Keep the installer branch a verbatim call into upstream logic to preserve the no-regression rule in `AGENTS.md`.

## Menu design (proposal)

| # | Entry | Param | Notes |
| --- | --- | --- | --- |
| 1 | **Omarchy Live — Desktop** (default) | `omarchy.mode=desktop` | Ephemeral |
| 2 | **Omarchy Live — Desktop (persistent)** | `omarchy.mode=desktop omarchy.persist=auto` | Only on persistence-enabled builds |
| 3 | **Omarchy Installer** | `omarchy.mode=installer` | Upstream wizard/installer |
| 4 | **Omarchy Installer (speech)** | `omarchy.mode=installer accessibility=on` | Preserve upstream accessibility entry |
| 5 | *(optional)* **Desktop (copy to RAM)** | `… copytoram=y` | Machines with plenty of RAM; faster after load |

Implemented consistently across:

- GRUB (UEFI): `configs/grub/grub.cfg` + `configs/grub/loopback.cfg`
- syslinux (BIOS): `configs/syslinux/*.cfg`
- EFI loader entries: `configs/efiboot/loader/entries/*` (kept in sync even if unused by current profiledef)

Keep `%INSTALL_DIR%` and `%ARCHISO_UUID%` placeholders and any archiso template variables intact.

## Desktop mode flow

1. archiso boots squashfs + overlay (upstream mechanics).
2. systemd starts; SDDM is enabled with autologin for the `live` user.
3. Session `hyprland-uwsm.desktop` starts (mirrors upstream's installed-system autologin config; upstream writes `/etc/sddm.conf.d/autologin.conf`).
4. Hyprland + omarchy-shell come up exactly as on an installed system (bar, keybinds, theme switching, terminal, agent setup).
5. First-run onboarding that assumes an installed machine should be suppressed or adapted (e.g. "set up your agent" may still be desirable; update prompts must not fight the read-only/squashfs root).

Open items:

- Live user policy: passwordless sudo is required for a usable live session (installer, package experiments, persistence setup). Scope it to the live session (ephemeral builds) and document the tradeoff. Decide whether the user has a password at all (SDDM autologin means none is typed; `sudo` should not prompt for one).
- Whether to show a short "This is the Omarchy Live desktop — **Install** / **Continue**" welcome surface on first login.
- Ensure `omarchy-update`-style flows degrade gracefully on read-only media (detect squashfs root, message instead of failure).

## Installer mode flow

Unchanged upstream: `.automated_script.sh` → cidata autoinstall check → configurator wizard → dashboard → `omarchy-iso-install` orchestrator → reboot prompt. Our only change is the dispatcher in front of it. Regression test: upstream's `./bin/omarchy-iso-test` acceptance harness must still pass.

## Install-from-live flow

Goal: from a running live desktop, install Omarchy to an internal disk without rebooting.

Design:

- Launcher in the desktop menu (and a CLI, e.g. `omarchy-live-install`) that opens the installer UI in a terminal window. The installer is a gum/TUI application designed for tty1; running it inside a terminal emulator (foot) is the simplest path, with a fallback to switching to a free VT and running it there with a "come back to the session afterwards" hint.
- It should reuse the **stock** orchestrator/configurator end-to-end (same prompts, same crypto defaults), not a reimplementation.
- Guard: refuse to select the medium we booted from as the install target; warn loudly on any disk that looks like the live USB.
- After a successful install: offer "Reboot now" / "Keep exploring" instead of force-rebooting; the live session remains usable if the user declines.
- Known interactions to verify: SDDM/logind on the live session vs. the installer's partitioning steps; passing root privileges (sudo); offline mirror availability unchanged (still on the medium/in squashfs).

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
