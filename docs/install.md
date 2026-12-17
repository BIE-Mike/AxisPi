# First install on a Raspberry Pi

Use a fresh **64-bit Raspberry Pi OS (Debian) or Ubuntu Server** with systemd, SSH, internet access, a normal account with sudo and a stable Pi address. Use an account name other than campi. That name is reserved for the service. This is a fresh-install preview. Linux tests target x86-64 and ARM64. Physical Pi and Safari pairing still need field validation.

## Before starting

- Use [compatible AXIS cameras](compatibility.md) on the Pi's directly connected private IPv4 /24 LAN. Each needs a stable address. A routed VLAN between the controller and cameras prevents the hardware address check.
- For models without guided initialization, complete administrator setup on the camera. The discovery wizard can create the **axispi** Viewer. Manual enrollment requires an existing Viewer. Check VAPIX HTTP Digest on port 80 and RTSP on 554. The reference hardware is the M1034-W. HTTPS-only cameras and other camera brands are outside this version.
- For the optional viewer, record the iPad's Wi-Fi address for this network. Use a stable private address. Restrict TCP 8443 to that client on the local firewall. Never forward it from the internet.

## On the Pi

Install Git if needed with `sudo apt update && sudo apt install -y git`. Review the checkout before installing.

```sh
git clone https://github.com/BIE-Mike/CamPi.git
cd CamPi
./install.sh --check
./install.sh
```

The first command inside CamPi checks the host without making changes. Select the Pi's LAN address from the displayed list. Enter the optional iPad MAC, or press Return for monitoring only. Type INSTALL to approve. Sudo asks for your **Pi login** password when required. No camera administrator password is needed.

The script installs dependencies, a local Node 22 runtime, Node-RED, the minute health check, inventory service and 24-hour sampler under /home/campi/campi-runtime. The viewer is optional. Camera reboot permissions, the privileged dashboard restart guard, workstation SSH collection and the site-specific cloning workflow remain unconfigured.

## Guided camera setup

