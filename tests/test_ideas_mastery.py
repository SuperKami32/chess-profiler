"""The mastery state machine (T1 to T12), the current idea and the drawing of test items. No engine."""

import random
from datetime import date, timedelta
from types import SimpleNamespace

import pytest

from src.trainer.ideas import mastery as m

D = date(2026, 12, 20)
KEY = "loose_pieces"


def started(**changes) -> dict:
    state = m.start(None, KEY, D)
    state.update(changes)
    return state


def passed_state(day=D, **changes) -> dict:
    s = started()
    for test in m.TESTS:
        s = m.lesson_done(s, "A", day) if s["phase"] == "lesson" else s
        s = m.test_result(s, test, True, day, clock=30 if test == "spot" else None)
    assert s["status"] == "passed"
    s.update(changes)
    return s


# --- T1 and T2 ---

def test_t1_starting_an_idea():
    s = m.start(None, KEY, D)
    assert (s["status"], s["phase"], s["way"], s["started_on"], s["spot_clock"]) == (
        "learning", "lesson", "A", "2026-12-20", 30)
    assert (s["know_ok"], s["explain_ok"], s["spot_ok"]) == (0, 0, 0)
    assert m.start(s, KEY, D + timedelta(days=3)) == s  # starting again changes nothing


def test_t2_the_lesson_leads_to_the_first_test_not_ok():
    s = m.lesson_done(started(), "A", D)
    assert (s["phase"], s["ways_used"], s["way"]) == ("know", ["A"], "A")
    s = m.lesson_done(started(know_ok=1), "B", D)
    assert s["phase"] == "explain" and s["ways_used"] == ["B"]
    s = m.lesson_done(started(know_ok=1, explain_ok=1), "A", D)
    assert s["phase"] == "spot"


def test_functions_leave_their_argument_alone():
    s = started()
    before = dict(s, ways_used=list(s["ways_used"]), fails=dict(s["fails"]))
    m.lesson_done(s, "A", D)
    m.test_result(m.lesson_done(s, "A", D), "know", False, D)
    assert s == before


# --- T3 to T5: Know and Explain ---

def test_t3_know_passed_moves_to_explain():
    s = m.test_result(m.lesson_done(started(), "A", D), "know", True, D)
    assert (s["know_ok"], s["phase"], s["fails"]["know"]) == (1, "explain", 0)


def test_t8_all_three_passed_makes_the_idea_passed():
    s = passed_state()
    assert (s["status"], s["phase"], s["passed_on"], s["retest_step"]) == ("passed", "done", "2026-12-20", 0)
    assert s["retest_due"] == "2026-12-27" and s["evidence_from"] == "2026-12-20"
    assert s["ways_used"] == [] and s["fails"] == {} and s["slip_reason"] is None


def test_t4_a_failed_know_brings_the_next_lesson_way():
    s = m.lesson_done(started(), "A", D)
    s = m.test_result(s, "know", False, D)
    assert (s["phase"], s["way"], s["know_ok"], s["fails"]["know"]) == ("lesson", "B", 0, 1)
    s = m.test_result(m.lesson_done(s, "B", D), "know", False, D)
    assert (s["way"], s["fails"]["know"]) == ("C", 2)


def test_t10_three_failed_rounds_in_a_row_rest_the_idea():
    s = started()
    for way, expected in (("A", "B"), ("B", "C")):
        s = m.test_result(m.lesson_done(s, way, D), "know", False, D)
        assert s["way"] == expected and not m.is_resting(s, D)
    s = m.test_result(m.lesson_done(s, "C", D), "know", False, D)
    assert s["resting_until"] == "2026-12-27" and m.is_resting(s, D)
    assert s["way"] == "A" and s["fails"]["know"] == 0 and s["ways_used"] == []
    assert not m.is_resting(s, D + timedelta(days=7))


def test_all_ways_used_starts_the_cycle_again_at_a():
    assert m.next_way({"ways_used": ["A", "B", "C"]}) == ("A", [])
    assert m.next_way({"ways_used": ["A"]}) == ("B", ["A"])
    assert m.next_way({"ways_used": ["B"]}) == ("A", ["B"])


