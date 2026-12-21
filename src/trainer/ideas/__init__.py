"""Idea mastery: the seven ideas, their content dataclasses and the checks run at server start.

The format and the rules are in docs/superpowers/specs/2026-12-20-idea-mastery-design.md. Content is
fixed data, one module per idea (loose_pieces.py ...), plus a Spot puzzle file per idea in puzzles/.
Claim, Check and LABELS are the ones of the opening cards (src/trainer/openings_cards.py).
"""

import json
import logging
from dataclasses import dataclass
from pathlib import Path

import chess

from src.trainer.drills import MIN_GAIN, PIECE_POINTS, material_balance, pos_key
from src.trainer.openings_cards import LABELS, Check, Claim

# --- Constants (spec, "Constants") ---

KNOW_ITEMS, KNOW_PASS = 5, 4
EXPLAIN_ITEMS, EXPLAIN_PASS = 5, 4
EXPLAIN_MAX_MOVES = 5
EXCHANGE_PLIES = 8  # how far the exchanges are followed (captures, and the answers to a check) to see whether a gain stands
EXPLAIN_ONE_MOVERS = 1  # items of a test whose proof is one owner move; the others need two or more
SPOT_ITEMS, SPOT_PASS = 10, 8
SPOT_CLOCK = 30  # seconds
SPOT_PRACTICE_CLOCKS = (60, 45)
GRACE = 1.0  # seconds the page is allowed over the clock
RETEST_DAYS = (7, 21, 56)  # after passed_on
REST_AFTER_FAILS = 3
REST_DAYS = 7
MAX_TEST_TRIES_PER_DAY = 2
MIN_KNOW_BANK, MIN_EXPLAIN_BANK = 20, 20  # 20 Explain items: a learn test and three retests draw unseen ones
MIN_MULTI_EXPLAIN = 16  # of them, items whose proof takes two or more owner moves (4 tests of 5, one one-mover each)
MIN_KNOW_PER_TYPE = 6
REUSE_AFTER_DAYS = 21  # Know and Explain
PUZZLE_REUSE_DAYS = 60
TRY_MAX_PLIES = 12
IDEA_MINUTES = 15
SLIP_MIN = 10  # chances, or games, before the real games can say "slipping"
MAX_STORED_LINE_MOVES = 4  # punisher moves a stored Explain line may need
PUZZLE_COUNT = 150
WAYS = ("A", "B", "C")
KNOW_TYPES = ("rule", "applies", "why")
STEP_ROLES = ("good", "bad", "reply")
GOAL_KINDS = ("mate", "material")
PUZZLE_DIR = Path(__file__).parent / "puzzles"
# What a Spot file really trains when that is not quite what the idea teaches (shown on the map).
SPOT_NOTES = {
    "converting": "Spot for this idea trains endgame finishing (promotion, endgame tactics, endgame mates), not "
                  "trading down when ahead. Trading down and stalemate are tested in Know and Explain.",
    "king_safety": "Spot for this idea trains defending your own king: almost always you face a real threat of "
                   "mate or of a king attack (the opponent is about to mate, or to win material with a series of "
                   "checks), and find the move that defends or escapes; a few puzzles start in check. The lowest-rated "
                   "ones start at 846 and are endgames. Winning an exposed king (the punishing side) is tested in "
                   "Explain.",
}

log = logging.getLogger(__name__)


# --- Content dataclasses ---

@dataclass(frozen=True)
class Goal:
    """What a line proves: a forced mate in `moves` (the punisher's moves), or a settled gain of `points`."""

    kind: str
    moves: int | None = None
    points: int | None = None


@dataclass(frozen=True)
class Step:
    uci: str
    text: Claim
    role: str  # good | bad | reply
    marks: tuple[str, ...] = ()


@dataclass(frozen=True)
class LessonPosition:
    fen: str
    question: str
    steps: tuple[Step, ...]
    try_from: tuple[int, ...] = ()  # step indexes where "Try your own move" is offered
    source: str = "constructed"  # own:<game url> | lichess:<puzzle id> | constructed
    goal: Goal | None = None


