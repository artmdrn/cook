import time
from pathlib import Path
from urllib.parse import urlparse

import requests

from .config import Settings
from .models import SongAsset, SongBrief


def create_song(brief: SongBrief, settings: Settings) -> SongAsset:
    """Create a Suno song through the configured self-hosted gateway.

    The default provider is gcui-art/suno-api, an unofficial self-hosted project
    that exposes /api/custom_generate and /api/get. A generic /songs adapter is
    still supported for future replacement.
    """
    if not settings.suno_api_base_url:
        raise RuntimeError("SUNO_API_BASE_URL is required to create songs")
    if settings.suno_provider != "gcui-art/suno-api" and not settings.suno_api_key:
        raise RuntimeError("SUNO_API_KEY is required for the generic Suno gateway")

    if settings.suno_provider == "gcui-art/suno-api":
        data = _create_with_gcui_gateway(brief, settings)
    else:
        data = _create_with_generic_gateway(brief, settings)

    audio_path = data.get("audio_path")
    audio_url = data.get("audio_url")
    if audio_path:
        return SongAsset(
            title=brief.title,
            audio_path=Path(audio_path),
            duration_seconds=data.get("duration_seconds"),
        )
    if not audio_url:
        raise RuntimeError("Suno gateway response must include audio_path or audio_url")

    settings.output_dir.mkdir(parents=True, exist_ok=True)
    target = settings.output_dir / f"{_slugify(brief.title)}.mp3"
    audio = requests.get(audio_url, timeout=300)
    audio.raise_for_status()
    target.write_bytes(audio.content)
    return SongAsset(
        title=brief.title,
        audio_path=target,
        duration_seconds=data.get("duration_seconds"),
    )


def _create_with_gcui_gateway(brief: SongBrief, settings: Settings) -> dict:
    base_url = str(settings.suno_api_base_url).rstrip("/")
    headers = {"Content-Type": "application/json"}
    if settings.suno_api_key:
        headers["Authorization"] = f"Bearer {settings.suno_api_key}"

    response = requests.post(
        f"{base_url}/api/custom_generate",
        headers=headers,
        json={
            "prompt": brief.lyrics,
            "tags": brief.style_prompt,
            "title": brief.title,
            "make_instrumental": False,
            "wait_audio": False,
        },
        timeout=120,
    )
    response.raise_for_status()
    submitted = response.json()
    ids = ",".join(item["id"] for item in submitted if item.get("id"))
    if not ids:
        raise RuntimeError("gcui-art/suno-api did not return generation ids")

    for _ in range(settings.suno_poll_attempts):
        poll = requests.get(f"{base_url}/api/get?ids={ids}", headers=headers, timeout=60)
        poll.raise_for_status()
        clips = poll.json()
        ready = [
            clip
            for clip in clips
            if clip.get("audio_url") and clip.get("status") in {"streaming", "complete"}
        ]
        if ready:
            return {
                "audio_url": ready[0]["audio_url"],
                "duration_seconds": ready[0].get("duration"),
            }
        time.sleep(settings.suno_poll_interval_seconds)
    raise TimeoutError("Timed out waiting for Suno audio_url from gcui-art/suno-api")


def _create_with_generic_gateway(brief: SongBrief, settings: Settings) -> dict:
    response = requests.post(
        f"{str(settings.suno_api_base_url).rstrip('/')}/songs",
        headers={"Authorization": f"Bearer {settings.suno_api_key}"},
        json={
            "title": brief.title,
            "lyrics": brief.lyrics,
            "style": brief.style_prompt,
            "tags": brief.tags,
        },
        timeout=120,
    )
    response.raise_for_status()
    return response.json()


def _slugify(value: str) -> str:
    parsed = urlparse(value)
    text = parsed.path if parsed.scheme else value
    return "".join(ch.lower() if ch.isalnum() else "-" for ch in text).strip("-") or "song"
