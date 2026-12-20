"""Tests for session building and the lesson list, on a real store with made-up drills."""

import random
from dataclasses import asdict, replace
from datetime import date, timedelta

import pytest

from src.trainer.drills import BASIC_MATES, Drill
from src.trainer.session import OPENING_ITEMS, SESSION_SIZE, build_session, lessons
from src.trainer.store import Store
from tests.trainer_helpers import make_game, pgn_from_fen

DAY = date(2026, 12, 19)
FEN = "6k1/5ppp/8/8/8/8/5PPP/R5K1 w - - 0 1"


_POSITIONS: dict[str, int] = {}


def position(key):
    """A distinct legal position per key: white pawns on ranks 3 and 4 spelled by a bit pattern."""
    n = _POSITIONS.setdefault(key, len(_POSITIONS) + 1)

    def rank(bits):
        out, gap = "", 0
        for file in range(8):
            if bits >> file & 1:
                out += (str(gap) if gap else "") + "P"
                gap = 0
            else:
                gap += 1
        return out + (str(gap) if gap else "")

    return f"6k1/5ppp/8/8/{rank(n & 255)}/{rank(n >> 8 & 255)}/5PPP/R5K1 w - - 0 1"


def drill(n, kind="find", skill="see", point="mate", day="2026-12-01", url=None, fen=None):
    return Drill(
        id=f"{kind}{n}", skill=skill, kind=kind, fen=fen or position(f"{kind}{n}"), color="white",
        best_uci="a1a8",
        best_line=["a1a8"], played_uci="g1f1", mate_in=1 if point == "mate" else None,
        point=point, game_url=url or f"https://chess.com/game/{n}", game_date=day,
        move_number=20,
    )


@pytest.fixture
def store(tmp_path):
    s = Store(tmp_path / "trainer.db")
    yield s
    s.close()


def full_pool(store):
    """Plenty of everything, all new."""
    store.add_drills(
        [drill(i, point="mate", day=f"2026-12-{i + 1:02d}") for i in range(3)]       # warm-ups
        + [drill(10 + i, point="win_piece", day=f"2026-11-{i + 1:02d}") for i in range(6)]
        + [drill(i, "quiet", point="none") for i in range(4)]
        + [drill(i, "replay", point="win_piece") for i in range(3)]
        + [drill(i, "finish", skill="convert", point="mate") for i in range(3)]
    )


def kinds(session, stage=None):
    return [i["drill"]["kind"] for i in session["items"] if stage in (None, i["stage"])]


def ids(session, stage):
    return [i["drill"]["id"] for i in session["items"] if i["stage"] == stage]


def test_full_session_without_opening_drills_is_ten_items_in_order(store):
    full_pool(store)
    s = build_session(store, DAY, random.Random(1))
    assert SESSION_SIZE == 12 and OPENING_ITEMS == 2
    assert len(s["items"]) == SESSION_SIZE - OPENING_ITEMS == s["size"] == 10
    assert [i["stage"] for i in s["items"]] == ["warmup"] * 3 + ["main"] * 6 + ["finish"]
    assert s["message"] is None
    assert kinds(s, "warmup") == ["find"] * 3
    assert all(i["drill"]["point"] == "mate" for i in s["items"][:3])
    assert sorted(kinds(s, "main")) == ["find"] * 3 + ["quiet"] * 2 + ["replay"]
    assert kinds(s, "finish") in (["finish"], ["basic"])
    assert len({i["drill"]["id"] for i in s["items"]}) == 10


def test_session_is_json_ready(store):
    full_pool(store)
    s = build_session(store, DAY, random.Random(1))
    store.save_session(s)
    assert store.load_session() == s


