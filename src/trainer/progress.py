"""Real-game measurements: do the three skills show up in the player's own games?"""

import re
import statistics
from dataclasses import dataclass, field

from src.scoring import BIG_MISTAKE, MATE_SCORE
from src.trainer.drills import _game_date, _headers

BASELINE_END = "2026-12-19"  # games dated before this day make the baseline
MIN_CHANCES = 10  # below this the numbers are shown but not judged
FIVE_CP = 500  # "+5": five pawns ahead
FIVE_PLIES = 4  # ... for this many positions in a row
THINK_AFTER_MOVE = 8  # opening moves are quick by design; think time starts after them
_CONTROL = re.compile(r"(\d+)(?:\+(\d+))?")


class _Ratio:
    """Mixin: `hits` out of `chances`. The counts are always shown."""

    @property
    def enough(self) -> bool:
        return self.chances >= MIN_CHANCES

    @property
    def percent(self) -> int | None:
        return round(100 * self.hits / self.chances) if self.chances else None

    def text(self) -> str:
        counts = f"{self.hits} of {self.chances}"
        return f"{counts} ({self.percent}%)" if self.enough else f"{counts} (too few games)"


@dataclass(frozen=True)
class Rate(_Ratio):
    taken: int  # mates in one played
    chances: int  # mates in one on the board

    @property
    def hits(self) -> int:
        return self.taken


@dataclass(frozen=True)
class Wins(_Ratio):
    won: int  # games won
    chances: int  # games where +5 was held

    @property
    def hits(self) -> int:
        return self.won


@dataclass(frozen=True)
class Mistakes:
    count: int  # moves that lost at least BIG_MISTAKE of winning chance
    games: int  # games they were counted over


@dataclass(frozen=True)
class Stats:
    mate_one: Rate  # mates in one played, of those on the board
    big_mistakes: Mistakes
    won_from_five: Wins  # games won, of those with +5 held for four positions in a row
    median_seconds_critical: float | None  # thinking time with a mate in one or a big mistake
    median_seconds_quiet: float | None  # thinking time on every other move


@dataclass(frozen=True)
class Progress:
    months: dict[str, Stats]  # "YYYY-MM" -> stats
    total: Stats
    baseline: Stats  # games dated before BASELINE_END
    since: Stats  # games dated on or after BASELINE_END


@dataclass
class _Game:
    date: str
    mate_taken: int = 0
    mate_chances: int = 0
    big_mistakes: int = 0
    held_five: bool = False
    won: bool = False
    critical_secs: list[float] = field(default_factory=list)
    quiet_secs: list[float] = field(default_factory=list)


def _control(game) -> tuple[int, int] | None:
    """(base seconds, increment) of a live game; None for daily or odd controls."""
    if game.time_class == "daily":
        return None
    found = _CONTROL.fullmatch(game.time_control or "")
    return (int(found[1]), int(found[2] or 0)) if found else None


def _held_five(evals: list[int], sign: int) -> bool:
    run = 0
    for cp in evals:
        run = run + 1 if sign * cp >= FIVE_CP else 0
        if run >= FIVE_PLIES:
            return True
    return False


def _measure_game(game, analysis, color: str) -> _Game:
    sign = 1 if color == "white" else -1
    facts = _Game(date=_game_date(_headers(game.pgn)))
    moves = analysis.moves
    evals = [m.eval_before for m in moves] + ([moves[-1].eval_after] if moves else [])
    facts.held_five = _held_five(evals, sign)

    control = _control(game)
    previous_clock = float(control[0]) if control else None
    for m in moves:
        if m.color != color:
            continue
        mate_chance = m.missed_mate_in_one or sign * m.eval_before == MATE_SCORE - 1
        facts.mate_chances += mate_chance
        facts.mate_taken += mate_chance and not m.missed_mate_in_one
        big = m.win_loss >= BIG_MISTAKE
        facts.big_mistakes += big
        if control and m.clock is not None and previous_clock is not None:
            if m.move_number > THINK_AFTER_MOVE:
                spent = max(0.0, previous_clock + control[1] - m.clock)
                (facts.critical_secs if mate_chance or big else facts.quiet_secs).append(spent)
        previous_clock = m.clock
    return facts


def _median(values: list[float]) -> float | None:
    return round(statistics.median(values), 1) if values else None


def _stats(games: list[_Game]) -> Stats:
    five = [g for g in games if g.held_five]
    return Stats(
        mate_one=Rate(sum(g.mate_taken for g in games), sum(g.mate_chances for g in games)),
        big_mistakes=Mistakes(sum(g.big_mistakes for g in games), len(games)),
        won_from_five=Wins(sum(g.won for g in five), len(five)),
        median_seconds_critical=_median([s for g in games for s in g.critical_secs]),
        median_seconds_quiet=_median([s for g in games for s in g.quiet_secs]),
    )


def measure(games: list, analyses: list, username: str) -> Progress:
    """Measure the player's games: per month, in total, before and since the baseline day."""
    by_url = {a.game_url: a for a in analyses}
    measured = []
    for game in games:
        color, analysis = game.player_color(username), by_url.get(game.url)
        if color is None or analysis is None:
            continue
        facts = _measure_game(game, analysis, color)
        facts.won = game.player_result(username) == "win"
        measured.append(facts)

    months: dict[str, list[_Game]] = {}
    for g in measured:
        if g.date:
            months.setdefault(g.date[:7], []).append(g)
    dated = [g for g in measured if g.date]
    return Progress(
        months={month: _stats(gs) for month, gs in sorted(months.items())},
        total=_stats(measured),
        baseline=_stats([g for g in dated if g.date < BASELINE_END]),
        since=_stats([g for g in dated if g.date >= BASELINE_END]),
    )
