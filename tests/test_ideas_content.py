"""The idea content is data: its structure, its positions and its Spot puzzle files (no engine)."""

import json

import chess
import pytest

from src.trainer import ideas
from src.trainer.drills import pos_key
from src.trainer.ideas import (
    BY_KEY, IDEA_KEYS, IDEAS, KNOW_TYPES, MIN_EXPLAIN_BANK, MIN_KNOW_BANK, MIN_MULTI_EXPLAIN, PUZZLE_COUNT,
    PUZZLE_DIR, load_puzzles, one_mover, punisher_moves, stored_proof_moves,
)
from src.trainer.openings_cards import LABELS


def test_the_seven_ideas_are_in_the_approved_order():
    assert [i.key for i in IDEAS] == list(IDEA_KEYS) == [
        "loose_pieces", "forcing_moves", "mating_patterns", "converting", "king_safety", "react_to_threats",
        "pawn_breaks"]
    assert [i.number for i in IDEAS] == [1, 2, 3, 4, 5, 6, 7] and not ideas.IMPORT_PROBLEMS
    assert [i.title for i in IDEAS][:2] == ["Loose pieces", "Checks, captures and threats"]


@pytest.mark.parametrize("idea", IDEAS, ids=lambda i: i.key)
def test_each_idea_passes_the_structure_checks_the_server_runs_at_start(idea):
    assert ideas.validate(idea) == []


@pytest.mark.parametrize("idea", IDEAS, ids=lambda i: i.key)
def test_each_idea_has_the_required_banks_and_three_lesson_ways(idea):
    assert [le.way for le in idea.lessons] == ["A", "B", "C"]
    assert all(2 <= len(le.positions) <= 3 for le in idea.lessons)
    assert len(idea.know) >= MIN_KNOW_BANK and len(idea.explain) >= MIN_EXPLAIN_BANK
    for kind in KNOW_TYPES:
        assert sum(i.type == kind for i in idea.know) >= 6, kind
    assert idea.spot_file == f"{idea.key}.json" and idea.habit and idea.applies and idea.not_applies


@pytest.mark.parametrize("idea", IDEAS, ids=lambda i: i.key)
def test_every_know_item_has_four_options_one_right_and_a_reason_each(idea):
    for item in idea.know:
        assert len(item.options) == 4 and sum(o.right for o in item.options) == 1, item.id
        assert all(o.why.strip() and o.text.strip() for o in item.options), item.id
        if item.type == "applies":
            assert item.fen, f"{item.id}: an applies item shows a position"


@pytest.mark.parametrize("idea", IDEAS, ids=lambda i: i.key)
def test_every_claim_label_is_valid_and_only_engine_claims_carry_checks(idea):
    claims = list(ideas._claims_of(idea))
    assert claims
    for claim in claims:
        assert claim.label in LABELS
        assert bool(claim.checks) == (claim.label == "engine"), claim.text[:60]


@pytest.mark.parametrize("idea", IDEAS, ids=lambda i: i.key)
def test_every_position_parses_and_every_move_is_legal(idea):
    for lesson in idea.lessons:
        for pos in lesson.positions:
            board = chess.Board(pos.fen)
            assert board.is_valid()
            for step in pos.steps:
                board.push_uci(step.uci)
    for item in idea.know:
        if item.fen:
            assert chess.Board(item.fen).is_valid()
    for item in idea.explain:
        board = chess.Board(item.fen_before)
        board.push_uci(item.bad_uci)
        for uci in item.line:
            board.push_uci(uci)


@pytest.mark.parametrize("idea", IDEAS, ids=lambda i: i.key)
def test_explain_items_follow_the_budget_rules(idea):
    for item in idea.explain:
        assert 1 <= item.max_moves <= ideas.EXPLAIN_MAX_MOVES, item.id
        assert item.goal.kind in ("mate", "material") and item.line and item.side_note
        if item.goal.kind == "material":
            assert item.goal.points >= 2, item.id
        else:
            assert item.goal.moves and item.goal.moves <= item.max_moves, item.id
            board = chess.Board(item.fen_before)
            board.push_uci(item.bad_uci)
            for uci in item.line:
                board.push_uci(uci)
            assert board.is_checkmate(), f"{item.id}: a mate goal ends in checkmate"
        assert item.source.startswith(("own:", "lichess:", "constructed")), item.id
    assert sum(i.source.startswith("own:") for i in idea.explain) >= 2


