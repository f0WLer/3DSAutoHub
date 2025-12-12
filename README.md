# 3DS Automation Hub

A small, modular toolkit for automating 3DS gameplay: camera-based scene detection, a virtual controller server, and Discord-assisted confirmations — all wired together with simple sequence scripts.

## Features
- Controller server powered by `vgamepad` (Windows).
- Manager service to start/stop one sequence at a time.
- Scene detection that maps target images to actions (start a sequence, stop, or DM via Discord).
- Discord confirmations with compact commands: `reset (r)` and `stop (s)`.
- One-import controller API for writing tiny sequences.

## Structure
- `helpers/`
	- `config.py`: single source of truth for ports, reset sequence, and vision target mapping.
	- `controller_client.py`: one-import control facade (`controller`).
	- `manager_client.py`, `discord_notify.py`, `console_forwarder.py`, etc.
- `controllers/`
	- `controller_server.py`: TCP server receiving controller commands.
	- `controller_manager.py`: start/stop sequences and a small pygame UI.
	- `sequences/`: minimal control loops (edit/add your own).
- `vision/`
	- `scenedetect.py`: detect screen + match targets → trigger actions.
	- `match.py`, `targets.py`, `utils.py`: matching helpers.
- `discord_bot/`
	- `discord_confirm.py`, `notify_discord.py`: DM flow and notifier.
- `launcher.py`: starts core processes and groups their consoles.

## Prerequisites
- Windows 10/11 (required for `vgamepad`).
- Python 3.10+ and a virtual environment recommended.
- A webcam or capture source for scene detection.

Install dependencies:
```powershell
python -m pip install -r requirements.txt
```

## Configuration
- Edit `helpers/config.py`:
	- `MANAGER_HOST`/`MANAGER_PORT`: controller manager address (default `127.0.0.1:9998`).
	- `CONTROLLER_HOST`/`CONTROLLER_PORT`: controller server address (default `127.0.0.1:9999`).
	- `RESET_SEQUENCE_SCRIPT`: which sequence to start on Discord `reset`.
	- `TARGET_SCRIPT_MAP`: vision target → action mapping:
		- Path string: start that sequence via the manager (`STOP_AND_START`).
		- `None`/empty: stop current sequence.
		- `"DISCORD:"`: save a screenshot and DM via the Discord bot.
	- `USE_CLAHE`/`CLAHE_*`: vision preprocessing defaults.

### Discord environment
Set these before running Discord flows (see `.env.example`):
```powershell
setx DISCORD_BOT_TOKEN "your_token_here"
setx DISCORD_TARGET_USER_ID "123456789012345678"
```

## Running
Option A — Launcher GUI:
```powershell
python launcher.py
```
Start Controller Server, Controller Manager, and Scene Detect from the launcher.

Option B — Individually:
```powershell
# Controller server (virtual gamepad)
python controllers\controller_server.py

# Manager (start/stop sequences + small controller UI)
python controllers\controller_manager.py

# Scene detection (camera + target matching)
python vision\scenedetect.py
```

## Discord workflow
- Send a DM prompt (with an image) to your target user:
```powershell
python discord_bot\notify_discord.py assets\targets\example.png
```
- In DM, reply with:
	- `reset` or `r`: stop current and start `RESET_SEQUENCE_SCRIPT`.
	- `stop` or `s`: stop any running sequence.

## Writing sequences
Use the one-import control facade and keep loops minimal.

Example: `controllers/sequences/shinyspam.py`
```python
import time
from helpers.controller_client import controller

controller.stick_down(5)
while True:
		controller.press("XUSB_GAMEPAD_B")
		time.sleep(1)
```

Available methods: `controller.press(btn)`, `controller.hold(btn, seconds)`, `controller.stick_down(duration)`, `controller.close()`.

## Vision target mapping
Edit `TARGET_SCRIPT_MAP` in `helpers/config.py`:
```python
TARGET_SCRIPT_MAP = {
		TARGET_DIR / "rowlet.png": "DISCORD:",
		TARGET_DIR / "lillie.png": CONTROLLERS_DIR / "sequences" / "shinyspam.py",
		TARGET_DIR / "holding.png": CONTROLLERS_DIR / "sequences" / "slowspam.py",
}
```
Targets are loaded once at startup; on match, the mapped action is triggered.

## Ports and IPC
- Manager: `MANAGER_HOST:MANAGER_PORT` → text commands like `START <script>`, `STOP`, `STATUS`.
- Controller server: `CONTROLLER_HOST:CONTROLLER_PORT` → `PRESS/RELEASE/HOLD/STICK`.

## Troubleshooting
- If `controller_server` fails to start: another process may be using the port; adjust ports in `helpers/config.py` or stop the existing server.
- If sequences cannot import helpers: start them via the manager (it sets project root as CWD) or run from the project root.
- If Discord DMs fail: ensure the bot token and target user ID are set correctly and DMs are enabled for the target user.

## Contributing
See `CONTRIBUTING.md` for guidelines.

## License
Add a license before public release.
