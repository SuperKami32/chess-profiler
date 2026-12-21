"""The idea block: planning, lessons, Know, Spot and the rules around them (no real engine needed)."""

import json
from dataclasses import replace
from datetime import timedelta

import chess
import pytest

from src.trainer.ideas import BY_KEY, GRACE, IDEA_MINUTES, load_puzzles, mastery
from src.trainer.ideas import block as iblock
from tests.ideas_helpers import DAY, Driver, GreedyEngine
from tests.test_ideas_explain import item as explain_item

KEY = "loose_pieces"
IDEA = BY_KEY[KEY]


@pytest.fixture
def d(tmp_path):
    driver = Driver(tmp_path)
    yield driver
    driver.close()


def preset(driver, key=KEY, **changes):
    state = mastery.start(None, key, DAY)
    state.update(changes)
    driver.store.save_idea_progress(states=[state])
    return state


# --- Planning ---

def test_the_first_block_starts_idea_one_with_way_a_and_plans_a_lesson_and_know(d):
    v = d.begin()
    assert (v["screen"], v["idea"]["key"], v["mode"], v["plan"]) == ("lesson", KEY, "learn", ["Lesson", "Know"])
    state = d.state()
    assert (state["status"], state["phase"], state["way"], state["started_on"]) == ("learning", "lesson", "A", "2026-12-20")
    assert v["title"].startswith("Loose pieces")


def test_the_plan_for_each_phase_fits_fifteen_minutes(d):
    for phase, expected in (("know", ["Know", "Explain", "Spot"]), ("explain", ["Explain", "Spot"]),
                            ("spot", ["Spot"]), ("lesson", ["Lesson", "Know"])):
        state = mastery.start(None, KEY, DAY)
        state.update(phase=phase, know_ok=int(phase in ("explain", "spot")), explain_ok=int(phase == "spot"))
        d.store.save_idea_progress(states=[state])
        assert iblock.plan_preview(d.work(), iblock.new_block(d.work(), KEY, "learn")) == expected
    assert sum(iblock.MINUTES[k.lower()] for k in ["Know", "Explain", "Spot"]) <= IDEA_MINUTES


def test_a_missing_engine_ends_an_explain_block_with_one_message(d):
    preset(d, phase="explain", know_ok=1)
    v = d.begin()
    assert v["screen"] == "done" and v["message"] == "The chess engine is needed for this step."


def test_a_resting_idea_is_skipped_and_the_next_idea_starts(tmp_path):
    d = Driver(tmp_path, keys=("loose_pieces", "forcing_moves"))
    preset(d, resting_until=(DAY + timedelta(days=3)).isoformat())
    assert d.begin()["idea"]["key"] == "forcing_moves"
    d.close()


def test_the_same_test_at_most_twice_a_day(d):
    preset(d, phase="know", way="A", ways_used=["A"])
    d.begin()
    d.do_know(0)   # fail: lesson B is next, then Know again
    assert d.view["screen"] == "result" and not d.view["result"]["passed"]
    d.act("continue")
    assert d.view["screen"] == "lesson" and d.view["reteach"]
    d.read_lesson()
    assert d.view["screen"] == "know"
    d.do_know(0)   # the second try today
    d.act("continue")
    assert d.view["screen"] == "done"        # no third try today, and no time for it either
    d.next_day()
    v = d.begin()
    assert v["screen"] == "lesson"           # tomorrow it goes on (lesson C), then Know again


def test_a_block_that_is_done_stays_done_for_the_day_and_a_new_day_gives_a_new_block(d):
    preset(d, phase="know", way="A", ways_used=["A"], know_ok=0)
    d.begin()
    d.do_know(5)
    d.act("continue")
    assert d.view["screen"] == "done"
    assert d.begin()["screen"] == "done"      # the same day: the same block
    d.next_day()
    v = d.begin()                             # Explain is next, and this driver has no engine
    assert v["screen"] == "done" and v["message"] == iblock.ENGINE_NEEDED


# --- Lessons ---

def test_a_lesson_opens_with_the_rule_and_its_labelled_claims(d):
    v = d.begin()
    assert v["cursor"] == {"pos": -1, "ply": 0} and v["fen"] is None
    assert v["claims"][0]["text"] == IDEA.rule.text and v["claims"][0]["label_text"]
    assert {"next", "stop"} <= set(v["actions"]) and "back" not in v["actions"]


def test_stepping_through_a_lesson_shows_each_move_and_the_last_step_finishes_it(d):
    d.begin()
    lesson = IDEA.lessons[0]
    d.act("next")                                     # to the first position
    first = lesson.positions[0]
    assert d.view["fen"] == first.fen and d.view["prompt"] == first.question
    d.act("next")
    assert d.view["last_move"] == first.steps[0].uci and d.view["claims"][0]["text"] == first.steps[0].text.text
    assert d.view["role"] == first.steps[0].role and d.view["marks"] == list(first.steps[0].marks)
    d.act("back")
    assert d.view["fen"] == first.fen and d.view["last_move"] is None
    assert d.state()["phase"] == "lesson"             # not finished yet
    d.read_lesson()
    assert d.view["screen"] == "know" and d.view["step_label"] == "Know 1 of 5"
    state = d.state()
    assert (state["phase"], state["ways_used"]) == ("know", ["A"])
    attempts = d.store.idea_attempts(KEY, "lesson")
    assert len(attempts) == 1 and (attempts[0]["score"], attempts[0]["out_of"], attempts[0]["way"]) == (1, 1, "A")