def test_t5_explain_follows_the_same_rules():
    s = started(know_ok=1, phase="explain", way="B", ways_used=["B"])
    failed = m.test_result(s, "explain", False, D)
    assert (failed["phase"], failed["way"], failed["fails"]["explain"]) == ("lesson", "A", 1)
    ok = m.test_result(s, "explain", True, D)
    assert ok["explain_ok"] == 1 and ok["phase"] == "spot"


def test_a_test_result_for_the_wrong_phase_changes_nothing():
    s = started()  # phase lesson
    assert m.test_result(s, "know", True, D) == s


def test_repeats_names_the_drawn_items_shown_within_the_reuse_window():
    seen = {"a": {"last_day": (D - timedelta(days=3)).isoformat(), "times": 1, "last_right": True},
            "b": {"last_day": (D - timedelta(days=30)).isoformat(), "times": 1, "last_right": True}}
    assert m.repeats(["a", "b", "c"], seen, D) == ["a"]


def test_after_a_reteach_only_the_failed_test_is_redone():
    s = started(know_ok=1, explain_ok=0, phase="explain")
    s = m.test_result(s, "explain", False, D)
    assert s["phase"] == "lesson" and s["know_ok"] == 1
    s = m.lesson_done(s, s["way"], D)
    assert s["phase"] == "explain"


# --- T6 and T7: Spot ---

def spot_state(**changes):
    return started(know_ok=1, explain_ok=1, phase="spot", **changes)


def test_t6_spot_passed_at_the_pass_clock():
    s = m.test_result(spot_state(), "spot", True, D, clock=30)
    assert s["status"] == "passed" and s["spot_ok"] == 1


def test_t7_a_failed_set_brings_a_gentler_clock_and_no_lesson():
    s = m.test_result(spot_state(), "spot", False, D, clock=30)
    assert (s["phase"], s["spot_clock"], s["fails"]["spot"], s["spot_ok"]) == ("spot", 60, 1, 0)
    assert s["way"] == "A" and s["ways_used"] == []


def test_t7_practice_sets_step_the_clock_down_and_never_pass_the_test():
    s = spot_state(spot_clock=60)
    s = m.test_result(s, "spot", False, D, clock=60)
    assert s["spot_clock"] == 60 and s["fails"] == {} and s["status"] == "learning"
    s = m.test_result(s, "spot", True, D, clock=60)
    assert (s["spot_clock"], s["status"]) == (45, "learning")
    s = m.test_result(s, "spot", True, D, clock=45)
    assert s["spot_clock"] == 30 and s["status"] == "learning" and s["spot_ok"] == 0
    s = m.test_result(s, "spot", True, D, clock=30)
    assert s["status"] == "passed"


def test_three_failed_spot_sets_at_the_pass_clock_rest_the_idea():
    s = spot_state()
    for _ in range(3):
        s = m.test_result(s, "spot", False, D, clock=30)
    assert m.is_resting(s, D) and s["fails"]["spot"] == 0


# --- T9, T11: retests ---

def test_t9_retest_dates_are_7_21_and_56_days_after_the_pass():
    s = passed_state()
    assert s["retest_due"] == "2026-12-27"
    day = D + timedelta(days=7)
    s = m.retest_done(s, dict(know=True, explain=True, spot=True), day)
    assert (s["retest_step"], s["retest_due"], s["status"]) == (1, "2027-01-10", "passed")
    s = m.retest_done(s, dict(know=True, explain=True, spot=True), D + timedelta(days=21))
    assert (s["retest_step"], s["retest_due"]) == (2, "2027-02-14")
    s = m.retest_done(s, dict(know=True, explain=True, spot=True), D + timedelta(days=56))
    assert (s["retest_step"], s["retest_due"], s["status"]) == (3, None, "passed")
    assert not m.retest_is_due(s, D + timedelta(days=400))


