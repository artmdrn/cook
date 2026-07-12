import argparse
import asyncio
import json
from pathlib import Path

from .config import Settings
from .filters import is_recipe_like
from .lyrics import compose_song_brief
from .models import Episode
from .podcast import write_feed
from .suno import create_song
from .telegram_source import fetch_recent_posts


def _episodes_path(settings: Settings) -> Path:
    settings.state_dir.mkdir(parents=True, exist_ok=True)
    return settings.state_dir / "episodes.json"


def _load_episodes(settings: Settings) -> list[Episode]:
    path = _episodes_path(settings)
    if not path.exists():
        return []
    return [Episode.model_validate(item) for item in json.loads(path.read_text())]


def _save_episodes(settings: Settings, episodes: list[Episode]) -> None:
    _episodes_path(settings).write_text(json.dumps([e.model_dump(mode="json") for e in episodes], indent=2))


def run_once(settings: Settings) -> int:
    posts = asyncio.run(fetch_recent_posts(settings))
    episodes = _load_episodes(settings)
    seen = {episode.guid for episode in episodes}
    created = 0

    for post in posts:
        guid = f"telegram:{settings.telegram_channel}:{post.telegram_id}"
        if guid in seen:
            continue
        if settings.process_only_recipe_like and not is_recipe_like(post):
            continue
        brief = compose_song_brief(post, settings)
        asset = create_song(brief, settings)
        audio_url = f"{str(settings.public_base_url).rstrip('/')}/{asset.audio_path.name}"
        episodes.append(
            Episode(
                guid=guid,
                title=asset.title,
                description=f"{brief.episode_description}\n\nOriginal recipe: {post.url}",
                source_url=post.url,
                published_at=post.date,
                audio_url=audio_url,
                audio_length_bytes=asset.audio_path.stat().st_size,
                audio_mime_type=asset.mime_type,
                duration_seconds=asset.duration_seconds,
            )
        )
        created += 1

    _save_episodes(settings, episodes)
    write_feed(episodes, settings)
    return created


def main() -> None:
    parser = argparse.ArgumentParser(description="Turn Telegram recipe posts into a song podcast feed")
    parser.add_argument("command", choices=["run-once", "write-feed"])
    args = parser.parse_args()
    settings = Settings()
    if args.command == "run-once":
        created = run_once(settings)
        print(f"Created {created} episode(s)")
    else:
        write_feed(_load_episodes(settings), settings)
        print(f"Wrote {settings.output_dir / settings.feed_path}")


if __name__ == "__main__":
    main()