def test_the_last_step_of_the_last_position_finishes_the_lesson_once(d):
    d.begin()
    cursor = None
    while d.view["screen"] == "lesson" and "next" in d.view["actions"]:
        d.act("next")
        cursor = d.view["cursor"]
    assert d.view["actions"][-2:] == ["continue", "stop"] or "continue" in d.view["actions"]
    assert cursor["pos"] == len(IDEA.lessons[0].positions) - 1
    assert d.state()["phase"] == "know" and len(d.store.idea_attempts(KEY, "lesson")) == 1
    d.act("back")
    d.act("next")
    assert len(d.store.idea_attempts(KEY, "lesson")) == 1   # going back and forward is not a second finish


def test_try_your_own_move_is_offered_only_at_listed_steps_and_needs_the_engine(d):
    d.begin()
    position = next(p for p in IDEA.lessons[0].positions if p.try_from)
    index = IDEA.lessons[0].positions.index(position)
    d.act("next")
    for _ in range(index):                              # move on to that position
        while d.view["cursor"]["pos"] < index:
            d.act("next")
    assert d.view["cursor"] == {"pos": index, "ply": 0}
    offered = 0 in position.try_from
    assert ("try" in d.view["actions"]) == offered
    if offered:
        with pytest.raises(iblock.ActionError, match="engine is needed"):
            d.act("try")                                # no engine in this driver
    with pytest.raises(iblock.ActionError):
        d.act("try_move", uci="e2e4")                   # not in try mode


def test_try_your_own_move_with_an_engine_holds_or_breaks_and_changes_no_state(tmp_path):
    d = Driver(tmp_path, engine=GreedyEngine())
    d.begin()
    position = next(p for p in IDEA.lessons[0].positions if 0 in p.try_from)
    index = IDEA.lessons[0].positions.index(position)
    d.act("next")
    while d.view["cursor"]["pos"] < index:
        d.act("next")
    before = d.state()
    d.act("try")
    assert d.view["try_active"] and d.view["actions"] == ["try_back", "stop"] and d.view["legal"]
    board = chess.Board(position.fen)
    legal = next(iter(board.legal_moves)).uci()
    d.act("try_move", uci=legal)
    assert d.view["message"].startswith(("Holds:", "Breaks:"))
    assert d.view["last_move"] != legal or d.view["fen"] != position.fen    # the engine answered
    d.act("try_back")
    assert d.view["fen"] == position.fen and not d.view.get("try_active")
    assert d.state() == before
    d.close()


# --- Know ---

def test_know_options_are_shuffled_by_the_blocks_generator_and_the_answer_is_hidden(tmp_path):
    orders = set()
    for seed in range(6):
        d = Driver(tmp_path / str(seed), seed=seed)
        d.begin()
        d.read_lesson()
        item = d.know_item()
        orders.add(tuple(o["text"] for o in d.view["options"]))
        assert [o["id"] for o in d.view["options"]] == ["a", "b", "c", "d"]
        shown = json.dumps(d.view)
        for o in item.options:
            assert o.why not in shown                       # no reason before the answer
        assert not {"right_id", "why", "correct", "chosen_id"} & set(d.view)
        d.close()
    assert len(orders) > 1
    same = []
    for run in range(2):
        d = Driver(tmp_path / f"same{run}", seed=3)
        d.begin()
        d.read_lesson()
        same.append([o["text"] for o in d.view["options"]])
        d.close()
    assert same[0] == same[1]


def test_know_feedback_names_the_right_option_and_the_reason_of_the_chosen_one(d):
    d.begin()
    d.read_lesson()
    item = d.know_item()
    wrong = next(o for o in item.options if not o.right)
    right = next(o for o in item.options if o.right)
    chosen = next(o["id"] for o in d.view["options"] if o["text"] == wrong.text)
    d.act("answer", option=chosen)
    v = d.view
    assert not v["correct"] and v["why"] == wrong.why and v["right_text"] == right.text
    assert next(o for o in v["options"] if o["id"] == v["right_id"])["text"] == right.text
    with pytest.raises(iblock.ActionError):
        d.act("answer", option=chosen)                       # no second try
    with pytest.raises(iblock.ActionError):
        d.act("bogus")


def test_four_of_five_passes_know_and_three_does_not(tmp_path):
    for right, passed in ((4, True), (3, False), (5, True), (0, False)):
        d = Driver(tmp_path / f"r{right}")
        preset(d, phase="know", way="A", ways_used=["A"])
        d.begin()
        v = d.do_know(right)
        assert v["screen"] == "result" and v["result"]["score"] == right and v["result"]["passed"] is passed
        state = d.state()
        assert state["know_ok"] == int(passed)
        assert (state["phase"] == "explain") == passed
        d.close()


