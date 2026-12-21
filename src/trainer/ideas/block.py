"""The daily idea block: planning, the steps (lesson, Know, Explain, Spot) and their views.

The server owns every rule and all state. A block is a JSON dict saved in the idea_block table; the
page draws the view it is given and sends actions back. Nothing here reaches the file by itself:
each call works on a Work object that collects the changed idea states, finished attempts and shown
items, and the caller saves them together with the block in one transaction.
"""

import copy
import dataclasses
import json
import random
from dataclasses import dataclass, field
from datetime import date, datetime

import chess
import chess.engine

from src.trainer import explain
from src.trainer.drills import material_balance
from src.trainer.ideas import (
    BY_KEY, EXPLAIN_ITEMS, EXPLAIN_PASS, GRACE, IDEA_MINUTES, IDEAS, KNOW_ITEMS,
    KNOW_PASS, MAX_TEST_TRIES_PER_DAY, SPOT_CLOCK, SPOT_ITEMS, SPOT_NOTES, SPOT_PASS, SPOT_PRACTICE_CLOCKS,
    TRY_MAX_PLIES, Idea, PuzzleFileError, evidence, load_puzzles, mastery, proof_reached, puzzle_problem, ready,
)
from src.trainer.judge import CONFIRM_DEPTH, evaluate, judge_free_move
from src.trainer.openings_cards import LABELS
from src.scoring import PASS_TOLERANCE

ENGINE_NEEDED = "The chess engine is needed for this step."
MINUTES = {"lesson": 6, "know": 3, "explain": 7, "spot": 5}
TEST_TITLES = {"know": "Know", "explain": "Explain", "spot": "Spot"}
TEST_SIZES = {"know": KNOW_ITEMS, "explain": EXPLAIN_ITEMS, "spot": SPOT_ITEMS}
PASS_MARKS = {"know": KNOW_PASS, "explain": EXPLAIN_PASS, "spot": SPOT_PASS}
HOLDS = "Holds: your move keeps nearly all of the winning chance (within 5 points of the best)."
OPTION_IDS = "abcd"
RETEACH_KEY = "idea_reteach:{}"  # meta key: the items to re-teach, kept until the lesson is finished
RETEST_KEY = "idea_retest:{}"  # meta key: the tests of an unfinished retest that were already run


class ActionError(ValueError):
    """The action is not allowed now. The block is left as it was."""


# --- Work: what one request reads and what it will write ---

@dataclass
class Work:
    store: object
    today: date
    rng: random.Random
    now: float
    facts: list = field(default_factory=list)
    ideas: dict = field(default_factory=dict)  # key -> Idea, only the ones that can be started
    states: dict = field(default_factory=dict)
    changed: dict = field(default_factory=dict)
    attempts: list = field(default_factory=list)
    seen_rows: list = field(default_factory=list)
    meta_changes: dict = field(default_factory=dict)
    _seen: dict = field(default_factory=dict)
    _tries: dict = field(default_factory=dict)

    @classmethod
    def open(cls, store, today: date, rng: random.Random, now: float, facts=(), ideas=None):
        ideas = {i.key: i for i in IDEAS if ready(i)} if ideas is None else dict(ideas)
        return cls(store, today, rng, now, list(facts), ideas, store.idea_states())

    def focus(self) -> str | None:
        """The idea picked on the map (meta idea_focus): the one source of the owner's own choice."""
        if "idea_focus" in self.meta_changes:
            return self.meta_changes["idea_focus"]
        return self.store.get_meta("idea_focus")

    def state(self, key: str) -> dict:
        return copy.deepcopy(self.states.get(key) or mastery.blank(key))

    def put(self, state: dict) -> None:
        self.states[state["idea"]] = state
        self.changed[state["idea"]] = state

    def seen(self, idea: str, test: str) -> dict:
        if (idea, test) not in self._seen:
            self._seen[(idea, test)] = self.store.idea_seen(idea, test)
        return self._seen[(idea, test)]

    def mark(self, idea: str, test: str, item: str, shown: bool = True, right: bool | None = None):
        day = self.today.isoformat()
        self.seen_rows.append({"idea": idea, "test": test, "item": item, "day": day,
                               "shown": shown, "right": right})
        row = self.seen(idea, test).setdefault(
            item, {"first_day": day, "last_day": day, "times": 0, "last_right": False})
        row["last_day"] = day
        row["times"] += 1 if shown else 0
        if right is not None:
            row["last_right"] = bool(right)

    def tries(self, idea: str, test: str) -> int:
        base = self._tries.get((idea, test))
        if base is None:
            base = self._tries[(idea, test)] = self.store.test_tries(idea, test, self.today)
        return base

    def _meta_map(self, key: str) -> dict:
        raw = self.meta_changes[key] if key in self.meta_changes else self.store.get_meta(key)
        try:
            data = json.loads(raw) if raw else {}
        except ValueError:
            data = {}
        return data if isinstance(data, dict) else {}

    def _reteach_map(self, idea: str) -> dict:
        return self._meta_map(RETEACH_KEY.format(idea))

    def retest_results(self, idea: str, due: str | None) -> dict[str, bool]:
        """The tests of an unfinished retest that were already run (only for the same retest date)."""
        data = self._meta_map(RETEST_KEY.format(idea))
        results = data.get("results")
        if due is None or data.get("due") != due or not isinstance(results, dict):
            return {}
        return {t: bool(v) for t, v in results.items() if t in mastery.TESTS and v is not None}

    def set_retest_results(self, idea: str, due: str | None, results: dict) -> None:
        results = {t: bool(v) for t, v in results.items() if v is not None}
        self.meta_changes[RETEST_KEY.format(idea)] = (
            json.dumps({"due": due, "results": results}) if results and due else None)

    def reteach(self, idea: str) -> list[dict]:
        """The items of failed tests that the next lesson opens with, kept until that lesson is finished."""
        data = self._reteach_map(idea)
        return [item for test in mastery.TESTS for item in data.get(test, [])]

    def set_reteach(self, idea: str, test: str, items: list[dict]) -> None:
        """The items missed in a failed test (replacing the earlier ones of that test)."""
        data = self._reteach_map(idea)
        data[test] = items
        data = {t: v for t, v in data.items() if v}
        self.meta_changes[RETEACH_KEY.format(idea)] = json.dumps(data) if data else None

    def clear_reteach(self, idea: str) -> None:
        if self._reteach_map(idea):
            self.meta_changes[RETEACH_KEY.format(idea)] = None

    def attempt(self, **row) -> None:
        row.setdefault("day", self.today.isoformat())
        self.attempts.append(row)
        if row["kind"] in ("learn", "retest") and row["day"] == self.today.isoformat():
            self._tries[(row["idea"], row["test"])] = self.tries(row["idea"], row["test"]) + 1

    def commit(self, block: dict | None) -> None:
        self.store.save_idea_progress(
            block=block, states=list(self.changed.values()), attempts=self.attempts,
            seen=self.seen_rows, meta=self.meta_changes)
        self.changed, self.attempts, self.seen_rows, self.meta_changes = {}, [], [], {}


