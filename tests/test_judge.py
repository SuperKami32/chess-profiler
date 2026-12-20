import chess
import pytest

from src.trainer.judge import judge_move, judge_safety
from tests.trainer_helpers import fen_before, make_drill

pytestmark = pytest.mark.engine

TWO_ROOKS = "7k/8/6K1/8/8/8/8/R5R1 w - - 0 1"  # Ra8 is mate; Ra2 keeps a mate in one
PROMOTION_MATE = "7k/4P1pp/8/8/8/8/8/K7 w - - 0 1"  # e8=Q is mate


def test_december_19_mate_in_one(sf, dec19_pgn):
    fen = fen_before(dec19_pgn, 41, "black")
    d = make_drill(fen, "h6a6", mate_in=1, played="b3b7")
    good = judge_move(sf, d, fen, "h6a6")
    assert (good.passed, good.checkmate, good.mate_after) == (True, True, 0)
    bad = judge_move(sf, d, fen, "b3b7")  # Qb7+ is only a check
    assert (bad.passed, bad.checkmate) == (False, False)


def test_slower_mate_fails_mate_in_one_but_passes_mate_in_three(sf):
    one = make_drill(TWO_ROOKS, "a1a8", mate_in=1)
    three = make_drill(TWO_ROOKS, "a1a8", mate_in=3)
    slow = judge_move(sf, one, TWO_ROOKS, "a1a2")
    assert not slow.passed and slow.mate_after == 1
    assert judge_move(sf, three, TWO_ROOKS, "a1a2").passed
    assert judge_move(sf, three, TWO_ROOKS, "a1a8").passed  # the mate itself


def test_mate_in_three_fails_when_the_mate_is_thrown_away(sf):
    fen = "6k1/5ppp/8/8/8/8/5PPP/3Q2K1 w - - 0 1"  # Qd8 is mate; h3 gives the king air
    d = make_drill(fen, "d1d8", mate_in=3)
    assert not judge_move(sf, d, fen, "h2h3").passed


def test_ordinary_drill_uses_pass_tolerance(sf):
    # Free queen: taking it passes, shuffling the king does not.
    fen = "4k3/8/8/3q4/8/8/8/3QK3 w - - 0 1"
    d = make_drill(fen, "d1d5")
    assert judge_move(sf, d, fen, "d1d5").passed
    assert not judge_move(sf, d, fen, "e1f1").passed


def test_quiet_drill_is_more_forgiving(sf):
    after_e4 = chess.Board()
    after_e4.push_uci("e2e4")
    fen = after_e4.fen()
    d = make_drill(fen, "e7e5", kind="quiet")
    for uci in ("e7e5", "c7c5", "g8f6", "d7d5"):
        assert judge_move(sf, d, fen, uci).passed


def test_promotion_moves_work(sf):
    d = make_drill(PROMOTION_MATE, "e7e8q", mate_in=1)
    queen = judge_move(sf, d, PROMOTION_MATE, "e7e8q")
    assert queen.passed and queen.checkmate
    knight = judge_move(sf, d, PROMOTION_MATE, "e7e8n")
    assert not knight.passed
    with pytest.raises(ValueError):
        judge_move(sf, d, PROMOTION_MATE, "e7e8")  # a promotion needs its piece


def test_illegal_move_raises(sf):
    d = make_drill(TWO_ROOKS, "a1a8", mate_in=1)
    with pytest.raises(ValueError):
        judge_move(sf, d, TWO_ROOKS, "a1h8")
    with pytest.raises(ValueError):
        judge_move(sf, d, TWO_ROOKS, "nonsense")


HANGING = "4q1k1/ppp2pbp/6p1/8/3NP3/8/PPP1QPPP/6K1 b - - 0 1"  # the knight on d4 is loose

def test_safety_none_is_wrong_when_a_reply_is_dangerous(sf):
    verdict = judge_safety(sf, HANGING, None)
    assert not verdict.correct
    assert verdict.worst_reply_uci in ("g7d4", "d8d4")


def test_safety_naming_the_worst_reply_is_right(sf):
    worst = judge_safety(sf, HANGING, None).worst_reply_uci
    assert judge_safety(sf, HANGING, worst).correct
    assert not judge_safety(sf, HANGING, "d8d7").correct  # a quiet move is not a check or capture


def test_safety_none_is_right_when_nothing_is_dangerous(sf):
    quiet = "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1"
    assert judge_safety(sf, quiet, None).correct
    assert judge_safety(sf, quiet, None).worst_reply_uci is None
    assert not judge_safety(sf, quiet, "e7e5").correct


