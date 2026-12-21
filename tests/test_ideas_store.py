"""The idea-mastery tables: upgrading an old trainer.db without losing data, and the one-transaction writes."""

import sqlite3
from datetime import date

import pytest

from src.trainer.ideas import mastery
from src.trainer.store import SCHEMA_VERSION, Store, StoreError
from tests.trainer_helpers import make_drill

DAY = date(2026, 12, 20)

# The tables of schema 2, as the program wrote them before idea mastery existed.
SCHEMA_2 = """
CREATE TABLE drills (id TEXT PRIMARY KEY, kind TEXT NOT NULL, skill TEXT NOT NULL, game_date TEXT NOT NULL,
    data TEXT NOT NULL, attempted INTEGER NOT NULL DEFAULT 0, passes INTEGER NOT NULL DEFAULT 0,
    due TEXT, retired INTEGER NOT NULL DEFAULT 0);
CREATE INDEX drills_due ON drills (retired, due);
CREATE TABLE attempts (id INTEGER PRIMARY KEY AUTOINCREMENT, drill_id TEXT NOT NULL REFERENCES drills (id),
    day TEXT NOT NULL, passed INTEGER NOT NULL, safety TEXT);
CREATE TABLE session (id INTEGER PRIMARY KEY CHECK (id = 1), data TEXT NOT NULL);
CREATE TABLE seen_games (url TEXT PRIMARY KEY);
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""
IDEA_TABLES = {"idea_state", "idea_attempts", "idea_seen", "idea_block"}


def tables(path) -> set[str]:
    con = sqlite3.connect(path)
    try:
        return {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    finally:
        con.close()


def old_file(path, version=2):
    con = sqlite3.connect(path)
    con.executescript(SCHEMA_2)
    if version == 1:
        con.execute("DROP TABLE meta")
    drill = make_drill("4k3/8/8/3q4/8/8/8/3QK3 w - - 0 1", "d1d5")
    from dataclasses import asdict
    import json

    con.execute("INSERT INTO drills (id, kind, skill, game_date, data, attempted, passes, due) "
                "VALUES (?, 'find', 'see', '2026-12-19', ?, 1, 2, '2026-12-27')", (drill.id, json.dumps(asdict(drill))))
    con.execute("INSERT INTO attempts (drill_id, day, passed) VALUES (?, '2026-12-19', 1)", (drill.id,))
    con.execute("INSERT INTO session (id, data) VALUES (1, '{\"day\": \"2026-12-19\"}')")
    con.execute("INSERT INTO seen_games (url) VALUES ('https://www.chess.com/game/live/1')")
    if version == 2:
        con.execute("INSERT INTO meta (key, value) VALUES ('drill_rules', '4')")
    con.execute(f"PRAGMA user_version = {version}")
    con.commit()
    con.close()
    return drill


@pytest.mark.parametrize("version", [1, 2])
def test_an_old_file_gets_the_idea_tables_and_keeps_its_data(tmp_path, version):
    path = tmp_path / "trainer.db"
    drill = old_file(path, version)
    assert not IDEA_TABLES & tables(path)
    store = Store(path)
    try:
        assert IDEA_TABLES <= tables(path)
        assert sqlite3.connect(path).execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION == 3
        assert [d.id for d in store.all_drills()] == [drill.id]
        assert store.load_session() == {"day": "2026-12-19"}
        assert store.games_seen() == {"https://www.chess.com/game/live/1"}
        assert store.skill_results(30, DAY) == {"see": {"passed": 1, "total": 1}}
        assert store.get_meta("drill_rules") == ("4" if version == 2 else None)
        assert store.idea_states() == {} and store.load_idea_block() is None
        store.set_meta("x", "y")  # meta is usable after the upgrade, even from version 1
    finally:
        store.close()
    reopened = Store(path)  # a second open changes nothing
    assert len(reopened.all_drills()) == 1
    reopened.close()


def test_a_fresh_file_has_every_table(tmp_path):
    Store(tmp_path / "t.db").close()
    assert IDEA_TABLES <= tables(tmp_path / "t.db")


def test_a_failed_upgrade_leaves_the_old_file_as_it_was(tmp_path, monkeypatch):
    path = tmp_path / "trainer.db"
    old_file(path, 2)
    monkeypatch.setattr("src.trainer.store._IDEA_SCHEMA", "CREATE TABLE idea_state (x); CREATE TABLE idea_state (y);")
    with pytest.raises(StoreError):
        Store(path)
    assert sqlite3.connect(path).execute("PRAGMA user_version").fetchone()[0] == 2
    assert "idea_state" not in tables(path)


def test_a_newer_schema_is_refused(tmp_path):
    path = tmp_path / "trainer.db"
    Store(path).close()
    con = sqlite3.connect(path)
    con.execute(f"PRAGMA user_version = {SCHEMA_VERSION + 1}")
    con.commit()
    con.close()
    with pytest.raises(StoreError, match="newer"):
        Store(path)


@pytest.fixture
def store(tmp_path):
    s = Store(tmp_path / "trainer.db")
    yield s
    s.close()


def test_states_attempts_seen_and_block_round_trip(store):
    state = mastery.start(None, "loose_pieces", DAY)
    state["fails"] = {"know": 2}
    state["ways_used"] = ["A", "B"]
    attempt = {"idea": "loose_pieces", "test": "know", "kind": "learn", "day": "2026-12-20", "score": 4,
               "out_of": 5, "passed": True, "clock": None, "way": "A", "items": [{"id": "lp-k01", "right": True}]}
    store.save_idea_progress(
        block={"version": 3, "day": "2026-12-20"}, states=[state], attempts=[attempt],
        seen=[{"idea": "loose_pieces", "test": "know", "item": "lp-k01", "day": "2026-12-20", "shown": True,
               "right": None}])
    assert store.idea_state("loose_pieces") == state
    assert store.idea_attempts("loose_pieces")[0]["items"] == [{"id": "lp-k01", "right": True}]
    assert store.load_idea_block() == {"version": 3, "day": "2026-12-20"}
    assert store.idea_seen("loose_pieces", "know") == {
        "lp-k01": {"first_day": "2026-12-20", "last_day": "2026-12-20", "times": 1, "last_right": False}}
    store.save_idea_progress(seen=[{"idea": "loose_pieces", "test": "know", "item": "lp-k01",
                                    "day": "2026-12-22", "shown": True, "right": True}])
    row = store.idea_seen("loose_pieces", "know")["lp-k01"]
    assert (row["first_day"], row["last_day"], row["times"], row["last_right"]) == ("2026-12-20", "2026-12-22", 2, True)
    store.save_idea_progress(seen=[{"idea": "loose_pieces", "test": "know", "item": "lp-k01",
                                    "day": "2026-12-22", "shown": False, "right": False}])
    assert store.idea_seen("loose_pieces", "know")["lp-k01"]["times"] == 2  # an answer is not another showing


def test_tries_count_learn_and_retest_attempts_but_not_practice(store):
    def attempt(kind, day="2026-12-20", test="spot"):
        return {"idea": "loose_pieces", "test": test, "kind": kind, "day": day, "score": 1, "out_of": 10,
                "passed": False}
    store.save_idea_progress(attempts=[attempt("learn"), attempt("retest"), attempt("practice"),
                                       attempt("learn", "2026-12-19"), attempt("learn", test="know")])
    assert store.test_tries("loose_pieces", "spot", DAY) == 2
    assert store.test_tries("loose_pieces", "know", DAY) == 1


def test_a_failed_write_leaves_nothing_behind(store):
    state = mastery.start(None, "loose_pieces", DAY)
    bad_attempt = {"idea": "loose_pieces", "test": "know", "kind": "learn"}  # no score: the insert fails
    with pytest.raises(KeyError):
        store.save_idea_progress(block={"version": 9}, states=[state], attempts=[bad_attempt])
    assert store.idea_states() == {} and store.load_idea_block() is None and store.idea_attempts() == []


def test_meta_is_written_and_deleted_in_the_same_transaction(store):
    store.set_meta("keep", "1")
    store.save_idea_progress(block={"version": 1}, meta={"idea_reteach:x": '{"know": []}', "keep": None})
    assert store.get_meta("idea_reteach:x") == '{"know": []}' and store.get_meta("keep") is None
    state = mastery.start(None, "loose_pieces", DAY)
    bad_attempt = {"idea": "loose_pieces", "test": "know", "kind": "learn"}
    with pytest.raises(KeyError):
        store.save_idea_progress(states=[state], attempts=[bad_attempt], meta={"idea_reteach:x": None})
    assert store.get_meta("idea_reteach:x") == '{"know": []}'    # the failed write changed no meta either


def test_idea_block_is_one_row_that_is_replaced(store):
    store.save_idea_progress(block={"version": 1})
    store.save_idea_progress(block={"version": 2})
    assert store.load_idea_block() == {"version": 2}
    assert store._db.execute("SELECT COUNT(*) FROM idea_block").fetchone()[0] == 1


def test_idea_data_does_not_touch_the_old_tables(store):
    drill = make_drill("4k3/8/8/3q4/8/8/8/3QK3 w - - 0 1", "d1d5")
    store.add_drills([drill])
    store.save_idea_progress(states=[mastery.start(None, "loose_pieces", DAY)])
    assert [d.id for d in store.all_drills()] == [drill.id] and store.load_session() is None