def test_a_failed_know_brings_a_different_lesson_that_opens_with_the_missed_items(d):
    preset(d, phase="know", way="A", ways_used=["A"])
    d.begin()
    d.do_know(2)
    assert "different lesson" in d.view["result"]["next"]
    d.act("continue")
    v = d.view
    assert v["screen"] == "lesson" and v["cursor"]["pos"] == -2 and len(v["reteach"]) == 3
    assert all(r["prompt"] and r["right"] and r["why"] for r in v["reteach"])
    assert v["title"].endswith(IDEA.lessons[1].title)       # way B
    d.act("next")
    assert d.view["cursor"]["pos"] == -1                    # then the intro, as for any lesson
    d.act("back")
    assert d.view["cursor"]["pos"] == -2


def test_the_retaken_test_draws_items_not_shown_yet(d):
    preset(d, phase="know", way="A", ways_used=["A"])
    d.begin()
    first = set(d.store.idea_seen(KEY, "know"))
    assert len(first) == 1
    d.do_know(0)
    shown = set(d.store.idea_seen(KEY, "know"))
    assert len(shown) == 5
    d.act("continue")
    d.read_lesson()
    ids_before = set(shown)
    d.do_know(5)
    assert len(set(d.store.idea_seen(KEY, "know")) - ids_before) == 5


# --- Spot ---

def spot_driver(tmp_path, clock=30, **state):
    d = Driver(tmp_path)
    preset(d, phase="spot", know_ok=1, explain_ok=1, spot_clock=clock, **state)
    d.begin()
    return d


def puzzle_of(view):
    return next(p for p in load_puzzles(KEY) if p.fen == view["fen"])


def play_spot(d, right_in_time=8, seconds=4.0, late_after=None):
    """Answer ten puzzles: the first `right_in_time` right, the rest with a wrong move."""
    for i in range(10):
        p = puzzle_of(d.view)
        if i < right_in_time:
            uci = p.first
        else:
            board = chess.Board(p.fen)
            uci = next(m.uci() for m in board.legal_moves if m.uci() != p.first and m.uci() not in p.also_ok)
        d.now += seconds
        d.act("move", uci=uci)
        d.act("next")
    return d.view


def test_spot_shows_the_puzzle_after_the_opponents_move_and_hides_the_solution(tmp_path):
    d = spot_driver(tmp_path)
    v = d.view
    p = puzzle_of(v)
    assert v["screen"] == "spot" and v["prompt"] == "Your move." and v["last_move"] == p.opponent_move
    assert v["prev_fen"] == p.lichess_fen and v["clock_seconds"] == 30 and v["remaining"] == 30
    assert "reveal" not in v and "first" not in json.dumps({k: v[k] for k in v if k != "legal"})
    assert set(v["legal"]) and chess.Board(p.fen).turn == (v["orientation"] == "white")
    d.close()


def test_spot_first_move_also_ok_and_any_mate_all_pass(tmp_path):
    d = spot_driver(tmp_path)
    p = puzzle_of(d.view)
    d.act("move", uci=p.first)
    assert d.view["correct"] and d.view["message"] == "Right, and in time."
    assert d.view["reveal"]["line_uci"] == list(p.solution) and d.view["reveal"]["fens"]
    d.close()

    mates = [p for p in load_puzzles("mating_patterns") if p.also_ok]
    assert mates, "the mating file lists other mating moves as also_ok"
    for p in mates[:3]:                       # another move of the file's also_ok list passes
        d = Driver(tmp_path / f"also-{p.id}", keys=("mating_patterns",))
        preset(d, key="mating_patterns", phase="spot", know_ok=1, explain_ok=1)
        d.begin()
        d.block["step"]["ids"][0] = p.id
        d.now += 5
        d.act("move", uci=p.also_ok[0])
        assert d.view["correct"], p.id
        d.close()


def test_a_checkmating_move_passes_even_when_it_is_not_listed(tmp_path, monkeypatch):
    from src.trainer import ideas as pkg

    p = next(q for q in load_puzzles("mating_patterns") if q.also_ok and _mates(q.fen, chess.Move.from_uci(q.also_ok[0])))
    unlisted = tuple(replace(q, also_ok=()) if q.id == p.id else q for q in load_puzzles("mating_patterns"))
    monkeypatch.setitem(pkg._puzzle_cache, "mating_patterns", unlisted)
    d = Driver(tmp_path, keys=("mating_patterns",))
    preset(d, key="mating_patterns", phase="spot", know_ok=1, explain_ok=1)
    d.begin()
    d.block["step"]["ids"][0] = p.id
    d.act("move", uci=p.also_ok[0])
    assert d.view["correct"]                    # any checkmate is right, listed or not
    d.close()


def _mates(fen, move) -> bool:
    board = chess.Board(fen)
    board.push(move)
    return board.is_checkmate()


def test_spot_in_time_against_late_uses_a_fake_clock_and_a_one_second_grace(tmp_path):
    d = spot_driver(tmp_path)
    p = puzzle_of(d.view)
    d.now += 30 + GRACE - 0.1
    d.act("move", uci=p.first)
    assert d.view["correct"] and d.view["message"] == "Right, and in time."
    d.act("next")
    p = puzzle_of(d.view)
    d.now += 30 + GRACE + 0.5
    d.act("move", uci=p.first)
    assert not d.view["correct"] and d.view["message"] == "Right, but too slow."
    d.close()


