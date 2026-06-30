import os
import sys
from dotenv import load_dotenv

# Load environment variables from .env
load_dotenv()

class Config:
    """Bot configuration management."""
    
    DISCORD_TOKEN: str = os.getenv("DISCORD_TOKEN", "")
    GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
    BOT_PREFIX: str = os.getenv("BOT_PREFIX", "!")
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    PROXY: str = os.getenv("PROXY", "")
    
    # Owner ID handling
    _owner_id_raw = os.getenv("OWNER_ID", "")
    OWNER_ID: int = 0
    if _owner_id_raw.isdigit():
        OWNER_ID = int(_owner_id_raw)

    # Allowed Guilds handling (comma-separated list of server IDs)
    _allowed_guilds_raw = os.getenv("ALLOWED_GUILDS", "")
    ALLOWED_GUILDS: list[int] = []
    if _allowed_guilds_raw:
        ALLOWED_GUILDS = [int(x.strip()) for x in _allowed_guilds_raw.split(",") if x.strip().isdigit()]

    # Database configuration
    DATABASE_PATH: str = os.path.join("database", "bot.db")
    
    # Memory configurations
    MAX_MEMORY_MESSAGES: int = 15  # Number of messages to keep in memory per channel

    @classmethod
    def validate(cls) -> None:
        """Validates that critical configurations are present. Prints warnings or exits if missing."""
        missing = []
        if not cls.DISCORD_TOKEN:
            missing.append("DISCORD_TOKEN")
        if not cls.GROQ_API_KEY:
            missing.append("GROQ_API_KEY")
            
        if missing:
            print(
                f"CRITICAL CONFIGURATION ERROR: The following environment variables are missing in your .env file:\n"
                f"  {', '.join(missing)}\n"
                f"Please verify your configuration and try again. Exiting...",
                file=sys.stderr
            )
            sys.exit(1)

        if not cls.OWNER_ID:
            print(
                "WARNING: OWNER_ID is not configured or is invalid. "
                "Bot owner commands will not be accessible.",
                file=sys.stderr
            )
