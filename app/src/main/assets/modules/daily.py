"""/daily reward with a streak bonus. Coins are shared with the Economy module."""
import time

import discord
from discord import app_commands
from discord.ext import commands

import botkit


class Daily(commands.Cog):
    @app_commands.command(description="Claim your daily reward")
    @app_commands.guild_only()
    async def daily(self, interaction: discord.Interaction):
        cfg = botkit.settings("daily")
        who = f"{interaction.guild_id}:{interaction.user.id}"
        last, streak = botkit.store.get("daily:" + who, [0, 0])
        elapsed = time.time() - last
        if elapsed < 86400:
            return await interaction.response.send_message(
                f"Come back <t:{int(last + 86400)}:R>.", ephemeral=True)
        streak = streak + 1 if elapsed < 172800 else 1
        reward = cfg.get("amount", 100) + cfg.get("streak_bonus", 10) * min(streak - 1, 30)
        botkit.store.set("daily:" + who, [time.time(), streak])
        total = botkit.store.add("coins:" + who, reward)
        await interaction.response.send_message(f"+{reward} (streak {streak}). Balance: {total}.")


async def setup(bot):
    await bot.add_cog(Daily())
