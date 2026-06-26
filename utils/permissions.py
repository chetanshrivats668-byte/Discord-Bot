import discord
from discord.ext import commands
from discord import app_commands
import os

# Owner check utility function
def is_owner(owner_id: int):
    """Check if the user is the bot owner."""
    async def predicate(ctx: commands.Context) -> bool:
        return ctx.author.id == owner_id
    return commands.check(predicate)

def is_owner_app_command(owner_id: int):
    """Check if the interaction user is the bot owner (for slash commands)."""
    def predicate(interaction: discord.Interaction) -> bool:
        return interaction.user.id == owner_id
    return app_commands.check(predicate)

# Admin checks
def is_admin():
    """Check if the user has Administrator permissions in the guild."""
    async def predicate(ctx: commands.Context) -> bool:
        if ctx.guild is None:
            return False
        return ctx.author.guild_permissions.administrator
    return commands.check(predicate)

def is_admin_app_command():
    """Check if the interaction user is an administrator (for slash commands)."""
    def predicate(interaction: discord.Interaction) -> bool:
        if interaction.guild is None:
            return False
        return interaction.user.guild_permissions.administrator
    return app_commands.check(predicate)

# Custom check to verify if bot has admin/moderation permissions before running moderation tools
def bot_has_permissions(**perms):
    """Check if the bot has required permissions in the current guild/channel."""
    def predicate(interaction: discord.Interaction) -> bool:
        if interaction.guild is None:
            return False
        bot_member = interaction.guild.me
        missing = [
            perm for perm, value in perms.items()
            if getattr(bot_member.guild_permissions, perm) != value
        ]
        if missing:
            raise app_commands.BotMissingPermissions(missing)
        return True
    return app_commands.check(predicate)
