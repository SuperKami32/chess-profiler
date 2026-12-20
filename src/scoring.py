"""Win chance and the thresholds shared by analysis and the trainer."""

import math

# Scores use mate_score=10000, so mate in one is 9999.
MATE_SCORE = 10000

# Win chance is capped here, so a mate and a +15 pawn lead count the same.
CP_CLAMP = 1500

# Bump when the scoring rules change so cached analyses are redone.
SCORING_VERSION = 1

# Win chance lost by one move, from the mover's side (0 to 1).
BIG_MISTAKE = 0.20
MISTAKE = 0.10
INACCURACY = 0.05

PASS_TOLERANCE = 0.05
QUIET_TOLERANCE = 0.10
ALREADY_LOST = 0.15   # skip critical drills below this
STILL_WINNING = 0.80  # a finish slips below this
DANGER = 0.10
MIN_GAIN = 2  # points of material a reply must net by the settled line to count as winning a piece


def win_chance(cp: int) -> float:
    """Chance of winning (0 to 1) for the side to whom `cp` is favourable."""
    cp = max(-CP_CLAMP, min(CP_CLAMP, cp))
    return 1 / (1 + math.exp(-0.00368208 * cp))
