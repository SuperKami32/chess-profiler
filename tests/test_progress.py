"""Tests for the real-game measurements, built from hand-made analyses (no engine)."""

from dataclasses import replace

import pytest

from src.engine import GameAnalysis, MoveAnalysis
from src.trainer.progress import BASELINE_END, measure
from tests.trainer_helpers import OWNER, make_game

MATE_IN_ONE = 9999


def pgn(date="2026.11.05"):
    return f'[Date "{date}"]\n\n1. e4 e5 *'


def game(url="g1", date="2026.11.05", color="white", won=False, tc="900+10", cls="rapid"):
    g = make_game(pgn(date), owner_color=color, url=url, won=won)
    return replace(g, time_control=tc, time_class=cls)


def move(i, color, before=0, after=0, clock=None, loss=0.0, missed=False, number=None):
    return MoveAnalysis(
        move_number=number or i // 2 + 1, color=color, move_san="x", eval_before=before,
        eval_after=after, best_move_san=None, cp_loss=0, category="good", win_loss=loss,
        clock=clock, missed_mate_in_one=missed,
    )


def from_evals(url, evals, owner="white"):
    """One analysis whose position scores (white's view) are `evals`."""
    moves = [move(i, "white" if i % 2 == 0 else "black", evals[i], evals[i + 1])
             for i in range(len(evals) - 1)]
    return GameAnalysis(url, moves, 12, "SF", 1)


def run(games, analyses):
    return measure(games, analyses, OWNER)


def test_mate_in_one_taken_and_missed():
    taken = move(0, "white", before=MATE_IN_ONE, after=10000)
    missed = move(2, "white", before=MATE_IN_ONE, after=0, missed=True)
    other = move(4, "white", before=300, after=300)
    black = move(1, "black", before=-MATE_IN_ONE, after=-10000)
    ana = GameAnalysis("g1", [taken, black, missed, other], 12, "SF", 1)
    p = run([game()], [ana])
    assert (p.total.mate_one.taken, p.total.mate_one.chances) == (1, 2)
    p = run([game(color="black")], [ana])
    assert (p.total.mate_one.taken, p.total.mate_one.chances) == (1, 1)


def test_big_mistakes_count_and_games():
    ana = GameAnalysis("g1", [move(0, "white", loss=0.2), move(1, "black", loss=0.9),
                              move(2, "white", loss=0.19), move(4, "white", loss=0.5)], 12, "SF", 1)
    ana2 = GameAnalysis("g2", [move(0, "white", loss=0.0)], 12, "SF", 1)
    p = run([game("g1"), game("g2")], [ana, ana2])
    assert (p.total.big_mistakes.count, p.total.big_mistakes.games) == (2, 2)


def test_plus_five_means_four_plies_in_a_row():
    four = from_evals("g1", [0, 500, 600, 700, 800, 0])
    broken = from_evals("g2", [0, 500, 600, 499, 800, 900, 0])
    three = from_evals("g3", [0, 500, 600, 700, 0])
    wins = [game("g1", won=True), game("g2", won=False), game("g3", won=True)]
    p = run(wins, [four, broken, three])
    assert (p.total.won_from_five.won, p.total.won_from_five.chances) == (1, 1)
    p = run([game("g1", won=False)], [four])
    assert (p.total.won_from_five.won, p.total.won_from_five.chances) == (0, 1)


def test_plus_five_from_blacks_side():
    ana = from_evals("g1", [0, -500, -600, -700, -800, 0])
    p = run([game("g1", color="black", won=True)], [ana])
    assert (p.total.won_from_five.won, p.total.won_from_five.chances) == (1, 1)
    p = run([game("g1", color="white", won=True)], [ana])
    assert p.total.won_from_five.chances == 0


def test_under_ten_chances_is_too_few_games():
    games = [game(f"g{i}") for i in range(10)]
    anas = [GameAnalysis(f"g{i}", [move(0, "white", before=MATE_IN_ONE, after=10000)], 12, "SF", 1)
            for i in range(10)]
    few = run(games[:9], anas[:9]).total.mate_one
    assert few.chances == 9 and not few.enough and "too few games" in few.text()
    enough = run(games, anas).total.mate_one
    assert enough.enough and "too few games" not in enough.text() and "10 of 10" in enough.text()


