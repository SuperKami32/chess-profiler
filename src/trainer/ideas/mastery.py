"""The mastery state machine: transitions T1 to T12 of the idea-mastery design, the choice of the
current idea, and the drawing of test items. Pure functions on plain dicts; no engine, no database.

A state is the dict the store keeps in the idea_state table (dates as ISO text). Every function
returns a new dict and leaves its argument alone.
"""

import copy
import random
from datetime import date, timedelta

from src.trainer.ideas import (
    KNOW_ITEMS, KNOW_TYPES, PUZZLE_REUSE_DAYS, RETEST_DAYS, REST_AFTER_FAILS, REST_DAYS,
    REUSE_AFTER_DAYS, SPOT_CLOCK, SPOT_ITEMS, SPOT_PRACTICE_CLOCKS, WAYS, EXPLAIN_ITEMS,
    MAX_TEST_TRIES_PER_DAY, EXPLAIN_ONE_MOVERS, one_mover,
)

TESTS = ("know", "explain", "spot")
STATUSES = ("not_started", "learning", "passed", "slipping")
PHASES = ("lesson", "know", "explain", "spot", "done")
STATUS_TITLES = {"not_started": "Not started", "learning": "Learning", "passed": "Passed",
                 "slipping": "Slipping"}


def _day(value) -> date:
    return value if isinstance(value, date) else date.fromisoformat(value)


def _iso(day: date) -> str:
    return day.isoformat()


def blank(idea: str) -> dict:
    """The state of an idea that has not been started (it has no row in the store)."""
    return {
        "idea": idea, "status": "not_started", "phase": "lesson", "know_ok": 0, "explain_ok": 0,
        "spot_ok": 0, "way": "A", "ways_used": [], "fails": {}, "spot_clock": SPOT_CLOCK,
        "started_on": None, "passed_on": None, "retest_step": 0, "retest_due": None,
        "evidence_from": None, "slip_reason": None, "resting_until": None, "updated_on": None,
    }


def is_resting(state: dict, today: date) -> bool:
    return bool(state.get("resting_until")) and _day(state["resting_until"]) > today


def retest_is_due(state: dict, today: date) -> bool:
    return (state["status"] == "passed" and bool(state["retest_due"])
            and _day(state["retest_due"]) <= today)


def start(state: dict | None, idea: str, today: date) -> dict:
    """T1: the owner starts an idea. An idea already started is returned unchanged."""
    if state is not None and state["status"] != "not_started":
        return copy.deepcopy(state)
    s = blank(idea)
    s.update(status="learning", phase="lesson", way="A", started_on=_iso(today),
             spot_clock=SPOT_CLOCK, updated_on=_iso(today))
    return s


def next_way(state: dict) -> tuple[str, list[str]]:
    """The next way to teach: the first of A, B, C not yet used in this status, cycling.

    Returns the way and the ways_used to keep (emptied when all three were used).
    """
    used = list(state["ways_used"])
    for way in WAYS:
        if way not in used:
            return way, used
    return WAYS[0], []


def way_after(way: str) -> str:
    """The way that follows `way` in A, B, C, A order (for a slip, whose ways_used was cleared)."""
    return WAYS[(WAYS.index(way) + 1) % len(WAYS)] if way in WAYS else WAYS[0]


def first_open_test(state: dict) -> str | None:
    """The first of know, explain, spot whose _ok is 0 in this round; None when all three are ok."""
    for test in TESTS:
        if not state[f"{test}_ok"]:
            return test
    return None


def lesson_done(state: dict, way: str, today: date) -> dict:
    """T2: the last step of the lesson's last position was reached."""
    s = copy.deepcopy(state)
    if s["status"] not in ("learning", "slipping") or s["phase"] != "lesson":
        return s
    if way not in s["ways_used"]:
        s["ways_used"].append(way)
    s["way"] = way
    nxt = first_open_test(s)
    if nxt is None:
        return _pass(s, today)
    s["phase"] = nxt
    s["updated_on"] = _iso(today)
    return s


def _pass(s: dict, today: date) -> dict:
    """T8: all three tests are ok."""
    s.update(status="passed", phase="done", passed_on=_iso(today), retest_step=0,
             retest_due=_iso(today + timedelta(days=RETEST_DAYS[0])), evidence_from=_iso(today),
             slip_reason=None, ways_used=[], fails={}, updated_on=_iso(today), spot_clock=SPOT_CLOCK)
    return s


def _fail_round(s: dict, test: str, today: date) -> None:
    """Count a failed round of a test and rest the idea after REST_AFTER_FAILS in a row (T10)."""
    s["fails"][test] = s["fails"].get(test, 0) + 1
    if s["fails"][test] >= REST_AFTER_FAILS:
        s.update(resting_until=_iso(today + timedelta(days=REST_DAYS)), way="A", ways_used=[])
        s["fails"][test] = 0


