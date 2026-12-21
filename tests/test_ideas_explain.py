"""The Explain test with a one-ply stub engine: the rules of judging, proof, replies and the budget."""

import json
from dataclasses import replace

import chess
import pytest

from src.trainer.ideas import BY_KEY, ExplainItem, Goal, mastery, one_mover, stored_proof_moves
from src.trainer.judge import Verdict
from src.trainer.ideas import block as iblock
from tests.ideas_helpers import DAY, Driver, GreedyEngine

KEY = "loose_pieces"
FREE_QUEEN_BEFORE = "4k3/8/3q4/8/8/8/8/3QK3 b - - 0 1"   # Black plays ...Qd5?? and White takes the queen
TWO_ROOKS_BEFORE = "6k1/8/6K1/8/8/8/8/R5R1 b - - 0 1"     # Black plays ...Kh8?? and Ra8 is checkmate


def item(n, fen=FREE_QUEEN_BEFORE, bad="d6d5", line=("d1d5", "e8f8"), goal=Goal("material", points=9),
         max_moves=2, source="own:https://www.chess.com/game/live/1"):
    return ExplainItem(id=f"t-e{n:02d}", fen_before=fen, bad_uci=bad, line=line, goal=goal, max_moves=max_moves,
                       source=source, side_note="You play White here.")


def driver(tmp_path, items, seed=1):
    idea = replace(BY_KEY[KEY], explain=tuple(items))
    d = Driver(tmp_path, engine=GreedyEngine(), seed=seed)
    d.ideas = {KEY: idea}
    state = mastery.start(None, KEY, DAY)
    state.update(phase="explain", know_ok=1, ways_used=["A"])
    d.store.save_idea_progress(states=[state])
    d.begin()
    return d


@pytest.fixture
def one(tmp_path):
    d = driver(tmp_path, [item(i) for i in range(5)])
    yield d
    d.close()


def test_the_item_starts_after_the_bad_move_with_a_fixed_prompt_and_only_the_punishers_moves(one):
    v = one.view
    assert v["screen"] == "explain" and v["orientation"] == "white" and v["last_move"] == "d6d5"
    assert v["prompt"] == "Qd5 was a mistake. Prove why: play the best moves for White."
    assert v["side_note"] == "You play White here." and v["step_label"] == "Explain 1 of 5"
    assert set(v["legal"]) == {"d1", "e1"}                      # only White's pieces
    assert chess.Board(v["fen"]).piece_at(chess.D5).symbol() == "q"
    assert "material" not in json.dumps(v) and "mate" not in v["prompt"].lower()   # the goal is not named


def test_a_move_within_tolerance_proves_it_and_the_line_comes_only_at_the_end(one):
    assert not {"reveal", "line", "line_san"} & set(one.view) and "e8f8" not in json.dumps(one.view)
    one.act("move", uci="d1d5")
    v = one.view
    assert v["correct"] and v["message"].startswith("That proves it.")
    assert v["reveal"]["line_san"] == ["Qxd5", "Kf8"] and len(v["reveal"]["fens"]) == 3
    assert v["reveal"]["bad_san"] == "Qd5"
    assert v["actions"] == ["next", "stop"] and v["legal"] == {}


def test_a_move_beyond_tolerance_fails_and_says_how_many_points_it_gave_away(one):
    one.act("move", uci="e1f1")                                # leaves the queen to Qxd1+
    v = one.view
    assert not v["correct"] and "Kf1 broke it" in v["message"] and "points of winning chance" in v["message"]
    lost = int(v["message"].split("gave away ")[1].split(" ")[0])
    assert lost >= 50
    assert v["reveal"]["line_san"][0] == "Qxd5"                # the line is shown now


def test_an_illegal_move_is_refused_and_changes_nothing(one):
    version = one.block["version"]
    with pytest.raises(iblock.ActionError):
        one.act("move", uci="a1a8")
    with pytest.raises(iblock.ActionError):
        one.act("move", uci="d6d5")                            # the other side's piece
    assert one.block["version"] == version