def test_spot_timeout_counts_as_a_miss_and_shows_the_solution(tmp_path):
    d = spot_driver(tmp_path)
    d.now += 31
    d.act("timeout")
    assert not d.view["correct"] and d.view["message"] == "Time is up." and d.view["reveal"]["line_san"]
    d.close()


def test_eight_of_ten_in_time_passes_at_thirty_seconds_and_seven_does_not(tmp_path):
    d = spot_driver(tmp_path / "a")
    assert play_spot(d, 8)["result"]["passed"] and d.state()["status"] == "passed"
    d.close()
    d = spot_driver(tmp_path / "b")
    v = play_spot(d, 7)
    assert v["result"]["score"] == 7 and not v["result"]["passed"]
    s = d.state()
    assert (s["spot_clock"], s["fails"], s["phase"], s["spot_ok"]) == (60, {"spot": 1}, "spot", 0)
    assert "Spot practice at 60 seconds" in v["result"]["next"]
    d.close()


def test_the_clock_steps_down_60_45_30_and_only_thirty_passes(tmp_path):
    d = spot_driver(tmp_path, clock=60)
    assert d.view["clock_seconds"] == 60
    assert play_spot(d, 9)["result"]["practice"] and d.state()["spot_clock"] == 45
    assert d.state()["status"] == "learning"
    d.act("continue")
    assert d.view["screen"] == "spot" and d.view["clock_seconds"] == 45
    play_spot(d, 8)
    assert d.state()["spot_clock"] == 30 and d.state()["status"] == "learning"
    d.act("continue")
    assert d.view["clock_seconds"] == 30
    kinds = [a["kind"] for a in d.store.idea_attempts(KEY, "spot")]
    assert kinds == ["practice", "practice"]
    d.close()


def test_stopping_a_spot_set_throws_it_away_and_marks_its_puzzles_as_shown(tmp_path):
    d = spot_driver(tmp_path)
    ids = list(d.block["step"]["ids"])
    p = puzzle_of(d.view)
    d.act("move", uci=p.first)
    d.act("stop")
    assert d.view["screen"] == "stopped" and d.store.idea_attempts(KEY, "spot") == []
    assert set(d.store.idea_seen(KEY, "spot")) == set(ids)
    d.begin()                                              # carrying on: a new set, other puzzles
    assert d.view["screen"] == "spot" and not set(d.block["step"]["ids"]) & set(ids)
    d.close()


def test_a_spot_set_never_repeats_a_puzzle_and_the_next_set_is_harder(tmp_path):
    d = spot_driver(tmp_path)
    first = list(d.block["step"]["ids"])
    play_spot(d, 8)
    d.next_day()
    preset(d, phase="spot", know_ok=1, explain_ok=1)
    d.begin()
    second = list(d.block["step"]["ids"])
    ratings = {p.id: p.rating for p in load_puzzles(KEY)}
    assert not set(first) & set(second)
    assert max(ratings[i] for i in first) <= min(ratings[i] for i in second)
    d.close()


# --- Results, practice and the done screen ---

def test_passing_all_three_makes_the_idea_passed_with_a_retest_in_a_week(tmp_path):
    d = spot_driver(tmp_path)
    play_spot(d, 10)
    s = d.state()
    assert (s["status"], s["retest_due"], s["evidence_from"]) == ("passed", "2026-12-27", "2026-12-20")
    d.act("continue")
    v = d.view
    assert v["screen"] == "done" and v["summary"]["habit"] == IDEA.habit and "retest" in v["summary"]["next"].lower()
    d.close()


def test_practice_when_everything_is_passed_changes_no_state(tmp_path):
    d = Driver(tmp_path)
    state = mastery.start(None, KEY, DAY)
    for t in mastery.TESTS:
        state = mastery.lesson_done(state, "A", DAY) if state["phase"] == "lesson" else state
        state = mastery.test_result(state, t, True, DAY, clock=30)
    d.store.save_idea_progress(states=[state])
    before = d.state()
    v = d.begin()
    assert v["mode"] == "practice" and v["screen"] == "spot"
    play_spot(d, 4)
    assert d.view["result"]["practice"] and "nothing was changed" in d.view["result"]["next"]
    d.act("continue")
    assert d.view["screen"] == "done" and d.state() == before
    assert [a["kind"] for a in d.store.idea_attempts(KEY, "spot")] == ["practice"]
    d.close()


def test_a_stale_action_or_wrong_action_is_refused_without_changing_anything(d):
    d.begin()
    version = d.block["version"]
    with pytest.raises(iblock.ActionError):
        d.act("answer", option="a")
    with pytest.raises(iblock.ActionError):
        d.act("move", uci="e2e4")
    assert d.block["version"] == version and d.view["screen"] == "lesson"
    d.act("next")
    assert d.block["version"] == version + 1


def test_the_map_rows_show_state_detail_and_evidence(d):
    preset(d, phase="explain", know_ok=1)
    rows = iblock.map_rows(d.work())
    assert [r["key"] for r in rows][0] == "loose_pieces" and len(rows) == 7
    first = rows[0]
    assert first["status"] == "learning" and first["detail"] == "Know passed, Explain next."
    assert first["tests"] == {"know": True, "explain": False, "spot": False} and first["button"] == "continue"
    assert first["evidence"]["primary"].startswith("In your games:")
    others = {r["key"]: r for r in rows[1:]}
    assert all(not r["ready"] and r["button"] is None and r["detail"] == "Not ready yet." for r in others.values())


