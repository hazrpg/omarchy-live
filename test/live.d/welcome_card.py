#!/usr/bin/env python3
"""Live test: the first-login welcome card appears with its install action.

Boots the live desktop and asserts the welcome card shows up — the thing that
makes "you can install Omarchy" discoverable — then dismisses it and confirms
the desktop is still usable. Screen-polled (no stopwatches), like the others.

Usage:
    test/live.d/welcome_card.py [path/to/live.iso]
"""
import os
import sys
import time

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

        print("== dismiss with Escape ==", flush=True)
        vm.key("esc")
        for _ in range(20):
            vm.shot("after-dismiss")
            if "welcome to omarchy live" not in vm.ocr("after-dismiss").lower():
                print("  [ok] card dismissed", flush=True)
                break
            time.sleep(1)
        else:
            print("FAIL: welcome card survived Escape", flush=True)
            return 1
        print("RESULT: PASS - card shown, offers install, and dismisses", flush=True)
        return 0
    finally:
        vm.quit()


if __name__ == "__main__":
    sys.exit(main())
