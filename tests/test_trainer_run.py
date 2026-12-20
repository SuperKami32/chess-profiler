"""run_trainer and the port search."""

import os
import socket
import sqlite3
import sys
from datetime import date
from types import SimpleNamespace

import pytest
from flask import Flask

from src.trainer import app as app_module


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def test_busy_port_tries_the_next_one():
    port = free_port()
    blocker = socket.socket()
    blocker.bind(("127.0.0.1", port))
    blocker.listen()
    try:
        server, bound = app_module._port_server(Flask("t"), port)
        assert server is not None and bound != port and port < bound <= port + 9
        server.server_close()
    finally:
        blocker.close()


def test_port_search_stops_at_65535():
    blocker = socket.socket()
    try:
        blocker.bind(("127.0.0.1", 65535))
    except OSError:
        pytest.skip("port 65535 is in use")
    blocker.listen()
    try:
        assert app_module._port_server(Flask("t"), 65535) == (None, None)
    finally:
        blocker.close()


@pytest.mark.parametrize("port", [0, -1, 70000])
def test_out_of_range_port_is_refused(port, capsys):
    assert app_module.run_trainer("tester", port=port) == 1
    assert "port" in capsys.readouterr().err.lower()


def test_unopenable_database_exits_cleanly_without_starting_the_engine(tmp_path, monkeypatch, capsys):
    import src.archive
    import src.engine

    db = sqlite3.connect(tmp_path / "trainer.db")
    db.execute("PRAGMA user_version=99")
    db.close()
    monkeypatch.setattr(app_module, "DATA_DIR", str(tmp_path))
    monkeypatch.setattr(src.archive, "sync_games", lambda *a, **k: SimpleNamespace(
        offline=False, skipped=[], games=[], new_urls=[]))
    monkeypatch.setattr(src.engine, "analyze_games", lambda *a, **k: {})
    opened = []
    monkeypatch.setattr(src.engine, "_open_engine", lambda: opened.append(1))
    assert app_module.run_trainer("tester") == 1
    assert capsys.readouterr().err.strip()
    assert not opened


def _stub_run(monkeypatch, tmp_path, *, skipped=(), unreadable=(), analyze=None):
    """Make run_trainer reach the scan without network or engine; returns the closed-store log."""
    import src.archive
    import src.engine

    monkeypatch.setattr(app_module, "DATA_DIR", str(tmp_path))
    monkeypatch.setattr(src.archive, "sync_games", lambda *a, **k: SimpleNamespace(
        offline=False, skipped=list(skipped), games=[], new_urls=[]))

    def fake_analyze(games, depth=12, progress_callback=None, workers=None, skipped=None):
        if analyze:
            analyze()
        skipped.extend(unreadable)
        return []
    monkeypatch.setattr(src.engine, "analyze_games", fake_analyze)

    def no_engine():
        raise src.engine.EngineMissing
    monkeypatch.setattr(src.engine, "_open_engine", no_engine)
    closed = []
    real_close = app_module.Store.close
    monkeypatch.setattr(app_module.Store, "close", lambda self: (closed.append(1), real_close(self)))
    return closed


def test_skipped_games_are_listed_with_their_urls(tmp_path, monkeypatch, capsys):
    _stub_run(monkeypatch, tmp_path, skipped=["https://x/111"],
              unreadable=["https://x/222", "https://x/333"])
    app_module.run_trainer("tester")
    out = capsys.readouterr().out
    assert "1 game could not be read and was skipped" in out and "https://x/111" in out
    assert "2 games could not be analysed and were skipped" in out
    assert "https://x/222" in out and "https://x/333" in out


def test_ctrl_c_during_the_scan_stops_cleanly(tmp_path, monkeypatch, capsys):
    def interrupt():
        raise KeyboardInterrupt
    closed = _stub_run(monkeypatch, tmp_path, analyze=interrupt)
    assert app_module.run_trainer("tester") == 0
    out = capsys.readouterr().out
    assert "Stopped. Games already scanned are saved." in out
    assert closed  # the database was closed


