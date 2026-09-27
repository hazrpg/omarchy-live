#!/usr/bin/env python3
"""Live test: the first-login welcome card appears and installs.

Boots the live desktop, asserts the welcome card shows up with its install
action, then presses **1** and asserts the installer actually opens — the whole
point of the card. Screen-polled (no stopwatches), like the others.

The Escape-dismiss path is exercised by install_from_live_reboot.py, which
dismisses the card before driving its own terminal.

Usage:
    test/live.d/welcome_card.py [path/to/live.iso]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib_qemu import REPO, VM, find_iso  # noqa: E402


def main():
    iso = find_iso(sys.argv)
    run_dir = os.path.join(REPO, "test-runs", "live-welcome")
    vm = VM("Omarchy Live welcome", run_dir, isos=[iso])
    vm.start()
    try:
        print("== boot: waiting for the welcome card ==", flush=True)
        text = vm.wait_for(
            "Welcome to Omarchy Live|Install Omarchy|Keep exploring",
            300, "welcome")
        vm.shot("welcome-final")
        if not text:
            print("FAIL: welcome card never appeared", flush=True)
            return 1

        # The card is only useful if the install action is on it: assert the
        # choice label specifically, not just the heading.
        if "install omarchy" not in text.lower():
            print("FAIL: card shown without the install action", flush=True)
            return 1
        print("  [ok] card offers the install action", flush=True)

        # Cycle the effect (`e`); the whole card must be repainted, not left
        # half-drawn (the bug this guards against).
        print("== press 'e': the card must come back whole ==", flush=True)
        vm.key("e")
        if not vm.wait_for("Install Omarchy to this computer|Keep exploring", 90, "after-cycle"):
            print("FAIL: card not intact after cycling the effect", flush=True)
            return 1
        print("  [ok] card intact after cycling", flush=True)

        print("== choose 'Install Omarchy' (1): installer must open ==", flush=True)
        vm.key("1")
        if not vm.wait_for("Linux by DHH|keyboard layout|English (US)", 300, "installer"):
            print("FAIL: the card's install action did not open the installer",
                  flush=True)
            return 1
        print("RESULT: PASS - card shown, offers install, and launches it", flush=True)
        return 0
    finally:
        vm.quit()


if __name__ == "__main__":
    sys.exit(main())