def test_safety_after_a_real_even_trade_none_is_right(sf):
    # 1.e4 c5 2.Nf3 d6 3.d4: Black may take on d4, but White just recaptures.
    before = chess.Board("rnbqkbnr/pp2pppp/3p4/2p5/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 0 3")
    from src.trainer.judge import evaluate
    win_before = evaluate(sf, before, chess.WHITE).win
    before.push_uci("d2d4")
    verdict = judge_safety(sf, before.fen(), None, win_before=win_before)
    assert verdict.correct and verdict.worst_reply_uci is None


def test_safety_of_a_checkmating_move_does_not_crash(sf):
    board = chess.Board("6k1/5ppp/8/8/8/8/5PPP/R5K1 w - - 0 1")
    board.push_uci("a1a8")
    assert board.is_checkmate()
    assert judge_safety(sf, board.fen(), None).correct
    assert not judge_safety(sf, board.fen(), "g8h8").correct


def test_safety_of_a_stalemating_move_does_not_crash(sf):
    board = chess.Board("7k/8/5K2/6Q1/8/8/8/8 w - - 0 1")
    board.push_uci("g5g6")
    assert board.is_stalemate()
    assert judge_safety(sf, board.fen(), None).correct


# --- Review fixes: safety baseline and rechecking close moves ---

def test_safety_none_is_right_when_the_player_merely_missed_something_good(sf):
    # Black missed a winning capture, so every reply looks bad next to the position before
    # the move. Bxd6 only loses a bishop for a pawn after cxd6: nothing is dangerous.
    from src.trainer.judge import evaluate
    before = chess.Board("r5k1/2p2pbp/1pbp2p1/4p1N1/P5nP/BPP3P1/3PPP2/RN2K2R b - - 0 1")
    win_before = evaluate(sf, before, chess.BLACK).win
    before.push_uci("e5e4")
    verdict = judge_safety(sf, before.fen(), None, win_before=win_before)
    assert verdict.correct and verdict.worst_reply_uci is None


def test_safety_still_catches_a_hanging_piece_with_win_before(sf):
    from src.trainer.judge import evaluate
    board = chess.Board("4q1k1/ppp2pbp/6p1/8/3NP3/8/PPP1QPPP/6K1 w - - 0 1")
    win_before = evaluate(sf, board, chess.WHITE).win
    board.push_uci("g1h1")  # leaves the knight loose
    verdict = judge_safety(sf, board.fen(), None, win_before=win_before)
    assert not verdict.correct and verdict.worst_reply_uci


def _safety_after(engine, fen, uci):
    """The safety verdict for `uci` played in `fen`, searched the way the trainer does it."""
    drill = make_drill(fen, uci, mate_in=1, played=uci)
    verdict = judge_move(engine, drill, fen, uci)
    board = chess.Board(fen)
    board.push_uci(uci)
    return board, judge_safety(engine, board.fen(), None, verdict.win_before)


def test_safety_none_is_right_when_the_only_check_is_harmless(fresh):
    # Black threatens mate, so any move that stops it looks costly next to the opponent
    # passing. Qc3+ is met by Bg7 and is no better for White than the quiet defences.
    _, verdict = _safety_after(
        fresh, "r6k/p6p/4b1pb/3q4/8/3B4/PPP2PPP/1K2Q2R b - - 4 26", "a7a5")
    assert verdict.correct and verdict.worst_reply_uci is None


def test_safety_none_is_right_when_the_check_just_loses_the_bishop(fresh):
    # Be2+ is answered by Kxe2: it is not a danger however much the position has gone wrong
    _, verdict = _safety_after(
        fresh, "r2q4/1pp1kpQ1/3b1n2/p2pp1N1/5Bb1/2P1P3/PP1N1PPP/n4K1R w - - 0 14", "g5f7")
    assert verdict.correct and verdict.worst_reply_uci is None


def test_safety_a_reply_that_is_checkmate_is_always_dangerous(sf):
    # White is already lost (win chance 0.004), yet "no reply is dangerous" is false: Ra1#
    board = chess.Board("r5kN/5pp1/7p/8/8/1q6/5PPP/6K1 w - - 0 1")
    board.push_uci("h8f7")
    verdict = judge_safety(sf, board.fen(), None, win_before=0.004)
    assert not verdict.correct
    mate = chess.Move.from_uci(verdict.worst_reply_uci)
    board.push(mate)
    assert board.is_checkmate()
    board.pop()
    assert judge_safety(sf, board.fen(), verdict.worst_reply_uci, win_before=0.004).correct


def fake_evaluate(monkeypatch, table):
    """Make judge.evaluate answer from {(depth, side): (win, mate)}; records the depths asked."""
    from src.trainer import judge as module
    asked = []

    def fake(engine, board, color, depth=module.CONFIRM_DEPTH):
        asked.append(depth)
        side = "owner" if board.turn == color else "other"
        win, mate = table[(depth, side)]
        return module.Evaluation(win, mate, [])
    monkeypatch.setattr(module, "evaluate", fake)
    return asked


