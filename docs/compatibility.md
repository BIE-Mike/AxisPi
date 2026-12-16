# AXIS compatibility and fleet sizing

The standard installer starts empty. Use discovery or manual enrollment for each camera. Model names are read from the device. There is no seven-device inventory check or required sequence of IP addresses. All devices must share the Pi’s directly connected private IPv4 /24. The Pi, gateway and other clients consume addresses too.

| Device or capability | Support in this release |
| --- | --- |
| AXIS M1034-W, 5.51-series firmware | Reference model used on the original installation |
| Other AXIS models | Candidate if the checks below pass. No additional physical models verified yet |
| HTTP Digest VAPIX on port 80 | Required. Brand must identify AXIS and report a product number. Missing firmware is displayed as unreported |
| RTSP over TCP on port 554 | Required. Enrollment decodes a real frame from the default media profile |
| Motion JPEG | Needed for live tiles. Enrollment checks multipart headers separately. A camera can pass monitoring while MJPEG is unconfirmed |
| HTTPS-only, nonstandard ports, non-AXIS or ONVIF-only | Outside the current installer |
| SSH hardware telemetry and automatic reboot | Optional model-specific features. Leave disabled until validated |

## Adding a different AXIS model

Use the discovery wizard to create a missing axispi Viewer or supply an existing Viewer login. Use the [installation guide](install.md) to add it. Confirm the hardware ID, detected model, firmware when available and latest RTSP frame. Check an actual moving image in both grid and enlarged view. An endpoint response alone does not verify that a particular resolution works. For HTTP 400 or 422 on a requested resolution the viewer retries using the camera default. Test with any existing NVR connected to uncover stream contention.

When reporting compatibility, include only the model, firmware, results of the checks and any reproducible symptoms. Omit real addresses, credentials, serials, logs and footage.

## Scheduling

- The iPad opens up to seven feeds on the visible page. Use the arrows in the health tile to change pages. The health count covers the whole fleet. Tap one camera to enlarge. Refresh after enrollment.
- Each minute the watchdog schedules up to seven cameras. Only the current batch carries thumbnails. The other cards show their last results and check times. Old results expire when a sweep falls behind.
- With 8–14 cameras a normal sweep takes about two minutes. With 32 it takes about five. The third failed check triggers the alert, so allow up to roughly three sweeps after a failure. Timeouts or resource pressure can extend this.
- The graph sampler pings up to 14 cameras per minute. Larger fleets have sparser samples. The optional SSH collector uses explicitly supplied address suffixes and requires a compatible local SSH wrapper.
- CPU, memory, stream resolution and wireless airtime determine useful capacity. Add cameras gradually and watch timestamps, packet loss and memory. Tests use 32 synthetic cameras, not 32 simultaneous physical streams.

The older tools/render.py path reproduces a fixed seven-slot reference site. Use install.sh for the flexible inventory. The installer refuses to overwrite existing systems.
