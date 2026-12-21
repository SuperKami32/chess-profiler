"""The idea map, a lesson with try-your-own-move, and each of the three tests in a real browser.

The server runs on a free local port with a temporary database and the real Stockfish. The browser may only
ever talk to that server, and no answer may be in a page before the server has judged the move.
"""

import random
import threading
from datetime import date, timedelta

import chess
import chess.engine
import pytest
from werkzeug.serving import make_server

from src.trainer.app import TrainerState, create_app
from src.trainer.ideas import BY_KEY, load_puzzles, mastery
from src.trainer.judge import judge_free_move
from src.trainer.store import Store

sync_api = pytest.importorskip("playwright.sync_api")
from tests.e2e.test_session import page  # noqa: E402,F401  (the browser fixture)

pytestmark = pytest.mark.engine

DAY = date(2026, 12, 20)
KEY = "loose_pieces"
IDEA = BY_KEY[KEY]


class Clock:
    def __init__(self):
        self.value = 5000.0

    def __call__(self):
        return self.value


def start_server(store, sf, clock):
    state = TrainerState(today=lambda: DAY, rng=random.Random(3), clock=clock)
    http = make_server("127.0.0.1", 0, create_app(store, sf, "tester", state), threaded=True)
    thread = threading.Thread(target=http.serve_forever, daemon=True)
    thread.start()
    return http, thread


def make_server_fixture(tmp_path, sf, **state):
    store = Store(tmp_path / "trainer.db")
    clock = Clock()
    if state:
        row = mastery.start(None, KEY, DAY)
        row.update(state)
        read = {"idea": KEY, "test": "lesson", "kind": "learn", "day": DAY.isoformat(), "score": 0, "out_of": 0,
                "passed": True, "way": "A"}
        store.save_idea_progress(states=[row], attempts=[read] if row.get("ways_used") else [])
    http, thread = start_server(store, sf, clock)
    return store, http, thread, clock


@pytest.fixture
def fresh_server(tmp_path, sf):
    store, http, thread, clock = make_server_fixture(tmp_path, sf)
    yield f"http://127.0.0.1:{http.server_port}"
    http.shutdown()
    thread.join()
    store.close()


@pytest.fixture
def know_server(tmp_path, sf):
    store, http, thread, clock = make_server_fixture(tmp_path, sf, phase="know", ways_used=["A"])
    yield f"http://127.0.0.1:{http.server_port}"
    http.shutdown()
    thread.join()
    store.close()


@pytest.fixture
def explain_server(tmp_path, sf):
    store, http, thread, clock = make_server_fixture(tmp_path, sf, phase="explain", know_ok=1, ways_used=["A"])
    yield f"http://127.0.0.1:{http.server_port}"
    http.shutdown()
    thread.join()
    store.close()


@pytest.fixture
def spot_server(tmp_path, sf):
    store, http, thread, clock = make_server_fixture(tmp_path, sf, phase="spot", know_ok=1, explain_ok=1, ways_used=["A"])
    http.clock = clock
    yield f"http://127.0.0.1:{http.server_port}", clock
    http.shutdown()
    thread.join()
    store.close()


@pytest.fixture(autouse=True)
def no_console_warnings(page):
    """The page must not log warnings either (the board library warns about a turn queued twice and about
    a piece removed twice)."""
    warnings = []
    page.on("console", lambda m: m.type == "warning" and warnings.append(m.text))
    yield
    assert warnings == []


# --- Board helpers (the idea board is its own element) ---

def square_point(page, square, white_below=True):
    box = page.locator("#idea-board svg.cm-chessboard").bounding_box()
    size = box["width"] / 8
    file, rank = "abcdefgh".index(square[0]), int(square[1]) - 1
    col, row = (file, 7 - rank) if white_below else (7 - file, rank)
    return box["x"] + (col + 0.5) * size, box["y"] + (row + 0.5) * size


def drag_move(page, uci):
    """Play a move on the idea board with two clicks (the piece, then its square)."""
    page.locator('#idea-board[data-input="on"]').wait_for()   # the board has settled and takes moves
    below = page.locator("#idea-board").get_attribute("data-fen").split(" ")[1] == "w"
    # The orientation follows the side the view tells us to play; read it from the board's label.
    label = page.locator("#idea-board").get_attribute("aria-label") or ""
    white_below = "white at the bottom" in label
    x1, y1 = square_point(page, uci[:2], white_below)
    x2, y2 = square_point(page, uci[2:4], white_below)
    page.mouse.click(x1, y1)                                 # two clicks: pick the piece, then its square
    page.mouse.click(x2, y2)
    if len(uci) == 5:                                        # a promotion: choose the piece in the dialog
        colour = "w" if below else "b"
        page.locator(f'.promotion-dialog-button-group[data-piece="{colour}{uci[4]}"] rect').click()
    return below


