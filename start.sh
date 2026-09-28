#!/bin/bash
#
# Interactive launcher for the Omarchy Live work.
#
# A menu-driven wrapper around the build outputs: it lists the ISOs in
# OMARCHY_ISO_OUT_DIR (or <repo>/release), boots one in a QEMU window, runs any
# script in test/live.d/, and exposes a few knobs (display backend, RAM,
# welcome-card effect, out dir). Per-machine defaults come from a git-ignored
# .env if present (see .env.example). Run it with no arguments.
#
# It is entirely dynamic: the ISO list, test list, sizes and dates are read
# from disk on every menu pass, so a freshly built ISO shows up without any
# edit here.
#
set -u
cd "$(dirname "$0")"

# Optional per-machine overrides (build dirs, QEMU knobs) — see .env.example.
# shellcheck source=/dev/null
[[ -f .env ]] && . ./.env

OUT="${OMARCHY_ISO_OUT_DIR:-$PWD/release}"
TESTS_DIR="test/live.d"
RUN_DIR="test-runs/start"
DISPLAY_BACKEND="${OMARCHY_LIVE_DISPLAY:-gtk}"
MEMORY="${OMARCHY_LIVE_MEMORY:-8192}"
# Welcome-card logo effect, passed to the live session via QEMU fw_cfg. `random`
# (the default) picks one per boot; any ttfx effect name (colorshift, decrypt,
# matrix, synthgrid, vhstape, rain, ...) pins it; `none` disables it. You can
# also press `e` in the card to cycle effects live.
WELCOME_EFFECT="${OMARCHY_LIVE_WELCOME_EFFECT:-random}"
WELCOME_EFFECTS=(random colorshift decrypt matrix synthgrid vhstape rain beams unstable crumble spotlights fireworks wipe laseretch rings bubbles burn none)

# OCR fallback: host tesseract if present, else the Arch test container.
default_ocr() {
  if command -v tesseract >/dev/null 2>&1; then
    printf '%s' 'magick ppm:- -channel B -separate -negate -resize 200% png:- | tesseract stdin - --psm 11 2>/dev/null'
  else
    printf '%s' 'docker exec -i omarchy-iso-test bash -c "magick ppm:- -channel B -separate -negate -resize 200% png:- | tesseract stdin - --psm 11 2>/dev/null"'
  fi
}
OCR="${OMARCHY_LIVE_OCR:-$(default_ocr)}"

mkdir -p "$RUN_DIR" "$(dirname "$OUT")" 2>/dev/null

# ── helpers ──────────────────────────────────────────────────────────────────

