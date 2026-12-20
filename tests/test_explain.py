import re
from dataclasses import replace

import chess
import pytest

from src.trainer.drills import BASIC_MATES
from src.trainer.judge import Evaluation
from src.trainer.explain import (
    METHOD_CARDS, explain_best, explain_played, hint, method_card_key,
)
from tests.trainer_helpers import fen_before, make_drill

BACK_RANK = "6k1/5ppp/8/8/8/8/5PPP/R5K1 w - - 0 1"
PROMOTION_MATE = "7k/4P1pp/8/8/8/8/8/K7 w - - 0 1"
HANGING = "4q1k1/ppp2pbp/6p1/8/3NP3/8/PPP2PPP/3Q2K1 w - - 0 1"
SQUARE = re.compile(r"\b[a-h][1-8]\b")


# --- explain_best (no engine) ---

def test_back_rank_mate_says_the_king_has_no_escape():
    text = explain_best(make_drill(BACK_RANK, "a1a8", mate_in=1))
    assert text.startswith("Ra8# is checkmate: the king has no escape.")
    assert "own pieces" in text  # its pawns block the way


def test_december_19_mate(dec19_pgn):
    fen = fen_before(dec19_pgn, 41, "black")
    text = explain_best(make_drill(fen, "h6a6", mate_in=1, played="b3b7"))
    assert text.startswith("Ra6# is checkmate: the king has no escape.")


def test_promotion_mate_is_named_with_its_piece():
    text = explain_best(make_drill(PROMOTION_MATE, "e7e8q", mate_in=1))
    assert text.startswith("e8=Q# is checkmate: the king has no escape.")


def test_mate_in_two_names_the_line():
    fen = "6k1/8/8/8/8/8/R7/1R4K1 w - - 0 1"
    line = ["b1b7", "g8f8", "a2a8"]
    board = chess.Board(fen)
    for uci in line:
        board.push_uci(uci)
    assert board.is_checkmate()
    text = explain_best(make_drill(fen, "b1b7", mate_in=2, line=line))
    assert text == "Rb7 leads to checkmate in 2: 1. Rb7 Kf8 2. Ra8#."


def test_win_piece_count_never_exceeds_the_piece_taken(monkeypatch):
    # Qxg4 takes a knight (3). A settled line count of 6 leans on poor defence.
    fen = "2kr3r/1pp1qpb1/p1n1p1p1/3pP3/3P1BnN/2Pb2P1/PP1N1P1P/R2QR1K1 w - - 1 15"
    monkeypatch.setattr("src.trainer.explain.line_gain", lambda *a: 6)
    text = explain_best(make_drill(fen, "d1g4", point="win_piece"))
    assert "win 3 points" in text and "6" not in text


def test_win_piece_by_a_quiet_move_names_no_number(monkeypatch):
    monkeypatch.setattr("src.trainer.explain.line_gain", lambda *a: 4)
    fen = "r5k1/B2P1pb1/6pp/qp2p3/2p1n3/7P/PPP1NPP1/3R1RK1 b - - 0 21"
    text = explain_best(make_drill(fen, "a8d8", point="win_piece"))
    assert text == "Rd8 wins material in the best line."


def test_no_sentence_when_the_facts_do_not_support_one():
    # Says "wins a piece", but a quiet king move wins nothing.
    drill = make_drill(chess.Board().fen(), "e2e4", point="win_piece", line=["e2e4"])
    assert explain_best(drill) is None
    # Says mate in 2, but the line ends without mate.
    assert explain_best(make_drill(BACK_RANK, "g1f1", mate_in=2, line=["g1f1"])) is None
    # A move that is not legal here.
    assert explain_best(make_drill(BACK_RANK, "a1a9", mate_in=1)) is None
    assert explain_best(make_drill(BACK_RANK, "h7h5", mate_in=1)) is None


def test_win_piece_claim_is_checked_against_the_line():
    fen = "4k3/8/8/3q4/8/8/8/3QK3 w - - 0 1"  # Qxd5+ wins the queen for nothing
    drill = make_drill(fen, "d1d5", point="win_piece", line=["d1d5", "e8f8"])
    text = explain_best(drill)
    assert text and "9 points" in text
    wrong = make_drill(fen, "e1f1", point="win_piece", line=["e1f1"])
    assert explain_best(wrong) is None