def test_ctrl_c_while_downloading_games_stops_cleanly(tmp_path, monkeypatch, capsys):
    import src.archive

    def interrupt(*a, **k):
        raise KeyboardInterrupt
    monkeypatch.setattr(app_module, "DATA_DIR", str(tmp_path))
    monkeypatch.setattr(src.archive, "sync_games", interrupt)
    assert app_module.run_trainer("tester") == 0
    out = capsys.readouterr()
    assert "Stopped" in out.out and "download" in out.out
    assert "Traceback" not in out.err + out.out


@pytest.mark.engine
def test_scan_engines_do_not_get_the_terminals_ctrl_c():
    import os

    from src.engine import _open_engine

    engine = _open_engine()
    try:
        assert os.getpgid(engine.protocol.transport.get_pid()) != os.getpgid(0)
    finally:
        engine.quit()


def test_a_dropped_drill_that_the_saved_session_holds_is_kept_out_of_use_not_deleted(
        tmp_path, monkeypatch):
    from dataclasses import asdict

    from src.trainer import runner
    from src.trainer.store import Store
    from tests.trainer_helpers import make_drill

    store = Store(tmp_path / "t.db")
    keep = make_drill("6k1/5ppp/8/8/8/8/5PPP/R5K1 w - - 0 1", "a1a8", mate_in=1)
    held = make_drill("4k3/8/8/3q4/8/8/8/3QK3 w - - 0 1", "d1d5", point="win_piece")
    other = make_drill("4k3/8/8/3q4/8/8/8/3QK3 w - - 0 2", "d1d5", point="win_piece")
    store.add_drills([keep, held, other])
    items = [{"stage": "main", "safety": False, "drill": asdict(d)} for d in (held, keep, other)]
    store.save_session({"day": "2026-12-20", "items": items, "index": 0, "version": 1,
                        "results": [], "stopped": False, "done": False,
                        "state": runner.new_state(items[0])})
    monkeypatch.setattr(app_module, "still_valid", lambda engine, d: False)
    assert app_module.recheck_stored_drills(store, None) == 2
    assert [d.id for d in store.all_drills()] == [keep.id]  # neither is handed out again
    assert [d.id for d in store.unseen("find")] == [keep.id]
    session = store.load_session()  # the item it is on stays; the dropped one ahead is gone
    assert [i["drill"]["id"] for i in session["items"]] == [held.id, keep.id]
    assert session["version"] == 2
    store.record_and_save(held.id, date(2026, 12, 20), True, False, None, session)
    assert store.due(date(2027, 1, 30)) == []  # answering it does not bring it back
    store.close()


def test_stored_drills_that_break_the_rules_are_removed_once(tmp_path, monkeypatch):
    from src.trainer.store import Store
    from tests.trainer_helpers import make_drill

    store = Store(tmp_path / "t.db")
    keep = make_drill("6k1/5ppp/8/8/8/8/5PPP/R5K1 w - - 0 1", "a1a8", mate_in=1)
    bad = make_drill("4k3/8/8/3q4/8/8/8/3QK3 w - - 0 1", "d1d5", point="win_piece")
    store.add_drills([keep, bad])
    seen = []
    monkeypatch.setattr(app_module, "still_valid", lambda engine, d: seen.append(d.id) or False)
    assert app_module.recheck_stored_drills(store, None) == 1
    assert [d.id for d in store.all_drills()] == [keep.id]
    assert store.get_meta("drill_rules") == str(app_module.DRILL_RULES)
    assert app_module.recheck_stored_drills(store, None) == 0  # already done: no search
    assert seen == [bad.id]  # a mate drill cannot break the rules, so it is not searched again
    store.close()


