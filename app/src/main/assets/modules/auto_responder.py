"""Replies when a message contains a trigger. Settings lines: trigger=reply."""
import re

import discord
from discord.ext import commands

import botkit


def answer(content: str, rules):
    for line in rules:
        trigger, _, reply = line.partition("=")
        if trigger.strip() and reply and re.search(rf"(?<!\w){re.escape(trigger.strip())}(?!\w)", content, re.I):
            return reply.strip()
    return None


class AutoResponder(commands.Cog):
    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot:
            return
        reply = answer(message.content, botkit.settings("auto_responder").get("rules", []))
        if reply:
            await message.channel.send(reply, allowed_mentions=discord.AllowedMentions.none())


async def setup(bot):
    await bot.add_cog(AutoResponder())
