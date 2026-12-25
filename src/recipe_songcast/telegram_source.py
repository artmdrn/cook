from telethon import TelegramClient

from .config import ConfigError, Settings
from .models import RecipePost


def _client(settings: Settings) -> TelegramClient:
    if not settings.telegram_api_id or not settings.telegram_api_hash:
        raise ConfigError(
            "TELEGRAM_API_ID and TELEGRAM_API_HASH are required to read the channel. "
            "Get them at https://my.telegram.org → API development tools."
        )
    settings.telegram_session.parent.mkdir(parents=True, exist_ok=True)
    return TelegramClient(
        str(settings.telegram_session), settings.telegram_api_id, settings.telegram_api_hash
    )


async def log_in(settings: Settings) -> None:
    """Asks for a phone number and a code, once. The session file then works unattended."""
    client = _client(settings)
    await client.start()
    await client.disconnect()


async def fetch_recent_posts(settings: Settings) -> list[RecipePost]:
    """Newest first."""
    client = _client(settings)
    await client.connect()
    try:
        # start() would wait for someone to type a phone number, forever when run by a timer.
        if not await client.is_user_authorized():
            raise ConfigError("Not logged in to Telegram. Run once: recipe-songcast login")
        entity = await client.get_entity(settings.telegram_channel)
        messages = await client.get_messages(entity, limit=settings.telegram_lookback)
    finally:
        await client.disconnect()

    return [
        RecipePost(
            telegram_id=message.id,
            url=f"https://t.me/{settings.telegram_channel}/{message.id}",
            text=message.message.strip(),
            date=message.date,
        )
        for message in messages
        if (message.message or "").strip()
    ]
