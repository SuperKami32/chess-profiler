import sqlite3
import threading
from datetime import date, timedelta

import pytest

from src.trainer.drills import Drill
from src.trainer.store import SCHEMA_VERSION, Store, StoreError

DAY = date(2026, 12, 19)


def make_drill(n=1, kind="find", skill="see", game_date="2026-12-01", replay=None):
    return Drill(
        id=f"d{n}", skill=skill, kind=kind,
        fen="6k1/5ppp/8/8/8/8/5PPP/R5K1 w - - 0 1", color="white",
        best_uci="a1a8", best_line=["a1a8"], played_uci="g1f1", mate_in=1,
        point="mate", game_url=f"https://chess.com/game/{n}", game_date=game_date,
        move_number=20, replay=replay,
    )


@pytest.fixture
def store(tmp_path):
    s = Store(tmp_path / "trainer.db")
    yield s
    s.close()


def test_add_drills_counts_only_new(store):
    assert store.add_drills([make_drill(1), make_drill(2)]) == 2
    assert store.add_drills([make_drill(2), make_drill(3)]) == 1


def test_new_drill_is_unseen_not_due(store):
    store.add_drills([make_drill(1)])
    assert store.due(DAY) == []
    assert [d.id for d in store.unseen("find")] == ["d1"]
    assert store.unseen("quiet") == []


def test_unseen_newest_games_first_and_round_trips(store):
    old = make_drill(1, game_date="2026-01-01")
    new = make_drill(2, game_date="2026-12-10", replay={"moves": ["e2e4"], "n": 1})
    store.add_drills([old, new])
    got = store.unseen("find")
    assert [d.id for d in got] == ["d2", "d1"]
    assert got[0] == new
    assert got[0].replay == {"moves": ["e2e4"], "n": 1}


def test_ladder_1_3_7_21_60_then_retired(store):
    store.add_drills([make_drill(1)])
    today = DAY
    expected = [3, 7, 21, 60]
    for gap in expected:
        store.record("d1", today, passed=True, hinted=False, safety=None)
        assert store.due(today) == []
        assert store.due(today + timedelta(days=gap - 1)) == []
        assert [d.id for d in store.due(today + timedelta(days=gap))] == ["d1"]
        today += timedelta(days=gap)
    store.record("d1", today, passed=True, hinted=False, safety=None)
    assert store.due(today + timedelta(days=10000)) == []
    assert store.unseen("find") == []


def test_miss_comes_back_next_day_and_resets_ladder(store):
    store.add_drills([make_drill(1)])
    store.record("d1", DAY, True, False, None)
    store.record("d1", DAY + timedelta(days=3), True, False, None)
    miss_day = DAY + timedelta(days=10)
    store.record("d1", miss_day, False, False, None)
    assert store.due(miss_day) == []
    assert [d.id for d in store.due(miss_day + timedelta(days=1))] == ["d1"]
    # back to the first rung: a pass is due again in 3 days, not 21
    nxt = miss_day + timedelta(days=1)
    store.record("d1", nxt, True, False, None)
    assert store.due(nxt + timedelta(days=2)) == []
    assert [d.id for d in store.due(nxt + timedelta(days=3))] == ["d1"]


def test_hint_counts_as_miss(store):
    store.add_drills([make_drill(1)])
    store.record("d1", DAY, passed=True, hinted=True, safety=None)
    assert [d.id for d in store.due(DAY + timedelta(days=1))] == ["d1"]
    assert store.skill_results(30, today=DAY) == {"see": {"passed": 0, "total": 1}}


def test_due_oldest_first(store):
    store.add_drills([make_drill(1), make_drill(2)])
    store.record("d1", DAY, True, False, None)  # due +3
    store.record("d2", DAY - timedelta(days=5), False, False, None)  # due -4
    assert [d.id for d in store.due(DAY + timedelta(days=3))] == ["d2", "d1"]


def test_record_unknown_drill_raises(store):
    with pytest.raises(KeyError):
        store.record("nope", DAY, True, False, None)


def test_readding_keeps_history(store):
    store.add_drills([make_drill(1)])
    store.record("d1", DAY, True, False, None)
    assert store.add_drills([make_drill(1)]) == 0
    assert store.unseen("find") == []
    assert [d.id for d in store.due(DAY + timedelta(days=3))] == ["d1"]
    assert store.skill_results(30, today=DAY)["see"]["total"] == 1


def test_skill_results_window(store):
    store.add_drills([make_drill(1), make_drill(2, skill="safe", kind="quiet")])
    store.record("d1", DAY - timedelta(days=40), False, False, None)
    store.record("d1", DAY - timedelta(days=1), True, False, None)
    store.record("d2", DAY, False, False, None)
    assert store.skill_results(7, today=DAY) == {
        "see": {"passed": 1, "total": 1},
        "safe": {"passed": 0, "total": 1},
    }
    assert store.skill_results(60, today=DAY)["see"] == {"passed": 1, "total": 2}


