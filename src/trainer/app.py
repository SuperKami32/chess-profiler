"""The local trainer server: a small JSON interface over the item runner.

The server owns the rules, judging and session state. The browser draws the view it
gets back and sends moves. The session is saved after every action, so a refresh or
a closed tab brings the same item and board back.
"""

import copy
import json
import logging
import os
import queue
import random
import sqlite3
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from datetime import date, timedelta
from pathlib import Path

import chess.engine
from flask import Flask, Response, jsonify, request, send_from_directory

from src.trainer import ideas, openings, runner
from src.trainer.ideas import block as iblock
from src.engine import EngineMissing
from src.trainer.drills import DRILL_RULES, Drill, needs_recheck, still_valid
from src.trainer.openings_cards import CARDS
from src.trainer.session import SESSION_SIZE, _TITLES, _count_text, _pos, build_session
from src.trainer.sheet import render_sheet
from src.trainer.store import Store, StoreError, drop_from_saved_session

ALLOWED_HOSTS = {"127.0.0.1", "localhost"}
DATA_DIR = "data"
HABITS = {
    "see": "Before every move, look at every check and capture you have.",
    "safe": "Before every move, ask what the other side can take or check afterwards.",
    "convert": "When you are winning, leave the enemy king a square to move to "
               "until the move that gives checkmate.",
    "opening": "When your opponent leaves the usual path, check what their move attacks "
               "before your next setup move.",
}


@dataclass
class TrainerState:
    """What the server needs besides the store and the engine."""

    lessons: list = field(default_factory=list)
    progress: object | None = None  # a src.trainer.progress.Progress
    new_games: int = 0
    notices: list[str] = field(default_factory=list)
    records: dict = field(default_factory=dict)  # opening card key -> openings.Record, from the games
    today: Callable[[], date] = date.today
    rng: random.Random = field(default_factory=random.Random)
    engine_factory: Callable[[], chess.engine.SimpleEngine] | None = None
    ideas: dict | None = None  # key -> Idea that can be started; None: every reviewed, valid idea
    game_facts: list = field(default_factory=list)  # ideas.evidence.GameFacts, one per analysed game
    clock: Callable[[], float] = time.time  # seconds, for the Spot clock


class EngineGuard:
    """One engine, one user at a time. If it dies, it is restarted once and the call repeated."""

    def __init__(self, engine, factory):
        self.engine, self._factory = engine, factory
        self.lock = threading.RLock()

    def run(self, call):
        with self.lock:
            try:
                return call(self.engine)
            except (chess.engine.EngineTerminatedError, BrokenPipeError):
                if self._factory is None:
                    raise
                try:
                    self.engine.quit()
                except Exception:  # the engine is already gone
                    pass
                self.engine = self._factory()
                return call(self.engine)


def _view_of(session: dict, store: Store, today: date, records: dict | None = None) -> dict:
    total = len(session["items"])
    if session["done"] or session["stopped"]:
        done = {
            "title": "Saved" if session["stopped"] else "Done", "prompt": "", "fen": None,
            "orientation": "white", "legal": {}, "promotions": [], "last_move": None,
            "source": "", "phase": "done", "tone": "good", "card": None, "card_title": None,
            "card_link": None, "actions": [],
            "reveal": None, "index": total if session["done"] else session["index"] + 1,
        }
        if session["stopped"]:
            done["message"] = "Your place is saved. Open the trainer again to carry on."
            done["summary"] = None
        else:
            done["message"] = "That is the session. Well done."
            done["summary"] = _summary(session, store, today)
        view = done
    else:
        item = session["items"][session["index"]]
        view = runner.view(item, session["state"], records)
        view["index"] = session["index"] + 1
    view["total"] = total
    view["version"] = session["version"]
    view["session_message"] = session.get("message")  # e.g. "Today's session has 6 positions"
    return view


