"""Item runner: one practice item as a state machine, judged by a real engine."""

import json
from dataclasses import asdict, replace

import chess
import pytest

from src.trainer import judge as judge_module
from src.trainer import runner
from src.trainer.drills import drill_id
from tests.trainer_helpers import fen_before, make_drill

pytestmark = pytest.mark.engine

TWO_ROOKS = "7k/8/6K1/8/8/8/8/R5R1 w - - 0 1"
FREE_QUEEN = "4k3/8/8/3q4/8/8/8/3QK3 w - - 0 1"  # Qxd5 wins the queen; Kf1 hangs the white queen
STALEMATE_TRAP = "7k/8/5K2/8/8/8/8/6Q1 w - - 0 1"  # Qg6 is stalemate; Qg7 is mate
QUEEN_ENDING = "8/8/8/4k3/8/8/8/4K2Q w - - 0 1"  # Qe4+ drops the queen


def item_of(drill, stage="main", safety=False):
    return {"stage": stage, "safety": safety, "drill": asdict(drill)}


def play(sf, item, st, action, uci=None):
    runner.act(sf, item, st, action, uci)
    return st


def replay_drill():
    """White plays Ra2, black Kg8, then Ra8 is mate in one."""
    mistake = "6k1/8/6K1/8/8/8/R7/6R1 w - - 0 1"
    drill = make_drill(mistake, "a2a8", mate_in=1, played="g1h1")
    return replace(drill, kind="replay", id=drill_id("replay", TWO_ROOKS), fen=TWO_ROOKS,
                   replay={"moves": ["a1a2", "h8g8"], "mistake_fen": mistake,
                           "mistake_id": drill.id})


# --- Find ---

def test_first_miss_gives_hint_second_shows_the_move(sf, dec19_pgn):
    fen = fen_before(dec19_pgn, 41, "black")
    item = item_of(make_drill(fen, "h6a6", mate_in=1, played="b3b7"))
    st = runner.new_state(item)
    first = runner.view(item, st)
    assert first["prompt"] == "Play your move." and first["reveal"] is None
    assert "h6a6" not in json.dumps(first)

    play(sf, item, st, "move", "b3b7")  # a check, not mate
    v = runner.view(item, st)
    assert v["phase"] == "move" and v["fen"] == fen and "check" in v["message"].lower()
    assert v["reveal"] is None and "h6a6" not in json.dumps(v)

    play(sf, item, st, "move", "b3b7")
    v = runner.view(item, st)
    assert v["phase"] == "failed" and v["actions"] == ["next"]
    assert v["reveal"]["move"] == "h6a6" and v["reveal"]["san"] == "Ra6#"
    assert "checkmate" in v["message"].lower()
    assert st["result"] == {"passed": False, "hinted": True, "safety": None}


def test_pass_on_first_try(sf, dec19_pgn):
    fen = fen_before(dec19_pgn, 41, "black")
    item = item_of(make_drill(fen, "h6a6", mate_in=1, played="b3b7"))
    st = runner.new_state(item)
    play(sf, item, st, "move", "h6a6")
    v = runner.view(item, st)
    assert v["phase"] == "passed" and v["last_move"] == "h6a6" and v["reveal"] is None
    assert "checkmate" in v["message"].lower()
    assert st["result"]["passed"] and not st["result"]["hinted"]


def test_hint_then_pass_counts_as_hinted(sf):
    item = item_of(make_drill(TWO_ROOKS, "a1a8", mate_in=1))
    st = runner.new_state(item)
    play(sf, item, st, "hint")
    assert runner.view(item, st)["actions"] == ["answer"]
    play(sf, item, st, "move", "a1a8")
    assert st["result"] == {"passed": True, "hinted": True, "safety": None}


def test_answer_button_reveals_at_once(sf):
    item = item_of(make_drill(FREE_QUEEN, "d1d5", played="e1f1"))
    st = runner.new_state(item)
    play(sf, item, st, "answer")
    v = runner.view(item, st)
    assert v["phase"] == "failed" and v["reveal"]["move"] == "d1d5"
    assert st["result"]["hinted"] and not st["result"]["passed"]


