"""Boundary tests for the trainer rules, with a fake engine so they are fast and exact."""

import math
from dataclasses import replace
from types import SimpleNamespace

import chess
import chess.engine
import pytest

from src.scoring import MATE_SCORE
from src.trainer import drills as drills_module
from src.trainer import judge as judge_module
from src.trainer.drills import _Ply, _drill, _find_drill, _finish_drill, _loses_material, _quiet_drill
from src.trainer.judge import Evaluation, judge_move, judge_safety
from tests.trainer_helpers import make_drill

START = chess.Board().fen()
FREE_QUEEN = "4k3/8/8/3q4/8/8/8/3QK3 w - - 0 1"
HANGING_AFTER = "4q1k1/ppp2pbp/6p1/8/3NP3/8/PPP1QPPP/6K1 b - - 0 1"
GAME = SimpleNamespace(url="https://x/fake")


def cp_for(win: float) -> int:
    return round(math.log(win / (1 - win)) / 0.00368208)


def patch_evaluate(monkeypatch, fn):
    """fn(board, color) -> Evaluation; used by the judge and the drill maker."""
    def fake(engine, board, color, depth=16):
        return fn(board, color)
    monkeypatch.setattr(judge_module, "evaluate", fake)
    monkeypatch.setattr(drills_module, "evaluate", fake)


def win_cp(win: float) -> int:
    return cp_for(win)


class FakeEngine:
    """analyse() gives a fixed list of scores for the side to move."""

    def __init__(self, scores):
        self.scores = scores

    def analyse(self, board, limit, multipv=1, game=None):
        moves = list(board.legal_moves)
        infos = [{"score": chess.engine.PovScore(s, board.turn), "pv": [moves[i]]}
                 for i, s in enumerate(self.scores)]
        return infos if multipv > 1 else infos[0]  # as the real engine: a dict for one line


# --- judge_move thresholds ---

def judged(monkeypatch, drill, loss, mate_after=None):
    def fn(board, color):
        if not board.move_stack:
            return Evaluation(0.80, None, [])
        return Evaluation(0.80 - loss, mate_after, [])
    patch_evaluate(monkeypatch, fn)
    return judge_move(None, drill, drill.fen, "e1f1")


def test_loss_between_005_and_010_fails_find_but_passes_quiet(monkeypatch):
    find = make_drill(FREE_QUEEN, "d1d5")
    quiet = make_drill(FREE_QUEEN, "d1d5", kind="quiet")
    assert judged(monkeypatch, find, 0.04).passed
    assert not judged(monkeypatch, find, 0.07).passed
    assert judged(monkeypatch, quiet, 0.07).passed
    assert not judged(monkeypatch, quiet, 0.12).passed


def test_the_drills_own_best_move_always_passes(monkeypatch):
    drill = make_drill(FREE_QUEEN, "d1d5")
    patch_evaluate(monkeypatch, lambda b, c: Evaluation(0.9 if not b.move_stack else 0.6, None, []))
    assert judge_move(None, drill, FREE_QUEEN, "d1d5").passed  # a noisy search must not fail it
    assert not judge_move(None, drill, FREE_QUEEN, "e1f1").passed


def test_mate_in_three_needs_a_mate_in_three_or_less(monkeypatch):
    fen = "6k1/5ppp/8/8/8/8/5PPP/3Q2K1 w - - 0 1"
    drill = make_drill(fen, "d1d8", mate_in=3)
    patch_evaluate(monkeypatch, lambda b, c: Evaluation(1.0, 3 if b.move_stack else 3, []))
    assert judge_move(None, drill, fen, "d1d2").passed
    patch_evaluate(monkeypatch, lambda b, c: Evaluation(1.0, 4 if b.move_stack else 3, []))
    assert not judge_move(None, drill, fen, "d1d2").passed
    patch_evaluate(monkeypatch, lambda b, c: Evaluation(1.0, None, []))
    assert not judge_move(None, drill, fen, "d1d2").passed


# --- judge_safety thresholds ---