def fen_head(fen):
    return " ".join(fen.split(" ")[:4])


def board_fen(page):
    return page.locator("#idea-board").get_attribute("data-fen")


def message(page):
    return page.locator("#idea-message").inner_text()


def wait_message(page, text):
    page.locator("#idea-message", has_text=text).wait_for()


def click_button(page, name):
    page.locator(f'#idea-actions button[data-action="{name}"]').click()


def no_outside_requests(page, base):
    assert all(url.startswith(base) or url.startswith("data:") for url in page.requests), page.requests
    assert page.problems == []


# --- The map ---


def test_the_map_lists_seven_ideas_and_starting_one_opens_its_lesson(page, fresh_server):
    page.goto(fresh_server + "/#/ideas")
    rows = page.locator("#ideas-list li.idea-row")
    rows.nth(6).wait_for()
    assert rows.count() == 7
    assert "1. Loose pieces" in rows.first.inner_text() and "not started" in rows.first.inner_text()
    rows.first.locator('button[data-action="start"]').click()
    page.locator("#idea-progress", has_text="Loose pieces").wait_for()
    assert page.url.endswith("#/block")
    page.goto(fresh_server + "/#/ideas")
    row = page.locator("#ideas-list li.idea-row").first
    row.locator(".chip", has_text="learning").wait_for()
    assert row.locator('button[data-action="continue"]').count() == 1
    assert row.get_by_role("button", name="Read lesson A").count() == 0      # not read yet
    no_outside_requests(page, fresh_server)


def test_a_lesson_that_was_read_can_be_read_again_from_the_map(page, know_server):
    page.goto(know_server + "/#/ideas")
    page.get_by_role("button", name="Read lesson A").click()
    page.locator("#idea-claims .claim").first.wait_for()                       # the intro has no board
    assert page.url.endswith("#/idea/loose_pieces/lesson/A")
    click_button(page, "next")
    page.locator("#idea-board[data-fen]").wait_for()
    page.reload()                                                              # the address brings the lesson back
    page.locator("#idea-claims .claim").first.wait_for()
    no_outside_requests(page, know_server)


def test_the_home_card_starts_the_block_and_a_refresh_keeps_the_place(page, fresh_server):
    page.goto(fresh_server)
    page.locator("#idea-card-start").click()
    page.locator("#idea-prompt").wait_for()
    first = page.locator("#idea-prompt").inner_text()
    page.reload()
    page.locator("#idea-prompt", has_text=first).wait_for()
    assert page.url.endswith("#/block")
    no_outside_requests(page, fresh_server)


# --- A lesson with try-your-own-move ---

def test_a_lesson_steps_through_and_try_your_own_move_judges_the_move(page, fresh_server):
    page.goto(fresh_server + "/#/ideas")
    page.locator('#ideas-list li.idea-row button[data-action="start"]').first.click()
    page.locator("#idea-actions").wait_for()
    for _ in range(40):                                    # step through to the first position that offers a try
        if page.locator('#idea-actions button[data-action="try"]').count():
            break
        click_button(page, "next")
        page.wait_for_timeout(80)
    page.locator('#idea-actions button[data-action="try"]').click()
    page.locator('#idea-actions button[data-action="try_back"]').wait_for()
    board = chess.Board(board_fen(page))
    move = next(m for m in board.legal_moves if not m.promotion)
    drag_move(page, move.uci())
    page.locator("#idea-message", has_text="Holds").or_(page.locator("#idea-message", has_text="Breaks")).wait_for(timeout=20000)
    assert len(message(page)) > 20
    page.locator('#idea-actions button[data-action="try_back"]').click()
    page.locator('#idea-actions button[data-action="try"]').wait_for()
    no_outside_requests(page, fresh_server)


# --- One page through every board change ---

def read_to_know(page):
    """Click through the lesson until the first Know item is on the page."""
    for _ in range(120):
        if page.locator("#idea-options button").count():
            return
        for name in ("next", "continue"):
            if page.locator(f'#idea-actions button[data-action="{name}"]').count():
                click_button(page, name)
                break
        page.wait_for_timeout(60)
    raise AssertionError("the Know test did not start")


def test_one_page_through_lesson_know_with_and_without_a_board_logs_no_warning(page, fresh_server):
    """The board is hidden for a rule item and shown again for a position, in the same page: the board library
    must not be asked to animate while it is hidden (the autouse guard fails the test on any warning)."""
    page.goto(fresh_server)
    page.locator("#idea-card-start").click()
    read_to_know(page)
    boards = set()
    for n in range(5):
        page.locator("#idea-progress", has_text=f"Know {n + 1} of 5").wait_for()
        page.wait_for_timeout(150)                         # the view is drawn a moment after the label
        boards.add(page.locator("#idea-board-wrap").is_visible())
        page.locator("#idea-options button").first.click()
        page.locator("#idea-why").wait_for()
        click_button(page, "next")
    page.locator("#idea-result h2", has_text="of 5").wait_for()
    page.wait_for_timeout(300)
    assert boards == {True, False}                         # the test would prove nothing without both


