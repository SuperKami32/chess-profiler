"""Saved games: sync with a fake Chess.com fetcher, no network."""

import json
import os
import re
from pathlib import Path

import pytest
import requests

from src.archive import SyncResult, sync_games

RAW_FILE = "raw/someone.json"


def raw_game(n: int, month: str = "2026/12", rules: str = "chess", **extra) -> dict:
    """A minimal raw Chess.com game; `month` decides its end_time."""
    year, mon = map(int, month.split("/"))
    from datetime import datetime, timezone

    end = int(datetime(year, mon, 15, 12, tzinfo=timezone.utc).timestamp()) + n
    game = {
        "url": f"https://www.chess.com/game/live/{n}",
        "pgn": '[Date "2026.12.15"]\n\n1. e4 e5 *',
        "time_control": "600",
        "time_class": "rapid",
        "rated": True,
        "rules": rules,
        "end_time": end,
        "white": {"username": "Someone", "rating": 300, "result": "win"},
        "black": {"username": "Other", "rating": 310, "result": "resigned"},
    }
    game.update(extra)
    return game


class FakeChessCom:
    """Archive index plus monthly pages; records every month it is asked for."""

    def __init__(self, months: dict[str, list[dict]]):
        self.months = months
        self.requested: list[str] = []
        self.fail = False

    def archives(self, username: str) -> list[str]:
        if self.fail:
            raise requests.ConnectionError("offline")
        return [f"https://api.chess.com/pub/player/{username}/games/{m}" for m in sorted(self.months)]

    def month(self, url: str) -> list[dict]:
        if self.fail:
            raise requests.ConnectionError("offline")
        self.requested.append(url)
        return self.months[re.search(r"(\d{4}/\d{2})$", url).group(1)]


def sync(fake: FakeChessCom, tmp_path: Path, username: str = "Someone") -> SyncResult:
    return sync_games(username, tmp_path, fetch_archives=fake.archives, fetch_month=fake.month)


def test_first_run_saves_everything(tmp_path):
    fake = FakeChessCom({"2026/11": [raw_game(1, "2026/11")], "2026/12": [raw_game(2), raw_game(3)]})
    result = sync(fake, tmp_path)

    assert len(result.games) == 3
    assert len(result.new_urls) == 3
    assert not result.offline and result.skipped == []
    saved = json.loads((tmp_path / "raw" / "someone.json").read_text())
    assert len(saved) == 3


def test_later_run_fetches_only_newest_saved_month_onward(tmp_path):
    fake = FakeChessCom({"2026/10": [raw_game(1, "2026/10")], "2026/11": [raw_game(2, "2026/11")]})
    sync(fake, tmp_path)

    fake.months["2026/11"] = [raw_game(2, "2026/11"), raw_game(3, "2026/11")]
    fake.months["2026/12"] = [raw_game(4)]
    fake.requested.clear()
    result = sync(fake, tmp_path)

    assert [u[-7:] for u in fake.requested] == ["2026/11", "2026/12"]
    assert len(result.games) == 4
    assert sorted(result.new_urls) == [
        "https://www.chess.com/game/live/3",
        "https://www.chess.com/game/live/4",
    ]


def test_merge_by_url_keeps_one_copy(tmp_path):
    fake = FakeChessCom({"2026/12": [raw_game(1), raw_game(2)]})
    sync(fake, tmp_path)
    result = sync(fake, tmp_path)

    assert len(result.games) == 2
    assert result.new_urls == []
    assert len(json.loads((tmp_path / "raw" / "someone.json").read_text())) == 2


def test_network_failure_returns_saved_games_offline(tmp_path):
    fake = FakeChessCom({"2026/12": [raw_game(1), raw_game(2)]})
    sync(fake, tmp_path)

    fake.fail = True
    result = sync(fake, tmp_path)
    assert result.offline
    assert len(result.games) == 2
    assert result.new_urls == []


def test_network_failure_with_nothing_saved(tmp_path):
    fake = FakeChessCom({"2026/12": [raw_game(1)]})
    fake.fail = True
    result = sync(fake, tmp_path)

    assert result.offline
    assert result.games == []
    assert not (tmp_path / "raw" / "someone.json").exists()


def test_failure_midway_keeps_what_was_fetched(tmp_path):
    fake = FakeChessCom({"2026/11": [raw_game(1, "2026/11")], "2026/12": [raw_game(2)]})
    original = fake.month

    def flaky(url):
        if url.endswith("2026/12"):
            raise requests.Timeout("slow")
        return original(url)

    result = sync_games("someone", tmp_path, fetch_archives=fake.archives, fetch_month=flaky)
    assert result.offline
    assert len(result.games) == 1
    assert len(json.loads((tmp_path / "raw" / "someone.json").read_text())) == 1


