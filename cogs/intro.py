"""Intro cog — /intro @user + /admin_refresh_intros + /about for the UVR Discord."""

import json
import re
import threading
from pathlib import Path

import discord
from discord import app_commands

from cogs.base import BaseCog
from config.config import (
    EMBED_COLOR,
    FOOTER_TEXT,
    INTROS_CHANNEL_ID,
    VERSION,
)


def slugify(name: str) -> str:
    slug = name.lower().strip()
    slug = re.sub(r"[^\w\s-]", "", slug)
    slug = re.sub(r"[\s_]+", "-", slug)
    slug = re.sub(r"-+", "-", slug)
    return slug.strip("-")


# Words that signal a message is a WELCOME reply to someone else's intro,
# not the author's own intro.
_WELCOME_WORDS = {
    "welcome", "welc", "congrats", "congratulations", "gng",
    "big w", "big ws", "lfg", "fire bro", "ayy", "ayyy",
    "shoutout", "s/o", "wassup bro", "wassup gang",
}
_WELCOME_PREFIXES = (
    "welcome", "welc ", "congrats", "big w", "big ws", "lfg",
    "fire bro", "yoo ", "yo ", "ayy", "shoutout", "s/o",
)

# First-person pronouns — strong signal the message is about the author.
_FIRST_PERSON_RE = re.compile(
    r"\b(i|i'm|im|my|me|mine|i've|ive|i'll|ill|i'd|id)\b",
    re.IGNORECASE,
)

# Intro-style opener phrases — bonus if present.
_INTRO_OPENERS = (
    "my name", "im from", "i'm from", "i go by", "hey everyone",
    "hey all", "hi everyone", "hi all", "gm ", "hey gang",
    "whats good", "what's good", "yo im", "yo i'm",
    "i am", "i'm a", "im a", "i make", "i produce", "i dj",
)


def _score_intro(msg: discord.Message) -> float:
    """Rank a message as a likely self-intro vs. a welcome/reply.

    Higher = more likely to be the author's own intro. Returns a negative
    score for replies or welcome posts so they lose to real intros.
    """
    content = msg.content.strip()
    if not content:
        return -1e9

    # Hard penalty for replies — intros are standalone posts.
    if msg.reference is not None:
        return -1e6

    lower = content.lower()

    # Hard penalty if the message opens with a welcome/greeting to someone else.
    if lower.startswith(_WELCOME_PREFIXES):
        return -1e5

    # @-mentions usually mean the message is FOR someone else (welcome reply).
    mention_penalty = (len(msg.mentions) + len(msg.role_mentions)) * 20

    welcome_hits = sum(lower.count(w) for w in _WELCOME_WORDS)
    first_person = len(_FIRST_PERSON_RE.findall(lower))
    opener_bonus = 25 if any(o in lower for o in _INTRO_OPENERS) else 0
    length_score = len(content) / 40  # mild reward for longer posts

    return (
        first_person * 3
        + opener_bonus
        + length_score
        - welcome_hits * 10
        - mention_penalty
    )


