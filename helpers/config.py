"""Project-wide configuration.

Centralizes network settings, default sequence paths, and vision
preprocessing and target-action mappings.
"""

from pathlib import Path

# Shared filesystem paths
from helpers.paths import TARGET_DIR, CONTROLLERS_DIR

# ----------------- Controllers / Manager -----------------
# Control server (manager) address for start/stop/status
MANAGER_HOST = "127.0.0.1"
MANAGER_PORT = 9998

# Controller server address (receives PRESS/RELEASE/STICK commands)
CONTROLLER_HOST = "127.0.0.1"
CONTROLLER_PORT = 9999

# Default sequence to run when a Discord "reset" command is received.
# Path is relative to the project root (manager runs sequences from project root).
RESET_SEQUENCE_SCRIPT = "controllers/sequences/restart.py"

# ----------------- Vision / Targets -----------------
# Camera device index (0 = default, 1 = external, etc.)
CAMERA_DEVICE_INDEX = 0

# Map target image files to actions
# - A string path starts a sequence via controller_manager (STOP_AND_START)
# - None/"" stops any running sequence
# - "DISCORD:" saves a screenshot and sends it via the Discord bot
TARGET_SCRIPT_MAP = {
    TARGET_DIR / "rowlet.png": "DISCORD:",
    TARGET_DIR / "lillie.png": CONTROLLERS_DIR / "sequences" / "shinyspam.py",
    TARGET_DIR / "holding.png": CONTROLLERS_DIR / "sequences" / "slowspam.py",
}

# Shared CLAHE defaults
USE_CLAHE = True
CLAHE_CLIP = 3.0
CLAHE_TILE = (8, 8)

# Scene detection thresholds
# Minimum area to consider a rectangle a screen
MIN_SCREEN_AREA = 40000
# Number of matches to consider target detected
MATCH_THRESHOLD = 180
# Seconds between launching the same script/notification
DETECTION_COOLDOWN = 5.0

# ----------------- On-demand Peek / Control -----------------
# Filenames used by on-demand peek handshake
PEEK_FLAG_NAME = "peek.request"
PEEK_OUTPUT_NAME = "output.png"

# Default hold time for CONTROL button presses (seconds)
CONTROL_DEFAULT_HOLD = 0.08

# Max seconds the bot waits for a peek image
DISCORD_PEEK_TIMEOUT = 2.0


def get_clahe(
    use: bool = USE_CLAHE, clip: float = CLAHE_CLIP, tile: tuple = CLAHE_TILE
):
    """Return a cv2 CLAHE instance or None based on settings."""
    import cv2

    if not use:
        return None
    return cv2.createCLAHE(clipLimit=clip, tileGridSize=tile)
