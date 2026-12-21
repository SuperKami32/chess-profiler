"""The idea routes of the trainer server."""

import random
import sqlite3
from datetime import date, timedelta

import chess
import pytest

from src.trainer import ideas
from src.trainer.app import TrainerState, available_ideas, create_app
from src.trainer.ideas import BY_KEY, load_puzzles, mastery
from src.trainer.ideas.evidence import GameFacts
from src.trainer.store import Store

DAY = date(2026, 12, 20)
KEY = "loose_pieces"


class Clock:
    def __init__(self, value=1000.0):
        self.value = value

    def __call__(self):
        return self.value


@pytest.fixture
def store(tmp_path):
    s = Store(tmp_path / "trainer.db")
    yield s
    s.close()


def make_client(store, engine=None, **kw):
    state = TrainerState(today=lambda: DAY, rng=random.Random(1), **kw)
    return create_app(store, engine, "tester", state).test_client(), state


@pytest.fixture
def client(store):
    return make_client(store)[0]


def start(client, **body):
    resp = client.post("/api/idea/block", json=body)
    assert resp.status_code == 200, resp.get_json()
    return resp.get_json()


def act(client, view, action, expect=200, **kw):
    resp = client.post("/api/idea/block/act", json={"version": view["version"], "action": action, **kw})
    assert resp.status_code == expect, resp.get_json()
    return resp.get_json()


def test_every_new_route_answers_locally_and_refuses_other_hosts(client):
    start(client)
    evil = {"Host": "evil.example"}
    local = {"Host": "127.0.0.1:8765"}
    gets = ["/api/ideas", "/api/idea/block", f"/api/idea/{KEY}/lesson/A"]
    for path in gets:
        assert client.get(path, headers=local).status_code == 200, path
        assert client.get(path, headers=evil).status_code == 403, path
    posts = {"/api/idea/block": {}, "/api/idea/block/act": {"version": 0, "action": "next"},
             "/api/idea/try": {"fen": chess.STARTING_FEN, "moves": [], "uci": "e2e4"}}
    for path, body in posts.items():
        assert client.post(path, json=body, headers=evil).status_code == 403, path
        assert client.post(path, data="x", content_type="text/plain").status_code == 415, path
        assert client.post(path, data="{}").status_code == 415, path
    assert client.post("/api/idea/block", json={}, headers=local).status_code == 200


def test_the_map_lists_seven_ideas_in_order_with_evidence_and_buttons(client):
    data = client.get("/api/ideas").get_json()
    rows = data["ideas"]
    assert [r["number"] for r in rows] == [1, 2, 3, 4, 5, 6, 7] and rows[0]["key"] == "loose_pieces"
    assert rows[0]["status"] == "not_started" and rows[0]["button"] == "start"
    assert rows[0]["evidence"]["primary"].startswith("In your games:") and rows[0]["evidence"]["label"]
    assert data["current"] == "loose_pieces" and data["card"]["key"] == "loose_pieces"
    assert {r["ready"] for r in rows} <= {True, False}


def test_home_carries_the_idea_card(client):
    card = client.get("/api/home").get_json()["idea"]
    assert card["key"] == "loose_pieces" and card["status"] == "not_started"
    assert card["next"] == "Loose pieces: Start with the lesson" and card["minutes"] == 9 and not card["done_today"]
    start(client)
    assert client.get("/api/home").get_json()["idea"]["started"] is True


def test_starting_a_block_then_acting_moves_the_version_on(client, store):
    v = start(client)
    assert v["screen"] == "lesson" and v["version"] == 1
    assert client.get("/api/idea/block").get_json()["version"] == 1
    v2 = act(client, v, "next")
    assert v2["version"] == 2 and v2["cursor"]["pos"] == 0
    assert store.load_idea_block()["version"] == 2
    again = start(client)                                  # starting again resumes the same block
    assert again["version"] == 2 and again["screen"] == "lesson"


def test_a_stale_version_gets_409_with_the_current_view(client):
    v = start(client)
    act(client, v, "next")
    resp = client.post("/api/idea/block/act", json={"version": v["version"], "action": "next"})
    assert resp.status_code == 409 and resp.get_json()["view"]["version"] == 2


def test_bad_requests_are_refused(client):
    v = start(client)
    assert client.post("/api/idea/block/act", json={"version": "1", "action": "next"}).status_code == 400
    assert client.post("/api/idea/block/act", json={"version": True, "action": "next"}).status_code == 400
    assert client.post("/api/idea/block/act", json={"version": 1, "action": 3}).status_code == 400
    assert client.post("/api/idea/block/act", json=[1]).status_code == 400
    resp = client.post("/api/idea/block/act", json={"version": 1, "action": "answer", "option": "a"})
    assert resp.status_code == 400 and resp.get_json()["view"]["version"] == v["version"]
    assert client.post("/api/idea/block", json={"idea": 5}).status_code == 400
    assert client.post("/api/idea/block", json=[]).status_code == 400


