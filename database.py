"""
Database module for Telegram Monitor Userbot.
Uses SQLite to persist monitored chats and keywords.
"""

import sqlite3
from typing import List, Tuple, Optional
from config import DB_PATH


def get_connection() -> sqlite3.Connection:
    """Get a database connection."""
    return sqlite3.connect(DB_PATH)


def init_db() -> None:
    """Initialize the database and create tables if they don't exist."""
    conn = get_connection()
    cursor = conn.cursor()
    
    # Create monitored_chats table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS monitored_chats (
            chat_id INTEGER PRIMARY KEY,
            chat_title TEXT NOT NULL
        )
    """)
    
    # Create keywords table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS keywords (
            keyword TEXT PRIMARY KEY
        )
    """)
    
    conn.commit()
    conn.close()
    print("Database initialized successfully.")


# --- Chat Management ---

def add_chat(chat_id: int, chat_title: str) -> bool:
    """
    Add a chat to the monitored list.
    Returns True if added, False if already exists.
    """
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "INSERT INTO monitored_chats (chat_id, chat_title) VALUES (?, ?)",
            (chat_id, chat_title)
        )
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False  # Already exists
    finally:
        conn.close()


def remove_chat(chat_id: int) -> bool:
    """
    Remove a chat from the monitored list.
    Returns True if removed, False if not found.
    """
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM monitored_chats WHERE chat_id = ?", (chat_id,))
    removed = cursor.rowcount > 0
    conn.commit()
    conn.close()
    return removed


def get_chats() -> List[Tuple[int, str]]:
    """Get all monitored chats as a list of (chat_id, chat_title) tuples."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT chat_id, chat_title FROM monitored_chats")
    chats = cursor.fetchall()
    conn.close()
    return chats


def get_chat_ids() -> set:
    """Get a set of all monitored chat IDs for fast lookup."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT chat_id FROM monitored_chats")
    chat_ids = {row[0] for row in cursor.fetchall()}
    conn.close()
    return chat_ids


# --- Keyword Management ---

def add_keyword(keyword: str) -> bool:
    """
    Add a keyword to track (stored lowercase).
    Returns True if added, False if already exists.
    """
    keyword = keyword.lower().strip()
    if not keyword:
        return False
    
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("INSERT INTO keywords (keyword) VALUES (?)", (keyword,))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False  # Already exists
    finally:
        conn.close()


def remove_keyword(keyword: str) -> bool:
    """
    Remove a keyword from tracking.
    Returns True if removed, False if not found.
    """
    keyword = keyword.lower().strip()
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM keywords WHERE keyword = ?", (keyword,))
    removed = cursor.rowcount > 0
    conn.commit()
    conn.close()
    return removed


def get_keywords() -> List[str]:
    """Get all tracked keywords as a list."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT keyword FROM keywords")
    keywords = [row[0] for row in cursor.fetchall()]
    conn.close()
    return keywords
