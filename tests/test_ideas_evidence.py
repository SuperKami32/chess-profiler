"""Evidence from real games: each measure on small fixed games, the windows and the slipping rule."""

from types import SimpleNamespace

import pytest

from src.scoring import MATE_SCORE
from src.trainer.ideas import evidence as ev
from tests.trainer_helpers import pgn_of


def analysis(plies: int, **per_ply):
    """A fake analysis with one move per ply (white first); per_ply maps a ply number to overrides."""
    moves = []
    for i in range(1, plies + 1):
        move = SimpleNamespace(move_number=(i + 1) // 2, color="white" if i % 2 else "black", eval_before=0,
                               eval_after=0, win_loss=0.0, best_move_uci=None, missed_mate_in_one=False)
        for key, value in per_ply.get(f"p{i}", {}).items():
            setattr(move, key, value)
        moves.append(move)
    return SimpleNamespace(moves=moves)


def facts(line: str, color: str, **per_ply) -> ev.GameFacts:
    game = SimpleNamespace(pgn=pgn_of(line, {"Date": "2026.12.10"}))
    plies = len(line.split())
    return ev.facts_of_game(game, analysis(plies, **per_ply), color)


def test_a_piece_left_loose_by_a_big_mistake_counts():
    f = facts("e4 e5 Nf3 Nc6 Nxe5", "white", p5={"win_loss": 0.30})
    assert f.loose_left == 1 and f.date == "2026-12-10"
    assert facts("e4 e5 Nf3 Nc6 Nxe5", "white", p5={"win_loss": 0.15}).loose_left == 0  # not a big mistake
    assert facts("e4 e5 Nf3 Nc6 Nxe5", "white").loose_left == 0


def test_free_pieces_taken_and_missed():
    taken = facts("e4 e5 Nf3 Nc6 Nxe5 Nxe5", "black")
    assert (taken.free_chances, taken.free_hits) == (1, 1)
    missed = facts("e4 e5 Nf3 Nc6 Nxe5 Nf6", "black", p6={"win_loss": 0.3})
    assert (missed.free_chances, missed.free_hits) == (1, 0)
    ignored = facts("e4 e5 Nf3 Nc6 Nxe5 Nf6", "black")  # did not take it, but lost nothing: no chance
    assert (ignored.free_chances, ignored.free_hits) == (0, 0)
    ugly = facts("e4 e5 Nf3 Nc6 Nxe5 Nxe5", "black", p6={"win_loss": 0.12})  # took it but lost 12 points
    assert (ugly.free_chances, ugly.free_hits) == (1, 0)


def test_a_missed_check_or_capture_counts_only_after_a_big_mistake():
    line = "e4 e5 Nf3 Nc6 Nxe5"
    assert facts(line, "white", p5={"win_loss": 0.3, "best_move_uci": "f3e5"}).missed_forcing == 1  # a capture
    assert facts(line, "white", p5={"win_loss": 0.1, "best_move_uci": "f3e5"}).missed_forcing == 0
    assert facts(line, "white", p5={"win_loss": 0.3, "best_move_uci": "d2d4"}).missed_forcing == 0  # quiet
    assert facts(line, "white", p5={"win_loss": 0.3, "best_move_uci": "f1b5"}).missed_forcing == 0  # no check here
    check = "e4 e5 Nf3 d6 Nxe5"
    assert facts(check, "white", p5={"win_loss": 0.3, "best_move_uci": "f1b5"}).missed_forcing == 1  # Bb5+


def test_mate_in_one_taken_and_forced_mates_allowed():
    line = "e4 e5 Qh5 Nc6 Bc4 Nf6 Qxf7#"
    f = facts(line, "white", p7={"eval_before": MATE_SCORE - 1, "eval_after": MATE_SCORE})
    assert (f.mate_chances, f.mate_taken) == (1, 1)
    missed = facts(line, "white", p7={"eval_before": MATE_SCORE - 1, "missed_mate_in_one": True})
    assert (missed.mate_chances, missed.mate_taken) == (1, 0)
    black = facts(line, "black", p6={"eval_before": 0, "eval_after": MATE_SCORE - 1, "win_loss": 0.9})
    assert black.mates_allowed == 1 and black.early_mate == 1
    already = facts(line, "black", p6={"eval_before": -(MATE_SCORE - 5) * -1, "eval_after": MATE_SCORE - 1})
    assert already.mates_allowed == 0  # the mate was there before the move


def test_king_safety_counts_a_mate_by_move_25_and_castling():
    mated = facts("f3 e5 g4 Qh4#", "white")
    assert mated.early_mate == 1  # checkmated at move 2
    assert facts("e4 e5 Nf3 Nc6 Bc4 Bc5 O-O", "white").castled_by_10 == 1
    assert facts("e4 e5 Nf3 Nc6 Bc4 Bc5 O-O", "black").castled_by_10 == 0
    assert facts("e4 e5 Nf3 Nc6 Bc4 Bc5 O-O", "white").early_mate == 0


def test_threats_answered_with_and_without_check():
    line = "e4 e5 Qh5 Nc6 Bc4 g6"
    f = facts(line, "black", p6={"win_loss": 0.0})
    assert (f.threat_chances, f.threat_hits) == (1, 1)  # Qxf7# was threatened and ...g6 stopped it
    bad = facts("e4 e5 Qh5 Nc6 Bc4 Nf6", "black", p6={"win_loss": 0.9})
    assert (bad.threat_chances, bad.threat_hits) == (1, 0)
    # the owner is in check: the static threat test is skipped (a check is not a threat to answer)
    checked = facts("e4 f5 Qh5+ g6", "black", p4={"win_loss": 0.0})
    assert (checked.threat_chances, checked.threat_hits) == (0, 0)
    assert facts(line, "white").threat_chances == 0  # white faces no threat in this game