def test_no_block_yet_is_404_and_a_block_from_yesterday_is_not_todays(client, store):
    assert client.get("/api/idea/block").status_code == 404
    assert client.post("/api/idea/block/act", json={"version": 1, "action": "next"}).status_code == 404
    store.save_idea_progress(block={"version": 4, "day": "2026-12-19", "idea": KEY, "done": True})
    assert client.get("/api/idea/block").status_code == 404


def test_an_unknown_or_not_ready_idea_cannot_be_started(store):
    only_one = {KEY: BY_KEY[KEY]}
    client, _ = make_client(store, ideas=only_one)
    assert client.post("/api/idea/block", json={"idea": "no_such_idea"}).status_code == 404
    resp = client.post("/api/idea/block", json={"idea": "forcing_moves"})
    assert resp.status_code == 400 and "not ready" in resp.get_json()["error"]
    rows = {r["key"]: r for r in client.get("/api/ideas").get_json()["ideas"]}
    assert rows["forcing_moves"]["ready"] is False and rows["forcing_moves"]["button"] is None
    assert rows["forcing_moves"]["detail"] == "Not ready yet."
    assert client.post("/api/idea/block", json={"idea": KEY}).status_code == 200


def test_a_resting_idea_cannot_be_started_from_the_map(store):
    state = mastery.start(None, KEY, DAY)
    state["resting_until"] = (DAY + timedelta(days=3)).isoformat()
    store.save_idea_progress(states=[state])
    client, _ = make_client(store)
    resp = client.post("/api/idea/block", json={"idea": KEY})
    assert resp.status_code == 400 and "resting" in resp.get_json()["error"]
    row = client.get("/api/ideas").get_json()["ideas"][0]
    assert row["resting_until"] == "2026-12-23" and row["button"] == "read"


def test_the_owner_can_start_any_ready_idea_and_it_becomes_the_current_one(store):
    client, _ = make_client(store)
    v = start(client, idea="forcing_moves")
    assert v["idea"]["key"] == "forcing_moves" and v["screen"] == "lesson"
    assert client.get("/api/ideas").get_json()["current"] == "forcing_moves"
    assert store.idea_state("forcing_moves")["status"] == "learning" and store.idea_state(KEY) is None


def test_lessons_can_be_read_again_only_once_the_idea_is_started(client, store):
    assert client.get(f"/api/idea/{KEY}/lesson/A").status_code == 404
    start(client)
    resp = client.get(f"/api/idea/{KEY}/lesson/A")
    v = resp.get_json()
    assert v["cursor"] == {"pos": -1, "ply": 0} and v["next"] == {"pos": 0, "ply": 0} and v["back"] is None
    assert client.get(f"/api/idea/{KEY}/lesson/Z").status_code == 404
    assert client.get("/api/idea/nothing/lesson/A").status_code == 404
    assert client.get(f"/api/idea/{KEY}/lesson/B?pos=1&ply=1").status_code == 200
    assert client.get(f"/api/idea/{KEY}/lesson/B?pos=9&ply=0").status_code == 400
    assert client.get(f"/api/idea/{KEY}/lesson/B?pos=x").status_code == 400
    before = (store.idea_state(KEY), len(store.idea_attempts()))
    for pos in range(len(BY_KEY[KEY].lessons[1].positions)):  # reading to the very end changes no state
        end = len(BY_KEY[KEY].lessons[1].positions[pos].steps)
        assert client.get(f"/api/idea/{KEY}/lesson/B?pos={pos}&ply={end}").status_code == 200
    assert (store.idea_state(KEY), len(store.idea_attempts())) == before


def test_try_needs_the_engine_and_checks_its_input(client):
    ok = {"fen": chess.STARTING_FEN, "moves": [], "uci": "e2e4"}
    resp = client.post("/api/idea/try", json=ok)
    assert resp.status_code == 400 and "engine is needed" in resp.get_json()["error"]
    assert client.post("/api/idea/try", json={"fen": 1, "moves": [], "uci": "e2e4"}).status_code == 400
    assert client.post("/api/idea/try", json={"fen": chess.STARTING_FEN, "moves": "e2e4", "uci": "e2e4"}).status_code == 400