def test_safety_stats(store):
    store.add_drills([make_drill(1), make_drill(2)])
    assert store.safety_stats() == {"answers": 0, "correct": 0, "bad_moves": 0, "corrected": 0}
    store.record("d1", DAY, True, False,
                 {"answer_correct": True, "move_bad": False, "corrected": False})
    store.record("d2", DAY, False, False,
                 {"answer_correct": True, "move_bad": True, "corrected": True})
    store.record("d2", DAY, False, False,
                 {"answer_correct": False, "move_bad": True, "corrected": False})
    store.record("d1", DAY, True, False, None)
    assert store.safety_stats() == {"answers": 3, "correct": 2, "bad_moves": 2, "corrected": 1}


def test_replay_stats(store):
    store.add_drills([make_drill(1, kind="replay"), make_drill(2)])
    store.record("d1", DAY, False, False, {"repeated": True, "fixed": True})
    store.record("d1", DAY, False, False, {"repeated": True, "fixed": False})
    store.record("d1", DAY, True, False, {"repeated": False, "fixed": False})
    store.record("d2", DAY, True, False, {"repeated": True, "fixed": True})  # not a replay
    assert store.replay_stats() == {"replays": 3, "repeated": 2, "fixed": 1}


def test_session_round_trip_and_reopen(tmp_path):
    path = tmp_path / "t.db"
    s = Store(path)
    assert s.load_session() is None
    state = {"version": 3, "items": [{"id": "d1"}], "index": 2, "note": None}
    s.save_session(state)
    s.save_session({**state, "version": 4})
    s.close()
    s2 = Store(path)
    assert s2.load_session() == {**state, "version": 4}
    s2.close()


def test_data_survives_reopen(tmp_path):
    path = tmp_path / "t.db"
    s = Store(path)
    s.add_drills([make_drill(1)])
    s.record("d1", DAY, True, False, None)
    s.mark_games_seen(["u1"])
    s.close()
    s2 = Store(path)
    assert s2.add_drills([make_drill(1)]) == 0
    assert [d.id for d in s2.due(DAY + timedelta(days=3))] == ["d1"]
    assert s2.games_seen() == {"u1"}
    s2.close()


def test_mark_games_seen_is_idempotent(store):
    store.mark_games_seen(["a", "b"])
    store.mark_games_seen(["b", "c"])
    assert store.games_seen() == {"a", "b", "c"}
    store.mark_games_seen([])


def test_creates_parent_directory(tmp_path):
    s = Store(tmp_path / "data" / "sub" / "trainer.db")
    s.close()
    assert (tmp_path / "data" / "sub" / "trainer.db").exists()


def test_newer_schema_gives_clear_error(tmp_path):
    path = tmp_path / "t.db"
    con = sqlite3.connect(path)
    con.execute(f"PRAGMA user_version = {SCHEMA_VERSION + 1}")
    con.close()
    with pytest.raises(StoreError, match="newer"):
        Store(path)


def test_garbage_file_gives_clear_error(tmp_path):
    path = tmp_path / "t.db"
    path.write_bytes(b"this is not a database" * 100)
    with pytest.raises(StoreError):
        Store(path)


