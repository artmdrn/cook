# How Cantor gets its songs

To install it, see [deploy-now.md](deploy-now.md).

## By hand: `SUNO_PROVIDER=manual`, the default

For every new recipe Cantor writes `inbox/<number>.md` with the title, style and lyrics. You create the
song in Suno, download the MP3 and put it next to that file as `inbox/<number>.mp3`. The next run
publishes it.

```bash
ssh ubuntu@YOUR_SERVER_IP 'cat /opt/cantor/inbox/*.md'
scp song.mp3 ubuntu@YOUR_SERVER_IP:/opt/cantor/inbox/1234.mp3
```

## With an unofficial gateway: `SUNO_PROVIDER=gcui-art/suno-api`

[`gcui-art/suno-api`](https://github.com/gcui-art/suno-api) orders songs without you. Know what it is:

- It signs in with your browser cookie and pays 2Captcha to solve Suno's captchas. Read
  [Suno's terms](https://suno.com/terms) first: this may cost you the account.
- Its own README calls it unofficial, "for learning and research purposes only".
- It breaks when Suno changes its site.

```bash
cp .env.suno.example .env.suno && chmod 600 .env.suno   # fill it in
docker compose -f docker-compose.oracle.yml up -d
curl http://127.0.0.1:3000/api/get_limit                # shows the remaining credits
```

Then set `SUNO_PROVIDER=gcui-art/suno-api` and `SUNO_API_BASE_URL=http://127.0.0.1:3000` in `.env`.

Cantor's side is tested against an imitation of this gateway, not against the real one.

## With your own adapter: `SUNO_PROVIDER=generic`

Cantor sends `POST {SUNO_API_BASE_URL}/songs` with `Authorization: Bearer {SUNO_API_KEY}` and
`{"title", "lyrics", "style", "tags"}`, waits up to 10 minutes, and expects
`{"audio_url": "https://…/song.mp3", "duration_seconds": 183}`. Use this for any music service with an
official API.