def test_no_half_written_file_is_left_behind(tmp_path, monkeypatch):
    fake = FakeChessCom({"2026/12": [raw_game(1)]})

    def boom(src, dst):
        raise OSError("disk full")

    monkeypatch.setattr(os, "replace", boom)
    with pytest.raises(OSError):
        sync(fake, tmp_path)

    assert list((tmp_path / "raw").iterdir()) == []


def test_damaged_saved_file_is_refetched(tmp_path):
    (tmp_path / "raw").mkdir()
    (tmp_path / "raw" / "someone.json").write_text('[{"url": "https://x", ')
    fake = FakeChessCom({"2026/12": [raw_game(1)]})
    result = sync(fake, tmp_path)

    assert len(result.games) == 1
    assert json.loads((tmp_path / "raw" / "someone.json").read_text())[0]["url"].endswith("/1")


@pytest.mark.parametrize("name", ["", "../evil", "a/b", "name with space", "x.json", "a\n"])
def test_bad_username_raises(tmp_path, name):
    fake = FakeChessCom({})
    with pytest.raises(ValueError):
        sync(fake, tmp_path, username=name)
    assert fake.requested == []


def test_username_is_lowercased_for_the_file_name(tmp_path):
    fake = FakeChessCom({"2026/12": [raw_game(1)]})
    sync(fake, tmp_path, username="SomeOne_1-x")
    assert (tmp_path / "raw" / "someone_1-x.json").exists()


def test_malformed_games_are_skipped_and_listed(tmp_path):
    broken = raw_game(2)
    del broken["white"]
    no_url = raw_game(3)
    del no_url["url"]
    fake = FakeChessCom({"2026/12": [raw_game(1), broken, no_url]})
    result = sync(fake, tmp_path)

    assert len(result.games) == 1
    assert len(result.skipped) == 2
    assert "https://www.chess.com/game/live/2" in result.skipped


def test_variants_are_left_out_silently(tmp_path):
    fake = FakeChessCom({"2026/12": [raw_game(1), raw_game(2, rules="chess960")]})
    result = sync(fake, tmp_path)

    assert [g.url for g in result.games] == ["https://www.chess.com/game/live/1"]
    assert result.skipped == []
    assert result.new_urls == ["https://www.chess.com/game/live/1"]


@pytest.mark.parametrize(
    "extra",
    [
        {"pgn": "[Date ]\n\n1. e4 *"},
        {"end_time": "1700000000"},
        {"end_time": 1e20},
        {"end_time": float("nan")},
        {"end_time": 1_700_000_000_000},
        {"url": ["x"]},
        {"url": 5},
    ],
)
def test_one_odd_game_never_crashes_a_sync(tmp_path, extra):
    odd = raw_game(2, **extra)
    fake = FakeChessCom({"2026/12": [raw_game(1), odd]})
    first = sync(fake, tmp_path)
    assert any(g.url.endswith("/1") for g in first.games)

    clean = FakeChessCom({"2026/12": [raw_game(1)]})
    second = sync(clean, tmp_path)
    assert any(g.url.endswith("/1") for g in second.games)


@pytest.mark.parametrize("reply", [[], None, {"archives": None}])
def test_wrong_shaped_archive_reply_falls_back_offline(tmp_path, reply):
    def archives(username):
        return reply["archives"]  # TypeError for a list or None; None for the dict

    result = sync_games("someone", tmp_path, fetch_archives=archives, fetch_month=lambda u: [])
    assert result.offline
    assert result.games == []


def test_null_month_reply_falls_back_offline(tmp_path):
    fake = FakeChessCom({"2026/12": [raw_game(1)]})
    result = sync_games("someone", tmp_path, fetch_archives=fake.archives, fetch_month=lambda u: None)
    assert result.offline


def _http_error(status: int) -> requests.HTTPError:
    resp = requests.Response()
    resp.status_code = status
    return requests.HTTPError(response=resp)


def test_unknown_player_is_not_reported_as_offline(tmp_path):
    def archives(username):
        raise _http_error(404)

    with pytest.raises(ValueError, match="No Chess.com player"):
        sync_games("nobody", tmp_path, fetch_archives=archives, fetch_month=lambda u: [])


def test_server_error_is_still_offline(tmp_path):
    def archives(username):
        raise _http_error(500)

    assert sync_games("someone", tmp_path, fetch_archives=archives, fetch_month=lambda u: []).offline


def test_requests_use_a_20_second_timeout(monkeypatch):
    from src import api

    seen = []

    class Reply:
        def raise_for_status(self):
            pass

        def json(self):
            return {"archives": [], "games": []}

    def fake_get(url, **kwargs):
        seen.append(kwargs)
        return Reply()

    monkeypatch.setattr(api.requests, "get", fake_get)
    api.get_archives("someone")
    api.get_games("https://api.chess.com/pub/player/someone/games/2026/12")
    assert [k.get("timeout") for k in seen] == [20, 20]
