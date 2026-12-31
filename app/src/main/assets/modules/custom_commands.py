"""Slash commands defined in the module settings as name=response.

After editing the list press Reload so Discord gets the new commands.
"""
import discord
from discord import app_commands

import botkit

_added = []


def make(name: str, response: str):
    async def callback(interaction: discord.Interaction):
        await interaction.response.send_message(response)
    return app_commands.Command(name=name, description=f"Custom command /{name}", callback=callback)


async def setup(bot):
    for line in botkit.settings("custom_commands").get("commands", ["hello=Hello there!"]):
        name, _, response = line.partition("=")
        name = name.strip().lower()
        if not response or bot.tree.get_command(name):
            continue
        try:
            bot.tree.add_command(make(name, response.strip()))
            _added.append(name)
        except (ValueError, app_commands.CommandLimitReached) as error:
            print(f"Skipped custom command {name!r}: {error}")


async def teardown(bot):
    for name in _added:
        bot.tree.remove_command(name)
    _added.clear()