def test_result(state: dict, test: str, passed: bool, today: date, clock: int | None = None) -> dict:
    """T3 to T7: a Know, Explain or Spot test of the current round was finished.

    For Spot, `clock` is the seconds per puzzle of the set. A set at the pass clock is the test; a
    set at a gentler clock is practice and only moves the clock (T7).
    """
    s = copy.deepcopy(state)
    if s["status"] not in ("learning", "slipping") or s["phase"] != test:
        return s
    s["updated_on"] = _iso(today)
    if test == "spot" and (clock or SPOT_CLOCK) > SPOT_CLOCK:
        if passed:
            gentler = (SPOT_CLOCK, *reversed(SPOT_PRACTICE_CLOCKS))  # 30, 45, 60
            i = gentler.index(clock) if clock in gentler else len(gentler) - 1
            s["spot_clock"] = gentler[max(0, i - 1)]
        return s
    if passed:
        s[f"{test}_ok"] = 1
        s["fails"][test] = 0
        nxt = first_open_test(s)
        if nxt is None:
            return _pass(s, today)
        s["phase"] = nxt
        return s
    s[f"{test}_ok"] = 0
    if test == "spot":
        s["spot_clock"] = SPOT_PRACTICE_CLOCKS[0]  # no lesson: practice on a gentler clock
    else:
        s["way"], s["ways_used"] = next_way(s)
        s["phase"] = "lesson"
    _fail_round(s, test, today)
    return s


def _next_retest(s: dict, today: date) -> date:
    """The date of the retest after the one done today (s["retest_step"] is already the new step).

    The ladder is counted from the pass (day 7, 21, 56), but never closer to today than the ladder's own gap
    (14 days after the first retest, 35 after the second): a retest done late, or on the day the next one falls
    due, does not make the next one due at once or right after it. A retest done on time keeps the ladder.
    """
    step = s["retest_step"]
    gap = timedelta(days=RETEST_DAYS[step] - RETEST_DAYS[step - 1])
    return max(_day(s["passed_on"]) + timedelta(days=RETEST_DAYS[step]), today + gap)


def retest_done(state: dict, results: dict[str, bool], today: date) -> dict:
    """T9 and T11: a retest (all three tests) was finished; `results` maps test to passed."""
    s = copy.deepcopy(state)
    if s["status"] != "passed":
        return s
    s["updated_on"] = _iso(today)
    if all(results.get(t) for t in TESTS):
        s["retest_step"] += 1
        if s["retest_step"] >= len(RETEST_DAYS):
            s["retest_due"] = None  # held for good; game evidence can still say slipping
        else:
            s["retest_due"] = _iso(_next_retest(s, today))
        return s
    s.update(status="slipping", slip_reason="test", fails={}, retest_due=None)
    for t in TESTS:
        s[f"{t}_ok"] = int(bool(results.get(t)))
    if not (results.get("know") and results.get("explain")):
        s["way"], s["ways_used"] = way_after(s["way"]), []
        s["phase"] = "lesson"
    else:  # only Spot failed
        s["phase"] = "spot"
    if not results.get("spot"):
        s["spot_clock"] = SPOT_PRACTICE_CLOCKS[0]
    return s


def games_slip(state: dict, today: date) -> dict:
    """T12: the real games say a passed idea is slipping. All three tests start again, at Know."""
    s = copy.deepcopy(state)
    if s["status"] != "passed":
        return s
    s.update(status="slipping", slip_reason="games", know_ok=0, explain_ok=0, spot_ok=0,
             phase="know", retest_due=_iso(today), updated_on=_iso(today), fails={}, ways_used=[],
             spot_clock=SPOT_CLOCK)
    return s


def tries_left(tries_today: int) -> int:
    return max(0, MAX_TEST_TRIES_PER_DAY - tries_today)


# --- The current idea ---

def current_idea(states: dict[str, dict], today: date, order: list[str], focus: str | None = None) -> str | None:
    """The idea the block works on, from the ideas that can be started (`order`).

    The owner's focus (picked on the map) comes first while it is not passed or resting; then a
    retest due (oldest due first), a slipping idea (oldest first), the learning idea with the lowest
    number, and the not-started idea with the lowest number. None when nothing is open.
    """
    def state_of(key: str) -> dict:
        return states.get(key) or blank(key)

    def free(key: str) -> bool:
        return not is_resting(state_of(key), today)

    if focus in order and free(focus) and state_of(focus)["status"] != "passed":
        return focus
    due = [k for k in order if retest_is_due(state_of(k), today)]
    if due:
        return min(due, key=lambda k: (state_of(k)["retest_due"], order.index(k)))
    slipping = [k for k in order if state_of(k)["status"] == "slipping" and free(k)]
    if slipping:
        return min(slipping, key=lambda k: (state_of(k)["updated_on"] or "", order.index(k)))
    for status in ("learning", "not_started"):
        for key in order:
            if state_of(key)["status"] == status and free(key):
                return key
    return None


# --- Drawing test items ---

def _eligible(row: dict | None, today: date, reuse_days: int, need_right: bool = False) -> bool:
    if row is None:
        return True
    if need_right and not row["last_right"]:
        return False
    return _day(row["last_day"]) <= today - timedelta(days=reuse_days)


