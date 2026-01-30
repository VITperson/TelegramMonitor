"""
Polling-based message monitor.
Periodically checks monitored chats for new messages with keywords.
"""

import asyncio
import re
from datetime import datetime, timezone
from typing import Optional

import requests

from pyrogram import Client
from pyrogram.types import Message
from pyrogram.errors import PeerIdInvalid

import database as db
from config import LOG_CHANNEL, BOT_TOKEN, ALERT_USER_ID, ALERTS_ENABLED, NIMBUS_BOT_TOKEN


def _has_any(text: str, terms: list[str]) -> bool:
    return any(t in text for t in terms)


def _infer_time_phrase(text_lower: str) -> str | None:
    """Best-effort time extraction for a human-ish summary."""
    # Explicit times like 14:00 / 14.00 / 14-00
    m = re.search(r"\b([01]?\d|2[0-3])[:.\-]([0-5]\d)\b", text_lower)
    if m:
        return f"в {m.group(1)}:{m.group(2)}"

    # Ranges like 14:00-18:00
    m = re.search(r"\b([01]?\d|2[0-3])[:.\-]([0-5]\d)\s*[–-]\s*([01]?\d|2[0-3])[:.\-]([0-5]\d)\b", text_lower)
    if m:
        return f"с {m.group(1)}:{m.group(2)} до {m.group(3)}:{m.group(4)}"

    if "после обеда" in text_lower:
        return "после обеда"
    if "утром" in text_lower:
        return "утром"
    if "днем" in text_lower or "днём" in text_lower:
        return "днём"
    if "вечером" in text_lower:
        return "вечером"
    if "ночью" in text_lower:
        return "ночью"

    if "сегодня" in text_lower:
        return "сегодня"
    if "завтра" in text_lower:
        return "завтра"
    if "послезавтра" in text_lower:
        return "послезавтра"

    return None


def _is_takaishvili_outage(text_lower: str) -> bool:
    """Heuristic filter: does this look like a power-outage notice for Takaishvili."""
    # Location markers
    loc_terms = [
        "такаишвили",
        "takaishvili",
        "ტაკაიშვილი",
        "ტაკაიშვილის",
    ]

    # Outage markers
    outage_terms = [
        "отключение",
        "без света",
        "без электричества",
        "электричество",
        "электроэнерг",
        "свет",
        "авария",
        "плановое",
        "deni",
        "გათიშვა",
        "ელექტრო",
    ]

    if not _has_any(text_lower, loc_terms):
        return False

    # Require at least one outage marker
    if not _has_any(text_lower, outage_terms):
        return False

    # Try to avoid false positives like "светофор" etc.
    if "светофор" in text_lower:
        return False

    return True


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

            # Try to pre-cache the log channel for the bot to avoid PEER_ID_INVALID
            try:
                await self.bot_client.get_chat(LOG_CHANNEL)
            except Exception as e:
                print(f"⚠️ Bot could not access LOG_CHANNEL yet ({LOG_CHANNEL}): {e}")
        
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
            
            # Prefer bot for notifications (cleaner), but fall back to userbot
            # if the bot isn't "met" with the peer yet.
            sent_to_log = False
            if self.bot_client:
                try:
                    await self.bot_client.send_message(LOG_CHANNEL, notification)
                    print("   ✅ Notification sent via Bot")
                    sent_to_log = True
                except PeerIdInvalid as e:
                    print(f"   ⚠️ Bot cannot reach LOG_CHANNEL yet (PeerIdInvalid): {e} — falling back to userbot")
                except Exception as e:
                    print(f"   ⚠️ Bot send failed: {e} — falling back to userbot")

            if not sent_to_log:
                await self.client.send_message(LOG_CHANNEL, notification)
                print("   ✅ Notification sent via Userbot")

            # Second-stage: DM the owner only if the message looks like a real
            # Takaishvili power outage notice.
            await self._maybe_send_owner_alert(text)
            
        except Exception as e:
            print(f"   ❌ Error sending notification: {e}")

    async def _maybe_send_owner_alert(self, text: str) -> None:
        """Second-stage filter: decide whether to DM the owner about this alert."""
        if not ALERTS_ENABLED:
            return
        if not ALERT_USER_ID:
            return

        text_lower = text.lower()

        if not _is_takaishvili_outage(text_lower):
            return

        when = _infer_time_phrase(text_lower)
        when_part = f" {when}" if when else ""

        msg = (
            "⚡️ Пришло сообщение и вероятно скоро отключат свет на Такаишвили."
            f"{when_part}."
            "\n\n"
            "Источник (фрагмент):\n"
            f"{text[:900]}"
        )

        try:
            target = int(ALERT_USER_ID)
        except Exception:
            print(f"⚠️ ALERT_USER_ID is not an int: {ALERT_USER_ID}")
            return

        # 1) Best: send via Nimbus bot token so it lands in this chat.
        if NIMBUS_BOT_TOKEN:
            try:
                r = requests.post(
                    f"https://api.telegram.org/bot{NIMBUS_BOT_TOKEN}/sendMessage",
                    json={"chat_id": target, "text": msg},
                    timeout=10,
                )
                if r.ok and r.json().get("ok"):
                    print("   ✅ Owner alert sent via Nimbus bot API")
                    return
                print(f"   ⚠️ Nimbus bot API send failed: {r.status_code} {r.text[:200]}")
            except Exception as e:
                print(f"   ⚠️ Nimbus bot API error: {e}")

        # 2) Next: notification bot (pushes), if it can DM you.
        if self.bot_client:
            try:
                await self.bot_client.send_message(target, msg)
                print("   ✅ Owner alert sent via Bot")
                return
            except Exception as e:
                print(f"   ⚠️ Owner alert via Bot failed: {e}")

        # 3) Last resort: userbot DM.
        try:
            await self.client.send_message(target, msg)
            print("   ✅ Owner alert sent via Userbot")
        except Exception as e:
            print(f"   ❌ Owner alert via Userbot failed: {e}")
