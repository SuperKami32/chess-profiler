"""The opening item and the before-game sheet in a real browser."""

import re
import threading
from dataclasses import asdict
from datetime import date

import pytest
from werkzeug.serving import make_server

from src.trainer import openings, runner
from src.trainer.app import TrainerState, create_app
from src.trainer.drills import Drill
from src.trainer.store import Store
from tests.e2e.test_session import page, square_point, wait_message  # noqa: F401  (the page fixture)
from tests.test_openings_runner import keep_item, move_only_item, react_item

pytest.importorskip("playwright.sync_api")
pytestmark = pytest.mark.engine

DAY = date(2026, 12, 20)
RECORDS = {"B_Bb5": openings.Record(26, 12, 4, 10), "W_Bg4": openings.Record(11, 9, 0, 2)}


def serve(store, sf):
    state = TrainerState(today=lambda: DAY, records=RECORDS)
    http = make_server("127.0.0.1", 0, create_app(store, sf, "tester", state), threaded=True)
    thread = threading.Thread(target=http.serve_forever, daemon=True)
    thread.start()
    return http, thread


@pytest.fixture
def server(tmp_path, sf):
    """A saved session of two opening items: a react (Black, Nxc3) and a keep (White, Bg2)."""
    store = Store(tmp_path / "trainer.db")
    items = [react_item(), keep_item()]
    store.add_drills([Drill(**i["drill"]) for i in items])
    store.save_session({
        "day": DAY.isoformat(), "items": items, "message": None, "safety_slot": 0, "index": 0,
        "version": 1, "results": [], "stopped": False, "done": False, "size": 12,
        "state": runner.new_state(items[0]),
    })
    http, thread = serve(store, sf)
    yield f"http://127.0.0.1:{http.server_port}"
    http.shutdown()
    thread.join()
    store.close()


@pytest.fixture
def sheet_server(tmp_path, sf):
    store = Store(tmp_path / "trainer.db")
    http, thread = serve(store, sf)
    yield f"http://127.0.0.1:{http.server_port}"
    http.shutdown()
    thread.join()
    store.close()


def drag_black(page, start, end):
    x1, y1 = square_point(page, start, white_below=False)
    x2, y2 = square_point(page, end, white_below=False)
    page.mouse.move(x1, y1)
    page.mouse.down()
    page.mouse.move((x1 + x2) / 2, (y1 + y2) / 2, steps=4)
    page.mouse.move(x2, y2, steps=4)
    page.mouse.up()


def test_plan_then_move_then_the_card(page, server):
    answers = []
    page.on("response", lambda r: "/api/" in r.url and r.request.method == "POST"
            and answers.append(r.text()))
    page.goto(server)
    page.get_by_role("button", name="Continue practice").click()
    page.locator("#board[data-fen]").wait_for()

    # the plan question: no piece can move, there is no typed-move box, and no card yet
    assert "Keep your setup or react?" in page.locator("#prompt").inner_text()
    assert "Opening" in page.locator("#progress").inner_text()
    assert page.get_by_role("button", name="Keep my setup").count() == 1
    fen = page.locator("#board").get_attribute("data-fen")
    drag_black(page, "d5", "c3")
    assert page.locator("#board").get_attribute("data-fen") == fen
    assert page.locator("#typed").is_hidden() and page.locator("#card").is_hidden()
    assert page.get_by_role("button", name="Show answer").count() == 0

    page.get_by_role("button", name="React").click()
    page.locator("#prompt", has_text="Which move?").wait_for()
    assert "Now play your move." in page.locator("#message").inner_text()
    assert page.locator("#card").is_hidden()
    drag_black(page, "d5", "c3")
    wait_message(page, "This needed a reaction")
    message = page.locator("#message").inner_text()
    assert "Nxc3" in message and "36 points" in message

    card = page.locator("#card")
    card.wait_for()
    assert page.locator("#card-title").inner_text() == "A check from b5 (Bb5+)"
    assert "Your record: 26 games, won 12, drew 4, lost 10" in card.inner_text()
    assert page.locator("#card-link").get_attribute("href") == "/sheet#B_Bb5"
    page.get_by_role("button", name="Next").click()

    # the keep item: the setup move is fine here
    page.get_by_text("2 of 2").wait_for()
    page.get_by_role("button", name="Keep my setup").click()
    page.locator("#prompt", has_text="Which move?").wait_for()
    page.get_by_text("Type a move").click()
    page.get_by_label("Your move").fill("Bg2")
    page.keyboard.press("Enter")
    wait_message(page, "Your setup move Bg2 was fine here")
    page.locator("#card-title", has_text="A bishop on g4").wait_for()
    page.get_by_role("button", name="Finish").click()
    page.get_by_role("heading", name="That is the session").wait_for()
    assert "Openings: keep or react" in page.locator("#end").inner_text()

    # nothing the browser was sent before the result held the answer
    assert not any("d5c3" in a for a in answers[:2]) and not any("Rule:" in a for a in answers[:2])
    assert page.problems == []
    assert [u for u in page.requests if not u.startswith(server)] == []


def test_a_wrong_plan_answer_is_a_miss_even_with_the_right_move(page, server):
    page.goto(server)
    page.get_by_role("button", name="Continue practice").click()
    page.locator("#board[data-fen]").wait_for()
    page.get_by_role("button", name="Keep my setup").click()          # wrong: this one needed a reaction
    page.locator("#prompt", has_text="Which move?").wait_for()
    drag_black(page, "d5", "c3")
    wait_message(page, "Not this time.")
    assert "This needed a reaction" in page.locator("#message").inner_text()


def test_the_home_page_links_to_the_sheet_and_the_sheet_renders(page, sheet_server):
    page.goto(sheet_server)
    page.get_by_role("link", name="Before-game sheet").first.click()
    page.get_by_role("heading", name="Before-game sheet").wait_for()
    assert page.locator("article.card").count() == 9           # eight cards and the checklist
    text = page.locator("body").inner_text()
    assert "Is f7 safe?" in text and "For reading before a game, not during it." in text
    assert "Your record: 26 games, won 12, drew 4, lost 10" in text
    assert "Your record: 0 games" in text
    assert page.locator("script").count() == 0
    assert page.problems == []


def test_the_sheet_prints_on_at_most_two_a4_pages(page, sheet_server):
    page.goto(sheet_server + "/sheet")
    page.get_by_role("heading", name="Before-game sheet").wait_for()
    pdf = page.pdf(format="A4", print_background=False)
    pages = len(re.findall(rb"/Type\s*/Page(?![s\w])", pdf))
    assert 1 <= pages <= 2, pages
    page.emulate_media(media="print")
    assert page.evaluate("getComputedStyle(document.body).color") == "rgb(0, 0, 0)"
    assert page.evaluate("getComputedStyle(document.body).backgroundColor") in ("rgb(255, 255, 255)", "rgba(0, 0, 0, 0)")
    assert page.locator(".back").is_hidden()
