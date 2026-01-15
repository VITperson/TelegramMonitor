"""
Telegram Monitor Userbot - Main Entry Point

This userbot monitors specified Telegram groups/channels for keywords
and forwards matching messages to Saved Messages or a log channel.
"""

from pyrogram import Client

import database as db
from config import API_ID, API_HASH, SESSION_NAME
from handlers import register_handlers


def main():
    """Initialize and run the Telegram Monitor Userbot."""
    print("🚀 Starting Telegram Monitor Userbot...")
    
    # Initialize database
    db.init_db()
    
    # Create Pyrogram client
    app = Client(
        name=SESSION_NAME,
        api_id=API_ID,
        api_hash=API_HASH,
    )
    
    # Register all handlers
    register_handlers(app)
    
    print("✅ Bot is running. Send /help in Saved Messages for commands.")
    print("Press Ctrl+C to stop.")
    
    # Run the client
    app.run()


if __name__ == "__main__":
    main()
