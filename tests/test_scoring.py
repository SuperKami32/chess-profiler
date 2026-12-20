import pytest

from src import scoring
from src.scoring import win_chance


def test_even_position_is_fifty_fifty():
    assert win_chance(0) == 0.5


@pytest.mark.parametrize("cp", [1, 50, 300, 900, 1500])
def test_symmetric(cp):
    assert win_chance(cp) + win_chance(-cp) == pytest.approx(1.0)


def test_rises_with_the_score():
    values = [win_chance(cp) for cp in range(-1500, 1501, 100)]
    assert values == sorted(values)
    assert all(0 < v < 1 for v in values)


def test_clamped_at_1500():
    assert win_chance(1500) == win_chance(9999) == win_chance(10000)
    assert win_chance(-1500) == win_chance(-9999)


def test_known_value():
    assert win_chance(100) == pytest.approx(0.5911, abs=1e-4)


def test_fixed_thresholds():
    assert scoring.BIG_MISTAKE == 0.20
    assert scoring.PASS_TOLERANCE == 0.05
    assert scoring.QUIET_TOLERANCE == 0.10
    assert scoring.ALREADY_LOST == 0.15
    assert scoring.STILL_WINNING == 0.80
    assert scoring.DANGER == 0.10
    assert scoring.MATE_SCORE == 10000
