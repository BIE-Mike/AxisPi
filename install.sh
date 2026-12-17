#!/usr/bin/env bash
# Fresh installs only. Run from a reviewed checkout as your normal Pi login.
set -euo pipefail
cd "$(dirname "$0")"
base=/home/campi/campi-runtime
units=(campi-readings.timer campi-readings.service campi-nodered.service campi-inventory.service campi-performance.service campi-performance.timer campi-ipad.service)
fail(){ echo "CamPi: $*" >&2; exit 1; }
[[ ${1:-} != --help ]] || { echo 'Usage: ./install.sh [--check|--lean]  (fresh 64-bit Debian/Ubuntu Pi, normal login with sudo)'; exit 0; }
[[ $# == 0 || ( $# == 1 && ( $1 == --check || $1 == --lean ) ) ]] || fail 'Unknown option'
[[ $EUID != 0 ]] || fail 'Run as your normal login. The installer requests sudo when needed.'
[[ -d /run/systemd/system && -f /etc/debian_version ]] || fail 'Requires Debian or Ubuntu with systemd'
case "$(uname -m)" in
 aarch64) arch=arm64 ;;
 x86_64) arch=x64 ;;
 *) fail 'Use a 64-bit OS' ;;
esac
[[ $(getconf LONG_BIT) == 64 ]] || fail 'Use a 64-bit userland'
for tool in ip sudo python3 ss; do command -v "$tool" >/dev/null || fail "Missing $tool"; done
[[ ! -e /home/axispi/axis-runtime && ! -e /etc/systemd/system/axis-nodered.service ]] || fail 'Existing AxisPi deployment. See docs/migration.md.'
getent passwd campi >/dev/null && fail 'Existing campi account. Refusing to overwrite.'
[[ ! -e /home/campi && ! -L /home/campi ]] || fail 'Existing service directory'
for unit in "${units[@]}"; do
 if systemctl cat "$unit" >/dev/null 2>&1; then fail "Existing unit $unit"; fi
done
[[ -z $(ss -Hlt 'sport = :1880 or sport = :18792') ]] || fail 'Dashboard or discovery port in use'
echo "CamPi • $(hostname) • $arch • operator $(id -un)"
ip -o -4 addr show scope global
if [[ ${1:-} == --check ]]; then echo 'Host checks passed. No changes.'; exit 0; fi
read -rp 'Pi IPv4 address on the camera LAN (private /24): ' addr
ip -o -4 addr show scope global | awk '{print $4}' | grep -Fxq "$addr/24" || fail 'Address must belong to this Pi with a /24 mask'
read -rp 'Optional iPad Wi-Fi MAC for this network (Enter skips HTTPS viewer): ' tablet
python3 -B - "$addr" "$tablet" <<'PY'
from tools.bootstrap import network,mac
import sys
network(sys.argv[1])
if sys.argv[2]:mac(sys.argv[2])
PY
if [[ -n $tablet ]]; then
 [[ -z $(ss -Hlt 'sport = :8443') ]] || fail 'Viewer port in use'
fi
echo 'Installs system packages, creates campi, and starts local monitoring. Camera changes require selection and confirmation in setup.'
if [[ ${1:-} == --lean ]]; then
 echo 'Dedicated headless mode disables cellular modem management, UDisks and login news. No desktop boot.'
