"""Choosing today's lessons and building a practice session from the store."""

import random
from dataclasses import asdict, dataclass
from datetime import date, datetime, timezone

import chess

from src.scoring import BIG_MISTAKE
from src.trainer.drills import (
    BASIC_MATES, MIN_GAIN, PIECE_POINTS, Drill, _end_time, _game_date, _headers, _plies,
    material_balance, pos_key,
)
from src.trainer.store import Store

WARMUPS = 3
MAIN_CRITICAL = 3
MAIN_QUIET = 2
MAIN_REPLAY = 1
OPENING_ITEMS = 2  # keep-or-react items, after the warm-ups
SESSION_SIZE = WARMUPS + OPENING_ITEMS + MAIN_CRITICAL + MAIN_QUIET + MAIN_REPLAY + 1  # one finish
NEW_CRITICAL_PLACES = 2  # critical places kept for drills never tried

# The safety question: how often, by how well it has been answered so far.
SAFETY_GAPS = ((20, 8), (10, 4))  # (answers so far, ask every n-th item) once at SAFETY_GOOD
SAFETY_DEFAULT_GAP = 2
SAFETY_GOOD = 0.80

LESSON_GAMES = 20  # newest games looked at for lesson counts
MAX_LESSONS = 3
_TITLES = {
    "see": "Look at every check and capture",
    "safe": "Keep pieces safe",
    "convert": "Finish the win",
    "opening": "Openings: keep or react",
}
_SKILL_ORDER = list(_TITLES)


@dataclass
class Lesson:
    skill: str  # see | safe | convert
    title: str
    detail: str


# --- Lessons ---

def _day(iso: str) -> str:
    """"2026-12-19" as "Dec 19"."""
    when = datetime.strptime(iso, "%Y-%m-%d")
    return f"{when:%b} {when.day}"


def _where(drill: Drill) -> str:
    return f"game of {_day(drill.game_date)}, move {drill.move_number}" if drill.game_date \
        else f"move {drill.move_number}"


def _lost_piece(game, drill: Drill) -> str | None:
    """Name the piece the player really lost after the played move, when there was one.

    Counts the player's own capture and a recapture on the same square: a piece given
    up for a bigger one, or traded evenly, was not lost.
    """
    plies = _plies(game.pgn) if game else None
    if not plies:
        return None
    for k, ply in enumerate(plies[:-1]):
        if ply.fen != drill.fen or ply.uci != drill.played_uci:
            continue
        try:
            board = chess.Board(ply.fen)
            mine = board.turn
            before = material_balance(board, mine)
            board.push_uci(ply.uci)
            reply = chess.Move.from_uci(plies[k + 1].uci)
            victim = board.piece_at(reply.to_square)
            if not (board.is_capture(reply) and victim and victim.color == mine
                    and PIECE_POINTS.get(victim.piece_type, 0) >= 3):
                return None
            board.push(reply)
            if k + 2 < len(plies):
                again = chess.Move.from_uci(plies[k + 2].uci)
                if again.to_square == reply.to_square and board.is_capture(again):
                    board.push(again)
            if material_balance(board, mine) - before <= -MIN_GAIN:
                return chess.piece_name(victim.piece_type)
        except ValueError:  # the game text does not fit the drill's position
            pass
        return None
    return None


def _ended(game) -> float:
    """When the game ended (local time as a timestamp); the start day if the end is unknown."""
    ended = _end_time(_headers(game.pgn))
    if ended:
        return ended.timestamp()
    try:
        return datetime.strptime(game.date or "", "%Y.%m.%d").replace(tzinfo=timezone.utc).timestamp()
    except ValueError:
        return 0.0


def _shows_weakness(drill: Drill, game, analysis, username: str) -> bool:
    """A finish drill is evidence only if the game was not won or the win was not clean."""
    if game is None or game.player_result(username) != "win":
        return True
    if analysis is None:
        return False
    color = game.player_color(username)
    return any(m.color == color and m.move_number >= drill.move_number
               and (m.missed_mate_in_one or m.win_loss >= BIG_MISTAKE) for m in analysis.moves)


