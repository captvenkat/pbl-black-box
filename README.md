# PBL Black Box

Physical black box for local browser/activity logging and live status display on the LilyGO T-HMI.

## What It Does

- Logs active browser/app context locally.
- Tracks tab title and URL where AppleScript/browser permissions allow it.
- Shows status on the T-HMI display.
- Includes Codex command inbox support.
- Includes the prototype YouTube Deck and Six-Key Macro Pad screens because those were built into the same firmware.

## Privacy

This repo does not include runtime logs. Logs are generated locally on the user machine under ignored folders.

## Files

- `firmware/black_box.ino`: LilyGO T-HMI firmware.
- `bridge/pbl_black_box_runtime_bridge.py`: main macOS bridge.
- `bridge/pbl_black_box.py`: earlier bridge entrypoint.
- `bridge/pbl_codex_inbox.py`: helper for reading T-HMI Codex commands.
- `bridge/pbl_codex_deck_bridge.py`: Codex deck bridge prototype.
- `pbl_macro_keys.json`: macro configuration.

## Run

```bash
python3 bridge/pbl_black_box_runtime_bridge.py --port /dev/cu.usbmodem1101
```

macOS may request Accessibility/Automation permissions.
