from feedgen.feed import FeedGenerator

from .config import Settings
from .models import Episode


def write_feed(episodes: list[Episode], settings: Settings) -> None:
    settings.output_dir.mkdir(parents=True, exist_ok=True)
    fg = FeedGenerator()
    fg.load_extension("podcast")
    fg.title(settings.project_name)
    fg.link(href=str(settings.public_base_url), rel="alternate")
    fg.description("Recipe posts transformed into AI-generated songs.")
    fg.language("en")
    fg.podcast.itunes_category("Arts", "Food")
    fg.podcast.itunes_author(settings.project_name)

    for episode in sorted(episodes, key=lambda item: item.published_at, reverse=True):
        fe = fg.add_entry(order="append")
        fe.id(episode.guid)
        fe.title(episode.title)
        fe.description(episode.description)
        fe.link(href=episode.source_url, rel="via")
        fe.pubDate(episode.published_at)
        fe.enclosure(episode.audio_url, str(episode.audio_length_bytes), episode.audio_mime_type)
        if episode.duration_seconds:
            fe.podcast.itunes_duration(episode.duration_seconds)

    fg.rss_file(settings.output_dir / settings.feed_path, pretty=True)
