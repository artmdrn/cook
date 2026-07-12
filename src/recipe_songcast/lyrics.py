import json

from anthropic import Anthropic

from .config import Settings
from .models import RecipePost, SongBrief

SYSTEM_PROMPT = """You turn Russian recipe posts into podcast-ready song concepts for Cantor.
Return strict JSON with keys: title, recipe_summary, lyrics, style_prompt,
episode_description, tags. Write the title, summary, lyrics, and episode copy in Russian.
Lyrics must be original, safe to publish, and match the cooking method, ingredients,
mood, cuisine, and season implied by the recipe. Do not quote copyrighted songs
or mention artist names unless the user provided them.
"""


def compose_song_brief(post: RecipePost, settings: Settings) -> SongBrief:
    if not settings.anthropic_api_key:
        raise RuntimeError("ANTHROPIC_API_KEY is required to compose lyrics")

    client = Anthropic(api_key=settings.anthropic_api_key)
    response = client.messages.create(
        model=settings.anthropic_model,
        max_tokens=1800,
        temperature=0.8,
        system=SYSTEM_PROMPT,
        messages=[
            {
                "role": "user",
                "content": (
                    "Создай концепт песни из этого рецепта для русскоязычного подкаста Cantor. "
                    "Keep lyrics concise enough for a 1.5-3 minute Suno track. "
                    f"Episode language: {settings.episode_language}.\n\n"
                    f"Source URL: {post.url}\nDate: {post.date.isoformat()}\n\n{post.text}"
                ),
            }
        ],
    )
    text = "".join(block.text for block in response.content if getattr(block, "type", None) == "text")
    return SongBrief.model_validate(json.loads(text))
