# Deploying the reference layout

Use a fresh Linux host or staging system. Keep any current installation running until the replacement passes a live test. The service templates assume systemd, a dedicated unprivileged account named campi and /home/campi/campi-runtime. Use Node.js 22 with npm and /usr/bin/node, and system Python with PyAV and Pillow. On Ubuntu the relevant packages include python3-av, python3-pil, iproute2, iputils-ping, avahi-utils and avahi-daemon. Check that /usr/bin/python3 imports av and PIL.

## Build a private copy

Copy runtime/fleet.example.json outside the checkout. Use seven rows in IP order. Replace every address, display name, flip flag and MAC including the last blank value. Enter uppercase hexadecimal hardware addresses without colons. Use the MAC observed for each active interface. Verify each device independently. Reserve the addresses outside DHCP.

Run this example as the service user from a separate source checkout. Substitute your subnet, private inventory file and the iPad Wi-Fi address for this network. The output must be new and outside Git.

```sh
umask 077
python3 tools/render.py 10.0.0.0/24 ~/fleet.json 02AA00000009 ~/campi-runtime
cd ~/campi-runtime
npm ci --omit=dev
python3 viewer.py
```

First create a viewer-level account named axispi on each camera. Run viewer.py separately per slot with the corresponding password. It tests RTSP before writing the local credential file. Protect the entire deployment directory. Keep private/ and data/viewers/ readable only by the service user.

## Start monitoring

As the host administrator, review and install campi-nodered.service, campi-performance.service and campi-performance.timer in /etc/systemd/system, run systemctl daemon-reload and enable --now the dashboard service and performance timer. The timer starts the sampler. For discovery, separately install and enable campi-inventory.service after reviewing the write paths. Leave camera recovery unconfigured initially.

Forward the local dashboard from your workstation with `ssh -N -L 127.0.0.1:11880:127.0.0.1:1880 your-login@your-pi`. Open http://127.0.0.1:11880/cameras using that port for origin checks. Confirm fresh timestamps and decoded frames after two cycles. The camera-name links expect an optional local axispiterm URL handler, which is outside this release.

Optional dashboard guard: install monitor_guard.py as a root-owned, non-user-writable /usr/local/lib/campi-monitor-guard.py. Install its service and timer and enable the timer. It can restart Node-RED independently of camera reboot permissions.

## Pair the viewer

Provide a trusted TLS certificate and private key matching the Pi hostname in live/server.crt and live/server.key. Restrict port 8443 to the intended local client at the firewall. Run once from the deployment directory as campi in a private terminal.

```sh
umask 077
python3 - <<'PY'
from pathlib import Path
import secrets
with Path("live/token").open("x") as f:
    f.write(secrets.token_urlsafe(48))
pin = f"{secrets.randbelow(100000000):08d}"
with Path("live/pin").open("x") as f:
    f.write(pin)
print("One-time pairing PIN", pin)
PY
```

Install and enable campi-ipad.service. Open https://your-pi:8443 on the intended iPad and enter the PIN. Verify another device is denied. Successful pairing removes the PIN. To revoke, stop the service, replace the token, issue a fresh PIN and restart. A rotated Wi-Fi address requires updating the paired MAC.

## Optional telemetry

Run the rendered tools/collect.py with the explicitly approved last IP octets (for example, `python3 tools/collect.py 42 43`) every minute from a trusted workstation with a verified SSH alias named campi-controller for the Pi. It expects ~/.local/bin/axis-ssh to accept a slot number and a single read-only shell command and return the camera output. Supply your own noninteractive SSH wrapper with pinned host keys. The local credential manager and SSH configuration are deliberately excluded. Without this collector, ping history and video checks still run. Wi-Fi and thermal data require the collector.
