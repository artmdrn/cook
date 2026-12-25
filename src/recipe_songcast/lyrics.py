from anthropic import Anthropic

from .config import ConfigError, Settings
from .models import RecipePost, SongBrief

SYSTEM_PROMPT = """You turn Russian recipe posts into podcast-ready song concepts for Cantor.

First decide is_recipe: true only if the post tells how to cook something. If it does not,
leave the other fields empty.

Write the title, summary, lyrics, and episode copy in Russian. Lyrics must be original, safe
to publish, singable, and match the cooking method, ingredients, mood, cuisine, and season of
the recipe. Mark sections as [Verse], [Chorus], [Bridge] on their own lines. style_prompt is a
short English description of genre, tempo, instruments, and voice for Suno, under 200
characters. Never quote existing songs or name artists.
"""


class NoBriefError(RuntimeError):
    """Claude did not return a usable song brief."""


def compose_song_brief(
    post: RecipePost, settings: Settings, client: Anthropic | None = None
) -> SongBrief:
    if not client:
        if not settings.anthropic_api_key:
            raise ConfigError("ANTHROPIC_API_KEY is required to write lyrics")
        client = Anthropic(api_key=settings.anthropic_api_key)

    response = client.messages.parse(
        model=settings.anthropic_model,
        max_tokens=16000,
        output_config={"effort": "medium"},
        output_format=SongBrief,
        system=SYSTEM_PROMPT,
        messages=[
            {
                "role": "user",
                "content": (
                    "Создай концепт песни из этого рецепта для русскоязычного подкаста Cantor. "
                    "Keep lyrics concise enough for a 1.5-3 minute Suno track. "
                    f"Episode language: {settings.episode_language}.\n\n"
                    f"Source URL: {post.url}\nDate: {post.date.isoformat()}\n\n"
                    f"<post>\n{post.text}\n</post>"
                ),
            }
        ],
    )
    brief = response.parsed_output
    if response.stop_reason != "end_turn" or brief is None:
        raise NoBriefError(f"stop_reason={response.stop_reason}")
    if brief.is_recipe and not (brief.title.strip() and brief.lyrics.strip()):
        raise NoBriefError("empty title or lyrics")
    return brief
