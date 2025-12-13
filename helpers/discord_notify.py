"""Small helper to launch the Discord notification helper script.

This module provides a convenience wrapper that spawns the bot helper
which will send an image via Discord. It intentionally uses a
subprocess so the caller doesn't need to run the Discord bot inline.
"""

import subprocess
import sys
from pathlib import Path
from .paths import DISCORD_BOT_DIR


def notify(image_path, python_exe=None):
    """Spawn the Discord notifier process for `image_path` and return the handle.

    Args:
        image_path: Path to the image file to send.
        python_exe: Optional Python executable to use (defaults to current).

    Returns:
        `subprocess.Popen` process handle so callers can gate future launches
        while the notifier is running.
    """
    exe = python_exe or sys.executable
    return subprocess.Popen(
        [exe, str(DISCORD_BOT_DIR / "notify_discord.py"), str(Path(image_path))]
    )