def test_a_failed_save_gives_500_and_leaves_state_and_block_as_they_were(store, monkeypatch):
    client, _ = make_client(store)
    v = start(client)
    before = (store.load_idea_block(), store.idea_states())

    def broken(*a, **k):
        raise sqlite3.OperationalError("disk full")

    monkeypatch.setattr(store, "save_idea_progress", broken)
    resp = client.post("/api/idea/block/act", json={"version": v["version"], "action": "next"})
    assert resp.status_code == 500 and resp.get_json()["error"] == "Your progress could not be saved."
    monkeypatch.undo()
    assert (store.load_idea_block(), store.idea_states()) == before


def test_a_hidden_idea_is_named_in_the_notices(monkeypatch):
    real = ideas.validate
    monkeypatch.setattr(ideas, "validate", lambda i: ["broken"] if i.key == "forcing_moves" else real(i))
    notices: list[str] = []
    available = available_ideas(notices)
    assert "forcing_moves" not in available and KEY in available
    assert any("forcing_moves" in n and "hidden" in n for n in notices)


def test_a_damaged_puzzle_file_makes_spot_unavailable_for_that_idea_only(store, tmp_path, monkeypatch):
    (tmp_path / "loose_pieces.json").write_text("{not json")
    monkeypatch.setattr(ideas, "PUZZLE_DIR", tmp_path)
    monkeypatch.setattr(ideas, "_puzzle_cache", {})
    state = mastery.start(None, KEY, DAY)
    state.update(phase="spot", know_ok=1, explain_ok=1)
    store.save_idea_progress(states=[state])
    client, _ = make_client(store)
    row = client.get("/api/ideas").get_json()["ideas"][0]
    assert row["spot_available"] is False and "cannot be used" in row["spot_problem"]
    v = start(client)
    assert v["screen"] == "done" and "Spot is not available" in v["message"]


def test_the_map_says_what_a_spot_file_trains_when_it_is_not_the_idea_itself(client):
    rows = {r["key"]: r for r in client.get("/api/ideas").get_json()["ideas"]}
    assert "defending your own king" in rows["king_safety"]["spot_note"] and "Explain" in rows["king_safety"]["spot_note"]
    assert "endgame finishing" in rows["converting"]["spot_note"]
    assert rows["loose_pieces"]["spot_note"] is None


def test_a_passed_idea_whose_games_look_no_better_is_slipping_when_the_server_starts(store):
    passed = mastery.start(None, KEY, DAY - timedelta(days=30))
    passed.update(status="passed", phase="done", know_ok=1, explain_ok=1, spot_ok=1, started_on="2026-11-20",
                  passed_on="2026-11-20", evidence_from="2026-11-20", retest_due="2026-12-27")
    store.save_idea_progress(states=[passed])
    games = [GameFacts(date="2026-11-%02d" % i, loose_left=1) for i in range(1, 11)] + [
        GameFacts(date="2026-12-%02d" % i, loose_left=1) for i in range(1, 11)]
    client, _ = make_client(store, game_facts=games)
    row = client.get("/api/ideas").get_json()["ideas"][0]
    assert row["status"] == "slipping" and "recent games" in row["detail"]


def test_spot_through_the_server_uses_the_servers_clock(store):
    state = mastery.start(None, KEY, DAY)
    state.update(phase="spot", know_ok=1, explain_ok=1)
    store.save_idea_progress(states=[state])
    clock = Clock()
    client, _ = make_client(store, clock=clock)
    v = start(client)
    first = next(p for p in load_puzzles(KEY) if p.fen == v["fen"])
    clock.value += 12
    shown = client.get("/api/idea/block").get_json()
    assert shown["remaining"] == 18
    v = act(client, v, "move", uci=first.first)
    assert v["correct"] and v["seconds"] == 12


def test_know_answers_go_through_the_server_and_the_right_id_stays_hidden_until_then(client):
    v = start(client)
    while v["screen"] == "lesson":
        v = act(client, v, "next" if "next" in v["actions"] else "continue")
    assert v["screen"] == "know" and "right_id" not in v and "why" not in v
    v = act(client, v, "answer", option="a")
    assert v["right_id"] in "abcd" and v["why"]


def test_the_home_card_the_map_and_the_start_button_name_the_same_idea_after_a_map_pick(store):
    day = [DAY]
    state = TrainerState(today=lambda: day[0], rng=random.Random(1))
    client = create_app(store, None, "tester", state).test_client()
    start(client, idea="forcing_moves")
    day[0] = DAY + timedelta(days=1)
    card = client.get("/api/home").get_json()["idea"]
    assert card["key"] == client.get("/api/ideas").get_json()["current"] == "forcing_moves"
    assert start(client)["idea"]["key"] == card["key"]