def test_an_interrupted_recheck_resumes_where_it_stopped(tmp_path, monkeypatch):
    from src.trainer.store import Store
    from tests.trainer_helpers import make_drill

    store = Store(tmp_path / "t.db")
    drills = [make_drill(f"4k3/8/8/3q4/8/8/8/3QK3 w - - 0 {n}", "d1d5", point="win_piece")
              for n in range(1, 31)]
    store.add_drills(drills)
    seen = []

    def check(engine, drill):
        seen.append(drill.id)
        if len(seen) == 25:
            raise KeyboardInterrupt
        return True
    monkeypatch.setattr(app_module, "still_valid", check)
    with pytest.raises(KeyboardInterrupt):
        app_module.recheck_stored_drills(store, None)
    assert store.get_meta("drill_rules") is None
    seen.clear()
    monkeypatch.setattr(app_module, "still_valid", lambda engine, d: seen.append(d.id) or True)
    app_module.recheck_stored_drills(store, None)
    assert len(seen) < 30 and store.get_meta("drill_rules") == str(app_module.DRILL_RULES)
    store.close()


# --- Making practice positions: game by game, with a count, and a stop that keeps the work ---

def _stub_making(monkeypatch, tmp_path, urls, make):
    """run_trainer up to the practice positions, with fake games, engines and drill making."""
    import src.archive
    import src.engine
    import src.trainer.drills

    # player_color None: the openings step has nothing to scan in these stand-in games
    games = [SimpleNamespace(url=u, player_color=lambda name: None) for u in urls]
    monkeypatch.setattr(app_module, "DATA_DIR", str(tmp_path))
    monkeypatch.setattr(src.archive, "sync_games", lambda *a, **k: SimpleNamespace(
        offline=False, skipped=[], games=games, new_urls=[]))
    monkeypatch.setattr(src.engine, "analyze_games", lambda *a, **k: [])
    opened, quit_ = [], []

    class FakeEngine:
        def __init__(self):
            opened.append(self)

        def quit(self):
            quit_.append(self)
    monkeypatch.setattr(src.engine, "_open_engine", FakeEngine)
    monkeypatch.setattr(src.trainer.drills, "make_drills", make)
    return opened, quit_


def _one_drill(n):
    from tests.trainer_helpers import make_drill
    return make_drill(f"4k3/8/8/3q4/8/8/8/3QK3 w - - 0 {n}", "d1d5")


def test_ctrl_c_while_making_practice_positions_keeps_the_finished_games(
        tmp_path, monkeypatch, capsys):
    from src.trainer.store import Store

    urls = [f"https://x/{n}" for n in range(5)]

    def make(games, analyses, username, engine, extra_engines=(), on_game=None):
        for n, game in enumerate(games):
            if n == 2:
                raise KeyboardInterrupt
            on_game(game, [_one_drill(n + 1)])
    opened, quit_ = _stub_making(monkeypatch, tmp_path, urls, make)
    assert app_module.run_trainer("tester") == 0
    out = capsys.readouterr()
    assert "Making practice positions: 1/5" in out.out and "Making practice positions: 2/5" in out.out
    assert "Stopped" in out.out and "Traceback" not in out.err + out.out
    assert len(quit_) == len(opened)  # every engine was closed
    store = Store(tmp_path / "trainer.db")
    assert store.games_seen() == set(urls[:2]) and len(store.all_drills()) == 2
    store.close()

    handed = []

    def resumed(games, analyses, username, engine, extra_engines=(), on_game=None):
        handed.extend(g.url for g in games)
        raise KeyboardInterrupt
    monkeypatch.setattr(sys.modules["src.trainer.drills"], "make_drills", resumed)
    assert app_module.run_trainer("tester") == 0
    assert handed == urls[2:]  # the saved games are not made again


def test_the_first_start_shares_the_games_between_engines(tmp_path, monkeypatch):
    seen = {}

    def make(games, analyses, username, engine, extra_engines=(), on_game=None):
        seen["engines"] = 1 + len(extra_engines)
        raise KeyboardInterrupt
    opened, quit_ = _stub_making(monkeypatch, tmp_path, [f"https://x/{n}" for n in range(40)], make)
    app_module.run_trainer("tester")
    assert 1 < seen["engines"] <= 8 or os.cpu_count() == 1
    assert len(quit_) == len(opened)


