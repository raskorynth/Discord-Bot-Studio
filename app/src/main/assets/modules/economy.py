"""Coins: balance, work, pay, leaderboard."""
import random
import time

import discord
from discord import app_commands
from discord.ext import commands

import botkit


def key(guild_id, user_id):
    return f"coins:{guild_id}:{user_id}"


class Economy(commands.Cog):
    @app_commands.command(description="Show a balance")
    @app_commands.guild_only()
    async def balance(self, interaction: discord.Interaction, member: discord.Member = None):
        member = member or interaction.user
        coins = botkit.store.get(key(interaction.guild_id, member.id), 0)
        await interaction.response.send_message(f"{member.display_name} has {coins} {botkit.settings('economy').get('currency', 'coins')}.")

    @app_commands.command(description="Earn some coins")
    @app_commands.guild_only()
    async def work(self, interaction: discord.Interaction):
        cfg = botkit.settings("economy")
        stamp = f"worked:{interaction.guild_id}:{interaction.user.id}"
        wait = cfg.get("work_cooldown_minutes", 60) * 60 - (time.time() - botkit.store.get(stamp, 0))
        if wait > 0:
            return await interaction.response.send_message(f"Rest for {int(wait // 60) + 1} more minute(s).", ephemeral=True)
        pay = random.randint(10, max(10, cfg.get("work_max", 50)))
        botkit.store.set(stamp, time.time())
        total = botkit.store.add(key(interaction.guild_id, interaction.user.id), pay)
        await interaction.response.send_message(f"You earned {pay}. Balance: {total}.")

    @app_commands.command(description="Give coins to someone")
    @app_commands.guild_only()
    async def pay(self, interaction: discord.Interaction, member: discord.Member,
                  amount: app_commands.Range[int, 1, 1000000000]):
        mine = key(interaction.guild_id, interaction.user.id)
        if member.bot or member.id == interaction.user.id or botkit.store.get(mine, 0) < amount:
            return await interaction.response.send_message("That payment isn't possible.", ephemeral=True)
        botkit.store.add(mine, -amount)
        botkit.store.add(key(interaction.guild_id, member.id), amount)
        await interaction.response.send_message(f"Sent {amount} to {member.mention}.")

    @app_commands.command(description="Richest members")
    @app_commands.guild_only()
    async def rich(self, interaction: discord.Interaction):
        rows = sorted(botkit.store.items(f"coins:{interaction.guild_id}:"), key=lambda r: -r[1])[:10]
        lines = [f"{i}. <@{k.rsplit(':', 1)[1]}> — {v}" for i, (k, v) in enumerate(rows, 1)]
        await interaction.response.send_message("\n".join(lines) or "No balances yet.",
                                                allowed_mentions=discord.AllowedMentions.none())


async def setup(bot):
    await bot.add_cog(Economy())
