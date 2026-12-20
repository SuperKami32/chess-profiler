"""A whole practice session in a real browser, from the home page to the end screen.

The server runs on a free local port with a saved three-item session: a warm-up with a
pawn promotion, a position that asks the safety question, and a finish. The browser
may only ever talk to that server.
"""

import threading
from dataclasses import asdict
from datetime import date

import pytest
from werkzeug.serving import make_server

from src.trainer import runner
from src.trainer.app import TrainerState, create_app
from src.trainer.session import Lesson
from src.trainer.store import Store
from tests.trainer_helpers import make_drill

sync_api = pytest.importorskip("playwright.sync_api")

pytestmark = pytest.mark.engine

DAY = date(2026, 12, 20)
PROMOTE_AND_MATE = "7k/5P2/6K1/8/8/8/8/8 w - - 0 1"  # f8=Q is checkmate
FREE_QUEEN = "4k3/8/8/3q4/8/8/8/3QK3 w - - 0 1"  # Qxd5 wins the queen
TWO_ROOKS = "7k/8/6K1/8/8/8/8/R5R1 w - - 0 1"  # Ra8 is checkmate
CASTLING = "r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1"
EN_PASSANT = "4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1"  # exd6 en passant


def serve(store, sf):
    state = TrainerState(
        today=lambda: DAY, new_games=3,
        lessons=[Lesson("see", "Look at every check and capture", "missed mate in one: 2 times"),
                 Lesson("safe", "Keep pieces safe", "lost a knight: game of Dec 19, move 12")],
    )
    http = make_server("127.0.0.1", 0, create_app(store, sf, "tester", state), threaded=True)
    thread = threading.Thread(target=http.serve_forever, daemon=True)
    thread.start()
    return http, thread


def save_session(store, drills):
    """Save today's session made of (drill, stage, safety question) triples."""
    store.add_drills([d for d, _, _ in drills])
    items = [{"stage": stage, "safety": safety, "drill": asdict(d)} for d, stage, safety in drills]
    store.save_session({
        "day": DAY.isoformat(), "items": items, "message": None, "safety_slot": 0, "index": 0,
        "version": 1, "results": [], "stopped": False, "done": False,
        "state": runner.new_state(items[0]),
    })


@pytest.fixture
def server(tmp_path, sf):
    """A server with today's session saved: three items the test knows."""
    store = Store(tmp_path / "trainer.db")
    save_session(store, [
        (make_drill(PROMOTE_AND_MATE, "f7f8q", mate_in=1), "warmup", False),
        (make_drill(FREE_QUEEN, "d1d5", point="win_piece"), "main", True),
        (make_drill(TWO_ROOKS, "a1a8", mate_in=1, kind="finish"), "finish", False),
    ])
    http, thread = serve(store, sf)
    yield f"http://127.0.0.1:{http.server_port}"
    http.shutdown()
    thread.join()
    store.close()


@pytest.fixture
def special_moves_server(tmp_path, sf):
    """Two quiet positions where any sensible move passes: one to castle in, one for en passant."""
    store = Store(tmp_path / "trainer.db")
    save_session(store, [
        (make_drill(CASTLING, "e1g1", kind="quiet"), "main", False),
        (make_drill(EN_PASSANT, "e5d6", kind="quiet"), "main", False),
    ])
    http, thread = serve(store, sf)
    yield f"http://127.0.0.1:{http.server_port}"
    http.shutdown()
    thread.join()
    store.close()


ROOKS_FINISH = "4k3/8/8/8/8/8/8/R3K2R w - - 0 1"


@pytest.fixture
def safety_server(tmp_path, sf):
    """One position that asks the safety question; Kf1 hangs the queen to Qxd1+."""
    store = Store(tmp_path / "trainer.db")
    save_session(store, [(make_drill(FREE_QUEEN, "d1d5", point="win_piece"), "main", True)])
    http, thread = serve(store, sf)
    yield f"http://127.0.0.1:{http.server_port}"
    http.shutdown()
    thread.join()
    store.close()


@pytest.fixture
def finish_server(tmp_path, sf):
    store = Store(tmp_path / "trainer.db")
    save_session(store, [(make_drill(ROOKS_FINISH, "a1a7", kind="finish", line=["a1a7"]), "finish", False)])
    http, thread = serve(store, sf)
    yield f"http://127.0.0.1:{http.server_port}"
    http.shutdown()
    thread.join()
    store.close()


@pytest.fixture
def empty_server(tmp_path, sf):
    """A server with no games: starting builds a session of basic checkmates."""
    store = Store(tmp_path / "trainer.db")
    http, thread = serve(store, sf)
    yield f"http://127.0.0.1:{http.server_port}"
    http.shutdown()
    thread.join()
    store.close()


