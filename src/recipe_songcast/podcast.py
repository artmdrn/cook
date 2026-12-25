import shutil
from importlib.resources import files

from feedgen.feed import FeedGenerator

from .config import Settings
from .models import Episode


def write_feed(episodes: list[Episode], settings: Settings) -> None:
    settings.output_dir.mkdir(parents=True, exist_ok=True)
    cover = settings.output_dir / "cover.jpg"
    if not cover.exists():  # put your own cover there to replace it
        with (files(__package__) / "cover.jpg").open("rb") as source, cover.open("wb") as target:
            shutil.copyfileobj(source, target)

    base_url = str(settings.public_base_url).rstrip("/")
    fg = FeedGenerator()
    fg.load_extension("podcast")
    fg.title(settings.project_name)
    fg.link(href=f"{base_url}/{settings.feed_path}", rel="self")
    fg.link(href=f"https://t.me/{settings.telegram_channel}", rel="alternate")
    fg.description(settings.podcast_description)
    fg.language(settings.episode_language)
    fg.podcast.itunes_category("Arts", "Food")
    fg.podcast.itunes_author(settings.project_name)
    fg.podcast.itunes_image(f"{base_url}/{cover.name}")
    fg.podcast.itunes_explicit("no")
    fg.podcast.itunes_type("episodic")
    if settings.podcast_owner_email:
        fg.podcast.itunes_owner(settings.project_name, settings.podcast_owner_email)

    for episode in sorted(episodes, key=lambda item: item.published_at, reverse=True):
        fe = fg.add_entry(order="append")
        fe.guid(episode.guid, permalink=False)
        fe.title(episode.title)
        fe.description(episode.description)
        fe.link(href=episode.source_url)
        fe.pubDate(episode.published_at)
        fe.enclosure(episode.audio_url, str(episode.audio_length_bytes), episode.audio_mime_type)
        if episode.duration_seconds:
            fe.podcast.itunes_duration(episode.duration_seconds)

    # Written aside first: a podcast app must never fetch half a feed.
    feed = settings.output_dir / settings.feed_path
    partial = feed.with_suffix(".part")
    fg.rss_file(str(partial), pretty=True)
    partial.replace(feed)
