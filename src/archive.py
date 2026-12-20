"""Saved raw games: sync with Chess.com, work offline from the local copy."""

import json
import os
import re
import tempfile
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import requests

from . import api
from .models import Game, game_from_api

USERNAME_RE = re.compile(r"[A-Za-z0-9_-]+")
MONTH_RE = re.compile(r"/(\d{4})/(\d{2})/?$")

# Everything a failed request or a bad reply can raise (requests errors are OSErrors).
NETWORK_ERRORS = (OSError, ValueError, KeyError, TypeError)


class NoSuchPlayer(ValueError):
    """Chess.com has no player with the requested name."""


@dataclass
class SyncResult:
    games: list[Game]
    new_urls: list[str] = field(default_factory=list)
    offline: bool = False
    skipped: list[str] = field(default_factory=list)


def _raw_path(username: str, data_dir: str | Path) -> Path:
    if not USERNAME_RE.fullmatch(username):
        raise ValueError(f"Invalid Chess.com username: {username!r}")
    return Path(data_dir) / "raw" / f"{username.lower()}.json"


def _load(path: Path) -> list[dict]:
    """Saved raw games; a missing or damaged file counts as nothing saved."""
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError):
        return []
    if not isinstance(data, list):
        return []
    return [g for g in data if isinstance(g, dict) and isinstance(g.get("url"), str) and g["url"]]


def _save(path: Path, raw_games: list[dict]) -> None:
    """Write through a temporary file so a crash never leaves half a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=path.name, suffix=".tmp")
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(raw_games, f)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def _month_of(end_time: object) -> tuple[int, int] | None:
    if not isinstance(end_time, (int, float)):
        return None
    try:
        when = datetime.fromtimestamp(end_time, timezone.utc)
    except (OverflowError, OSError, ValueError):
        return None
    return when.year, when.month


def _sort_key(item: tuple[str, dict]) -> tuple[float, str]:
    url, raw = item
    end = raw.get("end_time")
    return (end if _month_of(end) is not None else 0, url)


def _newest_saved_month(raw_games: list[dict]) -> tuple[int, int] | None:
    months = [m for g in raw_games if (m := _month_of(g.get("end_time")))]
    return max(months, default=None)


def sync_games(
    username: str,
    data_dir: str | Path,
    fetch_archives: Callable[[str], list[str]] = api.get_archives,
    fetch_month: Callable[[str], list[dict]] = api.get_games,
) -> SyncResult:
    """Fetch new games, merge them into the saved copy and return all standard games.

    The first run downloads every month; later runs start at the newest saved month.
    If Chess.com cannot be reached the saved games are returned with `offline=True`.
    """
    path = _raw_path(username, data_dir)
    saved = _load(path)
    by_url = {g["url"]: g for g in saved}
    newest = _newest_saved_month(saved)

    fetched: dict[str, dict] = {}
    skipped: list[str] = []
    offline = False
    try:
        try:
            archive_urls = list(fetch_archives(username))
        except requests.HTTPError as err:
            if err.response is not None and err.response.status_code == 404 and not saved:
                raise NoSuchPlayer("No Chess.com player with that name") from err
            raise
        for url in archive_urls:
            match = MONTH_RE.search(url)
            if newest and match and (int(match[1]), int(match[2])) < newest:
                continue
            for game in fetch_month(url):
                if isinstance(game, dict) and isinstance(game.get("url"), str) and game["url"]:
                    fetched[game["url"]] = game
                else:
                    skipped.append(f"(game without a link in {url})")
    except NoSuchPlayer:
        raise
    except NETWORK_ERRORS:
        offline = True

    new_urls = sorted(set(fetched) - set(by_url))
    if fetched:
        by_url.update(fetched)
        _save(path, list(by_url.values()))

    games: list[Game] = []
    new = set(new_urls)
    kept_new: list[str] = []
    for url, raw in sorted(by_url.items(), key=_sort_key):
        try:
            game = game_from_api(raw)
        except (LookupError, TypeError, AttributeError, ValueError):
            skipped.append(url)
            continue
        if game.rules != "chess":
            continue
        games.append(game)
        if url in new:
            kept_new.append(url)
    return SyncResult(games=games, new_urls=kept_new, offline=offline, skipped=skipped)
