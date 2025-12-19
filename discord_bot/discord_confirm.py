"""Discord DM confirmation bot.

Sends an image to a configured user and waits for a yes/no reply.
Used to manually confirm starting or stopping longer-running sequences.
Configuration is provided via environment variables:
    - DISCORD_BOT_TOKEN
    - DISCORD_TARGET_USER_ID
"""

import discord
import sys
import os
import subprocess
from discord.ext import commands
try:
    from helpers.manager_client import send_manager_cmd
    from helpers.config import RESET_SEQUENCE_SCRIPT
    from helpers.paths import TARGET_DIR
except ModuleNotFoundError:
    # Ensure project root on sys.path when running this file directly
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if project_root not in sys.path:
        sys.path.insert(0, project_root)
    from helpers.manager_client import send_manager_cmd
    from helpers.config import RESET_SEQUENCE_SCRIPT
    from helpers.paths import TARGET_DIR
import time
from helpers.config import PEEK_FLAG_NAME, PEEK_OUTPUT_NAME, DISCORD_PEEK_TIMEOUT

def _load_env_file():
    """Load variables from a .env file in project root if present.

    Only sets variables that are not already defined in the environment.
    Supports lines in the form KEY=VALUE without quotes; ignores comments.
    """
    try:
        # Project root: one directory up from this file's parent
        project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        env_path = os.path.join(project_root, ".env")
        if os.path.exists(env_path):
            with open(env_path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith("#"):
                        continue
                    if "=" not in line:
                        continue
                    k, v = line.split("=", 1)
                    k = k.strip()
                    v = v.strip().strip('"').strip("'")
                    if k and (os.getenv(k) is None):
                        os.environ[k] = v
    except Exception:
        # Fail silently; .env is optional
        pass

_load_env_file()

DISCORD_BOT_TOKEN = os.getenv("DISCORD_BOT_TOKEN", "")
# Enable Developer Mode in Discord and copy the user ID
TARGET_USER_ID = int(os.getenv("DISCORD_TARGET_USER_ID", "0"))

def _kill_existing_instances():
    """Kill any existing Discord bot instances before starting."""
    try:
        current_pid = os.getpid()
        # On Windows, use tasklist to find Python processes
        result = subprocess.run(
            ['powershell', '-Command', 
             f'Get-WmiObject Win32_Process -Filter "name=\'python.exe\'" | Where-Object {{$_.CommandLine -like "*discord_confirm.py*" -or $_.CommandLine -like "*notify_discord.py*"}} | Select-Object ProcessId,CommandLine | ConvertTo-Json'],
            capture_output=True,
            text=True,
            timeout=5
        )
        
        if result.returncode == 0 and result.stdout.strip():
            import json
            processes = result.stdout.strip()
            if processes:
                # Handle single object (not in array) vs array
                try:
                    proc_list = json.loads(processes)
                    if isinstance(proc_list, dict):
                        proc_list = [proc_list]
                except:
                    proc_list = []
                
                killed_count = 0
                for proc in proc_list:
                    pid = proc.get('ProcessId')
                    if pid and pid != current_pid:
                        try:
                            subprocess.run(['taskkill', '/F', '/PID', str(pid)], 
                                         capture_output=True, timeout=3)
                            killed_count += 1
                        except:
                            pass
                
                if killed_count > 0:
                    print(f"[DISCORD] Killed {killed_count} existing bot instance(s)")
    except Exception as e:
        # Fail silently - not critical if we can't kill existing instances
        pass

"""
Commands:
 - reset | r: stop any running sequence and start RESET_SEQUENCE_SCRIPT
 - stop  | s: stop any running sequence

The default RESET_SEQUENCE_SCRIPT is configured in controllers.config.
"""

# ----------------- Discord Bot Setup -----------------
intents = discord.Intents.default()
intents.message_content = True
intents.dm_messages = True

bot = commands.Bot(command_prefix="!", intents=intents)

# Track pending confirmation state
pending_confirmation = None  # {'user_id': int, 'message_id': int}
IMAGE_TO_SEND = None  # Image path set by notify_discord.py


async def handle_reset(message):
    await message.channel.send("🔄 Reset requested. Restarting sequence...")
    ok, resp = send_manager_cmd(f"STOP_AND_START {RESET_SEQUENCE_SCRIPT}")
    status = f"Manager response: {resp}" if ok else f"Error: {resp}"
    await message.channel.send(status)
    print(f"[DISCORD] User requested RESET. Manager response: {resp}")


async def handle_stop(message):
    await message.channel.send("🛑 Stop requested. Stopping sequence...")
    ok, resp = send_manager_cmd("STOP")
    status = f"Manager response: {resp}" if ok else f"Error: {resp}"
    await message.channel.send(status)
    print(f"[DISCORD] User requested STOP. Manager response: {resp}")


async def handle_control(message, content):
    parts = content.split()
    btn = parts[1].upper() if len(parts) > 1 else None
    hold = parts[2] if len(parts) > 2 else None
    if not btn:
        await message.channel.send("Usage: control <BUTTON> [hold_seconds]")
        return
    cmd = f"CONTROL {btn}" + (f" {hold}" if hold else "")
    ok, resp = send_manager_cmd(cmd)
    status = f"Manager response: {resp}" if ok else f"Error: {resp}"
    await message.channel.send(status)
    print(f"[DISCORD] CONTROL {btn} -> {resp}")


async def handle_peek(message):
    try:
        flag_path = TARGET_DIR / PEEK_FLAG_NAME
        out_path = TARGET_DIR / PEEK_OUTPUT_NAME
        with open(flag_path, "w", encoding="utf-8") as f:
            f.write("peek")
        # small wait loop (polling) for better reliability
        import asyncio

        deadline = time.time() + DISCORD_PEEK_TIMEOUT
        while time.time() < deadline:
            if os.path.exists(out_path):
                break
            await asyncio.sleep(0.1)
        if os.path.exists(out_path):
            # ensure file has content; if zero-length, wait briefly once more
            try:
                size = os.path.getsize(out_path)
            except Exception:
                size = 0
            if size == 0:
                import asyncio
                await asyncio.sleep(0.2)
                try:
                    size = os.path.getsize(out_path)
                except Exception:
                    size = 0
            if size > 0:
                with open(out_path, "rb") as f:
                    file = discord.File(f, filename=out_path.name)
                    await message.channel.send(content="Last viewed frame:", file=file)
                print(f"[DISCORD] Sent on-demand peek image {out_path}")
            else:
                await message.channel.send("Peek image not available yet (empty file).")
        else:
            await message.channel.send("Peek image not available yet.")
    except Exception as e:
        await message.channel.send(f"Error sending peek: {e}")


async def handle_kill(message):
    """Terminate this bot instance."""
    await message.channel.send("🔌 Terminating this bot instance...")
    print("[DISCORD] User requested bot termination")
    try:
        await bot.close()
    except Exception:
        pass
    sys.exit(0)


@bot.event
async def on_message(message):
    # Ignore bot's own messages
    if message.author == bot.user:
        return

    # Only process DMs
    if not isinstance(message.channel, discord.DMChannel):
        return

    content = message.content.strip().lower()

    # Allow utility commands anytime from the target user
    if message.author.id == TARGET_USER_ID:
        if content in ["peek", "p"]:
            await handle_peek(message)
            return
        if content in ["kill", "k"]:
            await handle_kill(message)
            return
        if content.startswith("control ") or content.startswith("c "):
            await handle_control(message, content)
            return

    # For reset/stop, require an active pending confirmation and the target user
    global pending_confirmation
    if pending_confirmation is None:
        return
    if message.author.id != pending_confirmation["user_id"]:
        return

    if content in ["reset", "r"]:
        await handle_reset(message)
        pending_confirmation = None
        try:
            await bot.close()
        except Exception:
            pass
    elif content in ["stop", "s"]:
        await handle_stop(message)
        pending_confirmation = None
        try:
            await bot.close()
        except Exception:
            pass
    else:
        await message.channel.send('Commands: reset (r), stop (s), peek (p), control (c) <BUTTON> [hold], kill (k)')


async def send_image(image_path):
    """Send an image to the target user and wait for yes/no response."""
    global pending_confirmation

    if not os.path.exists(image_path):
        print(f"[DISCORD] Error: Image not found: {image_path}")
        return False

    if TARGET_USER_ID == 0:
        print("[DISCORD] Error: TARGET_USER_ID not configured")
        return False

    try:
        user = await bot.fetch_user(TARGET_USER_ID)
        if user is None:
            print(f"[DISCORD] Error: Could not find user {TARGET_USER_ID}")
            return False

        # Send DM with image
        with open(image_path, "rb") as f:
            file = discord.File(f, filename=os.path.basename(image_path))
            msg = await user.send("Please confirm:", file=file)
            await user.send(
                "Reply with **reset (r)** to restart the configured sequence, or **stop (s)** to stop any running sequence."
            )

        pending_confirmation = {"user_id": user.id, "message_id": msg.id}
        print(f"[DISCORD] Image sent to {user.name}. Waiting for reply...")
        return True

    except discord.Forbidden:
        print(
            f"[DISCORD] Error: Cannot send DM to user {TARGET_USER_ID}. User may have DMs disabled."
        )
        return False
    except Exception as e:
        print(f"[DISCORD] Error sending image: {e}")
        return False


# ----------------- Main Entry Point -----------------
def run_bot():
    """Start the Discord bot."""
    # Kill any existing instances first
    _kill_existing_instances()
    
    if not DISCORD_BOT_TOKEN:
        print("[DISCORD] Error: DISCORD_BOT_TOKEN not configured!")
        print("Set environment variable DISCORD_BOT_TOKEN.")
        return

    print("[DISCORD] Starting bot...")
    bot.run(DISCORD_BOT_TOKEN)


if __name__ == "__main__":
    # If an image path is provided, send it after the bot logs in
    if len(sys.argv) > 1:
        image_path = sys.argv[1]

        async def startup():
            await bot.wait_until_ready()
            await send_image(image_path)

        @bot.event
        async def on_ready():
            print(f"[DISCORD] Bot logged in as {bot.user}")
            await startup()

        run_bot()
    else:
        run_bot()
