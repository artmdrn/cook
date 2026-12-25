import argparse
import asyncio
import json
import logging
import sys
from pathlib import Path

import anthropic
import requests

from .config import ConfigError, Settings
from .filters import is_recipe_like
from .lyrics import compose_song_brief
from .models import Draft, Episode, RecipePost
from .podcast import write_feed
from .suno import create_song
from .telegram_source import fetch_recent_posts, log_in

log = logging.getLogger("cantor")

MAX_FAILURES = 3  # per post, then it is left alone

# Not the post's fault, and nothing was spent: these do not count towards MAX_FAILURES.
OUTAGES = (
    ConfigError,
    requests.ConnectionError,
    anthropic.APIConnectionError,
    anthropic.AuthenticationError,
    anthropic.PermissionDeniedError,
    anthropic.NotFoundError,  # the model was retired: set ANTHROPIC_MODEL
    anthropic.RateLimitError,
    anthropic.InternalServerError,
)


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(".part")
    partial.write_text(text, encoding="utf-8")
    partial.replace(path)


def _load_episodes(settings: Settings) -> list[Episode]:
    path = settings.state_dir / "episodes.json"
    if not path.exists():
        return []
    return [Episode.model_validate(item) for item in json.loads(path.read_text(encoding="utf-8"))]


def _save_episodes(settings: Settings, episodes: list[Episode]) -> None:
    data = [e.model_dump(mode="json") for e in episodes]
    _write(settings.state_dir / "episodes.json", json.dumps(data, indent=2, ensure_ascii=False))


def _draft_path(settings: Settings, telegram_id: int) -> Path:
    return settings.state_dir / "drafts" / f"{telegram_id}.json"


def _save_draft(settings: Settings, draft: Draft) -> None:
    _write(_draft_path(settings, draft.post.telegram_id), draft.model_dump_json(indent=2))


def _load_drafts(settings: Settings) -> dict[int, Draft]:
    drafts = [
        Draft.model_validate_json(path.read_text(encoding="utf-8"))
        for path in _draft_path(settings, 0).parent.glob("*.json")
    ]
    drafts.sort(key=lambda draft: draft.post.telegram_id)
    return {draft.post.telegram_id: draft for draft in drafts}


def _guid(settings: Settings, post: RecipePost) -> str:
    return f"telegram:{settings.telegram_channel}:{post.telegram_id}"


def _is_open(draft: Draft) -> bool:
    return draft.failures < MAX_FAILURES and (draft.brief is None or draft.brief.is_recipe)


def _pick_up_new_posts(settings: Settings, drafts: dict[int, Draft], published: set[str]) -> None:
    started = 0
    for post in asyncio.run(fetch_recent_posts(settings)):
        if started >= settings.max_posts_per_run:
            break
        if post.telegram_id in drafts or _guid(settings, post) in published:
            continue
        if settings.process_only_recipe_like and not is_recipe_like(post):
            continue
        drafts[post.telegram_id] = Draft(post=post)
        _save_draft(settings, drafts[post.telegram_id])
        started += 1


def _publish(settings: Settings, draft: Draft) -> Episode | None:
    """Take one draft as far as it will go today. None: not a recipe, or waiting for the song."""
    if draft.brief is None:
        draft.brief = compose_song_brief(draft.post, settings)
        _save_draft(settings, draft)
    if not draft.brief.is_recipe:
        log.info("%s is not a recipe", draft.post.url)
        return None

    song = create_song(draft, settings, save=lambda: _save_draft(settings, draft))
    if song is None:
        log.info("%s waits for a song: see %s", draft.post.url, settings.inbox_dir)
        return None

    audio, duration = song
    return Episode(
        guid=_guid(settings, draft.post),
        title=draft.brief.title,
        description=f"{draft.brief.episode_description}\n\nРецепт: {draft.post.url}",
        source_url=draft.post.url,
        published_at=draft.post.date,
        audio_url=f"{str(settings.public_base_url).rstrip('/')}/{audio.name}",
        audio_length_bytes=audio.stat().st_size,
        duration_seconds=duration,
    )


def run_once(settings: Settings) -> tuple[int, int]:
    """Returns (episodes published, problems)."""
    episodes = _load_episodes(settings)
    published = {episode.guid for episode in episodes}
    drafts = _load_drafts(settings)
    problems = 0

    try:
        _pick_up_new_posts(settings, drafts, published)
    except Exception as exc:  # finish what is already started even if Telegram is down
        log.error("Could not read new posts: %s", exc)
        problems += 1

    before = len(episodes)
    for draft in drafts.values():
        if _guid(settings, draft.post) in published or not _is_open(draft):
            continue
        try:
            episode = _publish(settings, draft)
        except TimeoutError as exc:
            log.warning("%s: %s", draft.post.url, exc)
            continue
        except OUTAGES as exc:
            problems += 1
            log.error("%s has to wait: %s", draft.post.url, exc)
            continue
        except Exception as exc:
            problems += 1
            draft.failures += 1
            _save_draft(settings, draft)
            log.error("%s failed (%s of %s): %s", draft.post.url, draft.failures, MAX_FAILURES, exc)
            continue
        if episode:
            # Right away: a crash on the next song must not lose this one.
            episodes.append(episode)
            _save_episodes(settings, episodes)
            log.info("Published: %s", episode.title)

    write_feed(episodes, settings)
    return len(episodes) - before, problems


def skip(settings: Settings, telegram_id: int) -> None:
    draft = _load_drafts(settings).get(telegram_id)
    if not draft:
        raise SystemExit(f"No draft {telegram_id}")
    draft.failures = MAX_FAILURES
    _save_draft(settings, draft)
    (settings.inbox_dir / f"{telegram_id}.md").unlink(missing_ok=True)


def retry(settings: Settings) -> int:
    """Give posts that failed too often (or were skipped) another chance."""
    given_up = [d for d in _load_drafts(settings).values() if d.failures >= MAX_FAILURES]
    for draft in given_up:
        draft.failures = 0
        _save_draft(settings, draft)
    return len(given_up)


def main() -> None:
    parser = argparse.ArgumentParser(description="Turn Telegram recipe posts into a song podcast")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("login", help="log in to Telegram, once, interactively")
    commands.add_parser("run-once", help="pick up new recipes and publish finished songs")
    commands.add_parser("write-feed", help="write feed.xml again without looking for posts")
    commands.add_parser("retry", help="try again the posts that failed three times or were skipped")
    skip_parser = commands.add_parser("skip", help="never make this episode")
    skip_parser.add_argument("telegram_id", type=int)
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("telethon").setLevel(logging.WARNING)
    settings = Settings()

    if args.command == "login":
        try:
            asyncio.run(log_in(settings))
        except ConfigError as exc:
            sys.exit(str(exc))
        print(f"Logged in. Keep {settings.telegram_session} private: it opens your account.")
    elif args.command == "run-once":
        created, problems = run_once(settings)
        print(f"Published {created} episode(s), {problems} problem(s)")
        sys.exit(1 if problems else 0)
    elif args.command == "write-feed":
        write_feed(_load_episodes(settings), settings)
        print(f"Wrote {settings.output_dir / settings.feed_path}")
    elif args.command == "retry":
        print(f"{retry(settings)} post(s) will be tried again")
    else:
        skip(settings, args.telegram_id)


if __name__ == "__main__":
    main()