def test_pawn_moves_that_cost_and_leave_a_piece_loose():
    line = "e4 e5 Nf3 Nc6 Bc4 Nd4 d3 d5"
    f = facts(line, "white", p7={"win_loss": 0.4})  # d3, a pawn move
    assert f.pawn_costly == 1
    assert facts(line, "white", p5={"win_loss": 0.4}).pawn_costly == 0  # Bc4 is not a pawn move


def test_a_stalemate_given_while_ahead():
    loyd = "e3 a5 Qh5 Ra6 Qxa5 h5 h4 Rah6 Qxc7 f6 Qxd7+ Kf7 Qxb7 Qd3 Qxb8 Qh7 Qxc8 Kg6 Qe6"
    assert facts(loyd, "white").stalemates_given == 1
    assert facts(loyd, "black").stalemates_given == 0


def test_converting_from_plus_five_needs_four_positions_in_a_row():
    line = "e4 e5 Nf3 Nc6"
    held = facts(line, "white", **{f"p{i}": {"eval_before": 600} for i in range(1, 5)})
    assert held.held_five == 1
    short = facts(line, "white", p1={"eval_before": 600}, p2={"eval_before": 600})
    assert short.held_five == 0


def test_a_game_whose_analysis_does_not_match_the_pgn_is_left_out():
    game = SimpleNamespace(pgn=pgn_of("e4 e5 Nf3"))
    assert ev.facts_of_game(game, analysis(2), "white") is None


# --- Windows, lines and slipping ---

def g(day, **counts) -> ev.GameFacts:
    return ev.GameFacts(date=day, **counts)


def state(started="2026-12-01", since="2026-12-10"):
    return {"started_on": started, "evidence_from": since}


def test_baseline_is_before_the_start_and_since_is_from_evidence_from():
    games = [g("2026-11-20", loose_left=2), g("2026-11-25", loose_left=1), g("2026-12-05", loose_left=9),
             g("2026-12-10", loose_left=0), g("2026-12-15", loose_left=1), g("", loose_left=5)]
    base, since = ev.split(games, state())
    assert [x.date for x in base] == ["2026-11-20", "2026-11-25"]
    assert [x.date for x in since] == ["2026-12-10", "2026-12-15"]
    all_games, none = ev.split(games, None)
    assert len(all_games) == 5 and none == []  # undated games are left out


def test_the_line_gives_per_ten_games_and_says_when_there_are_too_few():
    games = [g("2026-11-%02d" % i, loose_left=1) for i in range(1, 11)] + [g("2026-12-12", loose_left=0)] * 3
    out = ev.summarize("loose_pieces", games, state())
    assert out["primary"]["baseline"]["rate"] == pytest.approx(10.0)
    assert out["primary"]["since"]["enough"] is False
    assert "too few games" in out["primary"]["text"] and "since Dec 10" in out["primary"]["text"]
    assert "before: 10.0 per 10 games" in out["primary"]["text"]
    assert out["label"] == "measured, quick scan"


def test_the_line_for_an_idea_not_started_uses_all_games():
    out = ev.summarize("mating_patterns", [g("2026-11-01", mate_chances=4, mate_taken=1)] * 3, None)
    assert out["primary"]["text"].startswith("In your games: mate in one taken 3 of 12")
    assert out["second"]["kind"] == "per10"


def test_slipping_for_a_rate_needs_ten_chances_and_no_improvement():
    base = [g("2026-11-01", mate_chances=10, mate_taken=5)]  # 5 of 10 before
    better = base + [g("2026-12-12", mate_chances=10, mate_taken=7)]
    same = base + [g("2026-12-12", mate_chances=10, mate_taken=5)]
    few = base + [g("2026-12-12", mate_chances=9, mate_taken=1)]
    assert not ev.slipping("mating_patterns", better, state())
    assert ev.slipping("mating_patterns", same, state())        # no better than before
    assert not ev.slipping("mating_patterns", few, state())     # too few chances to judge


def test_slipping_for_a_count_per_ten_games_needs_ten_games_and_no_improvement():
    base = [g("2026-11-%02d" % i, loose_left=1) for i in range(1, 11)]               # 10 per 10 games
    worse = base + [g("2026-12-%02d" % i, loose_left=1) for i in range(10, 20)]       # still 10 per 10
    better = base + [g("2026-12-%02d" % i, loose_left=0) for i in range(10, 20)]
    nine = base + [g("2026-12-%02d" % i, loose_left=1) for i in range(10, 19)]        # only nine games
    assert ev.slipping("loose_pieces", worse, state())
    assert not ev.slipping("loose_pieces", better, state())
    assert not ev.slipping("loose_pieces", nine, state())
    perfect = [g("2026-11-%02d" % i) for i in range(1, 11)] + [g("2026-12-%02d" % i) for i in range(10, 20)]
    assert not ev.slipping("loose_pieces", perfect, state())  # a perfect baseline cannot be matched


def test_every_idea_has_a_measure():
    from src.trainer.ideas import IDEA_KEYS

    assert set(ev.MEASURES) == set(IDEA_KEYS)
    for key in IDEA_KEYS:
        out = ev.summarize(key, [g("2026-11-01")], None)
        assert out["primary"]["text"].startswith("In your games:")
        assert 0.0 <= ev.badness(key, [g("2026-11-01", loose_left=1)], None) <= 1.0
