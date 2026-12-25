import io
import json
import os
import time
import xml.etree.ElementTree as ET
from datetime import UTC, datetime

import anthropic
import httpx2
import pytest
import requests

from recipe_songcast import cli, suno
from recipe_songcast.config import Settings
from recipe_songcast.filters import is_recipe_like
from recipe_songcast.lyrics import NoBriefError, compose_song_brief
from recipe_songcast.models import RecipePost, SongBrief

ITUNES = "{http://www.itunes.com/dtds/podcast-1.0.dtd}"
MP3 = b"ID3" + b"\0" * 100


def post(telegram_id=1, text="Рецепт: нарежьте лук, добавьте 200 г муки и соль"):
    return RecipePost(telegram_id=telegram_id, url=f"https://t.me/c/{telegram_id}", text=text,
                      date=datetime(2026, 12, telegram_id, tzinfo=UTC))


def brief(**changes):
    return SongBrief(**{
        "is_recipe": True, "title": "Борщ & соль", "recipe_summary": "s", "lyrics": "[Verse]\nла",
        "style_prompt": "folk", "episode_description": "Песня <о борще>", "tags": ["борщ"], **changes,
    })


class Gateway:
    """Stands in for `requests` talking to gcui-art/suno-api."""

    def __init__(self):
        self.generated = 0
        self.statuses = ["streaming", "complete"]
        self.audio = MP3
        self.down = False

    def _reply(self, data=None, content=b""):
        if self.down:
            raise requests.ConnectionError("down")
        response = requests.Response()
        response.status_code = 200
        response.raw = io.BytesIO(json.dumps(data).encode() if data is not None else content)
        return response

    def post(self, url, **_):
        reply = self._reply([{"id": "a"}, {"id": "b"}])
        self.generated += 1
        return reply

    def get(self, url, **_):
        if "/api/get" not in url:
            return self._reply(content=self.audio)
        status = self.statuses.pop(0) if len(self.statuses) > 1 else self.statuses[0]
        return self._reply([{"id": "a", "status": status, "audio_url": "https://cdn/a.mp3",
                             "duration": "183.4"}])


@pytest.fixture
def world(tmp_path, monkeypatch):
    class World:
        posts = [post(2), post(1)]
        briefs = 0
        make_brief = staticmethod(lambda p: brief(title=f"Песня {p.telegram_id}"))
        gateway = Gateway()
        path = tmp_path

        def settings(self, **changes):
            return Settings(_env_file=None, inbox_dir=tmp_path / "inbox", output_dir=tmp_path / "public",
                            state_dir=tmp_path / "state", suno_poll_interval_seconds=0,
                            suno_poll_attempts=3, **changes)

        def gcui(self):
            return self.settings(suno_provider="gcui-art/suno-api", suno_api_base_url="http://gw")

    world = World()

    async def fetch(settings):
        return world.posts

    def compose(p, settings):
        world.briefs += 1
        return world.make_brief(p)

    monkeypatch.setattr(cli, "fetch_recent_posts", fetch)
    monkeypatch.setattr(cli, "compose_song_brief", compose)
    monkeypatch.setattr(suno.requests, "get", world.gateway.get)
    monkeypatch.setattr(suno.requests, "post", world.gateway.post)
    return world


def items(world):
    return ET.parse(world.path / "public/feed.xml").findall("channel/item")


# ── Making songs by hand ───────────────────────────────────────────────────

def test_song_made_by_hand(world):
    settings = world.settings()
    assert cli.run_once(settings) == (0, 0)
    note = (world.path / "inbox/1.md").read_text()
    assert "Песня 1" in note and "folk" in note and "[Verse]" in note

    song = world.path / "inbox/1.mp3"
    song.write_bytes(MP3)
    assert cli.run_once(settings) == (0, 0), "a file that just appeared may still be uploading"
    os.utime(song, (time.time() - 60,) * 2)
    assert cli.run_once(settings) == (1, 0)

    item, = items(world)
    assert item.findtext("title") == "Песня 1"
    assert item.find("enclosure").attrib == {
        "url": "https://cantor.m-d-r-n.com/1.mp3", "length": str(len(MP3)), "type": "audio/mpeg"}
    assert [p.name for p in (world.path / "inbox").iterdir()] == ["2.md"]
    assert cli.run_once(settings) == (0, 0)
    assert world.briefs == 2, "lyrics are paid for once"


def test_skipped_episode_stays_skipped(world):
    settings = world.settings()
    cli.run_once(settings)
    cli.skip(settings, 1)
    cli.run_once(settings)
    assert not (world.path / "inbox/1.md").exists()


# ── Gateway ────────────────────────────────────────────────────────────────