def test_a_retest_due_comes_before_new_work_and_a_slipping_idea_before_a_new_one(tmp_path):
    d = Driver(tmp_path, keys=("loose_pieces", "forcing_moves"))
    passed = mastery.start(None, "forcing_moves", DAY - timedelta(days=9))
    passed.update(status="passed", phase="done", know_ok=1, explain_ok=1, spot_ok=1, passed_on="2026-12-11",
                  retest_due="2026-12-18")
    d.store.save_idea_progress(states=[passed])
    assert d.begin()["idea"]["key"] == "forcing_moves" and d.view["mode"] == "retest"
    assert d.view["plan"] == ["Know", "Explain", "Spot"]
    d.close()


def test_game_evidence_can_make_a_passed_idea_slipping(tmp_path):
    from src.trainer.ideas.evidence import GameFacts

    d = Driver(tmp_path)
    passed = mastery.start(None, KEY, DAY - timedelta(days=30))
    passed.update(status="passed", phase="done", know_ok=1, explain_ok=1, spot_ok=1, started_on="2026-11-20",
                  passed_on="2026-11-20", evidence_from="2026-11-20", retest_due="2026-12-27")
    d.store.save_idea_progress(states=[passed])
    games = [GameFacts(date="2026-11-%02d" % i, loose_left=1) for i in range(1, 11)] + [
        GameFacts(date="2026-12-%02d" % i, loose_left=1) for i in range(1, 11)]
    w = iblock.Work.open(d.store, DAY, d.rng, 0.0, facts=games, ideas=d.ideas)
    assert iblock.apply_game_slips(w) == [KEY]
    w.commit(None)
    s = d.state()
    assert (s["status"], s["slip_reason"], s["phase"]) == ("slipping", "games", "know")
    d.close()


# --- The re-teach screen outlives the day's block ---

def explain_driver(tmp_path, items, phase="know", **state):
    idea = replace(BY_KEY[KEY], explain=tuple(items))
    d = Driver(tmp_path, engine=GreedyEngine())
    d.ideas = {KEY: idea}
    row = mastery.start(None, KEY, DAY)
    row.update(phase=phase, ways_used=["A"], **state)
    d.store.save_idea_progress(states=[row])
    return d


def fail_explain(d, n=5):
    for _ in range(n):
        d.act("move", uci="e1f1")
        d.act("next")


def pass_explain(d, n=5):
    for _ in range(n):
        d.act("move", uci="d1d5")
        d.act("next")


def retest_state(d):
    row = mastery.start(None, KEY, DAY - timedelta(days=7))
    row.update(status="passed", phase="done", know_ok=1, explain_ok=1, spot_ok=1, ways_used=[],
               passed_on=(DAY - timedelta(days=7)).isoformat(), retest_due=DAY.isoformat(), retest_step=0)
    d.store.save_idea_progress(states=[row])


def test_a_failed_explain_after_a_passed_know_shows_its_reteach_screen_the_next_day(tmp_path):
    d = explain_driver(tmp_path, [explain_item(i) for i in range(5)])
    d.begin()
    d.do_know(5)
    d.act("continue")
    assert d.view["screen"] == "explain"
    fail_explain(d)
    d.act("continue")
    assert d.view["screen"] == "done"          # the lesson no longer fits in today's fifteen minutes
    d.next_day()
    v = d.begin()
    assert v["screen"] == "lesson" and v["cursor"]["pos"] == -2 and len(v["reteach"]) == 5
    assert all(r["prompt"] and r["right"] for r in v["reteach"])
    d.close()


def test_a_failed_retest_shows_what_was_missed_when_the_lesson_comes_the_next_day(tmp_path):
    d = explain_driver(tmp_path, [explain_item(i) for i in range(5)])
    retest_state(d)
    d.begin()
    assert d.view["mode"] == "retest"
    d.do_know(2)                                # 3 missed
    d.act("continue")
    pass_explain(d)
    d.act("continue")
    play_spot(d, 8)
    d.act("continue")
    assert d.view["screen"] == "done" and d.state()["status"] == "slipping"
    d.next_day()
    v = d.begin()
    assert v["screen"] == "lesson" and v["cursor"]["pos"] == -2 and len(v["reteach"]) == 3
    d.close()


def test_a_retest_that_fails_know_and_explain_re_teaches_both(tmp_path):
    d = explain_driver(tmp_path, [explain_item(i) for i in range(5)])
    retest_state(d)
    d.begin()
    d.do_know(3)                                # 2 missed
    d.act("continue")
    fail_explain(d)                             # 5 missed
    d.act("continue")
    play_spot(d, 8)
    d.act("continue")
    d.next_day()
    v = d.begin()
    assert v["screen"] == "lesson" and len(v["reteach"]) == 7
    d.close()


def test_the_reteach_screen_is_cleared_when_the_lesson_is_finished(tmp_path):
    d = explain_driver(tmp_path, [explain_item(i) for i in range(5)], phase="know")
    d.begin()
    d.do_know(0)
    d.act("continue")
    assert d.view["reteach"] and d.work().reteach(KEY)
    d.read_lesson()
    assert d.work().reteach(KEY) == []
    d.close()


