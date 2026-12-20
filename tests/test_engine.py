import random
import sys
import time

import chess
import chess.pgn
import pytest

from src import engine as eng
from src.engine import EngineMissing, GameAnalysis, MoveAnalysis
from src.scoring import SCORING_VERSION

DEPTH = 8
USER = "superkami32"
URL = "https://www.chess.com/game/live/190195869940"

engine_only = pytest.mark.engine


def pgn_from_fen(fen: str, *ucis: str) -> str:
    """A PGN that starts from `fen` and plays the given moves."""
    game = chess.pgn.Game()
    game.setup(fen)
    node = game
    for uci in ucis:
        node = node.add_variation(chess.Move.from_uci(uci))
    return str(game)


def raw_game(pgn: str, url: str = URL) -> dict:
    """The shape of one Chess.com API game."""
    return {
        "url": url, "pgn": pgn, "time_class": "rapid", "time_control": "900+10",
        "rated": True, "rules": "chess", "end_time": 1797737770,
        "eco": "https://www.chess.com/openings/Pirc-Defense",
        "accuracies": {"white": 45.14, "black": 53.09},
        "white": {"username": "Usamie10", "rating": 265, "result": "checkmated"},
        "black": {"username": USER, "rating": 317, "result": "win"},
    }


# --- Cache, workers and errors (no Stockfish needed) ---

class FakeEngine:
    def __init__(self, name):
        self.id = {"name": name}

    def quit(self):
        pass


