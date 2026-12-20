"""Drills made from the player's own games."""

import hashlib
import io
import queue
import random
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timezone

import chess
import chess.engine
import chess.pgn

from src.scoring import (
    ALREADY_LOST, BIG_MISTAKE, MATE_SCORE, QUIET_TOLERANCE, win_chance,
)
from src.trainer.judge import (
    CONFIRM_DEPTH, PIECE_POINTS, evaluate, judge_move, moves_to_mate,
)

MIN_GAIN = 2  # points a line must win to count as "wins a piece" (or lose, for "safe")
FINISH_WIN = 0.95  # win chance needed to start a finish
FINISH_MATE_MOVES = 5
FINISH_MAX_UNITS = 3
QUIET_MAX_LOSS = 0.03
QUIET_MIN_MOVES = 4  # moves within QUIET_TOLERANCE of the best
QUIET_PER_GAME = 2
QUIET_TRIES_PER_GAME = 6
QUIET_AFTER_MOVE = 5
REPLAY_GAMES = 20
REPLAY_OWNER_MOVES_BEFORE = 2
MAX_LINE = 10  # plies kept in best_line
CHECK_DEPTHS = (20,)  # a claimed win of material must also hold when searched this deep
CHECK_LINES = 3  # best moves looked at in that deep search for a quiet drill
QUIET_MIN_WIN = 0.30  # quiet drills need a position that is clearly still playable
DRILL_RULES = 4  # raised when the rules for making drills change: stored drills are checked again


@dataclass
class Drill:
    id: str  # hash of kind and FEN
    skill: str  # see | safe | convert | opening
    kind: str  # find | quiet | replay | finish | basic | opening
    fen: str
    color: str  # side the player moves: "white" or "black"
    best_uci: str
    best_line: list[str]  # UCI moves
    played_uci: str
    mate_in: int | None
    point: str  # mate | win_piece | save_piece | none
    game_url: str
    game_date: str  # local date from end_time, YYYY-MM-DD
    move_number: int
    replay: dict | None = None
    # opening items only: {"answer": keep | react | none, "card", "moment", "setup", "loss", "last", "depth"}
    opening: dict | None = None


def drill_id(kind: str, fen: str) -> str:
    return hashlib.sha1(f"{kind}:{fen}".encode()).hexdigest()[:16]


def pos_key(fen: str) -> str:
    """The board, side to move, castling and en passant: a position without its move counters."""
    return " ".join(fen.split()[:4])


# --- Board facts shared with explain.py ---

def material_balance(board: chess.Board, color: chess.Color) -> int:
    """Points of `color` minus points of the other side (kings not counted)."""
    total = 0
    for piece in board.piece_map().values():
        points = PIECE_POINTS.get(piece.piece_type, 0)
        total += points if piece.color == color else -points
    return total


def _wins_a_capture(board: chess.Board, min_victim: int = 0) -> bool:
    """The side to move can take something worth more than the taker, or something loose.

    Victims worth less than `min_victim` points are ignored.
    """
    for move in board.legal_moves:
        if not board.is_capture(move):
            continue
        victim = board.piece_at(move.to_square)  # None for en passant (a pawn)
        victim_points = PIECE_POINTS.get(victim.piece_type, 0) if victim else 1
        if victim_points < min_victim:
            continue
        taker_points = PIECE_POINTS.get(board.piece_at(move.from_square).piece_type, 0)
        if victim_points > taker_points or not board.is_attacked_by(not board.turn, move.to_square):
            return True
    return False


def _is_quiet(board: chess.Board, last_was_capture: bool, min_victim: int = 0) -> bool:
    """No capture or check just played and nothing worth taking for either side."""
    if last_was_capture or board.is_check():
        return False
    if _wins_a_capture(board, min_victim):
        return False
    other = board.copy(stack=False)
    other.push(chess.Move.null())
    return not _wins_a_capture(other, min_victim)


def settle(board: chess.Board, line: list[str]) -> tuple[chess.Board, int] | None:
    """Play `line` from `board` up to its first quiet position.

    Returns that position and how many moves it took. None when a move is illegal
    or the line ends before things settle.
    """
    # A pawn left loose for the whole line must not hide a piece won earlier, so when
    # nothing is strictly quiet a second pass ignores loose pawns.
    for min_victim in (0, 3):
        played = board.copy(stack=False)
        for count, uci in enumerate(line, start=1):
            try:
                move = chess.Move.from_uci(uci)
            except ValueError:
                return None
            if move not in played.legal_moves:
                return None
            capture = played.is_capture(move)
            played.push(move)
            if played.is_game_over() or _is_quiet(played, capture, min_victim):
                return played, count
    return None


