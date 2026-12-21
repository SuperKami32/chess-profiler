"""SQLite store: drills, attempts, review schedule and the saved session."""

import json
import sqlite3
import threading
from dataclasses import asdict
from datetime import date, timedelta
from pathlib import Path

from src.trainer.drills import Drill, needs_recheck

SCHEMA_VERSION = 3  # 2 added the meta table, 3 the idea-mastery tables

# Days until the next review after the 1st, 2nd, 3rd and 4th pass in a row.
# A 5th pass retires the drill. A miss brings it back the next day.
PASS_STEPS = (3, 7, 21, 60)
MISS_STEP = 1

_SCHEMA = """
CREATE TABLE drills (
    id TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    skill TEXT NOT NULL,
    game_date TEXT NOT NULL,
    data TEXT NOT NULL,
    attempted INTEGER NOT NULL DEFAULT 0,
    passes INTEGER NOT NULL DEFAULT 0,
    due TEXT,
    retired INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX drills_due ON drills (retired, due);
CREATE TABLE attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    drill_id TEXT NOT NULL REFERENCES drills (id),
    day TEXT NOT NULL,
    passed INTEGER NOT NULL,
    safety TEXT
);
CREATE TABLE session (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    data TEXT NOT NULL
);
CREATE TABLE seen_games (url TEXT PRIMARY KEY);
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""

# Added in schema 3; a fresh file and an upgraded one get them the same way (IF NOT EXISTS).
_IDEA_SCHEMA = """
CREATE TABLE IF NOT EXISTS idea_state (
    idea TEXT PRIMARY KEY,
    status TEXT NOT NULL,
    phase TEXT NOT NULL,
    know_ok INTEGER NOT NULL DEFAULT 0,
    explain_ok INTEGER NOT NULL DEFAULT 0,
    spot_ok INTEGER NOT NULL DEFAULT 0,
    way TEXT NOT NULL DEFAULT 'A',
    ways_used TEXT NOT NULL DEFAULT '[]',
    fails TEXT NOT NULL DEFAULT '{}',
    spot_clock INTEGER NOT NULL DEFAULT 30,
    started_on TEXT,
    passed_on TEXT,
    retest_step INTEGER NOT NULL DEFAULT 0,
    retest_due TEXT,
    evidence_from TEXT,
    slip_reason TEXT,
    resting_until TEXT,
    updated_on TEXT
);
CREATE TABLE IF NOT EXISTS idea_attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    idea TEXT NOT NULL,
    test TEXT NOT NULL,
    kind TEXT NOT NULL,
    day TEXT NOT NULL,
    score INTEGER NOT NULL,
    out_of INTEGER NOT NULL,
    passed INTEGER NOT NULL,
    clock INTEGER,
    way TEXT,
    items TEXT NOT NULL DEFAULT '[]'
);
CREATE INDEX IF NOT EXISTS idea_attempts_day ON idea_attempts (idea, test, day);
CREATE TABLE IF NOT EXISTS idea_seen (
    key TEXT PRIMARY KEY,
    idea TEXT NOT NULL,
    test TEXT NOT NULL,
    first_day TEXT NOT NULL,
    last_day TEXT NOT NULL,
    times INTEGER NOT NULL DEFAULT 1,
    last_right INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS idea_block (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    data TEXT NOT NULL
);
"""

_STATE_JSON = ("ways_used", "fails")
_STATE_COLUMNS = ("idea", "status", "phase", "know_ok", "explain_ok", "spot_ok", "way", "ways_used",
                  "fails", "spot_clock", "started_on", "passed_on", "retest_step", "retest_due",
                  "evidence_from", "slip_reason", "resting_until", "updated_on")


class StoreError(RuntimeError):
    """The database file cannot be used."""


class Store:
    """One SQLite file. Safe to share between threads (calls are serialised)."""

    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        try:
            self._db = sqlite3.connect(self.path, check_same_thread=False)
            self._db.row_factory = sqlite3.Row
            self._open()
        except sqlite3.DatabaseError as e:
            raise StoreError(f"Cannot read {self.path}: {e}") from e

    def _open(self):
        version = self._db.execute("PRAGMA user_version").fetchone()[0]
        if version > SCHEMA_VERSION:
            self._db.close()
            raise StoreError(
                f"{self.path} was written by a newer version of this program "
                f"(schema {version}, this one reads {SCHEMA_VERSION}). Update the program "
                "or move the file away."
            )
        if version < SCHEMA_VERSION:
            # Take the write lock first, then re-check: another process may have
            # created or upgraded the schema since we read user_version.
            self._db.execute("BEGIN IMMEDIATE")
            try:
                version = self._db.execute("PRAGMA user_version").fetchone()[0]
                if version == 0:
                    for stmt in _SCHEMA.split(";"):
                        if stmt.strip():
                            self._db.execute(stmt)
                elif version == 1:
                    self._db.execute("CREATE TABLE IF NOT EXISTS meta "
                                     "(key TEXT PRIMARY KEY, value TEXT NOT NULL)")
                for stmt in _IDEA_SCHEMA.split(";"):  # versions 0, 1 and 2 all get these
                    if stmt.strip():
                        self._db.execute(stmt)
                self._db.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
                self._db.execute("COMMIT")
            except BaseException:
                self._db.execute("ROLLBACK")
                raise

    def close(self):
        with self._lock:
            self._db.close()

    # Drills

    def add_drills(self, drills) -> int:
        """Store drills not seen before (by id) and return how many were new.

        A drill that already exists gets its content refreshed (a rescan may have a
        better answer) but keeps its attempts, passes and review day.
        """
        added = 0
        with self._lock, self._db:
            for d in drills:
                cur = self._db.execute(
                    "INSERT OR IGNORE INTO drills (id, kind, skill, game_date, data) VALUES (?, ?, ?, ?, ?)",
                    (d.id, d.kind, d.skill, d.game_date, json.dumps(asdict(d))),
                )
                if cur.rowcount:
                    added += 1
                else:
                    self._db.execute(
                        "UPDATE drills SET skill = ?, game_date = ?, data = ? WHERE id = ?",
                        (d.skill, d.game_date, json.dumps(asdict(d)), d.id),
                    )
        return added

    def due(self, today: date) -> list[Drill]:
        """Attempted, unretired drills whose review day has come, oldest first."""
        with self._lock:
            rows = self._db.execute(
                "SELECT data FROM drills WHERE attempted = 1 AND retired = 0 AND due <= ? "
                "ORDER BY due, id",
                (today.isoformat(),),
            ).fetchall()
        return [_drill(r) for r in rows]

    def unseen(self, kind: str) -> list[Drill]:
        """Drills of this kind never attempted, newest games first.

        Within a day the latest added comes first, except finishes: make_drills adds the
        games not won first, and those should be handed out first.
        """
        with self._lock:
            rows = self._db.execute(
                "SELECT data FROM drills WHERE attempted = 0 AND retired = 0 AND kind = ? "
                "ORDER BY game_date DESC, CASE WHEN kind = 'finish' THEN -rowid ELSE rowid END DESC",
                (kind,),
            ).fetchall()
        return [_drill(r) for r in rows]

    def all_drills(self) -> list[Drill]:
        """Every stored drill that is not retired, in the order they were added."""
        with self._lock:
            rows = self._db.execute(
                "SELECT data FROM drills WHERE retired = 0 ORDER BY rowid").fetchall()
        return [_drill(r) for r in rows]

    def drop_drill(self, drill_id: str, keep_row: bool = False):
        """Stop using a drill that breaks the rules. One never tried is deleted; one with
        attempts is retired, so its history stays in the progress counts. With `keep_row`
        (the saved session still holds it) it is retired whatever its history, so the
        answer can still be recorded."""
        with self._lock, self._db:
            row = self._db.execute("SELECT attempted FROM drills WHERE id = ?", (drill_id,)).fetchone()
            if row is None:
                return
            if row["attempted"] or keep_row:
                self._db.execute("UPDATE drills SET retired = 1 WHERE id = ?", (drill_id,))
            else:
                self._db.execute("DELETE FROM drills WHERE id = ?", (drill_id,))

    def get_meta(self, key: str) -> str | None:
        with self._lock:
            row = self._db.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else None

    def set_meta(self, key: str, value: str):
        with self._lock, self._db:
            self._db.execute(
                "INSERT INTO meta (key, value) VALUES (?, ?) "
                "ON CONFLICT (key) DO UPDATE SET value = excluded.value", (key, value))

    def own_drill_count(self) -> int:
        """How many drills made from the player's own games the store holds (any state)."""
        with self._lock:
            return self._db.execute("SELECT COUNT(*) FROM drills WHERE kind != 'basic'").fetchone()[0]

    def record(self, drill_id: str, today: date, passed: bool, hinted: bool, safety: dict | None):
        """Record an attempt and move the drill along the review ladder.

        A hint or a shown answer counts as a miss.
        """
        with self._lock, self._db:
            self._write_record(drill_id, today, passed, hinted, safety)

    def _write_record(self, drill_id: str, today: date, passed: bool, hinted: bool,
                      safety: dict | None):
        """The writes of record(); the caller holds the lock and the transaction."""
        passed = passed and not hinted
        row = self._db.execute(
            "SELECT passes, retired FROM drills WHERE id = ?", (drill_id,)).fetchone()
        if row is None:
            raise KeyError(drill_id)
        passes, retired, gap = 0, row["retired"], MISS_STEP  # a dropped drill stays dropped
        if passed:
            passes = row["passes"] + 1
            if passes > len(PASS_STEPS):
                retired = 1
            else:
                gap = PASS_STEPS[passes - 1]
        due = (today + timedelta(days=gap)).isoformat()
        self._db.execute(
            "UPDATE drills SET attempted = 1, passes = ?, due = ?, retired = ? WHERE id = ?",
            (passes, due, retired, drill_id),
        )
        self._db.execute(
            "INSERT INTO attempts (drill_id, day, passed, safety) VALUES (?, ?, ?, ?)",
            (drill_id, today.isoformat(), int(passed),
             None if safety is None else json.dumps(safety)),
        )

    def record_and_save(self, drill_id: str | None, today: date, passed: bool, hinted: bool,
                        safety: dict | None, session: dict):
        """Record an attempt (when there is one) and save the session in one transaction.

        Either both reach the file or neither does, so a retry cannot count a result twice.
        """
        with self._lock, self._db:
            if drill_id is not None and self._db.execute(
                    "SELECT 1 FROM drills WHERE id = ?", (drill_id,)).fetchone():
                self._write_record(drill_id, today, passed, hinted, safety)
            # a drill missing from the store has nothing to record against: the session goes on
            self._write_session(session)

    # Progress

    def skill_results(self, days: int, today: date | None = None) -> dict[str, dict[str, int]]:
        """Attempts in the last `days` days per skill: {skill: {passed, total}}."""
        since = ((today or date.today()) - timedelta(days=days)).isoformat()
        with self._lock:
            rows = self._db.execute(
                "SELECT d.skill, SUM(a.passed) AS passed, COUNT(*) AS total "
                "FROM attempts a JOIN drills d ON d.id = a.drill_id "
                "WHERE a.day > ? GROUP BY d.skill ORDER BY d.skill",
                (since,),
            ).fetchall()
        return {r["skill"]: {"passed": r["passed"], "total": r["total"]} for r in rows}

    def _safety_rows(self, kind: str | None = None) -> list[dict]:
        sql = ("SELECT a.safety FROM attempts a JOIN drills d ON d.id = a.drill_id "
               "WHERE a.safety IS NOT NULL")
        args: tuple = ()
        if kind:
            sql += " AND d.kind = ?"
            args = (kind,)
        with self._lock:
            return [json.loads(r["safety"]) for r in self._db.execute(sql, args)]

    def safety_stats(self) -> dict[str, int]:
        """Safety-check results from attempts whose `safety` dict has `answer_correct`.

        answers: questions asked; correct: right answers; bad_moves: first moves that
        were bad; corrected: bad moves the player changed after the question.
        """
        rows = [s for s in self._safety_rows() if "answer_correct" in s]
        return {
            "answers": len(rows),
            "correct": sum(bool(s["answer_correct"]) for s in rows),
            "bad_moves": sum(bool(s.get("move_bad")) for s in rows),
            "corrected": sum(bool(s.get("corrected")) for s in rows),
        }

    def replay_stats(self) -> dict[str, int]:
        """Replay drills: attempts, how many repeated the mistake, how many the prompt fixed."""
        rows = self._safety_rows("replay")
        with self._lock:
            replays = self._db.execute(
                "SELECT COUNT(*) FROM attempts a JOIN drills d ON d.id = a.drill_id "
                "WHERE d.kind = 'replay'"
            ).fetchone()[0]
        return {
            "replays": replays,
            "repeated": sum(bool(s.get("repeated")) for s in rows),
            "fixed": sum(bool(s.get("fixed")) for s in rows),
        }

    # Session and games

    def save_session(self, session: dict):
        with self._lock, self._db:
            self._write_session(session)

    def _write_session(self, session: dict):
        self._db.execute(
            "INSERT INTO session (id, data) VALUES (1, ?) "
            "ON CONFLICT (id) DO UPDATE SET data = excluded.data",
            (json.dumps(session),),
        )

    def load_session(self) -> dict | None:
        with self._lock:
            row = self._db.execute("SELECT data FROM session WHERE id = 1").fetchone()
        return json.loads(row["data"]) if row else None

    def mark_games_seen(self, urls):
        with self._lock, self._db:
            self._db.executemany(
                "INSERT OR IGNORE INTO seen_games (url) VALUES (?)", [(u,) for u in urls]
            )

    def games_seen(self) -> set[str]:
        with self._lock:
            return {r["url"] for r in self._db.execute("SELECT url FROM seen_games")}


    # Idea mastery

    def idea_states(self) -> dict[str, dict]:
        """Every started idea's state, by key (dates as ISO text, ways_used and fails decoded)."""
        with self._lock:
            rows = self._db.execute("SELECT * FROM idea_state").fetchall()
        return {r["idea"]: _state_dict(r) for r in rows}

    def idea_state(self, idea: str) -> dict | None:
        return self.idea_states().get(idea)

    def idea_attempts(self, idea: str | None = None, test: str | None = None) -> list[dict]:
        """Finished tests and practice sets, oldest first (items decoded)."""
        sql, args = "SELECT * FROM idea_attempts", []
        where = [("idea = ?", idea), ("test = ?", test)]
        where = [(w, a) for w, a in where if a is not None]
        if where:
            sql += " WHERE " + " AND ".join(w for w, _ in where)
            args = [a for _, a in where]
        with self._lock:
            rows = self._db.execute(sql + " ORDER BY id", args).fetchall()
        return [{**dict(r), "passed": bool(r["passed"]), "items": json.loads(r["items"])} for r in rows]

    def test_tries(self, idea: str, test: str, day: date) -> int:
        """Learn and retest attempts of a test on a day (practice sets do not count)."""
        with self._lock:
            return self._db.execute(
                "SELECT COUNT(*) FROM idea_attempts WHERE idea = ? AND test = ? AND day = ? "
                "AND kind IN ('learn', 'retest')", (idea, test, day.isoformat())).fetchone()[0]

    def idea_seen(self, idea: str, test: str) -> dict[str, dict]:
        """Every item of a test ever shown: {item id: {first_day, last_day, times, last_right}}."""
        prefix = f"{idea}:{test}:"
        with self._lock:
            rows = self._db.execute(
                "SELECT * FROM idea_seen WHERE idea = ? AND test = ?", (idea, test)).fetchall()
        return {r["key"][len(prefix):]: {"first_day": r["first_day"], "last_day": r["last_day"],
                                         "times": r["times"], "last_right": bool(r["last_right"])}
                for r in rows}

    def load_idea_block(self) -> dict | None:
        with self._lock:
            row = self._db.execute("SELECT data FROM idea_block WHERE id = 1").fetchone()
        return json.loads(row["data"]) if row else None

    def save_idea_progress(self, block: dict | None = None, states=(), attempts=(), seen=(), meta=None):
        """Write the block, idea states, finished attempts and shown items in one transaction.

        Either all of it reaches the file or none of it does, so a result is never counted twice.
        `seen` entries are {idea, test, item, day, shown, right}: `shown` adds one to the times
        shown, `right` (when not None) sets whether the last answer was right. `meta` maps a meta key
        to its new text, or to None to delete it.
        """
        with self._lock, self._db:
            for state in states:
                self._write_idea_state(state)
            for a in attempts:
                self._db.execute(
                    "INSERT INTO idea_attempts (idea, test, kind, day, score, out_of, passed, clock, "
                    "way, items) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (a["idea"], a["test"], a["kind"], a["day"], a["score"], a["out_of"],
                     int(a["passed"]), a.get("clock"), a.get("way"), json.dumps(a.get("items", []))))
            for s in seen:
                self._write_seen(s)
            for key, value in (meta or {}).items():
                if value is None:
                    self._db.execute("DELETE FROM meta WHERE key = ?", (key,))
                else:
                    self._db.execute(
                        "INSERT INTO meta (key, value) VALUES (?, ?) "
                        "ON CONFLICT (key) DO UPDATE SET value = excluded.value", (key, value))
            if block is not None:
                self._db.execute(
                    "INSERT INTO idea_block (id, data) VALUES (1, ?) "
                    "ON CONFLICT (id) DO UPDATE SET data = excluded.data", (json.dumps(block),))

    def _write_idea_state(self, state: dict):
        values = [json.dumps(state[c]) if c in _STATE_JSON else state[c] for c in _STATE_COLUMNS]
        marks = ", ".join("?" for _ in _STATE_COLUMNS)
        updates = ", ".join(f"{c} = excluded.{c}" for c in _STATE_COLUMNS if c != "idea")
        self._db.execute(
            f"INSERT INTO idea_state ({', '.join(_STATE_COLUMNS)}) VALUES ({marks}) "
            f"ON CONFLICT (idea) DO UPDATE SET {updates}", values)

    def _write_seen(self, s: dict):
        key = f"{s['idea']}:{s['test']}:{s['item']}"
        row = self._db.execute("SELECT times FROM idea_seen WHERE key = ?", (key,)).fetchone()
        right = None if s.get("right") is None else int(bool(s["right"]))
        if row is None:
            self._db.execute(
                "INSERT INTO idea_seen (key, idea, test, first_day, last_day, times, last_right) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (key, s["idea"], s["test"], s["day"], s["day"], 1 if s.get("shown", True) else 0,
                 right or 0))
            return
        self._db.execute(
            "UPDATE idea_seen SET last_day = ?, times = times + ?, "
            "last_right = COALESCE(?, last_right) WHERE key = ?",
            (s["day"], 1 if s.get("shown", True) else 0, right, key))


def _state_dict(row) -> dict:
    out = dict(row)
    for column in _STATE_JSON:
        out[column] = json.loads(out[column])
    return out


def drop_from_saved_session(store: Store) -> None:
    """Take drills that are retired or gone from the store out of the places the saved
    session has not reached yet (whichever run dropped them)."""
    saved = store.load_session()
    if not saved or saved.get("done") or "index" not in saved:
        return
    live = {d.id for d in store.all_drills()}
    # only drills of a rechecked kind can have been dropped: basic mates and finishes stay
    keep = saved["items"][:saved["index"] + 1] + [
        i for i in saved["items"][saved["index"] + 1:]
        if i["drill"]["id"] in live or not needs_recheck(Drill(**i["drill"]))]
    if len(keep) != len(saved["items"]):
        saved["items"] = keep
        saved["version"] += 1
        store.save_session(saved)


def _drill(row) -> Drill:
    return Drill(**json.loads(row["data"]))
