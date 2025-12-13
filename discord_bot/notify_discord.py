"""Send a Discord DM with an image via the confirmation bot.

Usage:
    python notify_discord.py <image_path>
"""

import sys
import os

# Import the discord_confirm module with a minimal fallback for direct runs
try:
    from discord_bot import discord_confirm
except ModuleNotFoundError:
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if project_root not in sys.path:
        sys.path.insert(0, project_root)
    from discord_bot import discord_confirm

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python notify_discord.py <image_path>")
        print("Example: python notify_discord.py target.png")
        sys.exit(1)

    image_path = sys.argv[1]

    if not os.path.exists(image_path):
        print(f"Error: Image not found: {image_path}")
        sys.exit(1)

    if not discord_confirm.DISCORD_BOT_TOKEN:
        print("Error: DISCORD_BOT_TOKEN not configured!")
        print("Set the DISCORD_BOT_TOKEN environment variable.")
        sys.exit(1)

    if discord_confirm.TARGET_USER_ID == 0:
        print("Error: TARGET_USER_ID not configured!")
        print("Set the DISCORD_TARGET_USER_ID environment variable.")
        sys.exit(1)

    # Store the image path for the bot to send when ready
    discord_confirm.IMAGE_TO_SEND = image_path

    print(f"[NOTIFY] Starting bot to send {image_path}...")

    try:
        # Just run the bot - it will send the image when ready
        discord_confirm.bot.run(discord_confirm.DISCORD_BOT_TOKEN)
    except KeyboardInterrupt:
        print("\n[NOTIFY] Stopped by user")
