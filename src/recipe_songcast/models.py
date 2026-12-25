from datetime import datetime

from pydantic import BaseModel, Field


class RecipePost(BaseModel):
    telegram_id: int
    url: str
    text: str
    date: datetime


class SongBrief(BaseModel):
    is_recipe: bool = Field(description="False if the post does not tell how to cook something")
    title: str
    recipe_summary: str
    lyrics: str
    style_prompt: str
    episode_description: str
    tags: list[str]


class Draft(BaseModel):
    """
    A post on its way to becoming an episode. Saved after every paid step, so that a later
    failure never makes us pay for the same lyrics or the same song twice.
    """

    post: RecipePost
    brief: SongBrief | None = None
    clip_ids: list[str] = Field(default_factory=list)
    failures: int = 0


class Episode(BaseModel):
    guid: str
    title: str
    description: str
    source_url: str
    published_at: datetime
    audio_url: str
    audio_length_bytes: int
    audio_mime_type: str = "audio/mpeg"
    duration_seconds: int | None = None
