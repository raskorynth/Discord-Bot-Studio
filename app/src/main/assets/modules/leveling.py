"""XP and levels for chatting."""
import random
import time

import discord
from discord import app_commands
from discord.ext import commands

import botkit


def level_of(xp: int) -> int:
    return int((xp / 100) ** 0.5)


class Leveling(commands.Cog):
    def __init__(self):
        self.last = {}

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot or not message.guild:
            return
        cfg = botkit.settings("leveling")
        who = (message.guild.id, message.author.id)
        if time.monotonic() - self.last.get(who, -1e9) < cfg.get("cooldown_seconds", 60):
            return
        self.last[who] = time.monotonic()
        gain = random.randint(10, max(10, cfg.get("max_xp", 25)))
        xp = botkit.store.add(f"xp:{who[0]}:{who[1]}", gain)
        if level_of(xp) > level_of(xp - gain):
            text = cfg.get("message", "{user} reached level {level}!")
            await message.channel.send(botkit.fill(text.replace("{level}", str(level_of(xp))), message.author))

    @app_commands.command(description="Show a member's level")
    @app_commands.guild_only()
    async def rank(self, interaction: discord.Interaction, member: discord.Member = None):
        member = member or interaction.user
        xp = botkit.store.get(f"xp:{interaction.guild_id}:{member.id}", 0)
        await interaction.response.send_message(f"{member.display_name}: level {level_of(xp)} ({xp} XP)")


async def setup(bot):
    await bot.add_cog(Leveling())
