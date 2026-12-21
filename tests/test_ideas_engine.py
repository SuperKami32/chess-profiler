"""Engine checks of the idea content: lesson steps, Know claims, every Explain item, a sample of Spot puzzles.

Every claim the lessons make about the position is searched again here, so a change of engine or content that
breaks one shows up as a failing test. Run the full puzzle check with: pytest -m slow
"""

import json
import random
from concurrent.futures import ThreadPoolExecutor

import chess
import chess.engine
import pytest

from src.scoring import BIG_MISTAKE, MATE_SCORE, MISTAKE, PASS_TOLERANCE
from src.trainer.ideas import BY_KEY, EXPLAIN_MAX_MOVES, IDEA_KEYS, IDEAS, PUZZLE_DIR, load_puzzles, one_mover
from src.trainer.ideas import block as iblock
from tests.test_openings_cards import SEARCH_NOISE, check_losses, win_of

pytestmark = pytest.mark.engine
DEPTH = 16


@pytest.fixture(scope="module")
def sf():
    """The module's own Stockfish: these tests fill its hash, and other tests must not inherit that."""
    engine = chess.engine.SimpleEngine.popen_uci("/usr/games/stockfish")
    yield engine
    engine.quit()


def best_and_loss(engine, board, move):
    best = win_of(engine.analyse(board, chess.engine.Limit(depth=DEPTH)), board.turn)
    info = engine.analyse(board, chess.engine.Limit(depth=DEPTH), root_moves=[move])
    return best, max(0.0, best - win_of(info, board.turn))


def test_every_engine_claim_and_know_check_still_holds(sf):
    failures = []
    for idea in IDEAS:
        for claim in _claims(idea):
            for check in claim.checks:
                _, losses = check_losses(sf, check)
                for san in check.good:
                    if losses[san] > PASS_TOLERANCE + SEARCH_NOISE:
                        failures.append(f"{idea.key}: {san} should hold but loses {losses[san]:.3f} in {check.fen}")
                for san in check.bad:
                    if losses[san] < MISTAKE - SEARCH_NOISE:
                        failures.append(f"{idea.key}: {san} should break but loses {losses[san]:.3f} in {check.fen}")
    assert not failures, "\n".join(failures)


def _claims(idea):
    from src.trainer import ideas

    return ideas._claims_of(idea)


def test_every_lesson_step_has_the_strength_its_role_says(sf):
    failures = []
    for idea in IDEAS:
        for lesson in idea.lessons:
            for n, pos in enumerate(lesson.positions):
                board = chess.Board(pos.fen)
                for k, step in enumerate(pos.steps):
                    move = chess.Move.from_uci(step.uci)
                    best, loss = best_and_loss(sf, board, move)
                    where = f"{idea.key} {lesson.way}{n + 1} step {k + 1} {step.uci} ({step.role}) loses {loss:.3f}"
                    if step.role in ("good", "reply") and loss > PASS_TOLERANCE + SEARCH_NOISE:
                        failures.append(where)
                    if step.role == "bad" and loss < MISTAKE - SEARCH_NOISE:
                        failures.append(where)
                    board.push(move)
    assert not failures, "\n".join(failures)


def test_every_lesson_goal_is_reached_by_its_good_steps(sf):
    failures = []
    for idea in IDEAS:
        for lesson in idea.lessons:
            for n, pos in enumerate(lesson.positions):
                if pos.goal is None:
                    continue
                board = chess.Board(pos.fen)
                for step in pos.steps:
                    board.push_uci(step.uci)
                if pos.goal.kind == "mate" and not board.is_checkmate():
                    failures.append(f"{idea.key} {lesson.way}{n + 1}: the steps do not end in checkmate")
    assert not failures, "\n".join(failures)


