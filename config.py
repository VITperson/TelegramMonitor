"""
Configuration module for Telegram Monitor Userbot.
Loads environment variables from .env file.
"""

import os
import sys
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()


def get_required_env(key: str) -> str:
    """Get a required environment variable or exit with error."""
    value = os.getenv(key)
    if not value:
        print(f"Error: Missing required environment variable: {key}")
        print("Please check your .env file.")
        sys.exit(1)
    return value


# Required credentials
API_ID = int(get_required_env("API_ID"))
API_HASH = get_required_env("API_HASH")

# Optional settings
SESSION_NAME = os.getenv("SESSION_NAME", "monitor_userbot")
LOG_CHANNEL = os.getenv("LOG_CHANNEL", "me")  # "me" = Saved Messages
BOT_TOKEN = os.getenv("BOT_TOKEN")

# Optional: personal alert routing (second-stage filter)
# If set, the monitor can DM you (by user id) when a message in LOG_CHANNEL
# looks like a real power-outage notice for the target location.
ALERT_USER_ID = os.getenv("ALERT_USER_ID")  # e.g. 323515998
ALERTS_ENABLED = os.getenv("ALERTS_ENABLED", "1").strip().lower() not in ("0", "false", "no")

# Optional: send owner alerts via the Nimbus bot (so messages arrive in this chat)
NIMBUS_BOT_TOKEN = os.getenv("NIMBUS_BOT_TOKEN")

# Control chat for commands (so multiple monitors don't react to the same /add_group, etc.)
# If set, commands will be accepted ONLY in this chat id.
CONTROL_CHAT_ID = os.getenv("CONTROL_CHAT_ID")  # e.g. -1001234567890

# Database path
DB_PATH = os.getenv("DB_PATH", "monitor.db")