def line_gain(board: chess.Board, line: list[str], color: chess.Color) -> int | None:
    """Points `color` gains by `line`, counted at its first quiet position."""
    settled = settle(board, line)
    if settled is None:
        return None
    return material_balance(settled[0], color) - material_balance(board, color)


def wins_material_deeper(engine, board: chess.Board, uci: str, color: chess.Color) -> bool:
    """The move still nets MIN_GAIN points (at its first quiet position) at every depth in CHECK_DEPTHS.

    One shallow search can lean on weak defence, so its line is not trusted alone.
    """
    after = board.copy(stack=False)
    after.push_uci(uci)
    for depth in CHECK_DEPTHS:
        deep = evaluate(engine, after, color, depth)
        gain = line_gain(board, [uci] + [m.uci() for m in deep.pv], color)
        if gain is None or gain < MIN_GAIN:
            return False
    return True


# --- Reading games ---

@dataclass
class _Ply:
    fen: str  # position before the move
    uci: str
    number: int  # full-move number


def _headers(pgn: str | None) -> chess.pgn.Headers:
    try:
        return chess.pgn.read_headers(io.StringIO(pgn or "")) or chess.pgn.Headers()
    except Exception:  # python-chess raises various errors on broken text
        return chess.pgn.Headers()


def _end_time(headers) -> datetime | None:
    """When the game ended, in local time (the header times are UTC)."""
    day, clock = headers.get("EndDate", ""), headers.get("EndTime", "")
    try:
        ended = datetime.strptime(f"{day} {clock}", "%Y.%m.%d %H:%M:%S")
    except ValueError:
        return None
    return ended.replace(tzinfo=timezone.utc).astimezone()


def _game_date(headers) -> str:
    ended = _end_time(headers)
    if ended:
        return ended.strftime("%Y-%m-%d")
    day = headers.get("Date", "")
    return day.replace(".", "-") if re.fullmatch(r"\d{4}\.\d\d\.\d\d", day) else ""


def _plies(pgn: str | None) -> list[_Ply] | None:
    try:
        game = chess.pgn.read_game(io.StringIO(pgn or ""))
    except Exception:
        return None
    if game is None:
        return None
    board = game.board()
    plies = []
    for move in game.mainline_moves():
        plies.append(_Ply(board.fen(), move.uci(), board.fullmove_number))
        board.push(move)
    return plies


# --- Candidates ---

def _drill(kind: str, skill: str, point: str, fen: str, color: str, best: list[str],
           played: str, mate_in: int | None, game, date: str, number: int) -> Drill:
    """Keep the best line up to where it settles, so its claims can be checked later."""
    if mate_in is not None:  # a mate line must reach the mate, however quiet it gets on the way
        line = best[:2 * mate_in - 1]
    else:
        settled = settle(chess.Board(fen), best)
        line = best[:settled[1]] if settled else best[:MAX_LINE]
    return Drill(
        id=drill_id(kind, fen), skill=skill, kind=kind, fen=fen, color=color,
        best_uci=best[0], best_line=line, played_uci=played, mate_in=mate_in,
        point=point, game_url=game.url, game_date=date, move_number=number,
    )


def _loses_material(engine, board: chess.Board, played: str, color: chess.Color) -> bool:
    """The engine's best reply to `played` takes a knight or bigger and nets 2+ points."""
    after = board.copy(stack=False)
    after.push_uci(played)
    reply = evaluate(engine, after, color).pv
    if not reply or not after.is_capture(reply[0]):
        return False
    victim = after.piece_at(reply[0].to_square)
    if victim is None or victim.color != color or PIECE_POINTS.get(victim.piece_type, 0) < 3:
        return False
    gain = line_gain(board, [played] + [m.uci() for m in reply], color)
    return gain is not None and gain <= -MIN_GAIN