def test_illegal_move_and_wrong_phase_are_refused(sf):
    item = item_of(make_drill(FREE_QUEEN, "d1d5"))
    st = runner.new_state(item)
    for bad in ("a1a8", "nonsense", None):
        with pytest.raises(runner.ActionError):
            runner.act(sf, item, st, "move", bad)
    for action in ("next", "keep", "retry", "safety"):
        with pytest.raises(runner.ActionError):
            runner.act(sf, item, st, action, None)
    assert st == runner.new_state(item)


def test_promotions_are_listed_and_playable(sf):
    fen = "7k/4P1pp/8/8/8/8/8/K7 w - - 0 1"
    item = item_of(make_drill(fen, "e7e8q", mate_in=1))
    st = runner.new_state(item)
    assert runner.view(item, st)["promotions"] == ["e7e8"]
    play(sf, item, st, "move", "e7e8q")
    assert st["phase"] == "passed"


def test_quiet_drill_message_does_not_claim_a_tactic(sf):
    import chess
    board = chess.Board()
    board.push_uci("e2e4")
    item = item_of(make_drill(board.fen(), "e7e5", kind="quiet"))
    st = runner.new_state(item)
    play(sf, item, st, "move", "c7c5")
    assert st["phase"] == "passed" and "nothing was wrong" in st["message"].lower()


def test_warmup_may_name_the_theme_but_main_may_not(sf):
    drill = make_drill(TWO_ROOKS, "a1a8", mate_in=1)
    assert "checkmate" in runner.view(item_of(drill, "warmup"), runner.new_state(item_of(drill)))["prompt"]
    assert runner.view(item_of(drill), runner.new_state(item_of(drill)))["prompt"] == "Play your move."


# --- Safety check ---

def test_safety_question_then_correct_bad_move(sf):
    item = item_of(make_drill(FREE_QUEEN, "d1d5", played="e1f1"), safety=True)
    st = runner.new_state(item)
    play(sf, item, st, "move", "e1f1")  # leaves the queen hanging to Qxd1+
    v = runner.view(item, st)
    assert v["phase"] == "safety" and v["actions"] == ["none"]
    assert "d5" in v["legal"] and "d1" in v["legal"]["d5"]  # the opponent's pieces move now
    assert v["last_move"] == "e1f1" and "message" in v

    play(sf, item, st, "safety", None)  # "None" is wrong here
    v = runner.view(item, st)
    assert v["phase"] == "recheck" and v["actions"] == ["keep"]
    assert v["message"].startswith("Not quite") and "Qxd1" in v["message"]
    assert v["fen"] == item["drill"]["fen"]  # the move is held, not played, and no verdict yet
    assert st["result"] is None

    play(sf, item, st, "move", "d1d5")  # change to the winning capture
    assert st["phase"] == "passed"
    assert st["result"]["safety"] == {"answer_correct": False, "move_bad": True, "corrected": True}


def test_keeping_a_bad_move_is_a_miss(sf):
    item = item_of(make_drill(FREE_QUEEN, "d1d5", played="e1f1"), safety=True)
    st = runner.new_state(item)
    play(sf, item, st, "move", "e1f1")
    play(sf, item, st, "safety", "d5d1")  # the right answer
    assert st["safety"]["answer_correct"] is True
    play(sf, item, st, "keep")
    assert st["phase"] == "move" and st["misses"] == 1  # first miss: hint, try again
    assert st["safety"]["corrected"] is False
    play(sf, item, st, "move", "e1f1")  # the question is not asked twice
    assert st["phase"] == "failed"
    assert st["result"]["safety"]["move_bad"] is True


def test_good_move_gets_the_question_too_and_checkmate_skips_it(sf):
    item = item_of(make_drill(FREE_QUEEN, "d1d5"), safety=True)
    st = runner.new_state(item)
    play(sf, item, st, "move", "d1d5")
    assert st["phase"] == "safety"
    play(sf, item, st, "none")
    assert st["phase"] == "recheck"
    play(sf, item, st, "keep")
    assert st["phase"] == "passed"
    assert st["result"]["safety"] == {"answer_correct": True, "move_bad": False, "corrected": False}

    mate = item_of(make_drill(TWO_ROOKS, "a1a8", mate_in=1), safety=True)
    st = runner.new_state(mate)
    play(sf, mate, st, "move", "a1a8")
    assert st["phase"] == "passed"  # no question after the move that ends the game