def test_one_page_from_the_explain_result_to_spot_logs_no_warning(page, explain_server):
    """Explain, its result screen (no board), then Spot (a board again), all in one page."""
    page.goto(explain_server)
    page.locator("#idea-card-start").click()
    page.locator("#idea-board[data-fen]").wait_for()
    for n in range(5):
        page.locator("#idea-progress", has_text=f"Explain {n + 1} of 5").wait_for()
        play_explain_item(page)
        wait_message(page, "That proves it")
        click_button(page, "next")
    page.locator("#idea-result h2", has_text="of 5").wait_for()
    click_button(page, "continue")
    page.locator("#idea-progress", has_text="Spot 1 of 10").wait_for()
    page.locator("#idea-clock").wait_for()
    page.locator('#idea-board[data-input="on"]').wait_for()
    puzzle = find_puzzle(board_fen(page))
    drag_move(page, puzzle.first)
    wait_message(page, "Right")


# --- Know ---

def find_know(prompt, texts):
    for item in IDEA.know:
        if item.question == prompt and {o.text for o in item.options} == set(texts):
            return item
    raise AssertionError(f"no Know item for {prompt!r}")


def test_a_know_test_to_the_result(page, know_server):
    page.goto(know_server)
    page.locator("#idea-card-start").click()
    for n in range(5):
        page.locator("#idea-progress", has_text=f"Know {n + 1} of 5").wait_for()
        texts = page.locator("#idea-options button").all_inner_texts()
        prompt = page.locator("#idea-prompt").inner_text()
        item = find_know(prompt, [t[2:].strip() for t in texts])
        assert page.locator("#idea-why").is_hidden()           # nothing about the answer yet
        right = next(o.text for o in item.options if o.right)
        button = next(b for b in page.locator("#idea-options button").all() if b.inner_text()[2:].strip() == right)
        button.click()
        page.locator("#idea-options button.right").wait_for()
        assert page.locator("#idea-why").is_visible() and message(page) == "Right."
        click_button(page, "next")
    page.locator("#idea-result h2", has_text="5 of 5: Passed").wait_for()
    assert "Explain" in page.locator("#idea-result").inner_text() or page.locator("#idea-done").count()
    no_outside_requests(page, know_server)


def test_a_wrong_know_answer_shows_why_it_is_wrong_and_the_right_one(page, know_server):
    page.goto(know_server)
    page.locator("#idea-card-start").click()
    page.locator("#idea-options button").first.wait_for()
    prompt = page.locator("#idea-prompt").inner_text()
    texts = page.locator("#idea-options button").all_inner_texts()
    item = find_know(prompt, [t[2:].strip() for t in texts])
    wrong = next(o.text for o in item.options if not o.right)
    next(b for b in page.locator("#idea-options button").all() if b.inner_text()[2:].strip() == wrong).click()
    page.locator("#idea-options button.wrong").wait_for()
    assert message(page) == "Not this one."
    why = page.locator("#idea-why").inner_text()
    assert "Why that is wrong" in why and "The right answer" in why


# --- Explain ---

def find_explain(fen):
    for item in IDEA.explain:
        board = chess.Board(item.fen_before)
        board.push_uci(item.bad_uci)
        if fen_head(board.fen()) == fen_head(fen):
            return item
    raise AssertionError(f"no Explain item at {fen}")


def play_explain_item(page):
    """Play the stored line for the item on the board until the server says it is proved."""
    item = find_explain(board_fen(page))
    for k in range(0, len(item.line), 2):
        before = board_fen(page)
        drag_move(page, item.line[k])
        page.locator("#idea-message", has_text="That proves it").or_(
            page.locator(f'#idea-board:not([data-fen="{before}"])')).first.wait_for(timeout=30000)
        if page.locator("#idea-message", has_text="That proves it").count():
            return item
        page.wait_for_timeout(600)                           # the stored reply is played
    return item