def _summary(session: dict, store: Store, today: date) -> dict:
    by_skill: dict[str, dict] = {}
    for r in session["results"]:
        row = by_skill.setdefault(r["skill"], {"skill": r["skill"], "title": _TITLES[r["skill"]],
                                               "passed": 0, "total": 0})
        row["total"] += 1
        row["passed"] += r["passed"]
    misses = {s: row["total"] - row["passed"] for s, row in by_skill.items()}
    weakest = max(misses, key=misses.get) if misses else "see"
    return {
        "practised": list(by_skill.values()),
        "tomorrow": len(store.due(today + timedelta(days=1))),
        "habit": HABITS[weakest],
    }


def _progress_json(progress) -> dict | None:
    if progress is None:
        return None

    def stats(s) -> dict:
        return {
            "mate_one": {"hits": s.mate_one.taken, "chances": s.mate_one.chances,
                         "text": s.mate_one.text()},
            "won_from_five": {"hits": s.won_from_five.won, "chances": s.won_from_five.chances,
                              "text": s.won_from_five.text()},
            "big_mistakes": {"count": s.big_mistakes.count, "games": s.big_mistakes.games},
            "median_seconds_critical": s.median_seconds_critical,
            "median_seconds_quiet": s.median_seconds_quiet,
        }

    return {"baseline": stats(progress.baseline), "since": stats(progress.since),
            "total": stats(progress.total), "months": {m: stats(s) for m, s in progress.months.items()}}


def _same_place(a: dict, b: dict) -> bool:
    """Whether two drills (as dicts) are the same item, position or replayed mistake."""
    def keys(d: dict) -> set[str]:
        replay = d.get("replay") or {}
        out = {d["id"], _pos(d["fen"])}
        if replay.get("mistake_id"):
            out.add(replay["mistake_id"])
        if replay.get("mistake_fen"):
            out.add(_pos(replay["mistake_fen"]))
        return out

    return bool(keys(a) & keys(b))


def _fresh_session(store: Store, state: TrainerState, today: date, saved: dict | None) -> dict:
    session = build_session(store, today, state.rng)
    if (saved and not saved.get("done") and "index" in saved
            and saved["state"]["phase"] not in ("passed", "failed")):  # the unfinished place comes first
        carried = copy.deepcopy(saved["items"][saved["index"]])
        carried["resume"] = saved["state"]
        session["items"] = [i for i in session["items"] if not _same_place(i["drill"], carried["drill"])]
        session["items"].insert(0, carried)
        if session.get("message") and "no practice positions" not in session["message"]:
            session["message"] = (_count_text(len(session["items"]))
                                  if len(session["items"]) < session.get("size", SESSION_SIZE) else None)
    session.update(
        index=0, version=(saved or {}).get("version", 0) + 1, results=[], stopped=False,
        done=False, state=runner.new_state(session["items"][0]),
    )
    return session


def _advance(session: dict) -> None:
    """Move on to the next item, or finish the session."""
    session["index"] += 1
    if session["index"] >= len(session["items"]):
        session["done"] = True
    else:
        session["state"] = runner.new_state(session["items"][session["index"]])


def _carry_out(engine, session: dict, action: str, uci: str | None) -> dict:
    """The session after the action. The given session is left as it was."""
    session = copy.deepcopy(session)
    if session["done"] or session["stopped"]:
        raise runner.ActionError("This session is not running.")
    item, st = session["items"][session["index"]], session["state"]
    if action == "next":
        if st["phase"] not in ("passed", "failed"):
            raise runner.ActionError("'next' is not available now.")
        _advance(session)
    elif action == "stop":
        if "stop" not in runner.actions(item, st):
            raise runner.ActionError("'stop' is not available now.")
        session["stopped"] = True
    else:
        runner.act(engine, item, st, action, uci)
    session["version"] += 1
    return session