def test_safety_answer_must_be_a_legal_opponent_move(sf):
    item = item_of(make_drill(FREE_QUEEN, "d1d5"), safety=True)
    st = runner.new_state(item)
    play(sf, item, st, "move", "d1d5")
    with pytest.raises(runner.ActionError):
        runner.act(sf, item, st, "safety", "d1d2")


# --- Finish ---

def test_finish_stalemate_is_a_slip_and_retry_starts_before_it(sf):
    item = item_of(make_drill(STALEMATE_TRAP, "g1g7", mate_in=1, kind="finish"), "finish")
    st = runner.new_state(item)
    play(sf, item, st, "move", "g1g6")
    v = runner.view(item, st)
    assert v["phase"] == "slipped" and v["actions"] == ["retry"] and "stalemate" in v["message"].lower()
    assert v["last_move"] == "g1g6"
    play(sf, item, st, "retry")
    assert runner.view(item, st)["fen"] == STALEMATE_TRAP
    play(sf, item, st, "move", "g1g7")
    assert st["phase"] == "passed" and st["result"]["passed"] is False  # the retry does not erase the miss
    assert "miss" in st["message"]


def test_finish_losing_the_queen_slips(sf):
    basic = make_drill(QUEEN_ENDING, "h1c6", kind="basic")
    item = item_of(basic, "finish")
    st = runner.new_state(item)
    assert runner.view(item, st)["card"]  # a method card opens with a basic mate
    play(sf, item, st, "move", "h1e4")  # Qe4+ Kxe4
    assert st["phase"] == "slipped"


def test_finish_plays_until_checkmate_against_the_engine(sf):
    item = item_of(make_drill(TWO_ROOKS, "a1a8", mate_in=1, kind="finish"), "finish")
    st = runner.new_state(item)
    play(sf, item, st, "move", "a1a8")
    assert st["phase"] == "passed" and st["result"]["passed"] is True


def test_finish_engine_replies_and_card_toggles(sf):
    item = item_of(make_drill(QUEEN_ENDING, "h1c6", kind="basic"), "finish")
    st = runner.new_state(item)
    play(sf, item, st, "move", "h1c6")
    v = runner.view(item, st)
    assert v["phase"] == "move" and len(st["moves"]) == 2 and v["last_move"] == st["moves"][1]
    assert "card" in v["actions"]
    play(sf, item, st, "card")
    assert runner.view(item, st)["card"] is None
    play(sf, item, st, "card")
    assert runner.view(item, st)["card"]


# --- Replay ---

def test_replay_follows_the_game_then_judges_the_mistake_move(sf):
    item = item_of(replay_drill())
    st = runner.new_state(item)
    play(sf, item, st, "move", "a1a2")  # the game's move: its reply follows
    v = runner.view(item, st)
    assert v["phase"] == "move" and st["moves"] == ["a1a2", "h8g8"] and v["last_move"] == "h8g8"
    play(sf, item, st, "move", "a2a8")  # mate where the game went wrong
    assert st["phase"] == "passed" and st["result"]["safety"] == {"repeated": False, "fixed": False}


def test_replay_repeat_runs_again_with_safety_and_records_the_fix(sf):
    item = item_of(replay_drill())
    st = runner.new_state(item)
    play(sf, item, st, "move", "a1a2")
    play(sf, item, st, "move", "g1h1")  # the mistake again: no mate
    assert st["phase"] == "move" and st["run"] == 2 and st["moves"] == [] and st["repeated"]
    play(sf, item, st, "move", "a1a2")  # the second run asks the safety question
    assert st["phase"] == "safety"
    play(sf, item, st, "none")
    play(sf, item, st, "keep")
    assert st["phase"] == "move" and st["moves"] == ["a1a2", "h8g8"]
    play(sf, item, st, "move", "a2a8")
    assert st["phase"] == "passed"
    assert st["result"] == {"passed": False, "hinted": False,
                            "safety": {"repeated": True, "fixed": True}}


def test_replay_leaving_the_line_gets_an_engine_reply(sf):
    item = item_of(replay_drill())
    st = runner.new_state(item)
    play(sf, item, st, "move", "a1a3")  # not the game's move
    assert st["left"] == 1 and len(st["moves"]) == 2 and st["phase"] == "move"
    assert runner.view(item, st)["last_move"] == st["moves"][1]