def test_use_from_several_threads(store):
    store.add_drills([make_drill(i) for i in range(20)])
    errors = []

    def work(i):
        try:
            store.record(f"d{i}", DAY, i % 2 == 0, False, None)
            store.due(DAY)
            store.save_session({"i": i})
            store.load_session()
            store.skill_results(30, today=DAY)
        except Exception as e:  # noqa: BLE001
            errors.append(e)

    threads = [threading.Thread(target=work, args=(i,)) for i in range(20)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert errors == []
    assert store.skill_results(30, today=DAY) == {"see": {"passed": 10, "total": 20}}


def test_readding_refreshes_content_keeps_history(store):
    store.add_drills([make_drill(1)])
    store.record("d1", DAY, True, False, None)
    fresh = make_drill(1, skill="tactic")
    fresh = Drill(**{**fresh.__dict__, "best_uci": "a1a7", "mate_in": None, "point": "none"})
    assert store.add_drills([fresh]) == 0
    got = store.due(DAY + timedelta(days=3))[0]
    assert (got.best_uci, got.mate_in, got.point) == ("a1a7", None, "none")
    assert store.skill_results(30, today=DAY)["tactic"]["total"] == 1


def test_readding_refreshes_unseen_content(store):
    store.add_drills([make_drill(1)])
    fresh = Drill(**{**make_drill(1).__dict__, "best_uci": "a1a7", "mate_in": None, "point": "none"})
    store.add_drills([fresh])
    got = store.unseen("find")[0]
    assert (got.best_uci, got.mate_in, got.point) == ("a1a7", None, "none")


def test_unseen_same_day_later_insert_first(store):
    store.add_drills([make_drill(1, game_date="2026-12-19"), make_drill(2, game_date="2026-12-19")])
    assert [d.id for d in store.unseen("find")] == ["d2", "d1"]


def test_replay_stats_counts_attempts_without_safety(store):
    store.add_drills([make_drill(1, kind="replay")])
    store.record("d1", DAY, True, False, None)
    assert store.replay_stats() == {"replays": 1, "repeated": 0, "fixed": 0}


def test_concurrent_first_open_of_new_file(tmp_path):
    for i in range(20):
        p = tmp_path / f"n{i}.db"
        barrier = threading.Barrier(4)
        errors, stores = [], []

        def work():
            barrier.wait()
            try:
                stores.append(Store(p))
            except Exception as e:  # noqa: BLE001
                errors.append(e)

        ts = [threading.Thread(target=work) for _ in range(4)]
        for th in ts:
            th.start()
        for th in ts:
            th.join()
        for s in stores:
            s.close()
        assert errors == []


def test_own_drill_count_ignores_basic_mates(store):
    assert store.own_drill_count() == 0
    store.add_drills([make_drill(1, kind="basic"), make_drill(2)])
    assert store.own_drill_count() == 1


# --- Review fixes ---

def test_an_older_database_gets_the_meta_table(tmp_path):
    path = tmp_path / "t.db"
    s = Store(path)
    s.add_drills([make_drill(1)])
    s.close()
    con = sqlite3.connect(path)  # make it look like a version 1 file
    con.execute("DROP TABLE meta")
    con.execute("PRAGMA user_version = 1")
    con.commit()
    con.close()
    s = Store(path)
    try:
        assert s.get_meta("drill_rules") is None
        s.set_meta("drill_rules", "2")
        assert s.get_meta("drill_rules") == "2"
        assert [d.id for d in s.unseen("find")] == ["d1"]  # nothing else changed
    finally:
        s.close()
    assert sqlite3.connect(path).execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION


def test_a_drill_kept_for_a_saved_session_is_retired_and_stays_retired(store):
    store.add_drills([make_drill(1), make_drill(2)])
    store.drop_drill("d1", keep_row=True)
    assert [d.id for d in store.unseen("find")] == ["d2"]
    assert [d.id for d in store.all_drills()] == ["d2"]
    store.record("d1", DAY, True, False, None)  # the saved session still asks it
    assert store.due(DAY + timedelta(days=30)) == []
    assert store.skill_results(30, today=DAY) == {"see": {"passed": 1, "total": 1}}


def test_a_result_for_a_missing_drill_is_skipped_and_the_session_still_saved(store):
    store.record_and_save("gone", DAY, True, False, None, {"day": "x", "index": 3})
    assert store.load_session() == {"day": "x", "index": 3}
    assert store.skill_results(30, today=DAY) == {}


def test_dropping_a_drill_deletes_unseen_ones_and_retires_attempted_ones(store):
    store.add_drills([make_drill(1), make_drill(2)])
    store.record("d2", DAY, False, False, None)
    store.drop_drill("d1")
    store.drop_drill("d2")
    assert store.unseen("find") == []
    assert store.due(DAY + timedelta(days=5)) == []  # retired: never comes back
    assert store.skill_results(30, today=DAY) == {"see": {"passed": 0, "total": 1}}  # history kept
    assert store.all_drills() == []


def test_result_and_session_are_saved_in_one_step(store):
    store.add_drills([make_drill(1)])
    store.save_session({"v": 1})

    def boom(*a, **k):
        raise sqlite3.OperationalError("disk is full")
    store._write_session = boom
    with pytest.raises(sqlite3.OperationalError):
        store.record_and_save("d1", DAY, True, False, None, {"v": 2})
    assert store.load_session() == {"v": 1}
    assert store.due(DAY + timedelta(days=9)) == []  # nothing was recorded
    assert store.skill_results(30, today=DAY) == {}


def test_record_and_save_does_both(store):
    store.add_drills([make_drill(1)])
    store.record_and_save("d1", DAY, True, False, None, {"v": 2})
    assert store.load_session() == {"v": 2}
    assert [d.id for d in store.due(DAY + timedelta(days=3))] == ["d1"]
    store.record_and_save(None, DAY, False, False, None, {"v": 3})  # nothing to record
    assert store.load_session() == {"v": 3}
