"""AI chat through any OpenAI-compatible API.

Add a secret named AI_API_KEY. Change base_url/model in the module settings.
The bot answers when mentioned, or via /ask.
"""
import collections
import os

import aiohttp
import discord
from discord import app_commands
from discord.ext import commands

import botkit


class AIChat(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.history = collections.defaultdict(lambda: collections.deque(maxlen=10))

    async def reply(self, channel_id: int, text: str) -> str:
        cfg = botkit.settings("ai_chat")
        key = os.environ.get("AI_API_KEY")
        if not key:
            return "The AI_API_KEY secret is not set."
        history = self.history[channel_id]
        history.append({"role": "user", "content": text})
        body = {"model": cfg.get("model", "gpt-4o-mini"),
                "messages": [{"role": "system", "content": cfg.get("system_prompt", "Be helpful and brief.")}, *history]}
        url = cfg.get("base_url", "https://api.openai.com/v1").rstrip("/") + "/chat/completions"
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=60)) as session:
                async with session.post(url, json=body, headers={"Authorization": f"Bearer {key}"}) as response:
                    if response.status != 200:
                        return f"AI service error {response.status}. Check the key, model and base URL."
                    answer = (await response.json())["choices"][0]["message"]["content"]
        except (aiohttp.ClientError, TimeoutError, KeyError, IndexError, ValueError) as error:
            return f"AI request failed: {type(error).__name__}"
        history.append({"role": "assistant", "content": answer})
        return answer[:2000]

    @app_commands.command(description="Ask the AI")
    async def ask(self, interaction: discord.Interaction, question: str):
        await interaction.response.defer()
        await interaction.followup.send(await self.reply(interaction.channel_id, question),
                                        allowed_mentions=discord.AllowedMentions.none())

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot or self.bot.user not in message.mentions:
            return
        async with message.channel.typing():
            answer = await self.reply(message.channel.id, message.clean_content)
        await message.reply(answer, allowed_mentions=discord.AllowedMentions.none())


async def setup(bot):
    await bot.add_cog(AIChat(bot))