def test_replay_ends_two_moves_after_leaving_the_line(sf):
    item = item_of(replay_drill())
    st = runner.new_state(item)
    play(sf, item, st, "move", "a1a3")
    for _ in range(2):
        assert st["phase"] == "move"
        legal = runner.view(item, st)["legal"]
        # a quiet shuffle with the rook on the a-file or the first rank
        uci = next(f"{src}{dst}" for src, tos in legal.items() for dst in tos
                   if src in ("a3", "a4", "a2", "g1", "h1") and dst in ("a2", "a3", "a4", "h1", "g1"))
        play(sf, item, st, "move", uci)
    assert st["phase"] == "passed"


# --- Draws and replay judging (review fixes) ---

ROOK_ENDING = "8/8/8/4k3/8/8/8/R3K3 w - - 0 1"


def scripted_replies(monkeypatch, replies):
    queue = list(replies)
    monkeypatch.setattr(runner, "_engine_reply", lambda engine, board: chess.Move.from_uci(queue.pop(0)))


def test_finish_threefold_is_a_slip_only_on_the_third_occurrence(sf, monkeypatch):
    scripted_replies(monkeypatch, ["e5d5", "d5e5", "e5d5", "d5e5", "e5d5"])
    item = item_of(make_drill(ROOK_ENDING, "a1a8", kind="finish"), "finish")
    st = runner.new_state(item)
    # the position after the owner's 1st, 3rd and 5th moves is the same one
    for uci in ["a1a2", "a2b2", "b2a2", "a2b2"]:
        play(sf, item, st, "move", uci)
        assert st["phase"] == "move", (uci, st["message"])
    play(sf, item, st, "move", "b2a2")
    assert st["phase"] == "slipped" and "three times" in st["message"]


def test_finish_fifty_moves_is_a_slip_only_when_the_clock_reaches_100(sf, monkeypatch):
    scripted_replies(monkeypatch, ["e5d5"])
    # the engine's own score drops near the fifty-move limit, so fix the evaluation here
    monkeypatch.setattr(runner, "evaluate", lambda *a, **k: judge_module.Evaluation(0.95, None, []))
    item = item_of(make_drill("8/8/8/4k3/8/8/8/R3K3 w - - 97 80", "a1a8", kind="finish"), "finish")
    st = runner.new_state(item)
    play(sf, item, st, "move", "a1a2")  # clock 98, then 99 after the reply
    assert st["phase"] == "move", st["message"]
    play(sf, item, st, "move", "a2b2")  # clock 100
    assert st["phase"] == "slipped" and "fifty" in st["message"].lower()


def test_finish_fifty_move_slip_retry_restarts_the_drill(sf, monkeypatch):
    scripted_replies(monkeypatch, ["e5d5"])
    monkeypatch.setattr(runner, "evaluate", lambda *a, **k: judge_module.Evaluation(0.95, None, []))
    fen = "8/8/8/4k3/8/8/8/R3K3 w - - 97 80"
    item = item_of(make_drill(fen, "a1a8", kind="finish"), "finish")
    st = runner.new_state(item)
    play(sf, item, st, "move", "a1a2")
    play(sf, item, st, "move", "a2b2")
    assert st["phase"] == "slipped"
    play(sf, item, st, "retry")
    assert runner._board(item, st).fen() == chess.Board(fen).fen() and st["moves"] == []


def test_finish_judged_without_history_or_move_count(sf, monkeypatch):
    scripted_replies(monkeypatch, ["e5d5"])
    seen = []

    def fake_eval(engine, board, owner):
        seen.append((board.halfmove_clock, len(board.move_stack)))
        return judge_module.Evaluation(0.95, None, [])
    monkeypatch.setattr(runner, "evaluate", fake_eval)
    item = item_of(make_drill("8/8/8/4k3/8/8/8/R3K3 w - - 60 60", "a1a8", kind="finish"), "finish")
    st = runner.new_state(item)
    play(sf, item, st, "move", "a1a2")
    assert seen == [(0, 0)]


def fake_verdict(before, after, passed):
    return judge_module.Verdict(passed, False, before, after, None)


