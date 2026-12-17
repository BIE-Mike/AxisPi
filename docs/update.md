# Updating an existing controller

For the AxisPi to CamPi transition, use [the migration tool](migration.md) first. The code updater cannot convert system accounts or units.

This preview supports the original owner-operated Linux controller with a full Git history, Python 3.10+, Git, systemd, and an existing non-root service owner who can already manage the controller with sudo. Do not grant sudo to a locked-down installer account to use this tool. Fresh installer accounts without sudo require a separate administrator deployment. Never run install.sh on an existing deployment.

Use a trusted checkout of this repository. Copy tools/update.py outside the runtime and run it as the service owner on the Pi. The default preview fetches GitHub main into a temporary checkout. It prints the exact commit and file list without changing services. Review the changes before applying. Use a maintenance window, suspend enrollment and avoid editing configuration or pairing during an update. Keep an independent backup.

- Preview with `python3 ~/campi-update.py`.
- Apply with `python3 ~/campi-update.py --apply FULL_COMMIT`. Substitute the entire hash from the preview. A changed upstream requires another preview.
- Revert application files with `python3 ~/campi-update.py --rollback BACKUP_ID` using the printed before- identifier. Use the most recent backup first. Rollback is local and does not fetch GitHub.

Only the listed health, viewer, inventory, performance and scheduler code and selected Node-RED flow changes are managed. Local configuration, graph template and policy, service units, dependencies, camera settings and credentials remain local. Dependency changes or conflicting edits require manual review. This is a code updater, not a general migration engine.

Apply briefly stops active managed services. Private backups in ~/.campi-updates contain credentials, keys and personal data. Keep them off GitHub and restrict access. The updater checks protected files, active services and a new health cycle. It attempts to restore code on caught failures. It cannot recover automatically from power loss or guarantee that every camera is online. Manual code rollback leaves current inventory and history in place. Review dashboard and viewer after any restart.