class IntroCache:
    """JSON-file-backed cache of UVR Raver intros.

    File: ``data/uvr_intros.json`` — map discord_id (str) -> entry dict.
    """

    def __init__(self, path: str | Path = "data/uvr_intros.json"):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._store: dict[str, dict] = self._load()

    def _load(self) -> dict[str, dict]:
        if not self.path.exists():
            return {}
        try:
            with self.path.open("r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            return {}

    def _flush(self):
        tmp = self.path.with_suffix(".tmp")
        with tmp.open("w", encoding="utf-8") as f:
            json.dump(self._store, f, ensure_ascii=False, indent=2)
        tmp.replace(self.path)

    def get(self, discord_id: int) -> dict | None:
        return self._store.get(str(discord_id))

    def set(self, discord_id: int, text: str, message_id: int, timestamp: str):
        with self._lock:
            self._store[str(discord_id)] = {
                "text": text,
                "message_id": int(message_id),
                "timestamp": timestamp,
            }
            self._flush()

    def clear(self):
        with self._lock:
            self._store = {}
            self._flush()

    @property
    def size(self) -> int:
        return len(self._store)


class IntroCog(BaseCog):
    """/intro <raver> and /admin_refresh_intros for UVR."""

    def __init__(self, bot):
        super().__init__(bot)
        self.intro_cache = IntroCache()

    @app_commands.command(
        name="about",
        description="About the Underground Violet Rave community",
    )
    async def about(self, interaction: discord.Interaction):
        embed = discord.Embed(
            title="Underground Violet Rave",
            description=(
                "Web3-native rave collective founded by **Jadyn Violet** "
                "in 2021. First-gen Indian American alt hip-hop artist "
                "from Manassas, VA. Dropped Rutgers business school "
                "to make music in his bedroom. Blends pop, rap, and "
                "electronic \u2014 emotion over conformity."
            ),
            color=EMBED_COLOR,
            url="https://raverrealm.xyz/",
        )

        embed.add_field(
            name="Live Shows",
            value=(
                "Raves across Brooklyn, NYC, LA, Miami, Denver, "
                "Cincinnati. Town Hall Collaborative (Denver), "
                "Purple Bodega (Miami), and more. TwitchCon UVR "
                "meetup on the calendar."
            ),
            inline=False,
        )
        embed.add_field(
            name="Daily Twitch Stream",
            value=(
                "[twitch.tv/jadynviolet](https://twitch.tv/jadynviolet) "
                "\u2014 streams every single day since January 2025. "
                "~65 hrs/week, top 0.69% of Twitch globally. Music "
                "production, community, raw from the bedroom studio."
            ),
            inline=False,
        )
        embed.add_field(
            name="Raver Realm",
            value=(
                "1,800 hand-drawn Ravers. Each Raver embodies one "
                "song; each Realm encapsulates a genre. 9 tracks "
                "roll up to the debut album *Violet*: Comeback Kid, "
                "Rockstar Shit, Dancing Damsel, Toxic Queen, Only "
                "Fans, Disha, Lone Wolf, Champagne Poet, Miss "
                "Influence. Production by OADEVOUR, brace, Jadyn."
            ),
            inline=False,
        )
        embed.add_field(
            name="Violet Token",
            value=(
                "Genesis music NFT (April 2022, 0.04 ETH). The mint "
                "that funded Jadyn going full-time. Top-tier holders "
                "get free Raver Realm, lifetime show access, and "
                "exclusive UVR perks."
            ),
            inline=False,
        )
        embed.add_field(
            name="Daily UVR Spaces",
            value=(
                "10+ months of daily Twitter/X Spaces. Music NFTs, "
                "onboarding, community \u2014 value-first, every day."
            ),
            inline=False,
        )
        embed.add_field(
            name="Links",
            value=(
                "[X](https://x.com/jadynviolet) \u2022 "
                "[Instagram](https://instagram.com/jadynviolet) \u2022 "
                "[Twitch](https://twitch.tv/jadynviolet) \u2022 "
                "[TikTok](https://tiktok.com/@jadynviolet) \u2022 "
                "[SoundCloud](https://soundcloud.com/jadynviolet) \u2022 "
                "[Spotify](https://open.spotify.com/artist/3EzhvtRgIkIPK0VYNv1ooV) \u2022 "
                "[Raver Realm](https://raverrealm.xyz/) \u2022 "
                "[Linktree](https://linktr.ee/jadynviolet)"
            ),
            inline=False,
        )

        embed.set_footer(
            text=f"UVR Intro Bot v{VERSION} \u2022 raverrealm.xyz"
        )
        await interaction.response.send_message(embed=embed)

    @app_commands.command(
        name="intro",
        description="Look up a Raver's intro from the #intros channel",
    )
    @app_commands.describe(user="The Raver to look up")
    async def intro(self, interaction: discord.Interaction, user: discord.Member):
        await interaction.response.defer()

        if not INTROS_CHANNEL_ID:
            await interaction.followup.send(
                "UVR_INTROS_CHANNEL_ID is not configured. Ping an admin.",
                ephemeral=True,
            )
            return

        intro_data = self.intro_cache.get(user.id)

        if not intro_data:
            channel = self.bot.get_channel(INTROS_CHANNEL_ID)
            if not channel:
                await interaction.followup.send(
                    "Could not find the #intros channel.", ephemeral=True
                )
                return

            # Scan ALL of user's messages in #intros, score each, pick the
            # highest-scoring one. Mods leave lots of welcome replies, so
            # simple "first" or "longest" is wrong — we score for self-intro
            # signals (first-person pronouns, opener phrases) and penalize
            # reply/welcome signals (mentions, "welcome"/"congrats" opens).
            best = None  # (score, message)
            async for message in channel.history(limit=None, oldest_first=True):
                if message.author.id != user.id:
                    continue
                score = _score_intro(message)
                if best is None or score > best[0]:
                    best = (score, message)

            if best is None or best[0] <= 0:
                await interaction.followup.send(
                    f"No intro found for **{user.display_name}** in "
                    f"<#{INTROS_CHANNEL_ID}>.",
                    ephemeral=True,
                )
                return

            msg = best[1]
            self.intro_cache.set(
                user.id,
                msg.content,
                msg.id,
                msg.created_at.isoformat(),
            )
            intro_data = self.intro_cache.get(user.id)

        intro_text = intro_data["text"]
        if len(intro_text) > 1024:
            intro_text = intro_text[:1021] + "..."

        # Build a jump link back to the original intro message so the
        # embed title is clickable and lands on the real post in #intros.
        jump_url = None
        if intro_data.get("message_id"):
            jump_url = (
                f"https://discord.com/channels/{interaction.guild_id}/"
                f"{INTROS_CHANNEL_ID}/{intro_data['message_id']}"
            )

        embed = discord.Embed(
            title=f"Raver Intro: {user.display_name}",
            url=jump_url,
            color=EMBED_COLOR,
        )
        embed.set_thumbnail(url=user.display_avatar.url)
        embed.add_field(name="Intro", value=intro_text, inline=False)
        embed.set_footer(text=FOOTER_TEXT)
        await interaction.followup.send(embed=embed)

    @app_commands.command(
        name="admin_refresh_intros",
        description="[ADMIN] Rebuild the intro cache from #intros history",
    )
    async def admin_refresh_intros(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)

        if not self.is_admin(interaction.user):
            await interaction.followup.send(
                "You need the UVR admin role to use this command.",
                ephemeral=True,
            )
            return

        if not INTROS_CHANNEL_ID:
            await interaction.followup.send(
                "UVR_INTROS_CHANNEL_ID is not configured.", ephemeral=True
            )
            return

        channel = self.bot.get_channel(INTROS_CHANNEL_ID)
        if not channel:
            await interaction.followup.send(
                "Could not find the #intros channel.", ephemeral=True
            )
            return

        self.intro_cache.clear()
        # Per-user best-scoring message: discord_id -> (score, message)
        best_by_user: dict[int, tuple[float, discord.Message]] = {}

        async for message in channel.history(limit=None, oldest_first=True):
            if message.author.bot:
                continue
            score = _score_intro(message)
            if score <= 0:
                continue
            current = best_by_user.get(message.author.id)
            if current is None or score > current[0]:
                best_by_user[message.author.id] = (score, message)

        for uid, (_, msg) in best_by_user.items():
            self.intro_cache.set(
                uid,
                msg.content,
                msg.id,
                msg.created_at.isoformat(),
            )

        await interaction.followup.send(
            f"Intro cache rebuilt. **{len(best_by_user)}** Ravers cached.",
            ephemeral=True,
        )


async def setup(bot):
    await bot.add_cog(IntroCog(bot))
