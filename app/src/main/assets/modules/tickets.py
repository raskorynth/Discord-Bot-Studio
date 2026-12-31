"""Button-based support tickets. Run /ticket_panel in a channel."""
import discord
from discord import app_commands
from discord.ext import commands

import botkit


class CloseView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Close ticket", style=discord.ButtonStyle.danger, custom_id="ticket:close")
    async def close(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message("Closing…")
        await interaction.channel.delete()


class OpenView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Open ticket", emoji="🎫", style=discord.ButtonStyle.primary, custom_id="ticket:open")
    async def open(self, interaction: discord.Interaction, button: discord.ui.Button):
        cfg = botkit.settings("tickets")
        guild, user = interaction.guild, interaction.user
        name = f"ticket-{user.id}"
        existing = discord.utils.get(guild.text_channels, name=name)
        if existing:
            return await interaction.response.send_message(f"You already have {existing.mention}", ephemeral=True)
        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            user: discord.PermissionOverwrite(view_channel=True, send_messages=True),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_channels=True),
        }
        staff = discord.utils.get(guild.roles, name=cfg.get("staff_role", "Staff"))
        if staff:
            overwrites[staff] = discord.PermissionOverwrite(view_channel=True, send_messages=True)
        category = discord.utils.get(guild.categories, name=cfg.get("category", "Tickets"))
        try:
            channel = await guild.create_text_channel(name, overwrites=overwrites, category=category)
        except discord.Forbidden:
            return await interaction.response.send_message("I need the Manage Channels permission.", ephemeral=True)
        await channel.send(f"{user.mention} {cfg.get('greeting', 'How can we help?')}", view=CloseView())
        await interaction.response.send_message(f"Created {channel.mention}", ephemeral=True)


class Tickets(commands.Cog):
    @app_commands.command(description="Post the ticket button here")
    @app_commands.guild_only()
    @app_commands.default_permissions(manage_guild=True)
    async def ticket_panel(self, interaction: discord.Interaction):
        await interaction.channel.send("Need help? Open a ticket.", view=OpenView())
        await interaction.response.send_message("Panel posted.", ephemeral=True)


async def setup(bot):
    bot.add_view(OpenView())
    bot.add_view(CloseView())
    await bot.add_cog(Tickets())