def test_the_gain_must_be_reached_in_full_with_no_slack(tmp_path):
    for points, reached in ((9, True), (10, False), (11, False)):   # the line gains 9: a goal of 10 is not met by 9
        d = driver(tmp_path / str(points), [item(i, goal=Goal("material", points=points), max_moves=2) for i in range(5)])
        d.act("move", uci="d1d5")
        assert d.view["screen"] == "explain"
        if reached:
            assert d.view["correct"], points
        else:                                                   # not reached: the other side replies, and it goes on
            assert not d.view.get("reveal") and d.view["moves_left"] == 1
            assert chess.Board(d.view["fen"]).piece_at(chess.F8) is not None and d.view["legal"]
        d.close()


def test_running_out_of_moves_without_the_proof_fails_the_item(tmp_path):
    d = driver(tmp_path, [item(i, goal=Goal("material", points=11), max_moves=2) for i in range(5)])
    d.act("move", uci="d1d5")
    d.act("move", uci="d5a5")                                   # a safe move, but no more gain: out of moves
    assert not d.view["correct"] and "not enough in the moves allowed" in d.view["message"]
    d.close()


def test_replies_come_from_the_stored_line_on_it_and_from_the_engine_off_it(tmp_path):
    items = [item(i, line=("d1d5", "e8f8", "d5a8"), goal=Goal("material", points=20), max_moves=4) for i in range(5)]
    d = driver(tmp_path, items)
    d.act("move", uci="d1d5")
    board = chess.Board(d.view["fen"])
    assert board.piece_at(chess.F8).symbol() == "k"             # the stored reply Kf8
    d.act("move", uci="d5a5")                                   # off the stored line (d5a8)
    board = chess.Board(d.view["fen"])
    expected = GreedyEngine().analyse(chess.Board("5k2/8/8/Q7/8/8/8/4K3 b - - 0 1"), None)["pv"][0]
    assert board.piece_at(expected.to_square).symbol() == "k" and d.view["last_move"] == expected.uci()
    d.close()


def test_a_mate_goal_is_reached_by_the_mating_move(tmp_path):
    mate = item(0, fen=TWO_ROOKS_BEFORE, bad="g8h8", line=("a1a8",), goal=Goal("mate", moves=1), max_moves=2)
    d = driver(tmp_path, [replace(mate, id=f"t-e{i:02d}") for i in range(5)])
    d.act("move", uci="a1a8")
    assert d.view["correct"] and d.view["reveal"]["line_san"] == ["Ra8#"]
    d.close()


def test_a_mate_goal_needs_the_move_to_keep_a_forced_mate_in_the_moves_left(tmp_path):
    mate = item(0, fen=TWO_ROOKS_BEFORE, bad="g8h8", line=("a1a8",), goal=Goal("mate", moves=1), max_moves=2)
    d = driver(tmp_path, [replace(mate, id=f"t-e{i:02d}") for i in range(5)])
    d.act("move", uci="a1a2")          # not mate, and this stub engine sees no forced mate behind it
    assert not d.view["correct"] and "does not keep a forced mate" in d.view["message"]
    d.close()


def test_four_of_five_pass_the_explain_test_and_a_miss_adds_its_line_to_the_reteach(tmp_path):
    d = driver(tmp_path / "pass", [item(i) for i in range(5)])
    for i in range(5):
        d.act("move", uci="e1f1" if i == 0 else "d1d5")
        d.act("next")
    v = d.view
    assert v["screen"] == "result" and (v["result"]["score"], v["result"]["passed"]) == (4, True)
    assert d.state()["explain_ok"] == 1 and d.state()["phase"] == "spot"
    d.close()

    d = driver(tmp_path / "fail", [item(i) for i in range(5)])
    for i in range(5):
        d.act("move", uci="d1d5" if i < 3 else "e1f1")
        d.act("next")
    assert not d.view["result"]["passed"] and d.state()["phase"] == "lesson" and d.state()["way"] == "B"
    d.act("continue")
    assert d.view["cursor"]["pos"] == -2 and len(d.view["reteach"]) == 2
    assert all(r["prompt"].endswith("was a mistake") and r["right"].startswith("Qxd5") for r in d.view["reteach"])
    d.close()