def test_due_first_but_two_critical_places_stay_for_new(store):
    store.add_drills([drill(i, point="mate") for i in range(3)])  # warm-ups
    due = [drill(10 + i, point="win_piece", day="2026-10-01") for i in range(4)]
    new = [drill(20 + i, point="win_piece", day=f"2026-12-{i + 1:02d}") for i in range(4)]
    store.add_drills(due + new)
    for d in due:
        store.record(d.id, DAY - timedelta(days=10), passed=False, hinted=False, safety=None)
    s = build_session(store, DAY, random.Random(2))
    critical = [i["drill"]["id"] for i in s["items"] if i["stage"] == "main" and i["drill"]["kind"] == "find"]
    assert len(critical) == 3
    assert sum(c.startswith("find1") for c in critical) == 1   # one due place
    assert {"find23", "find22"} <= set(critical)               # newest two new drills


def test_all_due_when_nothing_is_new(store):
    due = [drill(i, point="win_piece") for i in range(5)]
    store.add_drills(due)
    for d in due:
        store.record(d.id, DAY - timedelta(days=10), passed=False, hinted=False, safety=None)
    s = build_session(store, DAY, random.Random(2))
    assert kinds(s, "main").count("find") == 3


def test_main_order_is_shuffled(store):
    full_pool(store)
    orders = {tuple(ids(build_session(store, DAY, random.Random(seed)), "main")) for seed in range(12)}
    assert len(orders) > 1
    assert len({frozenset(o) for o in orders}) == 1  # same items every time


def test_short_of_drills_gives_fewer_items_and_a_message(store):
    store.add_drills([drill(1), drill(2, point="win_piece")])
    s = build_session(store, DAY, random.Random(3))
    assert 1 < len(s["items"]) < SESSION_SIZE
    assert str(len(s["items"])) in s["message"]
    assert "new games add more" in s["message"].lower()
    assert kinds(s, "finish") == ["basic"]


def test_no_drills_still_gives_basic_mates(store):
    s = build_session(store, DAY, random.Random(4))
    assert s["items"] and set(kinds(s)) == {"basic"}
    assert len({i["drill"]["id"] for i in s["items"]}) == len(s["items"])
    assert s["message"]
    basic_ids = {b.id for b in BASIC_MATES}
    assert {i["drill"]["id"] for i in s["items"]} <= basic_ids
    store.record(s["items"][0]["drill"]["id"], DAY, passed=True, hinted=False, safety=None)  # known to the store


def test_basic_and_own_finishes_alternate(store):
    full_pool(store)
    seen = []
    for seed in range(4):
        s = build_session(store, DAY, random.Random(seed))
        store.save_session(s)
        seen.append(kinds(s, "finish")[0])
    assert seen[0] != seen[1] and seen[1] != seen[2] and seen[2] != seen[3]
    assert set(seen) == {"finish", "basic"}


def test_only_basic_finishes_when_no_own_finish(store):
    store.add_drills([drill(1), drill(2, point="win_piece")])
    for seed in range(3):
        s = build_session(store, DAY, random.Random(seed))
        store.save_session(s)
        assert kinds(s, "finish") == ["basic"]


def safety_flags(session):
    return [i["safety"] for i in session["items"]]


def test_safety_check_every_second_critical_or_quiet_main_item(store):
    full_pool(store)
    s = build_session(store, DAY, random.Random(5))
    main = [i for i in s["items"] if i["stage"] == "main"]
    flags = [i["safety"] for i in main if i["drill"]["kind"] in ("find", "quiet")]
    assert flags == [True, False, True, False, True]
    assert not any(i["safety"] for i in s["items"] if i["stage"] != "main")
    assert not any(i["safety"] for i in main if i["drill"]["kind"] == "replay")


def big_pool(store):
    """Enough new drills for many sessions."""
    store.add_drills(
        [drill(i, point="mate" if i % 2 else "win_piece", day=f"2026-11-{i % 28 + 1:02d}")
         for i in range(80)]
        + [drill(i, "quiet", point="none") for i in range(30)]
        + [drill(i, "replay", point="win_piece") for i in range(10)]
    )