# --- The recheck of stored drills, stopped and started again ---

def _session_over(drills, index=0):
    from dataclasses import asdict

    from src.trainer import runner

    items = [{"stage": "main", "safety": False, "drill": asdict(d)} for d in drills]
    return {"day": "2026-12-20", "items": items, "index": index, "version": 1, "results": [],
            "stopped": False, "done": False, "state": runner.new_state(items[index])}


def test_drills_dropped_before_an_interruption_leave_the_saved_session(tmp_path, monkeypatch, capsys):
    from src.trainer.store import Store
    from tests.trainer_helpers import make_drill

    store = Store(tmp_path / "t.db")
    drills = [make_drill(f"4k3/8/8/3q4/8/8/8/3QK3 w - - 0 {n}", "d1d5", point="win_piece")
              for n in range(1, 7)]
    store.add_drills(drills)
    store.save_session(_session_over(drills))
    bad = {drills[1].id, drills[2].id, drills[4].id}
    calls = []

    def check(engine, drill):
        calls.append(drill.id)
        if len(calls) == 4:
            raise KeyboardInterrupt  # after the first two bad ones were dropped
        return drill.id not in bad
    monkeypatch.setattr(app_module, "still_valid", check)
    with pytest.raises(KeyboardInterrupt):
        app_module.recheck_stored_drills(store, None)
    monkeypatch.setattr(app_module, "still_valid", lambda engine, d: d.id not in bad)
    assert app_module.recheck_stored_drills(store, None) == 3
    assert "Removed 3 " in capsys.readouterr().out  # the whole check, not only this run
    ahead = [i["drill"]["id"] for i in store.load_session()["items"]]
    assert ahead == [drills[0].id, drills[3].id, drills[5].id]
    store.close()


@pytest.mark.parametrize("flags", [[], ["--prep", "rival"]])
def test_ctrl_c_while_the_old_commands_download_games_stops_cleanly(monkeypatch, capsys, flags):
    from src import cli, prep

    def interrupt(*a, **k):
        raise KeyboardInterrupt
    monkeypatch.setattr(cli, "get_all_games", interrupt)
    monkeypatch.setattr(prep, "get_all_games", interrupt)
    monkeypatch.setattr(sys, "argv", ["chess-profiler", "tester", *flags])
    cli.main()  # returns without a traceback
    out = capsys.readouterr()
    assert "Stopped" in out.out and "download" in out.out and "Traceback" not in out.err


# --- Engines opened one by one, so a stop closes the ones already open ---

def test_ctrl_c_while_the_helper_engines_open_closes_the_ones_already_open(tmp_path, monkeypatch, capsys):
    import src.engine

    urls = [f"https://x/{n}" for n in range(40)]
    opened, quit_ = _stub_making(monkeypatch, tmp_path, urls, lambda *a, **k: [])
    original = src.engine._open_engine

    def third_fails():
        if len(opened) == 2:
            raise KeyboardInterrupt
        return original()
    monkeypatch.setattr(src.engine, "_open_engine", third_fails)
    assert app_module.run_trainer("tester") == 0
    out = capsys.readouterr()
    assert "Stopped" in out.out and "Traceback" not in out.err + out.out
    assert len(opened) == 2 and len(quit_) == 2  # nothing is left running


def test_an_interrupt_during_an_engine_start_still_hands_the_engine_over(monkeypatch):
    import signal

    import src.engine

    def slow_open():
        os.kill(os.getpid(), signal.SIGINT)  # arrives while the engine is starting
        return "engine"
    monkeypatch.setattr(src.engine, "_open_engine", slow_open)
    engines = []
    with pytest.raises(KeyboardInterrupt):
        src.engine.open_into(engines)
    assert engines == ["engine"]  # the caller can close it
    assert signal.getsignal(signal.SIGINT) is signal.default_int_handler  # and ^C works again