@pytest.fixture
def fake(monkeypatch, tmp_path):
    """Replace the engine and the analysis with fakes; record the calls."""
    state = {"name": "FakeFish 1", "calls": [], "delay": lambda url: 0}
    monkeypatch.setattr(eng, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(eng, "_open_engine", lambda: FakeEngine(state["name"]))

    def fake_analyze(pgn, url, depth=12, engine=None):
        state["calls"].append(url)
        time.sleep(state["delay"](url))
        return GameAnalysis(game_url=url, moves=[], depth=depth,
                            engine=engine.id["name"], scoring_version=eng.SCORING_VERSION)

    monkeypatch.setattr(eng, "analyze_game", fake_analyze)
    state["dir"] = tmp_path
    return state


def run(games, **kwargs):
    return eng.analyze_games(games, **kwargs)


def test_cache_is_used_when_nothing_changed(fake):
    run([("1. e4", "https://x/1")], depth=10)
    run([("1. e4", "https://x/1")], depth=10)
    assert fake["calls"] == ["https://x/1"]


@pytest.mark.parametrize("change", ["depth", "engine", "scoring_version"])
def test_cache_redone_when_settings_differ(fake, monkeypatch, change):
    run([("1. e4", "https://x/1")], depth=10)
    kwargs = {"depth": 10}
    if change == "depth":
        kwargs["depth"] = 12
    elif change == "engine":
        fake["name"] = "FakeFish 2"
    else:
        monkeypatch.setattr(eng, "SCORING_VERSION", SCORING_VERSION + 1)
    result = run([("1. e4", "https://x/1")], **kwargs)
    assert fake["calls"] == ["https://x/1", "https://x/1"]
    assert result[0].depth == kwargs["depth"]


@pytest.mark.parametrize("content", [
    "{not json",
    "",
    "[]",
    '{"game_url": "https://x/1", "moves": [{"move_number": 1}]}',
    '{"game_url": "https://x/1", "moves": []}',  # old format: no depth or version
])
def test_damaged_or_old_cache_is_redone(fake, content):
    (fake["dir"] / eng._cache_key("https://x/1")).write_text(content)
    result = run([("1. e4", "https://x/1")], depth=10)
    assert fake["calls"] == ["https://x/1"]
    assert result[0].game_url == "https://x/1"
    # and the cache file was repaired
    run([("1. e4", "https://x/1")], depth=10)
    assert fake["calls"] == ["https://x/1"]


def test_cache_write_is_atomic(fake, monkeypatch):
    def broken_replace(src, dst):
        raise OSError("disk full")

    monkeypatch.setattr(eng.os, "replace", broken_replace)
    analysis = GameAnalysis("https://x/1", [], 10, "FakeFish 1", SCORING_VERSION)
    with pytest.raises(OSError):
        eng.save_cache(analysis)
    assert list(fake["dir"].iterdir()) == []


def test_order_is_kept_with_several_workers(fake):
    urls = [f"https://x/{i}" for i in range(12)]
    delays = {u: random.Random(i).random() * 0.05 for i, u in enumerate(urls)}
    fake["delay"] = delays.get
    progress = []
    result = run([("1. e4", u) for u in urls], workers=4,
                 progress_callback=lambda i, n, cached=False: progress.append((i, n, cached)))
    assert [a.game_url for a in result] == urls
    assert [p[0] for p in progress] == list(range(1, 13))
    assert {p[1] for p in progress} == {12}


def test_cached_games_report_progress_and_keep_order(fake):
    run([("1. e4", "https://x/2")])
    progress = []
    result = run([("1. e4", "https://x/1"), ("1. e4", "https://x/2")], workers=2,
                 progress_callback=lambda i, n, cached=False: progress.append((i, cached)))
    assert [a.game_url for a in result] == ["https://x/1", "https://x/2"]
    assert (1, True) in progress or (2, True) in progress


def test_workers_default_is_capped_at_eight(fake, monkeypatch):
    opened = []
    monkeypatch.setattr(eng, "_open_engine", lambda: opened.append(1) or FakeEngine("FakeFish 1"))
    monkeypatch.setattr(eng.os, "cpu_count", lambda: 64)
    run([("1. e4", f"https://x/{i}") for i in range(20)])
    assert len(opened) == 8


def test_missing_engine_raises(monkeypatch, tmp_path):
    monkeypatch.setattr(eng, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(eng, "STOCKFISH_PATH", "/nonexistent/stockfish")
    with pytest.raises(EngineMissing) as err:
        eng.analyze_games([("1. e4 e5", "https://x/1")])
    assert str(err.value) == "Stockfish not found. Install it with: sudo apt install stockfish"
    assert isinstance(err.value, RuntimeError)


# --- Real analysis (needs Stockfish) ---

@pytest.fixture(scope="module")
def dec19(request):
    from src.engine import analyze_game
    pgn = (request.config.rootpath / "tests" / "fixtures" / "dec19.pgn").read_text()
    return analyze_game(pgn, URL, depth=DEPTH)


def move_at(analysis, number, color):
    return next(m for m in analysis.moves if m.move_number == number and m.color == color)


@engine_only
def test_game_analysis_records_how_it_was_made(dec19):
    assert dec19.depth == DEPTH
    assert dec19.engine.startswith("Stockfish")
    assert dec19.scoring_version == SCORING_VERSION
    assert len(dec19.moves) == 92


@engine_only
def test_december_19_missed_mate_in_one_on_move_41(dec19):
    move = move_at(dec19, 41, "black")
    assert move.move_san == "Qb7+"
    assert move.played_uci == "b3b7"
    assert move.missed_mate_in_one
    assert move.best_move_san == "Ra6#"
    assert move.best_move_uci == "a1a6" or move.best_move_uci.endswith("a6")
    assert move.fen is not None
    assert move.category == "blunder"
    assert move.win_loss > 0.4


@engine_only
def test_move_fields(dec19):
    first = move_at(dec19, 1, "white")
    assert first.played_uci == "e2e4"
    assert first.clock == pytest.approx(876.7)
    assert all(m.win_loss >= 0 for m in dec19.moves)
    assert all(m.played_uci for m in dec19.moves)
    assert not move_at(dec19, 46, "black").missed_mate_in_one  # it played the mate


@engine_only
def test_category_follows_win_loss(dec19):
    for m in dec19.moves:
        if m.win_loss >= 0.20:
            assert m.category == "blunder"
        elif m.win_loss >= 0.10:
            assert m.category == "mistake"
        elif m.win_loss >= 0.05:
            assert m.category == "inaccuracy"
        else:
            assert m.category == "good"


@engine_only
def test_position_and_best_move_saved_for_every_candidate(dec19):
    for m in dec19.moves:
        if m.category != "good" or m.missed_mate_in_one:
            assert m.fen and m.best_move_uci and m.best_move_san, m
            board = chess.Board(m.fen)
            assert chess.Move.from_uci(m.best_move_uci) in board.legal_moves


@engine_only
def test_big_centipawn_swing_that_keeps_the_win_is_not_a_blunder(dec19):
    # Move 18 white played into a lost position but black has a forced mate either way
    # (mate scores clamp), so only win chance, not centipawns, decides the label.
    for m in dec19.moves:
        if m.cp_loss >= 200 and m.win_loss < 0.05:
            assert m.category == "good"


@engine_only
def test_missed_mate_in_one_kept_with_small_loss(tmp_path):
    fen = "7k/6pp/8/8/8/8/1R4PP/1R4K1 w - - 0 1"  # Rb8# wins at once
    # Depth 12 sees that Rc2 keeps a crushing lead; depth 8 does not.
    analysis = eng.analyze_game(pgn_from_fen(fen, "b2c2"), "https://x/1", depth=12)
    move = analysis.moves[0]
    assert move.missed_mate_in_one
    assert move.category == "good"  # still totally winning
    assert move.win_loss < 0.05
    assert move.fen == fen
    assert move.best_move_uci == "b2b8"
    assert move.best_move_san == "Rb8#"


@engine_only
def test_slower_mate_is_good_and_not_a_missed_mate_in_one():
    fen = "7k/8/5K2/8/8/8/8/R7 w - - 0 1"  # Kg6 mates in 2; Ra7 mates in 4
    analysis = eng.analyze_game(pgn_from_fen(fen, "a1a7"), "https://x/1", depth=DEPTH)
    move = analysis.moves[0]
    assert move.category == "good"
    assert not move.missed_mate_in_one
    assert move.win_loss == pytest.approx(0, abs=1e-9)


@engine_only
def test_delivering_mate_is_not_a_miss():
    fen = "7k/6pp/8/8/8/8/1R4PP/1R4K1 w - - 0 1"
    analysis = eng.analyze_game(pgn_from_fen(fen, "b2b8"), "https://x/1", depth=DEPTH)
    assert not analysis.moves[0].missed_mate_in_one
    assert analysis.moves[0].category == "good"


@engine_only
def test_unreadable_and_empty_games_are_skipped(tmp_path, monkeypatch, dec19_pgn):
    monkeypatch.setattr(eng, "CACHE_DIR", tmp_path)
    short = pgn_from_fen(chess.STARTING_FEN, "e2e4", "e7e5")
    games = [
        ("this is not a pgn", "https://x/garbage"),
        (None, "https://x/none"),
        ('[Event "x"]\n\n*', "https://x/empty"),
        ("1. e4 e5 2. Ke4 Nf6", "https://x/illegal"),
        (short, "https://x/good"),
    ]
    skipped = []
    result = eng.analyze_games(games, depth=4, workers=2, skipped=skipped)
    assert [a.game_url for a in result] == ["https://x/good"]
    assert skipped == ["https://x/garbage", "https://x/none", "https://x/empty", "https://x/illegal"]
    # skipped is optional
    assert len(eng.analyze_games(games, depth=4)) == 1


@engine_only
def test_real_workers_keep_order(tmp_path, monkeypatch):
    monkeypatch.setattr(eng, "CACHE_DIR", tmp_path)
    games = [(pgn_from_fen(chess.STARTING_FEN, *["e2e4", "e7e5", "g1f3", "b8c6"][:n]), f"https://x/{n}")
             for n in (4, 1, 3, 2)]
    result = eng.analyze_games(games, depth=4, workers=3)
    assert [a.game_url for a in result] == [u for _, u in games]
    assert [len(a.moves) for a in result] == [4, 1, 3, 2]


@engine_only
def test_analysis_round_trips_through_the_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(eng, "CACHE_DIR", tmp_path)
    games = [(pgn_from_fen(chess.STARTING_FEN, "e2e4", "e7e5"), "https://x/1")]
    first = eng.analyze_games(games, depth=4)
    calls = []
    monkeypatch.setattr(eng, "analyze_game", lambda *a, **k: calls.append(1))
    second = eng.analyze_games(games, depth=4)
    assert calls == []
    assert second[0].to_dict() == first[0].to_dict()


# --- The old commands still work on the December 19 game ---

@pytest.fixture
def old_commands(monkeypatch, tmp_path, dec19_pgn):
    from src import cli, puzzles, review, report
    monkeypatch.setattr(eng, "CACHE_DIR", tmp_path / "processed")
    for module in (puzzles, review, report):
        monkeypatch.setattr(module, "REPORT_DIR", tmp_path / "reports")
    monkeypatch.setattr(cli, "get_all_games", lambda username, last_n_months=None: [raw_game(dec19_pgn)])

    def run_cli(*args):
        monkeypatch.setattr(sys, "argv", ["chess-profiler", USER, "--depth", str(DEPTH), *args])
        cli.main()
    return run_cli


@engine_only
def test_analyze_command(old_commands, capsys):
    old_commands("--analyze")
    out = capsys.readouterr().out
    assert "Engine Analysis (1 games)" in out
    assert "Total games analyzed: 1" in out


@engine_only
def test_puzzles_command(old_commands, capsys, tmp_path):
    old_commands("--puzzles")
    assert "Generated" in capsys.readouterr().out
    assert list((tmp_path / "reports").glob("*.html"))


@engine_only
def test_review_command(old_commands, capsys):
    old_commands("--review", "2026.12.20")
    assert "Daily Review: 2026.12.20" in capsys.readouterr().out


def test_cli_reports_missing_engine(old_commands, monkeypatch, capsys):
    monkeypatch.setattr(eng, "STOCKFISH_PATH", "/nonexistent/stockfish")
    with pytest.raises(SystemExit) as err:
        old_commands("--analyze")
    assert err.value.code == 1
    assert "Stockfish not found. Install it with: sudo apt install stockfish" in capsys.readouterr().err


def test_cli_lists_unreadable_games(old_commands, monkeypatch, capsys, dec19_pgn):
    from src import cli
    monkeypatch.setattr(cli, "get_all_games",
                        lambda username, last_n_months=None: [raw_game("not a pgn", "https://x/bad")])
    monkeypatch.setattr(eng, "_open_engine", lambda: FakeEngine("FakeFish 1"))
    old_commands("--analyze")
    out = capsys.readouterr().out
    assert "could not be read" in out
    assert "https://x/bad" in out


def test_worst_blunders_sort_by_win_loss_then_cp_loss(monkeypatch):
    from src.models import game_from_api
    from src.profiler import build_profile, enrich_with_analysis

    def move(number, win_loss, cp_loss):
        return MoveAnalysis(
            move_number=number, color="black", move_san="x", eval_before=0, eval_after=0,
            best_move_san="y", cp_loss=cp_loss, category="blunder", win_loss=win_loss,
            played_uci="a2a3", best_move_uci="a2a4", fen="f")

    analysis = GameAnalysis(URL, [move(1, 0.30, 9000), move(2, 0.50, 300), move(3, 0.30, 9500)],
                            DEPTH, "Stockfish 16", SCORING_VERSION)
    games = [game_from_api(raw_game("[Date \"2026.12.20\"]\n\n1. e4 *"))]
    profile = build_profile(USER, games)
    enrich_with_analysis(profile, [analysis], games)
    assert [b["move_number"] for b in profile.worst_blunders] == [2, 3, 1]


# --- Review fixes: reproducibility, failing fast, variants, cache identity ---

@engine_only
def test_each_search_is_tagged_with_its_game():
    """Without a game token the engine's hash carries over between games."""
    seen = []

    class Spy:
        def __init__(self, real):
            self.real = real
            self.id = real.id

        def analyse(self, board, limit, **kwargs):
            seen.append(kwargs.get("game"))
            return self.real.analyse(board, limit, **kwargs)

    real = eng._open_engine()
    try:
        eng.analyze_game(pgn_from_fen(chess.STARTING_FEN, "e2e4", "e7e5"), "https://x/1",
                         depth=4, engine=Spy(real))
        first = list(seen)
        seen.clear()
        eng.analyze_game(pgn_from_fen(chess.STARTING_FEN, "d2d4", "d7d5"), "https://x/2",
                         depth=4, engine=Spy(real))
    finally:
        real.quit()
    assert len(set(map(id, first))) == 1 and first[0] is not None
    assert len(set(map(id, seen))) == 1 and seen[0] is not None
    assert first[0] is not seen[0]


@engine_only
def test_result_does_not_depend_on_what_the_engine_analysed_before():
    pgn = pgn_from_fen(chess.STARTING_FEN, "e2e4", "e7e5", "g1f3", "b8c6", "f1b5", "a7a6")
    other = pgn_from_fen(chess.STARTING_FEN, "d2d4", "g8f6", "c2c4", "e7e6")
    fresh = eng._open_engine()
    used = eng._open_engine()
    try:
        alone = eng.analyze_game(pgn, "https://x/1", depth=DEPTH, engine=fresh)
        eng.analyze_game(other, "https://x/2", depth=DEPTH, engine=used)
        after = eng.analyze_game(pgn, "https://x/1", depth=DEPTH, engine=used)
    finally:
        fresh.quit()
        used.quit()
    assert after.to_dict() == alone.to_dict()


def test_failing_game_stops_the_rest_of_the_queue(fake, monkeypatch):
    def fail_first(pgn, url, depth=12, engine=None):
        fake["calls"].append(url)
        time.sleep(0.05)
        if url.endswith("/0"):
            raise OSError("disk full")
        return GameAnalysis(url, [], depth, engine.id["name"], eng.SCORING_VERSION)

    monkeypatch.setattr(eng, "analyze_game", fail_first)
    games = [("1. e4", f"https://x/{i}") for i in range(20)]
    with pytest.raises(OSError):
        run(games, workers=2)
    assert len(fake["calls"]) < 10


def test_variant_games_are_skipped():
    for variant in ("King of the Hill", "Three-check", "Crazyhouse"):
        assert eng._read_game(f'[Variant "{variant}"]\n\n1. e4 e5 *') is None


def test_cli_leaves_non_standard_rules_out_of_the_analysis(monkeypatch):
    from src import cli
    from src.models import game_from_api
    from src.profiler import build_profile  # noqa: F401
    sent = []
    monkeypatch.setattr(cli, "analyze_games", lambda games, **kw: sent.extend(games) or [])
    std = game_from_api(raw_game("1. e4 *", "https://x/std"))
    odds = game_from_api({**raw_game("1. e4 *", "https://x/odds"), "rules": "chess960"})
    cli.run_analysis([std, odds], 4, None)
    assert [g.url for g in sent] == ["https://x/std"]


def test_cache_is_not_shared_by_games_with_the_same_last_url_part(fake):
    run([("1. e4", "https://x/live/1")], depth=10)
    result = run([("1. e4", "https://x/daily/1")], depth=10)
    assert fake["calls"] == ["https://x/live/1", "https://x/daily/1"]
    assert result[0].game_url == "https://x/daily/1"


def test_key_mistake_uses_win_loss_before_cp_loss():
    from src.review import get_key_mistake

    def move(number, win_loss, cp_loss):
        return MoveAnalysis(
            move_number=number, color="black", move_san="x", eval_before=0, eval_after=0,
            best_move_san="y", cp_loss=cp_loss, category="blunder", win_loss=win_loss,
            played_uci="a2a3", best_move_uci="a2a4", fen="f")

    analysis = GameAnalysis(URL, [move(1, 0.01, 8000), move(2, 0.50, 300)],
                            DEPTH, "Stockfish 16", SCORING_VERSION)
    assert get_key_mistake(analysis, "black").move_number == 2
