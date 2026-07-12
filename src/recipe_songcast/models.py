from datetime import datetime
from pathlib import Path

from pydantic import BaseModel, Field


class RecipePost(BaseModel):
    telegram_id: int
    url: str
    text: str
    date: datetime


class SongBrief(BaseModel):
    title: str
    recipe_summary: str
    lyrics: str
    style_prompt: str
    episode_description: str
    tags: list[str] = Field(default_factory=list)


class SongAsset(BaseModel):
    title: str
    audio_path: Path
    duration_seconds: int | None = None
    mime_type: str = "audio/mpeg"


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
