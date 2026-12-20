"""Opening drills: "keep your setup or react?" from the player's own games.

When the opponent leaves the expected path, the owner either keeps playing the setup
(Catalan as White, Pirc as Black) or must answer what the opponent just did. This module
finds those moments in saved games, works out the provable answer with the engine, and
makes drills of them. The reply cards (openings_cards.py) are shown after each item.

Everything before the final answer is a fixed rule on the move list and the analysis
cache; only "keep or react" uses the engine (see call_position).
"""

import io
import json
import queue
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from typing import Callable, NamedTuple, Sequence

import chess
import chess.engine
import chess.pgn

from src.scoring import ALREADY_LOST, MATE_SCORE, MIN_GAIN, MISTAKE, PASS_TOLERANCE, win_chance
from src.trainer.drills import (
    Drill, _drill, _end_time, _game_date, _headers, _loses_material, drill_id, line_gain,
    pos_key, wins_material_deeper,
)
from src.trainer.judge import CONFIRM_DEPTH, RECHECK_DEPTH, evaluate, moves_to_mate
from src.trainer.openings_cards import CARDS, PIRC_CHECKLIST
from src.trainer.store import drop_from_saved_session

OPENING_RULES = 1  # raised when the rules in this module change: old drills are checked, games rescanned
SETUP = {
    "white": ("d2d4", "c2c4", "g1f3", "g2g3", "f1g2", "e1g1"),   # the Catalan
    "black": ("d7d6", "g8f6", "g7g6", "f8g7", "e8g8"),           # the Pirc
}
MISTAKE_WINDOW = 6  # owner moves looked at for a mistake moment, counting the deviation moment
LAST_MOVE = 15  # a mistake moment is no later than this move number
BORDER_BAND = 0.02  # a loss this close to PASS_TOLERANCE or MISTAKE is searched again, deeper
EPS = 1e-9  # so that a loss of exactly 0.05 or 0.10 is not decided by rounding noise
FEW_GAMES = 5  # a record with fewer games is called a rough guide

OPENING_HINT = "What did your opponent's last move attack? Can anything be taken for free?"
PLAN_PROMPT = "Your opponent left the usual path. Keep your setup or react?"
MOVE_PROMPT = "Which move?"


class Unreadable(ValueError):
    """The game text cannot be read."""


# --- Reading games ---

def read_moves(game) -> list[str] | None:
    """The moves of a standard game in UCI; None when it is not standard chess.

    Standard means the Chess.com rules field is "chess" and the text has no SetUp or FEN
    header. Raises Unreadable when the text cannot be read.
    """
    if game.rules != "chess":
        return None
    try:
        parsed = chess.pgn.read_game(io.StringIO(game.pgn or ""))
    except Exception as e:  # python-chess raises various errors on broken text
        raise Unreadable(str(e)) from e
    if parsed is None:
        raise Unreadable("no game text")
    headers = parsed.headers
    if "FEN" in headers or headers.get("SetUp") == "1" or headers.get("Variant", "Standard") != "Standard":
        return None
    if parsed.errors:
        raise Unreadable(str(parsed.errors[0]))
    return [m.uci() for m in parsed.mainline_moves()]


class Step(NamedTuple):
    board: chess.Board  # the position before the move
    move: chess.Move


def steps_of(ucis: Sequence[str]) -> list[Step]:
    """Replay a game. Raises ValueError for a move that is not legal."""
    board = chess.Board()
    steps = []
    for uci in ucis:
        move = chess.Move.from_uci(uci)
        if move not in board.legal_moves:
            raise ValueError(f"Illegal move {uci} in {board.fen()}")
        steps.append(Step(board.copy(stack=False), move))
        board.push(move)
    return steps


# --- Triggers: the first opponent move that matches a card's pattern ---

def _opponent_plies(steps: list[Step], color: str, limit: int) -> range:
    """Indexes of the opponent's first `limit` moves."""
    first = 1 if color == "white" else 0
    return range(first, min(len(steps), first + 2 * limit), 2)


