#!/usr/bin/env python3
"""Live test (console variant): install-from-live shows "Keep exploring / Reboot now".

Console-TTY variant of install_from_live_reboot.py: it switches to tty2, logs in
as root and runs `omarchy-live-install` there, so the wizard renders full-screen
and OCRs cleanly. Kept as the deterministic reference; the sibling script drives
the same flow from the desktop, which is closer to the real user path but whose
terminal OCR is less reliable.

No fixed "sleep until it's probably ready" waits: each stage polls the screen
with wait_for() and only proceeds once the expected text is visible.

Usage:
    test/live.d/install_from_live_via_tty_reboot.py [path/to/live.iso]
"""
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib_qemu import REPO, VM, find_iso  # noqa: E402


def console_login(vm):
    """Switch to tty2 and log in as root, driven by what's on screen."""
    for _ in range(15):
        vm.key("ctrl", "alt", "f2")
        if vm.wait_for("login:", 20, "tty-login"):
            break
    else:
        return False
    vm.type_text("root\n")
    vm.wait_for("Password", 20, "tty-password")  # OCR may drop the colon
    vm.key("ret")  # empty password
    return True


def main():
    iso = find_iso(sys.argv)
    run_dir = os.path.join(REPO, "test-runs", "live-install-from-live-tty")
    os.makedirs(run_dir, exist_ok=True)
    target = os.path.join(run_dir, "target.raw")
    if os.path.exists(target):
        os.remove(target)
    subprocess.run(["qemu-img", "create", "-f", "raw", target, "40G"],
                   check=True, stdout=subprocess.DEVNULL)

    vm = VM("Omarchy Live install-from-live (tty)", run_dir, isos=[iso], disks=[target])
    # After the wizard selects English (UK), the configurator loadkeys the real
    # console, so '@' is UK Shift+'.
    vm.layout = "uk"
    vm.start()
    try:
        # Boot the default Desktop entry explicitly: a later keystroke cancels
        # GRUB's auto-boot countdown, so don't rely on the timer.
        vm.wait_for("Omarchy", 90, "menu")
        vm.key("ret")
        print("== console: tty2 -> root -> omarchy-live-install ==", flush=True)
        if not console_login(vm):
            print("FAIL: never reached a tty login prompt", flush=True)
            return 1
        vm.type_text("omarchy-live-install\n")

        if not vm.wait_for("Linux by DHH", 240, "00-greeter"):
            print("FAIL: installer greeter never appeared", flush=True)
            return 1
        vm.key("ret")

        # English (UK) is the second entry; first is English (US).
        vm.wait_for("keyboard layout", 180, "01-keyboard")
        vm.key("down")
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