@pytest.fixture
def page():
    with sync_api.sync_playwright() as pw:
        try:
            browser = pw.chromium.launch()
        except sync_api.Error as e:
            pytest.skip(f"No Chromium for Playwright: {e}")
        context = browser.new_context(viewport={"width": 390, "height": 800})
        page = context.new_page()
        page.requests, page.problems = [], []
        page.on("request", lambda r: page.requests.append(r.url))
        page.on("pageerror", lambda e: page.problems.append(str(e)))
        page.on("console", lambda m: m.type == "error" and page.problems.append(m.text))
        yield page
        browser.close()


def square_point(page, square, white_below=True):
    """The page position of the middle of a square of the board."""
    box = page.locator("#board svg.cm-chessboard").bounding_box()
    size = box["width"] / 8
    file, rank = "abcdefgh".index(square[0]), int(square[1]) - 1
    col, row = (file, 7 - rank) if white_below else (7 - file, rank)
    return box["x"] + (col + 0.5) * size, box["y"] + (row + 0.5) * size


def click_square(page, square):
    x, y = square_point(page, square)
    page.mouse.click(x, y)


def drag(page, start, end):
    x1, y1 = square_point(page, start)
    x2, y2 = square_point(page, end)
    page.mouse.move(x1, y1)
    page.mouse.down()
    page.mouse.move((x1 + x2) / 2, (y1 + y2) / 2, steps=4)
    page.mouse.move(x2, y2, steps=4)
    page.mouse.up()


def wait_message(page, text):
    page.locator("#message", has_text=text).wait_for()


def message(page):
    return page.locator("#message").inner_text()


def test_full_session(page, server):
    page.goto(server)
    page.get_by_role("heading", name="Today").wait_for()
    assert "3 new games" in page.locator("#home").inner_text()
    lessons = page.locator("#lessons li")
    assert lessons.count() == 2 and "Look at every check" in lessons.first.inner_text()
    assert "position 1 of 3" in page.locator("#home").inner_text()
    page.get_by_role("button", name="Continue practice").click()

    # Item 1: a promotion by two clicks and the piece dialog
    page.locator("#board[data-fen]").wait_for()
    assert "1 of 3" in page.locator("#progress").inner_text()
    assert page.locator("#board").get_attribute("data-fen").startswith("7k/5P2/6K1")
    click_square(page, "f7")
    click_square(page, "f8")
    page.locator('.promotion-dialog-button-group[data-piece="wq"]').wait_for()
    page.locator('.promotion-dialog-button-group[data-piece="wq"] rect').click()
    wait_message(page, "checkmate")
    assert page.locator("#board").get_attribute("data-fen").startswith("5Q1k/")
    page.get_by_role("button", name="Next").click()

    # Item 2: a refresh in the middle of it brings the same item and board back
    page.get_by_text("2 of 3").wait_for()
    fen = page.locator("#board").get_attribute("data-fen")
    page.reload()
    page.get_by_text("2 of 3").wait_for()
    page.locator("#board[data-fen]").wait_for()
    assert page.locator("#board").get_attribute("data-fen") == fen

    # the safety question comes before the move is played; answer it and keep the move
    drag(page, "d1", "d5")
    page.get_by_role("button", name="None").wait_for()
    assert "most dangerous" in message(page)
    assert page.get_by_role("button", name="Show answer").count() == 0
    page.get_by_role("button", name="None").click()
    page.get_by_role("button", name="Keep Qxd5").click()
    page.get_by_role("button", name="Next").wait_for()
    assert "Good move" in message(page) or "wins" in message(page)
    page.get_by_role("button", name="Next").click()

    # Item 3: the typed-move box, for keyboard use
    page.get_by_text("3 of 3").wait_for()
    page.get_by_text("Type a move").click()
    page.get_by_label("Your move").fill("Ra8#")
    page.keyboard.press("Enter")
    wait_message(page, "checkmate")
    page.get_by_role("button", name="Finish").click()

    # End screen
    page.get_by_role("heading", name="That is the session").wait_for()
    end = page.locator("#end").inner_text()
    assert "Look at every check" in end and "Before every move" in end and "tomorrow" in end
    page.get_by_role("button", name="Back to start").click()
    page.get_by_role("heading", name="Today").wait_for()
    assert "done" in page.locator("#home").inner_text().lower()

    outside = [u for u in page.requests if not u.startswith(server)]
    assert outside == []
    assert page.problems == []


def test_start_builds_a_session_of_basic_mates(page, empty_server):
    page.goto(empty_server)
    page.get_by_role("button", name="Start today's practice").click()
    page.locator("#board[data-fen]").wait_for()
    assert "1 of 3" in page.locator("#progress").inner_text()
    assert page.locator("#card li").count() > 0  # a basic mate opens with its method card
    assert "no practice positions" in page.locator("#drill").inner_text()  # the plain message is shown
    page.get_by_role("button", name="Hide method").click()
    page.locator("#card").wait_for(state="hidden")
    page.get_by_role("button", name="Chess trainer").click()
    page.get_by_role("heading", name="Today").wait_for()
    assert "no practice positions" in page.locator("#home").inner_text()