def replies(monkeypatch, worst, other):
    """Black's g7d4 drops White to `worst`, e8e4 to `other`; every other reply leaves 0.80."""
    scores = {"g7d4": worst, "e8e4": other}

    def fn(board, color):
        last = board.move_stack[-1].uci() if board.move_stack else ""
        return Evaluation(scores.get(last, 0.80), None, [])
    patch_evaluate(monkeypatch, fn)


def test_a_reply_costing_under_010_is_not_dangerous(monkeypatch):
    replies(monkeypatch, 0.72, 0.75)
    assert judge_safety(None, HANGING_AFTER, None, win_before=0.80).correct
    replies(monkeypatch, 0.68, 0.75)
    verdict = judge_safety(None, HANGING_AFTER, None, win_before=0.80)
    assert not verdict.correct and verdict.worst_reply_uci == "g7d4"


def test_naming_a_reply_within_005_of_the_worst_is_right(monkeypatch):
    replies(monkeypatch, 0.30, 0.34)
    assert judge_safety(None, HANGING_AFTER, "e8e4", win_before=0.80).correct
    replies(monkeypatch, 0.30, 0.40)
    assert not judge_safety(None, HANGING_AFTER, "e8e4", win_before=0.80).correct
    assert judge_safety(None, HANGING_AFTER, "g7d4", win_before=0.80).correct


def test_a_checking_move_that_hangs_the_queen_is_not_judged_safe(monkeypatch):
    fen = "6rk/ppp2pQp/8/8/8/8/r4PPP/6K1 b - - 0 1"  # White has just played Qg7+
    patch_evaluate(monkeypatch, lambda b, c: Evaluation(0.01 if b.move_stack else 0.5, None, []))
    none = judge_safety(None, fen, None, win_before=0.5)
    assert not none.correct and none.worst_reply_uci in ("h8g7", "g8g7")
    assert judge_safety(None, fen, "h8g7", win_before=0.5).correct


def test_a_reply_must_also_hurt_next_to_the_opponent_passing(monkeypatch):
    # The owner missed something good: next to the position before the move every reply looks
    # bad (0.90 -> 0.55). But the opponent passing would leave only 0.60, so g7d4 is not the point.
    def fn(board, color):
        if not board.move_stack:  # the opponent passed (a fresh board)
            return Evaluation(0.60, None, [])
        return Evaluation(0.55 if board.move_stack[-1].uci() == "g7d4" else 0.58, None, [])
    patch_evaluate(monkeypatch, fn)
    assert judge_safety(None, HANGING_AFTER, None, win_before=0.90).correct
    # when the opponent passing would leave 0.95, a drop to 0.30 is dangerous on both counts
    def fn2(board, color):
        if not board.move_stack:
            return Evaluation(0.95, None, [])
        return Evaluation(0.30 if board.move_stack[-1].uci() == "g7d4" else 0.90, None, [])
    patch_evaluate(monkeypatch, fn2)
    verdict = judge_safety(None, HANGING_AFTER, None, win_before=0.90)
    assert not verdict.correct and verdict.worst_reply_uci == "g7d4"


def test_an_even_trade_is_not_a_danger_when_compared_with_before_the_move(monkeypatch):
    patch_evaluate(monkeypatch, lambda b, c: Evaluation(0.52, None, []))
    assert judge_safety(None, HANGING_AFTER, None, win_before=0.55).correct


# --- _drill: mate lines are kept whole ---

def test_mate_drill_keeps_every_move_up_to_the_mate():
    fen = "8/7k/8/8/6qp/8/8/7K b - - 1 65"
    line = ["h4h3", "h1h2", "g4g2"]
    d = _drill("find", "see", "mate", fen, "black", line, "g4g3", 2, GAME, "2026-12-19", 65)
    assert d.best_line == line
    longer = ["h4h3", "h1h2", "g4g2", "x"]
    d = _drill("find", "see", "mate", fen, "black", longer, "g4g3", 2, GAME, "2026-12-19", 65)
    assert d.best_line == line


# --- _find_drill rules ---

def best_only(win, pv, mate=None):
    # the position after the best move is searched again deeper: the reply is the second move
    return lambda board, color: (Evaluation(win, mate, pv) if not board.move_stack
                                 else Evaluation(0.05, None, pv[1:]))