def play_the_stored_line(engine, item):
    """Play the owner's moves of the stored line through the real Explain judge, as the app does.

    The replies come from the stored line (the item is on it all the way). Returns (owner moves used, problems).
    """
    cur = {"moves": [], "punisher": 0, "over": False, "passed": None, "fail": None, "reveal": None}
    used = 0
    for k, uci in enumerate(item.line):
        if k % 2 == 1:
            continue
        used += 1
        iblock._explain_move(engine, item, cur, uci)
        if cur["over"]:
            break
    if not cur["over"] or not cur["passed"]:
        return used, [f"owner move {used} ({uci}): the judge does not prove the item ({cur['fail']})"]
    if cur["moves"] != list(item.line):
        return used, ["the proof comes before the end of the stored line, or the replies played differ from it"]
    return used, []


def mistake_and_line_problems(item, engine):
    failures = []
    board = chess.Board(item.fen_before)
    best, loss = best_and_loss(engine, board, chess.Move.from_uci(item.bad_uci))
    if loss < BIG_MISTAKE - SEARCH_NOISE:
        failures.append(f"{item.id}: the bad move loses only {loss:.3f}")
    used, problems = play_the_stored_line(engine, item)
    if problems:                      # depth-16 searches differ from run to run: look once more
        used, problems = play_the_stored_line(engine, item)
    failures += [f"{item.id}: {p}" for p in problems]
    if not problems and used > min(EXPLAIN_MAX_MOVES, item.max_moves):
        failures.append(f"{item.id}: needs {used} moves, over its budget")
    return failures


def test_every_explain_item_is_a_real_mistake_and_its_line_proves_it():
    items = [item for idea in IDEAS for item in idea.explain]
    failures = [f for found in per_item_with_fresh_engines(items, mistake_and_line_problems) for f in found]
    assert not failures, "\n".join(failures)


def one_move_shortcuts(item, engine):
    """First owner moves (captures, checks, promotions: only these change the material before the reply) that
    the judge passes and that already prove an item stored with a longer line."""
    board = chess.Board(item.fen_before)
    board.push_uci(item.bad_uci)
    found = []
    for move in board.legal_moves:
        if not (board.is_capture(move) or board.gives_check(move) or move.promotion):
            continue
        cur = {"moves": [], "punisher": 0, "over": False, "passed": None, "fail": None, "reveal": None}
        iblock._explain_move(engine, item, cur, move.uci())
        if cur["over"] and cur["passed"] and cur["punisher"] == 1:
            found.append(f"{item.id}: {move.uci()} proves it with one owner move, but the stored line has more")
    return found


def test_no_item_stored_with_a_longer_line_is_proved_by_one_owner_move():
    items = [item for idea in IDEAS for item in idea.explain if not one_mover(item)]
    failures = [f for found in per_item_with_fresh_engines(items, one_move_shortcuts) for f in found]
    assert not failures, "\n".join(failures)


def play_engine_best(engine, picker, item, depth, stored_replies):
    """Play an item through the real Explain judge with the engine's own best move as the owner's move every time.

    The replies are the engine's (the item's stored line is blanked), or the stored ones while the owner is on
    the stored line. Returns the cur dict of the item.
    """
    from dataclasses import replace

    played = item if stored_replies else replace(item, line=())
    cur = {"moves": [], "punisher": 0, "over": False, "passed": None, "fail": None, "reveal": None}
    for _ in range(EXPLAIN_MAX_MOVES + 1):
        if cur["over"]:
            break
        board = iblock._explain_board(item, cur)
        n = len(cur["moves"])
        if stored_replies and n < len(item.line) and cur["moves"] == list(item.line[:n]):
            uci = item.line[n]
        else:
            uci = picker.analyse(board, chess.engine.Limit(depth=depth))["pv"][0].uci()
        iblock._explain_move(engine, played, cur, uci)
    return cur


