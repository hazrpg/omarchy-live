#!/usr/bin/env python3
"""Shared helpers for the live-ISO QEMU tests in test/live.d/.

Stdlib only, matching the orchestrator's style. Provides ISO discovery, a small
QMP client, pluggable OCR, and a screendump-driven wait_for().

OCR is pluggable so a host without `tesseract` can delegate to a container.
Frames are piped to the OCR command on stdin (so paths never need translating):

    # default (host magick + tesseract)
    OMARCHY_LIVE_OCR='magick ppm:- -colorspace gray -negate -resize 150% png:- | tesseract stdin - --psm 6'

    # this dev host has no tesseract: use the Arch test container
    OMARCHY_LIVE_OCR='docker exec -i omarchy-iso-test bash -c "magick ppm:- -colorspace gray -negate -resize 150% png:- | tesseract stdin - --psm 6 2>/dev/null"'

Environment:
    OMARCHY_LIVE_OCR        OCR command (reads PPM on stdin, writes text on stdout)
    OMARCHY_LIVE_DISPLAY    QEMU display backend: none (default) | gtk | sdl
    OMARCHY_LIVE_OVMF_CODE  OVMF code image (auto-detected otherwise)
    OMARCHY_LIVE_OVMF_VARS  OVMF vars template (auto-detected otherwise)
    OMARCHY_LIVE_MEMORY     VM RAM in MB (default 8192)
    OMARCHY_ISO_OUT_DIR     where to look for ISOs (default <repo>/release)
"""
import glob
import json
import os
import shutil
import socket
import subprocess
import sys
import time

# test/live.d/lib_qemu.py -> repo root is two directories up.
REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def _load_env_file():
    """Load optional per-machine overrides from <repo>/.env (see .env.example).

    Existing environment variables win, so an explicit export on the command
    line still overrides the file. Supports `KEY=value` / `export KEY=value`,
    `#` comments, blank lines, and single/double quotes.
    """
    try:
        with open(os.path.join(REPO, ".env"), encoding="utf-8") as fh:
            lines = fh.readlines()
    except OSError:
        return
    for raw in lines:
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export "):].lstrip()
        if "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


_load_env_file()

DEFAULT_OCR = (
    "magick ppm:- -channel B -separate -negate -resize 200% png:- "
    "| tesseract stdin - --psm 11 2>/dev/null"
)

_KEYMAP = {c: c for c in "abcdefghijklmnopqrstuvwxyz0123456789"}
_KEYMAP.update({
    " ": "spc", ".": "dot", "-": "minus", "/": "slash", "=": "equal",
    ",": "comma", ";": "semicolon", "'": "apostrophe", "[": "bracket_left",
    "]": "bracket_right", "\\": "backslash", "`": "grave_accent",
})
# Shifted symbols, sent as shift+<qcode>. '@' is layout-dependent and handled in
# type_text().
_SHIFTED = {
    "&": "7", "_": "minus", "(": "9", ")": "0",
    ":": "semicolon", "!": "1", "$": "4", "%": "5", "+": "equal",
    "*": "8", "#": "3", "?": "slash", '"': "apostrophe", "<": "comma",
    ">": "dot", "~": "grave_accent", "|": "backslash",
    "{": "bracket_left", "}": "bracket_right",
    # '@' is layout-dependent and handled in type_text().
}


def find_iso(argv):
    """First positional argument, else the newest ISO under the out dir."""
    positional = [a for a in argv[1:] if not a.startswith("-")]
    if positional:
        return os.path.abspath(positional[0])
    out_dir = os.environ.get("OMARCHY_ISO_OUT_DIR", os.path.join(REPO, "release"))
    isos = sorted(glob.glob(os.path.join(out_dir, "*.iso")), key=os.path.getmtime)
    if not isos:
        sys.exit(f"no ISO given and none found in {out_dir}")
    return isos[-1]


def _first_existing(*paths):
    for p in paths:
        if os.path.exists(p):
            return p
    return None


def ovmf_paths():
    code = os.environ.get("OMARCHY_LIVE_OVMF_CODE") or _first_existing(
        "/usr/share/edk2/x64/OVMF_CODE.4m.fd",       # Arch
        "/usr/share/OVMF/OVMF_CODE_4M.fd",           # Debian/Ubuntu
    )
    # Arch ships the vars as OVMF_VARS.4m.fd; Debian as OVMF_VARS_4M.fd.
    vars_template = os.environ.get("OMARCHY_LIVE_OVMF_VARS") or _first_existing(
        "/usr/share/edk2/x64/OVMF_VARS.4m.fd",
        "/usr/share/OVMF/OVMF_VARS_4M.fd",
    )
    if not code or not vars_template:
        sys.exit("OVMF not found; set OMARCHY_LIVE_OVMF_CODE / OMARCHY_LIVE_OVMF_VARS")
    return code, vars_template


