from typing import Dict, List, Any, Optional
from services.database_service import DatabaseService
from utils.logger import setup_logger

logger = setup_logger("MemoryService")

class MemoryService:
    def __init__(self, db_service: DatabaseService, max_messages: int = 15):
        self.db = db_service
        self.max_messages = max_messages
        # In-memory cache: channel_id -> list of message dicts (role, content)
        self.cache: Dict[int, List[Dict[str, str]]] = {}

    async def get_context(self, channel_id: int) -> List[Dict[str, str]]:
        """Get the sliding window context for a channel. Loads from database on cache miss."""
        if channel_id in self.cache:
            return self.cache[channel_id]

        # Cache miss - load from SQLite database
        context = []
        if self.db.conn:
            try:
                # Query the last N messages for the channel
                query = """
                    SELECT role, content FROM (
                        SELECT id, role, content FROM conversation_memory 
                        WHERE channel_id = ? 
                        ORDER BY id DESC LIMIT ?
                    ) ORDER BY id ASC
                """
                async with self.db.conn.execute(query, (channel_id, self.max_messages)) as cursor:
                    rows = await cursor.fetchall()
                    for row in rows:
                        context.append({
                            "role": row["role"],
                            "content": row["content"]
                        })
            except Exception as e:
                logger.error(f"Error loading chat logs from DB for channel {channel_id}: {e}")

        self.cache[channel_id] = context
        logger.debug(f"Loaded {len(context)} messages from database for channel {channel_id}")
        return context

    async def add_message(self, guild_id: Optional[int], channel_id: int, role: str, content: str) -> None:
        """Add a message to the channel's memory, persisting it in the DB and cache."""
        # Ensure context cache is populated
        context = await self.get_context(channel_id)

        # Write to Database
        try:
            await self.db.add_chat_log(guild_id, channel_id, role, content)
        except Exception as e:
            logger.error(f"Error saving chat log to DB: {e}")

        # Update cache
        context.append({"role": role, "content": content})
        
        # Trim cache
        if len(context) > self.max_messages:
            context.pop(0)

        self.cache[channel_id] = context

    async def clear_memory(self, channel_id: int) -> None:
        """Clear memory for a channel in both cache and database."""
        # Clear from DB
        try:
            await self.db.clear_channel_chat_logs(channel_id)
        except Exception as e:
            logger.error(f"Error clearing chat logs from DB for channel {channel_id}: {e}")

        # Clear cache
        if channel_id in self.cache:
            del self.cache[channel_id]
            
        logger.info(f"Cleared conversation memory for channel {channel_id}")