@pytest.mark.parametrize("idea", IDEAS, ids=lambda i: i.key)
def test_every_stored_line_ends_where_its_proof_on_the_board_does(idea):
    for item in idea.explain:
        moves = punisher_moves(item.line)
        assert stored_proof_moves(item) == moves, item.id               # not before the end, and at the end
        assert moves <= ideas.MAX_STORED_LINE_MOVES, item.id
        assert item.max_moves == min(ideas.EXPLAIN_MAX_MOVES, moves + 1), item.id
        assert len(item.line) in (2 * moves - 1, 2 * moves), item.id


@pytest.mark.parametrize("idea", IDEAS, ids=lambda i: i.key)
def test_each_explain_bank_has_enough_items_that_need_two_owner_moves(idea):
    assert len(idea.explain) >= MIN_EXPLAIN_BANK >= 20
    assert sum(not one_mover(i) for i in idea.explain) >= MIN_MULTI_EXPLAIN >= 16


@pytest.mark.parametrize("idea", IDEAS, ids=lambda i: i.key)
def test_a_learn_test_and_three_retests_draw_unseen_items_with_at_most_one_one_move_item_each(idea):
    import random
    from datetime import date

    from datetime import timedelta

    from src.trainer.ideas import mastery

    start = date(2026, 12, 21)
    for seed in range(300):
        seen, drawn = {}, []
        for gap in (0, *(d for d in ideas.RETEST_DAYS)):    # the learn test, then the retests on their real dates
            day = start + timedelta(days=gap)
            items = mastery.draw_explain(idea.explain, seen, day, random.Random(seed))
            assert len(items) == 5 and sum(one_mover(i) for i in items) <= 1
            assert not [i.id for i in items if i.id in seen], (seed, gap)    # nothing shown before, 21+ days later too
            drawn += [i.id for i in items]
            for i in items:
                seen[i.id] = {"first_day": day.isoformat(), "last_day": day.isoformat(), "times": 1, "last_right": True}
        assert len(set(drawn)) == 20


@pytest.mark.parametrize("idea", IDEAS, ids=lambda i: i.key)
def test_a_learn_test_and_three_retests_draw_unseen_know_items_with_every_type_each_time(idea):
    import random
    from datetime import date, timedelta

    from src.trainer.ideas import mastery

    start = date(2026, 12, 21)
    for seed in range(300):
        seen, drawn = {}, []
        for gap in (0, *ideas.RETEST_DAYS):
            day = start + timedelta(days=gap)
            items = mastery.draw_know(idea.know, seen, day, random.Random(seed))
            assert len(items) == 5 and {i.type for i in items} == set(KNOW_TYPES), (seed, gap)
            assert not [i.id for i in items if i.id in seen], (seed, gap)
            drawn += [i.id for i in items]
            for i in items:
                seen[i.id] = {"first_day": day.isoformat(), "last_day": day.isoformat(), "times": 1, "last_right": True}
        assert len(set(drawn)) == 20


def test_item_ids_are_unique_across_all_ideas():
    ids = [i.id for idea in IDEAS for i in (*idea.know, *idea.explain)]
    assert len(ids) == len(set(ids))


def test_no_position_is_shared_inside_an_idea_between_lessons_and_tests():
    clashes = []
    for idea in IDEAS:
        owners: dict[str, str] = {}

        def claim(fen, where):
            key = pos_key(fen)
            if key in owners:
                clashes.append((owners[key], where))
            owners[key] = where

        for lesson in idea.lessons:
            for n, pos in enumerate(lesson.positions):
                claim(pos.fen, f"{idea.key}:lesson{lesson.way}{n}")
        for item in idea.know:
            if item.fen:
                claim(item.fen, f"{idea.key}:{item.id}")
        for item in idea.explain:
            claim(item.fen_before, f"{idea.key}:{item.id}")
    assert clashes == []


