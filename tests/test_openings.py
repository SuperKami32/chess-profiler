"""Opening triggers, the keep-or-react decision, records and the scan (no engine needed)."""

import chess
import chess.engine
import pytest

from src.models import game_from_api
from src.scoring import ALREADY_LOST, MISTAKE, PASS_TOLERANCE, win_chance
from src.trainer import openings
from src.trainer.openings import Candidate
from tests.trainer_helpers import OWNER, RIVAL, line_ucis, pgn_of

# Quiet shuffles that keep White's knight on f3 and Black's queen side untouched.
WHITE_SHUFFLE = ["Nc3", "Nb1"] * 20
BLACK_SHUFFLE = ["Nc6", "Nb8"] * 20


def triggers(color, text):
    return [(t.card, t.ply) for t in openings.find_triggers(color, line_ucis(text))]


def interleave(white, black):
    out = []
    for w, b in zip(white, black):
        out += [w, b]
    return " ".join(out)


# --- Triggers ---

@pytest.mark.parametrize("color, text, expected", [
    ("white", "d4 Nc6", [("W_Nc6", 1)]),
    ("white", "e4 Nc6", []),                                  # not 1.d4
    ("white", "d4 e5", [("W_e5", 1)]),
    ("white", "d4 d5 c4 e5", [("W_e5", 3)]),
    ("white", "d4 d5 c4 e6 Nf3 e5", [("W_e5", 5)]),            # the third Black move still counts
    ("white", "d4 d5 c4 e6 Nf3 Nf6 g3 e5", []),                # ...e5 on Black's fourth move
    ("white", "d4 d5 Nf3 Bg4", [("W_Bg4", 3)]),
    ("white", "d4 d5 c4 Bg4", []),                            # no knight on f3
    ("white", "d4 e6", [("W_e6", 1)]),
    ("white", "d4 d5 c4 e6", []),                             # e6 is not Black's first move
    ("black", "e4 d6 Qh5", [("B_queen", 2)]),
    ("black", "e4 e5 Qf3", [("B_queen", 2)]),
    ("black", "e4 e5 f4", [("B_f4", 2)]),
    ("black", "d4 d5 f4", [("B_d4", 0)]),                     # f4 without 1.e4 is no Austrian
    ("black", "e4 d6 Bb5+", [("B_Bb5", 2)]),
    ("black", "e4 e5 Bb5", []),                               # no check
    ("black", "d4 d5", [("B_d4", 0)]),
    ("black", "Nf3 d5", []),
])
def test_trigger_fires_on_its_pattern_only(color, text, expected):
    assert triggers(color, text) == expected


def test_bishop_check_on_b5_may_be_a_capture():
    assert triggers("black", "e4 d5 exd5 b5 Bxb5+") == [("B_Bb5", 4)]
    assert triggers("black", "e4 d5 exd5 Qxd5 Nc3 Qd8 Bb5+") == [("B_Bb5", 6)]


def test_queen_trigger_window_is_six_white_moves():
    inside = interleave(["e4", "Bc4", "Bb3", "Bc4", "Bb3", "Qh5"], ["e5", "Nf6", "Ng8", "Nf6", "Ng8", "Nf6"])
    outside = interleave(["e4", "Bc4", "Bb3", "Bc4", "Bb3", "Bc4", "Qh5"],
                         ["e5", "Nf6", "Ng8", "Nf6", "Ng8", "Nf6", "Ng8"])
    assert triggers("black", inside) == [("B_queen", 10)]
    assert triggers("black", outside) == []


def test_f4_trigger_window_is_five_white_moves():
    inside = interleave(["e4", "Bc4", "Bb3", "Bc4", "f4"], ["e5", "Nf6", "Ng8", "Nf6", "Ng8"])
    outside = interleave(["e4", "Bc4", "Bb3", "Bc4", "Bb3", "f4"], ["e5", "Nf6", "Ng8", "Nf6", "Ng8", "Nf6"])
    assert triggers("black", inside) == [("B_f4", 8)]
    assert triggers("black", outside) == []


