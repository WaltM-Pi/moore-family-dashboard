# Moore Family Hub - Touchscreen Kiosk

## Hardware

- Raspberry Pi 3 Model B
- 10.1-inch touchscreen
- 1024x600 resolution at 60 Hz
- HDMI video connection
- USB ILITEK touchscreen input
- Raspberry Pi OS Lite

## Graphical Environment

- Xorg
- Openbox
- Chromium kiosk mode
- Unclutter cursor management
- Framebuffer graphics driver

The working Xorg configuration uses fbdev:

    Section "Device"
        Identifier "Moore Kiosk Framebuffer"
        Driver "fbdev"
        Option "fbdev" "/dev/fb0"
    EndSection

Configuration location:

    /etc/X11/xorg.conf.d/99-moore-display.conf

Kernel command-line display setting:

    video=HDMI-A-1:1024x600@60D

## Startup

Console autologin launches Xorg through .bash_profile.
The .xinitrc file launches Chromium in kiosk mode.

Kiosk address:

    http://127.0.0.1:5000/static/kiosk/index.html

Restart graphical session:

    sudo systemctl restart getty@tty1.service

Restart application service:

    sudo systemctl restart moore-family-hub

## Kiosk Features

- Full-screen monthly calendar
- Live clock and date
- Live weather
- Color-coded event titles
- Interactive daily agenda
- Event creation and editing interface
- EVA household assistant
- Meals, groceries and tasks
- Adjacent month dates
- Automatic 30-second calendar refresh
- Midnight date rollover logic
- Automatic startup after reboot

## Regression Checkpoint

- 327 unittest tests passed
- 62 additional specialized checks passed
- 17 JavaScript syntax checks passed
- Python syntax check passed
- HTTP checks passed
- Application service active
- CPU temperature: 43.5 C
- Available memory: 585 MiB
- Swap usage: 0 bytes
- Throttling: 0x0

## Remaining Verification

- Live cross-device calendar synchronization
- Midnight rollover in Chromium
- Event creation and editing on touchscreen
- Investigate SQLite ResourceWarnings

## Security

Console autologin permits local physical access.
Private databases, credentials and environment files
must not be committed to GitHub.
