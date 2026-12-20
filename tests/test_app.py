"""The trainer server: the JSON interface, safety rules and saved sessions."""

import json
import sqlite3
from dataclasses import asdict
from datetime import date, timedelta

import chess.engine
import pytest

from src.trainer import runner
from src.trainer.app import TrainerState, create_app
from src.trainer.drills import BASIC_MATES
from src.trainer.store import Store
from tests.trainer_helpers import fen_before, make_drill

pytestmark = pytest.mark.engine

DAY = date(2026, 12, 20)
TWO_ROOKS = "7k/8/6K1/8/8/8/8/R5R1 w - - 0 1"
FREE_QUEEN = "4k3/8/8/3q4/8/8/8/3QK3 w - - 0 1"
STALEMATE_TRAP = "7k/8/5K2/8/8/8/8/6Q1 w - - 0 1"


class Clock:
    def __init__(self, day):
        self.day = day

    def __call__(self):
        return self.day


@pytest.fixture
def store(tmp_path):
    s = Store(tmp_path / "trainer.db")
    yield s
    s.close()


@pytest.fixture
def clock():
    return Clock(DAY)


@pytest.fixture
def client(store, sf, clock):
    return create_app(store, sf, "tester", TrainerState(today=clock)).test_client()


def put_session(store, drills, day=DAY, stages=None, safety=()):
    """Save a session made of the given drills so a test controls what comes up."""
    store.add_drills(drills)
    items = [{"stage": (stages or {}).get(i, "main"), "safety": i in safety, "drill": asdict(d)}
             for i, d in enumerate(drills)]
    store.save_session({
        "day": day.isoformat(), "items": items, "message": None, "safety_slot": 0, "index": 0,
        "version": 1, "results": [], "stopped": False, "done": False,
        "state": runner.new_state(items[0]),
    })


def get(client):
    return client.get("/api/session").get_json()


def act(client, view, action, uci=None, expect=200):
    body = {"version": view["version"], "action": action}
    if uci:
        body["uci"] = uci
    resp = client.post("/api/session/act", json=body)
    assert resp.status_code == expect, resp.get_json()
    return resp.get_json()


def mate_drill(fen=TWO_ROOKS, best="a1a8"):
    return make_drill(fen, best, mate_in=1)


def test_only_localhost_and_json(client):
    assert client.get("/api/home", headers={"Host": "evil.example"}).status_code == 403
    assert client.get("/api/home", headers={"Host": "127.0.0.1:8765"}).status_code == 200
    assert client.get("/api/home", headers={"Host": "localhost:8766"}).status_code == 200
    assert client.post("/api/session", data="x", content_type="text/plain").status_code == 415
    assert client.post("/api/session", data="{}").status_code == 415


def test_index_page_and_home(client, store):
    assert client.get("/").status_code == 200
    home = client.get("/api/home").get_json()
    assert home["username"] == "tester" and home["session"]["state"] == "start"
    put_session(store, [mate_drill()])
    assert client.get("/api/home").get_json()["session"]["state"] == "resume"


def test_no_drills_still_starts_with_basic_mates(client):
    view = client.post("/api/session", json={}).get_json()
    assert view["total"] == len(BASIC_MATES) // 3 and view["phase"] == "move"
    assert "no practice positions" in view["session_message"]


def test_view_shape_and_no_answer_before_reveal(client, store):
    drill = mate_drill()
    put_session(store, [drill, mate_drill("7k/8/5K2/8/8/8/R7/6R1 w - - 0 1", "a2a8")])
    view = client.post("/api/session", json={}).get_json()
    assert set(view) >= {"version", "index", "total", "title", "prompt", "fen", "orientation",
                         "legal", "promotions", "last_move", "source", "phase", "message", "tone",
                         "card", "actions", "reveal"}
    assert (view["index"], view["total"], view["prompt"]) == (1, 2, "Play your move.")
    assert view["reveal"] is None and "a1a8" not in json.dumps(view)
    view = act(client, view, "move", "a1a7")  # not mate
    assert view["reveal"] is None and "a1a8" not in json.dumps(view)
    view = act(client, view, "move", "a1a7")
    assert view["reveal"]["move"] == "a1a8"


def test_refresh_returns_the_same_item_and_board(client, store):
    put_session(store, [mate_drill(), mate_drill("7k/8/5K2/8/8/8/R7/6R1 w - - 0 1", "a2a8")])
    view = client.post("/api/session", json={}).get_json()
    view = act(client, view, "move", "a1a7")  # a miss: hint, same board
    assert client.get("/api/session").get_json() == view
    assert client.post("/api/session", json={}).get_json() == view  # reopening resumes
    view = act(client, view, "move", "a1a8")
    view = act(client, view, "next")
    assert (view["index"], view["fen"]) == (2, "7k/8/5K2/8/8/8/R7/6R1 w - - 0 1")
    assert client.get("/api/session").get_json() == view