def _find_drill(engine, game, color_name, ply: _Ply, date: str) -> Drill | None:
    """A critical drill for a big mistake, or None when it is not usable."""
    board = chess.Board(ply.fen)
    mover = board.turn
    best = evaluate(engine, board, mover)
    if best.win < ALREADY_LOST or not best.pv:
        return None
    line = [m.uci() for m in best.pv]
    mate_in = moves_to_mate(best.mate)
    if mate_in is not None and mate_in <= 3:
        skill, point = "see", "mate"
    else:
        mate_in = None
        gain = line_gain(board, line, mover)
        # One line can lean on weak defence: the win must hold in a deeper search too.
        if (gain is not None and gain >= MIN_GAIN
                and wins_material_deeper(engine, board, line[0], mover)):
            skill, point = "see", "win_piece"
        elif _loses_material(engine, board, ply.uci, mover):
            skill, point = "safe", "save_piece"
        else:
            return None
    drill = _drill("find", skill, point, ply.fen, color_name, line, ply.uci, mate_in,
                   game, date, ply.number)
    if judge_move(engine, drill, ply.fen, ply.uci).passed:
        return None  # the move was fine; the position may still serve as a finish
    return drill


def _line_wins_material(board: chess.Board, line: list[str], mover: chess.Color) -> bool:
    """The line wins MIN_GAIN points at its first quiet position.

    A line cut off before it settles is judged on what it shows: it wins when its first
    move takes a knight or bigger, or when the material after its last move is up by MIN_GAIN.
    """
    gain = line_gain(board, line, mover)
    if gain is not None:
        return gain >= MIN_GAIN
    played = board.copy(stack=False)
    try:
        moves = [chess.Move.from_uci(uci) for uci in line]
        if moves and board.is_capture(moves[0]):
            victim = board.piece_at(moves[0].to_square)
            if victim and PIECE_POINTS.get(victim.piece_type, 0) >= 3:
                return True
        for move in moves:
            played.push(move)  # an illegal move: the line proves nothing
    except ValueError:
        return False
    return material_balance(played, mover) - material_balance(board, mover) >= MIN_GAIN


def _quiet_playable(engine, board: chess.Board, win: float, best_line: list[str],
                    mover: chess.Color) -> bool:
    """A quiet drill needs a position that is not nearly lost, where nothing can be won.

    "Nothing was wrong here" is false when the best move takes a piece, and a lost
    position is no place to practise a sensible move. The first search is not trusted
    alone: the position must also be quiet at every depth in CHECK_DEPTHS, searched with
    the engine's memory cleared (a warm search can show only the quiet one of two equal
    moves) and over CHECK_LINES moves: no move about as good as the best may win material.
    """
    if win < max(ALREADY_LOST, QUIET_MIN_WIN):
        return False
    if _line_wins_material(board, best_line, mover):
        return False
    for depth in CHECK_DEPTHS:
        infos = engine.analyse(board, chess.engine.Limit(depth=depth), multipv=CHECK_LINES,
                               game=object())  # a new game token: the engine forgets earlier searches
        if not infos:
            return False
        wins = [win_chance(i["score"].pov(mover).score(mate_score=MATE_SCORE)) for i in infos]
        for info, w in zip(infos, wins):
            if w >= wins[0] - QUIET_TOLERANCE and _line_wins_material(
                    board, [m.uci() for m in info.get("pv", [])], mover):
                return False
    return True


def needs_recheck(drill: Drill) -> bool:
    """Whether a stored drill is of a kind whose rules can change (see DRILL_RULES)."""
    return (drill.kind in ("quiet", "opening")
            or (drill.kind in ("find", "replay") and drill.point == "win_piece"))


def still_valid(engine, drill: Drill) -> bool:
    """Whether a stored drill still meets the rules for making drills (see DRILL_RULES)."""
    if drill.kind == "opening":
        from src.trainer.openings import call_position  # openings imports this module

        call = call_position(engine, chess.Board(drill.fen))
        return call is not None and call.answer == (drill.opening or {}).get("answer")
    if drill.kind == "quiet":
        board = chess.Board(drill.fen)
        mover = board.turn
        best = evaluate(engine, board, mover)
        return bool(best.pv) and _quiet_playable(
            engine, board, best.win, [m.uci() for m in best.pv], mover)
    if drill.kind in ("find", "replay") and drill.point == "win_piece":
        board = chess.Board(drill.replay["mistake_fen"] if drill.replay else drill.fen)
        try:
            return wins_material_deeper(engine, board, drill.best_uci, board.turn)
        except ValueError:  # the stored move does not fit the position
            return False
    return True


