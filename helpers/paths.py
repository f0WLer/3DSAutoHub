"""Centralized filesystem and network paths used across the project.

Keeping common paths in one place simplifies relocating the project
or adjusting ports for local development.
"""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
TARGET_DIR = BASE_DIR / "assets" / "targets"
CONTROLLERS_DIR = BASE_DIR / "controllers"
DISCORD_BOT_DIR = BASE_DIR / "discord_bot"
DOCS_DIR = BASE_DIR / "docs"
