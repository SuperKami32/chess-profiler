"""Helpers for the idea-mastery tests: a tiny one-ply engine and a driver that works like the app does."""

import random
from datetime import date

import chess
import chess.engine

from src.trainer.drills import material_balance
from src.trainer.ideas import BY_KEY
from src.trainer.ideas import block as iblock
from src.trainer.store import Store

DAY = date(2026, 12, 20)


class GreedyEngine:
    """A stub engine that looks one ply ahead and counts material. It never sees a mate or a recapture."""

    def analyse(self, board, limit, root_moves=None, multipv=None):
        moves = list(root_moves or board.legal_moves)
        best, best_cp = None, None
        for move in moves:
            after = board.copy(stack=False)
            after.push(move)
            cp = 100 * material_balance(after, board.turn)
            if best_cp is None or cp > best_cp:
                best, best_cp = move, cp
        return {"score": chess.engine.PovScore(chess.engine.Cp(best_cp or 0), board.turn),
                "pv": [best] if best else []}


class Driver:
    """Runs blocks the way the app does: a fresh Work per request, one commit per action."""

    def __init__(self, tmp_path, keys=("loose_pieces",), engine=None, day=DAY, seed=1):
        self.store = Store(tmp_path / "trainer.db")
        self.ideas = {k: BY_KEY[k] for k in keys}
        self.engine, self.day, self.rng = engine, day, random.Random(seed)
        self.now = 1000.0
        self.block = None
        self.view = None

    def work(self) -> iblock.Work:
        return iblock.Work.open(self.store, self.day, self.rng, self.now, ideas=self.ideas)

    def begin(self, focus=None):
        w = self.work()
        self.block = iblock.begin(w, self.engine, focus)
        w.commit(self.block)
        self.view = iblock.view(w, self.block)
        return self.view

    def act(self, action, **kw):
        w = self.work()
        self.block = iblock.act(w, self.block, self.engine, action, **kw)
        w.commit(self.block)
        self.view = iblock.view(w, self.block)
        return self.view

    def state(self, key="loose_pieces"):
        return self.store.idea_state(key)

    def next_day(self, days=1):
        from datetime import timedelta

        self.day = self.day + timedelta(days=days)

    def read_lesson(self):
        while self.view["screen"] == "lesson":
            self.act("next" if "next" in self.view["actions"] else "continue")
        return self.view

    def know_item(self, key="loose_pieces"):
        v = self.view
        texts = {o["text"] for o in v["options"]}
        return next(i for i in BY_KEY[key].know
                    if i.question == v["prompt"] and {o.text for o in i.options} == texts)

    def answer_know(self, right=True, key="loose_pieces"):
        item = self.know_item(key)
        want = next(o.text for o in item.options if o.right == right)
        option = next(o["id"] for o in self.view["options"] if o["text"] == want)
        self.act("answer", option=option)
        self.act("next")

    def do_know(self, right_count=5, key="loose_pieces"):
        for i in range(5):
            self.answer_know(i < right_count, key)
        return self.view

    def close(self):
        self.store.close()
