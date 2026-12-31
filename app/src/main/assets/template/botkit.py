"""Shared helpers for this bot. Edit freely; it is part of your project."""
import json
import os
import pathlib
import sqlite3

import discord

ROOT = pathlib.Path(__file__).resolve().parent


def config():
    try:
        return json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}


def settings(module):
    return config().get("modules", {}).get(module, {})


def module_names():
    return [f"modules.{p.stem}" for p in sorted((ROOT / "modules").glob("*.py")) if p.stem != "__init__"]


def intents():
    wanted = config().get("intents", {})
    result = discord.Intents.default()
    result.members = wanted.get("members", True)
    result.message_content = wanted.get("message_content", True)
    return result


class Store:
    """A persistent key/value store (SQLite) shared by all modules."""

    def __init__(self, path=ROOT / "data.db"):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.execute("CREATE TABLE IF NOT EXISTS kv (k TEXT PRIMARY KEY, v TEXT)")

    def get(self, key, default=None):
        row = self.db.execute("SELECT v FROM kv WHERE k=?", (key,)).fetchone()
        return json.loads(row[0]) if row else default

    def set(self, key, value):
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO kv VALUES (?,?)", (key, json.dumps(value)))

    def delete(self, key):
        with self.db:
            self.db.execute("DELETE FROM kv WHERE k=?", (key,))

    def add(self, key, amount):
        value = self.get(key, 0) + amount
        self.set(key, value)
        return value

    def items(self, prefix):
        rows = self.db.execute("SELECT k,v FROM kv WHERE substr(k,1,?)=?", (len(prefix), prefix))
        return [(k, json.loads(v)) for k, v in rows.fetchall()]


store = Store()


def fill(template, member):
    """Replaces {user}, {name}, {server} and {count} in a message."""
    values = {"{user}": member.mention, "{name}": member.display_name,
              "{server}": member.guild.name, "{count}": str(member.guild.member_count)}
    for key, value in values.items():
        template = template.replace(key, value)
    return template


def find_channel(guild, name_or_id):
    """Looks a text channel up by ID or name."""
    text = str(name_or_id).strip().lstrip("#")
    if not text:
        return None
    if text.isdigit():
        return guild.get_channel(int(text))
    return discord.utils.get(guild.text_channels, name=text)


def presence():
    data = config().get("presence", {})
    status = getattr(discord.Status, data.get("status", "online"), discord.Status.online)
    text = data.get("text", "").strip()
    if not text:
        return status, None
    kind = data.get("type", "playing")
    if kind == "custom":
        activity = discord.CustomActivity(name=text)
    elif kind == "streaming":
        activity = discord.Streaming(name=text, url=data.get("url") or "https://twitch.tv/discord")
    else:
        activity = discord.Activity(type=getattr(discord.ActivityType, kind), name=text,
                                    state=data.get("state") or None)
    return status, activity


async def apply_presence(bot):
    status, activity = presence()
    await bot.change_presence(status=status, activity=activity)


async def sync_commands(bot):
    """Registers slash commands. Set GUILD_ID for instant updates in one server."""
    guild_id = os.environ.get("GUILD_ID", "").strip()
    if guild_id.isdigit():
        guild = discord.Object(id=int(guild_id))
        bot.tree.copy_global_to(guild=guild)
        synced = await bot.tree.sync(guild=guild)
    else:
        synced = await bot.tree.sync()
    print(f"Synced {len(synced)} slash command(s)")
