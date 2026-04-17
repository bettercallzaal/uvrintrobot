"""UVRintroBot entry point."""

import asyncio
import logging
import os
import signal
import traceback
from collections import OrderedDict
from datetime import datetime, timezone, timedelta

import discord
from aiohttp import web
from discord.ext import commands
from dotenv import load_dotenv

load_dotenv()

TOKEN = os.getenv("DISCORD_TOKEN")
if not TOKEN:
    raise RuntimeError("DISCORD_TOKEN environment variable is required")

DEBUG = os.getenv("DEBUG", "FALSE").upper() == "TRUE"
HEALTH_PORT = int(os.getenv("HEALTH_PORT", "8080"))

logging.basicConfig(
    level=logging.DEBUG if DEBUG else logging.INFO,
    format="[\033[95m%(asctime)s\033[0m] \033[94m%(levelname)s\033[0m: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("bot")

intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.guilds = True

bot = commands.Bot(command_prefix="!", intents=intents)

from config.config import BOT_CHANNEL_ID  # noqa: E402

_seen_interactions: "OrderedDict[int, bool]" = OrderedDict()


@bot.tree.interaction_check
async def global_interaction_dedup(interaction: discord.Interaction) -> bool:
    if interaction.id in _seen_interactions:
        logger.warning(f"[DEDUP] blocked duplicate interaction {interaction.id}")
        return False
    _seen_interactions[interaction.id] = True
    bot.last_interaction_time = datetime.now(timezone.utc)
    while len(_seen_interactions) > 200:
        _seen_interactions.popitem(last=False)
    return True


async def load_extensions():
    # base.py is a mixin module (no setup); load only true extensions.
    SKIP = {"base.py", "__init__.py"}
    for filename in os.listdir("./cogs"):
        if (
            filename.endswith(".py")
            and not filename.startswith("_")
            and filename not in SKIP
        ):
            await bot.load_extension(f"cogs.{filename[:-3]}")
            logger.info(f"Loaded: {filename[:-3]}")


_ready_fired = False


@bot.event
async def on_ready():
    global _ready_fired
    if _ready_fired:
        logger.info("on_ready fired again (reconnect) — skipping sync")
        return
    _ready_fired = True
    bot.start_time = datetime.now(timezone.utc)

    logger.info(f"=== UVRintroBot online ===")
    logger.info(f"Bot: {bot.user} (ID: {bot.user.id})")
    for g in bot.guilds:
        logger.info(f"  Guild: {g.name} (ID: {g.id})")

    invite_link = discord.utils.oauth_url(
        bot.user.id,
        permissions=discord.Permissions(
            send_messages=True,
            embed_links=True,
            read_messages=True,
            read_message_history=True,
        ),
        scopes=["bot", "applications.commands"],
    )
    logger.info(f"Invite: {invite_link}")

    logger.info(f"Commands in tree: {len(bot.tree.get_commands())}")
    for cmd in bot.tree.get_commands():
        logger.info(f"  /{cmd.name} — {cmd.description}")

    # Dev: if UVR_DEV_GUILD_ID set, sync directly to that guild (instant).
    # Prod: global sync (takes up to ~1h to propagate to clients).
    dev_guild_id = os.getenv("UVR_DEV_GUILD_ID")
    if dev_guild_id and dev_guild_id.isdigit():
        target = discord.Object(id=int(dev_guild_id))
        bot.tree.copy_global_to(guild=target)
        synced = await bot.tree.sync(guild=target)
        logger.info(
            f"[DEV] Synced {len(synced)} commands to guild {dev_guild_id} (instant)"
        )
    else:
        synced = await bot.tree.sync()
        logger.info(
            f"Synced {len(synced)} commands globally (may take up to 1h to appear)"
        )


# Error alerting
_recent_errors: dict[str, datetime] = {}
_ERROR_DEDUP_WINDOW = timedelta(minutes=5)


async def _report_error(error: BaseException, *, command_name="unknown", user="unknown"):
    logger.error(
        f"[ERROR] /{command_name} user={user} {type(error).__name__}: {error}"
    )
    logger.error(
        "".join(traceback.format_exception(type(error), error, error.__traceback__))
    )

    dedup_key = f"{type(error).__name__}: {str(error)[:200]}"
    now = datetime.now(timezone.utc)
    last = _recent_errors.get(dedup_key)
    if last and (now - last) < _ERROR_DEDUP_WINDOW:
        return
    _recent_errors[dedup_key] = now
    for k in [k for k, ts in _recent_errors.items() if (now - ts) >= _ERROR_DEDUP_WINDOW]:
        _recent_errors.pop(k, None)

    if not BOT_CHANNEL_ID:
        return
    channel = bot.get_channel(BOT_CHANNEL_ID)
    if channel is None:
        return

    embed = discord.Embed(title="Bot Error", color=discord.Color.red(), timestamp=now)
    embed.add_field(name="Command", value=f"`/{command_name}`", inline=True)
    embed.add_field(name="User", value=user, inline=True)
    embed.add_field(name="Error", value=f"`{type(error).__name__}`", inline=True)
    embed.add_field(name="Message", value=(str(error)[:1000] or "(none)"), inline=False)
    try:
        await channel.send(embed=embed)
    except Exception as e:
        logger.error(f"[ERROR] failed to send alert: {e}")


@bot.tree.error
async def on_app_command_error(
    interaction: discord.Interaction,
    error: discord.app_commands.AppCommandError,
):
    original = getattr(error, "original", error)
    cmd_name = interaction.command.name if interaction.command else "unknown"
    try:
        msg = "Something went wrong."
        if interaction.response.is_done():
            await interaction.followup.send(msg, ephemeral=True)
        else:
            await interaction.response.send_message(msg, ephemeral=True)
    except Exception:
        pass
    await _report_error(original, command_name=cmd_name, user=str(interaction.user))


async def health_handler(request):
    now = datetime.now(timezone.utc)
    uptime = (
        (now - bot.start_time).total_seconds()
        if hasattr(bot, "start_time")
        else 0
    )
    last = (
        bot.last_interaction_time.isoformat()
        if hasattr(bot, "last_interaction_time")
        else None
    )
    return web.json_response(
        {
            "status": "ok",
            "bot_connected": bot.is_ready(),
            "guild_count": len(bot.guilds),
            "uptime_seconds": round(uptime, 2),
            "last_interaction": last,
        }
    )


async def main():
    app = web.Application()
    app.router.add_get("/health", health_handler)
    runner = web.AppRunner(app)
    await runner.setup()
    try:
        site = web.TCPSite(runner, "0.0.0.0", HEALTH_PORT)
        await site.start()
        logger.info(f"Health server on :{HEALTH_PORT}")
    except OSError as e:
        logger.warning(f"Health server could not start: {e}")

    def _request_shutdown():
        logger.info("Shutting down...")
        asyncio.ensure_future(bot.close())

    try:
        loop = asyncio.get_event_loop()
        for sig in (signal.SIGTERM, signal.SIGINT):
            loop.add_signal_handler(sig, _request_shutdown)
    except NotImplementedError:
        pass

    try:
        async with bot:
            await load_extensions()
            await bot.start(TOKEN)
    finally:
        await runner.cleanup()


if __name__ == "__main__":
    asyncio.run(main())
