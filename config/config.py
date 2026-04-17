"""Central config for UVRintroBot."""

import os


VERSION = "0.1.0"

# Brand
EMBED_COLOR = 0x7A3FBF  # UVR violet
FOOTER_TEXT = "Underground Violet Rave \u2022 raverrealm.xyz"
COMMUNITY_URL_BASE = os.getenv("UVR_COMMUNITY_URL_BASE", "https://raverrealm.xyz/raver")

# Discord snowflakes (env-driven so no secrets in code)
def _int_env(name: str, default: int = 0) -> int:
    val = os.getenv(name)
    return int(val) if val and val.isdigit() else default


INTROS_CHANNEL_ID = _int_env("UVR_INTROS_CHANNEL_ID")
BOT_CHANNEL_ID = _int_env("UVR_BOT_CHANNEL_ID")  # where error alerts go
ADMIN_ROLE_ID = _int_env("UVR_ADMIN_ROLE_ID")
