"""Entry point of your bot. The token comes from the encrypted secret store."""
import os
import traceback

import discord
from discord.ext import commands

import botkit


class Bot(commands.Bot):
    async def setup_hook(self):
        for name in botkit.module_names():
            try:
                await self.load_extension(name)
                print(f"Loaded {name}")
            except Exception:
                traceback.print_exc()
        await botkit.sync_commands(self)

    async def on_ready(self):
        await botkit.apply_presence(self)


status, activity = botkit.presence()
bot = Bot(command_prefix=botkit.config().get("prefix", "!"), intents=botkit.intents(),
          status=status, activity=activity)


@bot.tree.command(description="Check that the bot is alive")
async def ping(interaction: discord.Interaction):
    await interaction.response.send_message(f"Pong! {bot.latency * 1000:.0f} ms")


bot.run(os.environ["DISCORD_TOKEN"])
