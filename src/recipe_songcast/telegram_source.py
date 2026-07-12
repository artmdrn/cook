from telethon import TelegramClient

from .config import Settings
from .models import RecipePost


async def fetch_recent_posts(settings: Settings) -> list[RecipePost]:
    if not settings.telegram_api_id or not settings.telegram_api_hash:
        raise RuntimeError("TELEGRAM_API_ID and TELEGRAM_API_HASH are required to fetch Telegram posts")

    client = TelegramClient(
        settings.telegram_session,
        settings.telegram_api_id,
        settings.telegram_api_hash,
    )
    async with client:
        entity = await client.get_entity(settings.telegram_channel)
        messages = await client.get_messages(entity, limit=settings.max_posts_per_run)

    posts: list[RecipePost] = []
    for message in messages:
        text = (message.message or "").strip()
        if not text:
            continue
        posts.append(
            RecipePost(
                telegram_id=message.id,
                url=f"https://t.me/{settings.telegram_channel}/{message.id}",
                text=text,
                date=message.date,
            )
        )
    return posts
