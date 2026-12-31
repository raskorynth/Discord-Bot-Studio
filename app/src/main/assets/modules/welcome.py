"""Welcome and goodbye messages."""
import discord
from discord.ext import commands

import botkit


class Welcome(commands.Cog):
    async def post(self, member: discord.Member, key: str):
        cfg = botkit.settings("welcome")
        channel = botkit.find_channel(member.guild, cfg.get("channel", "general")) or member.guild.system_channel
        text = cfg.get(key, "")
        if channel and text:
            await channel.send(botkit.fill(text, member))

    @commands.Cog.listener()
    async def on_member_join(self, member):
        await self.post(member, "join_message")

    @commands.Cog.listener()
    async def on_member_remove(self, member):
        await self.post(member, "leave_message")


async def setup(bot):
    await bot.add_cog(Welcome())
