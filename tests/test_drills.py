import time
from dataclasses import replace

import chess
import pytest

from src.engine import analyze_game
from src.trainer import drills as drills_module
from src.trainer.drills import BASIC_MATES, drill_id, make_drills
from src.trainer.judge import judge_move
from tests.trainer_helpers import OWNER, make_game, pgn_from_fen

pytestmark = pytest.mark.engine

DEPTH = 8
HANGING = "4q1k1/ppp2pbp/6p1/8/3NP3/8/PPP2PPP/3Q2K1 w - - 0 1"  # Qe2 leaves the knight loose
MATE_ONE = "6k1/5ppp/8/8/8/8/5PPP/R5K1 w - - 0 1"
OPENING = ("e2e4 e7e5 g1f3 b8c6 f1c4 g8f6 d2d3 f8c5 c2c3 d7d6 e1g1 e8g8 "
           "f1e1 a7a6 c4b3 c8e6 b1d2 d8e7").split()


def analysed(engine, pgn, url, owner_color="white", won=False):
    game = make_game(pgn, owner_color, url, won)
    return game, analyze_game(pgn, url, depth=DEPTH, engine=engine)


@pytest.fixture(scope="module")
def dec19(sf, dec19_pgn):
    """The December 19 game, analysed, and the drills made from it (local time: US Central)."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("TZ", "America/Chicago")
        time.tzset()
        game, analysis = analysed(sf, dec19_pgn, "https://www.chess.com/game/live/1", "black", True)
        game.black_username = OWNER
        drills = make_drills([game], [analysis], OWNER, sf)
    time.tzset()
    return game, analysis, drills


def test_december_19_game_gives_the_mate_in_one(dec19):
    mate = [d for d in dec19[2] if d.kind == "find" and d.mate_in == 1]
    assert len(mate) == 1
    d = mate[0]
    assert (d.skill, d.point, d.color) == ("see", "mate", "black")
    assert d.move_number == 41
    assert (d.best_uci, d.played_uci) == ("h6a6", "b3b7")  # Ra6 mates, Qb7+ does not
    assert d.game_date == "2026-12-19"  # the game ended after midnight in UTC
    assert d.id == drill_id("find", d.fen)


def test_mate_in_one_judging_on_the_made_drill(sf, dec19):
    d = next(d for d in dec19[2] if d.mate_in == 1 and d.kind == "find")
    assert judge_move(sf, d, d.fen, "h6a6").passed
    assert not judge_move(sf, d, d.fen, "b3b7").passed


def test_game_date_follows_the_local_clock(monkeypatch):
    headers = {"EndDate": "2026.12.20", "EndTime": "02:36:10", "Date": "2026.12.20"}
    for zone, day in (("America/Chicago", "2026-12-19"), ("Asia/Tokyo", "2026-12-20")):
        monkeypatch.setenv("TZ", zone)
        time.tzset()
        assert drills_module._game_date(headers) == day
    monkeypatch.undo()
    time.tzset()
    assert drills_module._game_date({"Date": "2026.03.04"}) == "2026-03-04"
    assert drills_module._game_date({}) == ""


def test_drills_are_unique_and_every_position_is_playable(dec19):
    drills = dec19[2]
    assert len({d.id for d in drills}) == len(drills)
    for d in drills:
        board = chess.Board(d.replay["mistake_fen"] if d.replay else d.fen)
        assert chess.Move.from_uci(d.best_uci) in board.legal_moves
        assert d.best_line[0] == d.best_uci
        assert d.skill in ("see", "safe", "convert")


def test_piece_left_hanging_by_another_piece_is_a_safe_drill(sf):
    pgn = pgn_from_fen(HANGING, "d1e2", "g7d4")
    game, analysis = analysed(sf, pgn, "https://x/hang")
    found = [d for d in make_drills([game], [analysis], OWNER, sf) if d.kind == "find"]
    assert [(d.skill, d.point, d.played_uci) for d in found] == [("safe", "save_piece", "d1e2")]
    assert found[0].mate_in is None


def test_winning_a_queen_is_see_even_with_a_pawn_left_loose(sf):
    fen = "rn2kbnr/ppp1pppp/3q4/3p1b2/3P1B2/2P5/PP2PPPP/RN1QKBNR w KQkq - 1 4"
    game, analysis = analysed(sf, pgn_from_fen(fen, "g1f3", "d6f4"), "https://x/queen")
    analysis.moves[0] = replace(analysis.moves[0], win_loss=0.5, category="blunder", fen=fen,
                                best_move_uci="f4d6")
    found = [d for d in make_drills([game], [analysis], OWNER, sf) if d.kind == "find"]
    assert [(d.skill, d.point) for d in found] == [("see", "win_piece")]


def test_no_drill_is_made_from_a_lost_position(sf):
    lost = "4k3/8/8/8/8/q7/7K/r7 w - - 0 1"
    game, analysis = analysed(sf, pgn_from_fen(lost, "h2g2", "a3b2"), "https://x/lost")
    # Pretend the scan called the move a big mistake; the position is already lost.
    analysis.moves[0] = replace(analysis.moves[0], win_loss=0.5, category="blunder", fen=lost,
                                best_move_uci="h2g1")
    assert [d for d in make_drills([game], [analysis], OWNER, sf) if d.kind == "find"] == []


def test_a_mistake_whose_move_passes_is_dropped_and_becomes_a_finish(sf, dec19_pgn):
    # The owner plays the mate; pretend the scan wrongly called it a big mistake.
    pgn = pgn_from_fen("6k1/5ppp/8/8/8/8/5PPP/R5K1 w - - 0 1", "a1a8")
    game, analysis = analysed(sf, pgn, "https://x/passes")
    move = analysis.moves[0]
    analysis.moves[0] = replace(move, win_loss=0.5, category="blunder", fen=MATE_ONE,
                                best_move_uci="a1a8", missed_mate_in_one=True)
    made = make_drills([game], [analysis], OWNER, sf)
    assert [d.kind for d in made] == ["finish"]
    assert made[0].fen == MATE_ONE
    assert made[0].mate_in == 1 and made[0].skill == "convert"


def test_replay_starts_two_owner_moves_before_the_mistake(sf):
    # Owner (white) blunders the knight on move 3 of this game.
    fen = "4q1k1/ppp2pbp/6p1/8/3NP3/8/PPP2PPP/3Q2K1 w - - 0 1"
    game, analysis = analysed(sf, pgn_from_fen(
        fen, "g1h1", "g8h8", "h1g1", "h8g8", "d1e2", "g7d4"), "https://x/replay")
    made = make_drills([game], [analysis], OWNER, sf)
    find = next(d for d in made if d.kind == "find")
    replay = next(d for d in made if d.kind == "replay")
    assert find.played_uci == "d1e2"
    assert replay.replay["moves"] == ["g1h1", "g8h8", "h1g1", "h8g8"]
    assert replay.replay["mistake_fen"] == find.fen
    assert replay.fen == fen and replay.color == "white"
    board = chess.Board(replay.fen)
    for uci in replay.replay["moves"]:
        board.push_uci(uci)
    assert board.fen() == find.fen


def test_replay_is_later_when_the_game_is_too_short(sf):
    game, analysis = analysed(sf, pgn_from_fen(HANGING, "d1e2", "g7d4"), "https://x/short")
    made = make_drills([game], [analysis], OWNER, sf)
    replay = next(d for d in made if d.kind == "replay")
    assert replay.replay["moves"] == [] and replay.fen == HANGING


def test_only_the_newest_games_get_a_replay(sf, monkeypatch):
    monkeypatch.setattr(drills_module, "REPLAY_GAMES", 1)
    games, analyses = [], []
    for n, day in enumerate(("01", "02")):
        pgn = pgn_from_fen(HANGING, "d1e2", "g7d4").replace(
            '[Event', f'[EndDate "2026.12.{day}"]\n[EndTime "10:00:00"]\n[Event')
        game, analysis = analysed(sf, pgn, f"https://x/new{n}")
        games.append(game)
        analyses.append(analysis)
    replays = [d for d in make_drills(games, analyses, OWNER, sf) if d.kind == "replay"]
    assert [d.game_url for d in replays] == ["https://x/new1"]


# --- Quiet drills ---

@pytest.fixture(scope="module")
def opening(sf):
    pgn = pgn_from_fen(chess.Board().fen(), *OPENING)
    game, analysis = analysed(sf, pgn, "https://x/opening")
    return game, analysis


def quiet_of(engine, opening, analysis=None):
    game, base = opening
    return [d for d in make_drills([game], [analysis or base], OWNER, engine) if d.kind == "quiet"]


def test_quiet_drills_follow_the_rules(sf, opening):
    game, analysis = opening
    quiet = quiet_of(sf, opening)
    assert 1 <= len(quiet) <= 2
    loss_at = {fen: m.win_loss for fen, m in zip(_fens(game), analysis.moves)}
    for d in quiet:
        assert d.move_number > 5
        assert (d.skill, d.point, d.mate_in) == ("see", "none", None)
        assert not chess.Board(d.fen).is_check()
        assert loss_at[d.fen] < 0.03


def _fens(game):
    import io

    import chess.pgn

    pgn = chess.pgn.read_game(io.StringIO(game.pgn))
    board = pgn.board()
    for move in pgn.mainline_moves():
        yield board.fen()
        board.push(move)


def test_no_quiet_drill_when_the_owner_move_lost_ground(sf, opening):
    game, analysis = opening
    worse = replace(analysis, moves=[replace(m, win_loss=0.04) for m in analysis.moves])
    assert quiet_of(sf, opening, worse) == []


def test_no_quiet_drill_before_move_six(sf):
    pgn = pgn_from_fen(chess.Board().fen(), *OPENING[:10])  # five moves each
    game, analysis = analysed(sf, pgn, "https://x/early")
    assert [d for d in make_drills([game], [analysis], OWNER, sf) if d.kind == "quiet"] == []


def test_no_quiet_drill_with_fewer_than_four_good_moves(sf, opening, monkeypatch):
    monkeypatch.setattr(drills_module, "QUIET_MIN_MOVES", 30)
    assert quiet_of(sf, opening) == []


def test_no_quiet_drill_when_a_mate_in_three_exists(sf):
    ply = drills_module._Ply(MATE_ONE, "a1a8", 20)
    game = make_game("1. a4", "white")
    assert drills_module._quiet_drill(sf, game, "white", ply, "2026-12-19") is None


def test_quiet_candidates_skip_checks_early_moves_and_losses(sf):
    # Morphy's opera game, owner Black: in check on moves 11, 15 and 16.
    moves = ("e4 e5 Nf3 d6 d4 Bg4 dxe5 Bxf3 Qxf3 dxe5 Bc4 Nf6 Qb3 Qe7 Nc3 c6 Bg5 b5 Nxb5 cxb5 "
             "Bxb5+ Nbd7 O-O-O Rd8 Rxd7 Rxd7 Rd1 Qe6 Bxd7+ Nxd7 Qb8+ Nxb8 Rd8#").split()
    board = chess.Board()
    ucis = []
    for san in moves:
        move = board.parse_san(san)
        ucis.append(move.uci())
        board.push(move)
    game, analysis = analysed(sf, pgn_from_fen(chess.Board().fen(), *ucis), "https://x/opera",
                              "black")
    plies = drills_module._plies(game.pgn)
    owner = [i for i, m in enumerate(analysis.moves) if m.color == "black"]
    candidates = drills_module._quiet_candidates(plies, analysis, owner)
    assert candidates
    assert all(plies[i].number > 5 for i in candidates)
    assert not any(chess.Board(plies[i].fen).is_check() for i in candidates)
    checked = [i for i in owner if chess.Board(plies[i].fen).is_check()]
    assert len(checked) >= 2 and not set(checked) & set(candidates)
    worse = replace(analysis, moves=[replace(m, win_loss=0.03) for m in analysis.moves])
    assert drills_module._quiet_candidates(plies, worse, owner) == []


# --- Finish starts ---

KQ_K = "7k/8/8/8/8/5Q2/8/K7 w - - 0 1"


def kq_game(sf, url, won):
    pgn = pgn_from_fen(KQ_K, "f3b7", "h8g8")
    return analysed(sf, pgn, url, "white", won)


def test_finish_start_is_one_per_game_and_unwon_games_come_first(sf):
    won, won_a = kq_game(sf, "https://x/won", True)
    lost, lost_a = kq_game(sf, "https://x/notwon", False)
    made = make_drills([won, lost], [won_a, lost_a], OWNER, sf)
    finishes = [d for d in made if d.kind == "finish"]
    # Both games reach the same position; the duplicate goes, the game not won stays.
    assert [(d.fen, d.game_url) for d in finishes] == [(KQ_K, "https://x/notwon")]
    assert (finishes[0].skill, finishes[0].point) == ("convert", "none")


def test_finish_start_keeps_the_first_qualifying_position_only(sf):
    pgn = pgn_from_fen(KQ_K, "f3b7", "h8g8", "b7a7", "g8h8")
    game, analysis = analysed(sf, pgn, "https://x/two")
    finishes = [d for d in make_drills([game], [analysis], OWNER, sf) if d.kind == "finish"]
    assert len(finishes) == 1


def test_finish_start_needs_a_clear_win(sf):
    pgn = pgn_from_fen(chess.Board().fen(), *OPENING)
    game, analysis = analysed(sf, pgn, "https://x/level")
    assert [d for d in make_drills([game], [analysis], OWNER, sf) if d.kind == "finish"] == []


# --- Basic mates ---

def test_basic_mates_cover_three_setups_with_three_starts_each():
    assert len(BASIC_MATES) == 9
    kinds = []
    for d in BASIC_MATES:
        pieces = sorted(p.symbol() for p in chess.Board(d.fen).piece_map().values() if p.color and p.piece_type != chess.KING)
        kinds.append("".join(pieces))
    assert sorted(set(kinds)) == ["Q", "R", "RR"]
    assert all(kinds.count(k) == 3 for k in set(kinds))


@pytest.mark.parametrize("drill", BASIC_MATES, ids=lambda d: d.fen)
def test_every_basic_mate_start_is_legal_and_playable(drill):
    board = chess.Board(drill.fen)
    assert board.is_valid()
    assert board.turn == chess.WHITE and drill.color == "white"
    assert not board.is_check()
    assert not board.is_game_over()  # no stalemate, no mate, no draw
    assert board.occupied_co[chess.BLACK] == board.kings & board.occupied_co[chess.BLACK]  # lone king
    move = chess.Move.from_uci(drill.best_uci)
    assert move in board.legal_moves
    board.push(move)
    assert not board.is_stalemate()
    assert (drill.kind, drill.skill, drill.point) == ("basic", "convert", "mate")


# --- Review fixes: wrong lessons ---

def _ply(fen, uci, number=20):
    return drills_module._Ply(fen, uci, number)


def test_no_quiet_drill_when_a_piece_can_be_won(fresh):
    sf = fresh
    # Nxf2 wins a rook for a knight: "nothing was wrong here" would teach the wrong lesson
    game = make_game("1. a4", "black")
    fen = "r5k1/2p2pbp/1pbp2p1/6N1/PB4nP/1PP3P1/3PPR2/RN2K3 b - - 0 1"
    assert drills_module._quiet_drill(sf, game, "black", _ply(fen, "h7h6"), "2026-12-19") is None
    queen = "rnb1kb1r/p1pp2pp/3q4/1p6/4nB2/2PBP3/PP3PPP/RN1QK1NR w KQkq - 0 1"  # Bxd6 takes the queen
    game = make_game("1. a4", "white")
    assert drills_module._quiet_drill(sf, game, "white", _ply(queen, "d1c2"), "2026-12-19") is None


def test_no_quiet_drill_from_a_lost_position(fresh):
    sf = fresh
    game = make_game("1. a4", "white")
    lost = "2k5/7R/P4r2/1K6/2r5/1b6/8/8 w - - 0 1"  # a rook against two rooks and a bishop
    assert drills_module._quiet_drill(sf, game, "white", _ply(lost, "a6a7"), "2026-12-19") is None


@pytest.mark.parametrize("fen, color, played", [
    ("r1b5/ppp1kNb1/2n2n1p/8/2p5/6P1/PP2PPBP/RN3RK1 w - - 0 1", "white", "a2a3"),  # Bxc6 loses the f7 knight
])
def test_win_piece_needs_the_deeper_search_to_agree(fresh, fen, color, played):
    sf = fresh
    game = make_game("1. a4", color)
    found = drills_module._find_drill(sf, game, color, _ply(fen, played), "2026-12-19")
    assert found is None or found.point != "win_piece"


def test_a_real_win_of_a_piece_is_still_a_win_piece_drill(sf):
    fen = "4k3/8/8/3q4/8/8/8/3QK3 w - - 0 1"
    game = make_game("1. a4", "white")
    found = drills_module._find_drill(sf, game, "white", _ply(fen, "e1f1"), "2026-12-19")
    assert found and found.point == "win_piece"


def test_stored_drills_are_checked_against_the_current_rules(fresh):
    sf = fresh
    quiet = drills_module.Drill(
        id="q", skill="see", kind="quiet", fen="r5k1/2p2pbp/1pbp2p1/6N1/PB4nP/1PP3P1/3PPR2/RN2K3 b - - 0 1",
        color="black", best_uci="g4f2", best_line=["g4f2"], played_uci="h7h6", mate_in=None,
        point="none", game_url="", game_date="2026-12-19", move_number=20)
    assert not drills_module.still_valid(sf, quiet)
    win = replace(quiet, id="w", kind="find", point="win_piece",
                  fen="r1b5/ppp1kNb1/2n2n1p/8/2p5/6P1/PP2PPBP/RN3RK1 w - - 0 1", color="white",
                  best_uci="g2c6", best_line=["g2c6"])
    assert not drills_module.still_valid(sf, win)
    mate = make_drill_for_valid()
    assert drills_module.still_valid(sf, mate)


def make_drill_for_valid():
    from tests.trainer_helpers import make_drill
    return make_drill(MATE_ONE, "a1a8", mate_in=1)


QUIET_WITH_A_CAPTURE = [
    # Bxd1 takes the queen
    ("rn1qk2r/ppp1pp1p/3p1np1/8/1P1PP1bN/2P5/Pb3P1P/1N1QKB1R b Kkq - 1 8", "g4d1", "g8h8"),
    # Qxd2 wins a rook
    ("5rk1/ppp2p1p/2n5/1P3pq1/4P1P1/1Q6/P2R3P/b5K1 b - - 0 19", "g5d2", "g8h8"),
    # exf5 wins a bishop
    ("3rk1nr/ppp2ppp/3b4/4NbB1/2p1P3/6P1/PPK2PBP/RN5R w k - 1 13", "e4f5", "e5c4"),
]


@pytest.mark.parametrize("fen, best, played", QUIET_WITH_A_CAPTURE)
def test_a_stored_quiet_drill_is_dropped_when_a_capture_wins_material(fresh, fen, best, played):
    from tests.trainer_helpers import make_drill
    drill = make_drill(fen, best, kind="quiet", point="none", played=played)
    assert not drills_module.still_valid(fresh, drill)


@pytest.mark.parametrize("fen, best, played", QUIET_WITH_A_CAPTURE)
def test_no_quiet_drill_is_made_when_a_capture_wins_material(fresh, fen, best, played):
    color = "white" if chess.Board(fen).turn else "black"
    game = make_game("1. a4", color)
    assert drills_module._quiet_drill(fresh, game, color, _ply(fen, played), "2026-12-19") is None


def test_a_line_cut_off_before_it_settles_still_counts_a_taken_piece():
    board = chess.Board("rnbqkbnr/ppp1pppp/8/3p4/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2")
    wins = drills_module._line_wins_material
    assert drills_module.line_gain(board, ["e4d5"], chess.WHITE) is None  # not settled: Qxd5 is loose
    assert not wins(board, ["e4d5"], chess.WHITE)  # a pawn is not a piece
    knight = chess.Board("4k3/8/8/3n4/4P3/8/8/4K3 w - - 0 1")  # exd5 takes a knight
    assert wins(knight, ["e4d5"], chess.WHITE)
    quiet = chess.Board("4k3/8/8/8/8/8/8/R3K3 w - - 0 1")
    assert not wins(quiet, ["a1a2"], chess.WHITE)


def test_a_quiet_drill_must_stay_quiet_in_the_deeper_search(monkeypatch):
    board = chess.Board("4k3/8/8/3q4/8/8/8/3QK3 w - - 0 1")  # Qxd5+ takes the queen
    depths = []
    deep_line = []

    class Deep:
        def analyse(self, b, limit, multipv=1, game=None):
            depths.append(limit.depth)
            return [{"score": chess.engine.PovScore(chess.engine.Cp(0), b.turn), "pv": deep_line}]

    engine = Deep()
    quiet = ["e1f1"]
    deep_line[:] = [chess.Move.from_uci("d1d5")]  # a line cut off right after the capture
    assert not drills_module._quiet_playable(engine, board, 0.5, quiet, chess.WHITE)
    assert depths and all(d >= 20 for d in depths)
    deep_line[:] = [chess.Move.from_uci("e1f1")]
    assert drills_module._quiet_playable(engine, board, 0.5, quiet, chess.WHITE)
    assert not drills_module._quiet_playable(engine, board, 0.5, ["d1d5"], chess.WHITE)  # first search


def test_a_win_must_hold_in_the_deeper_search(monkeypatch):
    from src.trainer.judge import Evaluation
    board = chess.Board("4k3/8/8/3q4/8/8/8/3QK3 w - - 0 1")  # Qxd5+ wins the queen
    wins = [chess.Move.from_uci("e8f8")]
    unsettled = []  # a line that never reaches a quiet position proves nothing
    depths = []

    def fake(engine, b, color, depth=16):
        depths.append(depth)
        return Evaluation(0.99, None, answer[0])
    monkeypatch.setattr(drills_module, "evaluate", fake)
    answer = [unsettled]
    assert drills_module.wins_material_deeper(None, board, "d1d5", chess.WHITE) is False
    answer = [wins]
    assert drills_module.wins_material_deeper(None, board, "d1d5", chess.WHITE) is True
    assert depths and all(d >= 20 for d in depths)


# --- make_drills hands over the drills of one game at a time ---

def test_drills_come_game_by_game_and_games_not_won_go_first(sf):
    won, won_a = kq_game(sf, "https://x/won", True)
    lost, lost_a = kq_game(sf, "https://x/notwon", False)
    unread = make_game(pgn_from_fen(KQ_K, "f3b7"), "white", "https://x/unread")  # no analysis
    got = []
    made = make_drills([won, unread, lost], [won_a, lost_a], OWNER, sf,
                       on_game=lambda game, drills: got.append((game.url, [d.kind for d in drills])))
    # The game not won comes first and keeps the finish; the duplicate in the won game goes.
    assert got == [("https://x/unread", []), ("https://x/notwon", ["finish"]), ("https://x/won", [])]
    assert [d.game_url for d in made] == ["https://x/notwon"]


def test_several_engines_give_the_same_drills_in_the_same_order(sf, fresh):
    games, analyses = [], []
    for n in range(6):
        game, analysis = kq_game(sf, f"https://x/g{n}", n % 2 == 0)
        games.append(game)
        analyses.append(analysis)
    def shape(into):  # the engines may differ on the best move, not on which drills there are
        return lambda g, d: into.append((g.url, [(x.kind, x.fen) for x in d]))
    one, many = [], []
    make_drills(games, analyses, OWNER, sf, on_game=shape(one))
    make_drills(games, analyses, OWNER, sf, extra_engines=[fresh], on_game=shape(many))
    assert many == one and [u for u, _ in many][:3] == ["https://x/g1", "https://x/g3", "https://x/g5"]


def test_an_interrupted_make_keeps_the_games_already_handed_over(sf):
    games, analyses = [], []
    for n in range(4):
        game, analysis = kq_game(sf, f"https://x/s{n}", False)
        games.append(game)
        analyses.append(analysis)
    got = []

    def stop_after_two(game, drills):
        got.append(game.url)
        if len(got) == 2:
            raise KeyboardInterrupt
    with pytest.raises(KeyboardInterrupt):
        make_drills(games, analyses, OWNER, sf, on_game=stop_after_two)
    assert got == ["https://x/s0", "https://x/s1"]