# --- Small helpers ---

def _claims(claims) -> list[dict]:
    return [{"text": c.text, "label": c.label, "label_text": LABELS[c.label]} for c in claims]


def _repeat_fields(step: dict) -> dict:
    """How many items of a test were shown to the owner before, and the sentence that says so."""
    n, total = len(step.get("repeat_ids") or ()), len(step["ids"])
    note = (f"{n} of these {total} items were shown to you before: this idea has no fresh ones left, "
            "so a pass proves less." if n else "")
    return {"repeats": n, "repeat_note": note}


def _legal(board: chess.Board) -> tuple[dict, list]:
    legal: dict[str, list[str]] = {}
    promotions: list[str] = []
    for move in board.legal_moves:
        frm, to = chess.square_name(move.from_square), chess.square_name(move.to_square)
        legal.setdefault(frm, [])
        if to not in legal[frm]:
            legal[frm].append(to)
        if move.promotion and frm + to not in promotions:
            promotions.append(frm + to)
    return legal, promotions


def _colour(turn: bool) -> str:
    return "white" if turn == chess.WHITE else "black"


def _san_line(fen: str, ucis) -> list[str]:
    board = chess.Board(fen)
    out = []
    for uci in ucis:
        move = chess.Move.from_uci(uci)
        out.append(board.san(move))
        board.push(move)
    return out


def _fens_after(fen: str, ucis) -> list[str]:
    board = chess.Board(fen)
    out = [board.fen()]
    for uci in ucis:
        board.push_uci(uci)
        out.append(board.fen())
    return out


def _day_text(iso: str | None) -> str:
    return date.fromisoformat(iso).strftime("%b %-d") if iso else ""


def _blank_view() -> dict:
    return {"fen": None, "orientation": "white", "legal": {}, "promotions": [], "last_move": None,
            "marks": [], "message": "", "tone": "info", "actions": [], "prompt": "", "claims": []}


# --- The next step as text ---

def next_text(state: dict, idea: Idea, today: date) -> str:
    """What comes next for an idea, in words."""
    status = state["status"]
    if status == "not_started":
        return "Start with the lesson."
    if mastery.is_resting(state, today):
        return f"Resting until {_day_text(state['resting_until'])}: play some games and come back to it."
    if status == "passed":
        if mastery.retest_is_due(state, today):
            return "A retest is due: Know, Explain and Spot again with new items."
        if state["retest_due"]:
            return f"Next retest {_day_text(state['retest_due'])}."
        return "All retests passed. Your games still show whether it holds."
    phase = state["phase"]
    if phase == "lesson":
        lesson = next((le for le in idea.lessons if le.way == state["way"]), idea.lessons[0])
        return f"Next: a different lesson on {idea.title.lower()}: {lesson.title}." if state["ways_used"] else (
            f"Next: the lesson on {idea.title.lower()}: {lesson.title}.")
    if phase == "spot" and state["spot_clock"] > SPOT_CLOCK:
        return f"Next: Spot practice at {state['spot_clock']} seconds."
    return f"Next: the {TEST_TITLES[phase]} test."


def detail_line(state: dict, attempts: list[dict], today: date) -> str:
    """The one detail line of the map row."""
    status = state["status"]
    if status == "not_started":
        return "Not started."
    if mastery.is_resting(state, today):
        return f"Resting until {_day_text(state['resting_until'])}: play some games and come back to it."
    if status == "passed":
        text = f"Passed {_day_text(state['passed_on'])}"
        if mastery.retest_is_due(state, today):
            return text + "; retest due."
        return text + (f"; retest {_day_text(state['retest_due'])}." if state["retest_due"] else "; held.")
    if status == "slipping":
        if state["slip_reason"] == "games":
            return "Slipping: your recent games look no better than before."
        failed = [a for a in attempts if a["kind"] == "retest" and not a["passed"] and a["test"] in mastery.TESTS]
        if failed:
            a = failed[-1]
            return f"Slipping: {TEST_TITLES[a['test']]} {a['score']} of {a['out_of']} on {_day_text(a['day'])}."
        return "Slipping."
    done = [TEST_TITLES[t] + " passed" for t in mastery.TESTS if state[f"{t}_ok"]]
    phase = state["phase"]
    nxt = "lesson next" if phase == "lesson" else f"{TEST_TITLES[phase]} next"
    text = ", ".join([*done, nxt])
    return text[0].upper() + text[1:] + "."


# --- Planning ---

def choose_idea(work: Work, picked: str | None = None, explicit: bool = False) -> tuple[str | None, str]:
    """The idea for today's block and its mode: learn, retest or practice.

    This is the one place that names the current idea: the home card, the map and begin() all ask it.
    `picked` is an idea just picked on the map; without one, the stored focus (meta idea_focus, set when
    an idea was picked on the map before) is used, so the card and the Start button always agree.
    `explicit` is a pick on the map: a passed idea is then practised (or retested when due).
    """
    focus = picked if picked is not None else work.focus()
    explicit = explicit and picked is not None  # the stored focus never forces a passed idea
    order = [i.key for i in sorted(work.ideas.values(), key=lambda i: i.number)]
    if explicit and focus in work.ideas and work.state(focus)["status"] == "passed":
        return focus, ("retest" if mastery.retest_is_due(work.state(focus), work.today) else "practice")
    key = mastery.current_idea(work.states, work.today, order, focus)
    if key is not None:
        state = work.state(key)
        return key, ("retest" if mastery.retest_is_due(state, work.today) else "learn")
    if focus in work.ideas:  # a passed idea picked on the map: practice, nothing changes
        return focus, "practice"
    if not order:
        return None, "learn"
    worst = max(order, key=lambda k: (evidence.badness(k, work.facts, work.states.get(k)), -order.index(k)))
    return worst, "practice"


def after_close(work: Work) -> Work:
    """The work as begin() will have it when it starts a new block: a Know or Explain test that an earlier day's
    block left half done is closed first (_close_unfinished), which can pass or fail the idea. Anything that names
    the idea begin() will open (the card, the map) must look at this copy, not at the states as they were saved.
    The given work is left alone; the copy is only read."""
    saved = work.store.load_idea_block()
    if saved is None or saved["day"] == work.today.isoformat():
        return work
    clone = dataclasses.replace(
        work, states=copy.deepcopy(work.states), changed=copy.deepcopy(work.changed), attempts=[], seen_rows=[],
        meta_changes=dict(work.meta_changes), _seen=copy.deepcopy(work._seen), _tries=dict(work._tries))
    _close_unfinished(clone, saved)
    return clone


def current(work: Work) -> tuple[str | None, str]:
    """The idea (and its mode) that Start opens now: the one source for the card, the map and begin()."""
    return choose_idea(after_close(work))