def test_gain_is_stated_as_a_change_not_as_the_score():
    # White is far behind (a lone knight against queen and rook) and wins a rook: still behind.
    fen = "3qk3/8/8/3r4/8/2N5/8/4K3 w - - 0 1"
    drill = make_drill(fen, "c3d5", point="win_piece", line=["c3d5", "d8d5"])
    assert explain_best(drill) is None  # the knight is lost again: no claim
    drill = make_drill("4k3/q7/8/3r4/8/2N5/8/4K3 w - - 0 1", "c3d5", point="win_piece",
                       line=["c3d5", "a7a6"])
    text = explain_best(drill)
    assert text and "ahead" not in text and "win 5 points of material" in text


def test_explain_best_on_a_replay_uses_the_mistake_position():
    drill = replace(make_drill(BACK_RANK, "a1a8", mate_in=1), fen=chess.Board().fen(),
                    kind="replay", replay={"moves": [], "mistake_fen": BACK_RANK,
                                           "mistake_id": "x"})
    assert explain_best(drill).startswith("Ra8# is checkmate")


def test_own_pieces_claim_needs_every_free_square_to_hold_one():
    # Qg7#: only the h7 pawn is beside the king, and the queen covers h7 itself.
    text = explain_best(make_drill("7k/7p/5K2/8/8/8/8/6Q1 w - - 0 1", "g1g7", mate_in=1))
    assert text == "Qg7# is checkmate: the king has no escape."
    # Rd1#-style: one pawn beside the king, the other squares are simply empty and covered by nothing.
    open_king = "6k1/8/8/8/8/7K/8/R7 w - - 0 1"
    text = explain_best(make_drill(open_king, "a1a8", mate_in=1))
    assert "own pieces" not in (text or "")


# --- explain_played (engine) ---

@pytest.mark.engine
def test_explain_played_on_a_replay_uses_the_mistake_position(sf):
    drill = replace(make_drill(HANGING, "d4f3", point="save_piece", played="d1e2"),
                    fen=chess.Board().fen(), kind="replay",
                    replay={"moves": [], "mistake_fen": HANGING, "mistake_id": "x"})
    text = explain_played(drill, sf)
    assert text and text.startswith("In your game you played Qe2. ")


def test_cost_never_exceeds_the_piece_taken(monkeypatch):
    """A long engine line can pass through trades that settle on a bigger count than the
    piece lost (real game: Qb8 allowing Qxc6, line counted 11). Say only what is provable."""
    fen = "r2q1rk1/pQp2pb1/2npbnpp/4p3/4P3/3PB3/PPPN1PPP/RN2KB1R b KQ - 0 11"
    pv = [chess.Move.from_uci(u) for u in (
        "b7c6 d6d5 e3c5 b8b2 c5f8 g7f8 c6a8 b2c1 e1e2 c1c2 f2f3 d5e4 d3e4 g8g7 a8a7 f6e4 "
        "f3e4 e6g4 e2e1 c2c1 e1f2 f8c5 a7c5 c1c5 f2g3 g4d7 h2h3 c5e3 g3h2").split()]
    monkeypatch.setattr("src.trainer.explain.evaluate",
                        lambda engine, board, color: Evaluation(0.3, None, pv))
    drill = make_drill(fen, "d8d7", point="save_piece", played="d8b8")
    text = explain_played(drill, None)
    assert text and "takes your knight on c6" in text
    assert "points" not in text  # the count is not reliable, so none is named


@pytest.mark.engine
def test_loss_is_stated_as_a_cost_not_as_the_score(sf):
    drill = make_drill(HANGING, "d4f3", point="save_piece", played="d1e2")
    text = explain_played(drill, sf)
    assert "down" not in text and "takes your knight on d4" in text and "points" not in text


# --- explain_played (engine) ---

@pytest.mark.engine
def test_played_move_that_throws_away_a_mate(sf, dec19_pgn):
    fen = fen_before(dec19_pgn, 41, "black")
    text = explain_played(make_drill(fen, "h6a6", mate_in=1, played="b3b7"), sf)
    assert text == "In your game you played Qb7+. It gives up a forced checkmate in 1."