def test_bishop_g4_window_is_ten_black_moves():
    white = ["d4", "Nf3"] + ["Nc3", "Nb1"] * 4 + ["Nc3", "Nb1", "Nc3"]
    tenth = ["d5"] + ["Nf6", "Ng8"] * 4 + ["Bg4"]
    eleventh = ["d5"] + ["Nf6", "Ng8"] * 4 + ["Nf6", "Bg4"]
    assert triggers("white", interleave(white[:10], tenth)) == [("W_Bg4", 19)]
    assert triggers("white", interleave(white[:11], eleventh)) == []


def test_only_the_first_bishop_g4_counts_and_it_needs_the_knight():
    # the first ...Bg4 is made with no knight on f3: a later one is not looked at
    assert triggers("white", "d4 d5 c4 Bg4 Nf3 Bxf3") == []


def test_a_game_may_match_several_cards():
    assert triggers("white", "d4 Nc6 Nf3 e5") == [("W_Nc6", 1), ("W_e5", 3)]


def test_unreadable_moves_raise():
    with pytest.raises(ValueError):
        openings.find_triggers("white", ["d2d4", "e2e4"])


# --- Candidates: deviation and mistake moments ---

def cands(color, text, loss=None):
    ucis = line_ucis(text)
    return [(c.card, c.ply, c.moment) for c in openings.candidates(color, ucis, loss)]


def shuffle_line(n):
    """1.d4 Nc6 2.Nf3 then both sides shuffle a knight; n plies in all."""
    white = ["d4", "Nf3"] + WHITE_SHUFFLE
    black = BLACK_SHUFFLE
    return interleave(white, black).split()[:n]


def test_deviation_moment_is_the_position_after_the_trigger():
    assert cands("white", "d4 Nc6 Nf3") == [("W_Nc6", 2, "deviation")]
    assert cands("white", "d4 Nc6") == []           # no owner move follows


def test_deviation_needs_every_earlier_owner_move_to_be_a_setup_move():
    assert cands("white", "d4 d5 h3 e5 dxe5") == []        # h3 left the setup while setup moves existed
    assert cands("white", "d4 d5 c4 e5 dxe5") == [("W_e5", 4, "deviation")]


def test_a_forced_block_does_not_end_the_setup():
    # 1.d4 e6 2.c4 Bb4+ 3.Bd2: no setup move could answer the check
    got = cands("white", "d4 e6 c4 Bb4+ Bd2 e5 dxe5")
    assert ("W_e5", 6, "deviation") in got


def test_mistake_moment_is_the_first_big_loss_in_the_window():
    line = shuffle_line(20)
    text = " ".join(line)
    loss = [0.0] * len(line)
    loss[6] = 0.2
    loss[8] = 0.3
    got = cands("white", text, loss)
    assert ("W_Nc6", 2, "deviation") in got            # the owner is still in the setup here
    assert ("W_Nc6", 6, "mistake") in got
    assert not any(ply == 8 for _, ply, _ in got)       # only the first one


def test_the_deviation_moment_is_not_used_twice():
    line = shuffle_line(20)
    loss = [0.0] * len(line)
    loss[2] = 0.4
    got = cands("white", " ".join(line), loss)
    assert [c for c in got if c[0] == "W_Nc6"] == [("W_Nc6", 2, "deviation")]


def test_mistake_below_the_limit_is_ignored_and_the_window_is_six_owner_moves():
    line = shuffle_line(24)
    text = " ".join(line)
    small = [0.0] * len(line)
    small[6] = MISTAKE - 0.001
    assert all(m != "mistake" for _, _, m in cands("white", text, small))
    exact = [0.0] * len(line)
    exact[12] = MISTAKE
    assert ("W_Nc6", 12, "mistake") in cands("white", text, exact)   # the sixth owner move
    late = [0.0] * len(line)
    late[14] = 0.5
    assert all(m != "mistake" for _, _, m in cands("white", text, late))


def test_the_mistake_window_stops_after_move_15():
    white = ["d4", "Nf3"] + ["Nc3", "Nb1"] * 4 + ["Nc3"] + ["Nb1", "Nc3"] * 10
    black = ["d5"] + ["Nf6", "Ng8"] * 4 + ["Bg4"] + ["Be6", "Bg4"] * 20
    text = interleave(white, black)
    plies = text.split()
    assert plies[19] == "Bg4"
    loss = [0.0] * len(plies)
    # deviation is ply 20 (move 11); the owner left the setup earlier, so only a mistake counts
    loss[28] = 0.3   # move 15
    got = cands("white", text, loss)
    assert ("W_Bg4", 28, "mistake") in got and not any(m == "deviation" for _, _, m in got)
    loss = [0.0] * len(plies)
    loss[30] = 0.3   # move 16
    assert cands("white", text, loss) == []