def new_block(work: Work, key: str, mode: str, version: int = 1) -> dict:
    return {"version": version, "day": work.today.isoformat(), "idea": key, "mode": mode,
            "minutes": 0.0, "steps_run": 0, "done": False, "stopped": False, "step": None,
            "results": [], "retest": {}, "reteach": [], "note": None}


def _end(block: dict, note: str | None = None) -> None:
    block["done"] = True
    block["step"] = {"kind": "done"}
    if note:
        block["note"] = note


def plan(work: Work, block: dict, engine) -> None:
    """Set block["step"] to the next step, or end the block. Called after every finished step."""
    key, mode = block["idea"], block["mode"]
    idea, state = work.ideas[key], work.state(key)
    block["step"] = None
    if mode == "practice":
        if block["results"]:
            return _end(block)
        return _start_spot(work, block, idea, SPOT_CLOCK, "practice")
    if mode == "retest":
        todo = [t for t in mastery.TESTS if block["retest"].get(t) is None]
        if not todo:
            return _end(block)
        return _start_test(work, block, idea, state, todo[0], "retest", engine)
    if state["status"] == "passed":
        return _end(block)
    if mastery.is_resting(state, work.today):
        return _end(block)
    phase = state["phase"]
    if block["steps_run"] and block["minutes"] + MINUTES[phase] > IDEA_MINUTES:
        return _end(block)
    if phase == "lesson":
        return _start_lesson(work, block, idea, state)
    return _start_test(work, block, idea, state, phase, "learn", engine)


def _start_test(work, block, idea, state, test, kind, engine) -> None:
    practice = test == "spot" and kind == "learn" and state["spot_clock"] > SPOT_CLOCK
    if practice:
        kind = "practice"
    if not practice and work.tries(idea.key, test) >= MAX_TEST_TRIES_PER_DAY:
        return _end(block, f"The {TEST_TITLES[test]} test has been tried twice today. "
                           "Come back tomorrow, so that the answers are not worked out by trial.")
    if test == "explain" and engine is None:
        return _end(block, ENGINE_NEEDED)
    if test == "know":
        return _start_know(work, block, idea, kind)
    if test == "explain":
        return _start_explain(work, block, idea, kind)
    clock = state["spot_clock"] if kind == "learn" or practice else SPOT_CLOCK
    return _start_spot(work, block, idea, clock if kind != "retest" else SPOT_CLOCK, kind)


def plan_preview(work: Work, block: dict) -> list[str]:
    """The kinds of step still to come, as the planner sees them now."""
    if block["done"]:
        return []
    state, mode = work.state(block["idea"]), block["mode"]
    if mode == "retest":
        return [TEST_TITLES[t] for t in mastery.TESTS if block["retest"].get(t) is None]
    if mode == "practice":
        return ["Spot"] if not block["results"] else []
    out, used = [], block["minutes"]
    phases = ["lesson", *mastery.TESTS] if state["phase"] == "lesson" else list(
        mastery.TESTS[mastery.TESTS.index(state["phase"]):]) if state["phase"] in mastery.TESTS else []
    for p in phases:
        if out and used + MINUTES[p] > IDEA_MINUTES:
            break
        out.append(p.capitalize() if p == "lesson" else TEST_TITLES[p])
        used += MINUTES[p]
    return out


# --- Begin and resume ---

def begin(work: Work, engine, focus: str | None = None) -> dict:
    """Today's block: the saved one, or a new one for the current idea."""
    saved = work.store.load_idea_block()
    same_day = saved is not None and saved["day"] == work.today.isoformat()
    if same_day and (focus is None or focus == saved["idea"]):
        if saved["stopped"]:
            saved["stopped"] = False
            saved["version"] += 1
            if saved["step"] is None and not saved["done"]:
                plan(work, saved, engine)
        return saved
    if saved is not None:
        _close_unfinished(work, saved)
    key, mode = choose_idea(work, focus, explicit=True)
    version = (saved["version"] + 1) if saved else 1
    if key is None:
        block = {"version": version, "day": work.today.isoformat(), "idea": None, "mode": "learn",
                 "minutes": 0.0, "steps_run": 0, "done": True, "stopped": False,
                 "step": {"kind": "done"}, "results": [], "retest": {}, "reteach": [],
                 "note": "No idea is ready yet."}
        return block
    state = work.state(key)
    if mode == "learn" and state["status"] == "not_started":
        work.put(mastery.start(None, key, work.today))  # T1
    block = new_block(work, key, mode, version)
    if mode == "retest":  # the tests of an unfinished retest are not run again
        block["retest"] = work.retest_results(key, state["retest_due"])
    if mode == "learn" and focus == key:
        work.meta_changes["idea_focus"] = key  # saved with the block, as everything else
    plan(work, block, engine)
    return block


def _close_unfinished(work: Work, saved: dict) -> None:
    """A Know or Explain test left half done when its block is replaced (the next day, or another idea
    picked on the map) cannot be thrown away: its answers were shown. It is recorded as an attempt of the
    day it was begun and judged like a finished test: the items not answered count as wrong, so five
    answered right and then Stop is a pass, four right and one unanswered is a pass, three right is a fail.
    A learn block then applies T3 (a pass) or T4 (a fail and a re-teach) to it; a retest block keeps it as
    the result of that test."""
    step, idea = saved.get("step"), work.ideas.get(saved["idea"] or "")
    if saved["done"] or idea is None or not step or step["kind"] not in ("know", "explain"):
        return
    answers = step["answers"]
    if not answers:
        return
    test, kind = step["kind"], step["test_kind"]
    state = work.state(idea.key)
    score = sum(bool(a["right"]) for a in answers)
    passed = score >= PASS_MARKS[test]
    repeat_ids = step.get("repeat_ids") or []
    work.attempt(idea=idea.key, test=test, kind=kind, score=score, out_of=len(step["ids"]), passed=passed,
                 clock=None, way=state["way"], day=saved["day"],
                 items=[dict(a, repeat=True) if a["id"] in repeat_ids else a for a in answers])
    if saved["mode"] == "learn":
        work.put(mastery.test_result(state, test, passed, work.today))
        work.set_reteach(idea.key, test, [] if passed else _reteach(idea, step, answers, None))
    elif saved["mode"] == "retest":
        results = dict(saved["retest"], **{test: passed})
        _save_retest(work, idea, state, results)
        if not passed:
            work.set_reteach(idea.key, test, _reteach(idea, step, answers, None))


def _save_retest(work: Work, idea: Idea, state: dict, results: dict) -> None:
    """Keep the tests of a retest that were run, or finish the retest (T9, T11) when all three were."""
    if all(results.get(t) is not None for t in mastery.TESTS):
        work.put(mastery.retest_done(state, results, work.today))
        work.set_retest_results(idea.key, None, {})
    else:
        work.set_retest_results(idea.key, state["retest_due"], results)


# --- Lessons ---

