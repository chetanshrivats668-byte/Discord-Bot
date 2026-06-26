import discord
from datetime import datetime
from typing import Optional, Any

class EmbedBuilder:
    # Premium theme colors
    COLOR_INFO = 0x5865F2     # Discord Blurple
    COLOR_SUCCESS = 0x2ECC71  # Emerald Green
    COLOR_ERROR = 0xE74C3C    # Alizarin Red
    COLOR_WARNING = 0xF1C40F  # Sun Flower Yellow
    COLOR_AI = 0x9B59B6       # Amethyst Purple

    @staticmethod
    def _create_base_embed(
        title: Optional[str] = None,
        description: Optional[str] = None,
        color: int = COLOR_INFO,
        timestamp: bool = True
    ) -> discord.Embed:
        """Helper to create a basic embed with standard configurations."""
        embed = discord.Embed(
            title=title,
            description=description,
            color=color
        )
        if timestamp:
            embed.timestamp = datetime.utcnow()
        return embed

    @classmethod
    def info(
        cls,
        description: str,
        title: Optional[str] = "Info",
        footer_text: Optional[str] = None,
        footer_icon: Optional[str] = None
    ) -> discord.Embed:
        """Create a standard informational embed."""
        embed = cls._create_base_embed(title=title, description=description, color=cls.COLOR_INFO)
        if footer_text:
            embed.set_footer(text=footer_text, icon_url=footer_icon)
        return embed

    @classmethod
    def success(
        cls,
        description: str,
        title: Optional[str] = "Success",
        footer_text: Optional[str] = None,
        footer_icon: Optional[str] = None
    ) -> discord.Embed:
        """Create a success embed."""
        embed = cls._create_base_embed(title=f"✅ {title}", description=description, color=cls.COLOR_SUCCESS)
        if footer_text:
            embed.set_footer(text=footer_text, icon_url=footer_icon)
        return embed

    @classmethod
    def error(
        cls,
        description: str,
        title: Optional[str] = "Error",
        footer_text: Optional[str] = None,
        footer_icon: Optional[str] = None
    ) -> discord.Embed:
        """Create an error embed."""
        embed = cls._create_base_embed(title=f"❌ {title}", description=description, color=cls.COLOR_ERROR)
        if footer_text:
            embed.set_footer(text=footer_text, icon_url=footer_icon)
        return embed

    @classmethod
    def warning(
        cls,
        description: str,
        title: Optional[str] = "Warning",
        footer_text: Optional[str] = None,
        footer_icon: Optional[str] = None
    ) -> discord.Embed:
        """Create a warning embed."""
        embed = cls._create_base_embed(title=f"⚠️ {title}", description=description, color=cls.COLOR_WARNING)
        if footer_text:
            embed.set_footer(text=footer_text, icon_url=footer_icon)
        return embed

    @classmethod
    def ai_response(
        cls,
        description: str,
        title: Optional[str] = "AI Assistant",
        prompt: Optional[str] = None,
        footer_text: Optional[str] = "Powered by Groq",
        footer_icon: Optional[str] = None
    ) -> discord.Embed:
        """Create a stylized embed for AI responses."""
        embed = cls._create_base_embed(title=title, description=description, color=cls.COLOR_AI)
        if prompt:
            # Truncate prompt if it's too long for a field name (limit 256)
            truncated_prompt = prompt[:250] + "..." if len(prompt) > 250 else prompt
            embed.add_field(name="Prompt", value=truncated_prompt, inline=False)
        embed.set_footer(text=footer_text, icon_url=footer_icon)
        return embed

    @classmethod
    def field_embed(
        cls,
        title: str,
        description: Optional[str] = None,
        fields: Optional[list[dict[str, Any]]] = None,
        color: int = COLOR_INFO,
        thumbnail_url: Optional[str] = None,
        image_url: Optional[str] = None,
        footer_text: Optional[str] = None,
        footer_icon: Optional[str] = None
    ) -> discord.Embed:
        """Create an embed with multiple fields, thumbnail, or main image."""
        embed = cls._create_base_embed(title=title, description=description, color=color)
        if fields:
            for field in fields:
                embed.add_field(
                    name=field.get("name", "Field"),
                    value=field.get("value", "\u200b"),
                    inline=field.get("inline", False)
                )
        if thumbnail_url:
            embed.set_thumbnail(url=thumbnail_url)
        if image_url:
            embed.set_image(url=image_url)
        if footer_text:
            embed.set_footer(text=footer_text, icon_url=footer_icon)
        return embed
