# AxisPi

A Raspberry Pi health dashboard and local iPad viewer for seven AXIS M1034-W cameras. Built to answer a practical question when a feed disappears — can the camera still deliver a fresh frame?

The controller checks HTTP and RTSP, compares the local neighbor entry with inventory, authenticates to VAPIX and decodes video. A separate viewer streams JPEG frames to Safari. You can keep all seven feeds, the health panel and controls on one screen, rearrange tiles and tap one for a larger view.

## Start here

- [Deployment](docs/setup.md) covers the Pi, Node-RED, viewer pairing and optional SSH diagnostics.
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

This initial source release reflects one installation using legacy 5.51-series firmware. The renderer assumes a private /24, slots .200–.206 and direct layer-2 connectivity. The second slot uses a lighter stream. Additional inventory entries do not extend the seven-tile viewer automatically. The replacement wizard is a site-specific example with a synthetic spare ID. Review it before adapting. No camera configuration, images, session material or production database is needed to run tests.

Independent project. No affiliation with Axis Communications.
