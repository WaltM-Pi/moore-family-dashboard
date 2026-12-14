# Moore Family Hub - Production Deployment

## Hardware

- Raspberry Pi 3 Model B
- Raspberry Pi OS Lite
- Python 3.13
- ARMv7 architecture

## Production Architecture

- Flask application
- Waitress WSGI server
- Four request threads
- SQLite database
- Systemd service management
- Private remote access through Tailscale

## Automatic Startup

The Family Hub starts automatically when the
Raspberry Pi boots.

The application does not require an active SSH
connection or another computer to remain online.

## Service Management

Start:
    sudo systemctl start moore-family-hub

Stop:
    sudo systemctl stop moore-family-hub

Restart:
    sudo systemctl restart moore-family-hub

Status:
    systemctl status moore-family-hub

Live logs:
    sudo journalctl -u moore-family-hub -f

## Automatic Recovery

Systemd restarts the application after failure.
The configured restart delay is five seconds.

A simulated SIGKILL crash recovery test passed.
A complete operating system reboot test passed.

## Logging

- Persistent system journal
- 100 MB journal storage target
- 30-day maximum retention
- Compression enabled

Previous boot log retention was verified.

## Automated Backups

- Daily backups at 3 AM local time
- Latest 14 successful backups retained
- SQLite online backup API
- Recipe and meal photographs
- SHA-256 file checksums
- Database integrity verification
- Isolated restoration testing

Manual backup:
    sudo systemctl start moore-family-backup.service

Backup verification:
    python3 tools/verify_family_backup.py

## Safe Shutdown

    sudo shutdown -h now

## Known Limitations

- Local backups do not protect against SD card failure.
- Environment credentials require separate secure recovery.
- Physical touchscreen kiosk startup remains pending.
- Production load testing remains pending.
- Local hostname discovery requires further investigation.
- Deployment configuration paths are installation-specific.
- Concurrent photograph changes may affect backup consistency.

## Milestone

Automatic startup, application crash recovery,
persistent logging, local backups, and isolated
restoration testing were verified on December 13, 2026.