def test_stale_version_is_409_and_changes_nothing(client, store):
    put_session(store, [mate_drill()])
    view = client.post("/api/session", json={}).get_json()
    after = act(client, view, "move", "a1a8")
    stale = client.post("/api/session/act", json={"version": view["version"], "action": "next"})
    assert stale.status_code == 409
    assert stale.get_json()["view"] == after
    assert client.get("/api/session").get_json() == after
    assert after["version"] == view["version"] + 1


def test_double_click_on_a_move_changes_nothing_the_second_time(client, store):
    put_session(store, [mate_drill(), mate_drill("7k/8/5K2/8/8/8/R7/6R1 w - - 0 1", "a2a8")])
    view = client.post("/api/session", json={}).get_json()
    first = act(client, view, "move", "a1a8")
    again = client.post("/api/session/act", json={"version": view["version"], "action": "move",
                                                  "uci": "a1a8"})
    assert again.status_code == 409 and again.get_json()["view"] == first
    assert store.skill_results(30, DAY)["see"]["total"] == 1


def test_illegal_move_is_400_and_changes_nothing(client, store):
    put_session(store, [mate_drill()])
    view = client.post("/api/session", json={}).get_json()
    for body in ({"action": "move", "uci": "a1h8"}, {"action": "move", "uci": "zzzz"},
                 {"action": "move"}, {"action": "next"}, {"action": "teleport"}):
        resp = client.post("/api/session/act", json={"version": view["version"], **body})
        assert resp.status_code == 400
        assert resp.get_json()["view"] == view
    assert get(client) == view
    for bad in ({}, {"version": "1", "action": "move"}, {"version": 1}, [1]):
        assert client.post("/api/session/act", json=bad).status_code == 400


def test_result_reaches_the_store_once(client, store):
    drill = mate_drill()
    put_session(store, [drill])
    view = client.post("/api/session", json={}).get_json()
    view = act(client, view, "move", "a1a8")
    assert view["phase"] == "passed"
    assert store.skill_results(30, DAY) == {"see": {"passed": 1, "total": 1}}
    client.get("/api/session")
    client.post("/api/session", json={})
    view = act(client, view, "next")  # the last item: the session is done
    assert view["phase"] == "done" and view["summary"]["practised"][0]["passed"] == 1
    assert store.skill_results(30, DAY) == {"see": {"passed": 1, "total": 1}}
    assert store.due(DAY + timedelta(days=3))[0].id == drill.id  # first pass: back in 3 days
    assert view["summary"]["habit"]
    assert client.post("/api/session", json={}).get_json()["phase"] == "done"  # no second session today
    act(client, view, "move", "a1a8", expect=400)


def test_safety_flow_over_http(client, store):
    put_session(store, [make_drill(FREE_QUEEN, "d1d5", played="e1f1")], safety={0})
    view = client.post("/api/session", json={}).get_json()
    view = act(client, view, "move", "e1f1")
    assert view["phase"] == "safety" and view["actions"] == ["none"]
    view = act(client, view, "safety")  # "None"
    assert view["phase"] == "recheck" and view["actions"] == ["keep"]
    assert store.skill_results(30, DAY) == {}  # no verdict, nothing recorded yet
    view = act(client, view, "move", "d1d5")
    assert view["phase"] == "passed"
    assert store.safety_stats() == {"answers": 1, "correct": 0, "bad_moves": 1, "corrected": 1}


def test_finish_stop_saves_the_place_and_next_day_offers_it_first(client, store, clock):
    trap = make_drill(STALEMATE_TRAP, "g1g7", mate_in=1, kind="finish")
    put_session(store, [trap], stages={0: "finish"})
    view = client.post("/api/session", json={}).get_json()
    assert "stop" in view["actions"]
    view = act(client, view, "move", "g1g6")
    assert view["phase"] == "slipped"
    view = act(client, view, "retry")
    stopped = act(client, view, "stop")
    assert stopped["phase"] == "done" and "saved" in stopped["message"].lower()
    assert store.skill_results(30, DAY) == {}  # not a miss
    assert client.post("/api/session", json={}).get_json()["phase"] == "move"  # same day: resume
    view = get(client)
    act(client, view, "stop")
    clock.day = DAY + timedelta(days=1)
    first = client.post("/api/session", json={}).get_json()
    assert first["fen"] == STALEMATE_TRAP and first["title"] == "Finish the game"
    assert first["total"] > 1 and first["version"] > view["version"]


