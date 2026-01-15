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
from config import LOG_CHANNEL


def register_handlers(app: Client) -> None:
    """Register all handlers with the Pyrogram client."""
    
    # Command handlers - only respond to commands from yourself (Saved Messages)
    @app.on_message(filters.command("add_group") & filters.me & filters.private)
    async def handle_add_group(client: Client, message: Message):
        """Add a group/channel to the monitored list."""
        if len(message.command) < 2:
            await message.reply("⚠️ Usage: `/add_group <link_or_username_or_id>`")
            return
        
        chat_input = message.command[1]
        
        try:
            # Resolve the chat
            chat = await client.get_chat(chat_input)
            chat_id = chat.id
            chat_title = chat.title or chat.first_name or str(chat_id)
            
            if db.add_chat(chat_id, chat_title):
                await message.reply(
                    f"✅ Added **{chat_title}** (`{chat_id}`) to monitoring list."
                )
            else:
                await message.reply(
                    f"ℹ️ **{chat_title}** is already being monitored."
                )
        except (ChannelInvalid, ChannelPrivate):
            await message.reply("❌ Cannot access this channel. Make sure you are a member.")
        except (UsernameNotOccupied, UsernameInvalid):
            await message.reply("❌ Invalid username or link.")
        except PeerIdInvalid:
            await message.reply("❌ Invalid chat ID.")
        except Exception as e:
            await message.reply(f"❌ Error: {e}")
    
    
    @app.on_message(filters.command("remove_group") & filters.me & filters.private)
    async def handle_remove_group(client: Client, message: Message):
        """Remove a group/channel from the monitored list."""
        if len(message.command) < 2:
            await message.reply("⚠️ Usage: `/remove_group <link_or_username_or_id>`")
            return
        
        chat_input = message.command[1]
        
        try:
            # Resolve the chat
            chat = await client.get_chat(chat_input)
            chat_id = chat.id
            chat_title = chat.title or chat.first_name or str(chat_id)
            
            if db.remove_chat(chat_id):
                await message.reply(
                    f"✅ Removed **{chat_title}** from monitoring list."
                )
            else:
                await message.reply(
                    f"ℹ️ **{chat_title}** was not in the monitoring list."
                )
        except Exception as e:
            # If we can't resolve, try using the input directly as an ID
            try:
                chat_id = int(chat_input)
                if db.remove_chat(chat_id):
                    await message.reply(f"✅ Removed chat `{chat_id}` from monitoring list.")
                else:
                    await message.reply(f"ℹ️ Chat `{chat_id}` was not in the monitoring list.")
            except ValueError:
                await message.reply(f"❌ Error: {e}")
    
    
    @app.on_message(filters.command("add_keyword") & filters.me & filters.private)
    async def handle_add_keyword(client: Client, message: Message):
        """Add one or more keywords to track (comma-separated)."""
        if len(message.command) < 2:
            await message.reply("⚠️ Usage: `/add_keyword <word>` or `/add_keyword word1, word2, word3`")
            return
        
        # Join all parts after command and split by comma
        raw_input = " ".join(message.command[1:])
        keywords = [kw.strip().lower() for kw in raw_input.split(",") if kw.strip()]
        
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
    
    
    @app.on_message(filters.command("remove_keyword") & filters.me & filters.private)
    async def handle_remove_keyword(client: Client, message: Message):
        """Remove a keyword from tracking."""
        if len(message.command) < 2:
            await message.reply("⚠️ Usage: `/remove_keyword <word>`")
            return
        
        keyword = " ".join(message.command[1:]).lower().strip()
        
        if db.remove_keyword(keyword):
            await message.reply(f"✅ Removed keyword: **{keyword}**")
        else:
            await message.reply(f"ℹ️ Keyword **{keyword}** was not in the list.")
    
    
    @app.on_message(filters.command("list") & filters.me & filters.private)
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
    
    
    @app.on_message(filters.command("help") & filters.me & filters.private)
    async def handle_help(client: Client, message: Message):
        """Show help message."""
        help_text = """
🤖 **Telegram Monitor Userbot**

**Commands:**
• `/add_group <link_or_id>` - Start monitoring a chat
• `/remove_group <link_or_id>` - Stop monitoring a chat
• `/add_keyword <word>` - Add a keyword to track
• `/remove_keyword <word>` - Remove a keyword
• `/list` - Show all monitored chats and keywords
• `/help` - Show this help message

**How it works:**
Send commands in Saved Messages. When a message containing any keyword appears in a monitored chat, it will be forwarded here.
        """
        await message.reply(help_text.strip())
    
    
    # Message monitoring handler
    @app.on_message(filters.group | filters.channel)
    async def handle_incoming_message(client: Client, message: Message):
        """Monitor messages in groups/channels for keywords."""
        # Check if this chat is being monitored
        monitored_chat_ids = db.get_chat_ids()
        if message.chat.id not in monitored_chat_ids:
            return
        
        # Get message text (handle None)
        text = message.text or message.caption or ""
        if not text:
            return
        
        # Check for keyword matches (case-insensitive)
        keywords = db.get_keywords()
        text_lower = text.lower()
        
        matched_keywords = [kw for kw in keywords if kw in text_lower]
        
        if matched_keywords:
            # Forward the message
            try:
                await message.forward(LOG_CHANNEL)
                
                # Also send a notification with context
                chat_title = message.chat.title or "Unknown"
                notification = (
                    f"🔔 **Keyword Match Found!**\n\n"
                    f"**Chat:** {chat_title}\n"
                    f"**Keywords:** {', '.join(matched_keywords)}\n"
                    f"**Link:** {message.link or 'N/A'}"
                )
                await client.send_message(LOG_CHANNEL, notification)
                
            except Exception as e:
                print(f"Error forwarding message: {e}")
