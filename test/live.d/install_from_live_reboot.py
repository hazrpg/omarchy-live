#!/usr/bin/env python3
"""Live test: install-from-live from the running desktop -> "Keep exploring / Reboot now".

Drives the path a real user takes: boot the live desktop, open a terminal
(Super+Return), run `omarchy-live-install`, complete the stock wizard on a blank
disk, and assert the finish screen offers to stay instead of the upstream single
"Reboot Now" confirm.

The live-gated branch only fires when OMARCHY_LIVE_INSTALL=1, which the launcher
sets — so the tty1 installer entry keeps the upstream prompt. See
docs/boot-modes.md.

This is the realistic path; its terminal (foot) OCRs less reliably than the
console, so `install_from_live_via_tty_reboot.py` is kept as the deterministic
reference. Nothing here waits on a stopwatch: each stage polls the screen with
wait_for() and only proceeds once the expected text is visible.

Usage:
    test/live.d/install_from_live_reboot.py [path/to/live.iso]

    # watch it (this dev host): OMARCHY_LIVE_DISPLAY=gtk \
    #   OMARCHY_LIVE_OCR='docker exec -i omarchy-iso-test bash -c "magick ppm:- \
    #     -colorspace gray -negate -resize 150% png:- | tesseract stdin - --psm 6 2>/dev/null"' \
    #   test/live.d/install_from_live_reboot.py
"""
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib_qemu import REPO, VM, find_iso  # noqa: E402


def main():
    iso = find_iso(sys.argv)
    run_dir = os.path.join(REPO, "test-runs", "live-install-from-live")
    os.makedirs(run_dir, exist_ok=True)
    target = os.path.join(run_dir, "target.raw")
    if os.path.exists(target):
        os.remove(target)
    subprocess.run(["qemu-img", "create", "-f", "raw", target, "40G"],
                   check=True, stdout=subprocess.DEVNULL)

    vm = VM("Omarchy Live install-from-live", run_dir, isos=[iso], disks=[target])
    # The GUI session stays US even though the wizard selects English (UK) — that
    # only loadkeys a real console — so '@' is US Shift+2 here.
    vm.layout = "us"
    vm.start()
    try:
        print("== boot: waiting for the live desktop ==", flush=True)
        # The desktop shows first-run notices; any of these means the session is up.
        if not vm.wait_for("cheatsheet|Omarchy Menu|Learn Keybindings|Update System",
                           300, "desktop"):
            print("FAIL: live desktop never came up", flush=True)
            return 1

        # The first-login welcome card floats over the desktop; dismiss it so it
        # can't cover the terminal we drive next.
        vm.wait_for("Install Omarchy to this computer|Keep exploring", 60, "welcome")
        vm.key("esc")

        print("== desktop: Super+Return -> omarchy-live-install ==", flush=True)
        vm.key("meta_l", "ret")          # opens + focuses foot
        time.sleep(1)                    # keystroke pacing: let the window focus
        vm.type_text("omarchy-live-install\n")

        if not vm.wait_for("Linux by DHH", 240, "00-greeter"):
            print("FAIL: installer greeter never appeared", flush=True)
            return 1
        vm.key("ret")

        # English (UK) is the second entry; first is English (US). Wait on a list
        # item, not the heading (foot garbles headings like "keyboard layout").
        vm.wait_for("English (US)|English (UK)|Dvorak", 180, "01-keyboard")
        vm.key("down")
        time.sleep(0.3)                  # keystroke pacing
        vm.key("ret")

        vm.wait_for("Username", 180, "02-username"); vm.type_text("omarchy\n")
        vm.wait_for("Password", 120, "03-password"); vm.type_text("omarchy\n")
        vm.wait_for("Must match|Confirm", 120, "04-password2"); vm.type_text("omarchy\n")
        vm.wait_for("Full name", 120, "05-fullname"); vm.type_text("Omarchy Test\n")
        vm.wait_for("Email address", 120, "06-email"); vm.type_text("test@omarchy.org\n")
        vm.wait_for("Hostname", 120, "07-hostname"); vm.type_text("omarchy-live\n")
        vm.wait_for("Timezone", 300, "08-timezone"); vm.key("ret")
        vm.wait_for("look right", 120, "09-review"); vm.key("ret")
        vm.wait_for("install disk", 120, "10-disk"); vm.key("ret")
        vm.shot("11-mode-probe")
        if "installation mode" in vm.ocr("11-mode-probe").lower():
            vm.key("ret")
        vm.wait_for("recovery possible", 120, "12-disk-warning"); vm.key("ret")

        print("== install running; waiting for the finish prompt ==", flush=True)
        # Match the prompt specifically: "Installed" appears a beat earlier and
        # would return before gum draws the choice.
        text = vm.wait_for("Keep exploring", 2400, "15-finish")
        vm.shot("15-finish-final")
        ok = "keep exploring" in text.lower()
        print("RESULT:", "PASS - reboot-choice prompt shown" if ok else "FAIL",
              flush=True)
        return 0 if ok else 1
    finally:
        vm.quit()


if __name__ == "__main__":
    sys.exit(main())
