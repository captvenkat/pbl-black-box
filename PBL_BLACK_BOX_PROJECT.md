# PBL Black Box Project Checkpoint

Saved: 2026-05-21

## What This Project Is

PBL Black Box turns the LilyGO T-HMI into a physical browser activity/status deck.

It currently:

- Displays browser/site/status on the T-HMI.
- Logs browser tabs, sites, and time locally on the Mac.
- Provides `PAUSE`, `PRIVATE`, and `SUMMARY` controls on the device.
- Opens a touchscreen Codex command keyboard with a long press.
- Saves typed T-HMI commands into a local Codex inbox.
- Runs the bridge as a macOS LaunchAgent.

## Important Files

- `pbl_black_box.py`: source bridge in this workspace.
- `pbl_black_box_runtime_bridge.py`: copy of the bridge currently installed for LaunchAgent use.
- `pbl_codex_inbox.py`: reads new commands sent from the T-HMI.
- `PBL_BLACK_BOX_README.md`: usage and controls.
- `PBL_T-HMI_IDEAS.md`: idea log from the discussion.
- `pbl_black_box_firmware/black_box.ino`: saved copy of the flashed T-HMI firmware.
- `launch_agents/com.pbl.blackbox.plist`: saved copy of the macOS LaunchAgent.
- `pbl_black_box_runtime_logs`: symlink to live logs.

## Runtime Locations

The always-on bridge runs from:

```text
/Users/projectsbylaksh/PBL_Black_Box/pbl_black_box.py
```

Live logs are written to:

```text
/Users/projectsbylaksh/PBL_Black_Box/pbl_black_box_logs/
```

The LaunchAgent is installed at:

```text
/Users/projectsbylaksh/Library/LaunchAgents/com.pbl.blackbox.plist
```

## Current Hardware

- Board: LilyGO T-HMI, ESP32-S3.
- Serial port: `/dev/cu.usbmodem1101`.
- GPIO0 button works.
- Touch works with the saved firmware calibration.

## Restore Notes

To restart the bridge:

```bash
launchctl kickstart -k gui/501/com.pbl.blackbox
```

To read T-HMI Codex commands:

```bash
python3 pbl_codex_inbox.py
```