def _lesson_of(idea: Idea, way: str):
    return next(le for le in idea.lessons if le.way == way)


def _start_lesson(work, block, idea, state) -> None:
    way = state["way"]
    reteach = work.reteach(idea.key) or block.get("reteach") or []
    block["reteach"] = []
    block["step"] = {"kind": "lesson", "way": way, "pos": -2 if reteach else -1, "ply": 0,
                     "finished": False, "try": None, "tries": 0, "reteach": reteach}


def _lesson_nav(lesson, step: dict, direction: int) -> tuple[int, int] | None:
    """The cursor after Next (+1) or Back (-1); None past either end."""
    pos, ply = step["pos"], step["ply"]
    if direction > 0:
        if pos == -2:
            return -1, 0
        if pos == -1:
            return 0, 0
        if ply < len(lesson.positions[pos].steps):
            return pos, ply + 1
        return (pos + 1, 0) if pos + 1 < len(lesson.positions) else None
    if pos == -2:
        return None
    if pos == -1:
        return (-2, 0) if step.get("reteach") else None
    if ply > 0:
        return pos, ply - 1
    if pos > 0:
        return pos - 1, len(lesson.positions[pos - 1].steps)
    return -1, 0


def lesson_view(idea: Idea, way: str, pos: int, ply: int, reteach=()) -> dict:
    """The page of a lesson at a cursor: no state is read or changed."""
    lesson = _lesson_of(idea, way)
    v = _blank_view()
    v.update(screen="lesson", title=f"{idea.title}: {lesson.title}", way=way, cursor={"pos": pos, "ply": ply},
             angle=lesson.angle, position=None, role=None, try_available=False,
             reteach=list(reteach))
    if pos == -2:
        v.update(prompt="Before the new lesson: what you missed", claims=[])
    elif pos == -1:
        v.update(prompt=lesson.title, claims=_claims((idea.rule, *lesson.intro)))
    else:
        position = lesson.positions[pos]
        board = chess.Board(position.fen)
        last = None
        for step in position.steps[:ply]:
            last = step
            board.push_uci(step.uci)
        v.update(fen=board.fen(), orientation=_colour(chess.Board(position.fen).turn),
                 position=f"Position {pos + 1} of {len(lesson.positions)}",
                 prompt=position.question if ply == 0 else "",
                 last_move=last.uci if last else None,
                 marks=list(last.marks) if last else [],
                 claims=_claims([last.text]) if last else [], role=last.role if last else None,
                 try_available=ply in position.try_from and ply < len(position.steps),
                 position_source=position.source if position.source.startswith("own:") else None,
                 steps_total=len(position.steps), step_no=ply)
    return v


def read_lesson_view(idea: Idea, way: str, pos: int, ply: int) -> dict:
    """The read-only lesson page for any cursor, with the cursors of Next and Back."""
    lesson = _lesson_of(idea, way)
    if not -1 <= pos < len(lesson.positions) or (pos >= 0 and not 0 <= ply <= len(lesson.positions[pos].steps)):
        raise ActionError("There is no such place in the lesson.")
    v = lesson_view(idea, way, pos, ply)
    step = {"pos": pos, "ply": ply, "reteach": []}
    nxt, back = _lesson_nav(lesson, step, +1), _lesson_nav(lesson, step, -1)
    v["next"] = {"pos": nxt[0], "ply": nxt[1]} if nxt else None
    v["back"] = {"pos": back[0], "ply": back[1]} if back else None
    v["actions"] = [a for a, c in (("back", back), ("next", nxt)) if c] + (
        ["try"] if v["try_available"] else [])
    v["lessons"] = [{"way": le.way, "title": le.title} for le in idea.lessons]
    if v["try_available"]:
        legal, promotions = _legal(chess.Board(v["fen"]))
        v["try"] = {"legal": legal, "promotions": promotions}
    return v


def try_move(engine, fen: str, moves: list[str], uci: str) -> dict:
    """Judge the player's move in a lesson position and let the engine answer. Changes nothing."""
    if engine is None:
        raise ActionError(ENGINE_NEEDED)
    try:
        board = chess.Board(fen)
        for m in moves:
            board.push_uci(m)
    except (ValueError, AssertionError):
        raise ActionError("That line does not fit the position.") from None
    if len(moves) >= TRY_MAX_PLIES:
        raise ActionError("That is as far as this goes. Go back to the lesson.")
    try:
        move = chess.Move.from_uci(uci)
    except ValueError:
        raise ActionError("That is not a move.") from None
    if move not in board.legal_moves:
        raise ActionError("That move is not legal here.")
    here = board.fen()
    verdict = judge_free_move(engine, here, uci)
    san = board.san(move)
    if verdict.checkmate:
        message, tone = f"Holds: {san} is checkmate.", "good"
    elif verdict.passed:
        message, tone = HOLDS, "good"
    else:
        lost = max(0, round((verdict.win_before - verdict.win_after) * 100))
        message, tone = f"Breaks: this gives away {lost} points of winning chance.", "warn"
        sentence = explain.explain_fen_move(here, uci, engine, "You played {san}.")
        if sentence:
            message += " " + sentence
    new_moves = [*moves, uci]
    board.push(move)
    if not board.is_game_over() and len(new_moves) < TRY_MAX_PLIES:
        reply = evaluate(engine, board, board.turn).pv
        if reply:
            new_moves.append(reply[0].uci())
            board.push(reply[0])
    over = board.is_game_over() or len(new_moves) >= TRY_MAX_PLIES
    legal, promotions = ({}, []) if over else _legal(board)
    if over and not verdict.checkmate:
        message += " That is as far as this goes."
    return {"fen": board.fen(), "moves": new_moves, "last_move": new_moves[-1], "message": message,
            "tone": tone, "holds": verdict.passed, "over": over, "legal": legal,
            "promotions": promotions, "orientation": _colour(chess.Board(fen).turn)}


def _lesson_step_view(idea: Idea, step: dict) -> dict:
    v = lesson_view(idea, step["way"], step["pos"], step["ply"], step.get("reteach") or ())
    lesson = _lesson_of(idea, step["way"])
    nxt, back = _lesson_nav(lesson, step, +1), _lesson_nav(lesson, step, -1)
    actions = []
    if step["try"]:
        actions = ["try_back"]
        t = step["try"]
        v.update(fen=t["fen"], last_move=t["last_move"], message=t["message"], tone=t["tone"],
                 marks=[], prompt="Try your own move: play any move and see whether it holds.",
                 claims=[], legal=t["legal"], promotions=t["promotions"], try_active=True)
    else:
        if back:
            actions.append("back")
        if nxt:
            actions.append("next")
        elif step["finished"]:
            actions.append("continue")
        if v["try_available"]:
            actions.append("try")
    v["actions"] = actions + ["stop"]
    return v