def test_a_mistake_at_the_deviation_moment_counts_when_the_setup_was_already_left():
    got = cands("white", "d4 d5 h3 e5 dxe5", [0.0, 0.0, 0.0, 0.0, 0.3])
    assert got == [("W_e5", 4, "mistake")]


def test_the_card_whose_trigger_came_last_owns_a_shared_position():
    text = "d4 Nc6 Nf3 e5 dxe5"
    loss = [0.0, 0.0, 0.0, 0.0, 0.3]    # W_Nc6's mistake moment is W_e5's deviation moment
    got = cands("white", text, loss)
    assert got == [("W_Nc6", 2, "deviation"), ("W_e5", 4, "deviation")]


def test_candidates_work_without_analysis():
    assert cands("black", "e4 d6 Qh5 Nf6", None) == [("B_queen", 3, "deviation")]


# --- The keep-or-react decision ---

@pytest.mark.parametrize("best, setup, answer", [
    (0.60, 0.55, "keep"),       # a loss of exactly PASS_TOLERANCE keeps
    (0.60, 0.60, "keep"),
    (0.65, 0.55, "react"),      # a loss of exactly MISTAKE reacts
    (0.80, 0.30, "react"),
    (0.60, 0.53, "unclear"),
    (0.60, 0.51, "unclear"),
])
def test_decide(best, setup, answer):
    assert openings.decide(best, setup) == answer


class Stub:
    """An engine that answers by depth and root move: score(depth, uci or None) -> centipawns."""

    def __init__(self, score, pv_uci=None):
        self.score, self.calls, self.pv_uci = score, [], pv_uci

    def analyse(self, board, limit, root_moves=None, multipv=None, game=None):
        depth = limit.depth
        root = root_moves[0].uci() if root_moves else None
        self.calls.append((depth, root))
        cp = self.score(depth, root)
        best = chess.Move.from_uci(root or self.pv_uci or next(iter(board.legal_moves)).uci())
        return {"score": chess.engine.PovScore(chess.engine.Cp(cp), board.turn), "pv": [best]}


def cp_for_win(win):
    """Centipawns that win_chance maps to the given win chance (inverse of the formula)."""
    import math
    return round(math.log(win / (1 - win)) / 0.00368208)


def line_board(text):
    board = chess.Board()
    for san in text.split():
        board.push_san(san)
    return board.fen()


def decide_with(scores, board_text="d4 Nc6"):
    board = chess.Board(line_board(board_text))
    return openings.call_position(Stub(scores), board)


def test_keep_when_a_setup_move_is_near_the_best():
    call = decide_with(lambda d, r: 50 if r is None or r == "g1f3" else -300)
    assert call.answer == "keep" and call.setup_move == "g1f3" and call.setup_loss < 0.01


def test_react_when_every_setup_move_loses_a_lot():
    # d4 e5: the best move takes the pawn, every setup move loses 100 centipawns or more
    call = decide_with(lambda d, r: 200 if r is None else -100, "d4 e5")
    assert call.answer == "react" and call.setup_loss >= MISTAKE
    assert call.best_uci and call.best_line


def test_unclear_positions_are_dropped():
    # a loss between the two lines, away from both borders, is unclear
    best, setup = cp_for_win(0.60), cp_for_win(0.525)
    assert decide_with(lambda d, r: best if r is None else setup) is None


def test_already_lost_positions_are_dropped():
    assert decide_with(lambda d, r: -800 if r is None else -900) is None


def test_move_only_when_no_setup_move_is_legal():
    # 1.d4 e6 2.c4 Bb4+: White is in check and no setup move answers it
    board = chess.Board(line_board("d4 e6 c4 Bb4+"))
    stub = Stub(lambda d, r: 40)
    call = openings.call_position(stub, board)
    assert call.answer == "none" and call.setup_move is None and call.setup_loss is None
    assert all(root is None for _, root in stub.calls)     # only the best move is searched