def test_no_drill_when_the_position_was_already_lost(monkeypatch):
    pv = [chess.Move.from_uci("d1d5"), chess.Move.from_uci("e8f8")]
    ply = _Ply(FREE_QUEEN, "e1f1", 20)
    patch_evaluate(monkeypatch, best_only(0.16, pv))
    assert _find_drill(None, GAME, "white", ply, "2026-12-19") is not None
    patch_evaluate(monkeypatch, best_only(0.14, pv))
    assert _find_drill(None, GAME, "white", ply, "2026-12-19") is None


def test_winning_a_pawn_is_not_a_win_piece_drill(monkeypatch):
    fen = "4k3/8/8/3p4/8/8/8/3QK3 w - - 0 1"
    pv = [chess.Move.from_uci("d1d5"), chess.Move.from_uci("e8f8")]
    patch_evaluate(monkeypatch, best_only(0.9, pv))
    assert _find_drill(None, GAME, "white", _Ply(fen, "e1f1", 20), "2026-12-19") is None


def test_win_piece_drill_comes_from_make_drills_path(monkeypatch):
    pv = [chess.Move.from_uci("d1d5"), chess.Move.from_uci("e8f8")]
    patch_evaluate(monkeypatch, best_only(0.9, pv))
    d = _find_drill(None, GAME, "white", _Ply(FREE_QUEEN, "e1f1", 20), "2026-12-19")
    assert (d.skill, d.point, d.mate_in) == ("see", "win_piece", None)


def test_losing_a_pawn_is_not_a_safe_drill(monkeypatch):
    board = chess.Board("4k3/8/8/3p4/4P3/8/8/4K3 w - - 0 1")
    patch_evaluate(monkeypatch, lambda b, c: Evaluation(0.5, None, [chess.Move.from_uci("d5e4")]))
    assert not _loses_material(None, board, "e1f1", chess.WHITE)


def test_losing_a_pawn_then_more_is_not_excused_by_the_victim_rule(monkeypatch):
    # The first capture takes a pawn, but the line nets a loss of 2 or more, so the reply counts.
    board = chess.Board("4k3/8/8/3p4/4P3/5N2/8/4K3 w - - 0 1")
    pv = [chess.Move.from_uci(u) for u in ("d5e4", "f1g1", "e4f3", "g1h1")]
    patch_evaluate(monkeypatch, lambda b, c: Evaluation(0.5, None, pv))
    assert not _loses_material(None, board, "e1f1", chess.WHITE)


def test_replay_best_move_only_gets_the_free_pass_at_its_own_position(monkeypatch):
    later = chess.Board()
    for u in ("d2d4", "d7d5"):
        later.push_uci(u)
    drill = replace(make_drill(later.fen(), "e2e4"), fen=START, kind="replay",
                    replay={"moves": [], "mistake_fen": later.fen(), "mistake_id": "x"})
    patch_evaluate(monkeypatch, lambda b, c: Evaluation(0.1 if b.move_stack else 0.5, None, []))
    assert not judge_move(None, drill, START, "e2e4").passed  # legal but bad at the replay start
    assert judge_move(None, drill, later.fen(), "e2e4").passed  # the drill's own move at its own position


# --- _quiet_drill rules ---

def quiet(scores):
    return _quiet_drill(FakeEngine(scores), GAME, "white", _Ply(START, "e2e4", 20), "2026-12-19")


def test_quiet_needs_four_moves_within_010_of_the_best():
    top = cp_for(0.50)
    four = [top, cp_for(0.45), cp_for(0.42), cp_for(0.41), cp_for(0.30)]
    assert quiet([chess.engine.Cp(c) for c in four]) is not None
    three = [top, cp_for(0.45), cp_for(0.42), cp_for(0.38), cp_for(0.30)]
    assert quiet([chess.engine.Cp(c) for c in three]) is None


def test_quiet_skips_positions_with_a_mate_in_three_for_either_side():
    good = [chess.engine.Cp(1500)] * 4  # enough good moves and not lost, so only the mate rule can reject
    assert quiet([chess.engine.Mate(3)] + good) is None
    assert quiet([chess.engine.Mate(-3)] + [chess.engine.Cp(1500)] * 4) is None
    assert quiet([chess.engine.Mate(4)] + good) is not None