fi
read -rp 'Type INSTALL to proceed: ' yes
[[ $yes == INSTALL ]] || fail 'Cancelled'
sudo -v
sudo apt-get update
sudo apt-get install -y --no-install-recommends python3-paramiko openssh-client python3-av python3-pil avahi-daemon avahi-utils iputils-ping openssl ca-certificates curl
/usr/bin/python3 -c 'import av, PIL, paramiko'
if ! command -v npm >/dev/null; then sudo apt-get install -y --no-install-recommends npm; fi
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
umask 077
python3 -B tools/bootstrap.py "$tmp/site" "$addr" "$tablet"
# Keep the Node runtime local to CamPi and run npm without elevated privileges.
(
 cd "$tmp/site"
 npm install --prefix node --ignore-scripts --no-audit --no-fund "node-linux-$arch@22"
 mkdir bin
 ln -s "../node/node_modules/node-linux-$arch/bin/node" bin/node
 export PATH="$PWD/bin:$PATH"
 node -e 'if (+process.versions.node.split(".")[0] !== 22) process.exit(1)'
 npm ci --omit=dev --ignore-scripts --no-audit --no-fund
 node --check node_modules/node-red/red.js
 /usr/bin/python3 -B fleet_check.py >/dev/null
 if [[ -n $tablet ]]; then
  openssl req -x509 -newkey rsa:2048 -nodes -days 365 -subj "/CN=$addr" -addext "subjectAltName=IP:$addr" -keyout live/server.key -out live/server.crt 2>/dev/null
  openssl rand -hex 32 > live/token
  python3 -c 'import secrets; print("%08d"%secrets.randbelow(10**8))' > live/pin
 fi
)
sudo useradd --system --user-group --create-home --home-dir /home/campi --shell /usr/sbin/nologin campi
sudo chmod 700 /home/campi
sudo cp -a "$tmp/site" "$base"
sudo chown -R campi:campi "$base"
sed "s|ExecStart=/usr/bin/node |ExecStart=$base/bin/node |" runtime/campi-nodered.service > "$tmp/campi-nodered.service"
sudo install -m644 "$tmp/campi-nodered.service" runtime/campi-{readings.service,readings.timer,inventory.service,performance.service,performance.timer} /etc/systemd/system/
services=(campi-readings.timer campi-nodered.service campi-inventory.service campi-performance.timer)
if [[ -n $tablet ]]; then
 sudo install -m644 "$tmp/site/campi-ipad.service" /etc/systemd/system/
 services+=(campi-ipad.service)
fi
sudo systemctl daemon-reload
sudo systemctl enable --now avahi-daemon.service
monitor=/home/campi/.ssh/campi-monitor
sudo install -d -m700 -o campi -g campi /home/campi/.ssh "$monitor" "$base/data/ssh-enroll"
sudo -u campi ssh-keygen -q -t rsa -b 3072 -N '' -C campi-readings -f "$monitor/readings"
sudo -u campi cp "$monitor/readings.pub" "$base/data/ssh-enroll/"
sudo systemctl enable --now "${services[@]}"
sudo systemctl start campi-performance.service
for i in {1..60}; do
 if curl --noproxy '*' -fsS --max-time 3 http://127.0.0.1:1880/cameras 2>/dev/null | grep -q 'CamPi camera health'; then break; fi
 sleep 2
done
curl --noproxy '*' -fsS --max-time 5 http://127.0.0.1:1880/cameras | grep -q 'CamPi camera health' || fail 'Check sudo journalctl -u campi-nodered -n 50'
sudo systemctl is-active "${services[@]}"
echo "Workstation tunnel: ssh -N -L 127.0.0.1:11880:127.0.0.1:1880 $(id -un)@$addr"
echo 'Open http://127.0.0.1:11880/cameras/setup to begin the browser wizard.'
echo "Optional console fallback: sudo -u campi /usr/bin/python3 -B $base/first_run.py"
echo "Manual enrollment on Pi: sudo -u campi /usr/bin/python3 $base/enroll.py"
if [[ -n $tablet ]]; then
 echo "Viewer https://$addr:8443 — verify certificate before pairing"
 openssl x509 -in "$tmp/site/live/server.crt" -noout -fingerprint -sha256
 echo "Private one-time PIN: $(cat "$tmp/site/live/pin")"
fi
if [[ ${1:-} == --lean ]]; then
 sudo bash tools/lean.sh apply
fi
echo '=== COMPLETE ==='