def test_a_close_call_is_searched_again_at_depth_20_and_the_deeper_result_decides():
    near_keep = 0.06   # 0.01 over the keep line: within the border band
    best = cp_for_win(0.60)
    shallow_setup = cp_for_win(0.60 - near_keep)

    def score(depth, root):
        if root is None:
            return best
        return shallow_setup if depth == 16 else best      # at depth 20 the setup move is as good

    stub = Stub(score)
    call = openings.call_position(stub, chess.Board(line_board("d4 Nc6")))
    assert call.answer == "keep"
    assert 20 in {d for d, _ in stub.calls}


def test_a_clear_call_is_not_searched_again():
    stub = Stub(lambda d, r: 50 if r is None else 50)
    openings.call_position(stub, chess.Board(line_board("d4 Nc6")))
    assert {d for d, _ in stub.calls} == {16}


def test_the_deeper_search_can_turn_a_keep_into_react():
    best = cp_for_win(0.60)

    def score(depth, root):
        if root is None:
            return best
        return cp_for_win(0.55) if depth == 16 else cp_for_win(0.49)

    call = openings.call_position(Stub(score), chess.Board(line_board("d4 Nc6")))
    assert call.answer == "react"


def test_borderline_that_stays_unclear_at_depth_20_is_dropped():
    best = cp_for_win(0.60)

    def score(depth, root):
        if root is None:
            return best
        return cp_for_win(0.55) if depth == 16 else cp_for_win(0.52)

    assert openings.call_position(Stub(score), chess.Board(line_board("d4 Nc6"))) is None


# --- Records ---

def game(text, color="white", result="resigned", rules="chess", headers=None, url="https://www.chess.com/game/live/1"):
    owner = {"username": OWNER, "rating": 300, "result": result}
    rival_result = "win" if result != "win" else "resigned"
    rival = {"username": RIVAL, "rating": 300, "result": rival_result}
    return game_from_api({
        "url": url, "pgn": pgn_of(text, headers), "time_class": "rapid", "time_control": "900+10",
        "rated": True, "rules": rules,
        "white": owner if color == "white" else rival,
        "black": owner if color == "black" else rival,
    })


def test_record_counts_results_from_the_chess_com_codes():
    games = [
        game("d4 Nc6 Nf3", result="win", url="u1"),
        game("d4 Nc6 Nf3", result="agreed", url="u2"),
        game("d4 Nc6 Nf3", result="repetition", url="u3"),
        game("d4 Nc6 Nf3", result="resigned", url="u4"),
        game("d4 Nc6 Nf3", result="timeout", url="u5"),
        game("d4 e6 c4", result="win", url="u6"),                       # another card
        game("d4 Nc6 Nf3", color="black", result="win", url="u7"),       # the owner is Black: not this card
        game("d4 Nc6 Nf3", result="win", rules="chess960", url="u8"),    # not standard chess
        game("d4 Nc6 Nf3", result="win", url="u9",
             headers={"SetUp": "1", "FEN": "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"}),
    ]
    rec = openings.record("W_Nc6", games, OWNER)
    assert (rec.games, rec.wins, rec.draws, rec.losses) == (5, 1, 2, 2)
    assert rec.score == pytest.approx(0.4)
    assert rec.text().startswith("Your record: 5 games, won 1, drew 2, lost 2")
    assert "few games" not in rec.text()          # five games is enough for the plain line
    assert "few games, so this is a rough guide" in openings.record("W_Nc6", games[:4], OWNER).text()


def test_record_text_for_many_games_and_for_none():
    games = [game("d4 e5 dxe5", result="win" if i < 9 else "resigned", url=f"u{i}") for i in range(28)]
    rec = openings.record("W_e5", games, OWNER)
    assert rec.text().startswith("Your record: 28 games, won 9, lost 19")
    assert "few games" not in rec.text()
    none = openings.record("W_e5", [], OWNER)
    assert none.games == 0 and "0 games" in none.text() and "few games" in none.text()


def test_record_skips_unreadable_games():
    broken = game("d4 Nc6 Nf3", url="b")
    broken.pgn = "1. d4 Nc6 2. Qxe5"
    assert openings.record("W_Nc6", [broken], OWNER).games == 0


def test_every_card_has_a_trigger_and_the_other_way_round():
    from src.trainer.openings_cards import CARDS
    assert set(openings.TRIGGERS) == set(CARDS)
