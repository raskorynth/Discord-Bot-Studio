"""Button giveaways that survive restarts: /giveaway."""
import random
import time

import discord
from discord import app_commands
from discord.ext import commands, tasks

import botkit


class JoinView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Join", emoji="🎉", style=discord.ButtonStyle.success, custom_id="giveaway:join")
    async def join(self, interaction: discord.Interaction, button: discord.ui.Button):
        key = f"gw:{interaction.message.id}"
        data = botkit.store.get(key)
        if not data:
            return await interaction.response.send_message("This giveaway has ended.", ephemeral=True)
        if interaction.user.id not in data["entries"]:
            data["entries"].append(interaction.user.id)
            botkit.store.set(key, data)
        await interaction.response.send_message("You're in!", ephemeral=True)


class Giveaway(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    async def cog_load(self):
        self.finish.start()

    async def cog_unload(self):
        self.finish.cancel()

    @app_commands.command(description="Start a giveaway")
    @app_commands.guild_only()
    @app_commands.default_permissions(manage_guild=True)
    async def giveaway(self, interaction: discord.Interaction, prize: str,
                       minutes: app_commands.Range[int, 1, 43200], winners: app_commands.Range[int, 1, 20] = 1):
        ends = int(time.time()) + minutes * 60
        await interaction.response.send_message(f"🎉 **{prize}** — ends <t:{ends}:R>", view=JoinView())
        message = await interaction.original_response()
        botkit.store.set(f"gw:{message.id}", {"channel": interaction.channel_id, "prize": prize,
                                              "ends": ends, "winners": winners, "entries": []})

    @tasks.loop(seconds=15)
    async def finish(self):
        for key, data in botkit.store.items("gw:"):
            if data["ends"] > time.time():
                continue
            botkit.store.delete(key)
            try:
                channel = self.bot.get_channel(data["channel"]) or await self.bot.fetch_channel(data["channel"])
                chosen = random.sample(data["entries"], min(data["winners"], len(data["entries"])))
                text = ", ".join(f"<@{u}>" for u in chosen) or "nobody entered"
                await channel.send(f"Giveaway for **{data['prize']}** ended. Winner: {text}")
            except discord.HTTPException as error:
                print(f"Giveaway could not finish: {error}")

    @finish.before_loop
    async def ready(self):
        await self.bot.wait_until_ready()


async def setup(bot):
    bot.add_view(JoinView())
    await bot.add_cog(Giveaway(bot))
