import discord
from discord.ext import commands
from discord import app_commands
from utils.embeds import EmbedBuilder
from utils.permissions import is_admin_app_command
from utils.logger import setup_logger

logger = setup_logger("AdminCog")

@app_commands.default_permissions(administrator=True)
class Admin(commands.GroupCog, name="settings"):
    def __init__(self, bot):
        self.bot = bot
        super().__init__()

    @app_commands.command(name="view", description="View the current configuration settings for this server.")
    @app_commands.guild_only()
    @is_admin_app_command()
    async def view_settings(self, interaction: discord.Interaction) -> None:
        """View current guild settings."""
        try:
            guild_id = interaction.guild.id
            settings = await self.bot.database.get_guild_settings(guild_id)
            
            automod_status = "🟢 Enabled" if settings.get("auto_mod") == 1 else "🔴 Disabled"
            links_status = "🟢 Enabled" if settings.get("links_limit") == 1 else "🔴 Disabled"

            embed = EmbedBuilder.field_embed(
                title=f"Configuration Settings for {interaction.guild.name}",
                fields=[
                    {"name": "Command Prefix", "value": f"`{settings.get('prefix')}`", "inline": True},
                    {"name": "Auto-Moderation", "value": automod_status, "inline": True},
                    {"name": "Spam Rate Limit", "value": f"{settings.get('spam_limit')} messages / 5s", "inline": True},
                    {"name": "Repeated Msg Limit", "value": f"{settings.get('repeated_limit')} repeated msgs", "inline": True},
                    {"name": "Excessive Mentions Limit", "value": f"{settings.get('mention_limit')} mentions", "inline": True},
                    {"name": "Suspicious Link Filtering", "value": links_status, "inline": True}
                ],
                color=EmbedBuilder.COLOR_INFO
            )
            await interaction.response.send_message(embed=embed)
        except Exception as e:
            logger.exception(f"Error loading settings in guild {interaction.guild_id}")
            await interaction.response.send_message("An error occurred while loading server settings.", ephemeral=True)

    @app_commands.command(name="prefix", description="Update the command prefix for this server.")
    @app_commands.describe(new_prefix="The prefix to use for chat commands (max 5 chars)")
    @app_commands.guild_only()
    @is_admin_app_command()
    async def change_prefix(self, interaction: discord.Interaction, new_prefix: str) -> None:
        """Update prefix setting."""
        if len(new_prefix) > 5:
            await interaction.response.send_message("Prefix must be 5 characters or fewer.", ephemeral=True)
            return

        try:
            guild_id = interaction.guild.id
            await self.bot.database.update_guild_setting(guild_id, "prefix", new_prefix)
            
            embed = EmbedBuilder.success(
                description=f"Guild command prefix has been updated to `{new_prefix}`",
                title="Prefix Updated"
            )
            await interaction.response.send_message(embed=embed)
        except Exception as e:
            logger.exception(f"Error setting prefix for guild {interaction.guild_id}")
            await interaction.response.send_message("Failed to update prefix.", ephemeral=True)

    @app_commands.command(name="automod", description="Enable or disable auto-moderation filters in this server.")
    @app_commands.describe(enabled="Whether auto-moderation is active")
    @app_commands.guild_only()
    @is_admin_app_command()
    async def toggle_automod(self, interaction: discord.Interaction, enabled: bool) -> None:
        """Toggle auto-moderation settings."""
        val = 1 if enabled else 0
        try:
            guild_id = interaction.guild.id
            await self.bot.database.update_guild_setting(guild_id, "auto_mod", val)
            
            status = "enabled" if enabled else "disabled"
            embed = EmbedBuilder.success(
                description=f"Auto-moderation has been successfully **{status}**.",
                title="Auto-Mod Status Updated"
            )
            await interaction.response.send_message(embed=embed)
        except Exception as e:
            logger.exception(f"Error setting auto-moderation in guild {interaction.guild_id}")
            await interaction.response.send_message("Failed to toggle auto-moderation status.", ephemeral=True)

    # Subgroup for thresholds
    limits_group = app_commands.Group(name="limits", description="Configure Auto-Moderation thresholds and limits.")

    @limits_group.command(name="spam", description="Configure how many messages in 5 seconds triggers spam detection.")
    @app_commands.describe(limit="Number of messages (default is 5, minimum is 3)")
    @app_commands.guild_only()
    @is_admin_app_command()
    async def limit_spam(self, interaction: discord.Interaction, limit: int) -> None:
        """Set spam message limit."""
        if limit < 3:
            await interaction.response.send_message("Spam limit must be at least 3 messages.", ephemeral=True)
            return

        try:
            await self.bot.database.update_guild_setting(interaction.guild.id, "spam_limit", limit)
            embed = EmbedBuilder.success(
                description=f"Spam threshold updated to **{limit} messages per 5 seconds**.",
                title="Spam Limit Configured"
            )
            await interaction.response.send_message(embed=embed)
        except Exception as e:
            logger.exception("Failed to update spam limit")
            await interaction.response.send_message("Failed to update spam limit.", ephemeral=True)

    @limits_group.command(name="repeated", description="Configure repeated messages trigger threshold.")
    @app_commands.describe(limit="Number of repeated messages (default 3)")
    @app_commands.guild_only()
    @is_admin_app_command()
    async def limit_repeated(self, interaction: discord.Interaction, limit: int) -> None:
        """Set repeated message limit."""
        if limit < 2:
            await interaction.response.send_message("Repeated limit must be at least 2.", ephemeral=True)
            return

        try:
            await self.bot.database.update_guild_setting(interaction.guild.id, "repeated_limit", limit)
            embed = EmbedBuilder.success(
                description=f"Repeated message threshold updated to **{limit} times**.",
                title="Repeated Limit Configured"
            )
            await interaction.response.send_message(embed=embed)
        except Exception as e:
            logger.exception("Failed to update repeated limit")
            await interaction.response.send_message("Failed to update repeated limit.", ephemeral=True)

    @limits_group.command(name="mentions", description="Set limit for excessive user mentions in a message.")
    @app_commands.describe(limit="Number of mentions allowed in a single message (default 5)")
    @app_commands.guild_only()
    @is_admin_app_command()
    async def limit_mentions(self, interaction: discord.Interaction, limit: int) -> None:
        """Set mention spam limit."""
        if limit < 2:
            await interaction.response.send_message("Mention limit must be at least 2.", ephemeral=True)
            return

        try:
            await self.bot.database.update_guild_setting(interaction.guild.id, "mention_limit", limit)
            embed = EmbedBuilder.success(
                description=f"Excessive mention threshold updated to **{limit} mentions per message**.",
                title="Mention Limit Configured"
            )
            await interaction.response.send_message(embed=embed)
        except Exception as e:
            logger.exception("Failed to update mention limit")
            await interaction.response.send_message("Failed to update mention limit.", ephemeral=True)

    @limits_group.command(name="links", description="Toggle filtering of suspicious links.")
    @app_commands.describe(enabled="Whether to block/warn for suspicious links")
    @app_commands.guild_only()
    @is_admin_app_command()
    async def limit_links(self, interaction: discord.Interaction, enabled: bool) -> None:
        """Toggle links limit setting."""
        val = 1 if enabled else 0
        try:
            await self.bot.database.update_guild_setting(interaction.guild.id, "links_limit", val)
            status = "enabled" if enabled else "disabled"
            embed = EmbedBuilder.success(
                description=f"Suspicious link filtering has been **{status}**.",
                title="Link Filtering Configured"
            )
            await interaction.response.send_message(embed=embed)
        except Exception as e:
            logger.exception("Failed to update link setting")
            await interaction.response.send_message("Failed to update link settings.", ephemeral=True)

async def setup(bot):
    await bot.add_cog(Admin(bot))
