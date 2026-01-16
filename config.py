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

# Database path
DB_PATH = os.getenv("DB_PATH", "monitor.db")