def _first(steps: list[Step], color: str, limit: int, test: Callable[[Step], bool]) -> int | None:
    for i in _opponent_plies(steps, color, limit):
        if test(steps[i]):
            return i
    return None


def _opens(steps: list[Step], uci: str) -> bool:
    return bool(steps) and steps[0].move.uci() == uci


def _piece_to(step: Step, piece_type: chess.PieceType, square: chess.Square) -> bool:
    return step.board.piece_type_at(step.move.from_square) == piece_type and step.move.to_square == square


def _w_nc6(steps):
    return 1 if _opens(steps, "d2d4") and len(steps) > 1 and steps[1].move.uci() == "b8c6" else None


def _pawn_push_to_e5(step: Step) -> bool:
    return (_piece_to(step, chess.PAWN, chess.E5)
            and chess.square_file(step.move.from_square) == chess.square_file(chess.E5))


def _w_e5(steps):
    return _first(steps, "white", 3, _pawn_push_to_e5) if _opens(steps, "d2d4") else None


def _w_bg4(steps):
    if not _opens(steps, "d2d4"):
        return None
    i = _first(steps, "white", 10, lambda s: _piece_to(s, chess.BISHOP, chess.G4))
    if i is None:
        return None
    knight = steps[i].board.piece_at(chess.F3)
    return i if knight == chess.Piece(chess.KNIGHT, chess.WHITE) else None


def _w_e6(steps):
    return 1 if (_opens(steps, "d2d4") and len(steps) > 1 and steps[1].move.uci() == "e7e6") else None


def _b_queen(steps):
    if not _opens(steps, "e2e4"):
        return None
    return _first(steps, "black", 6, lambda s: any(_piece_to(s, chess.QUEEN, sq) for sq in (chess.F3, chess.H5)))


def _b_f4(steps):
    if not _opens(steps, "e2e4"):
        return None
    return _first(steps, "black", 5, lambda s: s.move.uci() == "f2f4")


def _b_bb5(steps):
    return _first(steps, "black", 8,
                  lambda s: _piece_to(s, chess.BISHOP, chess.B5) and s.board.gives_check(s.move))


def _b_d4(steps):
    return 0 if _opens(steps, "d2d4") else None


# Each card's trigger: the index of the trigger move in the move list, or None.
TRIGGERS: dict[str, Callable[[list[Step]], int | None]] = {
    "W_Nc6": _w_nc6, "W_e5": _w_e5, "W_Bg4": _w_bg4, "W_e6": _w_e6,
    "B_queen": _b_queen, "B_f4": _b_f4, "B_Bb5": _b_bb5, "B_d4": _b_d4,
}


@dataclass(frozen=True)
class Trigger:
    card: str
    ply: int  # index of the trigger move


def find_triggers(color: str, ucis: Sequence[str]) -> list[Trigger]:
    """The cards of `color` whose trigger appears in the game. Raises ValueError on a bad move."""
    steps = steps_of(ucis)
    out = []
    for card in CARDS.values():
        if card.side == color:
            ply = TRIGGERS[card.key](steps)
            if ply is not None:
                out.append(Trigger(card.key, ply))
    return out


# --- Deviation and mistake moments ---

def setup_moves(board: chess.Board, color: str) -> list[chess.Move]:
    """The owner's setup moves that are legal in `board`."""
    legal = board.legal_moves
    return [m for m in map(chess.Move.from_uci, SETUP[color]) if m in legal]


def _still_in_setup(steps: list[Step], color: str, before: int) -> bool:
    """Every owner move before `before` was a setup move, or was made when no setup move was legal."""
    for j in range(0 if color == "white" else 1, before, 2):
        available = setup_moves(steps[j].board, color)
        if available and steps[j].move not in available:
            return False
    return True


@dataclass(frozen=True)
class Candidate:
    card: str
    trigger: int  # index of the trigger move
    ply: int  # index of the owner move the position is before
    moment: str  # deviation | mistake