def test_no_test_item_or_lesson_position_is_also_a_spot_puzzle():
    puzzle_keys = {}
    for key in IDEA_KEYS:
        for p in load_puzzles(key):
            puzzle_keys[pos_key(p.fen)] = puzzle_keys[pos_key(p.lichess_fen)] = f"{key}:{p.id}"
    clashes = []
    for idea in IDEAS:
        fens = [(pos.fen, f"{idea.key}:lesson{le.way}") for le in idea.lessons for pos in le.positions]
        fens += [(i.fen, i.id) for i in idea.know if i.fen] + [(i.fen_before, i.id) for i in idea.explain]
        clashes += [(where, puzzle_keys[pos_key(fen)]) for fen, where in fens if pos_key(fen) in puzzle_keys]
    assert clashes == []


# --- Puzzle files ---

@pytest.mark.parametrize("key", IDEA_KEYS)
def test_each_puzzle_file_loads_with_150_puzzles_and_the_documented_fields(key):
    raw = json.loads((PUZZLE_DIR / f"{key}.json").read_text())
    assert raw["idea"] == key and raw["count"] == PUZZLE_COUNT == len(raw["puzzles"])
    for field in ("source", "licence", "filter", "verified", "fields"):
        assert raw[field]
    puzzles = load_puzzles(key)
    assert len(puzzles) == PUZZLE_COUNT
    ratings = [p.rating for p in puzzles]
    assert min(ratings) >= 400 and max(ratings) <= 1300
    for p in puzzles:
        board = chess.Board(p.lichess_fen)
        board.push_uci(p.opponent_move)
        assert board.fen() == p.fen, p.id
        assert p.first == p.solution[0] and p.first in {m.uci() for m in board.legal_moves}
        assert all(chess.Move.from_uci(a) in board.legal_moves for a in p.also_ok)
        line = chess.Board(p.fen)
        for uci in p.solution:
            line.push_uci(uci)


def test_the_king_safety_file_trains_threats_to_the_king_and_starts_with_them():
    raw = json.loads((PUZZLE_DIR / "king_safety.json").read_text())["puzzles"]
    rows = sorted(raw, key=lambda p: (p["rating"], p["id"]))
    assert {p["threat"] for p in rows} <= {"mate threat", "king attack", "in check"}
    checks = [p for p in rows if p["threat"] == "in check"]
    assert len(checks) <= 20 and all(p["rating"] >= 1100 for p in checks)     # a small share, never first
    assert not any(p["threat"] == "in check" for p in rows[:30])               # the first Spot sets: real threats to the king
    assert sum(p["threat"] == "mate threat" for p in rows) >= 80 and len(rows) - len(checks) >= 130
    for p in rows:
        board = chess.Board(p["fen"])
        assert board.legal_moves.count() >= 6, p["id"]                          # not a coin flip between two moves
        assert board.is_check() == (p["threat"] == "in check"), p["id"]
        assert not {"zugzwang", "fork", "skewer", "hangingPiece"} & set(p["themes"]), p["id"]


def test_no_puzzle_is_in_two_files_by_id_game_or_position():
    seen_ids, seen_pos = {}, {}
    for key in IDEA_KEYS:
        for p in load_puzzles(key):
            assert p.id not in seen_ids, (p.id, seen_ids.get(p.id), key)
            assert pos_key(p.fen) not in seen_pos, (p.id, key)
            seen_ids[p.id], seen_pos[pos_key(p.fen)] = key, key
    assert len(seen_ids) == 7 * PUZZLE_COUNT


def test_the_credits_files_exist_and_name_the_licence():
    credits = (PUZZLE_DIR / "CREDITS.md").read_text()
    assert "CC0" in credits and "lichess" in credits.lower()
    assert "puzzles/CREDITS.md" in (PUZZLE_DIR.parent.parent / "static" / "CREDITS.md").read_text()


def test_every_idea_that_ships_has_a_recorded_review():
    for idea in IDEAS:
        assert idea.review is not None, idea.key
        assert idea.review.reviewers and idea.review.changes and idea.review.date == "2026-12-20"
    assert ideas.ready(BY_KEY["loose_pieces"])


def test_an_idea_without_a_review_is_not_ready():
    from dataclasses import replace

    assert not ideas.ready(replace(BY_KEY["loose_pieces"], review=None))