def test_finish_over_http_to_checkmate(client, store):
    put_session(store, [make_drill(TWO_ROOKS, "a1a8", mate_in=1, kind="finish")], stages={0: "finish"})
    view = client.post("/api/session", json={}).get_json()
    assert view["prompt"].startswith("You are winning")
    view = act(client, view, "move", "a1a8")
    assert view["phase"] == "passed" and view["message"].startswith("Checkmate")


def test_engine_is_restarted_once_when_it_dies(store, sf, clock):
    class Flaky:
        dead = True

        def __getattr__(self, name):
            return getattr(sf, name)

        def analyse(self, *args, **kwargs):
            if Flaky.dead:
                Flaky.dead = False
                raise chess.engine.EngineTerminatedError("gone")
            return sf.analyse(*args, **kwargs)

        def quit(self):
            pass

    state = TrainerState(today=clock, engine_factory=lambda: sf)
    client = create_app(store, Flaky(), "tester", state).test_client()
    put_session(store, [mate_drill()])
    view = client.post("/api/session", json={}).get_json()
    view = act(client, view, "move", "a1a8")
    assert view["phase"] == "passed"


def test_engine_dying_twice_is_a_503_and_changes_nothing(store, sf, clock):
    class Dead:
        def analyse(self, *args, **kwargs):
            raise chess.engine.EngineTerminatedError("gone")

        def quit(self):
            pass

    state = TrainerState(today=clock, engine_factory=Dead)
    client = create_app(store, Dead(), "tester", state).test_client()
    put_session(store, [mate_drill()])
    view = client.post("/api/session", json={}).get_json()
    resp = client.post("/api/session/act", json={"version": view["version"], "action": "move",
                                                 "uci": "a1a8"})
    assert resp.status_code == 503
    assert get(client) == view


def test_december_19_position_over_http(client, store, dec19_pgn):
    fen = fen_before(dec19_pgn, 41, "black")
    put_session(store, [make_drill(fen, "h6a6", mate_in=1, played="b3b7")])
    view = client.post("/api/session", json={}).get_json()
    assert view["orientation"] == "black" and "h6" in view["legal"]
    view = act(client, view, "move", "h6a6")
    assert view["phase"] == "passed" and "Ra6#" in view["message"]


def test_stopped_item_is_not_offered_twice_next_day(client, store, clock):
    client.post("/api/session", json={})
    session = store.load_session()
    last = max(i for i, item in enumerate(session["items"]) if item["stage"] == "finish")
    stopped_id = session["items"][last]["drill"]["id"]
    session.update(index=last, state=runner.new_state(session["items"][last]), stopped=True)
    store.save_session(session)
    clock.day = DAY + timedelta(days=1)
    client.post("/api/session", json={})
    ids = [item["drill"]["id"] for item in store.load_session()["items"]]
    assert ids[0] == stopped_id and ids.count(stopped_id) == 1 and len(ids) == len(set(ids))


def test_session_message_counts_the_carried_item(client, store, clock):
    trap = make_drill(STALEMATE_TRAP, "g1g7", mate_in=1, kind="finish")
    put_session(store, [mate_drill(), mate_drill(FREE_QUEEN, "d1d5"), trap], stages={2: "finish"})
    view = client.post("/api/session", json={}).get_json()
    for _ in range(2):
        view = act(client, view, "next") if view["phase"] in ("passed", "failed") else view
    session = store.load_session()
    session.update(index=2, state=runner.new_state(session["items"][2]), stopped=True)
    store.save_session(session)
    clock.day = DAY + timedelta(days=1)
    view = client.post("/api/session", json={}).get_json()
    message = view["session_message"]
    assert message is not None and f"has {view['total']} position" in message


def test_session_crossing_midnight_keeps_going(client, store, clock):
    put_session(store, [mate_drill(), mate_drill(FREE_QUEEN, "d1d5")])
    view = client.post("/api/session", json={}).get_json()
    view = act(client, view, "move", "a1a8")
    clock.day = DAY + timedelta(days=1)
    again = get(client)
    assert again["fen"] == view["fen"] and again["version"] == view["version"]
    view = act(client, view, "next")
    assert view["index"] == 2


def test_stale_finished_session_is_not_resumed_next_day(client, store, clock):
    put_session(store, [mate_drill()])
    view = client.post("/api/session", json={}).get_json()
    view = act(client, view, "move", "a1a8")
    act(client, view, "next")
    clock.day = DAY + timedelta(days=1)
    assert client.get("/api/session").status_code == 404


# --- Review fixes ---

