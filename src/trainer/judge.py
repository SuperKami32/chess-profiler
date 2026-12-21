"""Judging the owner's moves and safety answers with the engine."""

from dataclasses import dataclass
from typing import NamedTuple

import chess
import chess.engine

from src.scoring import DANGER, MATE_SCORE, MIN_GAIN, PASS_TOLERANCE, QUIET_TOLERANCE, win_chance

CONFIRM_DEPTH = 16  # confirming drill candidates and judging answers
RECHECK_DEPTH = 20  # a close call is searched again this deep
RECHECK_BAND = 0.07  # a loss this far beyond the tolerance counts as close
REPLY_DEPTH = 14  # the engine playing against the owner
PIECE_POINTS = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9}


class Evaluation(NamedTuple):
    win: float  # win chance for the asked side, 0 to 1
    mate: int | None  # moves to a forced mate: positive when the asked side mates, negative when mated
    pv: list[chess.Move]  # best line from the position


@dataclass(frozen=True)
class Verdict:
    passed: bool
    checkmate: bool  # the move itself is checkmate
    win_before: float  # win chance with the best move
    win_after: float  # win chance after the move played
    mate_after: int | None  # owner moves still needed to mate, None when no forced mate


@dataclass(frozen=True)
class SafetyVerdict:
    correct: bool
    worst_reply_uci: str | None  # the most dangerous reply; None when no reply is dangerous


def moves_to_mate(mate: int | None) -> int | None:
    """Own moves still needed to mate; None when the side is not the one mating."""
    return mate if mate is not None and mate > 0 else None


def evaluate(engine: chess.engine.SimpleEngine, board: chess.Board, color: chess.Color,
             depth: int = CONFIRM_DEPTH) -> Evaluation:
    """Win chance for `color` in `board`, searched to `depth`."""
    if board.is_checkmate():
        return Evaluation(0.0 if board.turn == color else 1.0, None, [])
    if board.is_game_over():
        return Evaluation(0.5, None, [])
    info = engine.analyse(board, chess.engine.Limit(depth=depth))
    score = info["score"].pov(color)
    return Evaluation(
        win_chance(score.score(mate_score=MATE_SCORE)), score.mate(), list(info.get("pv", [])),
    )


def _legal_move(board: chess.Board, uci: str) -> chess.Move:
    try:
        move = chess.Move.from_uci(uci)
    except ValueError:
        raise ValueError(f"Not a move: {uci!r}") from None
    if move not in board.legal_moves:
        raise ValueError(f"Illegal move {uci} in {board.fen()}")
    return move


def judge_move(engine: chess.engine.SimpleEngine, drill, fen: str, uci: str) -> Verdict:
    """Judge a move in `fen` by the drill's rules. Raises ValueError for an illegal move."""
    board = chess.Board(fen)
    move = _legal_move(board, uci)
    color = board.turn
    before = board.copy(stack=False)
    win_before = evaluate(engine, board, color).win
    board.push(move)
    if board.is_checkmate():
        return Verdict(True, True, win_before, 1.0, 0)
    after = evaluate(engine, board, color)
    mate_after = moves_to_mate(after.mate)

    tolerance = QUIET_TOLERANCE if drill.kind == "quiet" else PASS_TOLERANCE
    own_fen = drill.replay["mistake_fen"] if drill.replay else drill.fen
    same_move = uci == drill.best_uci and fen == own_fen

    def decide(win_b: float, win_a: float, mate_a: int | None) -> bool:
        if drill.mate_in == 1:
            return False  # only checkmate passes
        if drill.mate_in in (2, 3):
            return mate_a is not None and mate_a <= 3
        # a move that keeps a forced mate is never punished, whatever the search says
        return same_move or win_a >= win_b - tolerance or mate_a is not None

    passed = decide(win_before, after.win, mate_after)
    if not passed and drill.mate_in != 1:
        # Two depth-16 searches are noisy: a close call is judged again, deeper.
        close = (mate_after is not None if drill.mate_in in (2, 3)
                 else win_before - after.win < tolerance + RECHECK_BAND)
        if close:
            if drill.mate_in not in (2, 3):
                win_before = evaluate(engine, before, color, RECHECK_DEPTH).win
            after = evaluate(engine, board, color, RECHECK_DEPTH)
            mate_after = moves_to_mate(after.mate)
            passed = decide(win_before, after.win, mate_after)
    return Verdict(passed, False, win_before, after.win, mate_after)


