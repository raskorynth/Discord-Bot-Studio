"""Give roles when members react. Use /reaction_role on a message."""
import discord
from discord import app_commands
from discord.ext import commands

import botkit


class ReactionRoles(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(description="Link an emoji on a message (in this channel) to a role")
    @app_commands.guild_only()
    @app_commands.default_permissions(manage_roles=True)
    async def reaction_role(self, interaction: discord.Interaction, message_id: str, emoji: str, role: discord.Role):
        if role >= interaction.guild.me.top_role or (
                interaction.user.id != interaction.guild.owner_id and role >= interaction.user.top_role):
            return await interaction.response.send_message("That role is too high.", ephemeral=True)
        try:
            message = await interaction.channel.fetch_message(int(message_id))
            await message.add_reaction(emoji)
        except (ValueError, discord.HTTPException):
            return await interaction.response.send_message("Bad message ID or emoji.", ephemeral=True)
        botkit.store.set(f"rr:{message.id}:{discord.PartialEmoji.from_str(emoji)}", role.id)
        await interaction.response.send_message("Reaction role saved.", ephemeral=True)

    async def change(self, payload: discord.RawReactionActionEvent, add: bool):
        role_id = botkit.store.get(f"rr:{payload.message_id}:{payload.emoji}")
        guild = self.bot.get_guild(payload.guild_id) if payload.guild_id else None
        if not role_id or not guild or payload.user_id == self.bot.user.id:
            return
        role = guild.get_role(role_id)
        try:
            member = guild.get_member(payload.user_id) or await guild.fetch_member(payload.user_id)
            if role and not member.bot:
                await (member.add_roles(role) if add else member.remove_roles(role))
        except discord.HTTPException as error:
            print(f"Reaction role failed: {error}")

    @commands.Cog.listener()
    async def on_raw_reaction_add(self, payload):
        await self.change(payload, True)

    @commands.Cog.listener()
    async def on_raw_reaction_remove(self, payload):
        await self.change(payload, False)


async def setup(bot):
    await bot.add_cog(ReactionRoles(bot))