def test_a_finished_explain_test_records_its_attempt_and_marks_items_seen(one):
    for _ in range(5):
        one.act("move", uci="d1d5")
        one.act("next")
    [attempt] = one.store.idea_attempts(KEY, "explain")
    assert (attempt["score"], attempt["out_of"], attempt["passed"], attempt["kind"]) == (5, 5, True, "learn")
    assert [i["id"] for i in attempt["items"]] and all(i["right"] for i in attempt["items"])
    assert len(one.store.idea_seen(KEY, "explain")) == 5


# --- The proof is on the board, not in the engine's line ---

QUIET_FIRST_BEFORE = "b3k2r/8/8/8/8/8/8/R3K3 b - - 0 1"   # Black plays ...Rh7?; White needs Ra3 and then Rxa8+


@pytest.fixture
def anything_goes(monkeypatch):
    """Judge every legal move as within tolerance, so these tests are about the proof alone."""
    monkeypatch.setattr(iblock, "judge_free_move", lambda *a, **k: Verdict(True, False, 0.9, 0.9, None))


def two_move_item(n):
    return item(n, fen=QUIET_FIRST_BEFORE, bad="h8h7", line=("a1a3", "e8d7", "a3a8", "d7e6"),
                goal=Goal("material", points=3), max_moves=3)


def test_a_quiet_first_move_proves_nothing_the_gain_must_be_on_the_board(tmp_path, anything_goes):
    d = driver(tmp_path, [two_move_item(i) for i in range(5)])
    d.act("move", uci="a1a3")                                   # wins nothing yet, whatever the engine thinks of it
    assert d.view["screen"] == "explain" and not d.view.get("reveal") and d.view["moves_left"] == 2
    assert chess.Board(d.view["fen"]).piece_at(chess.D7).symbol() == "k"      # the stored reply was played
    d.act("move", uci="a3a8")                                   # the bishop is taken: now it is on the board
    v = d.view
    assert v["correct"] and v["message"].startswith("That proves it.")
    assert v["reveal"]["line_san"] == ["Ra3", "Kd7", "Rxa8", "Ke6"]
    d.close()


def test_the_capture_must_survive_the_reply_before_it_counts(tmp_path, anything_goes):
    before = "3r2k1/8/3q4/8/8/8/8/3QK3 b - - 0 1"             # ...Qd5? and Qxd5 is met by Rxd5
    d = driver(tmp_path, [item(i, fen=before, line=("d1d5", "d8d5"), goal=Goal("material", points=3), max_moves=2)
                          for i in range(5)])
    d.act("move", uci="d1d5")
    assert d.view["screen"] == "explain" and not d.view.get("reveal")        # +9 for a moment, 0 after the recapture
    assert chess.Board(d.view["fen"]).piece_at(chess.D5).symbol() == "r"
    d.close()


def test_a_proof_that_is_not_there_after_the_last_allowed_move_fails_with_the_reply_on_the_board(tmp_path, anything_goes):
    d = driver(tmp_path, [two_move_item(i) for i in range(5)])
    d.act("move", uci="a1a3")
    d.act("move", uci="a3a4")                                    # a waiting move
    d.act("move", uci="a4a5")
    assert not d.view["correct"] and "not enough in the moves allowed" in d.view["message"]
    d.close()


def test_the_stored_line_is_the_proof_and_ends_with_it():
    for line, proves in ((("a1a3", "e8d7", "a3a8", "d7e6"), 2), (("a1a3", "e8d7"), None), (("a1a3", "e8d7", "a3a8"), None)):
        assert stored_proof_moves(two_move_item(0).__class__(**{**two_move_item(0).__dict__, "line": line})) == proves
    assert stored_proof_moves(item(0)) == 1 and one_mover(item(0))
    assert not one_mover(two_move_item(0))
    mate = item(0, fen=TWO_ROOKS_BEFORE, bad="g8h8", line=("a1a8",), goal=Goal("mate", moves=1), max_moves=2)
    assert stored_proof_moves(mate) == 1