def test_a_lesson_left_unfinished_still_shows_the_reteach_screen_on_the_next_day(tmp_path):
    d = explain_driver(tmp_path, [explain_item(i) for i in range(5)], phase="know")
    d.begin()
    d.do_know(0)
    d.act("continue")
    d.act("stop")
    d.next_day()
    v = d.begin()
    assert v["screen"] == "lesson" and v["cursor"]["pos"] == -2 and len(v["reteach"]) == 5
    d.close()


# --- A block left unfinished is not thrown away silently ---

def test_spot_puzzles_count_as_shown_the_moment_they_are_shown(tmp_path):
    d = spot_driver(tmp_path)
    ids = list(d.block["step"]["ids"])
    assert set(d.store.idea_seen(KEY, "spot")) == {ids[0]}
    for i in range(3):
        p = puzzle_of(d.view)
        d.act("move", uci=p.first)
        d.act("next")
    assert set(d.store.idea_seen(KEY, "spot")) == set(ids[:4])
    assert all(row["times"] == 1 for row in d.store.idea_seen(KEY, "spot").values())
    d.next_day()                                # closed without Stop: the next day starts a new set
    d.begin()
    assert not set(d.block["step"]["ids"]) & set(ids[:4])
    d.close()


def test_stopping_a_spot_set_counts_each_puzzle_as_shown_once(tmp_path):
    d = spot_driver(tmp_path)
    ids = list(d.block["step"]["ids"])
    d.act("move", uci=puzzle_of(d.view).first)
    d.act("next")
    d.act("stop")
    seen = d.store.idea_seen(KEY, "spot")
    assert set(seen) == set(ids) and all(row["times"] == 1 for row in seen.values())
    assert seen[ids[0]]["last_right"] is True
    d.close()


def know_driver(tmp_path, **kw):
    d = Driver(tmp_path, **kw)
    preset(d, phase="know", way="A", ways_used=["A"])
    d.begin()
    return d


def test_a_know_test_abandoned_overnight_is_a_failed_round(tmp_path):
    d = know_driver(tmp_path)
    d.answer_know(False)
    d.answer_know(False)
    d.next_day()
    v = d.begin()
    [attempt] = d.store.idea_attempts(KEY, "know")
    assert (attempt["score"], attempt["out_of"], attempt["passed"], attempt["kind"]) == (0, 5, False, "learn")
    assert attempt["day"] == DAY.isoformat() and len(attempt["items"]) == 2
    state = d.state()
    assert state["fails"] == {"know": 1} and state["way"] == "B" and state["phase"] == "lesson"
    assert v["screen"] == "lesson" and v["cursor"]["pos"] == -2 and len(v["reteach"]) == 2
    d.close()


def test_a_know_test_stopped_and_left_overnight_is_a_failed_round_too(tmp_path):
    d = know_driver(tmp_path)
    d.answer_know(True)
    d.act("stop")
    d.next_day()
    d.begin()
    assert [a["passed"] for a in d.store.idea_attempts(KEY, "know")] == [False]
    assert d.state()["fails"] == {"know": 1}
    d.close()


def test_a_test_that_was_only_looked_at_leaves_no_attempt(tmp_path):
    d = know_driver(tmp_path)
    d.next_day()
    d.begin()
    assert d.store.idea_attempts(KEY, "know") == [] and d.state()["fails"] == {}
    d.close()


def test_leaving_a_know_test_for_another_idea_counts_as_one_try_of_the_day(tmp_path):
    d = Driver(tmp_path, keys=(KEY, "forcing_moves"))
    preset(d, phase="know", way="A", ways_used=["A"])
    d.begin()
    d.answer_know(False)
    d.begin("forcing_moves")
    assert d.store.test_tries(KEY, "know", DAY) == 1 and d.state()["fails"] == {"know": 1}
    d.close()


def test_a_retest_test_abandoned_overnight_records_the_attempt_and_keeps_the_state(tmp_path):
    d = Driver(tmp_path)
    retest_state(d)
    d.begin()
    d.answer_know(False)
    d.next_day()
    d.begin()
    [attempt] = d.store.idea_attempts(KEY, "know")
    assert attempt["kind"] == "retest" and not attempt["passed"]
    assert d.state()["status"] == "passed"
    d.close()


# --- A small bank is said to repeat ---

def test_items_drawn_again_within_the_reuse_window_are_counted_and_told(tmp_path):
    d = Driver(tmp_path)
    preset(d, phase="know", way="A", ways_used=["A"])
    yesterday = (DAY - timedelta(days=3)).isoformat()
    ids = [i.id for i in IDEA.know]
    d.store.save_idea_progress(seen=[{"idea": KEY, "test": "know", "item": i, "day": yesterday,
                                      "shown": True, "right": True} for i in ids[2:]])
    v = d.begin()
    assert v["screen"] == "know" and v["repeats"] == 3
    assert "3 of these 5" in v["repeat_note"]
    d.do_know(5)
    assert d.view["result"]["repeats"] == 3 and "3 of these 5" in d.view["result"]["repeat_note"]
    [attempt] = d.store.idea_attempts(KEY, "know")
    assert sum(bool(i.get("repeat")) for i in attempt["items"]) == 3
    d.close()


