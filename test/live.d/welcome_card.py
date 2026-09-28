#!/usr/bin/env python3
"""Live tests for the first-login welcome card.

Two boots:
  1. fresh card -> press `1` -> the installer must open (the real user path);
  2. fresh card -> press `e` -> whole card must be repainted (menu intact).

Screen-polled (no stopwatches), like the other live tests.

Usage:
    test/live.d/welcome_card.py [path/to/live.iso]
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
# Pin a static card for deterministic OCR: the random per-boot animation can
# paint over the menu for a frame. (The animation itself is verified by eye.)
os.environ.setdefault("OMARCHY_LIVE_WELCOME_EFFECT", "none")
from lib_qemu import REPO, VM, find_iso  # noqa: E402


def fresh_card(iso, tag):
    run_dir = os.path.join(REPO, "test-runs", f"live-welcome-{tag}")
    vm = VM(f"Omarchy Live welcome ({tag})", run_dir, isos=[iso])
    vm.start()
    if not vm.wait_for("Install Omarchy|Keep exploring|Welcome", 300, "welcome"):
        vm.quit()
        return None
    return vm


def main():
    iso = find_iso(sys.argv)

    print("== run 1: fresh card, press 1 -> installer ==", flush=True)
    vm = fresh_card(iso, "install")
    if vm is None:
        print("FAIL: welcome card never appeared", flush=True)
        return 1
    try:
        if "install omarchy" not in vm.ocr("welcome").lower():
            print("FAIL: card shown without the install action", flush=True)
            return 1
        print("  [ok] card offers the install action", flush=True)
        vm.key("1")
        if not vm.wait_for("Linux by DHH|keyboard layout|English (US)", 180, "installer"):
            print("FAIL: pressing 1 did not open the installer", flush=True)
            return 1
        print("  [ok] installer opened", flush=True)
        # It must SURVIVE: on first boot the card's autostart unit used to be
        # stopped on exit, killing the installer it had just launched.
        time.sleep(8)
        vm.shot("installer-still")
        if "linux by dhh" not in vm.ocr("installer-still").lower():
            print("FAIL: installer did not survive (killed after launch)", flush=True)
            return 1
        print("  [ok] installer still running after 8s", flush=True)
    finally:
        vm.quit()

    print("== run 2: fresh card, press e -> whole card repainted ==", flush=True)
    vm = fresh_card(iso, "cycle")
    if vm is None:
        print("FAIL: welcome card never appeared (cycle run)", flush=True)
        return 1
    try:
        vm.key("e")
        if not vm.wait_for("Install Omarchy to this computer|Keep exploring", 90, "after-cycle"):
            print("FAIL: card not intact after cycling the effect", flush=True)
            return 1
        print("  [ok] card intact after cycling", flush=True)
    finally:
        vm.quit()

    print("RESULT: PASS - card installs and survives effect cycling", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
