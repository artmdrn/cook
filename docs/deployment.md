# Cantor deployment notes

## Target architecture

- Oracle runs the Cantor Python pipeline on a systemd timer.
- Oracle also runs a self-hosted Suno gateway based on `gcui-art/suno-api`.
- Cloudflare manages DNS for `cantor.m-d-r-n.com` and points it to the static feed/audio host or Oracle origin.
- The public podcast feed URL is `https://cantor.m-d-r-n.com/feed.xml`.

## Suno gateway choice

Use [`gcui-art/suno-api`](https://github.com/gcui-art/suno-api) as the first self-hosted gateway candidate. Its README documents Docker/local deployment, the required `SUNO_COOKIE` and `TWOCAPTCHA_KEY` variables, `/api/custom_generate` for custom-mode songs, `/api/get` for polling clip status, and `/api/get_limit` for checking quota.

Start it on Oracle with:

```bash
cp .env.suno.example .env.suno
# fill SUNO_COOKIE and TWOCAPTCHA_KEY
docker compose -f docker-compose.oracle.yml up -d
curl http://127.0.0.1:3000/api/get_limit
```

## Cantor timer on Oracle

Install the Python package in `/opt/cantor`, copy `.env.example` to `.env`, and fill the Telegram, Anthropic, and Suno values.

```bash
cd /opt/cantor
python -m venv .venv
. .venv/bin/activate
pip install -e .
cp .env.example .env
```

Persist these directories between runs:

- `.cache/` for the Telegram session.
- `state/` for processed episode metadata.
- `public/` for generated audio and the RSS feed.

Install the timer:

```bash
sudo cp deploy/systemd/cantor.service /etc/systemd/system/cantor.service
sudo cp deploy/systemd/cantor.timer /etc/systemd/system/cantor.timer
sudo systemctl daemon-reload
sudo systemctl enable --now cantor.timer
```

## Cloudflare domain management

In Cloudflare DNS for `m-d-r-n.com`, create `cantor` as either:

1. A proxied `CNAME` to Cloudflare Pages/R2/static hosting, or
2. A proxied `A`/`AAAA` record to the Oracle instance if Oracle serves `public/` directly.

Set `PUBLIC_BASE_URL=https://cantor.m-d-r-n.com` before publishing the first feed so RSS enclosure URLs are stable.