@dataclass(frozen=True)
class Lesson:
    way: str  # A rule first, B own games, C contrast pairs
    title: str
    angle: str
    intro: tuple[Claim, ...]
    positions: tuple[LessonPosition, ...]


@dataclass(frozen=True)
class Option:
    text: str
    right: bool
    why: str


@dataclass(frozen=True)
class KnowItem:
    id: str
    type: str  # rule | applies | why
    question: str
    fen: str | None
    options: tuple[Option, ...]
    checks: tuple[Check, ...] = ()
    way: str | None = None


@dataclass(frozen=True)
class ExplainItem:
    id: str
    fen_before: str
    bad_uci: str
    line: tuple[str, ...]  # from the position after the bad move: the punisher first, then alternating
    goal: Goal
    max_moves: int
    source: str
    side_note: str


@dataclass(frozen=True)
class Review:
    date: str
    reviewers: tuple[str, ...]
    summary: str
    changes: str


@dataclass(frozen=True)
class Idea:
    key: str
    number: int
    title: str
    rule: Claim
    why: tuple[Claim, ...]
    applies: str
    not_applies: str
    lessons: tuple[Lesson, ...]
    know: tuple[KnowItem, ...]
    explain: tuple[ExplainItem, ...]
    spot_file: str
    habit: str
    review: Review | None = None


@dataclass(frozen=True)
class Puzzle:
    id: str
    fen: str  # shown to the player, after opponent_move
    lichess_fen: str  # before opponent_move
    opponent_move: str
    solution: tuple[str, ...]  # the player first, then alternating
    first: str
    also_ok: tuple[str, ...]
    rating: int
    themes: tuple[str, ...]


class PuzzleFileError(ValueError):
    """A puzzle file is missing or damaged."""


# --- Board helpers shared by the checks and the runtime ---

def punisher_moves(line) -> int:
    """How many moves of a stored line the punisher plays (it starts with the punisher)."""
    return (len(line) + 1) // 2  # a stored line may run on past the proof


def exchange_balance(board: chess.Board, color: chess.Color, plies: int = EXCHANGE_PLIES,
                     alpha: int = -999, beta: int = 999) -> int:
    """Material of `color` minus the other side's once the captures on the board are played out.

    Only captures (and promotions) are followed, and a side may stop capturing whenever it is not in check:
    a side in check must answer it, so every legal move is tried for it. Quiet moves, chases and checks that
    cost nothing change nothing here; what it shows is whether a gain on the board is about to be given back.
    """
    if board.is_checkmate():
        return 99 if board.turn != color else -99
    if board.is_stalemate():
        return 0
    stand = material_balance(board, color)
    if plies <= 0:
        return stand
    maximizing = board.turn == color
    if board.is_check():
        moves = list(board.legal_moves)
        best = -999 if maximizing else 999
    else:
        moves = [m for m in board.legal_moves if board.is_capture(m) or m.promotion]
        best = stand
        if maximizing:
            alpha = max(alpha, stand)
        else:
            beta = min(beta, stand)
        if alpha >= beta:
            return stand

    def order(move: chess.Move) -> int:  # the biggest victim by the smallest taker first
        victim = board.piece_at(move.to_square)
        return -10 * (PIECE_POINTS.get(victim.piece_type, 0) if victim else 1) + PIECE_POINTS.get(
            board.piece_at(move.from_square).piece_type, 0)

    for move in sorted(moves, key=order):
        board.push(move)
        value = exchange_balance(board, color, plies - 1, alpha, beta)
        board.pop()
        if maximizing:
            best = max(best, value)
            alpha = max(alpha, best)
        else:
            best = min(best, value)
            beta = min(beta, best)
        if alpha >= beta:
            break
    return best