def test_a_late_retest_gives_the_next_one_a_ladder_gap_after_today():
    s = passed_state()
    late = D + timedelta(days=30)  # the 21-day date has already gone
    s = m.retest_done(s, dict(know=True, explain=True, spot=True), late)
    assert s["retest_due"] == (late + timedelta(days=14)).isoformat()  # the 7 to 21 day gap
    later = late + timedelta(days=60)  # the 56-day date has gone too
    s = m.retest_done(s, dict(know=True, explain=True, spot=True), later)
    assert s["retest_due"] == (later + timedelta(days=35)).isoformat()  # the 21 to 56 day gap


def test_a_retest_done_on_the_day_the_next_one_falls_due_is_never_due_that_same_day():
    s = passed_state()
    for day in (D + timedelta(days=21), D + timedelta(days=22)):  # the first retest, done late
        out = m.retest_done(s, dict(know=True, explain=True, spot=True), day)
        assert _day(out["retest_due"]) > day and not m.retest_is_due(out, day)
        assert _day(out["retest_due"]) >= day + timedelta(days=14)
    s = m.retest_done(s, dict(know=True, explain=True, spot=True), D + timedelta(days=7))  # on time: the ladder
    on_the_day = m.retest_done(s, dict(know=True, explain=True, spot=True), D + timedelta(days=21))
    assert on_the_day["retest_due"] == (D + timedelta(days=56)).isoformat()


def test_a_retest_done_on_time_after_a_late_one_still_keeps_the_ladders_gap_from_that_day():
    ok = dict(know=True, explain=True, spot=True)
    s = m.retest_done(passed_state(), ok, D + timedelta(days=22))            # the first retest, a fortnight late
    assert s["retest_due"] == (D + timedelta(days=36)).isoformat()
    s = m.retest_done(s, ok, D + timedelta(days=36))                         # the second, on time
    assert s["retest_due"] == (D + timedelta(days=36 + 35)).isoformat()      # not day 56, only 20 days later
    s = passed_state()
    for day in (7, 21):                                                      # both on time: the plain ladder
        s = m.retest_done(s, ok, D + timedelta(days=day))
    assert s["retest_step"] == 2 and s["retest_due"] == (D + timedelta(days=56)).isoformat()


def _day(text):
    return date.fromisoformat(text)


def test_an_overdue_retest_does_not_change_the_status():
    s = passed_state()
    assert m.retest_is_due(s, D + timedelta(days=40)) and s["status"] == "passed"
    assert not m.retest_is_due(s, D + timedelta(days=6))


def test_t11_a_retest_failing_know_or_explain_brings_the_next_lesson():
    s = passed_state()
    out = m.retest_done(s, dict(know=False, explain=True, spot=True), D + timedelta(days=7))
    assert (out["status"], out["slip_reason"], out["phase"], out["way"]) == ("slipping", "test", "lesson", "B")
    assert (out["know_ok"], out["explain_ok"], out["spot_ok"]) == (0, 1, 1)
    again = m.lesson_done(out, "B", D + timedelta(days=8))
    assert again["phase"] == "know"
    done = m.test_result(again, "know", True, D + timedelta(days=8))
    assert done["status"] == "passed" and done["retest_step"] == 0 and done["retest_due"] == "2027-01-04"


def test_t11_a_retest_failing_only_spot_brings_practice_at_60_seconds():
    out = m.retest_done(passed_state(), dict(know=True, explain=True, spot=False), D + timedelta(days=7))
    assert (out["status"], out["phase"], out["spot_clock"], out["spot_ok"]) == ("slipping", "spot", 60, 0)
    assert out["know_ok"] == 1 and out["explain_ok"] == 1


# --- T12 ---

def test_t12_a_games_slip_resets_all_three_tests_at_know():
    s = m.games_slip(passed_state(), D + timedelta(days=20))
    assert (s["status"], s["slip_reason"], s["phase"]) == ("slipping", "games", "know")
    assert (s["know_ok"], s["explain_ok"], s["spot_ok"]) == (0, 0, 0)
    assert s["retest_due"] == (D + timedelta(days=20)).isoformat()
    for test in m.TESTS:
        s = m.test_result(s, test, True, D + timedelta(days=21), clock=30)
    assert s["status"] == "passed" and s["retest_step"] == 0 and s["evidence_from"] == "2027-01-10"


