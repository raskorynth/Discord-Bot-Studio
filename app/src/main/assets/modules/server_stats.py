"""/serverstats, plus an optional voice channel showing the member count."""
import discord
from discord import app_commands
from discord.ext import commands, tasks

import botkit


class ServerStats(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    async def cog_load(self):
        self.refresh.start()

    async def cog_unload(self):
        self.refresh.cancel()

    @app_commands.command(description="Server statistics")
    @app_commands.guild_only()
    async def serverstats(self, interaction: discord.Interaction):
        guild = interaction.guild
        embed = discord.Embed(title=guild.name, color=0x3B82F6)
        for name, value in (("Members", guild.member_count), ("Channels", len(guild.channels)),
                            ("Roles", len(guild.roles)), ("Boosts", guild.premium_subscription_count)):
            embed.add_field(name=name, value=value)
        embed.add_field(name="Created", value=discord.utils.format_dt(guild.created_at, "D"))
        await interaction.response.send_message(embed=embed)

    @tasks.loop(minutes=10)  # Discord limits channel renames, keep this slow
    async def refresh(self):
        channel_id = str(botkit.settings("server_stats").get("counter_channel_id", "")).strip()
        channel = self.bot.get_channel(int(channel_id)) if channel_id.isdigit() else None
        if channel:
            name = f"Members: {channel.guild.member_count}"
            if channel.name != name:
                try:
                    await channel.edit(name=name)
                except discord.HTTPException as error:
                    print(f"Counter update failed: {error}")

    @refresh.before_loop
    async def ready(self):
        await self.bot.wait_until_ready()


async def setup(bot):
    await bot.add_cog(ServerStats(bot))