def play_sessions(store, count):
    """Build, save and finish sessions in a row (no safety answers recorded).

    Returns (eligible critical or quiet items, safety questions asked) over all sessions.
    """
    eligible = asked = 0
    for k in range(count):
        s = build_session(store, DAY, random.Random(k))
        store.save_session(s)
        for i in s["items"]:
            if i["stage"] == "main" and i["drill"]["kind"] in ("find", "quiet"):
                eligible += 1
                asked += i["safety"]
            if i["drill"]["kind"] != "basic":
                store.record(i["drill"]["id"], DAY, passed=True, hinted=False, safety=None)
    return eligible, asked


@pytest.mark.parametrize("answers, correct, gap", [
    (10, 8, 4), (9, 9, 2), (10, 7, 2), (20, 16, 8), (25, 25, 8), (26, 26, 8), (27, 27, 8), (20, 15, 2),
])
def test_safety_check_gets_rarer_as_answers_improve_and_never_stops(store, answers, correct, gap):
    big_pool(store)
    store.add_drills([drill(99)])
    for n in range(answers):
        store.record("find99", DAY, passed=True, hinted=False, safety={"answer_correct": n < correct})
    eligible, asked = play_sessions(store, 8)
    assert eligible == 40
    assert asked == -(-eligible // gap)  # every gap-th eligible item, counted across sessions


def test_safety_check_keeps_going_in_short_sessions(store):
    # gap 4 with only two eligible items per session used to ask nothing in half the sessions
    store.add_drills([drill(i, point="win_piece") for i in range(24)])
    for n in range(10):
        store.record("find0", DAY, passed=True, hinted=False, safety={"answer_correct": True})
    asked = 0
    for k in range(10):
        s = build_session(store, DAY, random.Random(k))
        store.save_session(s)
        asked += sum(i["safety"] for i in s["items"])
        for i in s["items"]:
            if i["drill"]["kind"] != "basic":
                store.record(i["drill"]["id"], DAY, passed=True, hinted=False, safety=None)
    assert asked >= 2


# Lessons

def game_with(url, pgn=None, color="white"):
    return make_game(pgn or pgn_from_fen(FEN, "a1a8"), owner_color=color, url=url)


def test_lessons_newest_first_at_most_three_with_titles(store):
    ds = [
        drill(1, point="win_piece", day="2026-12-05", url="u1"),
        drill(2, skill="safe", point="save_piece", day="2026-12-18", url="u2"),
        drill(3, "finish", skill="convert", day="2026-12-19", url="u3"),
        drill(4, "quiet", point="none", day="2026-12-20", url="u4"),   # not a weakness
        drill(5, "basic", skill="convert", day="", url=""),
    ]
    got = lessons(ds, [], [game_with(d.game_url) for d in ds], "superkami32")
    assert [l.skill for l in got] == ["convert", "safe", "see"]
    assert [l.title for l in got] == ["Finish the win", "Keep pieces safe", "Look at every check and capture"]
    assert "Dec 19" in got[0].detail and "move 20" in got[0].detail


def test_lessons_count_missed_mates_in_one(store):
    from src.engine import GameAnalysis, MoveAnalysis

    def move(missed):
        return MoveAnalysis(move_number=9, color="white", move_san="Kg2", eval_before=9999,
                            eval_after=0, best_move_san=None, cp_loss=0, category="good",
                            missed_mate_in_one=missed)

    ana = [GameAnalysis(f"u{i}", [move(True), move(False), move(True)], 12, "SF", 1) for i in (1, 2)]
    games = [game_with("u1"), game_with("u2")]
    got = lessons([], ana, games, "superkami32")
    assert got[0].skill == "see" and got[0].detail == "missed mate in one: 4 times"


def test_lessons_name_the_piece_lost(store):
    fen = "4k3/8/8/4q3/3N4/8/8/4K3 w - - 0 1"
    d = replace(drill(7, skill="safe", point="save_piece", url="u7"), fen=fen, played_uci="e1d1")
    game = game_with("u7", pgn_from_fen(fen, "e1d1", "e5d4"))
    got = lessons([d], [], [game], "superkami32")
    assert got[0].detail.startswith("lost a knight")


def test_lessons_with_no_evidence_offer_basic_mates():
    got = lessons([], [], [], "superkami32")
    assert [l.skill for l in got] == ["convert"]
    assert "checkmate" in got[0].detail.lower()


# One position, one place

def with_replay(n, fen=None):
    """A replay of find n's mistake, starting from an earlier position."""
    find = drill(n, point="win_piece")
    return replace(drill(n, "replay", point="win_piece"),
                   replay={"moves": [], "mistake_fen": find.fen, "mistake_id": find.id})


def test_replay_of_a_find_in_the_session_is_left_out(store):
    store.add_drills([drill(i, point="win_piece") for i in range(3)])
    store.add_drills([with_replay(i) for i in range(3)])
    s = build_session(store, DAY, random.Random(1))
    assert kinds(s, "main").count("find") == 3
    assert "replay" not in kinds(s, "main")  # every replay's mistake is one of the three finds


def test_replay_of_a_find_that_is_not_in_the_session_is_kept(store):
    store.add_drills([drill(i, point="win_piece") for i in range(3)])
    store.add_drills([with_replay(7)])  # find7 itself is not in the store
    s = build_session(store, DAY, random.Random(1))
    assert kinds(s, "main").count("replay") == 1


def test_no_position_appears_twice_in_a_session(store):
    shared = position("shared")
    store.add_drills([replace(drill(0, point="mate"), fen=shared),                 # warm-up
                      replace(drill(1, "quiet", point="none"), fen=shared),        # quiet, same board
                      replace(drill(2, "finish", skill="convert"), fen=shared),    # finish, same board
                      drill(3, "quiet", point="none"), drill(4, "finish", skill="convert")])
    for seed in range(4):
        s = build_session(store, DAY, random.Random(seed))
        store.save_session(s)
        boards = [" ".join(i["drill"]["fen"].split()[:4]) for i in s["items"]]
        assert len(boards) == len(set(boards))


# Messages

def test_own_finishes_without_other_drills_are_still_offered(store):
    store.add_drills([drill(i, "finish", skill="convert") for i in range(2)])
    s = build_session(store, DAY, random.Random(1))
    assert kinds(s) == ["finish"]
    assert "no practice positions from your games" not in (s["message"] or "")


def test_message_is_true_when_everything_waits_for_its_review_day(store):
    ds = [drill(1), drill(2, "quiet", point="none")]
    store.add_drills(ds)
    for d in ds:
        store.record(d.id, DAY, passed=True, hinted=False, safety=None)
    s = build_session(store, DAY, random.Random(1))
    assert set(kinds(s)) == {"basic"}
    assert "no practice positions from your games" not in s["message"]
    assert "review day" in s["message"]


def test_message_says_no_games_only_when_the_store_has_none(store):
    s = build_session(store, DAY, random.Random(1))
    assert "no practice positions from your games yet" in s["message"]


def test_short_session_message_does_not_claim_the_games_are_used_up(store):
    store.add_drills([drill(i, point="win_piece") for i in range(10)])  # plenty of finds, no replays
    s = build_session(store, DAY, random.Random(1))
    assert len(s["items"]) < SESSION_SIZE
    assert "all your games" not in s["message"]
    assert f"{len(s['items'])} positions" in s["message"]


# Places for new drills and finish order

def test_warmups_do_not_take_every_new_drill_from_the_critical_places(store):
    new = [drill(i, point="mate") for i in range(3)]
    due = [drill(10 + i, point="win_piece", day="2026-10-01") for i in range(6)]
    store.add_drills(new + due)
    for d in due:
        store.record(d.id, DAY - timedelta(days=10), passed=False, hinted=False, safety=None)
    s = build_session(store, DAY, random.Random(1))
    critical = [i["drill"]["id"] for i in s["items"] if i["stage"] == "main" and i["drill"]["kind"] == "find"]
    assert len(critical) == 3
    assert sum(c in {"find0", "find1", "find2"} for c in critical) >= 2


def test_critical_places_for_new_drills_go_to_the_newest_even_when_mates(store):
    store.add_drills([drill(i, point="mate", day="2026-12-18") for i in range(6)]
                     + [drill(10 + i, point="win_piece", day="2023-02-01") for i in range(4)])
    s = build_session(store, DAY, random.Random(1))
    critical = [i["drill"]["id"] for i in s["items"] if i["stage"] == "main" and i["drill"]["kind"] == "find"]
    assert len(critical) == 3
    assert sum(c in {f"find{i}" for i in range(6)} for c in critical) == 3  # none passed over for older drills


def test_own_finishes_from_games_not_won_come_first_within_a_day(store):
    # make_drills stores games not won first; the store must hand them out in that order
    store.add_drills([drill(i, "finish", skill="convert", day="2026-12-10") for i in range(3)])
    assert [d.id for d in store.unseen("finish")] == ["finish0", "finish1", "finish2"]
    store.add_drills([drill(9, "finish", skill="convert", day="2026-12-11")])
    assert store.unseen("finish")[0].id == "finish9"  # newer day still first


# Lessons: evidence and recency

def play_with_clock(pgn, end_date, end_time):
    return f'[EndDate "{end_date}"]\n[EndTime "{end_time}"]\n' + pgn


def analysis_with(url, color="white", missed=1, big=0.0, number=40):
    from src.engine import GameAnalysis, MoveAnalysis
    moves = [MoveAnalysis(move_number=number, color=color, move_san="Kg2", eval_before=9999,
                          eval_after=0, best_move_san=None, cp_loss=0, category="good",
                          win_loss=big, missed_mate_in_one=bool(missed))]
    return GameAnalysis(url, moves, 12, "SF", 1)


def convert_lesson_for(won, analysis):
    d = drill(1, "finish", skill="convert", url="u1", day="2026-12-10")
    game = make_game(pgn_from_fen(FEN, "a1a8"), url="u1", won=won)
    return [l for l in lessons([d], [analysis] if analysis else [], [game], "superkami32")
            if l.skill == "convert" and l.detail != "practise the basic checkmates"]


def test_finish_from_a_perfectly_won_game_is_not_a_lesson():
    clean = analysis_with("u1", missed=0)
    assert convert_lesson_for(won=True, analysis=clean) == []


def test_finish_from_a_won_game_with_a_miss_after_it_is_a_lesson():
    assert convert_lesson_for(won=True, analysis=analysis_with("u1", missed=1))
    assert convert_lesson_for(won=True, analysis=analysis_with("u1", missed=0, big=0.25))
    assert convert_lesson_for(won=True, analysis=analysis_with("u1", missed=0, big=0.25, number=19)) == []  # before the finish


def test_opponents_blunder_after_the_finish_is_not_a_lesson():
    assert convert_lesson_for(won=True, analysis=analysis_with("u1", color="black", missed=1)) == []


def test_finish_from_a_game_not_won_is_a_lesson():
    assert convert_lesson_for(won=False, analysis=analysis_with("u1", missed=0))


def test_only_the_owners_missed_mates_count():
    ana = [analysis_with("u1", color="black", missed=1)]
    assert [l.skill for l in lessons([], ana, [game_with("u1", color="white")], "superkami32")] == ["convert"]


def test_only_the_newest_twenty_games_count_for_missed_mates():
    games = [make_game(play_with_clock(pgn_from_fen(FEN, "a1a8"), "2026.12.01", f"10:{i:02d}:00"),
                       url=f"u{i}") for i in range(21)]
    ana = [analysis_with("u0")]  # the oldest of 21
    assert [l.skill for l in lessons([], ana, games, "superkami32")] == ["convert"]
    ana = [analysis_with("u20")]
    assert lessons([], ana, games, "superkami32")[0].skill == "see"


def test_recency_uses_end_time_so_same_day_ties_pick_the_latest_games():
    # 21 games on one day, input oldest first; the oldest by end time must be the one dropped
    games = [make_game(play_with_clock(pgn_from_fen(FEN, "a1a8"), "2026.12.01", f"10:{i:02d}:00"),
                       url=f"u{i}") for i in range(21)]
    ana = [analysis_with("u1")]
    assert lessons([], ana, games, "superkami32")[0].skill == "see"
    assert lessons([], [analysis_with("u0")], games, "superkami32")[0].skill == "convert"


def test_missed_mate_date_is_the_local_end_day(monkeypatch):
    import time
    monkeypatch.setenv("TZ", "America/Los_Angeles")  # UTC-8 in December
    time.tzset()
    try:
        game = make_game(play_with_clock(pgn_from_fen(FEN, "a1a8"), "2026.12.19", "02:00:00"), url="u1")
        game.date = "2026.12.19"  # the UTC day; the local day is Dec 18
        other = drill(1, skill="safe", point="save_piece", day="2026-12-19", url="x")
        got = lessons([other], [analysis_with("u1")], [game], "superkami32")
        assert [l.skill for l in got][0] == "safe"  # the mate is from Dec 18 local, older than Dec 19
    finally:
        monkeypatch.undo()
        time.tzset()


def test_a_newer_see_drill_still_raises_the_rank_and_keeps_the_missed_mate_text():
    ana = [analysis_with("u1")]
    old = make_game(play_with_clock(pgn_from_fen(FEN, "a1a8"), "2026.12.01", "10:00:00"), url="u1")
    safe = drill(2, skill="safe", point="save_piece", day="2026-12-10", url="u2")
    see = drill(3, point="win_piece", day="2026-12-15", url="u3")
    got = lessons([safe, see], ana, [old, game_with("u2"), game_with("u3")], "superkami32")
    assert [l.skill for l in got][:2] == ["see", "safe"]
    assert got[0].detail.startswith("missed mate in one")


# Lessons: the piece lost

def lost_detail(fen, *ucis, color_fen_turn_played=None):
    played = ucis[0]
    d = replace(drill(7, skill="safe", point="save_piece", url="u7"), fen=fen, played_uci=played,
                color="white" if " w " in fen else "black")
    game = game_with("u7", pgn_from_fen(fen, *ucis))
    return lessons([d], [], [game], "superkami32")[0].detail


def test_a_queen_won_for_a_knight_is_not_a_lost_knight():
    fen = "r4rk1/pp1n1p1p/2pp2p1/3np1N1/8/b2Q4/P1P2PPP/1R2K2R b K - 0 17"
    assert lost_detail(fen, "d7c5", "d3d5", "c6d5").startswith("left a piece to be taken")


def test_an_even_trade_is_not_a_lost_piece():
    fen = "4k3/8/8/3n4/8/2N5/1P6/4K3 w - - 0 1"  # Kf1 leaves the knight; Nxc3 bxc3 is an even trade
    assert lost_detail(fen, "e1f1", "d5c3", "b2c3").startswith("left a piece to be taken")


def test_a_lost_piece_with_no_recapture_is_named():
    fen = "4k3/8/8/3n4/8/2N5/8/4K3 w - - 0 1"
    assert lost_detail(fen, "e1f1", "d5c3", "f1e1").startswith("lost a knight")


def test_a_lost_pawn_is_not_named():
    fen = "4k3/8/8/8/8/5n2/3P4/4K3 w - - 0 1"
    assert lost_detail(fen, "e1f1", "f3d2", "f1e1").startswith("left a piece to be taken")


# --- Opening items ---

def opening(n, answer, day="2026-12-01", fen=None):
    base = drill(n, "opening", skill="opening", point="none", day=day, fen=fen)
    return replace(base, id=f"opening{n}", mate_in=None, best_uci="a1a8",
                   opening={"answer": answer, "card": "W_e5", "moment": "deviation",
                            "setup": "g1f3" if answer != "none" else None,
                            "loss": 0.02 if answer == "keep" else 0.2 if answer == "react" else None,
                            "last": None, "depth": 16})


def attempted(store, drills, due_day):
    """Store drills as already tried, due on `due_day`."""
    store.add_drills(drills)
    for d in drills:
        store.record(d.id, DAY - timedelta(days=30), False, False, None)
    with store._lock, store._db:
        store._db.execute("UPDATE drills SET due = ? WHERE kind = 'opening'", (due_day.isoformat(),))


def opening_answers(s):
    return [i["drill"]["opening"]["answer"] for i in s["items"] if i["stage"] == "opening"]


def test_session_with_opening_drills_has_two_after_the_warmups(store):
    full_pool(store)
    store.add_drills([opening(i, "keep" if i % 2 else "react") for i in range(6)])
    s = build_session(store, DAY, random.Random(1))
    assert len(s["items"]) == SESSION_SIZE == s["size"] == 12 and s["message"] is None
    assert [i["stage"] for i in s["items"]] == ["warmup"] * 3 + ["opening"] * 2 + ["main"] * 6 + ["finish"]
    assert not any(i["safety"] for i in s["items"] if i["stage"] == "opening")


def test_two_opening_items_are_one_keep_and_one_react_when_both_exist(store):
    store.add_drills([opening(1, "keep", day="2026-12-05"), opening(2, "keep", day="2026-12-04"),
                      opening(3, "react", day="2026-11-01"), opening(4, "none", day="2026-12-03")])
    s = build_session(store, DAY, random.Random(1))
    assert sorted(opening_answers(s)) == ["keep", "react"]


def test_a_move_only_item_fills_the_place_when_there_is_only_one_kind(store):
    store.add_drills([opening(1, "keep", day="2026-12-05"), opening(2, "keep", day="2026-12-04"),
                      opening(3, "none", day="2026-11-01")])
    s = build_session(store, DAY, random.Random(1))
    assert sorted(opening_answers(s)) == ["keep", "none"]


def test_two_of_the_same_kind_when_nothing_else_exists(store):
    store.add_drills([opening(1, "keep"), opening(2, "keep", day="2026-11-01")])
    assert opening_answers(build_session(store, DAY, random.Random(1))) == ["keep", "keep"]


def test_never_more_than_two_opening_items(store):
    store.add_drills([opening(i, "keep" if i % 2 else "react") for i in range(20)])
    s = build_session(store, DAY, random.Random(1))
    assert len(opening_answers(s)) == OPENING_ITEMS


def test_due_opening_drills_come_before_new_ones_and_one_place_stays_new(store):
    attempted(store, [opening(1, "keep"), opening(2, "keep", day="2026-11-20")], DAY - timedelta(days=1))
    store.add_drills([opening(3, "react", day="2026-12-10"), opening(4, "react", day="2026-12-09")])
    s = build_session(store, DAY, random.Random(1))
    got = ids(s, "opening")
    assert got[0] == "opening1"       # a due drill first (the oldest due)
    assert got[1] == "opening3"       # the other place is a new one, the newest game first


def test_an_opening_board_is_not_used_twice_in_a_session(store):
    full_pool(store)
    shared = position("find0")        # the board of a warm-up mate
    store.add_drills([opening(1, "keep", fen=shared), opening(2, "react", day="2026-11-01")])
    s = build_session(store, DAY, random.Random(1))
    boards = [i["drill"]["fen"].split()[0] for i in s["items"]]
    assert len(boards) == len(set(boards))
    assert ids(s, "opening") == ["opening2"]


def test_the_session_summary_title_exists_for_opening_items():
    from src.trainer.session import _TITLES
    assert _TITLES["opening"] == "Openings: keep or react"


def test_sessions_with_only_some_opening_drills_say_how_many_items_there_are(store):
    full_pool(store)
    store.add_drills([opening(1, "keep")])
    s = build_session(store, DAY, random.Random(1))
    assert len(s["items"]) == 11 and s["size"] == 12 and "11 positions" in s["message"]