class VM:
    """A headless (or gtk) QEMU VM driven over QMP, with screendump+OCR."""

    def __init__(self, name, run_dir, isos=(), disks=(), memory=None):
        self.name = name
        self.run_dir = run_dir
        self.isos = list(isos)
        self.disks = list(disks)
        self.memory = memory or int(os.environ.get("OMARCHY_LIVE_MEMORY", "8192"))
        # Effective keyboard layout for .type_text(): "us" (default) or "uk".
        # The GUI session stays US even when the wizard selects UK (that only
        # runs loadkeys on a real console), so '@' differs between the two paths.
        self.layout = os.environ.get("OMARCHY_LIVE_KB_LAYOUT", "us")
        self.sock = os.path.join(run_dir, "qmp.sock")
        self.proc = None
        self._sock = None
        self._file = None
        os.makedirs(run_dir, exist_ok=True)
        # Keep the previous run's OCR log (as .txt so the wipe below spares it),
        # then clear this run's frames and logs.
        old = os.path.join(run_dir, "ocr.log")
        if os.path.exists(old):
            stamp = time.strftime("%Y%m%d-%H%M%S", time.localtime(os.path.getmtime(old)))
            os.replace(old, os.path.join(run_dir, f"ocr-{stamp}.txt"))
        for f in os.listdir(run_dir):
            if f.endswith((".ppm", ".png", ".log")):
                os.remove(os.path.join(run_dir, f))
        self._last_frame = None

    def start(self):
        code, vars_template = ovmf_paths()
        vars_file = os.path.join(self.run_dir, "OVMF_VARS.fd")
        shutil.copy(vars_template, vars_file)
        if os.path.exists(self.sock):
            os.remove(self.sock)

        qemu = [
            "qemu-system-x86_64", "-name", self.name,
            "-machine", "q35,accel=kvm", "-cpu", "host",
            "-smp", str(os.cpu_count() or 4), "-m", str(self.memory),
            "-drive", f"if=pflash,format=raw,readonly=on,file={code}",
            "-drive", f"if=pflash,format=raw,file={vars_file}",
        ]
        for i, iso in enumerate(self.isos):
            qemu += ["-drive", f"file={iso},media=cdrom,if=none,format=raw,id=cdrom{i}",
                     "-device", f"ide-cd,drive=cdrom{i},bootindex={i + 1}"]
        for i, disk in enumerate(self.disks):
            qemu += ["-drive", f"file={disk},format=raw,if=none,id=disk{i}",
                     "-device", f"virtio-blk-pci,drive=disk{i}"]
        # Optional welcome-card logo effect, surfaced to the live session via
        # QEMU fw_cfg (the same mechanism start.sh uses).
        effect = os.environ.get("OMARCHY_LIVE_WELCOME_EFFECT")
        if effect:
            qemu += ["-fw_cfg", f"name=opt/omarchy/welcome_effect,string={effect}"]
        qemu += ["-vga", "std", "-usb", "-device", "usb-tablet",
                 "-netdev", "user,id=net0", "-device", "virtio-net-pci,netdev=net0",
                 "-qmp", f"unix:{self.sock},server,nowait",
                 "-daemonize"]  # required: a non-daemonized gtk QEMU dies abruptly
        display = os.environ.get("OMARCHY_LIVE_DISPLAY", "none")
        qemu += ["-display", display] if display else ["-display", "none"]

        self.proc = subprocess.Popen(
            qemu, stdout=open(os.path.join(self.run_dir, "qemu.log"), "wb"),
            stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True)

        for _ in range(120):
            try:
                self._sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                self._sock.connect(self.sock)
                break
            except OSError:
                time.sleep(0.5)
        else:
            sys.exit("QMP socket never appeared")
        self._file = self._sock.makefile("rwb")
        json.loads(self._file.readline())  # greeting
        self._cmd("qmp_capabilities")

    def _cmd(self, execute, args=None):
        self._file.write((json.dumps({"execute": execute, "arguments": args or {}})
                          + "\n").encode())
        self._file.flush()
        while True:
            line = self._file.readline()
            if not line:
                raise RuntimeError("QMP connection closed")
            msg = json.loads(line)
            if "error" in msg:
                raise RuntimeError(msg["error"])
            if "return" in msg:
                return msg["return"]

    def key(self, *qcodes):
        self._cmd("send-key", {"keys": [{"type": "qcode", "data": k} for k in qcodes]})

    def type_text(self, text):
        for ch in text:
            if ch == "\n":
                self.key("ret")
            elif ch == "@":
                # '@' follows the effective layout: US Shift+2 in the GUI session,
                # UK Shift+' on a console after the wizard's loadkeys.
                self.key("shift", "2" if self.layout == "us" else "apostrophe")
            elif ch in _SHIFTED:
                self.key("shift", _SHIFTED[ch])
            elif ch.isupper():
                self.key("shift", ch.lower())
            else:
                self.key(_KEYMAP[ch])
            time.sleep(0.04)

    def shot(self, name):
        path = os.path.join(self.run_dir, f"{name}.ppm")
        self._cmd("screendump", {"filename": path, "format": "ppm"})
        time.sleep(0.5)
        self._last_frame = path
        return path

    def ocr(self, name=None):
        path = os.path.join(self.run_dir, f"{name}.ppm") if name else self._last_frame
        if not path or not os.path.exists(path):
            return ""
        cmd = os.environ.get("OMARCHY_LIVE_OCR", DEFAULT_OCR)
        with open(path, "rb") as fh:
            data = fh.read()
        proc = subprocess.run(["/bin/bash", "-c", cmd], input=data,
                              capture_output=True)
        text = proc.stdout.decode(errors="replace")
        # Append every read to ocr.log so the run can be watched live:
        #   tail -f test-runs/<run>/ocr.log
        with open(os.path.join(self.run_dir, "ocr.log"), "a") as fh:
            fh.write(f"\n===== {time.strftime('%H:%M:%S')} "
                     f"[{name or os.path.basename(path) or 'frame'}] =====\n{text}\n")
        return text

    def wait_for(self, pattern, timeout, tag):
        """Wait until any of the |-separated patterns appears; returns its text."""
        waited = 0
        while waited < timeout:
            self.shot(tag)
            text = self.ocr(tag)
            for p in pattern.split("|"):
                if p.lower() in text.lower():
                    print(f"  [ok] saw '{p}' after {waited}s", flush=True)
                    return text
            time.sleep(3)
            waited += 3
        print(f"  [!!] timeout after {timeout}s waiting for: {pattern}", flush=True)
        return ""

    def quit(self):
        try:
            self._cmd("quit")
        except Exception:
            pass