def _act_lesson(work, block, idea, engine, action, uci) -> None:
    step = block["step"]
    lesson = _lesson_of(idea, step["way"])
    if step["try"]:
        if action == "try_back":
            step["try"] = None
        elif action == "try_move":
            t = step["try"]
            out = try_move(engine, t["start"], t["moves"], uci or "")
            step["tries"] += 1
            t.update(fen=out["fen"], moves=out["moves"], last_move=out["last_move"],
                     message=out["message"], tone=out["tone"], legal=out["legal"],
                     promotions=out["promotions"])
            if out["over"]:
                t["legal"], t["promotions"] = {}, []
        else:
            raise ActionError(f"'{action}' is not available now.")
        return
    if action == "try":
        view = lesson_view(idea, step["way"], step["pos"], step["ply"])
        if not view["try_available"]:
            raise ActionError("'try' is not available here.")
        if engine is None:
            raise ActionError(ENGINE_NEEDED)
        board = chess.Board(view["fen"])
        legal, promotions = _legal(board)
        step["try"] = {"start": view["fen"], "moves": [], "fen": view["fen"], "last_move": None,
                       "message": "", "tone": "info", "legal": legal, "promotions": promotions}
    elif action in ("next", "back"):
        cursor = _lesson_nav(lesson, step, +1 if action == "next" else -1)
        if cursor is None:
            raise ActionError(f"'{action}' is not available now.")
        step["pos"], step["ply"] = cursor
        last = step["pos"] == len(lesson.positions) - 1 and step["ply"] == len(lesson.positions[-1].steps)
        if last and not step["finished"]:
            step["finished"] = True
            _finish_lesson(work, block, idea, step)
    elif action == "continue":
        if not step["finished"]:
            raise ActionError("'continue' is not available now.")
        plan(work, block, engine)
    else:
        raise ActionError(f"'{action}' is not available now.")


def _finish_lesson(work, block, idea, step) -> None:
    """T2: the last step of the last position was reached."""
    key = idea.key
    state = work.state(key)
    work.clear_reteach(key)
    if state["status"] in ("learning", "slipping") and state["phase"] == "lesson":
        work.put(mastery.lesson_done(state, step["way"], work.today))
    work.attempt(idea=key, test="lesson", kind="learn", score=1, out_of=1, passed=True, clock=None,
                 way=step["way"], items=[{"id": f"{key}:{step['way']}", "right": True,
                                          "tries": step["tries"]}])
    block["minutes"] += MINUTES["lesson"]
    block["steps_run"] += 1


# --- Tests: finishing, results and re-teaching ---

def _finish_test(work, block, idea, step, engine) -> None:
    test = step["kind"]
    answers = step["answers"]
    score = sum(bool(a["right"]) for a in answers)
    out_of = len(step["ids"])
    passed = score >= PASS_MARKS[test]
    kind = step["test_kind"]
    clock = step.get("clock") if test == "spot" else None
    state = work.state(idea.key)
    repeat_ids = step.get("repeat_ids") or []
    items = [dict(a, repeat=True) if a["id"] in repeat_ids else a for a in answers]
    work.attempt(idea=idea.key, test=test, kind=kind, score=score, out_of=out_of, passed=passed,
                 clock=clock, way=state["way"], items=items)
    if block["mode"] == "learn":
        work.put(mastery.test_result(state, test, passed, work.today, clock))
        if test in ("know", "explain"):
            work.set_reteach(idea.key, test, [] if passed else _reteach(idea, step, answers, engine))
    elif block["mode"] == "retest":
        block["retest"][test] = passed
        _save_retest(work, idea, state, block["retest"])
        if test in ("know", "explain"):
            work.set_reteach(idea.key, test, [] if passed else _reteach(idea, step, answers, engine))
    block["results"].append({"test": test, "score": score, "out_of": out_of, "passed": passed,
                             "kind": kind, "clock": clock})
    block["minutes"] += MINUTES[test]
    block["steps_run"] += 1
    state = work.state(idea.key)
    if block["mode"] == "retest" and any(block["retest"].get(t) is None for t in mastery.TESTS):
        todo = [t for t in mastery.TESTS if block["retest"].get(t) is None]
        nxt = f"Next: the {TEST_TITLES[todo[0]]} test of this retest."
    elif block["mode"] == "practice":
        nxt = "That was practice: nothing was changed."
    else:
        nxt = next_text(state, idea, work.today)
    block["step"] = {"kind": "result", "test": test, "score": score, "out_of": out_of,
                     "passed": passed, "pass_mark": PASS_MARKS[test], "next": nxt,
                     "items": [{"n": i + 1, "right": bool(a["right"]), "label": a.get("label", ""),
                                "seconds": a.get("seconds")} for i, a in enumerate(answers)],
                     "clock": clock, "practice": kind == "practice", **_repeat_fields(step)}


def _reteach(idea: Idea, step: dict, answers: list[dict], engine) -> list[dict]:
    """The items of a failed test, for the screen that opens the next lesson."""
    out = []
    for a in answers:
        if a["right"]:
            continue
        if step["kind"] == "know":
            item = next(i for i in idea.know if i.id == a["id"])
            right = next(o for o in item.options if o.right)
            out.append({"prompt": item.question, "right": right.text, "why": right.why})
        else:
            item = next(i for i in idea.explain if i.id == a["id"])
            out.append({"prompt": a["label"], "right": a.get("line", ""), "why": a.get("sentence") or ""})
    return out


# --- Know ---

def _start_know(work, block, idea, kind) -> None:
    items = mastery.draw_know(idea.know, work.seen(idea.key, "know"), work.today, work.rng)
    orders = []
    for _ in items:
        order = list(range(4))
        work.rng.shuffle(order)
        orders.append(order)
    block["step"] = {"kind": "know", "test_kind": kind, "ids": [i.id for i in items],
                     "orders": orders, "index": 0, "answers": [], "phase": "ask", "chosen": None,
                     "repeat_ids": mastery.repeats([i.id for i in items], work.seen(idea.key, "know"), work.today)}
    work.mark(idea.key, "know", items[0].id)


def _know_item(idea: Idea, step: dict):
    return next(i for i in idea.know if i.id == step["ids"][step["index"]])


def _act_know(work, block, idea, engine, action, option) -> None:
    step = block["step"]
    item = _know_item(idea, step)
    if step["phase"] == "ask" and action == "answer":
        if option not in OPTION_IDS or len(option) != 1:
            raise ActionError("Pick one of the answers.")
        chosen = OPTION_IDS.index(option)
        index = step["orders"][step["index"]][chosen]
        right = item.options[index].right
        step["answers"].append({"id": item.id, "right": right, "answer": item.options[index].text,
                                "label": item.question})
        step["phase"], step["chosen"] = "feedback", chosen
        work.mark(idea.key, "know", item.id, shown=False, right=right)
    elif step["phase"] == "feedback" and action == "next":
        step["index"] += 1
        step["phase"], step["chosen"] = "ask", None
        if step["index"] >= len(step["ids"]):
            _finish_test(work, block, idea, step, engine)
        else:
            work.mark(idea.key, "know", step["ids"][step["index"]])
    else:
        raise ActionError(f"'{action}' is not available now.")


