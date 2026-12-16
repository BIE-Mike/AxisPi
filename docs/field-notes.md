# How the monitor evolved

## A reachable camera can still have a broken feed

The first probes could see a camera even when the viewer was blank. A 401 from an anonymous probe can simply be an authentication challenge. The health check now tests the viewer account and decodes a fresh RTSP frame. Check the model response, actual frame and timestamp separately. A first miss is suspect, the second is retrying and the third is an alert. Recovery records elapsed time and misses.

A stale dashboard is a separate failure. Check the Node-RED service journal and clock before touching cameras. The optional guard gives the service 210 seconds to start, checks for a timestamp older than 180 seconds and allows 900 seconds between restart attempts.

## One camera drops when another viewer opens

1. Record the time, active viewers and camera uptime. Close the second viewer, then repeat with just one feed. Compare the same time range on a healthy camera.
2. Compare ping loss, boot ID, AP association, retry and missed beacon counter changes. A strong signal snapshot can coexist with repeated associations to the same AP. An unchanged boot ID helps separate a link interruption from a reboot. Counter totals alone do not establish a cause.
3. If only video fails, test a lower stream load. Slot .201 uses a 640×360, 5 fps RTSP check and a 3 fps grid view. A full-screen view requests 6 fps. Compare over a full day before attributing the fault to stream load or Wi-Fi.
4. Change one radio setting at a time. Record channel and time, compare equal windows and keep a rollback plan. The 24-hour ping series samples five packets per run. A gap means missing data, not proof of an outage.

Automatic camera recovery is opt-in. The reference tests cover the setup gate, sustained failures, cooldown, a rolling two-restart cap and suppression during fleet or authentication faults. Leave it off during diagnosis.

## Replacing a wireless camera

Keep the retired unit offline. Record the replacement identity before reusing the address. Check Ethernet and wireless settings separately. In one replacement the successful arrangement was DHCP on Ethernet and the reserved static address on Wi-Fi. The clone preview did not provision the wireless network. Configure wireless credentials securely, power up without Ethernet and verify identity, dashboard video and the actual wireless connection. Keep a wired fallback available. Never clear an SSH identity warning without independently checking the new key.

## Printer monitoring

A small bright LCD surrounded by a dark enclosure clipped to white. We compared fresh frames after each adjustment. These are observed starting points on one M1034-W.

| Subject | Brightness | Exposure value | Backlight compensation |
| --- | ---: | ---: | --- |
| LCD text | 40 | 20 | Off |
| Print bed and enclosure | 60 | 50 | On |

With the LCD profile, raising brightness alone left the printer almost black. Restoring exposure and compensation revealed the rails and bed while washing out the LCD. Aim away from the screen or add diffuse light to the bed if you need both. These settings affect every viewer.