def candidates(color: str, ucis: Sequence[str], win_loss: Sequence[float | None] | None = None) -> list[Candidate]:
    """The practice positions of one game. `win_loss` is the analysis per move, when there is one."""
    steps = steps_of(ucis)
    found: list[Candidate] = []
    for card in CARDS.values():
        if card.side != color:
            continue
        trigger = TRIGGERS[card.key](steps)
        if trigger is None or trigger + 1 >= len(steps):
            continue
        first = trigger + 1  # the deviation moment: the owner to move after the trigger move
        in_setup = _still_in_setup(steps, color, first)
        if in_setup:
            found.append(Candidate(card.key, trigger, first, "deviation"))
        if win_loss:
            for j in range(first, min(len(steps), first + 2 * MISTAKE_WINDOW), 2):
                if steps[j].board.fullmove_number > LAST_MOVE:
                    break
                if j < len(win_loss) and win_loss[j] is not None and win_loss[j] >= MISTAKE:
                    if j != first or not in_setup:  # the deviation moment is not used twice
                        found.append(Candidate(card.key, trigger, j, "mistake"))
                    break
    owner: dict[str, Candidate] = {}
    for c in found:  # one card per position: the one whose trigger came last
        key = pos_key(steps[c.ply].board.fen())
        if key not in owner or c.trigger > owner[key].trigger:
            owner[key] = c
    order = list(CARDS)
    return sorted(owner.values(), key=lambda c: (c.ply, order.index(c.card)))


# --- The keep-or-react answer ---

@dataclass(frozen=True)
class Call:
    answer: str  # keep | react | none (no setup move is legal: only "Which move?" is asked)
    win: float  # the best win chance
    best_uci: str
    best_line: list[str]
    mate: int | None
    setup_move: str | None  # the best setup move, UCI
    setup_loss: float | None  # what it gives away
    depth: int  # the depth that decided


def decide(best_win: float, setup_win: float) -> str:
    """keep when the best setup move loses at most PASS_TOLERANCE, react at MISTAKE or more."""
    loss = best_win - setup_win
    if loss <= PASS_TOLERANCE + EPS:
        return "keep"
    if loss >= MISTAKE - EPS:
        return "react"
    return "unclear"


def _near_a_line(loss: float) -> bool:
    return any(abs(loss - line) <= BORDER_BAND + EPS for line in (PASS_TOLERANCE, MISTAKE))


def _best_setup(engine, board: chess.Board, moves: list[chess.Move], depth: int) -> tuple[float, chess.Move]:
    mover = board.turn
    best_win, best_move = -1.0, moves[0]
    for move in moves:
        info = engine.analyse(board, chess.engine.Limit(depth=depth), root_moves=[move])
        win = win_chance(info["score"].pov(mover).score(mate_score=MATE_SCORE))
        if win > best_win:
            best_win, best_move = win, move
    return best_win, best_move


def call_position(engine, board: chess.Board) -> Call | None:
    """Keep or react in `board` for the side to move; None when the position cannot be used.

    Not used: already lost (below ALREADY_LOST), or unclear (the best setup move loses
    between PASS_TOLERANCE and MISTAKE). A close call is searched again at RECHECK_DEPTH,
    and the deeper result decides.
    """
    mover = board.turn
    color = "white" if mover == chess.WHITE else "black"
    best = evaluate(engine, board, mover, CONFIRM_DEPTH)
    if best.win < ALREADY_LOST or not best.pv:
        return None
    moves = setup_moves(board, color)
    if not moves:
        line = [m.uci() for m in best.pv]
        return Call("none", best.win, line[0], line, best.mate, None, None, CONFIRM_DEPTH)
    setup_win, setup_move = _best_setup(engine, board, moves, CONFIRM_DEPTH)
    depth = CONFIRM_DEPTH
    if _near_a_line(best.win - setup_win):
        best = evaluate(engine, board, mover, RECHECK_DEPTH)
        if best.win < ALREADY_LOST or not best.pv:
            return None
        setup_win, setup_move = _best_setup(engine, board, moves, RECHECK_DEPTH)
        depth = RECHECK_DEPTH
    answer = decide(best.win, setup_win)
    if answer == "unclear":
        return None
    line = [m.uci() for m in best.pv]
    return Call(answer, best.win, line[0], line, best.mate, setup_move.uci(),
                round(max(0.0, best.win - setup_win), 3), depth)


