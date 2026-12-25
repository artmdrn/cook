# Cantor

<img src="src/recipe_songcast/cover.jpg" alt="A pot whose steam is a musical stave" width="220" align="right">

A podcast of sung recipes. Cantor reads the Telegram channel
[`@ne_meshaite_ya_em`](https://t.me/ne_meshaite_ya_em), has Claude turn each recipe into Russian lyrics,
and publishes the finished songs as a podcast feed.

```
Telegram post → is it a recipe? → lyrics and style (Claude) → song (Suno) → feed.xml
```

Suno has no public API, so by default you make the song yourself: Cantor leaves the lyrics in `inbox/`,
you drop the MP3 next to them. [Other ways](docs/deployment.md).

## Try it

Python 3.11 or newer.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e .
cp .env.example .env
```

Fill in `.env`:

| Setting | Where to get it |
| --- | --- |
| `TELEGRAM_API_ID`, `TELEGRAM_API_HASH` | <https://my.telegram.org> → API development tools |
| `ANTHROPIC_API_KEY` | <https://platform.claude.com> → API keys (paid, one short request per recipe) |

```bash
recipe-songcast login       # phone number and code, once
recipe-songcast run-once    # writes inbox/<number>.md for new recipes
```

Make a song from one of those files, save it as `inbox/<number>.mp3`, and run `run-once` again: the
episode is in `public/feed.xml`.

[Put it on a server](docs/deploy-now.md) to have it run every hour at `cantor.m-d-r-n.com`.

## Commands

| | |
| --- | --- |
| `run-once` | pick up new recipes, publish finished songs |
| `skip <number>` | never make this episode |
| `retry` | try again what failed three times or was skipped |
| `write-feed` | write `feed.xml` again, for example after changing the description |

Every paid step is saved at once, so an interrupted run continues where it stopped and never pays twice
for the same lyrics.

To change the cover, replace `public/cover.jpg` (square, 1400 to 3000 pixels).

## Before you go public

- Ask the channel's author, unless that is you: the episodes are built on their texts.
- Check in [Suno's terms](https://suno.com/terms) that your plan lets you publish the songs.

## Development

```bash
pip install -e '.[dev]'
pytest && ruff check .
```