def _pending_result(session: dict) -> tuple | None:
    """A finished item's result, once: (drill id, passed, hinted, safety) for the store.

    The session is marked as recorded, so the caller must save it together with the result.
    """
    if session["done"] or session["stopped"]:
        return None
    st = session["state"]
    if st["phase"] in ("passed", "failed") and st["result"] and not st["recorded"]:
        drill = runner.drill_of(session["items"][session["index"]])
        res = st["result"]
        st["recorded"] = True
        session["results"].append(
            {"skill": drill.skill, "kind": drill.kind, "passed": res["passed"] and not res["hinted"]})
        return drill.id, res["passed"], res["hinted"], res["safety"]
    return None


def available_ideas(notices: list[str] | None = None) -> dict:
    """The ideas that can be started: reviewed and with sound content. A damaged one is hidden
    and named in `notices`; an idea not reviewed yet is simply not shown as ready."""
    out = {}
    for key, problem in ideas.IMPORT_PROBLEMS.items():
        if notices is not None:
            notices.append(f"The idea '{key}' could not be loaded and is hidden.")
        print(f"The idea {key} could not be loaded: {problem}", file=sys.stderr)
    for idea in ideas.IDEAS:
        problems = ideas.validate(idea)
        if problems:
            if notices is not None:
                notices.append(f"The idea '{idea.key}' has a content problem and is hidden.")
            print(f"The idea {idea.key} is hidden: {problems[0]}", file=sys.stderr)
        elif idea.review is not None:
            out[idea.key] = idea
    return out


