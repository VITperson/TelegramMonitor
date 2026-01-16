"""
Polling-based message monitor.
Periodically checks monitored chats for new messages with keywords.
"""

import asyncio
from datetime import datetime, timezone
from typing import Optional

from pyrogram import Client
from pyrogram.types import Message

import database as db
from config import LOG_CHANNEL, BOT_TOKEN


class MessageMonitor:
    """Polls monitored chats for new messages containing keywords."""
    
    def __init__(self, client: Client, poll_interval: int = 15):
        """
        Initialize the monitor.
        
        Args:
            client: Pyrogram userbot client
            poll_interval: Seconds between polling cycles
        """
        self.client = client
        self.poll_interval = poll_interval
        self.last_message_ids: dict[int, int] = {}  # chat_id -> last_seen_message_id
        self.running = False
        self._task: Optional[asyncio.Task] = None
        
        # Initialize bot helper for notifications if token is available
        self.bot_client = None
        if BOT_TOKEN:
            self.bot_client = Client(
                "notification_bot", # This will create notification_bot.session
                api_id=client.api_id,
                api_hash=client.api_hash,
                bot_token=BOT_TOKEN
            )
            
            # Add a simple handler so the bot "meets" you
            @self.bot_client.on_message()
            async def _bot_meet(client, message):
                print(f"🤖 Bot assistant met user: {message.from_user.first_name} (ID: {message.from_user.id})")
    
    async def start(self):
        """Start the polling loop."""
        if self.running:
            return
        
        self.running = True
        
        # Start bot client if available
        if self.bot_client:
            await self.bot_client.start()
            print("🤖 Notification bot assistant started")
        
        # Initialize last message IDs for all monitored chats
        await self._initialize_last_message_ids()
        
        # Start polling loop
        self._task = asyncio.create_task(self._poll_loop())
        print(f"📡 Message monitor started (polling every {self.poll_interval}s)")
    
    async def stop(self):
        """Stop the polling loop."""
        self.running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        
        if self.bot_client:
            await self.bot_client.stop()
            
        print("📡 Message monitor stopped")
    
    async def _initialize_last_message_ids(self):
        """Get the current last message ID for each monitored chat."""
        chats = db.get_chats()
        
        for chat_id, chat_title in chats:
            try:
                # Get the most recent message to establish baseline
                async for message in self.client.get_chat_history(chat_id, limit=1):
                    self.last_message_ids[chat_id] = message.id
                    print(f"  📌 {chat_title}: starting from message #{message.id}")
                    break
                else:
                    self.last_message_ids[chat_id] = 0
                    print(f"  📌 {chat_title}: no messages yet")
            except Exception as e:
                print(f"  ⚠️ Could not init {chat_title}: {e}")
                self.last_message_ids[chat_id] = 0
    
    async def _poll_loop(self):
        """Main polling loop."""
        while self.running:
            try:
                await self._check_all_chats()
            except Exception as e:
                print(f"⚠️ Error in poll loop: {e}")
            
            await asyncio.sleep(self.poll_interval)
    
    async def _check_all_chats(self):
        """Check all monitored chats for new messages."""
        chats = db.get_chats()
        keywords = db.get_keywords()
        
        if not keywords:
            return
        
        results = []
        for chat_id, chat_title in chats:
            try:
                count = await self._check_chat(chat_id, chat_title, keywords)
                results.append(f"{chat_title}: {count}")
            except Exception as e:
                results.append(f"{chat_title}: error")
                print(f"⚠️ Error checking {chat_title}: {e}")
        
        if results:
            timestamp = datetime.now().strftime("%H:%M:%S")
            print(f"⏳ [{timestamp}] Запрос сообщений: {', '.join(results)}")
    
    async def _check_chat(self, chat_id: int, chat_title: str, keywords: list[str]) -> int:
        """
        Check a single chat for new messages with keywords.
        Returns the number of new messages processed.
        """
        last_id = self.last_message_ids.get(chat_id, 0)
        new_messages = []
        
        # Fetch recent messages (up to 100)
        try:
            async for message in self.client.get_chat_history(chat_id, limit=100):
                if message.id <= last_id:
                    break
                new_messages.append(message)
        except Exception as e:
            raise e
        
        if not new_messages:
            return 0
        
        # Update last seen message ID
        self.last_message_ids[chat_id] = new_messages[0].id
        
        # Process in chronological order (oldest first)
        for message in reversed(new_messages):
            await self._process_message(message, chat_title, keywords)
            
        return len(new_messages)
    
    async def _process_message(self, message: Message, chat_title: str, keywords: list[str]):
        """Process a message and notify if it contains keywords."""
        # Get message text
        text = message.text or message.caption or ""
        if not text:
            return
        
        text_lower = text.lower()
        
        # Check for keyword matches
        matched_keywords = [kw for kw in keywords if kw in text_lower]
        
        if not matched_keywords:
            return
        
        print(f"🎯 MATCH in {chat_title}: {matched_keywords}")
        
        try:
            notification = (
                f"🔔 **Keyword Match Found!**\n\n"
                f"**Chat:** {chat_title}\n"
                f"**Keywords:** {', '.join(matched_keywords)}\n"
                f"**Link:** {message.link or 'N/A'}\n\n"
                f"**Message:**\n{text}"
            )
            
            # Send notification via bot if available, otherwise via userbot
            target_client = self.bot_client if self.bot_client else self.client
            await target_client.send_message(LOG_CHANNEL, notification)
            
            print(f"   ✅ Notification sent via {'Bot' if self.bot_client else 'Userbot'}")
            
        except Exception as e:
            print(f"   ❌ Error sending notification: {e}")