def judge_free_move(engine: chess.engine.SimpleEngine, fen: str, uci: str,
                    mate_within: int | None = None) -> Verdict:
    """Judge a move in `fen` by its win chance alone, as the idea tests and "try your own move" do.

    The move holds when its win chance is within PASS_TOLERANCE of the best move's (depth 16); a
    close call is searched again at RECHECK_DEPTH. A move that keeps a forced mate is never punished.
    With `mate_within` (a mate goal), the move must give mate or keep a forced mate in at most that
    many more moves of the same side. Raises ValueError for an illegal move.
    """
    board = chess.Board(fen)
    move = _legal_move(board, uci)
    color = board.turn
    before = board.copy(stack=False)
    win_before = evaluate(engine, board, color).win
    board.push(move)
    if board.is_checkmate():
        return Verdict(True, True, win_before, 1.0, 0)
    after = evaluate(engine, board, color)
    mate_after = moves_to_mate(after.mate)

    def decide(win_b: float, win_a: float, mate_a: int | None) -> bool:
        if mate_within is not None:
            return mate_a is not None and mate_a <= mate_within
        return win_a >= win_b - PASS_TOLERANCE or mate_a is not None

    passed = decide(win_before, after.win, mate_after)
    if not passed:
        close = (mate_within is not None
                 or win_before - after.win < PASS_TOLERANCE + RECHECK_BAND)
        if close:  # two depth-16 searches are noisy: a close call is judged again, deeper
            win_before = evaluate(engine, before, color, RECHECK_DEPTH).win
            after = evaluate(engine, board, color, RECHECK_DEPTH)
            mate_after = moves_to_mate(after.mate)
            passed = decide(win_before, after.win, mate_after)
    return Verdict(passed, False, win_before, after.win, mate_after)


def _takes_material(board: chess.Board, move: chess.Move) -> bool:
    """The side to move takes something loose or worth more than the piece taking it."""
    if not board.is_capture(move):
        return False
    victim = board.piece_at(move.to_square)  # None for en passant (a pawn)
    victim_points = PIECE_POINTS.get(victim.piece_type, 0) if victim else 1
    taker_points = PIECE_POINTS.get(board.piece_at(move.from_square).piece_type, 0)
    return victim_points > taker_points or not board.is_attacked_by(not board.turn, move.to_square)


def _settled_gain(board: chess.Board, reply: chess.Move, pv: list[chess.Move]) -> int:
    """Material the side playing `reply` nets by the line reply + pv, cut after the last quiet move."""
    line = [reply, *pv[:8]]
    probe = board.copy(stack=False)
    steps = []  # (mover, points taken, was a capture)
    for move in line:
        taken = 0
        if probe.is_capture(move):
            victim = probe.piece_at(move.to_square)
            taken = PIECE_POINTS.get(victim.piece_type, 0) if victim else 1
        steps.append((probe.turn, taken, probe.is_capture(move)))
        probe.push(move)
    while len(steps) > 1 and steps[-1][2]:  # a line cut in the middle of a trade is not settled
        steps.pop()
    me = steps[0][0]
    return sum(t if m == me else -t for m, t, _ in steps)


