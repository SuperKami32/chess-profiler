"""The opening item in the runner: plan, then move, then the card. Judged by a real engine."""

import json
from dataclasses import asdict, replace

import pytest

from src.trainer import runner
from src.trainer.drills import drill_id
from src.trainer.openings import Record
from tests.trainer_helpers import make_drill

pytestmark = pytest.mark.engine

# 1.e4 d6 2.d4 Nf6 3.e5 dxe5 4.dxe5 Nd5 5.Bb5+ c6 6.Ba4 g6 7.Nc3: ...Nxc3 is best, ...Bg7 loses 36
REACT_FEN = "rnbqkb1r/pp2pp1p/2p3p1/3nP3/B7/2N5/PPP2PPP/R1BQK1NR b KQkq - 1 7"
# 1.d4 d6 2.Nf3 Nf6 3.g3 Bg4: Bg2 keeps the setup
KEEP_FEN = "rn1qkb1r/ppp1pppp/3p1n2/8/3P2b1/5NP1/PPP1PP1P/RNBQKB1R w KQkq - 1 4"
# 1.d4 e6 2.c4 Bb4+: White is in check, no setup move answers it
CHECK_FEN = "rnbqk1nr/pppp1ppp/4p3/8/1bPP4/8/PP2PPPP/RNBQKBNR w KQkq - 1 3"


def opening_item(fen, best, answer, setup=None, loss=None, card="B_Bb5", played="", safety=False):
    drill = make_drill(fen, best, kind="opening", point="none", played=played)
    drill = replace(drill, skill="opening", id=drill_id("opening", fen), mate_in=None, game_date="2026-12-04",
                    opening={"answer": answer, "card": card, "moment": "deviation", "setup": setup,
                             "loss": loss, "last": None, "depth": 16})
    return {"stage": "opening", "safety": safety, "drill": asdict(drill)}


def react_item(**kw):
    return opening_item(REACT_FEN, "d5c3", "react", "f8g7", 0.36, **kw)


def keep_item(**kw):
    return opening_item(KEEP_FEN, "f1g2", "keep", "f1g2", 0.0, card="W_Bg4", **kw)


def move_only_item(**kw):
    return opening_item(CHECK_FEN, "c1d2", "none", card="W_e6", **kw)


def play(sf, item, st, action, uci=None):
    runner.act(sf, item, st, action, uci)
    return st


def test_plan_comes_first_with_no_moves_and_the_same_prompt_every_time(sf):
    for item in (react_item(), keep_item()):
        st = runner.new_state(item)
        v = runner.view(item, st)
        assert v["phase"] == "plan" and v["title"] == "Opening"
        assert v["prompt"] == "Your opponent left the usual path. Keep your setup or react?"
        assert v["legal"] == {} and v["promotions"] == []
        assert v["actions"] == ["plan_keep", "plan_react"]
        assert v["source"] == "From your game on Dec 4"


def test_moves_are_refused_in_the_plan_phase(sf):
    item = react_item()
    st = runner.new_state(item)
    for bad in ("d5c3", "f8g7"):
        with pytest.raises(runner.ActionError):
            runner.act(sf, item, st, "move", bad)
    for action in ("hint", "answer", "next", "keep", "none"):
        with pytest.raises(runner.ActionError):
            runner.act(sf, item, st, action)
    assert st == runner.new_state(item)


def test_plan_actions_are_refused_outside_the_plan_phase(sf):
    item = react_item()
    st = runner.new_state(item)
    play(sf, item, st, "plan_react")
    with pytest.raises(runner.ActionError):
        runner.act(sf, item, st, "plan_keep")
    with pytest.raises(runner.ActionError):
        runner.act(sf, find_item(), runner.new_state(find_item()), "plan_keep")


def find_item():
    return {"stage": "main", "safety": False,
            "drill": asdict(make_drill("4k3/8/8/3q4/8/8/8/3QK3 w - - 0 1", "d1d5"))}


def test_after_the_plan_the_page_only_says_to_play_a_move(sf):
    item = react_item()
    st = play(sf, item, runner.new_state(item), "plan_keep")        # the wrong answer
    v = runner.view(item, st)
    assert v["phase"] == "move" and v["prompt"] == "Which move?" and v["message"] == "Now play your move."
    assert v["legal"]
    assert "right" not in json.dumps(v).lower().replace("copyright", "")  # no feedback on the plan yet


def test_react_plan_right_and_move_good_is_a_pass(sf):
    item = react_item()
    st = runner.new_state(item)
    play(sf, item, st, "plan_react")
    play(sf, item, st, "move", "d5c3")
    v = runner.view(item, st)
    assert v["phase"] == "passed"
    assert st["result"] == {"passed": True, "hinted": False,
                            "safety": {"plan": "react", "plan_right": True}}
    assert ("This needed a reaction. The best setup move, Bg7, gives away 36 points of winning chance; "
            "the best move was Nxc3.") in v["message"]
    assert "Right." in v["message"]