def test_replay_run_two_game_move_is_not_a_repeat(sf, monkeypatch):
    item = item_of(replay_drill())
    st = runner.new_state(item)
    play(sf, item, st, "move", "a1a2")
    play(sf, item, st, "move", "g1h1")  # the mistake: run 2 starts
    assert st["run"] == 2
    real = runner.judge_move
    monkeypatch.setattr(runner, "judge_move",
                        lambda e, d, fen, uci: fake_verdict(0.9, 0.5, False) if d.kind == "find" else real(e, d, fen, uci))
    play(sf, item, st, "move", "a1a2")  # the game's own move, which looks bad to the judge
    assert st["phase"] == "safety"
    play(sf, item, st, "none")
    play(sf, item, st, "keep")
    assert st["phase"] == "move" and st["moves"] == ["a1a2", "h8g8"]


def test_replay_small_slip_at_the_mistake_is_not_a_repeat(sf, monkeypatch):
    item = item_of(replace(replay_drill(), mate_in=None, point="win_piece"))
    st = runner.new_state(item)
    play(sf, item, st, "move", "a1a2")
    monkeypatch.setattr(runner, "judge_move", lambda e, d, fen, uci: fake_verdict(0.62, 0.55, False))
    play(sf, item, st, "move", "a2a3")
    assert st["run"] == 1 and not st["repeated"] and st["phase"] == "move"
    assert st["left"] == 1 and len(st["moves"]) == 4  # the engine replied; the replay goes on
    assert "lot away" not in st["message"] if st["message"] else True


def test_replay_big_drop_or_the_played_move_is_a_repeat(sf, monkeypatch):
    drill = replace(replay_drill(), mate_in=None, point="win_piece")
    for before, after, uci in [(0.62, 0.40, "a2a3"), (0.62, 0.58, "g1h1")]:
        item = item_of(drill)
        st = runner.new_state(item)
        play(sf, item, st, "move", "a1a2")
        monkeypatch.setattr(runner, "judge_move", lambda e, d, fen, u, b=before, a=after: fake_verdict(b, a, False))
        play(sf, item, st, "move", uci)
        assert st["run"] == 2 and st["repeated"]


def test_replay_missed_mate_says_the_mate_was_missed(sf):
    item = item_of(replay_drill())
    st = runner.new_state(item)
    play(sf, item, st, "move", "a1a2")
    play(sf, item, st, "move", "g1h1")
    assert "mate" in st["message"].lower() and "lot away" not in st["message"]


# --- Review fixes ---

BASIC_TWO_ROOKS = "8/8/8/6k1/7R/3K4/8/R7 w - - 0 1"


def any_legal(item, st):
    """A legal move that gives no check and ends nothing."""
    board = runner._board(item, st)
    for move in board.legal_moves:
        if not board.gives_check(move) and not board.is_capture(move):
            return move.uci()


def test_a_finish_can_be_skipped_and_counts_as_a_miss(sf):
    item = item_of(make_drill(TWO_ROOKS, "a1a8", mate_in=1, kind="finish"), "finish")
    st = runner.new_state(item)
    assert "skip" in runner.view(item, st)["actions"] and "stop" in runner.view(item, st)["actions"]
    play(sf, item, st, "skip")
    assert st["phase"] == "failed" and runner.view(item, st)["actions"] == ["next"]
    assert st["result"]["passed"] is False and "tomorrow" in st["message"]


def test_other_items_cannot_be_skipped(sf):
    item = item_of(make_drill(FREE_QUEEN, "d1d5"))
    st = runner.new_state(item)
    assert "skip" not in runner.view(item, st)["actions"]
    with pytest.raises(runner.ActionError):
        runner.act(sf, item, st, "skip")


def test_basic_mates_have_no_hint_button_only_the_card(sf):
    item = item_of(make_drill(QUEEN_ENDING, "h1c6", kind="basic"), "finish")
    actions = runner.view(item, runner.new_state(item))["actions"]
    assert "hint" not in actions and "card" in actions and "skip" in actions