def proof_reached(board: chess.Board, punisher: chess.Color, goal: Goal, start_balance: int,
                  replied: bool) -> bool:
    """Whether the board itself proves an Explain item.

    Checkmate of the other side proves any goal. A material goal is proved only on the board: after the
    owner's move and the engine's best reply (`replied`), the owner's material is up by the goal (and at
    least MIN_GAIN) on where the item began (`start_balance`, right after the bad move), and the exchanges
    on the board do not take it back (exchange_balance): a capture that is about to be recaptured, or a gain
    that a check is about to cost, does not count yet. A check that costs nothing, or a piece that is merely
    attacked while the owner is to move, does not stop the proof. What an engine line says would happen next
    never counts.
    """
    if board.is_checkmate():
        return board.turn != punisher
    if goal.kind == "mate" or not replied:
        return False
    now = material_balance(board, punisher)
    return now - start_balance >= max(MIN_GAIN, goal.points or 0) and exchange_balance(board, punisher) >= now


def stored_proof_moves(item: ExplainItem) -> int | None:
    """The owner moves after which the stored line proves the item on the board; None when it never does."""
    board = chess.Board(item.fen_before)
    board.push_uci(item.bad_uci)
    punisher, start = board.turn, material_balance(board, board.turn)
    owner = 0
    for k, uci in enumerate(item.line):
        board.push_uci(uci)
        owner += k % 2 == 0
        if proof_reached(board, punisher, item.goal, start, replied=k % 2 == 1):
            return owner
    return None


def one_mover(item: ExplainItem) -> bool:
    """An item the owner proves with a single move (the capture or the mate is the first move)."""
    return punisher_moves(item.line) == 1


def lesson_end_fen(position: LessonPosition) -> str:
    board = chess.Board(position.fen)
    for step in position.steps:
        board.push_uci(step.uci)
    return board.fen()


# --- Puzzle files ---

_puzzle_cache: dict[str, tuple[Puzzle, ...]] = {}


def _puzzle(raw: dict) -> Puzzle:
    return Puzzle(
        id=str(raw["id"]), fen=raw["fen"], lichess_fen=raw["lichess_fen"],
        opponent_move=raw["opponent_move"], solution=tuple(raw["solution"]), first=raw["first"],
        also_ok=tuple(raw.get("also_ok", ())), rating=int(raw["rating"]),
        themes=tuple(raw.get("themes", ())),
    )


def load_puzzles(key: str) -> tuple[Puzzle, ...]:
    """The Spot puzzles of an idea. Raises PuzzleFileError for a missing or damaged file."""
    if key in _puzzle_cache:
        return _puzzle_cache[key]
    path = PUZZLE_DIR / f"{key}.json"
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        puzzles = tuple(_puzzle(p) for p in raw["puzzles"])
        if not puzzles:
            raise ValueError("no puzzles")
        ids = [p.id for p in puzzles]
        if len(set(ids)) != len(ids):
            raise ValueError("a puzzle is listed twice")
        for p in puzzles:  # the board and the first move must be usable
            board = chess.Board(p.fen)
            if chess.Move.from_uci(p.first) not in board.legal_moves:
                raise ValueError(f"illegal first move in puzzle {p.id}")
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise PuzzleFileError(f"The puzzle file {path.name} cannot be used: {e}") from e
    _puzzle_cache[key] = puzzles
    return puzzles


def puzzle_problem(key: str) -> str | None:
    try:
        load_puzzles(key)
    except PuzzleFileError as e:
        return str(e)
    return None


# --- Structure checks (no engine) ---

def _claims_of(idea: Idea):
    yield idea.rule
    yield from idea.why
    for lesson in idea.lessons:
        yield from lesson.intro
        for pos in lesson.positions:
            for step in pos.steps:
                yield step.text
    for item in idea.know:
        for check in item.checks:
            yield Claim("", "engine", (check,))


def _legal_line(fen: str, ucis, what: str, problems: list[str]) -> chess.Board | None:
    try:
        board = chess.Board(fen)
    except ValueError:
        problems.append(f"{what}: cannot read the position {fen!r}")
        return None
    if not board.is_valid():
        problems.append(f"{what}: the position {fen!r} is not valid")
        return None
    for uci in ucis:
        try:
            move = chess.Move.from_uci(uci)
        except ValueError:
            problems.append(f"{what}: {uci!r} is not a move")
            return None
        if move not in board.legal_moves:
            problems.append(f"{what}: {uci} is illegal in {board.fen()}")
            return None
        board.push(move)
    return board