def _ranked(ids: list[str], seen: dict, today: date, rng: random.Random, reuse_days: int,
            need_right: bool = False) -> list[str]:
    """Unseen ids first (random order), then the eligible seen ones, longest ago first."""
    unseen = [i for i in ids if i not in seen]
    rng.shuffle(unseen)
    again = sorted((i for i in ids if i in seen and _eligible(seen[i], today, reuse_days, need_right)),
                   key=lambda i: (seen[i]["last_day"], seen[i]["times"], i))
    return unseen + again


def repeats(ids: list[str], seen: dict, today: date, reuse_days: int = REUSE_AFTER_DAYS) -> list[str]:
    """The drawn ids that were shown less than `reuse_days` ago: the bank had too few fresh items."""
    return [i for i in ids if i in seen and not _eligible(seen[i], today, reuse_days)]


def _fallback(ids: list[str], seen: dict) -> list[str]:
    """Items shown longest ago: used only when too few items are eligible, so a test always has items."""
    return sorted((i for i in ids if i in seen), key=lambda i: (seen[i]["last_day"], seen[i]["times"], i))


def _take(ids: list[str], taken: list[str], n: int) -> list[str]:
    return [i for i in ids if i not in taken][: max(0, n - len(taken))]


def draw_know(bank, seen: dict, today: date, rng: random.Random, n: int = KNOW_ITEMS) -> list:
    """Five Know items: one of each type at least, unseen first, then those shown 21+ days ago."""
    by_id = {i.id: i for i in bank}
    ranked = _ranked(list(by_id), seen, today, rng, REUSE_AFTER_DAYS)
    chosen: list[str] = []
    for kind in KNOW_TYPES:
        first = next((i for i in ranked if by_id[i].type == kind and i not in chosen), None)
        if first:
            chosen.append(first)
    # The rest: never-shown items, each time from the type with the most of them left, so that a bank of
    # twenty lasts for a learn test and three retests with every type in each. Then the ones shown 21+ days ago.
    unseen = [i for i in ranked if i not in seen]
    while len(chosen) < n:
        left = [i for i in unseen if i not in chosen]
        if not left:
            break
        count = {k: sum(by_id[i].type == k for i in left) for k in KNOW_TYPES}
        chosen.append(max(left, key=lambda i: count[by_id[i].type]))  # max keeps the first of equals: random order
    chosen += _take(ranked, chosen, n)
    chosen += _take(_fallback(list(by_id), seen), chosen, n)
    rng.shuffle(chosen)
    return [by_id[i] for i in chosen]


def draw_explain(bank, seen: dict, today: date, rng: random.Random, n: int = EXPLAIN_ITEMS) -> list:
    """Five Explain items chosen as for Know, with two rules on top.

    At least two come from the player's own games when possible (never-shown ones first: a retest weeks
    later must not replay an own-game item the owner has already seen solved), and at most EXPLAIN_ONE_MOVERS of them
    are one-move items (the owner proves them with the first move, close to a Spot puzzle without a
    clock), so a test makes the owner play a line. The cap gives way only when the bank has no others.
    """
    by_id = {i.id: i for i in bank}
    ranked = _ranked(list(by_id), seen, today, rng, REUSE_AFTER_DAYS)
    one = {i for i in by_id if one_mover(by_id[i])}
    chosen: list[str] = []

    def take(pool: list[str], limit: int, capped: bool = True) -> None:
        for i in pool:
            if len(chosen) >= limit:
                break
            if i in chosen or (capped and i in one and sum(c in one for c in chosen) >= EXPLAIN_ONE_MOVERS):
                continue
            chosen.append(i)

    take([i for i in ranked if by_id[i].source.startswith("own:") and i not in seen], 2)
    take(ranked, n)
    take(_fallback(list(by_id), seen), n)
    take(ranked + _fallback(list(by_id), seen), n, capped=False)  # too few other items: a one-move item is better than a short test
    rng.shuffle(chosen)
    return [by_id[i] for i in chosen]


def draw_spot(puzzles, seen: dict, today: date, rng: random.Random, n: int = SPOT_ITEMS) -> list:
    """The ten lowest-rated puzzles never shown, shuffled; then old right ones (60+ days), then any."""
    by_id = {p.id: p for p in puzzles}
    unseen = sorted((p for p in puzzles if p.id not in seen), key=lambda p: (p.rating, p.id))
    chosen = [p.id for p in unseen[:n]]
    if len(chosen) < n:
        again = sorted((p.id for p in puzzles if p.id in seen
                        and _eligible(seen[p.id], today, PUZZLE_REUSE_DAYS, need_right=True)),
                       key=lambda i: (seen[i]["last_day"], i))
        chosen += _take(again, chosen, n)
    if len(chosen) < n:
        chosen += _take(_fallback(list(by_id), seen), chosen, n)
    rng.shuffle(chosen)
    return [by_id[i] for i in chosen]
