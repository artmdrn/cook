# Cantor

Pipeline for turning Russian recipe-like posts from [`@ne_meshaite_ya_em`](https://t.me/ne_meshaite_ya_em) into AI-generated songs and publishing them as a podcast feed at `https://cantor.m-d-r-n.com/feed.xml`.

## What it does

1. Fetches recent Telegram posts from the configured recipe channel.
2. Keeps posts that look like recipes and skips channel chatter.
3. Sends each new recipe-like post to Claude to create Russian:
   - a song title,
   - recipe summary,
   - original lyrics,
   - a Suno style prompt that matches the recipe,
   - podcast episode copy and tags.
4. Sends the lyrics and style prompt to a self-hosted Suno gateway based on `gcui-art/suno-api`.
5. Stores generated audio in `public/` and writes an RSS podcast feed at `public/feed.xml`.
6. Persists processed Telegram IDs in `state/episodes.json` to avoid duplicate episodes.

## Configuration

Copy `.env.example` to `.env` and fill in secrets.

Required for Telegram:

- `TELEGRAM_API_ID`
- `TELEGRAM_API_HASH`

Required for Claude:

- `ANTHROPIC_API_KEY`

Required for song generation:

- `SUNO_API_BASE_URL`
- `SUNO_API_KEY`

Deployment/public feed:

- `PUBLIC_BASE_URL=https://cantor.m-d-r-n.com`.
- `PROJECT_NAME=Cantor`.

## Local run

```bash
python -m venv .venv
. .venv/bin/activate
pip install -e .
cp .env.example .env
recipe-songcast run-once
```

Telegram may ask for an interactive login on the first run. Run it once locally or on Oracle to create the session file, then persist `.cache/telegram.session` as a deployment secret or mounted file.

## Publishing with Cloudflare

The generated site is static: audio files plus `feed.xml` in `public/`. Good deployment options are:

- Cloudflare Pages from this repository's `public/` build output.
- An Oracle cron job that runs `recipe-songcast run-once`, then uploads `public/` to R2 or a Pages deployment hook.

## Open questions before production

- Podcast artwork.
- Exact Cloudflare serving target for `cantor.m-d-r-n.com` (Pages, R2, or Oracle origin).
- Suno account cookie and 2Captcha/ruCaptcha key for the self-hosted gateway.
