import os
import sys
import asyncio
import discord
from discord.ext import commands
from config import Config
from services.database_service import DatabaseService
from services.memory_service import MemoryService
from services.ai_service import AiService
from utils.logger import setup_logger

# Validate configurations before startup
Config.validate()

# Setup root logger
logger = setup_logger("DiscordBot", Config.LOG_LEVEL)

class AIResponseBot(commands.Bot):
    def __init__(self):
        # Configure intents
        intents = discord.Intents.default()
        intents.message_content = True
        intents.members = True
        intents.presences = True

        # Configure proxy if available (ignore example placeholder values)
        proxy_url = Config.PROXY.strip() if Config.PROXY else None
        if proxy_url and ("proxy_host" in proxy_url or "username:password" in proxy_url):
            logger.warning("Example proxy placeholder detected in PROXY environment variable. Ignoring it.")
            proxy_url = None

        super().__init__(
            command_prefix=self.get_dynamic_prefix,
            intents=intents,
            owner_id=Config.OWNER_ID if Config.OWNER_ID > 0 else None,
            help_command=None,  # Disable default help command since we'll build a custom help cog
            proxy=proxy_url
        )

        # Initialize services
        self.database = DatabaseService(Config.DATABASE_PATH)
        self.memory = MemoryService(self.database, Config.MAX_MEMORY_MESSAGES)
        self.ai = AiService(Config.GROQ_API_KEY)

        # Restrict prefix commands to whitelisted guilds and staff members (or bot owner in DMs)
        @self.check
        async def globally_restrict_guilds(ctx: commands.Context) -> bool:
            if ctx.guild:
                if Config.ALLOWED_GUILDS and ctx.guild.id not in Config.ALLOWED_GUILDS:
                    return False
                
                # Check if caller is the bot owner or server owner
                if ctx.author.id in (Config.OWNER_ID, ctx.guild.owner_id):
                    return True
                
                # Check if caller has staff/moderator permissions or roles
                member = ctx.author
                if isinstance(member, discord.Member):
                    if (member.guild_permissions.administrator or 
                        member.guild_permissions.manage_messages or 
                        member.guild_permissions.kick_members or 
                        member.guild_permissions.ban_members or 
                        member.guild_permissions.moderate_members):
                        return True
                    
                    staff_keywords = {"admin", "mod", "staff", "moderator"}
                    for role in member.roles:
                        role_name_lower = role.name.lower()
                        if any(kw in role_name_lower for kw in staff_keywords):
                            return True
                return False
            # In DMs, restrict to bot owner only
            return ctx.author.id == Config.OWNER_ID

        # Restrict slash commands to whitelisted guilds and staff members (or bot owner in DMs)
        @self.tree.interaction_check
        async def global_interaction_check(interaction: discord.Interaction) -> bool:
            if interaction.guild:
                if Config.ALLOWED_GUILDS and interaction.guild.id not in Config.ALLOWED_GUILDS:
                    logger.warning(f"Unauthorized command attempt in guild {interaction.guild.id} ({interaction.guild.name}) by user {interaction.user.id}")
                    try:
                        await interaction.response.send_message(
                            "This server is not authorized to use this bot.",
                            ephemeral=True
                        )
                    except Exception as e:
                        logger.error(f"Failed to send unauthorized guild response: {e}")
                    return False
                
                # Check if user is bot owner, server owner, or has staff/moderator status
                is_authorized = False
                if interaction.user.id in (Config.OWNER_ID, interaction.guild.owner_id):
                    is_authorized = True
                else:
                    member = interaction.user
                    if isinstance(member, discord.Member):
                        if (member.guild_permissions.administrator or 
                            member.guild_permissions.manage_messages or 
                            member.guild_permissions.kick_members or 
                            member.guild_permissions.ban_members or 
                            member.guild_permissions.moderate_members):
                            is_authorized = True
                        else:
                            staff_keywords = {"admin", "mod", "staff", "moderator"}
                            for role in member.roles:
                                role_name_lower = role.name.lower()
                                if any(kw in role_name_lower for kw in staff_keywords):
                                    is_authorized = True
                                    break
                
                if is_authorized:
                    return True
                
                logger.warning(f"Unauthorized command attempt by non-staff user {interaction.user.id} ({interaction.user.name})")
                try:
                    await interaction.response.send_message(
                        "Only the bot owner and server staff are authorized to use commands.",
                        ephemeral=True
                    )
                except Exception as e:
                    logger.error(f"Failed to send unauthorized staff response: {e}")
                return False
            
            # In DMs, restrict to bot owner only
            if interaction.user.id == Config.OWNER_ID:
                return True
            
            logger.warning(f"Unauthorized DM command attempt by user {interaction.user.id} ({interaction.user.name})")
            try:
                await interaction.response.send_message(
                    "Only the bot owner is authorized to use commands in DMs.",
                    ephemeral=True
                )
            except Exception as e:
                logger.error(f"Failed to send unauthorized DM response: {e}")
            return False

    async def get_dynamic_prefix(self, bot, message: discord.Message) -> str:
        """Dynamic command prefix resolver based on guild settings."""
        if not message.guild:
            return Config.BOT_PREFIX
        try:
            settings = await self.database.get_guild_settings(message.guild.id)
            return settings.get("prefix", Config.BOT_PREFIX)
        except Exception as e:
            logger.error(f"Failed to fetch prefix for guild {message.guild.id}: {e}")
            return Config.BOT_PREFIX

    async def setup_hook(self) -> None:
        """Initialize database, load cogs, and sync slash commands."""
        # 1. Initialize Database
        await self.database.initialize()

        # 2. Load Cogs
        cogs_dir = "cogs"
        if not os.path.exists(cogs_dir):
            os.makedirs(cogs_dir)
            logger.warning(f"Created empty '{cogs_dir}' directory.")

        for filename in os.listdir(cogs_dir):
            if filename.endswith(".py") and not filename.startswith("__"):
                cog_name = f"cogs.{filename[:-3]}"
                try:
                    await self.load_extension(cog_name)
                    logger.info(f"Loaded extension: {cog_name}")
                except Exception as e:
                    logger.exception(f"Failed to load extension {cog_name}")

        # 3. Register Slash Commands
        # For production bots, commands are synced globally.
        # This can take up to an hour to register globally on Discord,
        # but is required for production.
        try:
            logger.info("Syncing slash commands globally...")
            synced = await self.tree.sync()
            logger.info(f"Successfully synced {len(synced)} slash commands.")
        except Exception as e:
            logger.error(f"Failed to sync slash commands: {e}")

    async def on_ready(self) -> None:
        """Event listener when the bot is ready."""
        logger.info(f"Logged in as {self.user.name} ({self.user.id})")
        logger.info(f"Connected to {len(self.guilds)} guilds.")
        
        # Check and leave unauthorized guilds on startup
        if Config.ALLOWED_GUILDS:
            for guild in list(self.guilds):
                if guild.id not in Config.ALLOWED_GUILDS:
                    logger.warning(f"Connected to unauthorized guild on startup: {guild.name} ({guild.id}). Leaving...")
                    try:
                        await guild.leave()
                    except Exception as e:
                        logger.error(f"Failed to leave guild {guild.id} on startup: {e}")

        # Set standard activity status
        activity = discord.Activity(
            type=discord.ActivityType.watching,
            name=f"mentions | {Config.BOT_PREFIX}help"
        )
        await self.change_presence(activity=activity)

    async def on_guild_join(self, guild: discord.Guild) -> None:
        """Event listener when the bot joins a new guild."""
        if Config.ALLOWED_GUILDS and guild.id not in Config.ALLOWED_GUILDS:
            logger.warning(f"Joined unauthorized guild: {guild.name} ({guild.id}). Leaving...")
            try:
                await guild.leave()
            except Exception as e:
                logger.error(f"Failed to leave guild {guild.id}: {e}")
        else:
            logger.info(f"Joined allowed guild: {guild.name} ({guild.id})")

    async def close(self) -> None:
        """Graceful shutdown sequence."""
        logger.info("Shutdown sequence initiated...")
        
        # Close database connection
        await self.database.close()
        
        # Call superclass close
        await super().close()
        logger.info("Bot successfully shut down.")

