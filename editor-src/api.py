"""Generates completion data from the discord.py version the app ships."""
import inspect, json, discord
from discord.ext import commands, tasks
from discord import app_commands

def names(obj):
    return sorted(n for n in dir(obj) if not n.startswith("_"))

data = {k: names(v) for k, v in {
    "discord": discord, "commands": commands, "app_commands": app_commands, "tasks": tasks,
    "interaction": discord.Interaction, "ctx": commands.Context, "member": discord.Member,
    "message": discord.Message, "guild": discord.Guild, "channel": discord.TextChannel,
    "bot": commands.Bot, "embed": discord.Embed, "role": discord.Role}.items()}
for extra, items in {"interaction": ["user", "guild", "channel", "response", "followup", "client", "guild_id", "channel_id"],
                     "message": ["author", "content", "channel", "guild", "mentions", "id"],
                     "member": ["id", "name", "mention", "display_name", "roles"]}.items():
    data[extra] = sorted(set(data[extra]) | set(items))
data["response"] = names(discord.InteractionResponse)
data["followup"] = names(discord.Webhook)
data["tree"] = names(app_commands.CommandTree)
print(json.dumps(data))
