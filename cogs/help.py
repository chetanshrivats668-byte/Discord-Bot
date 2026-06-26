import discord
from discord.ext import commands
from discord import app_commands
from utils.embeds import EmbedBuilder

class Help(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(
        name="help",
        description="Display information about the bot's commands and features."
    )
    async def help_slash(self, interaction: discord.Interaction) -> None:
        """Interactive help command."""
        # Query bot prefix for description
        prefix = "!"
        if interaction.guild:
            try:
                settings = await self.bot.database.get_guild_settings(interaction.guild.id)
                prefix = settings.get("prefix", "!")
            except Exception:
                pass

        fields = [
            {
                "name": "🤖 AI Chat",
                "value": (
                    "• **Mention the Bot:** Simply ping me and ask a question!\n"
                    "• `/clear_memory` - Reset the conversation history for the current channel."
                ),
                "inline": False
            },
            {
                "name": "🛡️ Moderation Commands (Admin/Mod Only)",
                "value": (
                    "• `/warn` `<user>` `<reason>` - Warn a member.\n"
                    "• `/purge` `<amount>` - Delete a specified number of messages.\n"
                    "• `/kick` `<user>` `<reason>` - Kick a member from the server.\n"
                    "• `/ban` `<user>` `<reason>` - Ban a member from the server.\n"
                    "• `/timeout` `<user>` `<duration>` `<reason>` - Timeout a member.\n"
                    "• `/lock` [channel] - Lock down a channel.\n"
                    "• `/unlock` [channel] - Unlock a locked channel.\n"
                    "• `/slowmode` `<seconds>` - Adjust slowmode settings for a channel."
                ),
                "inline": False
            },
            {
                "name": "⚙️ Administration Settings",
                "value": (
                    "• `/settings` - View or update the prefix, auto-moderation settings, and spam limits."
                ),
                "inline": False
            },
            {
                "name": "ℹ️ Utility Commands",
                "value": (
                    "• `/ping` - Show bot latency.\n"
                    "• `/about` - Information about the bot.\n"
                    "• `/stats` - Displays bot performance and metrics.\n"
                    "• `/serverinfo` - Display detailed server information.\n"
                    "• `/userinfo` `<user>` - Display detailed member information.\n"
                    "• `/avatar` `<user>` - Show user profile picture.\n"
                    "• `/invite` - Get the invite link for this bot."
                ),
                "inline": False
            }
        ]

        embed = EmbedBuilder.field_embed(
            title="AI Discord Bot Help Manual",
            description=(
                f"I am a multi-functional Discord Bot powered by Groq LLM API and built with python.\n"
                f"Use my slash commands or mention me to start a chat!\n\n"
                f"**Current Guild Prefix:** `{prefix}`"
            ),
            fields=fields,
            color=EmbedBuilder.COLOR_INFO,
            footer_text="Use /commands for direct access."
        )

        await interaction.response.send_message(embed=embed)

async def setup(bot):
    await bot.add_cog(Help(bot))