def create_app(store: Store, engine, username: str, state: TrainerState | None = None) -> Flask:
    state = state or TrainerState()
    if state.ideas is None:
        state.ideas = available_ideas(state.notices)
    guard = EngineGuard(engine, state.engine_factory)
    lock = threading.RLock()  # one request changes the session at a time
    app = Flask(__name__, static_folder="static", static_url_path="/static")

    @app.before_request
    def only_local():
        host = request.host.rsplit(":", 1)[0] if not request.host.endswith("]") else request.host
        if host not in ALLOWED_HOSTS:
            return jsonify(error="This page only answers on localhost."), 403
        if request.method == "POST" and not request.is_json:
            return jsonify(error="Send JSON."), 415

    @app.after_request
    def no_cache(response):
        if request.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    def today() -> date:
        return state.today()

    def todays_session() -> dict | None:
        saved = store.load_session()
        return saved if saved and saved.get("day") == today().isoformat() and "index" in saved else None

    def running_session() -> dict | None:
        """Today's session, or an earlier one still in progress (it crossed midnight)."""
        saved = store.load_session()
        if not saved or "index" not in saved:
            return None
        if saved.get("day") == today().isoformat() or not (saved["done"] or saved["stopped"]):
            return saved
        return None

    def work() -> iblock.Work:
        return iblock.Work.open(store, today(), state.rng, state.clock(), state.game_facts, state.ideas)

    with lock:  # T12: passed ideas whose games look no better than before become slipping
        slips = work()
        if iblock.apply_game_slips(slips):
            slips.commit(None)

    @app.get("/")
    def index():
        return send_from_directory(app.static_folder, "index.html")

    @app.get("/sheet")
    def sheet():
        return Response(render_sheet(state.records), mimetype="text/html")

    @app.get("/api/home")
    def home():
        day = today()
        saved = todays_session()
        if saved is None:
            session = {"state": "start", "index": 0, "total": None}
        else:
            kind = "done" if saved["done"] else "stopped" if saved["stopped"] else "resume"
            session = {"state": kind, "index": saved["index"] + 1, "total": len(saved["items"]),
                       "message": saved.get("message")}
        with lock:
            return jsonify(
                username=username, new_games=state.new_games, notices=state.notices,
                lessons=[asdict(lesson) for lesson in state.lessons], session=session,
                idea=iblock.home_card(work()),
                progress=_progress_json(state.progress),
                counts={
                    "due": len(store.due(day)), "skills": store.skill_results(7, day),
                    "safety": store.safety_stats(), "replay": store.replay_stats(),
                },
            )

    @app.post("/api/session")
    def start_session():
        day = today()
        with lock:
            saved = running_session()
            if saved is None or saved.get("day") != day.isoformat():
                session = _fresh_session(store, state, day, store.load_session())
                store.save_session(session)
            else:
                session = saved
                if session["stopped"]:
                    session["stopped"] = False
                    session["version"] += 1
                    store.save_session(session)
            return jsonify(_view_of(session, store, day, state.records))

    @app.get("/api/session")
    def current_session():
        with lock:
            session = running_session()
            if session is None:
                return jsonify(error="No session has been started today."), 404
            return jsonify(_view_of(session, store, today(), state.records))

    @app.post("/api/session/act")
    def act():
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return jsonify(error="Send a JSON object."), 400
        version, action, uci = body.get("version"), body.get("action"), body.get("uci")
        if (not isinstance(version, int) or isinstance(version, bool)
                or not isinstance(action, str) or not (uci is None or isinstance(uci, str))):
            return jsonify(error="Send version, action and optionally uci."), 400
        day = today()
        with lock:
            session = running_session()
            if session is None:
                return jsonify(error="No session has been started today."), 404
            if version != session["version"]:
                return jsonify(error="This page is out of date.",
                               view=_view_of(session, store, day, state.records)), 409
            try:
                updated = guard.run(lambda eng: _carry_out(eng, session, action, uci))
            except runner.ActionError as e:
                return jsonify(error=str(e), view=_view_of(session, store, day, state.records)), 400
            except (chess.engine.EngineError, OSError, EngineMissing):
                return jsonify(error="The chess engine stopped working. Try again."), 503
            pending = _pending_result(updated)
            if action == "skip":  # the miss is recorded, then the next item comes up
                _advance(updated)
            try:  # the result and the session reach the file together, or not at all
                if pending:
                    store.record_and_save(pending[0], day, pending[1], pending[2], pending[3], updated)
                else:
                    store.record_and_save(None, day, False, False, None, updated)
            except sqlite3.Error:  # the page adds "Nothing was changed." to server errors
                return jsonify(error="Your progress could not be saved."), 500
            return jsonify(_view_of(updated, store, day, state.records))

    # --- Idea mastery ---

    def idea_error(message: str, status: int = 400, block: dict | None = None):
        body = {"error": message}
        if block is not None:
            body["view"] = iblock.view(work(), block)
        return jsonify(body), status

    def todays_block() -> dict | None:
        saved = store.load_idea_block()
        return saved if saved and saved.get("day") == today().isoformat() else None

    @app.get("/api/ideas")
    def idea_map():
        with lock:
            w = work()
            rows = iblock.map_rows(w)
            safety = store.safety_stats()
            for row in rows:
                if row["key"] == "forcing_moves" and safety["answers"]:
                    row["evidence"]["second"] = (
                        f"In practice (not your games): safety questions {safety['correct']} of "
                        f"{safety['answers']} right")
            current, mode = iblock.current(w)
            return jsonify(ideas=rows, current=current, mode=mode, card=iblock.home_card(w))

    @app.post("/api/idea/block")
    def idea_block_start():
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return jsonify(error="Send a JSON object."), 400
        key = body.get("idea")
        if key is not None and not isinstance(key, str):
            return jsonify(error="Send the idea as text."), 400
        with lock:
            w = work()
            if key is not None:
                if key not in {i.key for i in ideas.IDEAS}:
                    return jsonify(error="There is no such idea."), 404
                if key not in w.ideas:
                    return jsonify(error="That idea is not ready yet."), 400
                if mastery_resting(w, key):
                    return jsonify(error="That idea is resting for now: play some games and come back to it."), 400
            block = iblock.begin(w, guard.engine, key)
            try:
                w.commit(block)
            except sqlite3.Error:
                return jsonify(error="Your progress could not be saved."), 500
            return jsonify(iblock.view(w, block))

    def mastery_resting(w, key: str) -> bool:
        return ideas.mastery.is_resting(w.state(key), w.today)

    @app.get("/api/idea/block")
    def idea_block_current():
        with lock:
            block = todays_block()
            if block is None:
                return jsonify(error="No idea block has been started today."), 404
            return jsonify(iblock.view(work(), block))

    @app.post("/api/idea/block/act")
    def idea_block_act():
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return jsonify(error="Send a JSON object."), 400
        version, action = body.get("version"), body.get("action")
        uci, option = body.get("uci"), body.get("option")
        if (not isinstance(version, int) or isinstance(version, bool) or not isinstance(action, str)
                or not (uci is None or isinstance(uci, str)) or not (option is None or isinstance(option, str))):
            return jsonify(error="Send version, action and optionally uci or option."), 400
        with lock:
            block = todays_block()
            if block is None:
                return jsonify(error="No idea block has been started today."), 404
            if version != block["version"]:
                return idea_error("This page is out of date.", 409, block)
            w = work()
            try:
                updated = guard.run(lambda eng: iblock.act(w, block, eng, action, uci, option))
            except iblock.ActionError as e:
                return idea_error(str(e), 400, block)
            except (chess.engine.EngineError, OSError, EngineMissing):
                return jsonify(error="The chess engine stopped working. Try again."), 503
            try:  # the result and the block reach the file together, or not at all
                w.commit(updated)
            except sqlite3.Error:
                return jsonify(error="Your progress could not be saved."), 500
            return jsonify(iblock.view(w, updated))

    @app.get("/api/idea/<key>/lesson/<way>")
    def idea_lesson(key: str, way: str):
        w_ideas = state.ideas
        idea = w_ideas.get(key)
        if idea is None:
            return jsonify(error="There is no such lesson."), 404
        if store.idea_state(key) is None:
            return jsonify(error="Start this idea first, then you can read its lessons."), 404
        if way not in {le.way for le in idea.lessons}:
            return jsonify(error="There is no such lesson."), 404
        try:
            pos, ply = int(request.args.get("pos", -1)), int(request.args.get("ply", 0))
            return jsonify(iblock.read_lesson_view(idea, way, pos, ply))
        except ValueError:
            return jsonify(error="That place in the lesson is not valid."), 400
        except iblock.ActionError as e:
            return jsonify(error=str(e)), 400

    @app.post("/api/idea/try")
    def idea_try():
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return jsonify(error="Send a JSON object."), 400
        fen, moves, uci = body.get("fen"), body.get("moves", []), body.get("uci")
        if (not isinstance(fen, str) or not isinstance(uci, str) or not isinstance(moves, list)
                or not all(isinstance(m, str) for m in moves)):
            return jsonify(error="Send fen, moves and uci."), 400
        with lock:
            try:
                return jsonify(guard.run(lambda eng: iblock.try_move(eng, fen, moves, uci)))
            except iblock.ActionError as e:
                return jsonify(error=str(e)), 400
            except (chess.engine.EngineError, OSError, EngineMissing):
                return jsonify(error="The chess engine stopped working. Try again."), 503

    return app