def lessons(drills: list[Drill], analyses: list, games: list, username: str) -> list[Lesson]:
    """At most three lessons, the skill with the newest evidence first.

    Evidence is the player's own drills from find positions and from finish positions
    of games that were not won cleanly (quiet, replay and basic drills show no weakness)
    and missed mates in one.
    """
    by_url = {g.url: g for g in games}
    analysis_by_url = {a.game_url: a for a in analyses}
    # (newest evidence date, lesson)
    found: dict[str, tuple[str, Lesson]] = {}

    def offer(skill: str, day: str, detail: str):
        if skill not in found or day > found[skill][0]:
            found[skill] = (day, Lesson(skill, _TITLES[skill], detail))

    own = [g for g in games if g.player_color(username)]
    recent = sorted(reversed(own), key=_ended, reverse=True)[:LESSON_GAMES]  # newest end first
    recent_urls = {g.url for g in recent}
    misses, newest = 0, ""
    for a in analyses:
        if a.game_url not in recent_urls:
            continue
        game = by_url[a.game_url]
        n = sum(m.missed_mate_in_one for m in a.moves if m.color == game.player_color(username))
        if n:
            misses += n
            newest = max(newest, _game_date(_headers(game.pgn)) or (game.date or "").replace(".", "-"))
    if misses:
        offer("see", newest, f"missed mate in one: {misses} time{'s' if misses != 1 else ''}")

    for drill in sorted((d for d in drills if d.kind in ("find", "finish") and d.game_date),
                        key=lambda d: d.game_date, reverse=True):
        game = by_url.get(drill.game_url)
        if drill.skill == "safe":
            piece = _lost_piece(game, drill)
            lead = f"lost a {piece}" if piece else "left a piece to be taken"
            offer("safe", drill.game_date, f"{lead}: {_where(drill)}")
        elif drill.skill == "see":
            if "see" in found:  # keep the missed-mate text, but rank by the newest evidence
                found["see"] = (max(found["see"][0], drill.game_date), found["see"][1])
            else:
                what = "missed a mate" if drill.point == "mate" else "missed a free piece"
                offer("see", drill.game_date, f"{what}: {_where(drill)}")
        elif drill.skill == "convert" and _shows_weakness(
                drill, game, analysis_by_url.get(drill.game_url), username):
            offer("convert", drill.game_date, _where(drill))

    ranked = sorted(found.values(), key=lambda p: (p[0], -_SKILL_ORDER.index(p[1].skill)), reverse=True)
    result = [lesson for _, lesson in ranked][:MAX_LESSONS]
    return result or [Lesson("convert", _TITLES["convert"], "practise the basic checkmates")]


# --- Sessions ---

def _fill(due: list[Drill], new: list[Drill], places: int, new_places: int = 0) -> list[Drill]:
    """Due drills first, but keep `new_places` for new ones; leftovers go to whoever has more."""
    keep = min(new_places, len(new), places)
    from_due = min(len(due), places - keep)
    from_new = min(len(new), places - from_due)
    extra_due = min(len(due) - from_due, places - from_due - from_new)
    return due[:from_due + extra_due] + new[:from_new]


def _safety_gap(store: Store) -> int:
    stats = store.safety_stats()
    answers = stats["answers"]
    if answers and stats["correct"] / answers >= SAFETY_GOOD:
        for needed, gap in SAFETY_GAPS:
            if answers >= needed:
                return gap
    return SAFETY_DEFAULT_GAP


def _pos(fen: str) -> str:
    """The board, side to move, castling and en passant: a position without its move counters."""
    return pos_key(fen)


def _finish_lists(store: Store, due: list[Drill], ok) -> tuple[list[Drill], list[Drill]]:
    own = [d for d in due if d.kind == "finish"] + store.unseen("finish")
    basic = [d for d in due if d.kind == "basic"] + store.unseen("basic")
    return [d for d in own if ok(d)], [d for d in basic if ok(d)]


def _finish_pick(own: list[Drill], basic: list[Drill], previous: dict | None, rng: random.Random) -> Drill:
    """An own-game finish and a basic mate take turns; the saved session says whose turn it is."""
    last = next((i["drill"]["kind"] for i in (previous or {}).get("items", [])
                 if i["stage"] == "finish"), None)
    first, second = (own, basic) if last != "finish" else (basic, own)
    for candidates in (first, second):
        if candidates:
            return candidates[0]
    return rng.choice(BASIC_MATES)  # every basic mate has been learned; practise one anyway


def _answer_of(drill: Drill) -> str:
    return (drill.opening or {}).get("answer", "none")


def _opening_pick(due: list[Drill], new: list[Drill]) -> list[Drill]:
    """Up to OPENING_ITEMS opening drills: due first, one place kept for a new one.

    When keep and react drills are both on offer the two items are one of each, so the
    answer cannot be guessed from habit. When they are not, a move-only item fills the
    second place instead of a second drill with the same answer.
    """
    picked = _fill(due, new, OPENING_ITEMS, 1)
    if len(picked) < OPENING_ITEMS:
        return picked
    everyone = due + new
    both = {"keep", "react"} <= {_answer_of(d) for d in everyone}

    def swap(index: int, wanted) -> None:
        origin = new if picked[index] in new else due
        pool = [d for d in origin + everyone if d not in picked and wanted(d)]
        if pool:
            picked[index] = pool[0]

    answers = [_answer_of(d) for d in picked]
    if both and sorted(answers) != ["keep", "react"]:
        anchor = 0 if answers[0] != "none" else 1 if answers[1] != "none" else None
        if anchor is None:
            picked[:] = [next(d for d in everyone if _answer_of(d) == "keep"),
                         next(d for d in everyone if _answer_of(d) == "react")]
        else:
            opposite = "react" if answers[anchor] == "keep" else "keep"
            swap(1 - anchor, lambda d: _answer_of(d) == opposite)
    elif not both and answers[0] == answers[1] != "none":
        swap(1, lambda d: _answer_of(d) == "none")
    return picked