def test_stalemating_move_is_named_stalemate_and_skips_the_safety_question(sf):
    item = item_of(make_drill(STALEMATE_TRAP, "g1g7", mate_in=1, played="g1g6"), safety=True)
    st = runner.new_state(item)
    play(sf, item, st, "move", "g1g6")
    v = runner.view(item, st)
    assert v["phase"] == "move" and "stalemate" in v["message"].lower()  # no question first
    assert "unless it is check" in v["message"] or "nowhere to go" in v["message"]
    play(sf, item, st, "move", "g1g6")
    v = runner.view(item, st)
    assert v["phase"] == "failed" and "stalemate" in v["message"].lower()
    assert "Qg7#" in v["message"]


def test_a_move_that_ends_the_game_skips_the_safety_question(sf):
    item = item_of(make_drill(FREE_QUEEN, "d1d5", played="e1f1"), safety=True)
    st = runner.new_state(item)
    play(sf, item, st, "move", "d1d5")
    assert st["phase"] == "safety"  # an ordinary good move is still asked about
    stale = item_of(make_drill(STALEMATE_TRAP, "g1g7", point="win_piece"), safety=True)
    st = runner.new_state(stale)
    play(sf, stale, st, "move", "g1g6")
    assert st["phase"] != "safety"


def test_the_answer_also_explains_the_move_just_tried(sf, monkeypatch):
    monkeypatch.setattr(runner.explain, "explain_tried", lambda drill, uci, engine: f"TRIED {uci}")
    monkeypatch.setattr(runner.explain, "explain_played", lambda drill, engine: "PLAYED")
    item = item_of(make_drill(TWO_ROOKS, "a1a8", mate_in=1, played="g1g2"))
    st = runner.new_state(item)
    play(sf, item, st, "move", "g1g3")
    play(sf, item, st, "answer")
    text = st["message"]
    assert "TRIED g1g3" in text and text.endswith("PLAYED")
    assert text.index("is checkmate") < text.index("TRIED") < text.index("PLAYED")


def test_the_king_taking_a_rook_is_a_slip_and_the_card_follows_the_board(sf):
    item = item_of(make_drill(BASIC_TWO_ROOKS, "h4h5", kind="basic"), "finish")
    st = runner.new_state(item)
    assert runner.view(item, st)["card"][0].startswith("Use one rook")
    play(sf, item, st, "move", "h4g4")  # Rg4+ Kxg4
    v = runner.view(item, st)
    assert v["phase"] == "slipped" and "king took your rook" in v["message"]
    assert v["card"][0].startswith("Use the rook to cut")  # one rook is left: the king and rook card
    play(sf, item, st, "retry")
    assert runner.view(item, st)["fen"] == chess.Board(BASIC_TWO_ROOKS).fen()


def test_fifty_move_message_restarts_and_says_draw_once(sf, monkeypatch):
    scripted_replies(monkeypatch, ["e5d5"])
    monkeypatch.setattr(runner, "evaluate", lambda *a, **k: judge_module.Evaluation(0.95, None, []))
    item = item_of(make_drill("8/8/8/4k3/8/8/8/R3K3 w - - 97 80", "a1a8", kind="finish"), "finish")
    st = runner.new_state(item)
    play(sf, item, st, "move", "a1a2")
    play(sf, item, st, "move", "a2b2")
    msg = st["message"]
    assert msg.endswith("Start this exercise again from the beginning.")
    assert msg.lower().count("draw") == 1 and "from before it" not in msg


def test_held_move_is_named_and_marked_while_rechecking(sf):
    item = item_of(make_drill(FREE_QUEEN, "d1d5", played="e1f1"), safety=True)
    st = runner.new_state(item)
    play(sf, item, st, "move", "e1f1")
    assert runner.view(item, st)["held"] == "Kf1"
    play(sf, item, st, "safety", "d5d1")
    v = runner.view(item, st)
    assert v["phase"] == "recheck" and v["held"] == "Kf1" and v["last_move"] == "e1f1"
    assert v["message"].startswith("Right. Qxd1+ is dangerous.")
    assert "Keep Kf1" in v["message"]
    play(sf, item, st, "keep")
    assert runner.view(item, st)["held"] is None


# --- Replay review fixes ---

def replay_plain():
    return item_of(replace(replay_drill(), mate_in=None, point="win_piece"))


