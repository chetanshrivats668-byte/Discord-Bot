import datetime
import discord
from discord.ext import commands
from discord import app_commands
from typing import Optional
from utils.embeds import EmbedBuilder
from utils.permissions import is_admin_app_command, bot_has_permissions
from utils.logger import setup_logger

logger = setup_logger("ModerationCog")

@app_commands.default_permissions(manage_messages=True)
class Moderation(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    # --- PURGE ---
    @app_commands.command(name="purge", description="Purges a specified number of messages from this channel.")
    @app_commands.describe(amount="The number of messages to delete (max 100)")
    @app_commands.guild_only()
    @bot_has_permissions(manage_messages=True)
    async def purge(self, interaction: discord.Interaction, amount: int) -> None:
        """Purge messages."""
        if amount < 1 or amount > 100:
            await interaction.response.send_message("Please select an amount between 1 and 100.", ephemeral=True)
            return

        await interaction.response.defer(ephemeral=True)
        try:
            deleted = await interaction.channel.purge(limit=amount) # type: ignore
            embed = EmbedBuilder.success(
                description=f"Successfully deleted **{len(deleted)}** messages.",
                title="Channel Purged"
            )
            await interaction.followup.send(embed=embed)
            
            # Dispatch event to logging system
            self.bot.dispatch("moderation_action", interaction.guild, "Purge", interaction.user, interaction.channel.mention, f"Deleted {len(deleted)} messages")
        except Exception as e:
            logger.exception(f"Failed to purge channel {interaction.channel_id}: {e}")
            await interaction.followup.send("Failed to purge messages due to an error.", ephemeral=True)

    # --- WARN ---
    @app_commands.command(name="warn", description="Warns a member in the server and saves it in the database.")
    @app_commands.describe(member="The member to warn", reason="The reason for warning")
    @app_commands.guild_only()
    async def warn(self, interaction: discord.Interaction, member: discord.Member, reason: str) -> None:
        """Warn a member."""
        if member.bot:
            await interaction.response.send_message("You cannot warn bots.", ephemeral=True)
            return
        if member.id == interaction.user.id:
            await interaction.response.send_message("You cannot warn yourself.", ephemeral=True)
            return

        await interaction.response.defer()
        try:
            # Add warning to DB
            warn_id = await self.bot.database.add_warning(
                guild_id=interaction.guild.id,
                user_id=member.id,
                moderator_id=interaction.user.id,
                reason=reason
            )

            # Try to DM the warned user
            dm_success = True
            try:
                dm_embed = EmbedBuilder.warning(
                    description=f"You have been warned in **{interaction.guild.name}**.\n**Reason:** {reason}",
                    title="Warning Issued"
                )
                await member.send(embed=dm_embed)
            except Exception:
                dm_success = False

            embed = EmbedBuilder.success(
                description=f"Warned {member.mention} (Warning ID: #{warn_id})\n**Reason:** {reason}" + 
                            ("\n*(Could not DM user)*" if not dm_success else ""),
                title="User Warned"
            )
            await interaction.followup.send(embed=embed)
            
            self.bot.dispatch("moderation_action", interaction.guild, "Warning", interaction.user, member, reason)
        except Exception as e:
            logger.exception(f"Failed to warn member {member.id}: {e}")
            await interaction.followup.send("Failed to log warning in database.", ephemeral=True)

    # --- KICK ---
    @app_commands.command(name="kick", description="Kicks a member from the server.")
    @app_commands.describe(member="The member to kick", reason="The reason for kicking")
    @app_commands.guild_only()
    @bot_has_permissions(kick_members=True)
    async def kick(self, interaction: discord.Interaction, member: discord.Member, reason: str) -> None:
        """Kick a member."""
        if member.top_role >= interaction.user.top_role and interaction.user.id != interaction.guild.owner_id:
            await interaction.response.send_message("You cannot kick someone with an equal or higher role than you.", ephemeral=True)
            return
        if member.top_role >= interaction.guild.me.top_role:
            await interaction.response.send_message("I cannot kick someone with an equal or higher role than myself.", ephemeral=True)
            return

        await interaction.response.defer()
        try:
            # Try to DM user first
            try:
                dm_embed = EmbedBuilder.error(
                    description=f"You have been kicked from **{interaction.guild.name}**.\n**Reason:** {reason}",
                    title="Kicked"
                )
                await member.send(embed=dm_embed)
            except Exception:
                pass

            await member.kick(reason=reason)
            embed = EmbedBuilder.success(
                description=f"Kicked {member.mention} ({member.id}).\n**Reason:** {reason}",
                title="Member Kicked"
            )
            await interaction.followup.send(embed=embed)
            
            self.bot.dispatch("moderation_action", interaction.guild, "Kick", interaction.user, member, reason)
        except Exception as e:
            logger.exception(f"Failed to kick {member.id}")
            await interaction.followup.send("Failed to kick member.", ephemeral=True)

    # --- BAN ---
    @app_commands.command(name="ban", description="Bans a member from the server.")
    @app_commands.describe(member="The member to ban", reason="The reason for banning")
    @app_commands.guild_only()
    @bot_has_permissions(ban_members=True)
    async def ban(self, interaction: discord.Interaction, member: discord.Member, reason: str) -> None:
        """Ban a member."""
        if member.top_role >= interaction.user.top_role and interaction.user.id != interaction.guild.owner_id:
            await interaction.response.send_message("You cannot ban someone with an equal or higher role than you.", ephemeral=True)
            return
        if member.top_role >= interaction.guild.me.top_role:
            await interaction.response.send_message("I cannot ban someone with an equal or higher role than myself.", ephemeral=True)
            return

        await interaction.response.defer()
        try:
            # Try to DM user first
            try:
                dm_embed = EmbedBuilder.error(
                    description=f"You have been banned from **{interaction.guild.name}**.\n**Reason:** {reason}",
                    title="Banned"
                )
                await member.send(embed=dm_embed)
            except Exception:
                pass

            await member.ban(reason=reason, delete_message_days=1)
            embed = EmbedBuilder.success(
                description=f"Banned {member.mention} ({member.id}).\n**Reason:** {reason}",
                title="Member Banned"
            )
            await interaction.followup.send(embed=embed)
            
            self.bot.dispatch("moderation_action", interaction.guild, "Ban", interaction.user, member, reason)
        except Exception as e:
            logger.exception(f"Failed to ban {member.id}")
            await interaction.followup.send("Failed to ban member.", ephemeral=True)

    # --- TIMEOUT ---
    @app_commands.command(name="timeout", description="Temporarily timeouts a member (mutes them).")
    @app_commands.describe(
        member="The member to timeout", 
        duration="Duration in minutes (e.g. 5, 60, 1440)", 
        reason="Reason for timeout"
    )
    @app_commands.guild_only()
    @bot_has_permissions(moderate_members=True)
    async def timeout(self, interaction: discord.Interaction, member: discord.Member, duration: int, reason: str) -> None:
        """Timeout a member."""
        if member.top_role >= interaction.user.top_role and interaction.user.id != interaction.guild.owner_id:
            await interaction.response.send_message("You cannot timeout someone with an equal or higher role than you.", ephemeral=True)
            return
        if member.top_role >= interaction.guild.me.top_role:
            await interaction.response.send_message("I cannot timeout someone with an equal or higher role than myself.", ephemeral=True)
            return
        if duration <= 0 or duration > 40320:  # 28 days is discord limit
            await interaction.response.send_message("Duration must be between 1 minute and 40,320 minutes (28 days).", ephemeral=True)
            return

        await interaction.response.defer()
        try:
            delta = datetime.timedelta(minutes=duration)
            await member.timeout(delta, reason=reason)
            
            # DM user
            try:
                dm_embed = EmbedBuilder.warning(
                    description=f"You have been timed out in **{interaction.guild.name}** for **{duration} minutes**.\n**Reason:** {reason}",
                    title="Timed Out"
                )
                await member.send(embed=dm_embed)
            except Exception:
                pass

            embed = EmbedBuilder.success(
                description=f"Timed out {member.mention} for **{duration} minutes**.\n**Reason:** {reason}",
                title="Member Timed Out"
            )
            await interaction.followup.send(embed=embed)
            
            self.bot.dispatch("moderation_action", interaction.guild, "Timeout", interaction.user, member, f"{duration} mins - {reason}")
        except Exception as e:
            logger.exception(f"Failed to timeout {member.id}")
            await interaction.followup.send("Failed to timeout member.", ephemeral=True)

    # --- LOCK & UNLOCK ---
    @app_commands.command(name="lock", description="Locks down the current (or specified) text channel.")
    @app_commands.describe(channel="The channel to lock (defaults to current)")
    @app_commands.guild_only()
    @bot_has_permissions(manage_roles=True)
    async def lock(self, interaction: discord.Interaction, channel: Optional[discord.TextChannel] = None) -> None:
        """Lock a channel."""
        target_channel = channel or interaction.channel
        if not isinstance(target_channel, discord.TextChannel):
            await interaction.response.send_message("This command can only be used on text channels.", ephemeral=True)
            return

        await interaction.response.defer()
        try:
            # Overwrite default role (everyone) send_messages permissions
            overwrites = target_channel.overwrites_for(interaction.guild.default_role)
            overwrites.send_messages = False
            await target_channel.set_permissions(interaction.guild.default_role, overwrite=overwrites, reason="Channel Lock")
            
            embed = EmbedBuilder.warning(
                description=f"🔒 {target_channel.mention} has been locked down.",
                title="Channel Locked"
            )
            await interaction.followup.send(embed=embed)
            
            self.bot.dispatch("moderation_action", interaction.guild, "Lock", interaction.user, target_channel.mention, "Channel locked down")
        except Exception as e:
            logger.exception(f"Failed to lock channel {target_channel.id}")
            await interaction.followup.send("Failed to lock channel.", ephemeral=True)

    @app_commands.command(name="unlock", description="Unlocks a previously locked text channel.")
    @app_commands.describe(channel="The channel to unlock (defaults to current)")
    @app_commands.guild_only()
    @bot_has_permissions(manage_roles=True)
    async def unlock(self, interaction: discord.Interaction, channel: Optional[discord.TextChannel] = None) -> None:
        """Unlock a channel."""
        target_channel = channel or interaction.channel
        if not isinstance(target_channel, discord.TextChannel):
            await interaction.response.send_message("This command can only be used on text channels.", ephemeral=True)
            return

        await interaction.response.defer()
        try:
            overwrites = target_channel.overwrites_for(interaction.guild.default_role)
            overwrites.send_messages = None  # Reset permissions to default
            await target_channel.set_permissions(interaction.guild.default_role, overwrite=overwrites, reason="Channel Unlock")
            
            embed = EmbedBuilder.success(
                description=f"🔓 {target_channel.mention} is now unlocked.",
                title="Channel Unlocked"
            )
            await interaction.followup.send(embed=embed)
            
            self.bot.dispatch("moderation_action", interaction.guild, "Unlock", interaction.user, target_channel.mention, "Channel unlocked")
        except Exception as e:
            logger.exception(f"Failed to unlock channel {target_channel.id}")
            await interaction.followup.send("Failed to unlock channel.", ephemeral=True)

    # --- SLOWMODE ---
    @app_commands.command(name="slowmode", description="Adjusts the slowmode interval for this channel.")
    @app_commands.describe(seconds="Slowmode delay in seconds (0 to disable)")
    @app_commands.guild_only()
    @bot_has_permissions(manage_channels=True)
    async def slowmode(self, interaction: discord.Interaction, seconds: int) -> None:
        """Set slowmode delay."""
        if seconds < 0 or seconds > 21600:  # 6 hours limit
            await interaction.response.send_message("Slowmode interval must be between 0 and 21,600 seconds (6 hours).", ephemeral=True)
            return

        await interaction.response.defer()
        try:
            await interaction.channel.edit(slowmode_delay=seconds) # type: ignore
            
            status = "disabled" if seconds == 0 else f"set to **{seconds} seconds**"
            embed = EmbedBuilder.success(
                description=f"Slowmode interval in {interaction.channel.mention} has been {status}.",
                title="Slowmode Configured"
            )
            await interaction.followup.send(embed=embed)
            
            self.bot.dispatch("moderation_action", interaction.guild, "Slowmode", interaction.user, interaction.channel.mention, f"Slowmode updated to {seconds}s")
        except Exception as e:
            logger.exception(f"Failed to update slowmode in {interaction.channel_id}")
            await interaction.followup.send("Failed to adjust slowmode.", ephemeral=True)

    # --- ROLE MANAGEMENT SUBGROUP ---
    role_group = app_commands.Group(name="role", description="Manage roles for members.")

    @role_group.command(name="add", description="Add a role to a member.")
    @app_commands.describe(member="The member to give the role to", role="The role to assign")
    @app_commands.guild_only()
    @bot_has_permissions(manage_roles=True)
    async def role_add(self, interaction: discord.Interaction, member: discord.Member, role: discord.Role) -> None:
        """Add role to user."""
        if role >= interaction.user.top_role and interaction.user.id != interaction.guild.owner_id:
            await interaction.response.send_message("You cannot manage a role equal or higher than your highest role.", ephemeral=True)
            return
        if role >= interaction.guild.me.top_role:
            await interaction.response.send_message("I cannot manage roles equal or higher than my highest role.", ephemeral=True)
            return

        await interaction.response.defer()
        try:
            await member.add_roles(role)
            embed = EmbedBuilder.success(
                description=f"Successfully added role {role.mention} to {member.mention}.",
                title="Role Added"
            )
            await interaction.followup.send(embed=embed)
            
            self.bot.dispatch("moderation_action", interaction.guild, "Role Grant", interaction.user, member, f"Role added: {role.name}")
        except Exception as e:
            logger.exception(f"Failed to add role {role.id} to member {member.id}")
            await interaction.followup.send("Failed to add role to member.", ephemeral=True)

    @role_group.command(name="remove", description="Remove a role from a member.")
    @app_commands.describe(member="The member to strip the role from", role="The role to remove")
    @app_commands.guild_only()
    @bot_has_permissions(manage_roles=True)
    async def role_remove(self, interaction: discord.Interaction, member: discord.Member, role: discord.Role) -> None:
        """Remove role from user."""
        if role >= interaction.user.top_role and interaction.user.id != interaction.guild.owner_id:
            await interaction.response.send_message("You cannot manage a role equal or higher than your highest role.", ephemeral=True)
            return
        if role >= interaction.guild.me.top_role:
            await interaction.response.send_message("I cannot manage roles equal or higher than my highest role.", ephemeral=True)
            return

        await interaction.response.defer()
        try:
            await member.remove_roles(role)
            embed = EmbedBuilder.success(
                description=f"Successfully removed role {role.mention} from {member.mention}.",
                title="Role Removed"
            )
            await interaction.followup.send(embed=embed)
            
            self.bot.dispatch("moderation_action", interaction.guild, "Role Revocation", interaction.user, member, f"Role removed: {role.name}")
        except Exception as e:
            logger.exception(f"Failed to remove role {role.id} from member {member.id}")
            await interaction.followup.send("Failed to remove role from member.", ephemeral=True)

    # --- DB WARNINGS UTILITIES ---
    @app_commands.command(name="warnings", description="View warnings history for a member.")
    @app_commands.describe(member="The member whose warnings you want to view")
    @app_commands.guild_only()
    async def list_warnings(self, interaction: discord.Interaction, member: discord.Member) -> None:
        """List warnings of a member."""
        await interaction.response.defer()
        try:
            warnings_list = await self.bot.database.get_warnings(interaction.guild.id, member.id)
            if not warnings_list:
                embed = EmbedBuilder.info(
                    description=f"{member.mention} has no warning history.",
                    title="Warnings Check"
                )
                await interaction.followup.send(embed=embed)
                return

            fields = []
            for w in warnings_list:
                dt = datetime.datetime.fromisoformat(w["timestamp"]).strftime("%Y-%m-%d %H:%M")
                fields.append({
                    "name": f"Warning #{w['warn_id']} - {dt}",
                    "value": f"**Moderator:** <@{w['moderator_id']}>\n**Reason:** {w['reason']}",
                    "inline": False
                })

            embed = EmbedBuilder.field_embed(
                title=f"Warnings History: {member.display_name}",
                description=f"{member.mention} has **{len(warnings_list)}** active warnings.",
                fields=fields,
                color=EmbedBuilder.COLOR_WARNING
            )
            await interaction.followup.send(embed=embed)
        except Exception as e:
            logger.exception(f"Failed to fetch warnings for member {member.id}")
            await interaction.followup.send("An error occurred while fetching warnings.", ephemeral=True)

    @app_commands.command(name="clearwarnings", description="Clears warning history for a member.")
    @app_commands.describe(member="The member whose warnings will be purged")
    @app_commands.guild_only()
    @is_admin_app_command()
    async def clear_warnings(self, interaction: discord.Interaction, member: discord.Member) -> None:
        """Clear warning history for member."""
        await interaction.response.defer()
        try:
            count = await self.bot.database.clear_warnings(interaction.guild.id, member.id)
            embed = EmbedBuilder.success(
                description=f"Successfully cleared **{count}** warnings for {member.mention}.",
                title="Warnings Purged"
            )
            await interaction.followup.send(embed=embed)
            
            self.bot.dispatch("moderation_action", interaction.guild, "Warnings Purge", interaction.user, member, f"Cleared {count} warning(s)")
        except Exception as e:
            logger.exception(f"Failed to clear warnings for member {member.id}")
            await interaction.followup.send("An error occurred while clearing warnings.", ephemeral=True)

async def setup(bot):
    await bot.add_cog(Moderation(bot))