def _know_view(idea: Idea, step: dict) -> dict:
    item = _know_item(idea, step)
    order = step["orders"][step["index"]]
    v = _blank_view()
    v.update(screen="know", title=f"{idea.title}: Know", prompt=item.question,
             step_label=f"Know {step['index'] + 1} of {len(step['ids'])}",
             fen=item.fen, orientation=_colour(chess.Board(item.fen).turn) if item.fen else "white",
             options=[{"id": OPTION_IDS[j], "text": item.options[i].text} for j, i in enumerate(order)],
             **_repeat_fields(step))
    if step["phase"] == "feedback":
        chosen_idx = order[step["chosen"]]
        right_j = next(j for j, i in enumerate(order) if item.options[i].right)
        right = item.options[order[right_j]]
        right_answer = step["answers"][-1]["right"]
        v.update(chosen_id=OPTION_IDS[step["chosen"]], right_id=OPTION_IDS[right_j],
                 why=item.options[chosen_idx].why, right_text=right.text, right_why=right.why,
                 correct=right_answer, message="Right." if right_answer else "Not this one.",
                 tone="good" if right_answer else "warn", actions=["next", "stop"])
    else:
        v["actions"] = ["stop"]
    return v


# --- Explain ---

def _start_explain(work, block, idea, kind) -> None:
    items = mastery.draw_explain(idea.explain, work.seen(idea.key, "explain"), work.today, work.rng)
    block["step"] = {"kind": "explain", "test_kind": kind, "ids": [i.id for i in items],
                     "index": 0, "answers": [], "cur": None,
                     "repeat_ids": mastery.repeats([i.id for i in items], work.seen(idea.key, "explain"), work.today)}
    _begin_explain_item(work, block, idea, block["step"])


def _explain_item(idea: Idea, step: dict):
    return next(i for i in idea.explain if i.id == step["ids"][step["index"]])


def _begin_explain_item(work, block, idea, step) -> None:
    step["cur"] = {"moves": [], "punisher": 0, "over": False, "passed": None, "fail": None,
                   "reveal": None}
    work.mark(idea.key, "explain", step["ids"][step["index"]])


def _explain_board(item, cur: dict) -> chess.Board:
    board = chess.Board(item.fen_before)
    board.push_uci(item.bad_uci)
    for uci in cur["moves"]:
        board.push_uci(uci)
    return board


def _explain_over(engine, item, cur: dict, passed: bool, fail: dict | None) -> None:
    cur.update(over=True, passed=passed, fail=fail)
    after_bad = chess.Board(item.fen_before)
    bad_san = after_bad.san(chess.Move.from_uci(item.bad_uci))
    after_bad.push_uci(item.bad_uci)
    sentence = None
    if engine is not None:
        try:
            sentence = explain.explain_fen_move(item.fen_before, item.bad_uci, engine,
                                                "{san} was the mistake.", their=True)
        except (ValueError, chess.engine.EngineError):
            sentence = None
    cur["reveal"] = {"fens": _fens_after(after_bad.fen(), item.line), "line_uci": list(item.line),
                     "line_san": _san_line(after_bad.fen(), item.line), "sentence": sentence,
                     "bad_san": bad_san}


def _act_explain(work, block, idea, engine, action, uci) -> None:
    step = block["step"]
    item, cur = _explain_item(idea, step), step["cur"]
    if action == "next" and cur["over"]:
        step["index"] += 1
        if step["index"] >= len(step["ids"]):
            _finish_test(work, block, idea, step, engine)
        else:
            _begin_explain_item(work, block, idea, step)
        return
    if action != "move" or cur["over"]:
        raise ActionError(f"'{action}' is not available now.")
    if engine is None:
        raise ActionError(ENGINE_NEEDED)
    _explain_move(engine, item, cur, uci)
    if cur["over"]:  # the answer counts from the moment the line is shown, as in Know and Spot
        _record_explain(work, idea, step, item, cur)


def _record_explain(work, idea: Idea, step: dict, item, cur: dict) -> None:
    san = chess.Board(item.fen_before).san(chess.Move.from_uci(item.bad_uci))
    step["answers"].append({
        "id": item.id, "right": bool(cur["passed"]), "label": f"{san} was a mistake",
        "answer": " ".join(_san_line(_explain_board(item, {"moves": []}).fen(), cur["moves"])),
        "line": " ".join(cur["reveal"]["line_san"]), "sentence": cur["reveal"]["sentence"]})
    work.mark(idea.key, "explain", item.id, shown=False, right=bool(cur["passed"]))


def _explain_move(engine, item, cur: dict, uci: str | None) -> None:
    """One move of the owner's in an Explain item, and the reply to it.

    The proof is on the board: checkmate, or (for a material goal) the owner's material is up by the goal
    after the engine's best reply has been played. The engine's view of what comes later never counts.
    """
    board = _explain_board(item, cur)
    punisher = board.turn
    try:
        move = chess.Move.from_uci(uci or "")
    except ValueError:
        raise ActionError("That is not a move.") from None
    if move not in board.legal_moves:
        raise ActionError("That move is not legal here.")
    used = cur["punisher"] + 1
    mate_within = item.max_moves - used if item.goal.kind == "mate" else None
    verdict = judge_free_move(engine, board.fen(), uci, mate_within)
    san = board.san(move)
    if not verdict.passed:
        lost = max(0, round((verdict.win_before - verdict.win_after) * 100))
        cur["moves"].append(uci)
        _explain_over(engine, item, cur, False, {"uci": uci, "san": san, "lost": lost,
                                                  "mate": item.goal.kind == "mate"})
        return
    start = chess.Board(item.fen_before)
    start.push_uci(item.bad_uci)
    start_balance = material_balance(start, punisher)
    board.push(move)
    cur["moves"].append(uci)
    cur["punisher"] = used
    ran_out = {"uci": None, "san": None, "lost": 0, "ran_out": True}
    if proof_reached(board, punisher, item.goal, start_balance, replied=False):
        return _explain_over(engine, item, cur, True, None)
    if board.is_game_over() or (used >= item.max_moves and item.goal.kind == "mate"):
        return _explain_over(engine, item, cur, False, ran_out)
    line = list(item.line)
    n = len(cur["moves"])
    if cur["moves"] == line[:n] and n < len(line):  # still on the stored line: the stored reply
        reply = chess.Move.from_uci(line[n])
    else:
        pv = evaluate(engine, board, board.turn).pv
        reply = pv[0] if pv else None
    if reply is None or reply not in board.legal_moves:
        return _explain_over(engine, item, cur, False, ran_out)
    board.push(reply)
    cur["moves"].append(reply.uci())
    if proof_reached(board, punisher, item.goal, start_balance, replied=True):
        return _explain_over(engine, item, cur, True, None)
    if used >= item.max_moves or board.is_game_over():
        _explain_over(engine, item, cur, False, ran_out)


