import sys
import time
import datetime
import discord
from discord.ext import commands
from discord import app_commands
from typing import Optional
from utils.embeds import EmbedBuilder
from utils.helpers import format_duration

class Utility(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        # Track initialization time as a fallback for uptime
        self.start_time = time.time()

    @app_commands.command(name="ping", description="Checks the bot's latency.")
    async def ping(self, interaction: discord.Interaction) -> None:
        """Ping command to check connection speed."""
        latency = round(self.bot.latency * 1000)
        embed = EmbedBuilder.info(
            description=f"🏓 Pong! Latency is `{latency}ms`",
            title="Latency Check"
        )
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="about", description="Information about the bot, its design, and features.")
    async def about(self, interaction: discord.Interaction) -> None:
        """General information about the bot."""
        embed = EmbedBuilder.field_embed(
            title="About AI Discord Bot",
            description="A premium, production-ready Discord companion integrated with Groq LLM API.",
            fields=[
                {"name": "Developer / Owner", "value": f"<@{self.bot.owner_id}>" if self.bot.owner_id else "Not Configured", "inline": True},
                {"name": "Library", "value": f"discord.py v{discord.__version__}", "inline": True},
                {"name": "Python Version", "value": sys.version.split()[0], "inline": True},
                {"name": "AI Service Model", "value": "openai/gpt-oss-20b (via Groq API)", "inline": True},
                {"name": "Database", "value": "SQLite (aiosqlite)", "inline": True},
                {"name": "Features", "value": "AI Conversation, Auto-moderation, Moderation Actions, Logging", "inline": False}
            ],
            color=EmbedBuilder.COLOR_INFO
        )
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="stats", description="Displays bot performance metrics and stats.")
    async def stats(self, interaction: discord.Interaction) -> None:
        """Display stats about the bot."""
        uptime_seconds = time.time() - self.start_time
        uptime_string = format_duration(uptime_seconds)
        
        total_members = sum(guild.member_count for guild in self.bot.guilds if guild.member_count)
        total_guilds = len(self.bot.guilds)
        
        # Approximate memory usage (quick cross-platform check)
        import os
        try:
            import psutil
            process = psutil.Process(os.getpid())
            memory_use = f"{round(process.memory_info().rss / 1024 ** 2, 2)} MB"
        except ImportError:
            memory_use = "N/A (psutil not installed)"

        embed = EmbedBuilder.field_embed(
            title="Bot Metrics & Statistics",
            fields=[
                {"name": "Uptime", "value": uptime_string, "inline": False},
                {"name": "Guilds", "value": f"{total_guilds} servers", "inline": True},
                {"name": "Total Users", "value": f"{total_members} members", "inline": True},
                {"name": "Memory Usage", "value": memory_use, "inline": True},
                {"name": "WebSocket Latency", "value": f"{round(self.bot.latency * 1000)}ms", "inline": True}
            ],
            color=EmbedBuilder.COLOR_AI
        )
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="serverinfo", description="Displays detailed information about this guild.")
    @app_commands.guild_only()
    async def serverinfo(self, interaction: discord.Interaction) -> None:
        """Display detailed server details."""
        guild = interaction.guild
        if not guild:
            return

        # Counts
        text_channels = len(guild.text_channels)
        voice_channels = len(guild.voice_channels)
        categories = len(guild.categories)
        roles_count = len(guild.roles)
        emoji_count = len(guild.emojis)
        
        created_at = guild.created_at.strftime("%B %d, %Y")

        embed = EmbedBuilder.field_embed(
            title=f"Server Info: {guild.name}",
            description=guild.description or "No server description set.",
            thumbnail_url=guild.icon.url if guild.icon else None,
            fields=[
                {"name": "Guild ID", "value": str(guild.id), "inline": True},
                {"name": "Owner", "value": f"<@{guild.owner_id}>", "inline": True},
                {"name": "Created On", "value": created_at, "inline": True},
                {"name": "Members", "value": f"{guild.member_count} users", "inline": True},
                {"name": "Channels", "value": f"📁 {categories} Categories\n💬 {text_channels} Text\n🔊 {voice_channels} Voice", "inline": True},
                {"name": "Roles", "value": f"{roles_count} roles", "inline": True},
                {"name": "Boosts", "value": f"Tier {guild.premium_tier} ({guild.premium_subscription_count} boosts)", "inline": True},
                {"name": "Custom Emojis", "value": f"{emoji_count} emojis", "inline": True}
            ],
            color=EmbedBuilder.COLOR_INFO
        )
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="userinfo", description="Displays detailed information about a member.")
    @app_commands.describe(member="The member to view information for (defaults to yourself)")
    @app_commands.guild_only()
    async def userinfo(self, interaction: discord.Interaction, member: Optional[discord.Member] = None) -> None:
        """Display user details."""
        guild = interaction.guild
        if not guild:
            return
        
        target: discord.Member = member or interaction.user # type: ignore
        
        created_at = target.created_at.strftime("%B %d, %Y")
        joined_at = target.joined_at.strftime("%B %d, %Y") if target.joined_at else "Unknown"
        
        # Roles formatting
        roles = [role.mention for role in target.roles if role != guild.default_role]
        roles_str = " ".join(roles) if roles else "No Roles"
        if len(roles_str) > 500:
            roles_str = roles_str[:500] + " ... (too many to show)"

        embed = EmbedBuilder.field_embed(
            title=f"Member Profile: {target.display_name}",
            thumbnail_url=target.display_avatar.url,
            fields=[
                {"name": "Username", "value": f"{target.name}#{target.discriminator}" if target.discriminator != "0" else target.name, "inline": True},
                {"name": "ID", "value": str(target.id), "inline": True},
                {"name": "Bot?", "value": "Yes" if target.bot else "No", "inline": True},
                {"name": "Account Created", "value": created_at, "inline": True},
                {"name": "Joined Server", "value": joined_at, "inline": True},
                {"name": "Highest Role", "value": target.top_role.mention, "inline": True},
                {"name": "Roles", "value": roles_str, "inline": False}
            ],
            color=target.color.value if target.color.value != 0 else EmbedBuilder.COLOR_INFO
        )
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="avatar", description="Shows the avatar of the target member.")
    @app_commands.describe(user="The user to retrieve the avatar for (defaults to yourself)")
    async def avatar(self, interaction: discord.Interaction, user: Optional[discord.User] = None) -> None:
        """Get avatar of a user."""
        target: discord.User = user or interaction.user # type: ignore
        embed = EmbedBuilder.field_embed(
            title=f"Avatar of {target.name}",
            image_url=target.display_avatar.url,
            color=EmbedBuilder.COLOR_INFO
        )
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="invite", description="Generates the invite link for this bot.")
    async def invite(self, interaction: discord.Interaction) -> None:
        """Bot invite command."""
        # Generate OAuth2 invite link with standard Administrator permissions (8)
        permissions = discord.Permissions(administrator=True)
        invite_url = discord.utils.oauth_url(self.bot.user.id, permissions=permissions)
        
        embed = EmbedBuilder.info(
            description=f"Invite me to your server! Click the link below to authorize:\n\n[**Authorize Bot Invitation**]({invite_url})",
            title="Invite Link"
        )
        await interaction.response.send_message(embed=embed)

async def setup(bot):
    await bot.add_cog(Utility(bot))