def test_only_a_passed_idea_can_slip_by_the_games():
    s = started()
    assert m.games_slip(s, D) == s


# --- The current idea ---

ORDER = ["a", "b", "c", "d"]


def st(key, status="learning", **kw):
    s = m.blank(key)
    s.update(status=status, **kw)
    return s


def test_current_idea_order_retest_then_slipping_then_learning_then_new():
    states = {
        "a": st("a", "learning"),
        "b": st("b", "passed", retest_due="2026-12-19"),
        "c": st("c", "slipping", updated_on="2026-12-01"),
    }
    assert m.current_idea(states, D, ORDER) == "b"
    states["b"]["retest_due"] = "2026-12-30"  # not due yet
    assert m.current_idea(states, D, ORDER) == "c"
    states["c"]["status"] = "passed"
    states["c"]["retest_due"] = None
    assert m.current_idea(states, D, ORDER) == "a"
    states["a"]["status"] = "passed"
    states["a"]["retest_due"] = None
    assert m.current_idea(states, D, ORDER) == "d"  # the first one not started
    states["d"] = st("d", "passed", retest_due=None)
    assert m.current_idea(states, D, ORDER) is None


def test_the_oldest_due_retest_and_the_oldest_slip_come_first():
    states = {"a": st("a", "passed", retest_due="2026-12-19"), "b": st("b", "passed", retest_due="2026-12-10")}
    assert m.current_idea(states, D, ORDER) == "b"
    states = {"a": st("a", "slipping", updated_on="2026-12-15"), "b": st("b", "slipping", updated_on="2026-12-02")}
    assert m.current_idea(states, D, ORDER) == "b"


def test_a_resting_idea_is_skipped_and_the_owners_pick_comes_first():
    states = {"a": st("a", "learning", resting_until="2026-12-27"), "b": st("b", "learning")}
    assert m.current_idea(states, D, ORDER) == "b"
    assert m.current_idea(states, D, ORDER, focus="c") == "c"
    assert m.current_idea(states, D, ORDER, focus="a") == "b"  # resting: not picked
    assert m.current_idea(states, D + timedelta(days=7), ORDER) == "a"


def test_the_test_limit_per_day():
    assert m.tries_left(0) == 2 and m.tries_left(1) == 1 and m.tries_left(2) == 0 and m.tries_left(5) == 0


# --- Drawing ---

def know(i, kind, ):
    return SimpleNamespace(id=f"k{i:02d}", type=kind)


BANK = [know(i, ("rule", "applies", "why")[i % 3]) for i in range(24)]


def seen_row(day, right=True, times=1):
    return {"first_day": day, "last_day": day, "times": times, "last_right": right}


def test_know_draw_has_five_distinct_items_with_every_type():
    for seed in range(20):
        drawn = m.draw_know(BANK, {}, D, random.Random(seed))
        assert len(drawn) == 5 and len({i.id for i in drawn}) == 5
        assert {i.type for i in drawn} == {"rule", "applies", "why"}


def test_know_draw_takes_unseen_items_first():
    seen = {i.id: seen_row("2026-01-01") for i in BANK[:17]}  # long ago, but seen: seven stay unseen
    drawn = m.draw_know(BANK, seen, D, random.Random(1))
    assert len(drawn) == 5 and all(i.id not in seen for i in drawn)


def test_know_reuse_only_after_21_days_and_longest_ago_first():
    seen = {i.id: seen_row("2026-12-10") for i in BANK}  # all seen 10 days ago: not eligible
    for i, day in enumerate(("2026-11-01", "2026-11-15", "2026-11-20", "2026-11-25", "2026-11-29")):
        seen[f"k{i:02d}"] = seen_row(day)  # the last one is exactly 21 days ago: eligible
    seen["k05"] = seen_row("2026-12-01")  # 19 days ago: not eligible
    drawn = {i.id for i in m.draw_know(BANK, seen, D, random.Random(3))}
    assert drawn == {"k00", "k01", "k02", "k03", "k04"}


