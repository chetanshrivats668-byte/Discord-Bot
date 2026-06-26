import os
import aiosqlite
import datetime
from typing import Dict, Any, Optional, List, Tuple
from utils.logger import setup_logger

logger = setup_logger("DatabaseService")

class DatabaseService:
    def __init__(self, db_path: str):
        self.db_path = db_path
        self.conn: Optional[aiosqlite.Connection] = None

    async def initialize(self) -> None:
        """Create the database directory and tables if they don't exist."""
        db_dir = os.path.dirname(self.db_path)
        if db_dir and not os.path.exists(db_dir):
            os.makedirs(db_dir)

        self.conn = await aiosqlite.connect(self.db_path)
        # Enable returning rows as dictionaries
        self.conn.row_factory = aiosqlite.Row

        # Table: Guild settings
        await self.conn.execute("""
            CREATE TABLE IF NOT EXISTS guild_settings (
                guild_id INTEGER PRIMARY KEY,
                prefix TEXT DEFAULT '!',
                auto_mod INTEGER DEFAULT 1,
                spam_limit INTEGER DEFAULT 5,
                repeated_limit INTEGER DEFAULT 3,
                mention_limit INTEGER DEFAULT 5,
                links_limit INTEGER DEFAULT 1
            )
        """)

        # Table: Warnings
        await self.conn.execute("""
            CREATE TABLE IF NOT EXISTS warnings (
                warn_id INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id INTEGER,
                user_id INTEGER,
                moderator_id INTEGER,
                reason TEXT,
                timestamp TEXT
            )
        """)

        # Table: Conversation memory (persistent storage of conversation logs)
        await self.conn.execute("""
            CREATE TABLE IF NOT EXISTS conversation_memory (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id INTEGER,
                channel_id INTEGER,
                role TEXT,
                content TEXT,
                timestamp TEXT
            )
        """)

        await self.conn.commit()
        logger.info("Database initialized successfully.")

    async def close(self) -> None:
        """Close the database connection."""
        if self.conn:
            await self.conn.close()
            logger.info("Database connection closed.")

    # --- GUILD SETTINGS METHODS ---

    async def get_guild_settings(self, guild_id: int) -> Dict[str, Any]:
        """Fetch settings for a guild. If not exists, insert defaults and return them."""
        if not self.conn:
            raise RuntimeError("Database not initialized")

        async with self.conn.execute(
            "SELECT * FROM guild_settings WHERE guild_id = ?", (guild_id,)
        ) as cursor:
            row = await cursor.fetchone()

        if row:
            return dict(row)

        # Insert defaults
        defaults = {
            "guild_id": guild_id,
            "prefix": "!",
            "auto_mod": 1,
            "spam_limit": 5,
            "repeated_limit": 3,
            "mention_limit": 5,
            "links_limit": 1
        }
        await self.conn.execute(
            """INSERT INTO guild_settings (guild_id, prefix, auto_mod, spam_limit, repeated_limit, mention_limit, links_limit)
               VALUES (:guild_id, :prefix, :auto_mod, :spam_limit, :repeated_limit, :mention_limit, :links_limit)""",
            defaults
        )
        await self.conn.commit()
        return defaults

    async def update_guild_setting(self, guild_id: int, key: str, value: Any) -> None:
        """Update a single guild setting."""
        if not self.conn:
            raise RuntimeError("Database not initialized")

        # First ensure settings exist
        await self.get_guild_settings(guild_id)

        # Execute dynamic update query securely because the key is controlled by the code, not user input
        allowed_keys = ["prefix", "auto_mod", "spam_limit", "repeated_limit", "mention_limit", "links_limit"]
        if key not in allowed_keys:
            raise ValueError(f"Invalid setting key: {key}")

        query = f"UPDATE guild_settings SET {key} = ? WHERE guild_id = ?"
        await self.conn.execute(query, (value, guild_id))
        await self.conn.commit()
        logger.info(f"Updated setting '{key}' to '{value}' for guild {guild_id}")

    # --- WARNINGS METHODS ---

    async def add_warning(self, guild_id: int, user_id: int, moderator_id: int, reason: str) -> int:
        """Add a warning for a user and return the warning ID."""
        if not self.conn:
            raise RuntimeError("Database not initialized")

        timestamp = datetime.datetime.utcnow().isoformat()
        cursor = await self.conn.execute(
            """INSERT INTO warnings (guild_id, user_id, moderator_id, reason, timestamp)
               VALUES (?, ?, ?, ?, ?)""",
            (guild_id, user_id, moderator_id, reason, timestamp)
        )
        await self.conn.commit()
        logger.info(f"Added warning to user {user_id} in guild {guild_id}. Reason: {reason}")
        return cursor.lastrowid

    async def get_warnings(self, guild_id: int, user_id: int) -> List[Dict[str, Any]]:
        """Retrieve warnings for a user in a guild."""
        if not self.conn:
            raise RuntimeError("Database not initialized")

        async with self.conn.execute(
            "SELECT * FROM warnings WHERE guild_id = ? AND user_id = ? ORDER BY timestamp DESC",
            (guild_id, user_id)
        ) as cursor:
            rows = await cursor.fetchall()

        return [dict(row) for row in rows]

    async def clear_warnings(self, guild_id: int, user_id: int) -> int:
        """Clear all warnings for a user in a guild. Returns amount of cleared warnings."""
        if not self.conn:
            raise RuntimeError("Database not initialized")

        async with self.conn.execute(
            "DELETE FROM warnings WHERE guild_id = ? AND user_id = ?",
            (guild_id, user_id)
        ) as cursor:
            count = cursor.rowcount

        await self.conn.commit()
        logger.info(f"Cleared {count} warnings for user {user_id} in guild {guild_id}")
        return count

    # --- CONVERSATION LOGS (PERSISTENT MEMORY OPTION) ---

    async def add_chat_log(self, guild_id: Optional[int], channel_id: int, role: str, content: str) -> None:
        """Add a conversation message log to the database."""
        if not self.conn:
            raise RuntimeError("Database not initialized")

        timestamp = datetime.datetime.utcnow().isoformat()
        await self.conn.execute(
            """INSERT INTO conversation_memory (guild_id, channel_id, role, content, timestamp)
               VALUES (?, ?, ?, ?, ?)""",
            (guild_id, channel_id, role, content, timestamp)
        )
        await self.conn.commit()

    async def clear_channel_chat_logs(self, channel_id: int) -> None:
        """Clear all conversation message logs for a channel."""
        if not self.conn:
            raise RuntimeError("Database not initialized")

        await self.conn.execute("DELETE FROM conversation_memory WHERE channel_id = ?", (channel_id,))
        await self.conn.commit()