def leave_the_line(sf, monkeypatch, drops, final_win):
    """Play off the game's line three times, each judged as the given (before, after) pair."""
    item = replay_plain()
    st = runner.new_state(item)
    play(sf, item, st, "move", "a1a2")
    pairs = iter(drops)
    monkeypatch.setattr(runner, "judge_move",
                        lambda e, d, fen, uci: fake_verdict(*next(pairs), False))
    monkeypatch.setattr(runner, "evaluate",
                        lambda *a, **k: judge_module.Evaluation(final_win, None, []))
    for _ in range(3):
        if st["phase"] != "move":
            break
        play(sf, item, st, "move", any_legal(item, st))
    return item, st


def test_several_small_slips_in_a_replay_add_up_to_a_repeat(sf, monkeypatch):
    item, st = leave_the_line(sf, monkeypatch, [(0.62, 0.52), (0.52, 0.45), (0.45, 0.40)], 0.30)
    assert st["run"] == 2 and st["repeated"] and st["phase"] == "move"
    assert "safely" not in st["message"] and "once more" in st["message"]


def test_a_second_run_that_slips_away_again_fails(sf, monkeypatch):
    item = replay_plain()
    st = runner.new_state(item)
    st.update(run=2, repeated=True, left=3, ref_win=0.62)
    monkeypatch.setattr(runner, "evaluate", lambda *a, **k: judge_module.Evaluation(0.30, None, []))
    runner._end_left_line(sf, runner.drill_of(item), st, chess.Board(TWO_ROOKS), "a1a2", False)
    assert st["phase"] == "failed" and st["result"]["passed"] is False
    assert "lot worse" in st["message"]


def test_a_small_total_drop_is_neutral_not_safe(sf, monkeypatch):
    item, st = leave_the_line(sf, monkeypatch, [(0.62, 0.55), (0.55, 0.52), (0.52, 0.50)], 0.50)
    assert st["phase"] == "passed" and "safely" not in st["message"]
    assert "a little worse" in st["message"]
    assert st["result"]["passed"] is True


def test_no_drop_still_says_played_on_safely(sf, monkeypatch):
    item, st = leave_the_line(sf, monkeypatch, [(0.62, 0.60), (0.60, 0.60), (0.60, 0.61)], 0.61)
    assert st["phase"] == "passed" and "played on safely" in st["message"]


def test_a_replay_where_the_player_is_mated_is_not_a_pass(sf, monkeypatch):
    mistake = "r5kN/5pp1/7p/8/8/1q6/5PPP/6K1 w - - 0 1"  # Nxf7 allows Ra1#
    drill = make_drill(mistake, "g2g3", played="h8g6")
    drill = replace(drill, kind="replay", id=drill_id("replay", mistake), fen=mistake,
                    replay={"moves": [], "mistake_fen": mistake, "mistake_id": drill.id})
    item = item_of(drill)
    st = runner.new_state(item)
    # in this lost position the judge sees only a small slip; the engine then mates with Ra1#
    monkeypatch.setattr(runner, "judge_move", lambda e, d, fen, uci: fake_verdict(0.10, 0.05, False))
    play(sf, item, st, "move", "h8f7")
    assert st["phase"] == "move" and st["run"] == 2 and st["repeated"], st["message"]
    assert "allowed checkmate" in st["message"] and st["moves"] == []


def _quiet_item():
    board = chess.Board()
    board.push_uci("e2e4")
    return item_of(make_drill(board.fen(), "e7e5", kind="quiet"))


def _quiet_pass(monkeypatch, win_before, win_after, uci="c7c5"):
    item = _quiet_item()
    st = runner.new_state(item)
    monkeypatch.setattr(runner, "_judge", lambda engine, drill, st, fen, uci: judge_module.Verdict(
        True, False, win_before, win_after, None))
    runner.act(None, item, st, "move", uci)
    return st


def test_quiet_praise_says_nothing_was_wrong_only_for_a_move_close_to_the_best(monkeypatch):
    st = _quiet_pass(monkeypatch, 0.60, 0.59)
    assert st["phase"] == "passed" and "nothing was wrong" in st["message"].lower()


def test_quiet_pass_that_missed_something_is_not_called_nothing_wrong(monkeypatch):
    st = _quiet_pass(monkeypatch, 0.80, 0.72)
    assert st["phase"] == "passed"
    assert "nothing was wrong" not in st["message"].lower()
    assert "e5" in st["message"]  # the engine's first choice is named
