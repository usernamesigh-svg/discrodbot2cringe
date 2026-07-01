import os
import re
import io
import logging
import asyncio

import aiohttp
import discord
from discord import Webhook, File
from dotenv import load_dotenv

from config import WEBHOOK_NAME as DEFAULT_WEBHOOK_NAME, EMBED_COLOR


logging.basicConfig(level=logging.INFO)

load_dotenv()

TOKEN = os.getenv("DISCORD_TOKEN")
WEBHOOK_URL = os.getenv("WEBHOOK_URL")
WEBHOOK_NAME = os.getenv("WEBHOOK_NAME", DEFAULT_WEBHOOK_NAME)
AVATAR_URL = os.getenv("AVATAR_URL")
BLOCKED = os.getenv("BLOCKED_WORDS", "")
CLEAN_REPOST = os.getenv("CLEAN_REPOST", "clean").lower()  # "clean" or "original"

blocked_words = [w.strip() for w in BLOCKED.split(",") if w.strip()]


def _build_pattern(words):
    if not words:
        return None
    return re.compile(r"\b(" + "|".join(re.escape(w) for w in words) + r")\b", flags=re.I)


def clean_text(text: str) -> str:
    if not blocked_words:
        return text
    if CLEAN_REPOST == "original":
        return text
    pattern = _build_pattern(blocked_words)
    if not pattern:
        return text
    return pattern.sub(lambda m: "*" * len(m.group(0)), text)


intents = discord.Intents.default()
intents.message_content = True
client = discord.Client(intents=intents)


@client.event
async def on_ready():
    logging.info("Logged in as %s (id=%s)", client.user, client.user.id)
    logging.info("Bot ready — watching for blocked words: %s", ", ".join(blocked_words) or "(none)")


@client.event
async def on_message(message: discord.Message):
    # ignore bot messages
    if message.author.bot:
        return

    content = message.content or ""
    pattern = _build_pattern(blocked_words)
    if not pattern or not pattern.search(content):
        return

    cleaned = clean_text(content)

    # Try to delete the original message if we have permission
    deleted = False
    try:
        if message.guild:
            perms = message.channel.permissions_for(message.guild.me)
            if perms.manage_messages:
                try:
                    await message.delete()
                    deleted = True
                except discord.Forbidden:
                    logging.warning("Missing permission to delete message in %s", message.channel)
                except Exception:
                    logging.exception("Failed to delete message")
    except Exception:
        logging.exception("Error checking permissions")

    # Prepare attachment files (if any)
    files = []
    if message.attachments:
        async with aiohttp.ClientSession() as session:
            for att in message.attachments:
                try:
                    async with session.get(att.url) as resp:
                        data = await resp.read()
                        bio = io.BytesIO(data)
                        bio.seek(0)
                        files.append(File(bio, filename=att.filename))
                except Exception:
                    logging.exception("Failed to fetch attachment %s", att.url)

    # Send via webhook with custom name/avatar so it appears as an app
    if not WEBHOOK_URL:
        logging.error("WEBHOOK_URL not configured; cannot repost message")
        return

    try:
        async with aiohttp.ClientSession() as session:
            webhook = Webhook.from_url(WEBHOOK_URL, session=session)
            await webhook.send(
                content=cleaned or "[no text]",
                username=WEBHOOK_NAME,
                avatar_url=AVATAR_URL,
                files=files if files else None,
            )
    except Exception:
        logging.exception("Failed to send webhook repost")


if __name__ == "__main__":
    if not TOKEN or not WEBHOOK_URL:
        print("Missing DISCORD_TOKEN or WEBHOOK_URL in environment — see .env.example")
    else:
        client.run(TOKEN)
import discord
from discord.ext import commands
from dotenv import load_dotenv

import json
import os
import re

from config import *

load_dotenv()

TOKEN = os.getenv("TOKEN")

intents = discord.Intents.default()
intents.message_content = True

bot = commands.Bot(
    command_prefix="!",
    intents=intents
)
def load_words():
    with open("words.json", "r") as file:
        return json.load(file)


blocked_words = load_words()
def save_words():
    with open("words.json", "w") as file:
        json.dump(blocked_words, file, indent=4)
def contains_blocked_word(message):

    message = message.lower()

    for word in blocked_words:
        if re.search(rf"\b{re.escape(word.lower())}\b", message):
            return True

    return False
async def get_webhook(channel):

    webhooks = await channel.webhooks()

    for hook in webhooks:
        if hook.name == WEBHOOK_NAME:
            return hook

    return await channel.create_webhook(
        name=WEBHOOK_NAME
    )
@bot.event
async def on_ready():
    print(f"Logged in as {bot.user}")
    bot.run(TOKEN)