@pytest.mark.engine
def test_played_move_that_hangs_a_piece(sf):
    drill = make_drill(HANGING, "d4f3", point="save_piece", played="d1e2")
    text = explain_played(drill, sf)
    assert text and text.startswith("In your game you played Qe2. After it, ")
    assert "your knight on d4" in text


@pytest.mark.engine
def test_played_move_that_is_fine_gets_no_blame(sf):
    drill = make_drill(HANGING, "d4f3", point="save_piece", played="d4f3")
    assert explain_played(drill, sf) is None
    assert explain_played(replace(drill, played_uci="a1a9"), sf) is None


@pytest.mark.engine
def test_played_move_allowing_mate(sf):
    fen = "3r2k1/5ppp/8/8/R7/8/5PPP/6K1 w - - 0 1"  # Black threatens Rd1#
    drill = make_drill(fen, "h2h3", point="save_piece", played="a4a5")
    assert explain_played(drill, sf) == "In your game you played Ra5. After it, Rd1# is checkmate."


# --- hint ---

ALL = [
    make_drill(BACK_RANK, "a1a8", mate_in=1),
    make_drill("4k3/8/8/3q4/8/8/8/3QK3 w - - 0 1", "d1d5", point="win_piece"),
    make_drill(HANGING, "d4f3", point="save_piece"),
    make_drill(HANGING, "d4f3", kind="quiet", point="none"),
    make_drill(HANGING, "d4f3", kind="finish", point="none"),
    make_drill(HANGING, "d4f3", kind="replay", point="mate", mate_in=2),
] + BASIC_MATES


@pytest.mark.parametrize("drill", ALL, ids=lambda d: f"{d.kind}-{d.point}")
def test_hint_never_names_a_square_or_a_move(drill):
    text = hint(drill)
    assert text and not SQUARE.search(text)
    assert drill.best_uci not in text
    san = chess.Board(drill.fen).san(chess.Move.from_uci(drill.best_uci))
    assert san not in text


def test_hint_does_not_send_the_owner_to_checks_and_captures_when_the_move_is_quiet():
    quiet_win = make_drill(chess.Board().fen(), "e2e4", point="win_piece")
    text = hint(quiet_win).lower()
    assert "quiet" in text and "look at every" not in text
    quiet_mate = make_drill("8/7k/8/8/6qp/8/8/7K b - - 1 65", "h4h3", mate_in=2, point="mate")
    assert "every check" not in hint(quiet_mate).lower()
    assert "check" in hint(ALL[0]).lower()


def test_hint_on_a_replay_uses_the_mistake_position():
    drill = replace(make_drill("4k3/8/8/3q4/8/8/8/3QK3 w - - 0 1", "d1d5", point="win_piece"),
                    fen=chess.Board().fen(), kind="replay",
                    replay={"moves": [], "mistake_fen": "4k3/8/8/3q4/8/8/8/3QK3 w - - 0 1",
                            "mistake_id": "x"})
    assert "capture" in hint(drill).lower()


def test_quiet_hint_does_not_claim_an_attack():
    assert "attacks" not in hint(make_drill(chess.Board().fen(), "e2e4", point="win_piece")).lower()


def test_save_piece_text_does_not_claim_no_piece_is_lost_in_a_trade():
    fen = "r1bqkbnr/pppp1ppp/8/1B2p3/3nP3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4"
    drill = make_drill(fen, "f3d4", point="save_piece", line=["f3d4", "e5d4", "e1g1"])
    text = explain_best(drill)
    assert text and "do not lose anything" not in text and "overall" in text


def test_hints_point_at_the_theme():
    assert "check" in hint(ALL[0]).lower()
    assert "capture" in hint(ALL[1]).lower()
    assert "take" in hint(ALL[2]).lower()


# --- Method cards ---

def test_every_basic_mate_has_a_card_with_the_king_move_check():
    assert set(METHOD_CARDS) == {"king_queen", "king_rook", "two_rooks"}
    for drill in BASIC_MATES:
        card = METHOD_CARDS[method_card_key(drill.fen)]
        assert len(card) >= 3
        assert any("still has a square" in line for line in card)
        assert all(not SQUARE.search(line) for line in card)