def test_a_test_of_fresh_items_says_nothing_about_repeats(d):
    preset(d, phase="know", way="A", ways_used=["A"])
    v = d.begin()
    assert v["repeats"] == 0 and not v.get("repeat_note")


# --- A test left at the end, or with its answer already seen, is judged on what was answered ---

def test_a_know_test_with_all_five_answered_right_then_stopped_is_a_pass(tmp_path):
    d = know_driver(tmp_path)
    for _ in range(4):
        d.answer_know(True)
    item = d.know_item()
    d.act("answer", option=next(o["id"] for o in d.view["options"]
                                if o["text"] == next(x.text for x in item.options if x.right)))
    d.act("stop")                                  # the fifth answer was given, Next was not pressed
    d.next_day()
    d.begin()
    [attempt] = d.store.idea_attempts(KEY, "know")
    assert (attempt["score"], attempt["out_of"], attempt["passed"]) == (5, 5, True)
    state = d.state()
    assert state["know_ok"] == 1 and not any(state["fails"].values()) and state["phase"] == "explain"
    assert d.work().reteach(KEY) == []
    d.close()


def test_a_know_test_with_four_right_and_one_unanswered_is_a_pass_and_with_three_a_fail(tmp_path):
    d = know_driver(tmp_path / "four")
    for _ in range(4):
        d.answer_know(True)
    d.act("stop")                                  # the fifth item was never answered
    d.next_day()
    d.begin()
    [attempt] = d.store.idea_attempts(KEY, "know")
    assert (attempt["score"], attempt["passed"]) == (4, True) and d.state()["know_ok"] == 1
    d.close()

    d = know_driver(tmp_path / "three")
    for _ in range(3):
        d.answer_know(True)
    d.act("stop")
    d.next_day()
    d.begin()
    [attempt] = d.store.idea_attempts(KEY, "know")
    assert (attempt["score"], attempt["passed"]) == (3, False)
    assert d.state()["fails"] == {"know": 1} and d.state()["way"] == "B"
    d.close()


def test_an_explain_test_with_its_last_item_ended_then_stopped_is_judged_with_that_item(tmp_path):
    d = explain_driver(tmp_path, [explain_item(i) for i in range(5)], phase="explain", know_ok=1)
    d.begin()
    pass_explain(d, 4)
    d.act("move", uci="d1d5")                      # the fifth item is over, Next was not pressed
    d.act("stop")
    d.next_day()
    d.begin()
    [attempt] = d.store.idea_attempts(KEY, "explain")
    assert (attempt["score"], attempt["out_of"], attempt["passed"]) == (5, 5, True)
    assert d.state()["explain_ok"] == 1 and d.state()["phase"] == "spot" and not any(d.state()["fails"].values())
    d.close()


def test_a_failed_first_explain_item_whose_line_was_shown_cannot_be_thrown_away_overnight(tmp_path):
    d = explain_driver(tmp_path, [explain_item(i) for i in range(5)], phase="explain", know_ok=1)
    d.begin()
    d.act("move", uci="e1f1")                      # fails, and the stored line is shown
    assert d.view["reveal"]
    d.next_day()
    d.begin()
    [attempt] = d.store.idea_attempts(KEY, "explain")
    assert (attempt["score"], attempt["out_of"], attempt["passed"]) == (0, 5, False)
    assert len(attempt["items"]) == 1 and attempt["items"][0]["right"] is False
    state = d.state()
    assert state["fails"] == {"explain": 1} and state["way"] == "B" and state["phase"] == "lesson"
    assert len(d.view["reteach"]) == 1
    d.close()


def test_leaving_after_a_failed_first_explain_item_counts_as_a_try_the_same_day(tmp_path):
    d = Driver(tmp_path, keys=(KEY, "forcing_moves"), engine=GreedyEngine())
    d.ideas[KEY] = replace(BY_KEY[KEY], explain=tuple(explain_item(i) for i in range(5)))
    preset(d, phase="explain", know_ok=1, way="A", ways_used=["A"])
    d.begin()
    d.act("move", uci="e1f1")
    d.begin("forcing_moves")
    assert d.store.test_tries(KEY, "explain", DAY) == 1 and d.state()["fails"] == {"explain": 1}
    d.close()


def test_the_answer_of_an_ended_explain_item_is_kept_before_next_is_pressed(tmp_path):
    d = explain_driver(tmp_path, [explain_item(i) for i in range(5)], phase="explain", know_ok=1)
    d.begin()
    d.act("move", uci="d1d5")
    assert [a["right"] for a in d.block["step"]["answers"]] == [True]
    d.act("next")
    assert len(d.block["step"]["answers"]) == 1 and d.block["step"]["index"] == 1
    d.close()


# --- A retest left unfinished keeps the tests it already ran ---

def test_a_failed_know_of_a_retest_is_remembered_when_the_rest_is_run_the_next_day(tmp_path):
    d = explain_driver(tmp_path, [explain_item(i) for i in range(5)])
    retest_state(d)
    d.begin()
    d.do_know(2)                                   # failed
    d.act("continue")
    assert d.view["screen"] == "explain"
    d.next_day()
    v = d.begin()
    assert v["mode"] == "retest" and v["screen"] == "explain"      # Know is not run again
    assert d.state()["status"] == "passed"
    pass_explain(d)
    d.act("continue")
    play_spot(d, 8)
    d.act("continue")
    state = d.state()
    assert state["status"] == "slipping" and state["slip_reason"] == "test"
    assert (state["know_ok"], state["explain_ok"], state["spot_ok"]) == (0, 1, 1)
    assert state["way"] != "A" or state["phase"] == "lesson"
    d.next_day()
    assert d.begin()["screen"] == "lesson" and len(d.view["reteach"]) == 3
    d.close()