def test_illegal_move_is_refused_and_server_error_shows_retry(page, server):
    page.goto(server)
    page.get_by_role("button", name="Continue practice").click()
    page.locator("#board[data-fen]").wait_for()
    drag(page, "f7", "f6")  # a pawn cannot step backwards: the board snaps back
    assert page.locator("#board").get_attribute("data-fen").startswith("7k/5P2/6K1")

    page.route("**/api/session/act", lambda route: route.abort())
    page.get_by_text("Type a move").click()
    page.get_by_label("Your move").fill("f8q")
    page.keyboard.press("Enter")
    page.locator("#error", has_text="Could not reach the trainer").wait_for()
    assert page.locator("#board").get_attribute("data-fen").startswith("7k/5P2/6K1")
    page.unroute("**/api/session/act")
    page.get_by_role("button", name="Try again").click()
    wait_message(page, "checkmate")


def test_castling_and_en_passant_are_playable(page, special_moves_server):
    page.goto(special_moves_server)
    page.get_by_role("button", name="Continue practice").click()
    page.locator("#board[data-fen]").wait_for()
    drag(page, "e1", "g1")  # the king moves; the page must move the rook too
    wait_message(page, "Good")
    page.locator('#board .pieces g[data-square="f1"][data-piece="wr"]').wait_for()  # the rook is drawn too
    page.locator('#board .pieces g[data-square="h1"]').wait_for(state="detached")
    page.get_by_role("button", name="Next").click()

    page.get_by_text("2 of 2").wait_for()
    click_square(page, "e5")  # the same move by two clicks
    click_square(page, "d6")
    wait_message(page, "Good")
    page.locator('#board .pieces g[data-square="d6"][data-piece="wp"]').wait_for()
    page.locator('#board .pieces g[data-square="d5"]').wait_for(state="detached")  # the captured pawn is gone


def start_safety(page, url):
    page.goto(url)
    page.get_by_role("button", name="Continue practice").click()
    page.locator("#board[data-fen]").wait_for()
    drag(page, "e1", "f1")  # leaves the queen to be taken with check
    page.get_by_role("button", name="None").wait_for()
    assert "most dangerous" in message(page)


def test_safety_question_is_answered_by_dragging_the_reply(page, safety_server):
    start_safety(page, safety_server)
    drag(page, "d5", "d1")
    wait_message(page, "Right.")
    assert "Qxd1+" in message(page)
    assert page.problems == []


def test_safety_question_is_answered_by_typing_the_reply(page, safety_server):
    start_safety(page, safety_server)
    page.get_by_text("Type a move").click()
    page.locator("#typed-input").fill("Qxd1+")
    page.keyboard.press("Enter")
    wait_message(page, "Right.")
    assert "Qxd1+" in message(page)


def home_json(**changes):
    stats = lambda m, w: {  # noqa: E731
        "mate_one": {"hits": m[0], "chances": m[1], "text": f"{m[0]} of {m[1]}"},
        "won_from_five": {"hits": w[0], "chances": w[1], "text": f"{w[0]} of {w[1]} ({w[0] * 100 // max(w[1], 1)}%)"},
        "big_mistakes": {"count": 0, "games": 0}, "median_seconds_critical": None,
        "median_seconds_quiet": None,
    }
    home = {
        "new_games": 0, "notices": [], "lessons": [],
        "session": {"state": "start", "index": 0, "total": 0, "message": None},
        "counts": {"skills": {}, "safety": {"answers": 0, "correct": 0}},
        "progress": {"baseline": stats((1, 3), (80, 116)), "since": stats((0, 0), (5, 12)),
                     "total": stats((1, 3), (85, 124)), "months": {}},
    }
    home.update(changes)
    return home


def test_progress_chooses_since_or_total_per_measure(page, server):
    page.route("**/api/home", lambda route: route.fulfill(json=home_json()))
    page.goto(server)
    page.get_by_role("heading", name="Today").wait_for()
    text = page.locator("#progress-home").inner_text()
    assert "5 of 12" in text  # won games since training began, with no mate in one yet
    assert "85 of 124" not in text
    assert "all games so far" in text  # the mate in one fallback says what it is
    assert "1 of 3" in text


def test_home_server_error_offers_a_retry(page, server):
    page.route("**/api/home", lambda route: route.fulfill(status=500, body="<h1>oops</h1>", content_type="text/html"))
    page.goto(server)
    page.get_by_role("button", name="Try again").wait_for()
    assert page.locator("#main").inner_text().strip() != "Try again"
    page.unroute("**/api/home")
    page.get_by_role("button", name="Try again").click()
    page.get_by_role("heading", name="Today").wait_for()
    page.get_by_role("button", name="Continue practice").wait_for()