def _quiet_drill(engine, game, color_name, ply: _Ply, date: str) -> Drill | None:
    board = chess.Board(ply.fen)
    mover = board.turn
    infos = engine.analyse(board, chess.engine.Limit(depth=CONFIRM_DEPTH), multipv=QUIET_MIN_MOVES + 1)
    if len(infos) < QUIET_MIN_MOVES or not infos[0].get("pv"):
        return None
    scores = [i["score"].pov(mover) for i in infos]
    mate = scores[0].mate()
    if mate is not None and abs(mate) <= 3:  # a mate within three moves, for either side
        return None
    wins = [win_chance(s.score(mate_score=MATE_SCORE)) for s in scores]
    if sum(w >= wins[0] - QUIET_TOLERANCE for w in wins) < QUIET_MIN_MOVES:
        return None
    line = [m.uci() for m in infos[0]["pv"]]
    if not _quiet_playable(engine, board, wins[0], line, mover):
        return None
    return _drill("quiet", "see", "none", ply.fen, color_name, line, ply.uci, None,
                  game, date, ply.number)


def _quiet_candidates(plies: list[_Ply], analysis, owner_indexes: list[int]) -> list[int]:
    """Owner moves after move 5 that lost almost nothing, with no mate seen and no check."""
    return [
        i for i in owner_indexes
        if plies[i].number > QUIET_AFTER_MOVE
        and analysis.moves[i].win_loss < QUIET_MAX_LOSS
        and abs(analysis.moves[i].eval_before) < MATE_SCORE - 20
        and not chess.Board(plies[i].fen).is_check()
    ]


def _enemy_units(board: chess.Board, color: chess.Color) -> int:
    return sum(1 for p in board.piece_map().values()
               if p.color != color and p.piece_type != chess.KING)


def _finish_drill(engine, game, color_name, analysis, plies, owner: chess.Color,
                  date: str) -> Drill | None:
    """The first position in the game where the win is nearly certain and close to the end."""
    for ply, move in zip(plies, analysis.moves):
        if move.color != color_name:
            continue
        sign = 1 if owner == chess.WHITE else -1
        if win_chance(sign * move.eval_before) < FINISH_WIN - 0.05:  # quick scan says not yet
            continue
        board = chess.Board(ply.fen)
        few = _enemy_units(board, owner) <= FINISH_MAX_UNITS
        scan_mate = sign * move.eval_before >= MATE_SCORE - 20
        if not (few or scan_mate):
            continue
        best = evaluate(engine, board, owner)
        mate_in = moves_to_mate(best.mate)
        mating = mate_in is not None and mate_in <= FINISH_MATE_MOVES
        if best.win < FINISH_WIN or not best.pv or not (few or mating):
            continue
        return _drill("finish", "convert", "mate" if mating else "none", ply.fen, color_name,
                      [m.uci() for m in best.pv], ply.uci, mate_in if mating else None,
                      game, date, ply.number)
    return None


def _replay_drill(find: Drill, plies: list[_Ply], index: int, owner_indexes: list[int]) -> Drill:
    """Start two owner moves before the mistake (later only when the game is too short)."""
    position = owner_indexes.index(index)
    start = owner_indexes[max(0, position - REPLAY_OWNER_MOVES_BEFORE)]
    moves = [p.uci for p in plies[start:index]]
    return Drill(
        id=drill_id("replay", plies[start].fen), skill=find.skill, kind="replay",
        fen=plies[start].fen, color=find.color, best_uci=find.best_uci,
        best_line=find.best_line, played_uci=find.played_uci, mate_in=find.mate_in,
        point=find.point, game_url=find.game_url, game_date=find.game_date,
        move_number=plies[start].number,
        # best_uci and best_line belong to the position of the mistake, `mistake_fen`
        replay={"moves": moves, "mistake_fen": find.fen, "mistake_id": find.id},
    )


def _drills_of_game(engine, game, analysis, username: str, wants_replay: bool) -> list[Drill]:
    """The drills of one game: finds, quiet drills, a replay, then a finish."""
    plies = _plies(game.pgn)
    if plies is None or len(plies) != len(analysis.moves):
        return []  # the analysis does not belong to this text
    color_name = game.player_color(username)
    owner = chess.WHITE if color_name == "white" else chess.BLACK
    date = _game_date(_headers(game.pgn))
    owner_indexes = [i for i, m in enumerate(analysis.moves) if m.color == color_name]

    finds, quiets, replays = [], [], []
    first_find = None
    for i in owner_indexes:
        m = analysis.moves[i]
        if m.fen and (m.win_loss >= BIG_MISTAKE or m.missed_mate_in_one):
            drill = _find_drill(engine, game, color_name, plies[i], date)
            if drill:
                finds.append(drill)
                if first_find is None:
                    first_find = (drill, i)
    if first_find and wants_replay:
        find, index = first_find
        replays.append(_replay_drill(find, plies, index, owner_indexes))

    eligible = _quiet_candidates(plies, analysis, owner_indexes)
    random.Random(game.url).shuffle(eligible)
    for i in eligible[:QUIET_TRIES_PER_GAME]:
        drill = _quiet_drill(engine, game, color_name, plies[i], date)
        if drill:
            quiets.append(drill)
            if len(quiets) == QUIET_PER_GAME:
                break

    finish = _finish_drill(engine, game, color_name, analysis, plies, owner, date)
    return finds + quiets + replays + ([finish] if finish else [])