def per_item_with_fresh_engines(items, work, engines=1):
    """Run work(item, *engines) for every item, four items at a time, each on engines of its own that are new.

    A fresh single-thread Stockfish searches the same way every time, so a result depends on the item alone,
    not on what the engine searched before (a warm hash made borderline items pass or fail from run to run).
    """
    def one(item):
        started = [chess.engine.SimpleEngine.popen_uci("/usr/games/stockfish") for _ in range(engines)]
        try:
            return work(item, *started)
        finally:
            for e in started:
                e.quit()

    with ThreadPoolExecutor(4) as pool:
        return list(pool.map(one, items))


def drive_all(items, depth, stored_replies):
    """Every item played with the engine's best owner moves. Returns the failures."""
    def play(item, judge, picker):
        cur = play_engine_best(judge, picker, item, depth, stored_replies)
        return None if cur["passed"] else f"{item.id}: not proved ({cur['fail']}) after {cur['moves']}"

    return [f for f in per_item_with_fresh_engines(items, play, engines=2) if f]


@pytest.mark.parametrize("key", IDEA_KEYS)
def test_an_owner_who_plays_the_engines_best_move_every_time_is_always_proved_in_the_moves_allowed(key):
    """The proof must not depend on the stored line: best moves, the engine's replies, and the stored replies."""
    items = BY_KEY[key].explain
    failures = drive_all(items, 16, stored_replies=False) + drive_all(items, 16, stored_replies=True)
    assert not failures, "\n".join(failures)


@pytest.mark.slow
@pytest.mark.parametrize("key", IDEA_KEYS)
def test_the_same_with_the_owners_moves_searched_to_depth_20(key):
    items = BY_KEY[key].explain
    failures = drive_all(items, 20, stored_replies=False) + drive_all(items, 20, stored_replies=True)
    assert not failures, "\n".join(failures)


STORED_REPLY_SLACK_CP = 15   # a stored defender reply may be this much worse than the best defence (depth 20: ties only)
HOPELESS_CP = -3000   # the defender is lost whatever it plays (a forced mate, or a won ending): its best reply is horizon noise


def defence_problems(engine, item, depth=DEPTH):
    """The stored defender replies of an item's line that are clearly not the best defence (centipawns, not
    the clamped win chance, so a reply that walks into mate is seen even when the position is lost anyway)."""
    board = chess.Board(item.fen_before)
    board.push_uci(item.bad_uci)
    out = []
    for k, uci in enumerate(item.line):
        side = board.turn
        move = chess.Move.from_uci(uci)
        if k % 2 == 1:
            # one search for the best lines and the stored reply, so that both have the same noise (long mates
            # in a lost position differ by a few plies from one search to the next)
            infos = engine.analyse(board, chess.engine.Limit(depth=depth), multipv=5)
            scores = {i["pv"][0]: i["score"].pov(side).score(mate_score=MATE_SCORE) for i in infos if i.get("pv")}
            best_cp = max(scores.values())
            if best_cp <= HOPELESS_CP:
                board.push(move)
                continue
            if move in scores:
                my_cp = scores[move]
            else:
                mine = engine.analyse(board, chess.engine.Limit(depth=depth), root_moves=[move])["score"].pov(side)
                my_cp = mine.score(mate_score=MATE_SCORE)
            if best_cp - my_cp > STORED_REPLY_SLACK_CP:
                out.append(f"{item.id}: reply {uci} is {best_cp - my_cp} points worse than the best defence")
        board.push(move)
    return out


def stored_reply_problems(item, engine):
    problems = [""]
    for depth in (DEPTH, 20, 26):     # a close call is searched again, deeper
        problems = defence_problems(engine, item, depth)
        if not problems:
            break
    return problems


def test_every_stored_defender_reply_is_close_to_the_best_defence():
    items = [item for idea in IDEAS for item in idea.explain]
    failures = [p for found in per_item_with_fresh_engines(items, stored_reply_problems) for p in found]
    assert not failures, "\n".join(failures)