After installation, start the printed SSH tunnel and open [Set up CamPi](http://127.0.0.1:11880/cameras/setup). An empty dashboard redirects here after the first check. Choose **Setup wizard** on the dashboard to return later. No camera setup commands are required.

1. Connect the cameras by Ethernet on an isolated LAN. Older cameras use plain HTTP for account setup and initial public key lookup.
2. Choose **Allow local network access**. Verify the controller IP, interface and /24 network. The gateway is the router on that network. If several routes exist, verify the address manually. Choose the administrator username and factory power frequency. Optional SSH monitoring requires root, may restart the camera and restricts the Pi key to diagnostics from its address.
3. With SSH enabled you can save a 2.4 GHz WPA-PSK profile for compatible cameras. The profile is stored unencrypted under data/ssh-enroll with mode 0600. Protect the SD card and backups. Saving replaces the local profile. Wi-Fi changes apply only to selected wired M1034-W cameras on firmware 5.51 with automatic interface selection and wired DHCP.
4. Select **Find cameras** and check the serial. Enter a name and the current administrator password, or confirm a new root password for supported factory cameras. Supply an existing Viewer password only when needed. Otherwise CamPi generates a unique Viewer login. Administrator passwords are used during setup and are not saved.
5. Reserve the discovered IP before assigning it to wireless. Confirm the serial and choose **Verify video and adopt**. Wait for enrollment status in Discovery before disconnecting Ethernet and power-cycling. Check the wireless reading and a fresh frame. Choose **Add another camera** to continue.

The original console wizard remains available as a fallback. Run only one setup session at a time.

## Dashboard enrollment

On your **workstation**, run the exact SSH tunnel command printed at completion. Leave that terminal open. Open [Camera health](http://127.0.0.1:11880/cameras) and select **Scan for AXIS devices**. Check the serial and IP against the camera, choose **Add new camera**, enter a unique name and use **Automatic setup** with the current camera administrator login. On an isolated wired network, CamPi can create a missing Viewer with a unique generated password sent over HTTP. It saves the Viewer login privately on the Pi for retries. It never resets an existing account. For a preconfigured Viewer without a saved login, select **Use existing Viewer instead**. Verify and adopt. Repeat for each unit.

If multicast discovery misses a camera, use this interactive command on the **Pi** while no one else is enrolling cameras. It asks for the address, name, hardware ID and hidden viewer password.

```sh
sudo -u campi /usr/bin/python3 /home/campi/campi-runtime/enroll.py
```

Allow two full sweeps. Each minute the controller checks up to seven cameras, rotating through the fleet. Look for a decoded frame and a fresh timestamp. Ping history fills over time. The optional Pi collector polls enrolled cameras every three minutes. See [field notes](field-notes.md).

## Pair the optional viewer

After enrolling cameras, open the printed HTTPS address on the iPad. Keep the PIN private. The generated certificate is self-signed for the selected IP and lasts 365 days. Verify its SHA-256 fingerprint against the installer output over a trusted channel before pairing. If your browser cannot verify it, install a trusted certificate for that address in live/server.crt and live/server.key and restart campi-ipad. Do not bypass an unknown certificate warning. The first successful pairing consumes the eight-digit PIN. Refresh after adding cameras.

## If setup stops

Check `sudo systemctl status campi-nodered campi-inventory campi-performance.timer` and `sudo journalctl -u campi-nodered -u campi-inventory -u campi-performance -n 60`. Check campi-ipad separately if selected. Redact diagnostics before sharing. The installer refuses existing accounts, installations or conflicting units. It does not upgrade or roll back a partially installed host. Preserve the deployment directory and diagnose the failed unit before retrying. Do not remove a working system to rerun setup.

## Optional lean profile

For a dedicated Pi, start with a minimal 64-bit Ubuntu Server image without a desktop. Use `./install.sh --lean` in place of the regular install command. The profile is applied after the application checks. The standard installer leaves system service policy alone.

For an existing installation, run `bash tools/lean.sh audit` first. Only on a dedicated headless host without cellular networking, desktop users or UDisks clients, run `sudo bash tools/lean.sh apply`. This masks enabled ModemManager, UDisks2 and MOTD news timer units and selects multi-user boot if graphical boot was selected. The device checks cannot identify all hardware. If setup refuses the profile after installing the application, resolve the conflict before applying the profile separately.

Restore with `sudo bash tools/lean.sh restore` on the same machine. Keep /var/lib/campi-lean until restored. No package purge, firewall change, SSH change, update suppression or reboot is performed. The profile does not uninstall a desktop. RAM use varies with concurrent camera decoders.

## First-time setup on M1034-W

Discovery checks unregistered M1034-W cameras for the legacy factory password page. Scanning alone does not configure a device. Verify the serial, enter the new root password twice, select the local power line frequency (60 Hz is preselected), and confirm. The legacy form sends the password over unencrypted HTTP. Use only an isolated wired setup network or use the camera's own HTTPS setup instead. CamPi does not save this administrator password.

After verified setup, scan again to add the camera and create its separate Viewer. If verification fails, check the camera directly before retrying. The password may already have been set. CamPi skips frequency writes if the camera reports that frequency is already configured. Other models should complete initial setup in their own web interface.

## Optional SSH on adoption

Select **Enable SSH** during automatic setup to request remote shell access after video verification. For an existing registered device, use **Enable SSH** in discovery. Keep SSH restricted to a trusted management network. To preselect it on this installation, create an empty file named `data/enable-ssh-on-adoption` in the runtime directory. Remove the file to restore the unchecked default.

CamPi checks port 22 and skips active SSH services. For devices exposing Network.SSH.Enabled it requests activation and checks for an SSH banner. For AXIS OS 5.51 it recognizes the standard SSH configuration with empty options, checks the saved change and requests a device restart. Expect a brief video interruption. Check the connection after startup. Custom configurations are left alone. Fresh wizard installations enroll a restricted monitoring key when requested. Older installations can still enable SSH separately. Viewer-only adoption does not change SSH.