def _item(drill: Drill, stage: str, safety: bool = False) -> dict:
    return {"stage": stage, "safety": safety, "drill": asdict(drill)}


def _count_text(n: int) -> str:
    return f"Today's session has {n} position{'s' if n != 1 else ''}. New games add more, " \
           "and drills you have done come back on their review day."


def build_session(store: Store, today: date, rng: random.Random) -> dict:
    """Today's items: 3 warm-ups, up to 2 opening items, 6 main (3 critical, 2 quiet, 1 replay)
    and 1 finish.

    Returns a JSON-ready dict: {"day", "items": [{"stage", "safety", "drill"}], "message",
    "safety_slot", "size"}. Items are fewer, with a plain message, when the store runs short
    of drills; "size" is how many a full session would have (without any opening drills
    the opening stage is simply left out). "safety_slot" counts the critical and quiet items
    given out so far, over all sessions, so the safety question keeps its rhythm from one
    session to the next.
    """
    store.add_drills(BASIC_MATES)
    due = store.due(today)
    previous = store.load_session()

    def pool(kind: str):
        return [d for d in due if d.kind == kind] + store.unseen(kind)

    finds_due = [d for d in due if d.kind == "find"]
    finds_new = store.unseen("find")
    used_ids: set[str] = set()
    used_boards: set[str] = set()  # a position, or the mistake a replay leads to, is used once

    def usable(d: Drill) -> bool:
        replay = d.replay or {}
        return not (d.id in used_ids or _pos(d.fen) in used_boards
                    or replay.get("mistake_id") in used_ids
                    or (replay.get("mistake_fen") and _pos(replay["mistake_fen"]) in used_boards))

    def fresh(drills: list[Drill]) -> list[Drill]:
        seen, out = set(), []
        for d in drills:
            if usable(d) and _pos(d.fen) not in seen:
                seen.add(_pos(d.fen))
                out.append(d)
        return out

    def take(picked: list[Drill]) -> list[Drill]:
        for d in picked:
            used_ids.add(d.id)
            used_boards.add(_pos(d.fen))
            if d.replay:
                used_ids.add(d.replay.get("mistake_id", ""))
                used_boards.add(_pos(d.replay.get("mistake_fen", d.fen)))
        return picked

    mate = lambda d: d.point == "mate"  # noqa: E731
    # Critical places for new drills come first, so warm-ups cannot use up every new drill.
    # Non-mate ones are chosen when possible: the mate drills are what the warm-ups need.
    # Newest first; a mate is skipped only when the warm-ups would otherwise run short of mates.
    new = fresh(finds_new)
    spare = len(fresh([d for d in finds_due + finds_new if mate(d)])) - WARMUPS
    picked, skipped = [], []
    for d in new:
        if len(picked) == NEW_CRITICAL_PLACES:
            break
        if mate(d) and spare <= 0:
            skipped.append(d)
            continue
        spare -= mate(d)
        picked.append(d)
    reserved = take((picked + skipped)[:NEW_CRITICAL_PLACES])
    warmups = take(_fill(fresh([d for d in finds_due if mate(d)]), fresh([d for d in finds_new if mate(d)]),
                         WARMUPS))
    opening_due = [d for d in due if d.kind == "opening"]
    opening_new = store.unseen("opening")
    opening = take(_opening_pick(fresh(opening_due), fresh(opening_new)))
    critical = reserved + take(_fill(fresh(finds_due), fresh(finds_new), MAIN_CRITICAL - len(reserved)))
    quiet = take(_fill(fresh(pool("quiet")), [], MAIN_QUIET))
    replay = take(_fill(fresh(pool("replay")), [], MAIN_REPLAY))

    main = critical + quiet + replay
    rng.shuffle(main)
    gap, start = _safety_gap(store), (previous or {}).get("safety_slot", 0)
    items, slot = [_item(d, "warmup") for d in warmups] + [_item(d, "opening") for d in opening], 0
    for d in main:
        eligible = d.kind in ("find", "quiet")
        items.append(_item(d, "main", eligible and (start + slot) % gap == 0))
        slot += eligible

    own, basic = _finish_lists(store, due, usable)
    message = None
    size = SESSION_SIZE if (opening_due or opening_new) else SESSION_SIZE - OPENING_ITEMS
    if not (warmups or opening or main or own):  # nothing from the player's games to practise today
        starts = [BASIC_MATES[i:i + 3] for i in range(0, len(BASIC_MATES), 3)]
        items = [_item(rng.choice(group), "finish") for group in starts]
        message = (_count_text(len(items)) if store.own_drill_count() else
                   "There are no practice positions from your games yet. Play some games, "
                   "then come back. For now, here are the basic checkmates.")
    else:
        items.append(_item(_finish_pick(own, basic, previous, rng), "finish"))
        if len(items) < size:
            message = _count_text(len(items))
    return {"day": today.isoformat(), "items": items, "message": message, "safety_slot": start + slot,
            "size": size}
