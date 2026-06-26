import discord
from discord.ext import commands
from discord import app_commands
from utils.embeds import EmbedBuilder
from utils.helpers import split_message
from utils.logger import setup_logger

logger = setup_logger("ChatCog")

class Chat(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message) -> None:
        """Listens for mentions of the bot and responds using the AI Service."""
        # 1. Ignore bots (including itself)
        if message.author.bot:
            return

        # 2. Check if the bot was mentioned (exclude @everyone and @here)
        if self.bot.user not in message.mentions or message.mention_everyone:
            return

        # 3. Double check it's not a text prefix command
        ctx = await self.bot.get_context(message)
        if ctx.valid:
            # If this is a valid prefix command, let the command handler execute it instead of AI Chat
            return

        # Clean the mention from the message to get the raw prompt
        # Replace the mention syntax (e.g. <@bot_id> or <@!bot_id>) with empty string
        raw_prompt = message.content
        mention_str = f"<@!{self.bot.user.id}>"
        mention_str_alt = f"<@{self.bot.user.id}>"
        
        raw_prompt = raw_prompt.replace(mention_str, "").replace(mention_str_alt, "").strip()

        # If they just pinged the bot with no text, send a helpful prompt
        if not raw_prompt:
            prefix = await self.bot.get_dynamic_prefix(self.bot, message)
            embed = EmbedBuilder.info(
                description=f"Hello {message.author.mention}! I am your AI Assistant.\n"
                            f"Mention me followed by a prompt to chat, or use `/help` to see my commands.\n\n"
                            f"**Prefix:** `{prefix}`\n"
                            f"**Try:** `/about` or `/clear_memory`",
                title="Hello!"
            )
            await message.reply(embed=embed, mention_author=True)
            return

        # Trigger typing indicator and call the AI service
        try:
            async with message.channel.typing():
                # Get conversation context
                history = await self.bot.memory.get_context(message.channel.id)
                
                # Append user prompt to history
                # We format user name to let LLM know who is speaking
                formatted_prompt = f"{message.author.display_name}: {raw_prompt}"
                history.append({"role": "user", "content": formatted_prompt})

                # Call Groq AI service
                response_text = await self.bot.ai.generate_response(history)

                # Save the user and bot interaction into memory (unformatted for DB/memory purity)
                await self.bot.memory.add_message(
                    guild_id=message.guild.id if message.guild else None,
                    channel_id=message.channel.id,
                    role="user",
                    content=raw_prompt
                )
                await self.bot.memory.add_message(
                    guild_id=message.guild.id if message.guild else None,
                    channel_id=message.channel.id,
                    role="assistant",
                    content=response_text
                )

                # Send response, splitting if it exceeds Discord's limit
                chunks = split_message(response_text)
                
                # Reply to the original message
                first = True
                for chunk in chunks:
                    if first:
                        await message.reply(chunk, mention_author=False)
                        first = False
                    else:
                        await message.channel.send(chunk)
                        
        except Exception as e:
            logger.exception(f"Error handling AI chat for message {message.id}")
            embed = EmbedBuilder.error(
                description="I encountered an error while trying to process your request. Please try again later.",
                title="AI Error"
            )
            await message.reply(embed=embed, mention_author=True)

    @app_commands.command(
        name="clear_memory",
        description="Resets/clears the recent chat memory for this channel."
    )
    async def clear_memory_slash(self, interaction: discord.Interaction) -> None:
        """Clear memory slash command."""
        try:
            await interaction.response.defer(ephemeral=True)
            await self.bot.memory.clear_memory(interaction.channel_id)
            
            embed = EmbedBuilder.success(
                description="Successfully cleared all conversation memory for this channel.",
                title="Memory Cleared"
            )
            await interaction.followup.send(embed=embed)
        except Exception as e:
            logger.exception(f"Failed to clear memory for channel {interaction.channel_id}: {e}")
            embed = EmbedBuilder.error(
                description="An error occurred while attempting to clear the memory.",
                title="Database Error"
            )
            await interaction.followup.send(embed=embed)

async def setup(bot):
    await bot.add_cog(Chat(bot))