def _port_server(app: Flask, port: int):
    """A server on the first free port from `port` to `port + 9`."""
    import socket

    from werkzeug.serving import make_server

    for candidate in range(port, min(port + 10, 65536)):
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind(("127.0.0.1", candidate))  # werkzeug exits on a busy port, so bind here
            sock.listen(128)
            return make_server("127.0.0.1", candidate, app, threaded=True, fd=sock.fileno()), candidate
        except OSError:
            continue
        finally:
            sock.close()  # the server holds its own copy of the descriptor
    return None, None


def _skipped_text(count: int, what: str) -> str:
    return (f"{count} game could not be {what} and was skipped." if count == 1
            else f"{count} games could not be {what} and were skipped.")


def _print_urls(urls) -> None:
    for url in urls:
        print(f"  {url}")


def pending_rechecks(store: Store) -> list:
    """The stored drills the current rules have not checked yet (none when they all were)."""
    if store.get_meta("drill_rules") == str(DRILL_RULES):
        return []
    checked = set(json.loads(store.get_meta(f"drill_rules_checked_{DRILL_RULES}") or "[]"))
    return [d for d in store.all_drills() if needs_recheck(d) and d.id not in checked]


def recheck_stored_drills(store: Store, engine, progress=None, helpers=()) -> int:
    """Check stored drills against the current rules once; drop the ones that break them.

    Returns how many were dropped, counting those of an earlier, interrupted run. Does nothing
    when this version of the rules was checked. A drill the saved session is still on is
    retired, not deleted, so its answer can be recorded; the places the session has not
    reached yet lose every dropped drill. `helpers` are more engines that check other drills
    at the same time; each engine does one drill at a time.
    """
    if store.get_meta("drill_rules") == str(DRILL_RULES):
        return 0
    key = f"drill_rules_checked_{DRILL_RULES}"  # drills already found fine, so an interrupted check resumes
    checked = set(json.loads(store.get_meta(key) or "[]"))
    todo = pending_rechecks(store)
    saved = store.load_session()
    held = {i["drill"]["id"] for i in saved["items"][saved["index"]:]} if (
        saved and not saved.get("done") and "index" in saved) else set()
    dropped_key = f"drill_rules_dropped_{DRILL_RULES}"  # the count so far, kept for a resumed check
    dropped = int(store.get_meta(dropped_key) or 0)
    idle: queue.Queue = queue.Queue()
    for e in (engine, *helpers):
        idle.put(e)

    def check(drill) -> bool:
        e = idle.get()
        try:
            return still_valid(e, drill)
        finally:
            idle.put(e)

    pool = ThreadPoolExecutor(max_workers=idle.qsize())
    try:
        futures = [pool.submit(check, d) for d in todo]  # the store is only touched in this thread
        for i, (drill, future) in enumerate(zip(todo, futures), start=1):
            if progress:
                progress(i, len(todo))
            if future.result():
                checked.add(drill.id)
            else:
                store.drop_drill(drill.id, keep_row=drill.id in held)
                dropped += 1
                store.set_meta(dropped_key, str(dropped))
            if i % 20 == 0:
                store.set_meta(key, json.dumps(sorted(checked)))
    except BaseException:  # the caller closes the engines, which ends the checks still running
        pool.shutdown(wait=False, cancel_futures=True)
        raise
    finally:
        store.set_meta(key, json.dumps(sorted(checked)))  # a stop keeps every drill found fine
    pool.shutdown()
    if todo and progress:
        print()
    drop_from_saved_session(store)
    store.set_meta("drill_rules", str(DRILL_RULES))  # not set when interrupted: the next run resumes
    if dropped:
        print(f"Removed {dropped} saved practice position{'s' if dropped != 1 else ''} "
              "that could teach the wrong lesson.")
    return dropped


