#!/usr/bin/env python3
"""Live test: partition persistence across reboots (ephemeral vs persistent).

Three boots of a --persistence=partition ISO with a second disk formatted ext4
and labelled OMARCHY-PERSIST:

  A  boot the persistent entry, confirm the overlay landed on the disk, write a marker
  B  boot the persistent entry again, confirm the marker survived
  C  boot the plain (ephemeral) entry, confirm it stays on tmpfs and never sees the marker

The marker check runs from a root console (Ctrl+Alt+F2) so OCR is reliable.

Usage:
    test/live.d/persistence_matrix.py [path/to/live-partition.iso]
"""
import os
import re
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib_qemu import REPO, VM  # noqa: E402

MARKER = "/home/live/omarchy-persist-test"
DISK_SIZE = "6G"


def find_partition_iso(argv):
    positional = [a for a in argv[1:] if not a.startswith("-")]
    if positional:
        return os.path.abspath(positional[0])
    out_dir = os.environ.get("OMARCHY_ISO_OUT_DIR", os.path.join(REPO, "release"))
    candidates = sorted(
        [os.path.join(out_dir, f) for f in os.listdir(out_dir) if f.endswith(".iso")]
        if os.path.isdir(out_dir) else [],
        key=os.path.getmtime)
    for iso in reversed(candidates):
        if "partition" in os.path.basename(iso):
            return iso
    sys.exit("no --persistence=partition ISO found; pass one explicitly")


def make_persist_disk(path):
    if os.path.exists(path):
        os.remove(path)
    subprocess.run(["truncate", "-s", DISK_SIZE, path], check=True)
    subprocess.run(["mkfs.ext4", "-q", "-F", "-L", "OMARCHY-PERSIST", path], check=True)


def console_login(vm):
    vm.key("ctrl", "alt", "f2")
    time.sleep(8)
    vm.key("ret")
    time.sleep(2)
    vm.type_text("root\n")
    time.sleep(3)
    vm.key("ret")  # empty password
    time.sleep(3)


def run_cmd(vm, cmd, tag):
    vm.type_text(cmd + "\n")
    time.sleep(4)
    vm.shot(tag)
    return vm.ocr(tag)


def boot_and_console(vm, persistent):
    vm.start()
    # GRUB menu: default is Desktop; the persistent entry is the 4th.
    vm.wait_for("persistent", 90, "menu")
    if persistent:
        for _ in range(3):
            vm.key("down")
            time.sleep(0.5)
        vm.key("ret")
    time.sleep(120)  # boot to desktop
    console_login(vm)


def main():
    iso = find_partition_iso(sys.argv)
    base = os.path.join(REPO, "test-runs", "live-persistence")
    os.makedirs(base, exist_ok=True)
    disk = os.path.join(base, "persist.raw")
    make_persist_disk(disk)

    results = []

    def check(tag, expect, text):
        ok = bool(re.search(expect, text, re.IGNORECASE))
        print(f"[{tag}] {'ok' if ok else 'FAIL'} - expected {expect!r}", flush=True)
        results.append(ok)

    def boot(tag, persistent):
        vm = VM(f"Omarchy Live persistence {tag}", os.path.join(base, tag),
                isos=[iso], disks=[disk])
        try:
            boot_and_console(vm, persistent)
            return vm
        except BaseException:
            vm.quit()
            raise

    # A: persistent entry -> overlay on the disk, then write the marker.
    vm = boot("A", True)
    try:
        check("A cowspace on disk", r"/dev/vd|ext4",
              run_cmd(vm, "findmnt /run/archiso/cowspace", "A-cowspace"))
        check("A marker written", r"MARKER_CREATED",
              run_cmd(vm, f"touch {MARKER} && echo MARKER_CREATED", "A-touch"))
    finally:
        vm.quit()

    # B: persistent entry again -> the marker survived the reboot.
    vm = boot("B", True)
    try:
        check("B marker survives", r"omarchy-persist-test",
              run_cmd(vm, f"ls -l {MARKER}", "B-ls"))
    finally:
        vm.quit()

    # C: ephemeral entry -> RAM overlay, and the persisted marker is invisible.
    vm = boot("C", False)
    try:
        check("C cowspace is tmpfs", r"tmpfs",
              run_cmd(vm, "findmnt /run/archiso/cowspace", "C-cowspace"))
        check("C marker absent", r"No such file|cannot access",
              run_cmd(vm, f"ls -l {MARKER}", "C-ls"))
    finally:
        vm.quit()

    print(f"\npersistence matrix: {sum(results)}/{len(results)} checks passed",
          flush=True)
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
