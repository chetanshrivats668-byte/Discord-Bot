import re
import time
import datetime
import discord
from discord.ext import commands
from discord import app_commands
from typing import Dict, List, Tuple, Any, Optional
from utils.embeds import EmbedBuilder
from utils.logger import setup_logger

logger = setup_logger("EventsCog")

class Events(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        
        # Auto-moderation memory trackers
        # Key: (guild_id, user_id) -> list of message timestamps within last 5 seconds
        self.spam_tracker: Dict[Tuple[int, int], List[float]] = {}
        
        # Key: (guild_id, user_id) -> {"content": str, "count": int}
        self.repeat_tracker: Dict[Tuple[int, int], Dict[str, Any]] = {}

    def get_log_channel(self, guild: discord.Guild) -> Optional[discord.TextChannel]:
        """Finds an appropriate text channel in the guild for event logging."""
        log_channel_names = ["audit-log", "mod-log", "bot-logs", "logs"]
        for name in log_channel_names:
            channel = discord.utils.get(guild.text_channels, name=name)
            if channel and channel.permissions_for(guild.me).send_messages:
                return channel
        return None

    def is_special_member(self, member: discord.Member) -> bool:
        """Determines if a member is a 'special member' (immune to verbal abuse checks)."""
        if not isinstance(member, discord.Member):
            return False
            
        # 1. Administrator permission
        if member.guild_permissions.administrator:
            return True
            
        # 2. Server Owner
        if member.id == member.guild.owner_id:
            return True
            
        # 3. Bot Owner (from config)
        try:
            from config import Config
            if member.id == Config.OWNER_ID:
                return True
        except Exception:
            pass
            
        # 4. Moderate Members / Manage Messages permissions
        if (member.guild_permissions.manage_messages or 
            member.guild_permissions.kick_members or 
            member.guild_permissions.ban_members or 
            member.guild_permissions.moderate_members):
            return True
            
        # 5. Roles containing special keywords (case-insensitive check)
        special_keywords = ["special", "vip", "booster", "moderator", "mod", "admin", "staff"]
        for role in member.roles:
            role_name_lower = role.name.lower()
            if any(kw in role_name_lower for kw in special_keywords):
                return True
                
        return False

    def contains_verbal_abuse(self, content: str) -> bool:
        """Checks if the message content contains verbal abuse or blacklisted keywords."""
        if not content:
            return False
            
        content_lower = content.lower()
        
        # 1. Specific explicit keywords required by user
        explicit_keywords = ["fuck", "sex", "cock"]
        
        # 2. Additional common verbal abuse/profanity keywords
        verbal_abuse_keywords = [
            "bitch", "cunt", "asshole", "dick", "pussy", "bastard", 
            "nigger", "faggot", "retard", "slut", "whore", "motherfucker", 
            "dumbass", "idiot", "piece of shit", "kill yourself", "kys",
            "shitty", "bullshit", "cocksucker", "jackass"
        ]
        
        all_keywords = explicit_keywords + verbal_abuse_keywords
        
        # Check standard word boundary regex to avoid false positives (e.g. Peacock, Essex)
        for word in all_keywords:
            escaped_word = re.escape(word)
            pattern = rf"\b{escaped_word}\w*\b"
            if re.search(pattern, content_lower):
                return True
                
        # Check for obfuscated variations (e.g. f.u.c.k, s-e-x, c_o_c_k)
        for word in all_keywords:
            pattern_parts = [re.escape(char) for char in word]
            # Allow optional space, punctuation or underscore between characters
            obfuscated_pattern = r"[\s\W_]*".join(pattern_parts)
            for match in re.finditer(obfuscated_pattern, content_lower):
                start, end = match.span()
                before_ok = (start == 0 or re.match(r"[\s\W_]", content_lower[start - 1]))
                after_ok = (end == len(content_lower) or re.match(r"[\s\W_]", content_lower[end]))
                if before_ok and after_ok:
                    return True
                
        return False

    async def trigger_verbal_abuse_timeout(self, message: discord.Message) -> None:
        """Handles timeout (20 mins) for verbal abuse/keyword violations."""
        guild = message.guild
        member = message.author
        channel = message.channel
        
        if not guild or not isinstance(member, discord.Member):
            return
            
        logger.info(f"Verbal Abuse filter triggered in '{guild.name}' by {member} ({member.id}). Message: '{message.content}'")
        
        # 1. Delete the message
        try:
            await message.delete()
        except discord.errors.NotFound:
            pass
        except Exception as e:
            logger.error(f"Failed to delete verbal abuse message: {e}")
            
        # 2. Add warning in Database
        try:
            await self.bot.database.add_warning(
                guild_id=guild.id,
                user_id=member.id,
                moderator_id=self.bot.user.id,
                reason="[Auto-Mod] Verbal Abuse: Used prohibited keyword/phrase."
            )
        except Exception as e:
            logger.error(f"Failed to log warning in DB for verbal abuse: {e}")
            
        # 3. Timeout user for 20 minutes
        timeout_success = True
        try:
            delta = datetime.timedelta(minutes=20)
            await member.timeout(delta, reason="[Auto-Mod] Verbal Abuse / Prohibited Language")
        except Exception as e:
            logger.error(f"Failed to timeout user {member.id}: {e}")
            timeout_success = False
            
        # 4. Send warning feedback embed in the channel (deleted after 5s)
        try:
            warn_msg = (
                f"{member.mention}, your message has been removed due to **Verbal Abuse / Prohibited Language**."
                + (" You have been timed out for 20 minutes." if timeout_success else "")
            )
            embed = EmbedBuilder.error(description=warn_msg, title="Language Policy Alert")
            feedback = await channel.send(embed=embed)
            await feedback.delete(delay=5.0)
        except Exception:
            pass
            
        # 5. Send event log to Audit Log channel
        log_channel = self.get_log_channel(guild)
        if log_channel:
            embed = EmbedBuilder.field_embed(
                title="🚨 Language Policy Violation",
                description=f"Action taken against {member.mention} ({member.id})",
                fields=[
                    {"name": "Violated Filter", "value": "Verbal Abuse / Blacklisted Word", "inline": True},
                    {"name": "Action Applied", "value": "Message Deleted + 20m Timeout" if timeout_success else "Message Deleted Only (Failed to Timeout)", "inline": True},
                    {"name": "Details", "value": f"Message: `{message.content}`", "inline": False},
                    {"name": "Channel", "value": channel.mention, "inline": True}
                ],
                color=EmbedBuilder.COLOR_ERROR
            )
            await log_channel.send(embed=embed)

    async def kick_spamming_bot(self, message: discord.Message, reason_type: str, details: str) -> None:
        """Kicks a spamming bot from the server and logs the action."""
        guild = message.guild
        bot_member = message.author
        
        if not guild or not isinstance(bot_member, discord.Member):
            return
            
        logger.info(f"Auto-Mod Bot Kick triggered in '{guild.name}' for {bot_member} ({bot_member.id}): {reason_type}. {details}")
        
        # 1. Delete message
        try:
            await message.delete()
        except discord.errors.NotFound:
            pass
        except Exception as e:
            logger.error(f"Failed to delete spamming bot message: {e}")
            
        # 2. Kick the bot
        kick_success = True
        try:
            await bot_member.kick(reason=f"[Auto-Mod Bot Spam] {reason_type}: {details}")
        except Exception as e:
            logger.error(f"Failed to kick spamming bot {bot_member.id}: {e}")
            kick_success = False
            
        # 3. Log to audit channel
        log_channel = self.get_log_channel(guild)
        if log_channel:
            embed = EmbedBuilder.field_embed(
                title="🚨 Spamming Bot Kicked" if kick_success else "🚨 Spamming Bot Kick Failed",
                description=f"Action taken against bot {bot_member.mention} ({bot_member.id})",
                fields=[
                    {"name": "Violation", "value": reason_type, "inline": True},
                    {"name": "Action Taken", "value": "Kicked" if kick_success else "Kick Attempted (Missing Permissions)", "inline": True},
                    {"name": "Details", "value": details, "inline": False},
                    {"name": "Channel", "value": message.channel.mention, "inline": True}
                ],
                color=EmbedBuilder.COLOR_ERROR
            )
            await log_channel.send(embed=embed)
            
        # 4. Notify channel
        if kick_success:
            try:
                embed = EmbedBuilder.error(
                    title="Bot Kicked",
                    description=f"Kicked spamming bot {bot_member.mention} for spamming."
                )
                feedback = await message.channel.send(embed=embed)
                await feedback.delete(delay=5.0)
            except Exception:
                pass

    async def trigger_automod(self, message: discord.Message, trigger_type: str, details: str) -> None:
        """Deletes flagged message, applies a timeout to the user, and logs the action."""
        guild = message.guild
        member = message.author
        channel = message.channel
        
        if not guild or not isinstance(member, discord.Member):
            return
            
        logger.info(f"Auto-Mod triggered in '{guild.name}' by {member} ({member.id}) for: {trigger_type}. {details}")

        # 1. Delete message
        try:
            await message.delete()
        except discord.errors.NotFound:
            pass
        except Exception as e:
            logger.error(f"Failed to delete spam message: {e}")

        # 2. Add warning in Database
        try:
            await self.bot.database.add_warning(
                guild_id=guild.id,
                user_id=member.id,
                moderator_id=self.bot.user.id,
                reason=f"[Auto-Mod] {trigger_type}: {details}"
            )
        except Exception as e:
            logger.error(f"Failed to log warning in DB for Auto-Mod: {e}")

        # 3. Timeout user for 10 minutes
        timeout_success = True
        try:
            delta = datetime.timedelta(minutes=10)
            await member.timeout(delta, reason=f"[Auto-Mod] {trigger_type}")
        except Exception as e:
            logger.error(f"Failed to timeout user {member.id}: {e}")
            timeout_success = False

        # 4. Send warning feedback embed in the channel (deleted after 5s)
        try:
            warn_msg = (
                f"{member.mention}, your message has been removed due to **{trigger_type}**."
                + (" You have been timed out for 10 minutes." if timeout_success else "")
            )
            embed = EmbedBuilder.error(description=warn_msg, title="Auto-Moderation Alert")
            feedback = await channel.send(embed=embed)
            await feedback.delete(delay=5.0)
        except Exception:
            pass

        # 5. Send event log to Audit Log channel
        log_channel = self.get_log_channel(guild)
        if log_channel:
            embed = EmbedBuilder.field_embed(
                title=f"🚨 Auto-Moderation Triggered",
                description=f"Action taken against {member.mention} ({member.id})",
                fields=[
                    {"name": "Violated Filter", "value": trigger_type, "inline": True},
                    {"name": "Action Applied", "value": "Message Deleted + 10m Timeout", "inline": True},
                    {"name": "Details", "value": details, "inline": False},
                    {"name": "Channel", "value": channel.mention, "inline": True}
                ],
                color=EmbedBuilder.COLOR_ERROR
            )
            await log_channel.send(embed=embed)

    # --- AUTO MODERATION PIPELINE ---
    @commands.Cog.listener()
    async def on_message(self, message: discord.Message) -> None:
        """Core listener executing auto-moderation checks."""
        # Ignore DM or messages from our own bot
        if not message.guild or message.author.id == self.bot.user.id:
            return

        try:
            settings = await self.bot.database.get_guild_settings(message.guild.id)
        except Exception as e:
            logger.error(f"Error fetching auto-mod settings: {e}")
            return

        # Skip checks if automod is globally disabled in the guild
        if settings.get("auto_mod", 1) != 1:
            return

        guild_id = message.guild.id
        user_id = message.author.id
        key = (guild_id, user_id)
        now = time.time()

        # Handle Bot accounts (excluding our own bot)
        if message.author.bot:
            if message.author.guild_permissions.administrator:
                return

            # Bots spam check
            spam_limit = settings.get("spam_limit", 5)
            self.spam_tracker.setdefault(key, [])
            self.spam_tracker[key] = [t for t in self.spam_tracker[key] if now - t < 5.0]
            self.spam_tracker[key].append(now)

            if len(self.spam_tracker[key]) > spam_limit:
                await self.kick_spamming_bot(message, "Spamming", f"Sent more than {spam_limit} messages in 5 seconds.")
                return

            # Bots repeated messages check
            repeat_limit = settings.get("repeated_limit", 3)
            content_stripped = message.content.strip().lower()
            if content_stripped:
                self.repeat_tracker.setdefault(key, {"content": "", "count": 0})
                tracker = self.repeat_tracker[key]
                if tracker["content"] == content_stripped:
                    tracker["count"] += 1
                else:
                    tracker["content"] = content_stripped
                    tracker["count"] = 1
                if tracker["count"] >= repeat_limit:
                    tracker["count"] = 0
                    await self.kick_spamming_bot(message, "Repeated Messages", f"Sent the same message {repeat_limit} times in a row.")
                    return
            return  # Stop processing for bots after checking spam

        # If user has admin rights, bypass auto-moderation
        if message.author.guild_permissions.administrator:
            return

        # Check for Verbal Abuse / Blacklisted Keywords for Common Members
        if not self.is_special_member(message.author):
            if self.contains_verbal_abuse(message.content):
                await self.trigger_verbal_abuse_timeout(message)
                return

        # 1. SPAM CHECK (Limit messages within 5s window)
        spam_limit = settings.get("spam_limit", 5)
        self.spam_tracker.setdefault(key, [])
        # Keep only timestamps in the last 5 seconds
        self.spam_tracker[key] = [t for t in self.spam_tracker[key] if now - t < 5.0]
        self.spam_tracker[key].append(now)
        
        if len(self.spam_tracker[key]) > spam_limit:
            await self.trigger_automod(message, "Spamming", f"Sent more than {spam_limit} messages in 5 seconds.")
            return

        # 2. REPEATED MESSAGES CHECK
        repeat_limit = settings.get("repeated_limit", 3)
        content_stripped = message.content.strip().lower()
        
        if content_stripped:
            self.repeat_tracker.setdefault(key, {"content": "", "count": 0})
            tracker = self.repeat_tracker[key]
            
            if tracker["content"] == content_stripped:
                tracker["count"] += 1
            else:
                tracker["content"] = content_stripped
                tracker["count"] = 1
                
            if tracker["count"] >= repeat_limit:
                # Reset tracker
                tracker["count"] = 0
                await self.trigger_automod(message, "Repeated Messages", f"Sent the same message {repeat_limit} times in a row.")
                return

        # 3. EXCESSIVE MENTIONS CHECK
        mention_limit = settings.get("mention_limit", 5)
        # Unique user mentions (excluding bots and self)
        mentions_count = len([m for m in message.mentions if not m.bot and m.id != user_id])
        
        if mentions_count >= mention_limit:
            await self.trigger_automod(message, "Excessive Mentions", f"Mentioned {mentions_count} users (Limit: {mention_limit}).")
            return

        # 4. SUSPICIOUS LINKS CHECK
        if settings.get("links_limit", 1) == 1:
            urls = re.findall(r"https?://[^\s]+", message.content)
            suspicious_keywords = ["discord.gift", "free-nitro", "steam-gift", "gift-discord", "crypto-airdrop", "get-nitro"]
            for url in urls:
                if any(keyword in url.lower() for keyword in suspicious_keywords):
                    await self.trigger_automod(message, "Suspicious Link", f"Posted a suspicious/scam link: `{url}`")
                    return

    # --- DISPATCHED MODERATION ACTIONS LOGGER ---
    @commands.Cog.listener()
    async def on_moderation_action(self, guild: discord.Guild, action: str, moderator: discord.Member, target: Any, details: str) -> None:
        """Listens to custom dispatch events from moderation commands and logs them."""
        log_channel = self.get_log_channel(guild)
        if not log_channel:
            return

        target_str = str(target)
        if isinstance(target, (discord.Member, discord.User)):
            target_str = f"{target.mention} ({target.id})"
        elif isinstance(target, discord.Role):
            target_str = f"{target.mention} ({target.id})"

        embed = EmbedBuilder.field_embed(
            title=f"🛡️ Moderator Logging",
            fields=[
                {"name": "Action", "value": action, "inline": True},
                {"name": "Moderator", "value": moderator.mention, "inline": True},
                {"name": "Target / Scope", "value": target_str, "inline": True},
                {"name": "Reason / Details", "value": details, "inline": False}
            ],
            color=EmbedBuilder.COLOR_WARNING
        )
        try:
            await log_channel.send(embed=embed)
        except Exception as e:
            logger.error(f"Failed to send mod log: {e}")

    # --- STANDARD GUILD AUDIT EVENTS ---
    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member) -> None:
        """Log member join and kick unauthorized/malware bots."""
        if member.bot:
            kick_success = True
            try:
                await member.kick(reason="Auto-Mod: Kick unauthorized/malware bots on join.")
            except Exception as e:
                logger.error(f"Failed to automatically kick joining bot {member.id}: {e}")
                kick_success = False

            log_channel = self.get_log_channel(member.guild)
            if log_channel:
                embed = EmbedBuilder.field_embed(
                    title="🛡️ Malware Bot Blocked" if kick_success else "🛡️ Malware Bot Join Detected",
                    description=f"Action taken against bot **{member.name}** ({member.id})",
                    fields=[
                        {"name": "Reason", "value": "External bot joined the server.", "inline": True},
                        {"name": "Action Taken", "value": "Kicked" if kick_success else "Kick Attempted (Failed due to permissions)", "inline": True}
                    ],
                    color=EmbedBuilder.COLOR_ERROR
                )
                await log_channel.send(embed=embed)
            return

        log_channel = self.get_log_channel(member.guild)
        if not log_channel:
            return

        embed = EmbedBuilder.field_embed(
            title="📥 Member Joined",
            description=f"{member.mention} ({member.id}) has joined the server.",
            thumbnail_url=member.display_avatar.url,
            fields=[
                {"name": "Account Created", "value": member.created_at.strftime("%B %d, %Y"), "inline": False}
            ],
            color=EmbedBuilder.COLOR_SUCCESS
        )
        await log_channel.send(embed=embed)

    @commands.Cog.listener()
    async def on_member_remove(self, member: discord.Member) -> None:
        """Log member leave."""
        log_channel = self.get_log_channel(member.guild)
        if not log_channel:
            return

        embed = EmbedBuilder.field_embed(
            title="📤 Member Left",
            description=f"**{member.name}** ({member.id}) has left the server.",
            thumbnail_url=member.display_avatar.url,
            color=EmbedBuilder.COLOR_ERROR
        )
        await log_channel.send(embed=embed)

    @commands.Cog.listener()
    async def on_message_delete(self, message: discord.Message) -> None:
        """Log deleted message."""
        if not message.guild or message.author.bot:
            return

        log_channel = self.get_log_channel(message.guild)
        if not log_channel:
            return

        content = message.content if message.content else "*(No text content)*"
        if len(content) > 1024:
            content = content[:1020] + "..."

        embed = EmbedBuilder.field_embed(
            title="🗑️ Message Deleted",
            description=f"Message sent by {message.author.mention} in {message.channel.mention} was deleted.",
            fields=[
                {"name": "Message Content", "value": content, "inline": False}
            ],
            color=EmbedBuilder.COLOR_ERROR
        )
        await log_channel.send(embed=embed)

    @commands.Cog.listener()
    async def on_message_edit(self, before: discord.Message, after: discord.Message) -> None:
        """Log edited message."""
        if not before.guild or before.author.bot or before.content == after.content:
            return

        log_channel = self.get_log_channel(before.guild)
        if not log_channel:
            return

        before_content = before.content if before.content else "*(No content)*"
        after_content = after.content if after.content else "*(No content)*"
        
        if len(before_content) > 500: before_content = before_content[:497] + "..."
        if len(after_content) > 500: after_content = after_content[:497] + "..."

        embed = EmbedBuilder.field_embed(
            title="✏️ Message Edited",
            description=f"Message by {before.author.mention} in {before.channel.mention} was modified.",
            fields=[
                {"name": "Before", "value": before_content, "inline": False},
                {"name": "After", "value": after_content, "inline": False}
            ],
            color=EmbedBuilder.COLOR_WARNING
        )
        await log_channel.send(embed=embed)

    @commands.Cog.listener()
    async def on_member_update(self, before: discord.Member, after: discord.Member) -> None:
        """Log member updates: roles, nicknames."""
        log_channel = self.get_log_channel(before.guild)
        if not log_channel:
            return

        # Check Nickname change
        if before.nick != after.nick:
            embed = EmbedBuilder.field_embed(
                title="👤 Nickname Changed",
                description=f"{after.mention} changed their nickname.",
                fields=[
                    {"name": "Old Nickname", "value": before.nick or "None", "inline": True},
                    {"name": "New Nickname", "value": after.nick or "None", "inline": True}
                ],
                color=EmbedBuilder.COLOR_INFO
            )
            await log_channel.send(embed=embed)
            return

        # Check Roles change
        if before.roles != after.roles:
            added_roles = [r.mention for r in after.roles if r not in before.roles]
            removed_roles = [r.mention for r in before.roles if r not in after.roles]
            
            fields = []
            if added_roles:
                fields.append({"name": "Roles Granted", "value": ", ".join(added_roles), "inline": False})
            if removed_roles:
                fields.append({"name": "Roles Revoked", "value": ", ".join(removed_roles), "inline": False})

            if fields:
                embed = EmbedBuilder.field_embed(
                    title="🎖️ Roles Updated",
                    description=f"Roles for {after.mention} ({after.id}) were updated.",
                    fields=fields,
                    color=EmbedBuilder.COLOR_INFO
                )
                await log_channel.send(embed=embed)

    # --- UNIVERSAL ERROR HANDLER ---
    @commands.Cog.listener()
    async def on_app_command_error(self, interaction: discord.Interaction, error: app_commands.AppCommandError) -> None:
        """Global error handler for Slash Commands."""
        if isinstance(error, app_commands.CommandOnCooldown):
            embed = EmbedBuilder.error(
                description=f"This command is on cooldown. Try again in {round(error.retry_after, 1)} seconds.",
                title="Cooldown Active"
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)
            
        elif isinstance(error, app_commands.MissingPermissions):
            embed = EmbedBuilder.error(
                description=f"You are missing the required permissions to run this command: `{', '.join(error.missing_permissions)}`.",
                title="Access Denied"
            )
            if interaction.response.is_done():
                await interaction.followup.send(embed=embed, ephemeral=True)
            else:
                await interaction.response.send_message(embed=embed, ephemeral=True)
                
        elif isinstance(error, app_commands.BotMissingPermissions):
            embed = EmbedBuilder.error(
                description=f"I require the following permissions to execute this command: `{', '.join(error.missing_permissions)}`.",
                title="Bot Permission Error"
            )
            if interaction.response.is_done():
                await interaction.followup.send(embed=embed, ephemeral=True)
            else:
                await interaction.response.send_message(embed=embed, ephemeral=True)
                
        elif isinstance(error, app_commands.CheckFailure):
            # Already handled in global interaction check
            return
            
        else:
            logger.exception(f"Unhandled app command error in slash tree: {error}")
            embed = EmbedBuilder.error(
                description="An unexpected error occurred while executing this command.",
                title="Execution Error"
            )
            try:
                if interaction.response.is_done():
                    await interaction.followup.send(embed=embed, ephemeral=True)
                else:
                    await interaction.response.send_message(embed=embed, ephemeral=True)
            except Exception:
                pass

    @commands.Cog.listener()
    async def on_command_error(self, ctx: commands.Context, error: commands.CommandError) -> None:
        """Global error handler for Prefix Text Commands."""
        if isinstance(error, commands.CommandNotFound):
            return  # Ignore command not found errors to avoid chat spam
            
        elif isinstance(error, (commands.CheckFailure, commands.NotOwner)):
            embed = EmbedBuilder.error(
                description="Only the bot owner is authorized to use commands.",
                title="Access Denied"
            )
            await ctx.reply(embed=embed)
            return

        elif isinstance(error, commands.MissingPermissions):
            embed = EmbedBuilder.error(
                description=f"You lack the permissions required to run this command: `{', '.join(error.missing_permissions)}`.",
                title="Permission Denied"
            )
            await ctx.reply(embed=embed)
            
        elif isinstance(error, commands.BotMissingPermissions):
            embed = EmbedBuilder.error(
                description=f"I require permissions to execute this: `{', '.join(error.missing_permissions)}`.",
                title="Missing Permissions"
            )
            await ctx.reply(embed=embed)
            
        else:
            logger.exception(f"Unhandled prefix command error: {error}")
            embed = EmbedBuilder.error(
                description="An error occurred while executing this command.",
                title="Error"
            )
            await ctx.reply(embed=embed)

async def setup(bot):
    await bot.add_cog(Events(bot))