def test_a_retest_test_left_half_done_is_judged_and_remembered(tmp_path):
    d = explain_driver(tmp_path, [explain_item(i) for i in range(5)])
    retest_state(d)
    d.begin()
    d.answer_know(False)
    d.answer_know(False)                           # three items never answered: Know failed
    d.next_day()
    v = d.begin()
    assert v["mode"] == "retest" and v["screen"] == "explain" and d.state()["status"] == "passed"
    [attempt] = d.store.idea_attempts(KEY, "know")
    assert attempt["kind"] == "retest" and not attempt["passed"]
    d.close()


def test_the_results_kept_for_a_retest_are_dropped_when_its_due_date_has_changed(tmp_path):
    d = explain_driver(tmp_path, [explain_item(i) for i in range(5)])
    retest_state(d)
    d.begin()
    d.do_know(2)
    d.next_day()
    s = d.state()
    s["retest_due"] = d.day.isoformat()            # a different retest than the one that was started
    d.store.save_idea_progress(states=[s])
    v = d.begin()
    assert v["mode"] == "retest" and v["screen"] == "know"
    d.close()


# --- One source for the current idea ---

def test_the_card_the_map_and_begin_name_the_same_idea_once_one_was_picked_on_the_map(tmp_path):
    d = Driver(tmp_path, keys=("loose_pieces", "forcing_moves"))
    d.begin()                                              # idea 1 is started
    d.begin(focus="forcing_moves")                         # then idea 2 is picked on the map
    assert d.view["idea"]["key"] == "forcing_moves"
    d.next_day()
    card = iblock.home_card(d.work())
    current, _ = iblock.choose_idea(d.work())
    assert card["key"] == current == "forcing_moves"
    d.begin()                                              # the card's Start and the after-session button send no idea
    assert d.view["idea"]["key"] == card["key"]
    d.close()


def test_a_test_left_half_done_yesterday_is_closed_before_the_card_and_the_map_name_the_idea(tmp_path):
    d = Driver(tmp_path, keys=("loose_pieces", "king_safety"))
    state = mastery.start(None, "king_safety", DAY)
    state.update(status="slipping", phase="know", know_ok=0, explain_ok=1, spot_ok=1, ways_used=["A"],
                 slip_reason="test", passed_on=DAY.isoformat())
    d.store.save_idea_progress(states=[state])
    d.begin("king_safety")                                 # picked on the map
    for _ in range(4):
        d.answer_know(True, "king_safety")                 # four right, then stop: closing the test passes the idea
    d.act("stop")
    d.next_day()
    card, (current, _) = iblock.home_card(d.work()), iblock.current(d.work())
    assert d.state("king_safety")["status"] == "slipping"  # nothing was saved by only looking
    assert card["key"] == current == "loose_pieces"        # king safety passes when the test is closed
    d.begin()                                              # the card's Start button sends no idea
    assert d.view["idea"]["key"] == card["key"] and d.state("king_safety")["status"] == "passed"
    d.close()


def test_once_todays_block_is_done_the_card_names_the_idea_whose_summary_its_button_opens(tmp_path):
    d = Driver(tmp_path, keys=("loose_pieces", "forcing_moves"))
    d.begin()
    d.begin(focus="forcing_moves")                         # picked on the map
    block = d.store.load_idea_block()
    block.update(done=True, step={"kind": "done"})
    state = d.state("forcing_moves")                       # the block passed it: the next idea is loose pieces
    state.update(status="passed", phase="done", know_ok=1, explain_ok=1, spot_ok=1, passed_on=DAY.isoformat(),
                 retest_due=(DAY + timedelta(days=7)).isoformat())
    d.store.save_idea_progress(block=block, states=[state])
    assert iblock.choose_idea(d.work())[0] == "loose_pieces"
    card = iblock.home_card(d.work())
    assert card["done_today"] and card["key"] == block["idea"] == "forcing_moves"
    assert card["title"] in card["next"]
    d.begin()                                              # the button sends no idea: today's saved block
    assert d.view["idea"]["key"] == card["key"]
    d.close()


def test_the_picked_idea_is_not_forced_once_it_is_passed(tmp_path):
    d = Driver(tmp_path, keys=("loose_pieces", "forcing_moves"))
    d.begin()
    d.begin(focus="forcing_moves")
    state = d.state("forcing_moves")
    state.update(status="passed", phase="done", know_ok=1, explain_ok=1, spot_ok=1, passed_on=DAY.isoformat(),
                 retest_due=(DAY + timedelta(days=7)).isoformat())
    d.store.save_idea_progress(states=[state])
    d.next_day()
    assert iblock.home_card(d.work())["key"] == "loose_pieces"
    d.begin()
    assert d.view["idea"]["key"] == "loose_pieces"
    d.close()
