from pathlib import Path

from pydantic import Field, HttpUrl
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    project_name: str = "Cantor"
    telegram_channel: str = "ne_meshaite_ya_em"
    telegram_api_id: int | None = None
    telegram_api_hash: str | None = None
    telegram_session: str = ".cache/telegram.session"

    anthropic_api_key: str | None = None
    anthropic_model: str = "claude-sonnet-4-20250514"

    suno_api_base_url: HttpUrl | None = None
    suno_api_key: str | None = None
    suno_callback_secret: str | None = None
    suno_provider: str = "gcui-art/suno-api"
    suno_poll_attempts: int = 60
    suno_poll_interval_seconds: int = 5

    public_base_url: HttpUrl = Field(default="https://cantor.m-d-r-n.com")
    episode_language: str = "ru"
    process_only_recipe_like: bool = True
    feed_path: str = "feed.xml"
    output_dir: Path = Path("public")
    state_dir: Path = Path("state")
    max_posts_per_run: int = 5