def _explain_view(idea: Idea, step: dict) -> dict:
    item, cur = _explain_item(idea, step), step["cur"]
    board = _explain_board(item, cur)
    punisher = chess.Board(item.fen_before)
    bad_san = punisher.san(chess.Move.from_uci(item.bad_uci))
    punisher.push_uci(item.bad_uci)
    colour = _colour(punisher.turn)
    v = _blank_view()
    legal, promotions = ({}, []) if cur["over"] else _legal(board)
    v.update(screen="explain", title=f"{idea.title}: Explain", fen=board.fen(), orientation=colour,
             step_label=f"Explain {step['index'] + 1} of {len(step['ids'])}",
             prompt=f"{bad_san} was a mistake. Prove why: play the best moves for {colour.capitalize()}.",
             side_note=item.side_note, legal=legal, promotions=promotions,
             last_move=(cur["moves"][-1] if cur["moves"] else item.bad_uci),
             moves_left=item.max_moves - cur["punisher"], actions=["stop"], **_repeat_fields(step))
    if cur["over"]:
        reveal = dict(cur["reveal"])
        fail = cur["fail"]
        if cur["passed"]:
            message = "That proves it."
        elif fail and fail.get("ran_out"):
            message = "That was not enough in the moves allowed, so the proof is not there yet."
        elif fail and fail.get("mate"):
            message = f"{fail['san']} lets the king escape: it does not keep a forced mate in the moves allowed."
        else:
            message = f"{fail['san']} broke it: it gave away {fail['lost']} points of winning chance."
        v.update(message=message + " " + (reveal["sentence"] or ""), tone="good" if cur["passed"] else "warn",
                 reveal=reveal, correct=bool(cur["passed"]), actions=["next", "stop"])
        v["message"] = v["message"].strip()
    return v


# --- Spot ---

def _start_spot(work, block, idea, clock: int, kind: str) -> None:
    problem = puzzle_problem(idea.key)
    if problem:
        return _end(block, f"Spot is not available for this idea. {problem}")
    puzzles = mastery.draw_spot(load_puzzles(idea.key), work.seen(idea.key, "spot"), work.today,
                                work.rng)
    block["step"] = {"kind": "spot", "test_kind": kind, "clock": clock, "ids": [p.id for p in puzzles],
                     "index": 0, "answers": [], "cur": {"shown_at": work.now, "over": False}}
    work.mark(idea.key, "spot", puzzles[0].id)  # a puzzle counts as shown from the moment it is shown


def _spot_puzzle(idea: Idea, step: dict):
    wanted = step["ids"][step["index"]]
    return next(p for p in load_puzzles(idea.key) if p.id == wanted)


def _mark_spot_rest(work, key: str, step: dict) -> None:
    """A set that is stopped: the puzzles not reached yet count as shown too, so stopping shows no answers."""
    for pid in step["ids"][step["index"] + 1:]:
        work.mark(key, "spot", pid, shown=True, right=False)


def _act_spot(work, block, idea, engine, action, uci) -> None:
    step = block["step"]
    puzzle, cur = _spot_puzzle(idea, step), step["cur"]
    if action == "next" and cur["over"]:
        step["index"] += 1
        if step["index"] >= len(step["ids"]):
            _finish_test(work, block, idea, step, engine)
        else:
            step["cur"] = {"shown_at": work.now, "over": False}
            work.mark(idea.key, "spot", step["ids"][step["index"]])
        return
    if cur["over"] or action not in ("move", "timeout"):
        raise ActionError(f"'{action}' is not available now.")
    elapsed = max(0.0, work.now - cur["shown_at"])
    late = elapsed > step["clock"] + GRACE
    answer, right, text = None, False, "Not this move."
    if action == "move":
        board = chess.Board(puzzle.fen)
        try:
            move = chess.Move.from_uci(uci or "")
        except ValueError:
            raise ActionError("That is not a move.") from None
        if move not in board.legal_moves:
            raise ActionError("That move is not legal here.")
        answer = board.san(move)
        board.push(move)
        solved = uci == puzzle.first or uci in puzzle.also_ok or board.is_checkmate()
        right = solved and not late
        text = ("Right, and in time." if right else "Right, but too slow." if solved else "Not this move.")
    else:
        late, text = True, "Time is up."
    cur.update(over=True, right=right, seconds=round(elapsed, 1), late=late, timeout=action == "timeout",
               text=text)
    step["answers"].append({"id": puzzle.id, "right": right, "seconds": round(elapsed, 1),
                            "answer": uci if action == "move" else "timeout", "label": answer or ""})
    work.mark(idea.key, "spot", puzzle.id, shown=False, right=right)


def _spot_view(idea: Idea, step: dict, now: float) -> dict:
    puzzle, cur = _spot_puzzle(idea, step), step["cur"]
    board = chess.Board(puzzle.fen)
    v = _blank_view()
    legal, promotions = ({}, []) if cur["over"] else _legal(board)
    v.update(screen="spot", title=f"{idea.title}: Spot", fen=puzzle.fen, prev_fen=puzzle.lichess_fen,
             orientation=_colour(board.turn), prompt="Your move.", legal=legal, promotions=promotions,
             step_label=f"Spot {step['index'] + 1} of {len(step['ids'])}", last_move=puzzle.opponent_move,
             actions=["stop"])
    if cur["over"]:
        line = list(puzzle.solution)
        v.update(message=cur["text"], tone="good" if cur["right"] else "warn", correct=cur["right"],
                 seconds=cur["seconds"], actions=["next", "stop"],
                 reveal={"fens": _fens_after(puzzle.fen, line), "line_uci": line,
                         "line_san": _san_line(puzzle.fen, line), "sentence": None,
                         "first": puzzle.first})
    else:
        elapsed = max(0.0, now - cur["shown_at"])
        v.update(clock_seconds=step["clock"], remaining=round(max(0.0, step["clock"] - elapsed), 2),
                 grace=GRACE)
    return v


# --- Acting ---

def act(work: Work, block: dict, engine, action: str, uci: str | None = None,
        option: str | None = None) -> dict:
    """The block after the action. The given block is left as it was; ActionError means no change."""
    block = copy.deepcopy(block)
    if block["done"] or block["stopped"]:
        raise ActionError("This block is not running.")
    idea = work.ideas.get(block["idea"])
    if idea is None:
        raise ActionError("This idea is not available.")
    step = block["step"]
    kind = step["kind"]
    if action == "stop":
        if kind == "spot":  # a Spot set stopped is thrown away, and its puzzles count as shown
            _mark_spot_rest(work, idea.key, step)
            block["step"] = None
        block["stopped"] = True
    elif kind == "lesson":
        _act_lesson(work, block, idea, engine, action, uci)
    elif kind == "know":
        _act_know(work, block, idea, engine, action, option)
    elif kind == "explain":
        _act_explain(work, block, idea, engine, action, uci)
    elif kind == "spot":
        _act_spot(work, block, idea, engine, action, uci)
    elif kind == "result" and action == "continue":
        plan(work, block, engine)
    else:
        raise ActionError(f"'{action}' is not available now.")
    block["version"] += 1
    return block