NOISE_FEN = "4k3/8/8/3q4/8/8/8/3QK3 w - - 0 1"


def test_a_move_just_outside_the_tolerance_is_searched_again_deeper(monkeypatch):
    from src.trainer import judge as module
    asked = fake_evaluate(monkeypatch, {
        (16, "owner"): (0.80, None), (16, "other"): (0.70, None),  # looks 0.10 worse: fails
        (module.RECHECK_DEPTH, "owner"): (0.80, None), (module.RECHECK_DEPTH, "other"): (0.78, None),
    })
    verdict = judge_move(None, make_drill(NOISE_FEN, "d1d5"), NOISE_FEN, "e1f1")
    assert verdict.passed and module.RECHECK_DEPTH in asked
    assert verdict.win_after == 0.78  # the deeper numbers are the ones reported


def test_a_deeper_search_can_confirm_the_fail(monkeypatch):
    from src.trainer import judge as module
    fake_evaluate(monkeypatch, {
        (16, "owner"): (0.80, None), (16, "other"): (0.70, None),
        (module.RECHECK_DEPTH, "owner"): (0.80, None), (module.RECHECK_DEPTH, "other"): (0.68, None),
    })
    assert not judge_move(None, make_drill(NOISE_FEN, "d1d5"), NOISE_FEN, "e1f1").passed


def test_a_clearly_bad_move_is_not_searched_again(monkeypatch):
    asked = fake_evaluate(monkeypatch, {(16, "owner"): (0.80, None), (16, "other"): (0.30, None)})
    assert not judge_move(None, make_drill(NOISE_FEN, "d1d5"), NOISE_FEN, "e1f1").passed
    assert set(asked) == {16}


def test_a_move_that_keeps_a_forced_mate_passes_an_ordinary_drill(monkeypatch):
    fake_evaluate(monkeypatch, {(16, "owner"): (0.99, None), (16, "other"): (0.60, 4)})
    verdict = judge_move(None, make_drill(NOISE_FEN, "d1d5", point="win_piece"), NOISE_FEN, "e1f1")
    assert verdict.passed and verdict.mate_after == 4


def test_slow_mate_in_a_mate_in_two_drill_is_searched_again(monkeypatch):
    from src.trainer import judge as module
    fake_evaluate(monkeypatch, {
        (16, "owner"): (0.99, 2), (16, "other"): (0.99, 6),
        (module.RECHECK_DEPTH, "owner"): (0.99, 2), (module.RECHECK_DEPTH, "other"): (0.99, 3),
    })
    drill = make_drill(NOISE_FEN, "d1d5", mate_in=2)
    assert judge_move(None, drill, NOISE_FEN, "e1f1").passed


def test_slow_mate_stays_a_fail_when_the_deeper_search_agrees(monkeypatch):
    from src.trainer import judge as module
    fake_evaluate(monkeypatch, {
        (16, "owner"): (0.99, 2), (16, "other"): (0.99, 6),
        (module.RECHECK_DEPTH, "owner"): (0.99, 2), (module.RECHECK_DEPTH, "other"): (0.99, 6),
    })
    assert not judge_move(None, make_drill(NOISE_FEN, "d1d5", mate_in=2), NOISE_FEN, "e1f1").passed


def test_mate_in_one_is_never_searched_again(monkeypatch):
    asked = fake_evaluate(monkeypatch, {(16, "owner"): (0.99, 1), (16, "other"): (0.99, 1)})
    assert not judge_move(None, make_drill(NOISE_FEN, "d1d5", mate_in=1), NOISE_FEN, "e1f1").passed
    assert set(asked) == {16}


# --- A forcing reply that wins a piece by the settled line is dangerous ---

def _after(fen, uci):
    board = chess.Board(fen)
    board.push_uci(uci)
    return board.fen()


@pytest.mark.parametrize("fen, played, worst", [
    ("r5k1/2p2pbp/1pbp2p1/4p1N1/P5nP/BPP3P1/3PPP2/RN2K2R b Q - 1 16", "c6b5", "a4b5"),
    ("4R3/3Q2rp/5pk1/3B1np1/8/8/PP5P/2R3K1 w - - 0 1", "c1c8", "g7d7"),
])
def test_safety_a_piece_won_by_the_best_reply_is_dangerous(sf, fen, played, worst):
    after = _after(fen, played)
    for win_before in (None, 0.5):
        verdict = judge_safety(sf, after, None, win_before=win_before)
        assert not verdict.correct and verdict.worst_reply_uci == worst
        assert judge_safety(sf, after, worst, win_before=win_before).correct
