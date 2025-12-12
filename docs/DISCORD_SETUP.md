# Discord Confirmation Integration

Send screenshots to Discord for user confirmation before running controller sequences.

## Setup

### 1. Install discord.py

```powershell
python -m pip install discord.py
```

### 2. Create a Discord Bot

1. Go to https://discord.com/developers/applications
2. Click "New Application" and give it a name
3. Go to the "Bot" tab
4. Click "Add Bot"
5. Under "Token", click "Copy" to copy your bot token
6. Enable these Privileged Gateway Intents:
   - Message Content Intent
7. Go to "OAuth2" > "URL Generator"
8. Select scopes: `bot`
9. Select bot permissions: `Send Messages`, `Read Messages/View Channels`
10. Copy the generated URL and open it in your browser to invite the bot to your server

### 3. Get Your Discord User ID

1. Enable Developer Mode in Discord:
   - User Settings > Advanced > Developer Mode
2. Right-click your username and select "Copy User ID"

### 4. Configure the Bot

Set environment variables (or edit `discord_confirm.py` directly):

```powershell
# Set your bot token
$env:DISCORD_BOT_TOKEN = "your_bot_token_here"

# Set your user ID
$env:DISCORD_TARGET_USER_ID = "your_user_id_here"
```

Or edit `discord_confirm.py` and replace:
- `DISCORD_BOT_TOKEN = 'YOUR_BOT_TOKEN_HERE'`
- `TARGET_USER_ID = 0`

### 5. Configure the Script to Run

Edit `discord_confirm.py` and change:
```python
SCRIPT_ON_YES = 'sequences/shinyspam.py'  # Change to your desired script
```

## Usage

### Option 1: Run the bot and send from command line

Start the bot and send an image in one command:
```powershell
python discord_confirm.py target.png
```

### Option 2: Use the helper script

```powershell
python notify_discord.py target.png
```

### Option 3: Run bot separately and trigger programmatically

1. Start the bot:
```powershell
python discord_confirm.py
```

2. From another Python script:
```python
import asyncio
from discord_confirm import send_image

# Send image and wait for confirmation
asyncio.run(send_image('screenshot.png'))
```

## How It Works

1. Bot sends the PNG file to the specified Discord user via DM
2. Bot sends a follow-up message asking for confirmation
3. User replies with:
   - **"yes"** or **"y"** → Bot tells controller_manager to `STOP_AND_START <script>`
   - **"no"** or **"n"** → Bot tells controller_manager to `STOP` all scripts
4. Bot confirms the action in Discord

## Integration with Scene Detector

To trigger Discord notifications from the scene detector, you can:

1. Add a target in `scenedetect.py` that launches `notify_discord.py`:
```python
TARGET_SCRIPT_MAP = {
    "shiny_pokemon.png": "notify_discord.py shiny_pokemon.png",
    # ... other targets
}
```

Or for better control, modify a sequence script to call the Discord notifier when a certain condition is met.

## Troubleshooting

- **Bot not responding**: Make sure the bot is invited to your server and has permission to send DMs
- **Cannot send DM**: The target user must:
  - Share a server with the bot
  - Have DMs enabled in Privacy Settings
- **Token errors**: Verify your bot token is correct and not expired
- **User ID errors**: Make sure you copied the User ID correctly (it should be a long number)

## Files

- `discord_confirm.py` - Main Discord bot that handles sending images and receiving confirmations
- `notify_discord.py` - Helper script to send notifications from command line
- `DISCORD_SETUP.md` - This file
