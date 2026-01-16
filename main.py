"""
Telegram Monitor Userbot - Main Entry Point

This userbot monitors specified Telegram groups/channels for keywords
and forwards matching messages to Saved Messages or a log channel.
"""

from pyrogram import Client, idle

import database as db
from config import API_ID, API_HASH, SESSION_NAME
from handlers import register_handlers
from monitor import MessageMonitor


async def warmup_chats(app: Client) -> None:
    """
    Pre-load all monitored chats into Pyrogram's peer cache.
    This prevents 'Peer id invalid' errors when receiving messages.
    """
    chats = db.get_chats()
    if not chats:
        print("📋 No chats to warm up.")
        return
    
    print(f"🔄 Warming up {len(chats)} monitored chat(s)...")
    
    for chat_id, chat_title in chats:
        try:
            # get_chat forces Pyrogram to fetch and cache the peer info
            chat = await app.get_chat(chat_id)
            print(f"  ✓ Cached: {chat_title} (type: {chat.type})")
        except Exception as e:
            print(f"  ⚠️ Could not cache {chat_title} ({chat_id}): {e}")
    
    print("✅ Warmup complete.")


async def main_async():
    """Async main function to properly warm up chats."""
    print("🚀 Starting Telegram Monitor Userbot...")
    
    # Initialize database
    db.init_db()
    
    # Create Pyrogram client
    app = Client(
        name=SESSION_NAME,
        api_id=API_ID,
        api_hash=API_HASH,
    )
    
    # Register command handlers (for /add_group, /list, etc.)
    register_handlers(app)
    
    print("📡 Starting Pyrogram client...")
    
    # Start the client
    await app.start()
    print(f"✅ Logged in as: {app.me.first_name} (@{app.me.username or 'no username'})")
    
    # Warm up chats
    await warmup_chats(app)
    
    # Start the polling-based message monitor
    # Poll every 15 seconds for new messages
    monitor = MessageMonitor(app, poll_interval=15)
    await monitor.start()
    
    print("✅ Bot is running. Send /help in Saved Messages for commands.")
    print("Press Ctrl+C to stop.")
    
    # Use Pyrogram's idle() to keep the client running
    try:
        await idle()
    finally:
        await monitor.stop()
        await app.stop()


def main():
    """Initialize and run the Telegram Monitor Userbot."""
    import asyncio
    asyncio.run(main_async())


if __name__ == "__main__":
    main()
