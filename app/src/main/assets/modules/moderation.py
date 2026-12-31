"""Moderation slash commands: kick, ban, timeout, clear, warn."""
import datetime

import discord
from discord import app_commands
from discord.ext import commands

import botkit


def outranks(interaction: discord.Interaction, target: discord.Member) -> bool:
    owner = interaction.guild.owner_id == interaction.user.id
    return target.id != interaction.guild.owner_id and (owner or interaction.user.top_role > target.top_role)


class Moderation(commands.Cog):
    async def act(self, interaction, member, action, done):
        if not outranks(interaction, member):
            return await interaction.response.send_message("You can't moderate that member.", ephemeral=True)
        try:
            await action()
        except discord.Forbidden:
            return await interaction.response.send_message("My role is too low or I lack permission.", ephemeral=True)
        await interaction.response.send_message(f"{done}: {member}")

    @app_commands.command(description="Kick a member")
    @app_commands.guild_only()
    @app_commands.default_permissions(kick_members=True)
    async def kick(self, interaction: discord.Interaction, member: discord.Member, reason: str = "No reason"):
        await self.act(interaction, member, lambda: member.kick(reason=reason), "Kicked")

    @app_commands.command(description="Ban a member")
    @app_commands.guild_only()
    @app_commands.default_permissions(ban_members=True)
    async def ban(self, interaction: discord.Interaction, member: discord.Member, reason: str = "No reason"):
        await self.act(interaction, member, lambda: member.ban(reason=reason), "Banned")

    @app_commands.command(description="Time a member out")
    @app_commands.guild_only()
    @app_commands.default_permissions(moderate_members=True)
    async def timeout(self, interaction: discord.Interaction, member: discord.Member,
                      minutes: app_commands.Range[int, 1, 40320] = 10):
        until = datetime.timedelta(minutes=minutes)
        await self.act(interaction, member, lambda: member.timeout(until), f"Timed out for {minutes} min")

    @app_commands.command(description="Delete recent messages")
    @app_commands.guild_only()
    @app_commands.default_permissions(manage_messages=True)
    async def clear(self, interaction: discord.Interaction, amount: app_commands.Range[int, 1, 100]):
        await interaction.response.defer(ephemeral=True)
        deleted = await interaction.channel.purge(limit=amount)
        await interaction.followup.send(f"Deleted {len(deleted)} message(s).", ephemeral=True)

    @app_commands.command(description="Warn a member")
    @app_commands.guild_only()
    @app_commands.default_permissions(moderate_members=True)
    async def warn(self, interaction: discord.Interaction, member: discord.Member, reason: str):
        count = botkit.store.add(f"warn:{interaction.guild_id}:{member.id}", 1)
        await interaction.response.send_message(f"{member.mention} warned ({count} total): {reason}")


async def setup(bot):
    await bot.add_cog(Moderation())
