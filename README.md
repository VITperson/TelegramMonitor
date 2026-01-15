# Telegram Monitor Userbot

A Telegram userbot that monitors specified groups and channels for user-defined keywords. When a match is found, the message is forwarded to your Saved Messages (or a custom log channel).

## Features

- **Monitor multiple groups/channels** - Add public or private chats you're a member of
- **Keyword tracking** - Case-insensitive keyword matching
- **Instant notifications** - Messages are forwarded with context
- **Persistent storage** - Settings saved in SQLite database
- **Easy control** - Manage everything via chat commands

## Prerequisites

- Python 3.9+
- A Telegram account
- Telegram API credentials (API_ID and API_HASH)

## Getting API Credentials

1. Go to [https://my.telegram.org](https://my.telegram.org)
2. Log in with your phone number
3. Click on **API Development Tools**
4. Create a new application (any name/short name works)
5. Copy your `api_id` and `api_hash`

## Installation

1. **Clone or download this project:**
   ```bash
   cd TelegramMonitor
   ```

2. **Create a virtual environment (recommended):**
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment:**
   ```bash
   cp .env.example .env
   ```
   Edit `.env` and add your API_ID and API_HASH:
   ```
   API_ID=your_api_id
   API_HASH=your_api_hash
   ```

## Usage

1. **Start the bot:**
   ```bash
   python main.py
   ```

2. **First run:** You'll be asked to enter your phone number and verification code.

3. **Control the bot:** Open your Telegram **Saved Messages** and send commands:

## Commands

| Command | Description |
|---------|-------------|
| `/add_group <link_or_id>` | Start monitoring a group/channel |
| `/remove_group <link_or_id>` | Stop monitoring a group/channel |
| `/add_keyword <word>` | Add a keyword to track |
| `/remove_keyword <word>` | Remove a keyword |
| `/list` | Show all monitored chats and keywords |
| `/help` | Show help message |

## Examples

```
/add_group @telegram
/add_group https://t.me/some_channel
/add_group -1001234567890

/add_keyword bitcoin
/add_keyword breaking news

/list
```

## Configuration Options

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `API_ID` | Yes | - | Telegram API ID |
| `API_HASH` | Yes | - | Telegram API Hash |
| `SESSION_NAME` | No | `monitor_userbot` | Session file name |
| `LOG_CHANNEL` | No | `me` | Where to forward matches (`me` = Saved Messages) |
| `DB_PATH` | No | `monitor.db` | SQLite database path |

## File Structure

```
TelegramMonitor/
├── main.py          # Entry point
├── config.py        # Configuration loader
├── database.py      # SQLite database layer
├── handlers.py      # Command & message handlers
├── requirements.txt # Dependencies
├── .env.example     # Example configuration
├── .env             # Your configuration (gitignored)
└── README.md        # This file
```

## Notes

- The bot only responds to commands sent by yourself in private (Saved Messages)
- Keywords are case-insensitive
- You must be a member of private groups/channels to monitor them
- The session file (`*.session`) contains your login - keep it secure

## Troubleshooting

**"Cannot access this channel"** - Make sure you've joined the group/channel

**"Invalid username"** - Check the spelling, or use the numeric chat ID

**No matches forwarded** - Use `/list` to verify your settings

## License

MIT License
