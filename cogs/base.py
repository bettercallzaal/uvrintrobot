"""Shared cog base class for UVRintroBot.

Plain mixin (not a commands.Cog) so app_commands on subclasses register once.
No ``setup()`` here — this module is imported, not loaded as an extension.
"""

import logging

import discord
from discord.ext import commands

from config.config import ADMIN_ROLE_ID


class BaseCog(commands.Cog):
    """Mixin Cog with shared helpers. No slash commands here."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.logger = logging.getLogger("bot")

    def is_admin(self, member: discord.Member) -> bool:
        if not ADMIN_ROLE_ID:
            return False
        return any(role.id == ADMIN_ROLE_ID for role in member.roles)
