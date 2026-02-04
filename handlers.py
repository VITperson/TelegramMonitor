"""
Handler module for Telegram Monitor Userbot.
Contains command handlers and message monitoring logic.
"""

from pyrogram import Client, filters
from pyrogram.types import Message
from pyrogram.errors import (
    ChannelInvalid,
    ChannelPrivate,
    UsernameNotOccupied,
    UsernameInvalid,
    PeerIdInvalid,
)

import database as db
from config import LOG_CHANNEL, CONTROL_CHAT_ID


def _control_filter():
    """Build a filter so this instance listens only in a dedicated control chat.

    NOTE: control chat may be a private chat *or a group*. So we must not require
    filters.private.
    """
    if CONTROL_CHAT_ID:
        try:
            return filters.me & filters.chat(int(CONTROL_CHAT_ID))
        except Exception:
            # If misconfigured, fall back to default behavior.
            return filters.me

    # Default legacy behavior: accept commands from yourself in private (Saved Messages)
    return filters.me & filters.private


def register_handlers(app: Client) -> None:
    """Register all handlers with the Pyrogram client."""

    CONTROL = _control_filter()

    # Command handlers - only respond to commands from yourself in the control chat
    @app.on_message(filters.command("add_group") & CONTROL)
    async def handle_add_group(client: Client, message: Message):
        """Add one or more groups/channels to the monitored list.

        Supports:
          /add_group <chat1> <chat2> ...
        where each chat can be a link, @username, or numeric id.
        """
        if len(message.command) < 2:
            await message.reply("⚠️ Usage: `/add_group <link_or_username_or_id> [more...]`")
            return

        inputs = message.command[1:]
        added = []
        already = []
        failed = []

        for chat_input in inputs:
            try:
                chat = await client.get_chat(chat_input)
                chat_id = chat.id
                chat_title = chat.title or chat.first_name or str(chat_id)

                if db.add_chat(chat_id, chat_title):
                    added.append(f"{chat_title} (`{chat_id}`)")
                else:
                    already.append(f"{chat_title} (`{chat_id}`)")
            except (ChannelInvalid, ChannelPrivate):
                failed.append(f"{chat_input}: no access (join first)")
            except (UsernameNotOccupied, UsernameInvalid):
                failed.append(f"{chat_input}: invalid")
            except PeerIdInvalid:
                failed.append(f"{chat_input}: invalid id")
            except Exception as e:
                failed.append(f"{chat_input}: {e}")

        parts = []
        if added:
            parts.append("✅ Added:\n" + "\n".join(["  • " + x for x in added]))
        if already:
            parts.append("ℹ️ Already monitored:\n" + "\n".join(["  • " + x for x in already]))
        if failed:
            parts.append("❌ Failed:\n" + "\n".join(["  • " + x for x in failed]))

        await message.reply("\n\n".join(parts) if parts else "ℹ️ Nothing to do")
    
    
    @app.on_message(filters.command("remove_group") & CONTROL)
    async def handle_remove_group(client: Client, message: Message):
        """Remove a group/channel from the monitored list."""
        if len(message.command) < 2:
            await message.reply("⚠️ Usage: `/remove_group <link_or_username_or_id> [more...]`")
            return

        inputs = message.command[1:]
        removed = []
        not_found = []
        failed = []

        for chat_input in inputs:
            try:
                # Resolve the chat
                chat = await client.get_chat(chat_input)
                chat_id = chat.id
                chat_title = chat.title or chat.first_name or str(chat_id)

                if db.remove_chat(chat_id):
                    removed.append(f"{chat_title} (`{chat_id}`)")
                else:
                    not_found.append(f"{chat_title} (`{chat_id}`)")
            except Exception:
                # If we can't resolve, try using the input directly as an ID
                try:
                    chat_id = int(chat_input)
                    if db.remove_chat(chat_id):
                        removed.append(f"`{chat_id}`")
                    else:
                        not_found.append(f"`{chat_id}`")
                except Exception as e:
                    failed.append(f"{chat_input}: {e}")

        parts = []
        if removed:
            parts.append("✅ Removed:\n" + "\n".join(["  • " + x for x in removed]))
        if not_found:
            parts.append("ℹ️ Not in list:\n" + "\n".join(["  • " + x for x in not_found]))
        if failed:
            parts.append("❌ Failed:\n" + "\n".join(["  • " + x for x in failed]))

        await message.reply("\n\n".join(parts) if parts else "ℹ️ Nothing to do")
    
    
    @app.on_message(filters.command("add_keyword") & CONTROL)
    async def handle_add_keyword(client: Client, message: Message):
        """Add one or more keywords to track.

        Supports:
          /add_keyword word1 word2 word3
          /add_keyword word1, word2, word3
        """
        if len(message.command) < 2:
            await message.reply("⚠️ Usage: `/add_keyword <word> [more...]` (spaces or commas)")
            return

        raw_input = " ".join(message.command[1:]).strip()

        # Accept both commas and spaces.
        parts = []
        for chunk in raw_input.split(","):
            chunk = chunk.strip()
            if not chunk:
                continue
            parts.extend([p for p in chunk.split() if p])

        keywords = [kw.strip().lower() for kw in parts if kw.strip()]

        if not keywords:
            await message.reply("⚠️ No valid keywords provided.")
            return
        
        added = []
        existing = []
        
        for keyword in keywords:
            if db.add_keyword(keyword):
                added.append(keyword)
            else:
                existing.append(keyword)
        
        response = ""
        if added:
            response += f"✅ Added: **{', '.join(added)}**\n"
        if existing:
            response += f"ℹ️ Already exist: {', '.join(existing)}"
        
        await message.reply(response.strip())
    
    
    @app.on_message(filters.command("remove_keyword") & CONTROL)
    async def handle_remove_keyword(client: Client, message: Message):
        """Remove one or more keywords from tracking.

        Supports:
          /remove_keyword word1
          /remove_keyword word1 word2 word3
          /remove_keyword word1, word2, word3
        """
        if len(message.command) < 2:
            await message.reply("⚠️ Usage: `/remove_keyword <word> [more...]` (spaces or commas)")
            return

        raw_input = " ".join(message.command[1:]).strip()

        parts = []
        for chunk in raw_input.split(","):
            chunk = chunk.strip()
            if not chunk:
                continue
            parts.extend([p for p in chunk.split() if p])

        keywords = [kw.strip().lower() for kw in parts if kw.strip()]

        if not keywords:
            await message.reply("⚠️ No valid keywords provided.")
            return

        removed = []
        not_found = []

        for keyword in keywords:
            if db.remove_keyword(keyword):
                removed.append(keyword)
            else:
                not_found.append(keyword)

        resp_parts = []
        if removed:
            resp_parts.append(f"✅ Removed: **{', '.join(removed)}**")
        if not_found:
            resp_parts.append(f"ℹ️ Not in list: {', '.join(not_found)}")

        await message.reply("\n".join(resp_parts).strip() or "ℹ️ Nothing to do")
    
    
    @app.on_message(filters.command("list") & CONTROL)
    async def handle_list(client: Client, message: Message):
        """Show all monitored groups and keywords."""
        chats = db.get_chats()
        keywords = db.get_keywords()
        
        response = "📋 **Telegram Monitor Status**\n\n"
        
        # Monitored chats
        response += "**📡 Monitored Chats:**\n"
        if chats:
            for chat_id, chat_title in chats:
                response += f"  • {chat_title} (`{chat_id}`)\n"
        else:
            response += "  _No chats monitored yet._\n"
        
        response += "\n**🔑 Keywords:**\n"
        if keywords:
            for kw in keywords:
                response += f"  • `{kw}`\n"
        else:
            response += "  _No keywords set._\n"
        
        await message.reply(response)
    
    
    @app.on_message(filters.command("help") & CONTROL)
    async def handle_help(client: Client, message: Message):
        """Show help message."""
        help_text = """
🤖 **Telegram Monitor Userbot**

**Commands:**
• `/add_group <link_or_id>` - Start monitoring a chat
• `/remove_group <link_or_id>` - Stop monitoring a chat
• `/add_keyword <word> [more...]` - Add keyword(s) (spaces or commas)
• `/remove_keyword <word> [more...]` - Remove keyword(s) (spaces or commas)
• `/list` - Show all monitored chats and keywords
• `/id` - Show current chat ID (for notifications)
• `/help` - Show this help message

**How it works:**
Send commands in Saved Messages. When a message containing any keyword appears in a monitored chat, it will be forwarded here (or to your log channel).
        """
        await message.reply(help_text.strip())
    
    @app.on_message(filters.command("id") & CONTROL)
    async def handle_id(client: Client, message: Message):
        """Show the current chat ID."""
        await message.reply(f"📍 Current chat ID: `{message.chat.id}`")