def test_home_network_error_offers_a_retry(page, server):
    page.route("**/api/home", lambda route: route.abort())
    page.goto(server)
    page.get_by_role("button", name="Try again").wait_for()
    page.unroute("**/api/home")
    page.get_by_role("button", name="Try again").click()
    page.get_by_role("button", name="Continue practice").wait_for()


def test_engine_reply_is_announced_in_words(page, finish_server):
    page.goto(finish_server)
    page.get_by_role("button", name="Continue practice").click()
    page.locator("#board[data-fen]").wait_for()
    page.get_by_text("Type a move").click()
    page.get_by_label("Your move").fill("Ra7")
    page.keyboard.press("Enter")
    page.locator("#announcer", has_text="The other side played").wait_for()
    assert "king e8 to" in page.locator("#announcer").inner_text()


def test_promotion_dialog_blocks_the_panel_buttons(page, server):
    page.goto(server)
    page.get_by_role("button", name="Continue practice").click()
    page.locator("#board[data-fen]").wait_for()
    drag(page, "f7", "f8")
    page.locator('.promotion-dialog-button-group[data-piece="wq"]').wait_for()
    assert page.get_by_role("button", name="Show answer").is_disabled()
    page.keyboard.press("Escape")
    page.locator('.promotion-dialog-button-group[data-piece="wq"]').wait_for(state="detached")
    assert page.get_by_role("button", name="Show answer").is_enabled()


@pytest.mark.parametrize("how", ["finish", "abort"])
def test_going_home_while_a_request_runs_stays_home(page, server, how):
    page.goto(server)
    page.get_by_role("button", name="Continue practice").click()
    page.locator("#board[data-fen]").wait_for()
    held = []
    page.route("**/api/session/act", lambda route: held.append(route))
    page.get_by_role("button", name="Hint").click()
    for _ in range(50):
        if held:
            break
        page.wait_for_timeout(100)
    assert held
    page.get_by_role("button", name="Chess trainer").click()
    page.get_by_role("heading", name="Today").wait_for()
    held[0].continue_() if how == "finish" else held[0].abort()
    page.wait_for_timeout(600)
    assert page.locator("#home").is_visible() and page.locator("#drill").is_hidden()
    assert [p for p in page.problems if "Failed to load resource" not in p] == []  # the abort is logged


def test_keyboard_focus_stays_in_the_panel_after_a_button(page, server):
    page.goto(server)
    page.get_by_role("button", name="Continue practice").click()
    page.locator("#board[data-fen]").wait_for()
    page.get_by_role("button", name="Hint").focus()
    page.keyboard.press("Enter")
    page.locator("#message", has_text="Checking").wait_for(state="detached")
    page.wait_for_timeout(200)
    assert page.evaluate("document.activeElement.closest('#actions') !== null")


def test_a_finish_can_be_skipped_for_today(page, finish_server):
    page.goto(finish_server)
    page.get_by_role("button", name="Continue practice").click()
    page.locator("#board[data-fen]").wait_for()
    assert page.get_by_role("button", name="Stop for now").is_visible()
    page.get_by_role("button", name="Skip for today").click()
    page.get_by_role("heading", name="That is the session").wait_for()
    assert page.problems == []


def test_the_held_move_is_named_on_the_keep_button(page, safety_server):
    start_safety(page, safety_server)
    page.get_by_role("button", name="None").click()
    page.get_by_role("button", name="Keep Kf1").wait_for()
    assert "Keep Kf1" in message(page)


def test_progress_shows_mistakes_thinking_time_and_months(page, server):
    full = home_json()
    for key in ("baseline", "since", "total"):
        full["progress"][key]["big_mistakes"] = {"count": 12, "games": 6}
        full["progress"][key]["median_seconds_critical"] = 5.7
        full["progress"][key]["median_seconds_quiet"] = 5.9
    full["progress"]["months"] = {"2026-11": full["progress"]["total"]}
    full["counts"]["safety"] = {"answers": 4, "correct": 3, "bad_moves": 2, "corrected": 1}
    full["counts"]["replay"] = {"replays": 3, "repeated": 2, "fixed": 1}
    page.route("**/api/home", lambda route: route.fulfill(json=full))
    page.goto(server)
    page.get_by_role("heading", name="Today").wait_for()
    text = page.locator("#progress-home").inner_text()
    assert "2.0 a game (12 in 6 games)" in text
    assert "6 seconds on key moves, 6 seconds on quiet ones" in text
    assert "1 of 2" in text  # bad moves changed, and repeated mistakes fixed
    assert page.locator("#months").is_visible()
    page.get_by_text("Month by month").click()
    assert "2026-11:" in page.locator("#months-list").inner_text()