# choose <prompt> <option...> -> prints 1-based index, or nothing on empty input
choose() {
  local prompt="$1"; shift
  local i=1
  # Options go to stderr so that $(choose ...) captures only the chosen index.
  for opt in "$@"; do printf '  %2d) %s\n' "$i" "$opt" >&2; i=$((i + 1)); done
  local reply
  while true; do
    read -r -p "$prompt " reply || return 1
    [[ -z $reply ]] && return 1
    if [[ $reply =~ ^[0-9]+$ ]] && (( reply >= 1 && reply <= $# )); then
      printf '%s' "$reply"; return 0
    fi
    echo "  (enter a number 1-$#)" >&2
  done
}

confirm() { local reply; read -r -p "$1 [y/N] " reply || return 1; [[ $reply == [yY]* ]]; }

ovmf_code() {
  local p
  for p in "${OMARCHY_LIVE_OVMF_CODE:-}" /usr/share/edk2/x64/OVMF_CODE.4m.fd /usr/share/OVMF/OVMF_CODE_4M.fd; do
    [[ -n $p && -f $p ]] && { printf '%s' "$p"; return; }
  done
}
ovmf_vars() {
  local p
  for p in "${OMARCHY_LIVE_OVMF_VARS:-}" /usr/share/edk2/x64/OVMF_VARS.4m.fd /usr/share/OVMF/OVMF_VARS_4M.fd; do
    [[ -n $p && -f $p ]] && { printf '%s' "$p"; return; }
  done
}

list_isos() { ls -1 "$OUT"/*.iso 2>/dev/null | sort; }

iso_label() {
  local iso="$1"
  printf '%s  (%s, %s)' "$(basename "$iso")" \
    "$(du -h "$iso" | cut -f1)" "$(date -r "$iso" '+%Y-%m-%d %H:%M')"
}

# ── boot an ISO in a window ──────────────────────────────────────────────────

boot_iso() {
  local iso="$1" persist="${2:-0}"
  [[ -f $iso ]] || { echo "Missing ISO: $iso" >&2; return 1; }

  local code vars vars_copy
  code=$(ovmf_code); vars=$(ovmf_vars)
  if [[ -z $code || -z $vars ]]; then
    echo "OVMF not found; set OMARCHY_LIVE_OVMF_CODE / _VARS." >&2
    return 1
  fi
  vars_copy="$RUN_DIR/OVMF_VARS.fd"
  cp "$vars" "$vars_copy"

  local -a args=(
    -name "Omarchy Live" -machine q35,accel=kvm -cpu host -smp "$(nproc)" -m "$MEMORY"
    -drive "if=pflash,format=raw,readonly=on,file=$code"
    -drive "if=pflash,format=raw,file=$vars_copy"
    -drive "file=$iso,media=cdrom,format=raw,if=none,id=cdrom0"
    -device ide-cd,drive=cdrom0,bootindex=1
    -vga std -display "$DISPLAY_BACKEND" -usb -device usb-tablet
    -netdev user,id=net0 -device virtio-net-pci,netdev=net0
    -fw_cfg "name=opt/omarchy/welcome_effect,string=$WELCOME_EFFECT"
  )

  if (( persist )); then
    local disk="$RUN_DIR/persist.img"
    if [[ ! -f $disk ]]; then
      echo "Creating a scratch persistence disk: $disk (8G, LABEL=OMARCHY-PERSIST)"
      qemu-img create -f raw "$disk" 8G >/dev/null || return 1
      mkfs.ext4 -q -F -L OMARCHY-PERSIST "$disk" || return 1
    else
      echo "Reusing persistence disk: $disk"
    fi
    args+=( -drive "file=$disk,format=raw,if=none,id=persist0" -device virtio-blk-pci,drive=persist0 )
  fi

  echo "Booting $(basename "$iso") — display=$DISPLAY_BACKEND, ${MEMORY} MB."
  echo "Welcome card logo effect: $WELCOME_EFFECT  (press 'e' in the card to cycle live)."
  (( persist )) && echo "Pick the '(persistent)' GRUB entry to exercise persistence."
  echo "Close the QEMU window (or run: pkill -f qemu-system) to come back to the menu."
  # -daemonize: a foreground GUI QEMU can die abruptly on some hosts; running
  # it detached is more reliable, and we wait on the pidfile below.
  qemu-system-x86_64 "${args[@]}" -daemonize -pidfile "$RUN_DIR/qemu.pid"
  local pid; pid=$(cat "$RUN_DIR/qemu.pid" 2>/dev/null || true)
  [[ -n $pid ]] && while kill -0 "$pid" 2>/dev/null; do sleep 1; done
  echo "QEMU exited."
}

boot_menu() {
  mapfile -t isos < <(list_isos)
  if ((${#isos[@]} == 0)); then
    echo "No ISOs found in $OUT (set OMARCHY_ISO_OUT_DIR)." >&2
    return
  fi
  local labels=()
  local iso
  for iso in "${isos[@]}"; do labels+=("$(iso_label "$iso")"); done
  labels+=("Enter a path manually")

  local pick; pick=$(choose "Boot which ISO?" "${labels[@]}") || return
  if (( pick == ${#labels[@]} )); then
    read -r -p "ISO path: " iso_path
    [[ -f $iso_path ]] || { echo "No such file." >&2; return; }
    boot_iso "$iso_path"
    return
  fi
  iso="${isos[$((pick - 1))]}"

  if [[ $iso == *-partition.iso ]] && confirm "Attach a scratch OMARCHY-PERSIST disk?"; then
    boot_iso "$iso" 1
  else
    boot_iso "$iso" 0
  fi
}

# ── run an automated test ────────────────────────────────────────────────────

run_test() {
  local script="$1"
  echo "Running $script (display=$DISPLAY_BACKEND) — this drives its own QEMU."
  OMARCHY_ISO_OUT_DIR="$OUT" OMARCHY_LIVE_DISPLAY="$DISPLAY_BACKEND" OMARCHY_LIVE_MEMORY="$MEMORY" \
    OMARCHY_LIVE_OCR="$OCR" python3 "$TESTS_DIR/$script"
  echo "exit status: $?"
}

tests_menu() {
  mapfile -t scripts < <(ls -1 "$TESTS_DIR"/*.py 2>/dev/null | xargs -n1 basename 2>/dev/null | grep -v '^lib_qemu.py$')
  if ((${#scripts[@]} == 0)); then
    echo "No tests found in $TESTS_DIR." >&2
    return
  fi
  local pick; pick=$(choose "Run which test?" "${scripts[@]}") || return
  run_test "${scripts[$((pick - 1))]}"
}

# ── settings ─────────────────────────────────────────────────────────────────

settings_menu() {
  echo "  display: $DISPLAY_BACKEND"
  echo "  memory:  ${MEMORY} MB"
  echo "  effect:  $WELCOME_EFFECT (welcome card)"
  echo "  out dir: $OUT"
  echo "  OCR:     ${OCR:0:80}..."
  local pick
  pick=$(choose "Change what?" \
    "Display backend ($DISPLAY_BACKEND)" \
    "Memory (${MEMORY} MB)" \
    "Welcome logo effect ($WELCOME_EFFECT)" \
    "Out dir") || return
  case "$pick" in
    1)
      local d; d=$(choose "Display backend:" gtk sdl none) || return
      case "$d" in 1) DISPLAY_BACKEND=gtk;; 2) DISPLAY_BACKEND=sdl;; 3) DISPLAY_BACKEND=none;; esac ;;
    2)
      read -r -p "Memory in MB: " m
      [[ $m =~ ^[0-9]+$ ]] && MEMORY=$m ;;
    3)
      local opts=("${WELCOME_EFFECTS[@]}" "type your own")
      local e; e=$(choose "Welcome logo effect:" "${opts[@]}") || return
      if (( e == ${#opts[@]} )); then
        read -r -p "ttfx effect name: " WELCOME_EFFECT
      else
        WELCOME_EFFECT="${opts[$((e - 1))]}"
      fi ;;
    4)
      read -r -p "Out dir: " o
      [[ -n $o ]] && OUT=$o ;;
  esac
}

# ── main loop ────────────────────────────────────────────────────────────────

while true; do
  echo
  echo "── Omarchy Live launcher ──────────────────────────────────────────"
  echo "   ISOs in $OUT:"
  if [[ -d $OUT ]]; then
    while IFS= read -r iso; do echo "     • $(iso_label "$iso")"; done < <(list_isos)
  else
    echo "     (missing)"
  fi
  echo "   display=$DISPLAY_BACKEND  memory=${MEMORY}MB  welcome-effect=$WELCOME_EFFECT"
  echo "───────────────────────────────────────────────────────────────────"

  pick=$(choose "Choose:" \
    "Boot an ISO in a QEMU window" \
    "Run an automated test" \
    "Settings" \
    "Quit") || break

  case "$pick" in
    1) boot_menu ;;
    2) tests_menu ;;
    3) settings_menu ;;
    4) break ;;
  esac
done

echo "Bye."