def validate(idea: Idea) -> list[str]:
    """Everything wrong with the idea's content that needs no engine; empty when it is fine."""
    p: list[str] = []
    name = idea.key
    if not idea.key or not idea.title or idea.number < 1:
        p.append(f"{name}: key, number or title missing")
    if idea.spot_file != f"{idea.key}.json":
        p.append(f"{name}: spot_file should be {idea.key}.json")
    if not idea.habit.strip() or not idea.applies.strip() or not idea.not_applies.strip():
        p.append(f"{name}: habit, applies and not_applies need text")
    for claim in (idea.rule, *idea.why):
        if claim.label not in LABELS or not claim.text.strip():
            p.append(f"{name}: bad claim {claim.text[:40]!r}")
    if not idea.why:
        p.append(f"{name}: no why")
    for claim in _claims_of(idea):
        if claim.label not in LABELS:
            p.append(f"{name}: unknown label {claim.label!r}")
        if bool(claim.checks) != (claim.label == "engine"):
            p.append(f"{name}: engine claims need checks and only they carry them: {claim.text[:50]!r}")
        for check in claim.checks:
            board = _legal_line(check.fen, (), f"{name} check", p)
            if board is not None:
                for san in (*check.good, *check.bad):
                    try:
                        board.parse_san(san)
                    except ValueError:
                        p.append(f"{name}: check move {san} is illegal in {check.fen}")

    ways = [lesson.way for lesson in idea.lessons]
    if ways != list(WAYS):
        p.append(f"{name}: lessons must be ways A, B and C in order, not {ways}")
    lesson_fens: dict[str, str] = {}
    for lesson in idea.lessons:
        if not 2 <= len(lesson.positions) <= 3:
            p.append(f"{name} {lesson.way}: a lesson has two or three positions")
        if not lesson.intro or not lesson.title or not lesson.angle:
            p.append(f"{name} {lesson.way}: title, angle and intro needed")
        for pos in lesson.positions:
            what = f"{name} {lesson.way} {pos.fen[:20]}"
            _legal_line(pos.fen, [s.uci for s in pos.steps], what, p)
            if not pos.steps or not pos.question:
                p.append(f"{what}: steps and a question needed")
            if any(s.role not in STEP_ROLES for s in pos.steps):
                p.append(f"{what}: a step has a bad role")
            if any(not 0 <= i < len(pos.steps) for i in pos.try_from):
                p.append(f"{what}: try_from is outside the steps")
            if pos.goal and (pos.goal.kind not in GOAL_KINDS):
                p.append(f"{what}: bad goal kind")
            key = pos_key(pos.fen)
            if key in lesson_fens:
                p.append(f"{what}: the position is also in lesson way {lesson_fens[key]}"
                         if lesson_fens[key] != lesson.way else f"{what}: the position is used twice")
            lesson_fens[key] = lesson.way

    if len(idea.know) < MIN_KNOW_BANK:
        p.append(f"{name}: {len(idea.know)} Know items, at least {MIN_KNOW_BANK} needed")
    for kind in KNOW_TYPES:
        if sum(i.type == kind for i in idea.know) < MIN_KNOW_PER_TYPE:
            p.append(f"{name}: fewer than {MIN_KNOW_PER_TYPE} Know items of type {kind}")
    test_fens: dict[str, str] = {}
    for item in idea.know:
        if item.type not in KNOW_TYPES or not item.question.strip():
            p.append(f"{item.id}: bad type or question")
        if len(item.options) != 4 or sum(o.right for o in item.options) != 1:
            p.append(f"{item.id}: needs exactly four options and one right")
        if any(not o.text.strip() or not o.why.strip() for o in item.options):
            p.append(f"{item.id}: every option needs text and a why")
        if len({o.text for o in item.options}) != len(item.options):
            p.append(f"{item.id}: two options read the same")
        if item.way is not None and item.way not in WAYS:
            p.append(f"{item.id}: bad way")
        if item.fen:
            _legal_line(item.fen, (), item.id, p)
            if pos_key(item.fen) in lesson_fens:
                p.append(f"{item.id}: its position is in a lesson")
            if pos_key(item.fen) in test_fens:
                p.append(f"{item.id}: its position is also in {test_fens[pos_key(item.fen)]}")
            test_fens[pos_key(item.fen)] = item.id
    if len(idea.explain) < MIN_EXPLAIN_BANK:
        p.append(f"{name}: {len(idea.explain)} Explain items, at least {MIN_EXPLAIN_BANK} needed")
    if sum(not one_mover(i) for i in idea.explain) < MIN_MULTI_EXPLAIN:
        p.append(f"{name}: fewer than {MIN_MULTI_EXPLAIN} Explain items that need two or more owner moves")
    for item in idea.explain:
        before = _legal_line(item.fen_before, (item.bad_uci,), item.id, p)
        line_ok = False
        if before is not None:
            line_ok = _legal_line(before.fen(), item.line, f"{item.id} line", p) is not None
        if not item.line or not item.side_note or not item.source:
            p.append(f"{item.id}: line, side_note and source needed")
        elif before is not None and line_ok:
            proof = stored_proof_moves(item)
            if proof is None or proof != punisher_moves(item.line):
                p.append(f"{item.id}: the stored line must end where the proof on the board does")
            if punisher_moves(item.line) > MAX_STORED_LINE_MOVES:
                p.append(f"{item.id}: the line needs more than {MAX_STORED_LINE_MOVES} owner moves: make it a lesson")
            if item.max_moves != min(EXPLAIN_MAX_MOVES, punisher_moves(item.line) + 1):
                p.append(f"{item.id}: max_moves should be the line's moves plus one")
        if item.goal.kind not in GOAL_KINDS:
            p.append(f"{item.id}: bad goal kind")
        elif item.goal.kind == "material" and (item.goal.points or 0) < 2:
            p.append(f"{item.id}: a material goal needs at least 2 points")
        elif item.goal.kind == "mate" and not item.goal.moves:
            p.append(f"{item.id}: a mate goal needs its moves")
        if not 1 <= item.max_moves <= EXPLAIN_MAX_MOVES:  # the engine tests check it against the line
            p.append(f"{item.id}: max_moves {item.max_moves} is out of range")
        key = pos_key(item.fen_before)
        if key in lesson_fens:
            p.append(f"{item.id}: its position is in a lesson")
        if key in test_fens:
            p.append(f"{item.id}: its position is also in {test_fens[key]}")
        test_fens[key] = item.id
    ids = [i.id for i in (*idea.know, *idea.explain)]
    if len(set(ids)) != len(ids):
        p.append(f"{name}: an item id is used twice")
    return p


def ready(idea: Idea) -> bool:
    """Whether the idea may be started: reviewed, and its content passes the structure checks."""
    return idea.review is not None and not validate(idea)


# --- The seven ideas, in the owner-approved order ---

IDEA_KEYS = ("loose_pieces", "forcing_moves", "mating_patterns", "converting",
             "king_safety", "react_to_threats", "pawn_breaks")
IMPORT_PROBLEMS: dict[str, str] = {}


def _load() -> tuple[Idea, ...]:
    import importlib

    found = []
    for key in IDEA_KEYS:
        try:
            found.append(importlib.import_module(f"src.trainer.ideas.{key}").IDEA)
        except Exception as e:  # a damaged module hides its idea only
            IMPORT_PROBLEMS[key] = f"{type(e).__name__}: {e}"
            log.warning("idea %s could not be loaded: %s", key, e)
    return tuple(found)


IDEAS: tuple[Idea, ...] = _load()
BY_KEY: dict[str, Idea] = {i.key: i for i in IDEAS}
