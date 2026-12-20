"""The opening scan: it resumes, runs once over old games and again only for new ones."""

import json

import chess
import pytest

from src.trainer import drills as drills_module
from src.trainer import openings
from src.trainer.store import Store
from tests.test_openings import game

USER = "superkami32"
META = "opening_scan_1"


@pytest.fixture
def store(tmp_path):
    s = Store(tmp_path / "trainer.db")
    yield s
    s.close()


@pytest.fixture(autouse=True)
def no_engine(monkeypatch):
    """Every position is a keep with a legal best move: the scan itself is under test."""
    def fake_call(engine, board):
        move = next(iter(board.legal_moves))
        return openings.Call("keep", 0.55, move.uci(), [move.uci()], None, "g1f3", 0.01, 16)

    monkeypatch.setattr(openings, "call_position", fake_call)
    monkeypatch.setattr(openings, "_point", lambda *a, **k: "none")


def dated(day, text="d4 Nc6 Nf3", n=1, **kw):
    return game(text, url=f"https://www.chess.com/game/live/{n}",
                headers={"EndDate": f"2026.12.{day:02d}", "EndTime": "10:00:00"}, **kw)


def scanned(store):
    return json.loads(store.get_meta(META) or "[]")


def test_the_first_scan_covers_every_game_and_remembers_them(store):
    games = [dated(1, n=1), dated(2, "d4 e5 dxe5", n=2), dated(3, "e4 e5", n=3)]   # the last has no trigger
    result = openings.scan_games(store, None, games, [], USER)
    assert result.added == 2 and result.skipped == []
    assert sorted(scanned(store)) == sorted(g.url for g in games)
    assert {d.kind for d in store.all_drills()} == {"opening"}


def test_it_runs_again_only_for_new_games(store):
    games = [dated(1, n=1), dated(2, "d4 e5 dxe5", n=2)]
    openings.scan_games(store, None, games, [], USER)
    assert openings.unscanned(store, games, USER) == []
    fresh = dated(5, "d4 e6 c4", n=3)
    assert openings.unscanned(store, games + [fresh], USER) == [fresh]
    result = openings.scan_games(store, None, games + [fresh], [], USER)
    assert result.added == 1 and len(store.all_drills()) == 3


def test_a_stop_keeps_the_games_already_scanned_and_the_rest_resume(store):
    games = [dated(i, n=i, text=t) for i, t in
             enumerate(["d4 Nc6 Nf3", "d4 e5 dxe5", "d4 e6 c4", "d4 d5 Nf3 Bg4 e3"], start=1)]

    def stop_after_one(done, total):
        if done == 1:
            raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        openings.scan_games(store, None, games, [], USER, progress=stop_after_one)
    assert len(scanned(store)) == 1 and len(store.all_drills()) == 1
    rest = openings.unscanned(store, games, USER)
    assert len(rest) == 3
    openings.scan_games(store, None, games, [], USER)
    assert len(scanned(store)) == 4 and len(store.all_drills()) == 4


def test_a_new_opening_rules_number_scans_everything_again(store, monkeypatch):
    games = [dated(1, n=1)]
    openings.scan_games(store, None, games, [], USER)
    monkeypatch.setattr(openings, "OPENING_RULES", 2)
    assert openings.unscanned(store, games, USER) == games
    monkeypatch.setattr(drills_module, "still_valid", lambda engine, drill: False)  # the old answer broke
    result = openings.scan_games(store, None, games, [], USER)
    assert result.dropped == 1 and json.loads(store.get_meta("opening_scan_2")) == [games[0].url]


def test_a_position_in_several_games_is_stored_once_from_the_newest(store):
    older = dated(1, n=1)
    newer = dated(9, n=2)
    openings.scan_games(store, None, [older, newer], [], USER)
    stored = store.all_drills()
    assert len(stored) == 1 and stored[0].game_url == newer.url
    # the newest game stays when the older one is scanned later
    store2_games = [dated(3, n=7)]
    openings.scan_games(store, None, store2_games, [], USER)
    assert [d.game_url for d in store.all_drills()] == [newer.url]


def test_unreadable_games_are_listed_and_skipped(store):
    broken = dated(1, n=1)
    broken.pgn = "1. d4 Nc6 2. Qxe5"
    ok = dated(2, n=2)
    result = openings.scan_games(store, None, [broken, ok], [], USER)
    assert result.skipped == [broken.url] and len(store.all_drills()) == 1


def test_games_that_are_not_standard_chess_are_passed_over(store):
    odd = dated(1, n=1, rules="chess960")
    result = openings.scan_games(store, None, [odd], [], USER)
    assert result.added == 0 and result.skipped == [] and scanned(store) == [odd.url]


def test_an_analysis_adds_mistake_moments(store):
    text = "d4 Nc6 Nf3 Nb8 Nc3 Nc6 Nb1 Nb8"
    g = dated(1, text, n=1)

    class M:
        def __init__(self, loss):
            self.win_loss = loss

    class A:
        game_url = g.url
        moves = [M(0.0)] * 6 + [M(0.3), M(0.0)]

    openings.scan_games(store, None, [g], [A], USER)
    assert {d.opening["moment"] for d in store.all_drills()} == {"deviation", "mistake"}


def test_the_stored_drill_round_trips_with_its_opening_field(store):
    openings.scan_games(store, None, [dated(1, n=1)], [], USER)
    drill = store.all_drills()[0]
    assert drill.opening["answer"] == "keep" and drill.opening["card"] == "W_Nc6"
    assert chess.Board(drill.fen).is_valid()


def test_a_dropped_opening_drill_the_session_holds_can_still_be_recorded(store, monkeypatch):
    from dataclasses import asdict
    from datetime import date

    from src.trainer import runner

    games = [dated(1, n=1), dated(2, "d4 e5 dxe5", n=2)]
    openings.scan_games(store, None, games, [], USER)
    held, later = store.all_drills()
    items = [{"stage": "main", "safety": False, "drill": asdict(x)} for x in (held, later)]
    store.save_session({"day": "2026-12-20", "items": items, "message": None, "safety_slot": 0,
                        "index": 0, "version": 1, "results": [], "stopped": False, "done": False,
                        "state": runner.new_state(items[0])})
    monkeypatch.setattr(openings, "OPENING_RULES", 2)
    monkeypatch.setattr(drills_module, "still_valid", lambda engine, drill: False)
    assert openings.scan_games(store, None, [], [], USER).dropped == 2
    saved = store.load_session()
    assert [i["drill"]["id"] for i in saved["items"]] == [held.id]  # the unreached one is gone
    store.record(held.id, date(2026, 12, 20), True, False, None)  # must not raise KeyError
    assert later.id not in {d.id for d in store.all_drills()}
