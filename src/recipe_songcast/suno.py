"""
Turns a brief into public/<telegram id>.mp3.

Suno has no public API. By default a person makes the song (see `_from_inbox`); the gateways
are for people who run gcui-art/suno-api or something of their own.
"""

import shutil
import time
from collections.abc import Callable
from pathlib import Path

import requests

from .config import ConfigError, Settings
from .models import Draft


class SongFailedError(RuntimeError):
    """This generation will never finish; a new one is needed."""


def create_song(
    draft: Draft, settings: Settings, save: Callable[[], None]
) -> tuple[Path, int | None] | None:
    """
    Returns (audio file, duration in seconds if known), or None while waiting for a person.
    Calls save() as soon as a paid generation has started, so that it can be picked up again.
    """
    settings.output_dir.mkdir(parents=True, exist_ok=True)
    target = settings.output_dir / f"{draft.post.telegram_id}.mp3"

    if settings.suno_provider == "manual":
        return _from_inbox(draft, settings, target)

    if not settings.suno_api_base_url:
        raise ConfigError(f"SUNO_API_BASE_URL is required for SUNO_PROVIDER={settings.suno_provider}")
    if settings.suno_provider == "generic":
        audio_url, duration = _generic_gateway(draft, settings)
    else:
        audio_url, duration = _gcui_gateway(draft, settings, save)

    _download(audio_url, target)
    return target, duration


def _from_inbox(draft: Draft, settings: Settings, target: Path) -> tuple[Path, None] | None:
    settings.inbox_dir.mkdir(parents=True, exist_ok=True)
    song = settings.inbox_dir / target.name
    note = song.with_suffix(".md")
    if song.exists():
        if time.time() - song.stat().st_mtime < 30:
            return None  # may still be uploading
        _check_is_audio(song)
        shutil.move(song, target)
        target.chmod(0o644)
        note.unlink(missing_ok=True)
        return target, None

    if not note.exists():
        brief = draft.brief
        note.write_text(
            f"# {brief.title}\n\n"
            f"Рецепт: {draft.post.url}\n\n"
            f"1. Suno → Create → Custom: вставь название, стиль и текст.\n"
            f"2. Скачай MP3 и положи рядом с этим файлом под именем `{song.name}`.\n"
            f"3. Следующий запуск опубликует выпуск и удалит этот файл.\n\n"
            f"Не хочешь этот выпуск? `recipe-songcast skip {draft.post.telegram_id}`\n\n"
            f"## Style\n\n{brief.style_prompt}\n\n## Lyrics\n\n{brief.lyrics}\n",
            encoding="utf-8",
        )
    return None


def _headers(settings: Settings) -> dict[str, str]:
    return {"Authorization": f"Bearer {settings.suno_api_key}"} if settings.suno_api_key else {}


def _gcui_gateway(
    draft: Draft, settings: Settings, save: Callable[[], None]
) -> tuple[str, int | None]:
    base_url = str(settings.suno_api_base_url).rstrip("/")

    if not draft.clip_ids:
        response = requests.post(
            f"{base_url}/api/custom_generate",
            headers=_headers(settings),
            json={
                "prompt": draft.brief.lyrics,
                "tags": draft.brief.style_prompt,
                "title": draft.brief.title,
                "make_instrumental": False,
                "wait_audio": False,
            },
            timeout=120,
        )
        response.raise_for_status()
        draft.clip_ids = [item["id"] for item in response.json() if item.get("id")]
        if not draft.clip_ids:
            raise RuntimeError("the Suno gateway did not return generation ids")
        save()

    for _ in range(settings.suno_poll_attempts):
        poll = requests.get(
            f"{base_url}/api/get",
            params={"ids": ",".join(draft.clip_ids)},
            headers=_headers(settings),
            timeout=60,
        )
        poll.raise_for_status()
        clips = poll.json()
        # "streaming" clips already have a URL, but the file behind it is still growing.
        for clip in clips:
            if clip.get("status") == "complete" and clip.get("audio_url"):
                return clip["audio_url"], _seconds(clip.get("duration"))
        if clips and all(clip.get("status") == "error" for clip in clips):
            draft.clip_ids = []
            raise SongFailedError(f"Suno could not make this song: {clips[0].get('error_message')}")
        time.sleep(settings.suno_poll_interval_seconds)
    raise TimeoutError("the song is not ready yet; the next run will look for it again")


def _generic_gateway(draft: Draft, settings: Settings) -> tuple[str, int | None]:
    response = requests.post(
        f"{str(settings.suno_api_base_url).rstrip('/')}/songs",
        headers=_headers(settings),
        json={
            "title": draft.brief.title,
            "lyrics": draft.brief.lyrics,
            "style": draft.brief.style_prompt,
            "tags": draft.brief.tags,
        },
        timeout=600,
    )
    response.raise_for_status()
    data = response.json()
    if not data.get("audio_url"):
        raise RuntimeError("the Suno gateway response has no audio_url")
    return data["audio_url"], _seconds(data.get("duration_seconds"))


def _download(url: str, target: Path) -> None:
    partial = target.with_suffix(".part")
    with requests.get(url, timeout=120, stream=True) as response:
        response.raise_for_status()
        with partial.open("wb") as file:
            for chunk in response.iter_content(1 << 16):
                file.write(chunk)
    _check_is_audio(partial)
    partial.replace(target)


def _check_is_audio(path: Path) -> None:
    """An error page saved as .mp3 would go out to every subscriber."""
    with path.open("rb") as file:
        head = file.read(3)
    is_mp3 = head == b"ID3" or (len(head) >= 2 and head[0] == 0xFF and head[1] & 0xE0 == 0xE0)
    if not is_mp3:
        raise RuntimeError(f"{path.name} is not an MP3 file")


def _seconds(value: object) -> int | None:
    """Gateways report 183, 183.4, "183.4", or nothing."""
    try:
        return round(float(value)) or None  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