def threat_class(engine, board):
    """What threatens the side to move, as the king_safety file was made: in check, a mate threat (the opponent mates in
    5 or less if it passes), or a king attack (its best line starts with a check that does not take a piece worth 3 or
    more, needs two or more checks and nets 3 points or more). A plain capture of an attacked queen or rook that happens
    to give check is not a king attack."""
    from src.trainer.drills import material_balance, settle

    if board.is_check():
        return "in check"
    passed = board.copy(stack=False)
    passed.push(chess.Move.null())
    info = engine.analyse(passed, chess.engine.Limit(depth=20))     # deeper than the Spot check: a mate in 5 is borderline at 16
    mate = info["score"].pov(passed.turn).mate()
    line = info.get("pv") or []
    if mate is not None and 0 < mate <= 5:
        return "mate threat"
    if not line or not passed.gives_check(line[0]):
        return None
    taken = passed.piece_at(line[0].to_square)
    if taken is not None and taken.piece_type in (chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN):
        return None
    settled = settle(passed, [m.uci() for m in line])
    if not settled:
        return None
    end, plies = settled
    if material_balance(end, passed.turn) - material_balance(passed, passed.turn) < 3:
        return None
    replay, checks = passed.copy(stack=False), 0
    for k, move in enumerate(line[:plies]):
        checks += k % 2 == 0 and replay.gives_check(move)
        replay.push(move)
    return "king attack" if checks >= 2 else None


def test_the_first_king_safety_puzzles_and_a_sample_are_real_threats_to_the_own_king(sf):
    raw = sorted(json.loads((PUZZLE_DIR / "king_safety.json").read_text())["puzzles"], key=lambda p: (p["rating"], p["id"]))
    sample = raw[:30] + random.Random(20261221).sample(raw[30:], 20)        # the sets the Spot test draws first, and others
    fresh = chess.engine.SimpleEngine.popen_uci("/usr/games/stockfish")     # a miss is looked at again with a cold hash
    try:
        wrong = []
        for p in sample:
            board = chess.Board(p["fen"])
            if threat_class(sf, board) != p["threat"] and threat_class(fresh, board) != p["threat"]:
                wrong.append(f"{p['id']}: {p['threat']} but {threat_class(fresh, board)}")
    finally:
        fresh.quit()
    assert len(wrong) <= 2, "\n".join(wrong)                                  # a depth-16 search may flip a borderline puzzle


def top_move_ok(engine, p):
    """True when the stored first move is as good as the engine's best (a miss is searched again, deeper)."""
    board = chess.Board(p.fen)
    for depth in (DEPTH, 22):
        top = engine.analyse(board, chess.engine.Limit(depth=depth))
        if top.get("pv") and top["pv"][0].uci() == p.first:    # the engine's own choice is best, whatever the two searches' noise
            return True, None
        best = win_of(top, board.turn)
        first = engine.analyse(board, chess.engine.Limit(depth=depth), root_moves=[chess.Move.from_uci(p.first)])
        if best - win_of(first, board.turn) <= SEARCH_NOISE:
            return True, None
    return False, None


@pytest.mark.parametrize("key", IDEA_KEYS)
def test_a_sample_of_spot_puzzles_keeps_its_first_move_best(sf, key):
    puzzles = load_puzzles(key)
    sample = random.Random(20261220).sample(puzzles, 20)
    bad = [p.id for p in sample if not top_move_ok(sf, p)[0]]
    assert not bad, f"first move is no longer best in {bad}"


@pytest.mark.slow
@pytest.mark.parametrize("key", IDEA_KEYS)
def test_every_spot_puzzle_keeps_its_first_move_best(sf, key):
    suspects = [p for p in load_puzzles(key) if not top_move_ok(sf, p)[0]]
    fresh = chess.engine.SimpleEngine.popen_uci("/usr/games/stockfish")   # a long run fills the hash: look again cold
    try:
        bad = [p.id for p in suspects if not top_move_ok(fresh, p)[0]]
    finally:
        fresh.quit()
    assert not bad, f"first move is no longer best in {bad}"
