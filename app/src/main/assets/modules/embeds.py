"""/embed builds a custom embed."""
import discord
from discord import app_commands
from discord.ext import commands

import botkit


class Embeds(commands.Cog):
    @app_commands.command(description="Send a custom embed")
    @app_commands.guild_only()
    @app_commands.default_permissions(manage_messages=True)
    async def embed(self, interaction: discord.Interaction, title: str, description: str,
                    image_url: str = None, color: str = None):
        cfg = botkit.settings("embeds")
        try:
            value = int((color or cfg.get("color", "8B5CF6")).lstrip("#"), 16)
            card = discord.Embed(title=title[:256], description=description.replace("\\n", "\n"), color=value)
            if image_url:
                card.set_image(url=image_url)
            if cfg.get("footer"):
                card.set_footer(text=cfg["footer"])
            await interaction.channel.send(embed=card)
        except (ValueError, discord.HTTPException):
            return await interaction.response.send_message("Check the color, URL and text length.", ephemeral=True)
        await interaction.response.send_message("Sent.", ephemeral=True)


async def setup(bot):
    await bot.add_cog(Embeds())