def make_drills(games: list, analyses: list, username: str,
                engine: chess.engine.SimpleEngine, extra_engines=(), on_game=None) -> list[Drill]:
    """Turn analysed games into drills.

    Games are handled in order: games the owner did not win first (so their finishes are
    stored first), then the others. `on_game(game, drills)` is called for each game, in
    that order, as soon as its drills and those of the games before it are ready, so the
    caller can save them: a stopped run loses only the games still being worked on. A game
    that cannot be used gets an empty list. A drill whose position an earlier game gave
    already is left out. `extra_engines` work on other games at the same time; an engine
    does one game at a time. Returns every drill handed over.
    """
    by_url = {a.game_url: a for a in analyses}
    usable = [g for g in games if g.url in by_url and g.player_color(username)]
    ended = {g.url: _end_time(_headers(g.pgn)) for g in usable}
    newest = {g.url for g in sorted(
        usable, key=lambda g: ended[g.url] or datetime.min.replace(tzinfo=timezone.utc),
        reverse=True)[:REPLAY_GAMES]}
    usable_urls = {g.url for g in usable}
    ordered = sorted(games, key=lambda g: g.url in usable_urls and g.player_result(username) == "win")

    def make(engine, game) -> list[Drill]:
        if game.url not in usable_urls:
            return []
        return _drills_of_game(engine, game, by_url[game.url], username, game.url in newest)

    engines = [engine, *extra_engines]
    idle: queue.Queue = queue.Queue()
    for e in engines:
        idle.put(e)

    def work(game) -> list[Drill]:
        e = idle.get()
        try:
            return make(e, game)
        finally:
            idle.put(e)

    taken: dict[str, Drill] = {}
    pool = ThreadPoolExecutor(max_workers=len(engines))
    try:
        futures = [pool.submit(work, g) for g in ordered]
        for game, future in zip(ordered, futures):
            fresh = []
            for d in future.result():
                if d.id not in taken:
                    taken[d.id] = d
                    fresh.append(d)
            if on_game:
                on_game(game, fresh)
    except BaseException:  # the caller closes the engines, which ends the games still running
        pool.shutdown(wait=False, cancel_futures=True)
        raise
    pool.shutdown()
    return list(taken.values())


# --- Basic mates ---

def _basic(fen: str, best: str) -> Drill:
    board = chess.Board(fen)
    return Drill(
        id=drill_id("basic", fen), skill="convert", kind="basic", fen=fen, color="white",
        best_uci=best, best_line=[best], played_uci="", mate_in=None, point="mate",
        game_url="", game_date="", move_number=board.fullmove_number,
    )


# White to move; the lone black king is not in check. Best moves from Stockfish.
BASIC_MATES: list[Drill] = [
    _basic("8/8/8/4k3/8/8/8/4K2Q w - - 0 1", "h1c6"),  # king and queen
    _basic("8/8/4k3/8/8/2K5/8/6Q1 w - - 0 1", "g1g6"),
    _basic("7k/8/8/8/8/5Q2/8/K7 w - - 0 1", "f3b7"),
    _basic("8/8/8/4k3/8/8/8/R3K3 w - - 0 1", "a1a7"),  # king and rook
    _basic("8/8/3k4/8/8/5K2/8/7R w - - 0 1", "f3e4"),
    _basic("8/4k3/8/8/8/8/R7/4K3 w - - 0 1", "a2a6"),
    _basic("8/8/4k3/8/8/8/R7/1R2K3 w - - 0 1", "b1b6"),  # two rooks
    _basic("8/3k4/8/8/8/8/1R3R2/4K3 w - - 0 1", "b2b6"),
    _basic("8/8/8/3k4/8/2K5/8/R6R w - - 0 1", "h1h5"),
]