def test_know_draw_keeps_the_types_balanced_so_that_unseen_items_last_for_four_tests():
    bank = [know(i, ("rule", "applies", "why")[i % 3]) for i in range(20)]  # 7, 7 and 6 items of the types
    for seed in range(100):
        seen, drawn = {}, []
        for k in range(4):
            day = D + timedelta(days=(0, 7, 21, 56)[k])
            items = m.draw_know(bank, seen, day, random.Random(seed))
            assert {i.type for i in items} == {"rule", "applies", "why"} and all(i.id not in seen for i in items)
            drawn += [i.id for i in items]
            seen.update({i.id: seen_row(day.isoformat()) for i in items})
        assert len(set(drawn)) == 20


def test_a_draw_never_comes_up_short_when_too_few_are_eligible():
    seen = {i.id: seen_row("2026-12-19") for i in BANK}  # everything seen yesterday
    drawn = m.draw_know(BANK, seen, D, random.Random(1))
    assert len(drawn) == 5 and len({i.id for i in drawn}) == 5


def explain_item(i, own):
    return SimpleNamespace(id=f"e{i:02d}", source=("own:https://x/%d" % i) if own else f"lichess:{i}",
                           line=("a1a2", "b8b7", "a2a3", "b7b6"))


def test_explain_draw_takes_two_own_game_items_when_there_are_some():
    bank = [explain_item(i, own=i < 4) for i in range(20)]
    for seed in range(15):
        drawn = m.draw_explain(bank, {}, D, random.Random(seed))
        assert len(drawn) == 5 and sum(i.source.startswith("own:") for i in drawn) >= 2
    one_own = [explain_item(i, own=i == 0) for i in range(20)]
    assert len(m.draw_explain(one_own, {}, D, random.Random(1))) == 5


def test_explain_draw_does_not_replay_a_seen_own_game_item_while_unseen_ones_exist():
    bank = [explain_item(i, own=i < 6) for i in range(20)]
    seen = {f"e{i:02d}": seen_row("2026-11-01") for i in range(4)}  # four own-game items, seen long ago (reusable)
    for seed in range(30):
        drawn = {i.id for i in m.draw_explain(bank, seen, D, random.Random(seed))}
        assert not drawn & set(seen)


def puzzle(i, rating):
    return SimpleNamespace(id=f"p{i:03d}", rating=rating)


PUZZLES = [puzzle(i, 400 + 10 * i) for i in range(40)]


def test_spot_draw_is_the_ten_lowest_rated_unseen_puzzles_shuffled():
    seen = {"p000": seen_row("2026-12-19"), "p001": seen_row("2026-12-19")}
    drawn = m.draw_spot(PUZZLES, seen, D, random.Random(5))
    assert sorted(p.id for p in drawn) == [f"p{i:03d}" for i in range(2, 12)]
    shuffled = {tuple(p.id for p in m.draw_spot(PUZZLES, {}, D, random.Random(s))) for s in range(5)}
    assert len(shuffled) > 1


def test_spot_reuse_needs_a_right_answer_and_60_days():
    seen = {p.id: seen_row("2026-12-19") for p in PUZZLES[:35]}  # five unseen at the end
    for i in range(5):
        seen[f"p{i:03d}"] = seen_row("2026-09-01", right=True)  # old and right: eligible
    for i in range(5, 8):
        seen[f"p{i:03d}"] = seen_row("2026-09-01", right=False)  # old but wrong: not eligible
    drawn = {p.id for p in m.draw_spot(PUZZLES, seen, D, random.Random(2))}
    assert {f"p{i:03d}" for i in range(35, 40)} <= drawn  # the unseen come first
    assert {f"p{i:03d}" for i in range(5)} <= drawn
    assert not drawn & {f"p{i:03d}" for i in range(5, 8)}


def test_no_item_appears_twice_in_a_test():
    for seed in range(10):
        drawn = m.draw_spot(PUZZLES, {}, D, random.Random(seed))
        assert len({p.id for p in drawn}) == 10
