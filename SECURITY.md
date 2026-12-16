# Security boundaries

Keep Node-RED and inventory on loopback. The dashboard is intended for one trusted operator through an SSH tunnel. Never publish these ports on the internet. Treat the camera LAN as sensitive. Legacy camera HTTP and RTSP traffic can expose video and configuration, including passwords sent during account creation. Use an isolated trusted network.

The iPad viewer uses a TLS session cookie, a one-time PIN and local neighbor checks. MAC filtering alone cannot authenticate a device. Restrict access at the firewall and protect the TLS key and session token.

Keep deployments outside the checkout. Local JSON credentials are plaintext on disk. Protect backups and do not attach real inventories, private keys, PINs, snapshots, logs, reports or database files to issues. For security problems, contact the maintainer privately with a synthetic reproduction.