def _quit_all(engines) -> None:
    from src.engine import close_engines

    close_engines(engines)


def run_trainer(username: str, port: int = 8765, depth: int = 12) -> int:
    """Sync games, scan them, make drills and serve the trainer. Returns an exit code."""
    if not 1 <= port <= 65535:
        print(f"The port must be from 1 to 65535, not {port}.", file=sys.stderr)
        return 1

    from src.archive import NoSuchPlayer, sync_games
    from src.engine import MAX_WORKERS, EngineMissing, _open_engine, analyze_games, open_into
    from src.trainer.drills import make_drills
    from src.trainer.progress import measure
    from src.trainer.session import lessons

    try:
        synced = sync_games(username, DATA_DIR)
    except (NoSuchPlayer, ValueError) as e:
        print(e, file=sys.stderr)
        return 1
    except KeyboardInterrupt:  # nothing is saved until the download is over
        print("\nStopped while downloading games. Run it again to start the download over.")
        return 0
    notices = []
    if synced.offline:
        notices.append("Could not reach Chess.com, so your saved games are used.")
    if synced.skipped:
        notices.append(_skipped_text(len(synced.skipped), "read"))
    for line in notices:
        print(line)
    _print_urls(synced.skipped)

    def progress(current, total, cached=False):
        print(f"\r  Scanning games: {current}/{total}", end="", flush=True)

    try:
        store = Store(Path(DATA_DIR) / "trainer.db")
    except StoreError as e:
        print(e, file=sys.stderr)
        return 1

    skipped: list[str] = []
    main_engine: list = []
    try:
        analyses = analyze_games(synced.games, depth=depth, progress_callback=progress,
                                 skipped=skipped)
        print()
        if skipped:
            notices.append(_skipped_text(len(skipped), "analysed"))
            print(notices[-1])
            _print_urls(skipped)
        open_into(main_engine)
        engine = main_engine[0]
    except KeyboardInterrupt:  # each scanned game is cached as it finishes
        print("\nStopped. Games already scanned are saved.")
        store.close()
        _quit_all(main_engine)
        return 0
    except EngineMissing as e:
        print(e, file=sys.stderr)
        store.close()
        return 1

    server = None
    try:
        helpers: list = []
        try:
            seen = store.games_seen()
            fresh = [g for g in synced.games if g.url not in seen]
            try:
                # one set of helper engines for both jobs, opened one at a time so that a
                # stop in the middle closes the ones already open
                to_scan = openings.unscanned(store, synced.games, username)
                for _ in range(min(MAX_WORKERS, os.cpu_count() or 1,
                                   max(len(fresh), len(pending_rechecks(store)), len(to_scan))) - 1):
                    open_into(helpers)
                recheck_stored_drills(store, engine, progress=lambda i, n: print(
                    f"\r  Checking saved practice positions: {i}/{n}", end="", flush=True),
                    helpers=helpers)
                if fresh:
                    made = 0

                    def save_game(game, drills):  # each game is saved as it finishes, so a stop keeps it
                        nonlocal made
                        store.add_drills(drills)
                        store.mark_games_seen([game.url])
                        made += 1
                        print(f"\r  Making practice positions: {made}/{len(fresh)}", end="", flush=True)

                    print(f"Making practice positions from {len(fresh)} games...")
                    make_drills(fresh, analyses, username, engine, extra_engines=helpers,
                                on_game=save_game)
                    print()
                if to_scan:  # opening positions: every game the first time, then only new ones
                    print(f"Finding opening positions in {len(to_scan)} games...")
                    found = openings.scan_games(
                        store, engine, synced.games, analyses, username, extra_engines=helpers,
                        progress=lambda i, n: print(f"\r  Opening positions: {i}/{n}", end="", flush=True))
                    print()
                    if found.skipped:
                        notices.append(_skipped_text(len(found.skipped), "scanned for openings"))
                        print(notices[-1])
                        _print_urls(found.skipped)
            except BaseException:  # closing the engines cuts off work still being done
                logging.getLogger("asyncio").setLevel(logging.CRITICAL)  # and asyncio would report each
                raise
            finally:  # closing them also ends games still being made after a stop
                _quit_all(helpers)
        except KeyboardInterrupt:  # finished games and checks are saved
            print("\nStopped. Work already done is saved; run it again to carry on.")
            return 0
        today = date.today()
        drills = store.due(today) + store.unseen("find") + store.unseen("finish")
        from src.trainer.ideas.evidence import game_facts

        trainer = TrainerState(
            game_facts=game_facts(synced.games, analyses, username),
            lessons=lessons(drills, analyses, synced.games, username),
            progress=measure(synced.games, analyses, username),
            new_games=len(synced.new_urls), notices=notices, engine_factory=_open_engine,
            records={key: openings.record(key, synced.games, username) for key in CARDS},
        )
        app = create_app(store, engine, username, trainer)
        server, bound = _port_server(app, port)
        if server is None:
            print(f"No free port from {port} to {port + 9}.", file=sys.stderr)
            return 1
        print(f"Open http://localhost:{bound}")
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        if server:
            server.server_close()
        store.close()
        _quit_all([engine])
    return 0