def test_the_recheck_shares_the_drills_between_engines(tmp_path, monkeypatch):
    import time

    from src.trainer.store import Store
    from tests.trainer_helpers import make_drill

    store = Store(tmp_path / "t.db")
    store.add_drills([make_drill(f"4k3/8/8/3q4/8/8/8/3QK3 w - - 0 {n}", "d1d5", point="win_piece")
                      for n in range(1, 13)])
    used = set()

    def check(engine, drill):
        used.add(engine)
        time.sleep(0.02)
        return True
    monkeypatch.setattr(app_module, "still_valid", check)
    app_module.recheck_stored_drills(store, "main", helpers=["a", "b", "c"])
    assert len(used) > 1 and used <= {"main", "a", "b", "c"}
    store.close()


def test_the_recheck_saves_its_progress_whatever_the_drill_at_a_multiple_of_20_was(
        tmp_path, monkeypatch):
    from src.trainer.store import Store
    from tests.trainer_helpers import make_drill

    store = Store(tmp_path / "t.db")
    drills = [make_drill(f"4k3/8/8/3q4/8/8/8/3QK3 w - - 0 {n}", "d1d5", point="win_piece")
              for n in range(1, 31)]
    store.add_drills(drills)
    order = [d.id for d in store.all_drills() if app_module.needs_recheck(d)]
    calls = []

    def check(engine, drill):
        calls.append(drill.id)
        if len(calls) == 25:
            raise KeyboardInterrupt
        return len(calls) != 20  # the 20th is dropped
    monkeypatch.setattr(app_module, "still_valid", check)
    with pytest.raises(KeyboardInterrupt):
        app_module.recheck_stored_drills(store, None)
    seen = []
    monkeypatch.setattr(app_module, "still_valid", lambda engine, d: seen.append(d.id) or True)
    app_module.recheck_stored_drills(store, None)
    assert seen == order[24:]  # drills 1 to 24 are not searched again
    store.close()


def test_an_interrupted_recheck_keeps_what_it_had_checked_before_the_next_multiple_of_20(
        tmp_path, monkeypatch):
    from src.trainer.store import Store
    from tests.trainer_helpers import make_drill

    store = Store(tmp_path / "t.db")
    store.add_drills([make_drill(f"4k3/8/8/3q4/8/8/8/3QK3 w - - 0 {n}", "d1d5", point="win_piece")
                      for n in range(1, 11)])
    todo = [d.id for d in store.all_drills()]
    calls = []

    def check(engine, drill):
        calls.append(drill.id)
        if len(calls) == 7:
            raise KeyboardInterrupt
        return True
    monkeypatch.setattr(app_module, "still_valid", check)
    with pytest.raises(KeyboardInterrupt):
        app_module.recheck_stored_drills(store, None)
    seen = []
    monkeypatch.setattr(app_module, "still_valid", lambda engine, d: seen.append(d.id) or True)
    app_module.recheck_stored_drills(store, None)
    assert seen == todo[6:]
    store.close()


def test_a_retired_basic_mate_stays_in_the_saved_session_after_a_recheck(tmp_path, monkeypatch):
    from src.trainer.drills import BASIC_MATES
    from src.trainer.store import Store
    from tests.trainer_helpers import make_drill

    store = Store(tmp_path / "t.db")
    find = make_drill("4k3/8/8/3q4/8/8/8/3QK3 w - - 0 1", "d1d5", point="win_piece")
    store.add_drills([find])
    store.save_session(_session_over([find, BASIC_MATES[0]]))
    monkeypatch.setattr(app_module, "still_valid", lambda engine, d: True)
    assert app_module.recheck_stored_drills(store, None) == 0
    assert [i["drill"]["id"] for i in store.load_session()["items"]] == [find.id, BASIC_MATES[0].id]
    store.close()
