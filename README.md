# UVRintroBot

Discord bot for the Underground Violet Rave. Look up any Raver's intro from the `#intros` channel with `/intro @raver`. Forked from the ZAO Fractal intro cog; rebranded violet (`#7A3FBF`).

## Commands

- `/intro <raver>` — fetch a Raver's first `#intros` post. Cached locally in `data/uvr_intros.json` after first lookup.
- `/admin_refresh_intros` — (admin only) wipe + rebuild the cache from channel history.
- `/about` — uptime + version.

## Setup

1. **Clone + install**
   ```bash
   cd UVRintroBot
   python3 -m venv .venv && source .venv/bin/activate
   pip install -r requirements.txt
   ```

2. **Discord bot app** — https://discord.com/developers/applications
   - Create app → Bot → reset token → copy.
   - Privileged intents: enable **Message Content Intent** + **Server Members Intent**.
   - OAuth2 → URL Generator → scopes `bot` + `applications.commands`, perms: Send Messages, Embed Links, Read Message History.
   - Invite bot to UVR server.

3. **IDs** — in Discord, enable Developer Mode → right-click channel/role → Copy ID.
   - `#intros` channel → `UVR_INTROS_CHANNEL_ID`
   - (optional) admin role → `UVR_ADMIN_ROLE_ID`
   - (optional) bot error log channel → `UVR_BOT_CHANNEL_ID`

4. **Env**
   ```bash
   cp .env.example .env
   # fill in DISCORD_TOKEN and UVR_INTROS_CHANNEL_ID
   ```

5. **Run**
   ```bash
   python bot.py
   ```

   Health check: `curl http://localhost:8080/health`.

## Deploy (any host)

Set these env vars on your host:

| Var | Required | Notes |
|-----|----------|-------|
| `DISCORD_TOKEN` | yes | Bot token from Discord Developer Portal |
| `UVR_INTROS_CHANNEL_ID` | yes | Snowflake of `#intros` channel |
| `UVR_DEV_GUILD_ID` | optional | Set to UVR guild ID for instant slash sync. Leave blank for global sync (~1h). |
| `UVR_ADMIN_ROLE_ID` | optional | Role allowed to run `/admin_refresh_intros` |
| `UVR_BOT_CHANNEL_ID` | optional | Channel for error alerts |
| `UVR_COMMUNITY_URL_BASE` | optional | Defaults to `https://raverrealm.xyz/raver` |
| `HEALTH_PORT` | optional | Defaults to `8080` (most hosts inject `PORT` instead — pass it through) |
| `DEBUG` | optional | `TRUE` for verbose logs |

**Start command:** `python bot.py`
**Procfile:** `worker: python bot.py` (also `web:` for hosts that require it).
**Persistent storage:** the bot writes intro cache to `data/uvr_intros.json`. If your host is ephemeral (Railway/Fly/Render free tier), the cache rebuilds lazily on each restart — no big deal.

Tested hosts: Railway (1-click from GitHub), Fly.io (`fly launch`), Render (web service, `python bot.py`).

## Brand

- Embed color: `#7A3FBF` (violet)
- Footer: `Underground Violet Rave • raverrealm.xyz`
- Community URL: `https://raverrealm.xyz/raver/<slug>` (override with `UVR_COMMUNITY_URL_BASE` — set to empty string to hide the field)
