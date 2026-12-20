"""The before-game sheet and an opening item through the server."""

import pytest

from src.trainer import openings
from src.trainer.app import TrainerState, create_app
from src.trainer.openings_cards import CARDS, PIRC_CHECKLIST
from src.trainer.store import Store
from tests.test_openings_runner import react_item, keep_item, move_only_item

from datetime import date

DAY = date(2026, 12, 20)


@pytest.fixture
def store(tmp_path):
    s = Store(tmp_path / "trainer.db")
    yield s
    s.close()


def sheet_client(store, records=None):
    state = TrainerState(today=lambda: DAY, records=records or {})
    return create_app(store, None, "tester", state).test_client()


def test_sheet_shows_every_card_and_the_checklist(store):
    resp = sheet_client(store).get("/sheet")
    assert resp.status_code == 200 and resp.mimetype == "text/html"
    body = resp.get_data(as_text=True)
    for card in CARDS.values():
        assert card.title in body and f'id="{card.key}"' in body
    assert PIRC_CHECKLIST.title in body and "Is f7 safe?" in body
    assert "For reading before a game, not during it." in body
    assert "<script" not in body
    assert "engine check" in body and "coach&#x27;s advice, not proven" in body   # labels in small type
    assert "Advice:" in body


def test_sheet_shows_the_records_and_zero_games_without_them(store):
    records = {"W_e5": openings.Record(28, 9, 0, 19)}
    body = sheet_client(store, records).get("/sheet").get_data(as_text=True)
    assert "Your record: 28 games, won 9, lost 19" in body
    assert "Your record: 0 games, won 0, lost 0" in body
    empty = sheet_client(store).get("/sheet").get_data(as_text=True)
    assert "Your record: 28 games" not in empty and "Your record: 0 games" in empty


def test_sheet_is_refused_from_a_non_local_address(store):
    client = sheet_client(store)
    assert client.get("/sheet", headers={"Host": "evil.example"}).status_code == 403
    assert client.get("/sheet", headers={"Host": "localhost:8765"}).status_code == 200


def test_sheet_links_a_print_stylesheet_that_keeps_cards_whole(store):
    client = sheet_client(store)
    body = client.get("/sheet").get_data(as_text=True)
    assert '<link rel="stylesheet" href="/static/sheet-print.css" media="print">' in body
    css = client.get("/static/sheet-print.css").get_data(as_text=True)
    assert "break-inside: avoid" in css and "A4" in css and "color: #000" in css
    assert client.get("/static/sheet.css").status_code == 200


def test_the_home_page_links_to_the_sheet():
    from pathlib import Path
    html = (Path(__file__).parents[1] / "src/trainer/static/index.html").read_text()
    assert 'href="/sheet"' in html and "Before-game sheet" in html


# --- An opening item through the API (a real engine judges the moves) ---

@pytest.mark.engine
class TestApi:
    @pytest.fixture
    def client(self, store, sf):
        from tests.test_app import put_session
        from dataclasses import replace
        from src.trainer.drills import Drill
        drills = [Drill(**i["drill"]) for i in (react_item(), keep_item(), move_only_item())]
        put_session(store, drills, stages={0: "opening", 1: "opening", 2: "main"})
        records = {"B_Bb5": openings.Record(26, 12, 4, 10)}
        return create_app(store, sf, "tester", TrainerState(today=lambda: DAY, records=records)).test_client()

    def post(self, client, view, action, uci=None, expect=200):
        from tests.test_app import act
        return act(client, view, action, uci, expect)

    def test_a_whole_opening_item_and_the_summary(self, client, store):
        from tests.test_app import get
        v = get(client)
        assert v["phase"] == "plan" and v["legal"] == {} and v["card"] is None
        wrong = self.post(client, v, "move", "d5c3", expect=400)         # no moves in the plan phase
        assert wrong["view"]["phase"] == "plan"
        v = self.post(client, v, "plan_react")
        assert v["phase"] == "move" and v["prompt"] == "Which move?" and v["card"] is None
        v = self.post(client, v, "move", "d5c3")
        assert v["phase"] == "passed" and v["card"] and v["card_link"] == "/sheet#B_Bb5"
        assert v["card"][-1].startswith("Your record: 26 games, won 12, drew 4, lost 10")
        v = self.post(client, v, "next")                               # the keep item: the wrong plan answer
        v = self.post(client, v, "plan_react")
        v = self.post(client, v, "move", "f1g2")
        assert v["phase"] == "passed" and "Not this time." in v["message"]
        v = self.post(client, v, "next")                               # move only: no plan phase
        assert v["phase"] == "move"
        v = self.post(client, v, "move", "c1d2")
        v = self.post(client, v, "next")
        assert v["phase"] == "done"
        rows = {r["skill"]: r for r in v["summary"]["practised"]}
        assert rows["opening"]["title"] == "Openings: keep or react" and rows["opening"]["total"] == 3
        assert rows["opening"]["passed"] == 2                          # the wrong plan answer is a miss
        assert v["summary"]["habit"] == ("When your opponent leaves the usual path, check what their "
                                         "move attacks before your next setup move.")
        home = client.get("/api/home").get_json()
        assert home["counts"]["safety"]["answers"] == 0               # plan answers are not safety answers

    def test_the_session_view_never_holds_the_answer_early(self, client):
        from tests.test_app import get
        import json
        v = get(client)
        text = json.dumps(v)
        assert "d5c3" not in text and "Nxc3" not in text and v["reveal"] is None and v["card"] is None
