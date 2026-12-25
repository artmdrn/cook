from pathlib import Path
from typing import Literal

from pydantic import Field, HttpUrl
from pydantic_settings import BaseSettings, SettingsConfigDict


class ConfigError(RuntimeError):
    """A setting is missing. Says which one and where to get it."""


class Settings(BaseSettings):
    # env_ignore_empty: a line like "TELEGRAM_API_ID=" copied from .env.example means "not set".
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", env_ignore_empty=True, extra="ignore"
    )

    project_name: str = "Cantor"
    telegram_channel: str = "ne_meshaite_ya_em"
    telegram_api_id: int | None = None
    telegram_api_hash: str | None = None
    telegram_session: Path = Path(".cache/telegram.session")
    telegram_lookback: int = 20  # how many recent posts to look through
    max_posts_per_run: int = 5  # how many of them to start on per run

    anthropic_api_key: str | None = None
    anthropic_model: str = "claude-sonnet-5-6"

    # manual: you make the song from inbox/<id>.md and put inbox/<id>.mp3 next to it.
    # The other two drive a gateway at SUNO_API_BASE_URL.
    suno_provider: Literal["manual", "gcui-art/suno-api", "generic"] = "manual"
    suno_api_base_url: HttpUrl | None = None
    suno_api_key: str | None = None
    suno_poll_attempts: int = 60
    suno_poll_interval_seconds: float = 5

    public_base_url: HttpUrl = Field(default="https://cantor.m-d-r-n.com")
    episode_language: str = "ru"
    podcast_description: str = (
        "Рецепты из телеграм-канала «Не мешайте, я ем», превращённые в песни. "
        "Тексты и музыка созданы с помощью ИИ."
    )
    podcast_owner_email: str | None = None  # Apple Podcasts and Spotify send a code here
    process_only_recipe_like: bool = True
    feed_path: str = "feed.xml"
    inbox_dir: Path = Path("inbox")
    output_dir: Path = Path("public")
    state_dir: Path = Path("state")