# --- Drawing: at most one one-move item in a test ---

def bank(n_one, n_two):
    ones = [item(i, goal=Goal("material", points=9)) for i in range(n_one)]
    twos = [replace(two_move_item(100 + i), id=f"t-e{100 + i}") for i in range(n_two)]
    return ones + twos


def test_a_test_has_at_most_one_one_move_item_when_the_bank_has_enough_others():
    import random

    items = bank(12, 12)
    for seed in range(30):
        drawn = mastery.draw_explain(items, {}, DAY, random.Random(seed))
        assert len(drawn) == 5 and sum(one_mover(i) for i in drawn) <= 1


def test_a_bank_of_one_move_items_still_gives_a_full_test():
    import random

    drawn = mastery.draw_explain(bank(8, 0), {}, DAY, random.Random(1))
    assert len(drawn) == 5 and len({i.id for i in drawn}) == 5


def test_own_game_items_still_come_first_and_the_one_move_cap_holds():
    import random

    items = [replace(i, source="own:https://www.chess.com/game/live/1") if n % 3 == 0 else i
             for n, i in enumerate(bank(9, 9))]
    for seed in range(30):
        drawn = mastery.draw_explain(items, {}, DAY, random.Random(seed))
        assert sum(i.source.startswith("own:") for i in drawn) >= 2 and sum(one_mover(i) for i in drawn) <= 1


def test_a_gain_counts_only_when_the_exchanges_do_not_take_it_back():
    from src.trainer.ideas import exchange_balance, proof_reached

    goal = Goal("material", points=3)
    quiet = chess.Board("6k1/8/8/8/8/8/B7/4K3 w - - 0 1")           # White is a bishop up and nothing is hanging
    assert proof_reached(quiet, chess.WHITE, goal, 0, replied=True)
    assert not proof_reached(quiet, chess.WHITE, goal, 0, replied=False)           # before the reply: not yet
    assert not proof_reached(quiet, chess.WHITE, Goal("material", points=4), 0, replied=True)   # no slack: 3 is not 4
    in_check = chess.Board("6k1/8/8/8/8/8/B7/r3K3 w - - 0 1")      # in check, and every answer loses the bishop
    assert in_check.is_check() and exchange_balance(in_check, chess.WHITE) == -5
    assert not proof_reached(in_check, chess.WHITE, Goal("material", points=2), -5, replied=True)


def test_a_check_that_costs_nothing_and_a_chased_piece_do_not_stop_the_proof():
    from src.trainer.ideas import proof_reached

    checked = chess.Board("6k1/8/8/8/1b6/8/8/4K2R w - - 0 1")       # a rook up against a bishop, in check: Kf2 is free
    assert checked.is_check() and proof_reached(checked, chess.WHITE, Goal("material", points=5), -3, replied=True)
    chased = chess.Board("6k1/8/8/8/8/8/B6r/4K3 w - - 0 1")         # the bishop is attacked, but White is to move
    assert proof_reached(chased, chess.WHITE, Goal("material", points=3), -5, replied=True)


def test_a_capture_that_is_about_to_be_recaptured_does_not_count_until_it_is_played_out():
    from src.trainer.ideas import proof_reached

    pending = chess.Board("3r2k1/8/8/3Q4/8/8/8/4K3 b - - 0 1")      # White is up 4, but Rxd5 is about to take the queen
    assert not proof_reached(pending, chess.WHITE, Goal("material", points=2), 0, replied=True)
    played_out = chess.Board("3r2k1/8/8/3Q4/8/8/8/4K3 w - - 0 1")   # the same with White to move: nothing is taken back
    assert proof_reached(played_out, chess.WHITE, Goal("material", points=2), 0, replied=True)