def think_game(tc="600+5", cls="rapid", clocks=None, url="g1"):
    """Owner (white) plays moves 1-10 from 600 s, thinking `clocks[n]` s (default 12) on move n."""
    clocks = clocks or {}
    moves = []
    base = 600.0
    for n in range(1, 11):
        used = clocks.get(n, 12.0)
        base = base + 5 - used
        moves.append(move(2 * n - 2, "white", clock=base, number=n))
        moves.append(move(2 * n - 1, "black", clock=base, number=n))
    return game(url, tc=tc, cls=cls), GameAnalysis(url, moves, 12, "SF", 1)


def test_think_time_adds_increment_and_ignores_first_eight_moves():
    g, ana = think_game(clocks={9: 25.0, 10: 7.0})
    ana.moves[16] = replace(ana.moves[16], missed_mate_in_one=True, eval_before=MATE_IN_ONE)  # move 9
    ana.moves[18] = replace(ana.moves[18], win_loss=0.0)                                     # move 10
    p = run([g], [ana])
    # the clock fell 20 s while 5 s came back: 25 s of thinking on move 9, 7 s on move 10
    assert p.total.median_seconds_critical == 25.0
    assert p.total.median_seconds_quiet == 7.0


def test_think_time_skips_daily_and_clockless_games():
    g, ana = think_game(tc="1/259200", cls="daily")
    assert run([g], [ana]).total.median_seconds_quiet is None
    g, ana = think_game()
    ana.moves[:] = [replace(m, clock=None) for m in ana.moves]
    p = run([g], [ana])
    assert p.total.median_seconds_quiet is None and p.total.median_seconds_critical is None


def test_think_time_without_increment():
    g, ana = think_game(tc="600", clocks={})
    # the helper still adds 5 s back; with no increment the same clocks mean 7 s per move
    assert run([g], [ana]).total.median_seconds_quiet == 7.0


def test_baseline_is_before_dec_19_and_months_split():
    assert BASELINE_END == "2026-12-19"
    def mate(url):
        return GameAnalysis(url, [move(0, "white", before=MATE_IN_ONE, after=10000)], 12, "SF", 1)
    games = [game("a", "2026.11.05"), game("b", "2026.11.28"), game("c", "2026.12.18"),
             game("d", "2026.12.19"), game("e", "2027.01.02")]
    p = run(games, [mate(g.url) for g in games])
    assert p.baseline.mate_one.chances == 3
    assert p.since.mate_one.chances == 2
    assert p.total.mate_one.chances == 5
    assert sorted(p.months) == ["2026-11", "2026-12", "2027-01"]
    assert p.months["2026-12"].mate_one.chances == 2


def test_games_without_analysis_or_owner_are_ignored():
    stranger = replace(game("x"), white_username="someone", black_username="else")
    p = run([stranger, game("nope")], [from_evals("x", [0, 0, 0])])
    assert p.total.mate_one.chances == 0 and p.total.won_from_five.chances == 0


def test_a_big_mistake_counts_as_critical_thinking_time():
    g, ana = think_game(clocks={9: 25.0, 10: 7.0})
    ana.moves[16] = replace(ana.moves[16], win_loss=0.20)  # move 9: a big mistake, no mate chance
    p = run([g], [ana])
    assert p.total.median_seconds_critical == 25.0
    assert p.total.median_seconds_quiet == 7.0


def test_the_final_position_counts_towards_plus_five():
    # five positions of the game, then the last score: only the final one makes the fourth in a row
    ana = from_evals("g1", [0, 0, 500, 600, 700, 800])
    p = run([game("g1", won=True)], [ana])
    assert (p.total.won_from_five.won, p.total.won_from_five.chances) == (1, 1)
    short = from_evals("g2", [0, 0, 0, 500, 600, 700])
    assert run([game("g2", won=True)], [short]).total.won_from_five.chances == 0


def test_month_and_baseline_use_the_local_end_day(monkeypatch):
    import time
    monkeypatch.setenv("TZ", "Pacific/Auckland")  # UTC+13 in December
    time.tzset()
    try:
        late = make_game('[Date "2026.12.18"]\n[EndDate "2026.12.18"]\n[EndTime "20:00:00"]\n\n1. e4 e5 *',
                         url="late")
        ana = GameAnalysis("late", [move(0, "white", before=MATE_IN_ONE, after=10000)], 12, "SF", 1)
        p = run([late], [ana])
        assert p.since.mate_one.chances == 1 and p.baseline.mate_one.chances == 0  # local Dec 19
        assert list(p.months) == ["2026-12"]
    finally:
        monkeypatch.undo()
        time.tzset()