def test_an_explain_test_is_played_to_the_proof_and_the_line_is_shown_after(page, explain_server):
    page.goto(explain_server)
    with page.expect_response(lambda r: r.url.endswith("/api/idea/block") and r.request.method == "POST") as sent:
        page.locator("#idea-card-start").click()
    started = sent.value.json()
    item = find_explain(started["fen"])
    assert "reveal" not in started and item.line[0] not in sent.value.text()           # the stored line is not sent
    page.locator("#idea-board[data-fen]").wait_for()
    assert "mistake" in page.locator("#idea-prompt").inner_text()
    assert page.locator("#idea-reveal").is_hidden()          # the line is not on the page yet
    for n in range(5):
        page.locator("#idea-progress", has_text=f"Explain {n + 1} of 5").wait_for()
        item = play_explain_item(page)
        wait_message(page, "That proves it")
        reveal = page.locator("#idea-reveal")
        reveal.wait_for()
        assert "The line" in reveal.inner_text()
        page.locator("#reveal-forward").click()
        assert "After move 1" in page.locator("#reveal-where").inner_text()
        click_button(page, "next")
    page.locator("#idea-result h2", has_text="of 5").wait_for()
    assert "Passed" in page.locator("#idea-result h2").inner_text()
    no_outside_requests(page, explain_server)


def test_a_move_that_breaks_the_proof_fails_the_item_and_shows_the_line(page, explain_server):
    page.goto(explain_server)
    page.locator("#idea-card-start").click()
    page.locator("#idea-board[data-fen]").wait_for()
    item = find_explain(board_fen(page))
    board = chess.Board(item.fen_before)
    board.push_uci(item.bad_uci)
    engine = chess.engine.SimpleEngine.popen_uci("/usr/games/stockfish")
    try:
        losing = next(m for m in board.legal_moves
                      if not m.promotion and not judge_free_move(engine, board.fen(), m.uci(), None).passed)
    finally:
        engine.quit()
    drag_move(page, losing.uci())
    wait_message(page, "broke it")
    page.locator("#idea-reveal").wait_for()
    assert "points of winning chance" in message(page)


# --- Spot ---

def find_puzzle(fen):
    return next(p for p in load_puzzles(KEY) if fen_head(p.fen) == fen_head(fen))


def test_a_spot_move_before_the_clock_ends_is_right_and_the_clock_runs(page, spot_server):
    base, clock = spot_server
    page.goto(base)
    with page.expect_response(lambda r: r.url.endswith("/api/idea/block") and r.request.method == "POST") as sent:
        page.locator("#idea-card-start").click()
    body = sent.value.text()
    puzzle = find_puzzle(sent.value.json()["fen"])
    assert puzzle.first not in body and "solution" not in body and "reveal" not in body   # the answer is not sent
    page.locator("#idea-clock").wait_for()
    assert "seconds" in page.locator("#idea-clock-text").inner_text()
    assert page.locator("#idea-options").is_hidden()
    drag_move(page, puzzle.first)
    wait_message(page, "Right, and in time.")
    no_outside_requests(page, base)


def test_a_spot_move_after_the_clock_is_a_miss_even_when_it_is_the_right_move(page, spot_server):
    base, clock = spot_server
    page.goto(base)
    page.locator("#idea-card-start").click()
    page.locator("#idea-clock").wait_for()
    puzzle = find_puzzle(board_fen(page))
    clock.value += 45                                        # the server's clock, not the page's
    drag_move(page, puzzle.first)
    wait_message(page, "Right, but too slow.")
    assert "in time" not in message(page) and page.locator("#idea-message.tone-warn").count() == 1


def test_a_whole_spot_set_to_the_result(page, spot_server):
    base, clock = spot_server
    page.goto(base)
    page.locator("#idea-card-start").click()
    for n in range(10):
        page.locator("#idea-progress", has_text=f"Spot {n + 1} of 10").wait_for()
        page.locator("#idea-clock").wait_for()
        puzzle = find_puzzle(board_fen(page))
        drag_move(page, puzzle.first)
        try:
            wait_message(page, "Right")
        except sync_api.TimeoutError:
            raise AssertionError(f"n={n} {puzzle.id} {puzzle.first} in {puzzle.fen}: the page says {message(page)!r}") from None
        click_button(page, "next")
    page.locator("#idea-result h2", has_text="10 of 10").wait_for()
    assert "Passed" in page.locator("#idea-result h2").inner_text()
    no_outside_requests(page, base)


def test_a_know_test_drawn_from_a_used_up_bank_says_that_items_repeat(page, tmp_path, sf):
    store, http, thread, clock = make_server_fixture(tmp_path, sf, phase="know", ways_used=["A"])
    recent = (DAY - timedelta(days=2)).isoformat()
    store.save_idea_progress(seen=[{"idea": KEY, "test": "know", "item": i.id, "day": recent, "shown": True,
                                    "right": True} for i in IDEA.know[2:]])
    try:
        page.goto(f"http://127.0.0.1:{http.server_port}")
        page.locator("#idea-card-start").click()
        page.locator("#idea-angle", has_text="were shown to you before").wait_for()
        assert "3 of these 5 items" in page.locator("#idea-angle").inner_text()
    finally:
        http.shutdown()
        thread.join()
        store.close()
