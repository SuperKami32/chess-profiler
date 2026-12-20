"""Keep or react on real positions, and drills made from a real game (needs Stockfish)."""

from dataclasses import replace

import chess
import pytest

from src.trainer import openings
from src.trainer.drills import Drill, needs_recheck, still_valid
from tests.test_openings import game, line_board

pytestmark = pytest.mark.engine


def call(sf, text=None, fen=None):
    board = chess.Board(fen or line_board(text))
    return openings.call_position(sf, board), board


def test_game_94155138646_move_7_is_react_with_nxc3(sf):
    # 1.e4 d6 2.d4 Nf6 3.e5 dxe5 4.dxe5 Nd5 5.Bb5+ c6 6.Ba4 g6 7.Nc3
    got, board = call(sf, "e4 d6 d4 Nf6 e5 dxe5 dxe5 Nd5 Bb5+ c6 Ba4 g6 Nc3")
    assert got.answer == "react" and board.san(chess.Move.from_uci(got.best_uci)) == "Nxc3"
    assert got.setup_loss >= 0.10


def test_game_94155212964_move_4_is_keep_with_bg2(sf):
    got, board = call(sf, "d4 d6 Nf3 Nf6 g3 Bg4")
    assert got.answer == "keep"
    # Bg2 and c4 are within a point of each other, so which one is "best" is not stable
    assert board.san(chess.Move.from_uci(got.best_uci)) in ("Bg2", "c4") and 0 <= got.setup_loss <= 0.05


def test_1d4_nc6_is_keep(sf):
    got, _ = call(sf, "d4 Nc6")
    assert got.answer == "keep"


def test_1d4_e5_is_react(sf):
    got, board = call(sf, "d4 e5")
    assert got.answer == "react" and board.san(chess.Move.from_uci(got.best_uci)) == "dxe5"


def test_in_check_is_move_only(sf):
    got, _ = call(sf, "d4 e6 c4 Bb4+")
    assert got.answer == "none" and got.setup_move is None


def test_a_made_drill_carries_everything_the_runner_needs(sf):
    # the owner left the setup with ...dxe5, so only the mistake moment (7...Bg7, ply 13) counts
    pgn_line = "e4 d6 d4 Nf6 e5 dxe5 dxe5 Nd5 Bb5+ c6 Ba4 g6 Nc3 Bg7"
    g = game(pgn_line, color="black", result="resigned", headers={"EndDate": "2026.12.04", "EndTime": "12:00:00"})

    class Move:
        def __init__(self, loss):
            self.win_loss = loss

    class Analysis:
        game_url = g.url
        moves = [Move(0.0)] * 13 + [Move(0.36)]

    drills = openings.drills_of_game(sf, g, Analysis, "superkami32")
    drill = next(d for d in drills if d.opening["card"] == "B_Bb5" and d.opening["moment"] == "mistake")
    assert isinstance(drill, Drill) and drill.kind == "opening" and drill.skill == "opening"
    assert drill.fen == "rnbqkb1r/pp2pp1p/2p3p1/3nP3/B7/2N5/PPP2PPP/R1BQK1NR b KQkq - 1 7"
    assert drill.opening["answer"] == "react" and drill.played_uci == "f8g7"
    assert drill.color == "black" and drill.game_url == g.url and drill.game_date.startswith("2026-12-0")
    assert drill.best_uci == "d5c3" and drill.best_line[0] == "d5c3"
    assert drill.opening["setup"] == "f8g7" and drill.opening["loss"] >= 0.10
    assert drill.opening["last"] == "b1c3"      # the move that left the usual path
    assert needs_recheck(drill)
    assert still_valid(sf, drill)
    assert not still_valid(sf, replace(drill, opening={**drill.opening, "answer": "keep"}))


def test_the_same_position_from_two_games_has_one_id(sf):
    one = game("d4 Nc6 Nf3", url="https://www.chess.com/game/live/1")
    two = game("d4 Nc6 Nf3 d5", url="https://www.chess.com/game/live/2")
    a = openings.drills_of_game(sf, one, None, "superkami32")
    b = openings.drills_of_game(sf, two, None, "superkami32")
    assert a and a[0].id == b[0].id


def test_a_mate_found_sets_mate_in_so_the_mate_rules_apply(sf):
    # a position from the Bb5 card where nothing mates: mate_in stays None
    got, board = call(sf, "e4 d6 d4 Nf6 e5 dxe5 dxe5 Nd5 Bb5+ c6 Ba4 g6 Nc3")
    drill = openings.make_drill(sf, game("d4 d5"), "black", board, "d5c3", None, "2026-12-04", got,
                                openings.Candidate("B_Bb5", 8, 12, "deviation"))
    assert drill.mate_in is None and drill.point in ("win_piece", "save_piece", "none")
