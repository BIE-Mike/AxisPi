#!/usr/bin/env bash
# Optional profile for a dedicated headless controller. No packages removed.
set -euo pipefail
units=(ModemManager.service udisks2.service motd-news.timer)
state=/var/lib/axispi-lean
case ${1:-audit} in
audit)
  free -m
  systemctl get-default
  for unit in "${units[@]}"; do
    printf '%s ' "$unit"
    systemctl is-enabled "$unit" 2>/dev/null || true
  done
  exit 0 ;;
apply|restore) ;;
*) echo 'Usage: lean.sh [audit|apply|restore]' >&2; exit 2 ;;
esac
[[ $EUID == 0 ]] || { echo 'Run apply or restore with sudo.'; exit 1; }
umask 077
restore(){
  [[ -d $state ]] || { echo 'No saved profile.'; return 0; }
  for unit in "${units[@]}"; do
    [[ -f $state/$unit ]] || continue
    systemctl unmask "$unit"
    if grep -qx active "$state/$unit"; then systemctl start "$unit"; fi
    rm -- "$state/$unit"
  done
  if [[ -f $state/target ]]; then
    systemctl set-default graphical.target
    rm -- "$state/target"
  fi
  rmdir "$state"
}
if [[ $1 == restore ]]; then restore; exit; fi
if systemctl is-active --quiet display-manager.service || compgen -G '/dev/ttyUSB*' >/dev/null || compgen -G '/dev/ttyACM*' >/dev/null || compgen -G '/dev/cdc-wdm*' >/dev/null; then
  echo 'Desktop or possible modem detected. Leaving host unchanged.' >&2
  exit 1
fi
mkdir -m 700 "$state" || { echo 'Restore the existing profile first.'; exit 1; }
trap 'trap - ERR; restore; exit 1' ERR
for unit in "${units[@]}"; do
  [[ $(systemctl is-enabled "$unit" 2>/dev/null || :) == enabled ]] || continue
  status=$(systemctl is-active "$unit" || :)
  [[ $status == active || $status == inactive ]] || continue
  echo "$status" > "$state/$unit"
  systemctl stop "$unit"
  systemctl mask "$unit"
done
if [[ $(systemctl get-default) == graphical.target ]]; then
  touch "$state/target"
  systemctl set-default multi-user.target
fi
echo 'Lean profile applied. Restore with sudo bash tools/lean.sh restore'
