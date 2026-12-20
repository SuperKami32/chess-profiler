"""The reply cards are data: every claim has a label, every position parses, and every engine claim holds."""

import chess
import pytest

from src.scoring import MATE_SCORE, MISTAKE, PASS_TOLERANCE, win_chance
from src.trainer import openings
from src.trainer.drills import Drill
from src.trainer.openings_cards import (
    BLACK_CARDS, CARDS, LABELS, PIRC_CHECKLIST, WHITE_CARDS, Check, claims_of, questions,
)

CHECK_DEPTH = 16


def all_claims():
    for card in CARDS.values():
        for claim in claims_of(card):
            yield card.key, claim
    for claim in PIRC_CHECKLIST.items:
        yield PIRC_CHECKLIST.key, claim


def all_checks():
    for key, claim in all_claims():
        for check in claim.checks:
            yield key, claim, check


def test_there_are_eight_cards_and_a_checklist():
    assert len(WHITE_CARDS) == 4 and len(BLACK_CARDS) == 4
    assert set(CARDS) == {"W_Nc6", "W_e5", "W_Bg4", "W_e6", "B_queen", "B_f4", "B_Bb5", "B_d4"}
    assert len(questions(PIRC_CHECKLIST)) == 3
    assert all(c.more for c in PIRC_CHECKLIST.items[1:2]) and PIRC_CHECKLIST.items[0].more is False
    assert {c.side for c in WHITE_CARDS} == {"white"}


def test_every_card_has_its_fields_in_the_agreed_shape():
    for card in CARDS.values():
        assert card.title and card.applies and card.rule.text and card.idea.text
        assert 1 <= len(card.plan) <= 3 and 1 <= len(card.trap) <= 5
        assert card.key in openings.TRIGGERS


def test_every_claim_has_a_valid_evidence_label():
    for key, claim in all_claims():
        assert claim.label in LABELS, (key, claim.text)
        assert claim.text.strip() and "**" not in claim.text and "|" not in claim.text


def test_only_engine_claims_carry_checks_and_each_has_at_least_one():
    for key, claim in all_claims():
        assert bool(claim.checks) == (claim.label == "engine"), (key, claim.text)


def test_every_position_parses_and_every_move_is_legal():
    for key, claim, check in all_checks():
        board = chess.Board(check.fen)
        assert board.is_valid(), (key, check.fen)
        assert check.good, (key, check.fen)
        for san in (*check.good, *check.bad):
            board.parse_san(san)                       # raises when illegal or ambiguous
        assert not set(check.good) & set(check.bad), (key, check.fen)
        assert {s for s, _ in check.points} >= set(check.good) | set(check.bad), (key, check.fen)
        assert check.where == "line" or check.where.startswith(("game", "your games")), check.where


def test_coach_lines_are_the_ones_without_evidence():
    coach = [c for _, c in all_claims() if c.label == "coach"]
    assert coach and all(not c.checks for c in coach)


def test_measured_lines_carry_their_numbers():
    measured = [c for _, c in all_claims() if c.label == "measured"]
    assert measured and all(any(ch.isdigit() for ch in c.text) for c in measured)


def test_card_lines_mark_advice_and_show_the_record():
    rec = openings.Record(28, 9, 0, 19)
    lines = openings.card_lines("W_e5", rec)
    assert lines[0].startswith("When it applies:")
    assert any(l.startswith("Advice:") for l in lines)          # the idea is the coach's reading
    assert lines[-1].startswith("Your record: 28 games, won 9, lost 19")
    assert not any(l.startswith("Advice:") and "engine" in l for l in lines)


# --- Engine checks ---

def win_of(info, color):
    return win_chance(info["score"].pov(color).score(mate_score=MATE_SCORE))


# Stockfish with several threads is not exactly repeatable: the same depth-16 search gives losses
# that differ by about a point from run to run. A claim that sits on a threshold is allowed this much.
SEARCH_NOISE = 0.015


def check_losses(engine, check: Check):
    """(best win, {san: loss}) for every move the check names, searched at CHECK_DEPTH."""
    board = chess.Board(check.fen)
    mover = board.turn
    best = win_of(engine.analyse(board, chess.engine.Limit(depth=CHECK_DEPTH)), mover)
    losses = {}
    for san in (*check.good, *check.bad):
        move = board.parse_san(san)
        info = engine.analyse(board, chess.engine.Limit(depth=CHECK_DEPTH), root_moves=[move])
        losses[san] = max(0.0, best - win_of(info, mover))
    return best, losses


import chess.engine  # noqa: E402  (after the helpers that use it by name only at call time)


@pytest.mark.engine
def test_every_engine_claim_still_holds(sf):
    failures = []
    for key, claim, check in all_checks():
        _, losses = check_losses(sf, check)
        for san in check.good:
            if losses[san] > PASS_TOLERANCE + SEARCH_NOISE:
                failures.append(f"{key}: {san} should be within {PASS_TOLERANCE} but loses {losses[san]:.3f} in {check.fen}")
        for san in check.bad:
            if losses[san] < MISTAKE - SEARCH_NOISE:
                failures.append(f"{key}: {san} should lose at least {MISTAKE} but loses {losses[san]:.3f} in {check.fen}")
    assert not failures, "\n".join(failures)