async def main():
    # Setup directories
    for path in ["database", "logs"]:
        if not os.path.exists(path):
            os.makedirs(path)

    bot = AIResponseBot()

    # Handle OS signals for graceful shutdown
    # Note: loop.add_signal_handler is not fully supported on Windows.
    # We will rely on standard try-finally block in async loop.
    from utils.keep_alive import start_web_server

    async def run_bot():
        while True:
            try:
                logger.info("Attempting to connect to Discord...")
                await bot.start(Config.DISCORD_TOKEN)
                break
            except discord.errors.HTTPException as e:
                if e.status == 429:
                    logger.error(f"Discord rate limit (429) hit during login. Retrying in 60 seconds... Details: {e}")
                    await asyncio.sleep(60)
                else:
                    logger.exception(f"HTTPException occurred during bot execution: {e}")
                    await asyncio.sleep(10)
            except discord.errors.LoginFailure as e:
                logger.error(f"Login failed: Invalid token. Please check your DISCORD_TOKEN configuration. Bot will not retry connecting. Details: {e}")
                # Keep the web server alive even if token is invalid so Render remains online
                while True:
                    await asyncio.sleep(3600)
            except Exception as e:
                logger.exception(f"Unhandled error in bot execution loop. Retrying in 10 seconds: {e}")
                await asyncio.sleep(10)

    try:
        # Start the keep-alive server for Render
        await start_web_server(bot)
        
        await run_bot()
    except KeyboardInterrupt:
        logger.info("KeyboardInterrupt received. Stopping bot...")
    except Exception as e:
        logger.exception("An unhandled exception occurred during bot execution")
    finally:
        if not bot.is_closed():
            await bot.close()

if __name__ == "__main__":
    if sys.platform == "win32":
        # Windows loop policy support for asyncio
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
