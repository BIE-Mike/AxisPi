# CamPi

A Raspberry Pi health dashboard and local iPad viewer for compatible AXIS network cameras. Built to answer a practical question when a feed disappears — can the camera still deliver a fresh frame?

The controller checks HTTP and RTSP, compares the local neighbor entry with inventory, authenticates to VAPIX and decodes video. A separate viewer streams JPEG frames to Safari. You can view up to seven feeds per page alongside health and controls, rearrange tiles and tap one for a larger view.

## Existing AxisPi controllers

Follow the [migration and rollback guide](docs/migration.md). Use the migration tool on existing installations. The installer is for new hosts only.

## Fresh Pi installer

See the [step-by-step installation and camera setup](docs/install.md) for requirements, viewer pairing and troubleshooting. Start on a fresh 64-bit Pi with a normal sudo-capable login.

```sh
git clone https://github.com/BIE-Mike/CamPi.git
cd CamPi
./install.sh --check
./install.sh
```

For a dedicated headless Pi, see the [optional lean profile](docs/install.md#optional-lean-profile) before running `./install.sh --lean`.

The [first-run wizard](docs/install.md#guided-camera-setup) can discover cameras, initialize supported factory devices, create Viewer logins and configure optional SSH monitoring and camera Wi-Fi. Skip it to start with an empty inventory.

## Project resources

See [AXIS compatibility and fleet sizing](docs/compatibility.md) for model checks, viewer paging and watchdog intervals.

- [Legacy seven-slot deployment](docs/setup.md) covers the Pi, Node-RED, viewer pairing and optional SSH diagnostics.
- [Field notes](docs/field-notes.md) explains design decisions, troubleshooting and image tuning.
- [Security and reporting](SECURITY.md) describes which information to keep private.

Run `./test.sh` on macOS or Linux with Python 3.11+ and Node.js 22. The tests use temporary files and synthetic cameras. No Pi, credentials or npm installation required.

## Where to look

| Component | Implementation |
| --- | --- |
| Health dashboard and local actions | [Node-RED flows](runtime/flows.json), [checker](runtime/fleet_check.py), [frame decoder](runtime/fleet_frame.py) |
| Failure counting and recovery limits | [guard](runtime/guard.py), [recovery](runtime/recovery.py), [dashboard supervisor](runtime/monitor_guard.py) |
| Live video and touchscreen layout | [stream server](runtime/ipad_live.py), [viewer](runtime/live/index.html) |
| 24-hour graphs | [sampler](runtime/performance.py), [graph template](runtime/performance.html), [telemetry](runtime/telemetry.py) |
| Device discovery and replacement | [inventory](runtime/inventory.py), [preview and apply](runtime/provision.py) |

This initial source release reflects one installation using legacy 5.51-series firmware. The separate legacy renderer assumes a private /24, slots .200–.206 and direct layer-2 connectivity. The legacy second slot uses a lighter stream. The replacement wizard is a site-specific example with a synthetic spare ID. Review it before adapting. No camera configuration, images, session material or production database is needed to run tests.

Independent project. No affiliation with Axis Communications.

See [existing controller updates](docs/update.md) before changing an installed system.