def test_cards_match_the_pieces():
    keys = [method_card_key(d.fen) for d in BASIC_MATES]
    assert keys == ["king_queen"] * 3 + ["king_rook"] * 3 + ["two_rooks"] * 3
    assert method_card_key(chess.Board().fen()) is None


# --- Review fixes ---

def test_hint_for_a_longer_mate_does_not_promise_a_mate_in_one():
    # Qb3+ then mate on the next move: no single check here is checkmate
    fen = "q7/p4Q1p/3R2p1/1p6/1R3P2/P7/2k1PP1P/6K1 w - - 0 1"
    text = hint(make_drill(fen, "f7b3", mate_in=2))
    assert "forced checkmate in 2" in text and "nowhere to go" not in text
    assert "nowhere to go" in hint(make_drill(BACK_RANK, "a1a8", mate_in=1))


def test_quiet_mate_hint_warns_about_stalemate_without_naming_a_square():
    text = hint(make_drill("8/7k/8/8/6qp/8/8/7K b - - 1 65", "h4h3", mate_in=2, point="mate"))
    assert "unless it is check" in text and not SQUARE.search(text)


def test_finish_hint_is_general():
    drill = make_drill("8/8/8/3k4/8/2K5/8/R6R w - - 0 1", "h1h5", mate_in=4, kind="finish", point="mate")
    text = hint(drill)
    assert text == "Look for checks that leave the king fewer squares."


STALEMATE_TRAP = "7k/8/5K2/8/8/8/8/6Q1 w - - 0 1"  # Qg6 is stalemate; Qg7 is mate


@pytest.mark.engine
def test_played_stalemate_is_called_stalemate(sf):
    drill = make_drill(STALEMATE_TRAP, "g1g7", mate_in=1, played="g1g6")
    text = explain_played(drill, sf)
    assert text == ("In your game you played Qg6. After Qg6 the king has no move and is not in "
                    "check: stalemate, a draw.")


@pytest.mark.engine
def test_a_mating_sacrifice_is_not_called_a_loss(sf):
    # R4f3+ gives up a rook but forces mate in 4: no claim of lost material
    fen = "6k1/p5b1/2p1p1p1/3P1qPp/2P2r1P/4K3/PP1N4/R1B2r2 b - - 0 1"
    drill = make_drill(fen, "f1e1", mate_in=1, played="f4f3")
    assert explain_played(drill, sf) is None


def test_explain_tried_names_the_move_just_played(monkeypatch):
    from src.trainer.explain import explain_tried
    fen = "7k/8/5K2/8/8/8/8/6Q1 w - - 0 1"
    drill = make_drill(fen, "g1g7", mate_in=1, played="g1h1")
    pv = [chess.Move.from_uci("h8g8")]
    monkeypatch.setattr("src.trainer.explain.evaluate",
                        lambda engine, board, color, *a: Evaluation(0.5, None, pv))
    assert explain_tried(drill, "g1g6", None).startswith("You played Qg6. ")
    assert explain_tried(drill, "g1h1", None) is None  # the game move has its own sentence


@pytest.mark.engine
def test_win_piece_claim_needs_the_deeper_search_to_agree(sf, monkeypatch):
    # Bxc6 looks like it wins a knight, but White's knight on f7 falls too: nothing is won
    monkeypatch.setattr("src.trainer.explain.line_gain", lambda *a: 3)  # the stored line says +3
    fen = "r1b5/ppp1kNb1/2n2n1p/8/2p5/6P1/PP2PPBP/RN3RK1 w - - 0 1"
    drill = make_drill(fen, "g2c6", point="win_piece", line=["g2c6", "c8d7"])
    assert explain_best(drill) is not None  # without an engine only the stored line is checked
    assert explain_best(drill, sf) is None
    monkeypatch.undo()
    fen = "4k3/8/8/3q4/8/8/8/3QK3 w - - 0 1"
    real = make_drill(fen, "d1d5", point="win_piece", line=["d1d5", "e8f8"])
    assert "9 points" in explain_best(real, sf)