def judge_safety(engine: chess.engine.SimpleEngine, fen_after: str,
                 answer_uci: str | None, win_before: float | None = None) -> SafetyVerdict:
    """Judge the answer to "what is the opponent's most dangerous check or capture?".

    `fen_after` is the position after the owner's move, opponent to move. A reply
    is dangerous when it lowers the owner's win chance by at least DANGER below the
    position as if the opponent passed and, when `win_before` is given, also below the
    owner's win chance before the owner's move. When the owner's move gave check, passing
    is not possible: the baseline is `win_before`, or the mildest reply without it. A reply must
    also be nearly as bad as the opponent's best play (within PASS_TOLERANCE of it) or win
    material: when the owner threatens mate, passing looks so good that every reply that
    stops it would look dangerous. A reply that is checkmate is always dangerous. "None"
    (`answer_uci` is None) is right only when no reply is dangerous; a named reply is right
    when it is within PASS_TOLERANCE of the worst one.
    """
    board = chess.Board(fen_after)
    owner = not board.turn
    if not any(board.legal_moves):  # checkmate or stalemate: there is no reply
        return SafetyVerdict(answer_uci is None, None)
    in_check = board.is_check()
    forcing = [m for m in board.legal_moves if board.is_capture(m) or board.gives_check(m)]
    forcing_ucis = {m.uci() for m in forcing}
    wins, mates, evals = {}, set(), {}
    for move in (board.legal_moves if in_check and win_before is None else forcing):
        board.push(move)
        evals[move.uci()] = evaluate(engine, board, owner)
        wins[move.uci()] = evals[move.uci()].win
        if board.is_checkmate():
            mates.add(move.uci())
        board.pop()
    if in_check:
        # Every reply answers the check, so passing is no baseline: use the position before
        # the owner's move, or (without it) the mildest reply.
        base = win_before if win_before is not None else max(wins.values())
        extra = None
    else:
        passed = board.copy(stack=False)  # the owner to move, as if the opponent passed
        passed.push(chess.Move.null())
        base = evaluate(engine, chess.Board(passed.fen()), owner).win
        # Missing something good earlier makes every reply look bad next to the position
        # before the move, so a reply must also hurt next to the opponent passing.
        extra = win_before
    wins = {u: w for u, w in wins.items() if u in forcing_ucis}
    hurting = {uci: w for uci, w in wins.items()
               if uci in mates or (base - w >= DANGER and (extra is None or extra - w >= DANGER))}
    # the opponent's best reply, quiet or not (not searched when only mates are left)
    def wins_piece(uci: str) -> bool:
        """Best play for the opponent that takes a knight or more, has an engine line and nets
        MIN_GAIN by the settled line, with no mate for the owner."""
        move = chess.Move.from_uci(uci)
        ev = evals[uci]
        if ev.mate is not None and ev.mate > 0:
            return False
        return bool(ev.pv) and wins[uci] <= best_play + PASS_TOLERANCE and _settled_gain(board, move, ev.pv) >= MIN_GAIN

    def takes_piece(uci: str) -> bool:  # a knight or bigger (en passant takes a pawn)
        victim = board.piece_at(chess.Move.from_uci(uci).to_square)
        return victim is not None and PIECE_POINTS.get(victim.piece_type, 0) >= 3

    capture_ucis = [u for u in wins if takes_piece(u)]
    best_play = evaluate(engine, board, owner).win if (hurting.keys() - mates) or capture_ucis else None
    dangerous = {uci: w for uci, w in hurting.items()
                 if uci in mates or w <= best_play + PASS_TOLERANCE
                 or _takes_material(board, chess.Move.from_uci(uci))}
    for uci in capture_ucis:
        if uci not in dangerous and wins_piece(uci):
            dangerous[uci] = wins[uci]
    if not dangerous:
        return SafetyVerdict(answer_uci is None, None)
    worst_uci = min(dangerous, key=dangerous.get)
    correct = answer_uci in wins and wins[answer_uci] <= dangerous[worst_uci] + PASS_TOLERANCE
    return SafetyVerdict(correct, worst_uci)
