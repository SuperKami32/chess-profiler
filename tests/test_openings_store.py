"""The store with opening drills: the plan answer is kept apart from the safety numbers."""

import json
from dataclasses import asdict, replace
from datetime import date

import pytest

from src.trainer.drills import Drill
from src.trainer.store import Store
from tests.trainer_helpers import make_drill

DAY = date(2026, 12, 20)
FEN = "rn1qkb1r/ppp1pppp/3p1n2/8/3P2b1/5NP1/PPP1PP1P/RNBQKBNR w KQkq - 1 4"


@pytest.fixture
def store(tmp_path):
    s = Store(tmp_path / "trainer.db")
    yield s
    s.close()


def opening_drill():
    base = make_drill(FEN, "f1g2", kind="opening", point="none")
    return replace(base, skill="opening", mate_in=None,
                   opening={"answer": "keep", "card": "W_Bg4", "moment": "deviation", "setup": "f1g2",
                            "loss": 0.0, "last": "c8g4", "depth": 16})


def test_plan_answers_do_not_change_the_safety_numbers(store):
    d = opening_drill()
    store.add_drills([d])
    store.record(d.id, DAY, True, False, {"plan": "keep", "plan_right": True})
    assert store.safety_stats() == {"answers": 0, "correct": 0, "bad_moves": 0, "corrected": 0}
    assert store.skill_results(7, DAY)["opening"] == {"passed": 1, "total": 1}
    # a real safety answer on another drill is still counted
    other = make_drill("4k3/8/8/3q4/8/8/8/3QK3 w - - 0 1", "d1d5")
    store.add_drills([other])
    store.record(other.id, DAY, True, False, {"answer_correct": True, "move_bad": False, "corrected": False})
    assert store.safety_stats()["answers"] == 1


def test_a_miss_returns_the_next_day_and_passes_follow_the_ladder(store):
    d = opening_drill()
    store.add_drills([d])
    store.record(d.id, DAY, False, False, {"plan": "react", "plan_right": False})
    assert [x.id for x in store.due(date(2026, 12, 21))] == [d.id]
    for expected_gap in (3, 7, 21, 60):
        store.record(d.id, DAY, True, False, None)
        assert store.due(DAY) == []
        assert [x.id for x in store.due(date.fromordinal(DAY.toordinal() + expected_gap))] == [d.id]


def test_drills_saved_before_the_opening_field_still_load(store):
    old = asdict(make_drill(FEN, "f1g2"))
    del old["opening"]                     # a row written by the earlier version
    with store._lock, store._db:
        store._db.execute("INSERT INTO drills (id, kind, skill, game_date, data) VALUES (?, ?, ?, ?, ?)",
                          ("old1", "find", "see", "2026-12-01", json.dumps(old)))
    loaded = store.unseen("find")
    assert len(loaded) == 1 and loaded[0].opening is None and isinstance(loaded[0], Drill)


def test_an_opening_drill_round_trips_through_the_store(store):
    d = opening_drill()
    store.add_drills([d])
    assert store.unseen("opening") == [d]
