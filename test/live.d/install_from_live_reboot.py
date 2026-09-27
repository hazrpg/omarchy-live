#!/usr/bin/env python3
"""Live test: install-from-live shows the "Keep exploring / Reboot now" choice.

Boots a live ISO, runs `omarchy-live-install` from a console TTY (clean OCR;
the desktop's foot window OCRs poorly), drives the stock wizard to completion on
a blank disk, and asserts the post-install prompt offers to stay instead of the
upstream single "Reboot Now" confirm.

The live-gated branch only fires when OMARCHY_LIVE_INSTALL=1, which the launcher
sets — so the tty1 installer entry keeps the upstream prompt. See
docs/boot-modes.md.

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
    vm.start()
    try:
        print("== boot: waiting for the desktop ==", flush=True)
        time.sleep(70)

        print("== tty2 -> root -> omarchy-live-install ==", flush=True)
        vm.key("ctrl", "alt", "f2")
        time.sleep(8)
        vm.key("ret")
        time.sleep(2)
        vm.type_text("root\n")
        time.sleep(3)
        vm.key("ret")  # empty password
        time.sleep(3)
        vm.type_text("omarchy-live-install\n")

        if not vm.wait_for("Linux by DHH", 240, "00-greeter"):
            print("FAIL: installer greeter never appeared", flush=True)
            return 1
        vm.key("ret")

        # English (UK) is the second entry; first is English (US).
        vm.wait_for("keyboard layout", 180, "01-keyboard")
        vm.key("down")
        time.sleep(0.5)
        vm.key("ret")

        vm.wait_for("Username", 180, "02-username"); vm.type_text("omarchy\n")
        vm.wait_for("Password", 120, "03-password"); vm.type_text("omarchy\n")
        vm.wait_for("Must match", 120, "04-password2"); vm.type_text("omarchy\n")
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