def test_skipping_a_finish_records_a_miss_and_moves_on(client, store):
    trap = make_drill(STALEMATE_TRAP, "g1g7", mate_in=1, kind="finish")
    put_session(store, [trap, mate_drill()], stages={0: "finish"})
    view = client.post("/api/session", json={}).get_json()
    assert "skip" in view["actions"]
    view = act(client, view, "skip")
    assert view["index"] == 2 and view["fen"] == TWO_ROOKS and view["phase"] == "move"
    assert store.skill_results(30, DAY) == {"see": {"passed": 0, "total": 1}}
    assert [d.id for d in store.due(DAY + timedelta(days=1))] == [trap.id]  # back tomorrow
    assert get(client) == view  # saved with the move on


def test_skipping_the_last_item_ends_the_session(client, store):
    put_session(store, [make_drill(TWO_ROOKS, "a1a8", mate_in=1, kind="finish")], stages={0: "finish"})
    view = client.post("/api/session", json={}).get_json()
    view = act(client, view, "skip")
    assert view["phase"] == "done" and view["summary"]["practised"][0]["passed"] == 0


def test_a_stopped_finish_is_not_a_gate_to_the_rest(client, store, clock):
    trap = make_drill(STALEMATE_TRAP, "g1g7", mate_in=1, kind="finish")
    put_session(store, [trap, mate_drill()], stages={0: "finish"})
    view = client.post("/api/session", json={}).get_json()
    act(client, view, "stop")
    clock.day = DAY + timedelta(days=1)
    first = client.post("/api/session", json={}).get_json()
    assert first["fen"] == STALEMATE_TRAP and "skip" in first["actions"]
    second = act(client, first, "skip")
    assert second["index"] == 2 and second["fen"] != STALEMATE_TRAP


def test_a_saved_session_survives_its_drill_being_dropped_by_the_recheck(client, store, clock, monkeypatch):
    from src.trainer import app as app_module
    monkeypatch.setattr(app_module, "still_valid", lambda engine, d: False)
    second = make_drill(FREE_QUEEN, "d1d5", point="win_piece")
    put_session(store, [second, mate_drill()])  # the session is on the drill the recheck drops
    app_module.recheck_stored_drills(store, None)
    view = client.post("/api/session", json={}).get_json()
    assert view["fen"].split()[0] == FREE_QUEEN.split()[0]
    view = act(client, view, "move", "d1d5")  # was a KeyError and a 500
    assert view["phase"] in ("passed", "safety")
    assert store.skill_results(30, DAY)["see"]["total"] == 1
    assert second.id not in [d.id for d in store.due(DAY + timedelta(days=30))]  # still dropped
    clock.day = DAY + timedelta(days=1)
    assert client.post("/api/session", json={}).status_code == 200


def test_a_result_for_a_drill_missing_from_the_store_does_not_stop_the_session(client, store):
    put_session(store, [mate_drill()])
    view = client.post("/api/session", json={}).get_json()
    store._db.execute("DELETE FROM drills")
    store._db.commit()
    view = act(client, view, "move", "a1a8")  # was a KeyError and a 500
    assert view["phase"] == "passed"


def test_a_failed_save_says_nothing_was_changed_only_once(store, sf, clock, monkeypatch):
    # the page adds "Nothing was changed." to every server error, so the server must not
    client = create_app(store, sf, "tester", TrainerState(today=clock)).test_client()
    put_session(store, [mate_drill()])
    view = client.post("/api/session", json={}).get_json()
    monkeypatch.setattr(store, "_write_session", lambda s: (_ for _ in ()).throw(
        sqlite3.OperationalError("disk is full")))
    resp = client.post("/api/session/act", json={"version": view["version"], "action": "move",
                                                 "uci": "a1a8"})
    assert resp.status_code == 500
    assert "Nothing was changed" not in resp.get_json()["error"]


def test_a_failed_save_changes_nothing_and_the_retry_counts_once(store, sf, clock, monkeypatch):
    client = create_app(store, sf, "tester", TrainerState(today=clock)).test_client()
    put_session(store, [mate_drill()])
    view = client.post("/api/session", json={}).get_json()
    real = store._write_session
    calls = []

    def flaky(session):
        if not calls:
            calls.append(1)
            raise sqlite3.OperationalError("disk is full")
        return real(session)
    monkeypatch.setattr(store, "_write_session", flaky)
    resp = client.post("/api/session/act", json={"version": view["version"], "action": "move",
                                                 "uci": "a1a8"})
    assert resp.status_code == 500 and "could not be saved" in resp.get_json()["error"]
    assert store.skill_results(30, DAY) == {}
    again = client.post("/api/session/act", json={"version": view["version"], "action": "move",
                                                  "uci": "a1a8"})
    assert again.status_code == 200
    assert store.skill_results(30, DAY) == {"see": {"passed": 1, "total": 1}}
    assert store.due(DAY + timedelta(days=3))[0].id == mate_drill().id