# --- Making drills ---

def _point(engine, board: chess.Board, call: Call, played: str, mate_in: int | None) -> str:
    """What the best move provably does: mate | win_piece | save_piece | none."""
    if mate_in is not None:
        return "mate"
    mover = board.turn
    gain = line_gain(board, call.best_line, mover)
    if gain is not None and gain >= MIN_GAIN and wins_material_deeper(engine, board, call.best_uci, mover):
        return "win_piece"
    if played and _loses_material(engine, board, played, mover):
        return "save_piece"
    return "none"


def make_drill(engine, game, color_name: str, board: chess.Board, played: str, last: str | None,
               date: str, call: Call, candidate: Candidate) -> Drill:
    mate_in = moves_to_mate(call.mate)
    if mate_in is not None and mate_in > 3:
        mate_in = None
    point = _point(engine, board, call, played, mate_in)
    drill = _drill("opening", "opening", point, board.fen(), color_name, call.best_line, played,
                   mate_in, game, date, board.fullmove_number)
    return replace(
        drill,
        id=drill_id("opening", pos_key(board.fen())),  # the same position in two games is one drill
        opening={"answer": call.answer, "card": candidate.card, "moment": candidate.moment,
                 "setup": call.setup_move, "loss": call.setup_loss, "last": last, "depth": call.depth},
    )


def drills_of_game(engine, game, analysis, username: str) -> list[Drill]:
    """The opening drills of one game. Raises Unreadable when the game text cannot be read."""
    color = game.player_color(username)
    if color is None:
        return []
    ucis = read_moves(game)
    if ucis is None:
        return []
    loss = None
    if analysis is not None and len(analysis.moves) == len(ucis):
        loss = [m.win_loss for m in analysis.moves]
    try:
        steps = steps_of(ucis)
        found = candidates(color, ucis, loss)
    except ValueError as e:
        raise Unreadable(str(e)) from e
    date = _game_date(_headers(game.pgn))
    out = []
    for cand in found:
        board = steps[cand.ply].board
        call = call_position(engine, board)
        if call is None:
            continue
        last = steps[cand.ply - 1].move.uci() if cand.ply else None
        out.append(make_drill(engine, game, color, board, steps[cand.ply].move.uci(), last, date, call, cand))
    return out


# --- Scanning saved games ---

@dataclass
class ScanResult:
    added: int = 0
    skipped: list[str] | None = None
    dropped: int = 0


def _newest_first(game) -> float:
    ended = _end_time(_headers(game.pgn))
    if ended:
        return -ended.timestamp()
    try:
        return -datetime.strptime(game.date or "", "%Y.%m.%d").replace(tzinfo=timezone.utc).timestamp()
    except ValueError:
        return 0.0


def unscanned(store, games: list, username: str) -> list:
    """The games not yet scanned under the current OPENING_RULES."""
    done = set(json.loads(store.get_meta(f"opening_scan_{OPENING_RULES}") or "[]"))
    return [g for g in games if g.url not in done and g.player_color(username)]


def _recheck_stored(store, engine) -> int:
    """After a change of OPENING_RULES: drop stored opening drills whose answer no longer holds."""
    from src.trainer.drills import still_valid

    key = f"opening_checked_{OPENING_RULES}"
    if store.get_meta(key) is not None:
        return 0
    saved = store.load_session()
    held = {i["drill"]["id"] for i in saved["items"][saved["index"]:]} if (
        saved and not saved.get("done") and "index" in saved) else set()
    dropped = 0
    for drill in [d for d in store.all_drills() if d.kind == "opening"]:
        if not still_valid(engine, drill):
            store.drop_drill(drill.id, keep_row=drill.id in held)  # the saved session may still record it
            dropped += 1
    if dropped:
        drop_from_saved_session(store)
    store.set_meta(key, "1")
    return dropped