def test_plan_wrong_but_move_good_is_a_miss(sf):
    item = react_item()
    st = runner.new_state(item)
    play(sf, item, st, "plan_keep")
    play(sf, item, st, "move", "d5c3")
    assert st["phase"] == "passed"
    assert st["result"]["passed"] is False
    assert st["result"]["safety"] == {"plan": "keep", "plan_right": False}
    assert "Not this time." in st["message"] and "This needed a reaction" in st["message"]


def test_keep_answer_sentence(sf):
    item = keep_item()
    st = runner.new_state(item)
    play(sf, item, st, "plan_keep")
    play(sf, item, st, "move", "f1g2")
    assert st["result"]["passed"] is True
    assert "Your setup move Bg2 was fine here: it keeps nearly all of your winning chance." in st["message"]


def test_a_hint_makes_a_pass_a_miss_and_comes_from_the_checklist(sf):
    item = react_item()
    st = runner.new_state(item)
    play(sf, item, st, "plan_react")
    play(sf, item, st, "hint")
    assert st["message"] == "What did your opponent's last move attack? Can anything be taken for free?"
    play(sf, item, st, "move", "d5c3")
    assert st["result"]["hinted"] is True        # the store counts a hint as a miss


def test_wrong_move_gives_the_hint_and_the_second_shows_the_answer(sf):
    item = react_item(played="f8g7")
    st = runner.new_state(item)
    play(sf, item, st, "plan_react")
    play(sf, item, st, "move", "f8g7")
    assert st["phase"] == "move" and st["hinted"]
    assert "What did your opponent's last move attack?" in st["message"]
    play(sf, item, st, "move", "f8g7")
    v = runner.view(item, st)
    assert v["phase"] == "failed" and v["reveal"]["san"] == "Nxc3"
    assert st["result"]["passed"] is False and st["result"]["safety"]["plan_right"] is True
    assert "This needed a reaction" in v["message"]


def test_move_only_items_have_no_plan_phase(sf):
    item = move_only_item()
    st = runner.new_state(item)
    v = runner.view(item, st)
    assert st["phase"] == "move" and v["prompt"] == "Which move?"
    assert "plan_keep" not in v["actions"]
    play(sf, item, st, "move", "c1d2")
    assert st["phase"] == "passed" and st["result"] == {"passed": True, "hinted": False, "safety": None}
    assert "setup move" not in st["message"]


def test_the_safety_question_is_never_asked_on_an_opening_item(sf):
    item = react_item(safety=True)
    st = runner.new_state(item)
    play(sf, item, st, "plan_react")
    play(sf, item, st, "move", "d5c3")
    assert st["phase"] == "passed"           # no "safety" phase in between


def test_the_view_before_the_result_holds_no_answer_best_move_or_card(sf):
    item = react_item()
    st = runner.new_state(item)
    seen = [runner.view(item, st)]
    play(sf, item, st, "plan_react")
    seen.append(runner.view(item, st))
    play(sf, item, st, "move", "f8g7")                  # a wrong move: the hint, still no answer
    seen.append(runner.view(item, st))
    for v in seen:
        text = json.dumps(v)
        assert v["card"] is None and v["card_link"] is None and v["reveal"] is None
        assert "d5c3" not in text and "Nxc3" not in text and "Rule:" not in text
        assert "react" not in v["message"].lower() if v["message"] else True


def test_the_card_shows_once_the_item_has_ended_with_the_record_and_a_link(sf):
    item = react_item()
    st = runner.new_state(item)
    play(sf, item, st, "plan_react")
    play(sf, item, st, "move", "d5c3")
    v = runner.view(item, st, {"B_Bb5": Record(26, 12, 4, 10)})
    assert v["card_title"] == "A check from b5 (Bb5+)" and v["card_link"] == "/sheet#B_Bb5"
    assert v["card"][0].startswith("When it applies:")
    assert v["card"][-1].startswith("Your record: 26 games, won 12, drew 4, lost 10")
    assert any(line.startswith("Advice:") for line in v["card"])


def test_the_opponents_last_move_is_marked_on_the_board(sf):
    item = react_item()
    item["drill"]["opening"]["last"] = "a4b5"
    st = runner.new_state(item)
    assert runner.view(item, st)["last_move"] == "a4b5"


def test_old_saved_states_without_plan_keys_still_work(sf):
    item = move_only_item()
    st = runner.new_state(item)
    del st["plan"], st["plan_right"]
    play(sf, item, st, "move", "c1d2")
    assert st["phase"] == "passed"
