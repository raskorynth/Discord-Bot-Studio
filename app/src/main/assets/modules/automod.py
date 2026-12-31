"""Auto moderation: banned words, invite links and spam."""
import collections
import datetime
import re
import time

import discord
from discord.ext import commands

import botkit

INVITE = re.compile(r"(discord\.gg|discord(app)?\.com/invite)/\S+", re.I)


class AutoMod(commands.Cog):
    def __init__(self):
        self.recent = collections.defaultdict(collections.deque)

    def violation(self, content: str, key, now: float):
        cfg = botkit.settings("automod")
        for word in cfg.get("banned_words", []):
            if word and re.search(rf"(?<!\w){re.escape(word)}(?!\w)", content, re.I):
                return "banned word"
        if cfg.get("block_invites", True) and INVITE.search(content):
            return "invite link"
        times = self.recent[key]
        times.append(now)
        while times and now - times[0] > 5:
            times.popleft()
        if len(times) > cfg.get("max_per_5s", 6):
            return "spam"
        return None

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot or not message.guild or message.author.guild_permissions.manage_messages:
            return
        reason = self.violation(message.content, (message.guild.id, message.author.id), time.monotonic())
        if not reason:
            return
        try:
            await message.delete()
            if reason == "spam":
                minutes = botkit.settings("automod").get("spam_timeout_minutes", 5)
                await message.author.timeout(datetime.timedelta(minutes=minutes))
            await message.channel.send(f"{message.author.mention} message removed: {reason}.", delete_after=5)
        except discord.HTTPException as error:
            print(f"AutoMod could not act: {error}")


async def setup(bot):
    await bot.add_cog(AutoMod())