def scan_games(store, engine, games: list, analyses: list, username: str, extra_engines=(),
               progress: Callable[[int, int], None] | None = None) -> ScanResult:
    """Find opening drills in every game not yet scanned, newest first, saving as it goes.

    Progress is kept in the store (meta key opening_scan_<OPENING_RULES>: the games
    scanned), so a stopped scan carries on where it was. A position found in several games
    is stored once, from the newest. Games that cannot be read are listed in the result.
    """
    result = ScanResult(skipped=[])
    result.dropped = _recheck_stored(store, engine)
    key = f"opening_scan_{OPENING_RULES}"
    done = set(json.loads(store.get_meta(key) or "[]"))
    todo = sorted(unscanned(store, games, username), key=_newest_first)
    by_url = {a.game_url: a for a in analyses}
    known = {d.id: d for d in store.all_drills() if d.kind == "opening"}
    taken: set[str] = set()

    engines = [engine, *extra_engines]
    idle: queue.Queue = queue.Queue()
    for e in engines:
        idle.put(e)

    def work(game) -> list[Drill]:
        e = idle.get()
        try:
            return drills_of_game(e, game, by_url.get(game.url), username)
        finally:
            idle.put(e)

    pool = ThreadPoolExecutor(max_workers=len(engines))
    try:
        futures = [pool.submit(work, g) for g in todo]
        for i, (game, future) in enumerate(zip(todo, futures), start=1):
            try:
                drills = future.result()
            except Unreadable:
                result.skipped.append(game.url)
                drills = []
            fresh = []
            for d in drills:
                prior = known.get(d.id)
                if d.id in taken or (prior and prior.game_date > d.game_date):
                    continue  # stored from a newer game
                taken.add(d.id)
                fresh.append(d)
            if fresh:
                result.added += store.add_drills(fresh)
            done.add(game.url)
            store.set_meta(key, json.dumps(sorted(done)))
            if progress:
                progress(i, len(todo))
    except BaseException:  # the caller closes the engines, which ends the games still running
        pool.shutdown(wait=False, cancel_futures=True)
        raise
    pool.shutdown()
    return result


# --- Records ---

@dataclass(frozen=True)
class Record:
    games: int
    wins: int
    draws: int
    losses: int

    @property
    def score(self) -> float:
        return (self.wins + 0.5 * self.draws) / self.games if self.games else 0.0

    def text(self) -> str:
        noun = "game" if self.games == 1 else "games"
        parts = [f"{self.games} {noun}", f"won {self.wins}"]
        if self.draws:
            parts.append(f"drew {self.draws}")
        parts.append(f"lost {self.losses}")
        text = "Your record: " + ", ".join(parts)
        if self.games:
            text += f" (score {self.score:.2f})"
        if self.games < FEW_GAMES:
            text += "; few games, so this is a rough guide."
        return text


def record(card_key: str, games: list, username: str) -> Record:
    """The owner's results in standard games where the card's trigger came up."""
    card = CARDS[card_key]
    counts = {"win": 0, "draw": 0, "loss": 0}
    for game in games:
        if game.player_color(username) != card.side:
            continue
        try:
            ucis = read_moves(game)
            if ucis is None or TRIGGERS[card_key](steps_of(ucis)) is None:
                continue
        except ValueError:  # an unreadable game
            continue
        counts[game.player_result(username)] += 1
    return Record(sum(counts.values()), counts["win"], counts["draw"], counts["loss"])


# --- Card text for the page ---

def card_title(key: str) -> str:
    return CARDS[key].title if key in CARDS else PIRC_CHECKLIST.title


def card_lines(key: str, rec: Record | None = None) -> list[str]:
    """The card as plain lines for the page. A coach line is marked as advice."""
    card = CARDS[key]

    def line(prefix: str, claim) -> str:
        return f"{'Advice' if claim.label == 'coach' else prefix}: {claim.text}"

    lines = [f"When it applies: {card.applies}", line("Rule", card.rule)]
    lines += [line("Plan", c) for c in card.plan]
    lines.append(line("Idea", card.idea))
    lines += [line("Watch out", c) for c in card.trap]
    lines += [line("Measured", c) for c in card.notes]
    if rec is not None:
        lines.append(rec.text())
    return lines