def test_gateway_waits_for_the_finished_file(world):
    assert cli.run_once(world.gcui()) == (2, 0)
    assert items(world)[0].findtext(f"{ITUNES}duration") == "183"
    assert (world.path / "public/1.mp3").read_bytes() == MP3


def test_slow_song_is_collected_later_not_bought_again(world):
    world.posts = [post(1)]
    world.gateway.statuses = ["queued"]
    assert cli.run_once(world.gcui()) == (0, 0)
    world.gateway.statuses = ["complete"]
    assert cli.run_once(world.gcui()) == (1, 0)
    assert (world.gateway.generated, world.briefs) == (1, 1)


def test_one_broken_post_does_not_lose_the_others(world):
    def make(p):
        if p.telegram_id == 2:
            raise NoBriefError("refusal")
        return brief()
    world.make_brief = make
    assert cli.run_once(world.gcui()) == (1, 1)
    assert len(items(world)) == 1
    for _ in range(5):
        cli.run_once(world.gcui())
    assert world.briefs == 1 + cli.MAX_FAILURES


def test_outages_do_not_use_up_attempts(world):
    world.gateway.down = True
    for _ in range(5):
        assert cli.run_once(world.gcui()) == (0, 2)
    world.gateway.down = False
    assert cli.run_once(world.gcui()) == (2, 0)


def test_error_page_is_never_published_as_audio(world):
    world.gateway.audio = b"<html>502</html>"
    assert cli.run_once(world.gcui()) == (0, 2)
    assert items(world) == [] and not (world.path / "public/1.mp3").exists()


# ── Choosing posts ─────────────────────────────────────────────────────────

def test_claude_has_the_last_word_on_what_is_a_recipe(world):
    world.make_brief = lambda p: brief(is_recipe=False)
    cli.run_once(world.settings())
    cli.run_once(world.settings())
    assert world.briefs == 2 and not (world.path / "inbox").exists()


def test_new_songs_per_run_are_limited(world):
    world.posts = [post(i) for i in range(9, 0, -1)]
    settings = world.settings(max_posts_per_run=2)
    cli.run_once(settings)
    assert world.briefs == 2
    cli.run_once(settings)
    assert world.briefs == 4


@pytest.mark.parametrize("text,expected", [
    ("Нарежьте лук, обжарьте на масле, посолите.", True),
    ("Блинчики\n2 яйца, 500 мл молока, 200 г муки. Жарить 2 мин.", True),
    ("Варим борщ: свёкла 300 г, капуста, добавить соль", True),
    ("Друзья, товар в гараже, группа собирается в 20 минут девятого", False),
    ("Всем спасибо! Мне подарили сковородку", False),
])
def test_first_look(text, expected):
    assert is_recipe_like(post(text=text)) is expected


# ── Feed, settings, Claude ─────────────────────────────────────────────────

def test_feed_has_what_podcast_directories_require(world):
    cli.run_once(world.settings(podcast_owner_email="me@example.com"))
    channel = ET.parse(world.path / "public/feed.xml").find("channel")
    assert channel.findtext("language") == "ru"
    assert channel.findtext(f"{ITUNES}explicit") == "no"
    assert channel.find(f"{ITUNES}image").get("href") == "https://cantor.m-d-r-n.com/cover.jpg"
    assert channel.findtext(f"{ITUNES}owner/{ITUNES}email") == "me@example.com"
    assert channel.findtext("link") == "https://t.me/ne_meshaite_ya_em"
    assert (world.path / "public/cover.jpg").stat().st_size > 100_000


def test_untouched_env_example_is_accepted():
    example = os.path.join(os.path.dirname(__file__), "..", ".env.example")
    settings = Settings(_env_file=example)
    assert settings.telegram_api_id is None and settings.suno_provider == "manual"


def claude(text, stop_reason="end_turn"):
    sent = []

    def handler(request):
        sent.append(json.loads(request.content))
        return httpx2.Response(200, json={
            "id": "m", "type": "message", "role": "assistant", "model": "m",
            "content": [{"type": "text", "text": text}], "stop_reason": stop_reason,
            "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1}})

    http = httpx2.Client(transport=httpx2.MockTransport(handler))
    return anthropic.Anthropic(api_key="x", http_client=http), sent


def test_request_to_claude(world):
    client, sent = claude(brief().model_dump_json())
    assert compose_song_brief(post(), world.settings(), client) == brief()
    body, = sent
    assert body["model"] == "claude-sonnet-5-6"
    assert body["output_config"]["format"]["type"] == "json_schema"
    assert "temperature" not in body  # rejected by current models


def test_empty_song_is_refused(world):
    client, _ = claude(brief(lyrics=" ").model_dump_json())
    with pytest.raises(NoBriefError):
        compose_song_brief(post(), world.settings(), client)