def test_quiet_skips_lost_and_nearly_lost_positions():
    low = [chess.engine.Cp(cp_for(0.14))] * 5
    assert quiet(low) is None
    # a quiet drill needs a clearly playable position, not one that is merely not lost
    assert quiet([chess.engine.Cp(cp_for(0.28))] * 5) is None
    assert quiet([chess.engine.Cp(cp_for(0.32))] * 5) is not None


# --- _quiet_playable searches the neighbours of the best move, from a clean engine ---

CAPTURE_FEN = "3rk1nr/ppp2ppp/3b4/4NbB1/2p1P3/6P1/PPK2PBP/RN5R w - - 0 1"  # exf5 wins a bishop


class DeepEngine:
    """Depth 16 sees only a quiet first choice. A deeper search lists `second` as another good move."""

    def __init__(self, second_cp, second="e4f5"):
        self.second_cp, self.second = second_cp, chess.Move.from_uci(second)
        self.deep = []

    def analyse(self, board, limit, multipv=1, game=None):
        quiet_move = chess.Move.from_uci("f2f3")
        first = {"score": chess.engine.PovScore(chess.engine.Cp(cp_for(0.6)), board.turn),
                 "pv": [quiet_move]}
        if limit.depth == 16:
            return first
        self.deep.append((limit.depth, multipv, game is not None))
        other = {"score": chess.engine.PovScore(chess.engine.Cp(self.second_cp), board.turn),
                 "pv": [self.second]}
        infos = [first, other][:multipv]
        return infos if multipv > 1 else infos[0]


def quiet_drill_at(fen):
    return make_drill(fen, "f2f3", kind="quiet", point="none")


def test_a_quiet_drill_is_dropped_when_a_second_good_move_wins_material():
    engine = DeepEngine(cp_for(0.58))  # exf5 is as good as the quiet move, and takes a bishop
    assert not drills_module.still_valid(engine, quiet_drill_at(CAPTURE_FEN))
    depth, multipv, clean = engine.deep[0]
    assert depth == 20 and multipv >= 3 and clean  # several moves, searched with the memory cleared


def test_a_quiet_drill_stays_when_the_winning_move_is_clearly_worse_than_the_best():
    engine = DeepEngine(cp_for(0.30))  # the capture is not among the moves that are about as good
    assert drills_module.still_valid(engine, quiet_drill_at(CAPTURE_FEN))


def test_a_quiet_drill_stays_when_the_other_good_move_is_quiet_too():
    engine = DeepEngine(cp_for(0.58), second="g2f3")
    assert drills_module.still_valid(engine, quiet_drill_at(CAPTURE_FEN))


# --- _finish_drill rules ---

def finish(monkeypatch, fen, eval_before, win, mate=None):
    pv = [next(iter(chess.Board(fen).legal_moves))]
    patch_evaluate(monkeypatch, lambda b, c: Evaluation(win, mate, pv))
    analysis = SimpleNamespace(moves=[SimpleNamespace(color="white", eval_before=eval_before)])
    return _finish_drill(None, GAME, "white", analysis, [_Ply(fen, pv[0].uci(), 30)],
                         chess.WHITE, "2026-12-19")


THREE = "7k/pp1p4/8/8/8/5Q2/8/K7 w - - 0 1"
FOUR = "7k/pp1p1p2/8/8/8/5Q2/8/K7 w - - 0 1"


def test_finish_starts_with_three_enemy_pieces_but_not_four(monkeypatch):
    assert finish(monkeypatch, THREE, 1000, 0.97) is not None
    assert finish(monkeypatch, FOUR, 1000, 0.97) is None


def test_finish_needs_095_win_chance(monkeypatch):
    assert finish(monkeypatch, THREE, 1000, 0.96) is not None
    assert finish(monkeypatch, THREE, 1000, 0.94) is None


def test_finish_with_many_pieces_needs_a_mate_in_five_or_less(monkeypatch):
    big = MATE_SCORE - 5
    assert finish(monkeypatch, FOUR, big, 1.0, mate=5) is not None
    assert finish(monkeypatch, FOUR, big, 1.0, mate=6) is None