# --- Views ---

def view(work: Work, block: dict) -> dict:
    """What the page draws. The answers of a test never appear before the item is over."""
    idea = work.ideas.get(block["idea"]) if block["idea"] else None
    plan_now = plan_preview(work, block)
    v = _blank_view()
    if block["done"] or idea is None:
        v.update(screen="done", title="Done for today", message=block["note"] or "That is today's idea block.",
                 summary=_done_summary(work, block, idea))
    elif block["stopped"]:
        v.update(screen="stopped", title="Saved", message="Your place is saved. Open the block again to carry on.")
    else:
        step = block["step"]
        kind = step["kind"]
        if kind == "lesson":
            v = _lesson_step_view(idea, step)
        elif kind == "know":
            v = _know_view(idea, step)
        elif kind == "explain":
            v = _explain_view(idea, step)
        elif kind == "spot":
            v = _spot_view(idea, step, work.now)
        else:
            v = _blank_view()
            v.update(screen="result", title=f"{idea.title}: {TEST_TITLES[step['test']]} test", result={
                "test": step["test"], "score": step["score"], "out_of": step["out_of"],
                "passed": step["passed"], "pass_mark": step["pass_mark"], "items": step["items"],
                "next": step["next"], "clock": step["clock"], "practice": step["practice"],
                "repeats": step.get("repeats", 0), "repeat_note": step.get("repeat_note", "")},
                actions=["continue", "stop"])
    total_run = block["steps_run"]
    v.update(version=block["version"], idea=None if idea is None else
             {"key": idea.key, "title": idea.title, "number": idea.number}, mode=block["mode"],
             plan=plan_now, index=total_run + 1, total=total_run + max(1, len(plan_now)) if not block["done"] else total_run)
    return v


def _done_summary(work: Work, block: dict, idea: Idea | None) -> dict | None:
    if idea is None:
        return None
    state = work.state(idea.key)
    return {"idea": idea.title, "status": state["status"], "status_title": mastery.STATUS_TITLES[state["status"]],
            "habit": idea.habit, "next": next_text(state, idea, work.today), "results": block["results"],
            "mode": block["mode"]}


# --- The map and the home card ---

def map_rows(work: Work, notices: dict | None = None) -> list[dict]:
    """The seven rows of the map, in order."""
    attempts_all = work.store.idea_attempts()
    rows = []
    for idea in IDEAS:
        state = work.state(idea.key)
        evid = evidence.summarize(idea.key, work.facts, work.states.get(idea.key))
        attempts = [a for a in attempts_all if a["idea"] == idea.key]
        is_ready = idea.key in work.ideas
        resting = mastery.is_resting(state, work.today)
        problem = puzzle_problem(idea.key)
        if not is_ready:
            button = None
        elif resting:
            button = "read" if state["status"] != "not_started" else None
        elif state["status"] == "not_started":
            button = "start"
        elif state["status"] == "passed":
            button = "practice"
        else:
            button = "continue"
        rows.append({
            "key": idea.key, "number": idea.number, "title": idea.title, "status": state["status"],
            "status_title": mastery.STATUS_TITLES[state["status"]], "phase": state["phase"],
            "tests": {t: bool(state[f"{t}_ok"]) for t in mastery.TESTS},
            "detail": detail_line(state, attempts, work.today) if is_ready else "Not ready yet.",
            "ready": is_ready, "retest_due": state["retest_due"],
            "retest_is_due": mastery.retest_is_due(state, work.today),
            "resting_until": state["resting_until"] if resting else None,
            "evidence": {"primary": evid["primary"]["text"],
                         "second": evid["second"]["text"] if evid["second"] else None,
                         "label": evid["label"], "detail": evid},
            "ways_read": sorted({a["way"] for a in attempts if a["test"] == "lesson" and a["way"]}),
            "lessons": [{"way": le.way, "title": le.title} for le in idea.lessons] if is_ready else [],
            "button": button, "spot_available": problem is None, "spot_problem": problem,
            "spot_note": SPOT_NOTES.get(idea.key),
            "rule": idea.rule.text if is_ready else None, "habit": idea.habit,
            "next": next_text(state, idea, work.today) if is_ready else "",
        })
    return rows


def home_card(work: Work, engine_ok: bool = True) -> dict | None:
    """The card under the session card on the home screen."""
    saved = work.store.load_idea_block()
    work = after_close(work)  # begin() closes a half-done test of an earlier day first: name the idea as it will be then
    key, mode = current = choose_idea(work)
    if key is None:
        return None
    idea = work.ideas[key]
    state = work.state(key)
    done_today = bool(saved and saved["day"] == work.today.isoformat() and saved["done"])
    if saved and saved["day"] == work.today.isoformat() and saved["idea"] in work.ideas:
        # Today's saved block, open or done: its button opens that block, so the card names its idea.
        key, idea = saved["idea"], work.ideas[saved["idea"]]
        state = work.state(key)
        mode = saved["mode"]
    tomorrow = work.ideas[current[0]].title if done_today else None  # the idea the next block works on
    phase = "retest" if mode == "retest" else "practice" if mode == "practice" else state["phase"]
    kinds = plan_preview(work, new_block(work, key, mode))
    if state["status"] == "not_started":
        kinds = ["lesson", "know"]
    if done_today:
        step_text = "Today's block is done"
    elif state["status"] == "not_started":
        step_text = "Start with the lesson"
    elif mode == "retest":
        step_text = "Retest: Know, Explain and Spot"
    elif mode == "practice":
        step_text = "Spot practice"
    elif phase == "lesson":
        step_text = "Lesson next"
    else:
        step_text = f"{TEST_TITLES[phase]} test next"
    minutes = IDEA_MINUTES if mode == "retest" else sum(MINUTES[k.lower()] for k in kinds)
    started = bool(saved and saved["day"] == work.today.isoformat() and not saved["done"])
    return {"key": key, "title": idea.title, "number": idea.number, "status": state["status"],
            "status_title": mastery.STATUS_TITLES[state["status"]], "phase": phase,
            "next": f"{idea.title}: {step_text}", "minutes": minutes, "done_today": done_today,
            "started": started, "mode": mode, "tomorrow": tomorrow}


def apply_game_slips(work: Work) -> list[str]:
    """T12: passed ideas whose recent games look no better than before become slipping."""
    changed = []
    for key, state in list(work.states.items()):
        if state["status"] != "passed" or key not in evidence.MEASURES:
            continue
        if evidence.slipping(key, work.facts, state):
            work.put(mastery.games_slip(state, work.today))
            changed.append(key)
    return changed
