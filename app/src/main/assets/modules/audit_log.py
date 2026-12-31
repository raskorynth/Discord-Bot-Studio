"""Logs deletions, edits, joins, leaves and bans to a channel."""
import discord
from discord.ext import commands

import botkit


class AuditLog(commands.Cog):
    async def log(self, guild, title, text, color=0x8B5CF6):
        channel = botkit.find_channel(guild, botkit.settings("audit_log").get("channel", "logs"))
        if channel:
            embed = discord.Embed(title=title, description=text[:4000], color=color,
                                  timestamp=discord.utils.utcnow())
            await channel.send(embed=embed)

    @commands.Cog.listener()
    async def on_message_delete(self, message):
        if message.guild and not message.author.bot:
            await self.log(message.guild, "Message deleted",
                           f"{message.author.mention} in {message.channel.mention}\n{message.content}", 0xEF4444)

    @commands.Cog.listener()
    async def on_message_edit(self, before, after):
        if before.guild and not before.author.bot and before.content != after.content:
            await self.log(before.guild, "Message edited",
                           f"{before.author.mention}\nBefore: {before.content[:1800]}\nAfter: {after.content[:1800]}")

    @commands.Cog.listener()
    async def on_member_join(self, member):
        await self.log(member.guild, "Member joined", member.mention, 0x22C55E)

    @commands.Cog.listener()
    async def on_member_remove(self, member):
        await self.log(member.guild, "Member left", str(member))

    @commands.Cog.listener()
    async def on_member_ban(self, guild, user):
        await self.log(guild, "Member banned", str(user), 0xEF4444)


async def setup(bot):
    await bot.add_cog(AuditLog())
