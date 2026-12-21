"""Plain-English explanations. Every claim is checked on the board first.

When no sentence can be proven, the functions return None and the page shows the
moves without a reason.
"""

import chess
import chess.engine

from src.trainer.drills import MIN_GAIN, PIECE_POINTS, Drill, line_gain, wins_material_deeper
from src.trainer.judge import evaluate, moves_to_mate
from src.trainer.openings import OPENING_HINT

PIECE_NAMES = {
    chess.PAWN: "pawn", chess.KNIGHT: "knight", chess.BISHOP: "bishop",
    chess.ROOK: "rook", chess.QUEEN: "queen",
}

SCALE = "(pawn 1, knight or bishop 3, rook 5, queen 9)"

METHOD_CARDS: dict[str, list[str]] = {
    "king_queen": [
        "Use the queen to shrink the box the enemy king lives in.",
        "Keep the queen a knight's move away from the king, so it cannot take her.",
        "Bring your own king up to help with the last check.",
        "Before every move, check that the enemy king still has a square to go to.",
    ],
    "king_rook": [
        "Use the rook to cut the enemy king off along a line.",
        "Bring your own king up so the rook is protected.",
        "Push the enemy king to the edge, then check it with the rook.",
        "Before every move, check that the enemy king still has a square to go to.",
    ],
    "two_rooks": [
        "Use one rook to cut the king off, then the other to push it back, like a ladder.",
        "Keep the rooks far apart from the king, so it cannot take one.",
        "When the king is on the edge, check it with a rook for mate.",
        "Before every move, check that the enemy king still has a square to go to.",
    ],
}


def method_card_key(fen: str) -> str | None:
    """Which card a basic-mate position uses, from the pieces on the board."""
    pieces = [p.piece_type for p in chess.Board(fen).piece_map().values()
              if p.piece_type != chess.KING]
    if pieces == [chess.QUEEN]:
        return "king_queen"
    if sorted(pieces) == [chess.ROOK]:
        return "king_rook"
    if sorted(pieces) == [chess.ROOK, chess.ROOK]:
        return "two_rooks"
    return None


def _board_and_move(fen: str, uci: str) -> tuple[chess.Board, chess.Move] | None:
    try:
        board = chess.Board(fen)
        move = chess.Move.from_uci(uci)
    except ValueError:
        return None
    return (board, move) if move in board.legal_moves else None


def _mate_sentence(board: chess.Board, move: chess.Move) -> str | None:
    """"X is checkmate: ..." when `move` mates; None when it does not."""
    san = board.san(move)
    board = board.copy(stack=False)
    board.push(move)
    if not board.is_checkmate():
        return None
    king = board.king(board.turn)
    mating = not board.turn
    without_king = board.copy(stack=False)  # so squares behind the king on a checking line count
    without_king.remove_piece_at(king)
    free = [sq for sq in chess.SquareSet(chess.BB_KING_ATTACKS[king])
            if not without_king.is_attacked_by(mating, sq)]
    blocked = all((piece := board.piece_at(sq)) and piece.color == board.turn for sq in free)
    sentence = f"{san} is checkmate: the king has no escape."
    if len(free) >= 2 and blocked:
        sentence += " Its own pieces block the squares around it."
    return sentence


def _line_san(board: chess.Board, line: list[str]) -> str:
    board = board.copy(stack=False)
    return " ".join(board.variation_san([chess.Move.from_uci(u) for u in line]).split())


def _fen(drill: Drill) -> str:
    """The position best_uci, best_line and played_uci belong to (a replay starts earlier)."""
    return drill.replay["mistake_fen"] if drill.replay else drill.fen


def explain_best(drill: Drill, engine: chess.engine.SimpleEngine | None = None) -> str | None:
    """Why the best move is best, or None when nothing can be proven.

    With an engine, a claim that the move wins material must also hold in a deeper search.
    """
    found = _board_and_move(_fen(drill), drill.best_uci)
    if not found:
        return None
    board, move = found
    mover = board.turn
    san = board.san(move)

    mate = _mate_sentence(board, move)
    if mate:
        return mate
    if drill.point == "mate" and drill.mate_in in (2, 3) and drill.best_line[:1] == [drill.best_uci]:
        end = board.copy(stack=False)
        try:
            for uci in drill.best_line:
                end.push_uci(uci)
        except ValueError:
            return None
        if end.is_checkmate() and end.turn != mover and len(drill.best_line) == 2 * drill.mate_in - 1:
            return f"{san} leads to checkmate in {drill.mate_in}: {_line_san(board, drill.best_line)}."
        return None
    gain = line_gain(board, drill.best_line, mover)
    if drill.point == "win_piece" and gain is not None and gain >= MIN_GAIN:
        if engine is not None and not wins_material_deeper(engine, board, drill.best_uci, mover):
            return None
        # The settled count of one line can lean on weak defence, so a number is named
        # only up to the value of the piece this very move takes.
        victim = board.piece_at(move.to_square) if board.is_capture(move) else None
        taken = PIECE_POINTS.get(victim.piece_type, 0) if victim else 0
        shown = min(gain, taken)
        if shown >= MIN_GAIN:
            return (f"{san} wins material: in the best line you win {shown} points of material "
                    f"{SCALE}.")
        return f"{san} wins material in the best line."
    if drill.point == "save_piece" and gain is not None and gain >= 0:
        return f"{san} keeps your pieces safe: in the best line you do not lose material overall."
    return None


def explain_played(drill: Drill, engine: chess.engine.SimpleEngine) -> str | None:
    """What the move played in the game allowed, or None when nothing can be proven."""
    return _explain_move(drill, drill.played_uci, engine, "In your game you played {san}.")


def explain_tried(drill: Drill, uci: str, engine: chess.engine.SimpleEngine) -> str | None:
    """What the move the player just tried allowed, or None when nothing can be proven.

    None too for the move already played in the game, which explain_played covers.
    """
    if uci == drill.played_uci:
        return None
    return _explain_move(drill, uci, engine, "You played {san}.")


def _explain_move(drill: Drill, uci: str, engine: chess.engine.SimpleEngine,
                  lead: str) -> str | None:
    return explain_fen_move(_fen(drill), uci, engine, lead, drill.mate_in)


def explain_fen_move(fen: str, uci: str, engine: chess.engine.SimpleEngine,
                     lead: str = "You played {san}.", mate_in: int | None = None,
                     their: bool = False) -> str | None:
    """What a move in `fen` allowed, or None when nothing can be proven.

    The logic of explain_played for any position: the idea tests and "try your own move" use it.
    `mate_in` is the forced mate the position has (1 to 3) when it is known. With `their`, the
    mover's pieces are called "their" (the player is the other side).
    """
    found = _board_and_move(fen, uci)
    if not found:
        return None
    board, move = found
    mover = board.turn
    san = board.san(move)
    lead = lead.format(san=san)
    if _mate_sentence(board, move):
        return None

    before = evaluate(engine, board, mover)
    still_mating = moves_to_mate(before.mate)
    board.push(move)
    if board.is_stalemate():
        return f"{lead} After {san} the king has no move and is not in check: stalemate, a draw."
    after = evaluate(engine, board, mover)
    if mate_in and still_mating is not None and still_mating <= 3:
        later = moves_to_mate(after.mate)
        if later is None or later > 3:
            return f"{lead} It gives up a forced checkmate in {still_mating}."
    if moves_to_mate(after.mate) is not None:
        return None  # the move still mates by force, so nothing was given away
    if not after.pv:
        return None
    reply = after.pv[0]
    reply_san = board.san(reply)
    victim = board.piece_at(reply.to_square)
    after_reply = board.copy(stack=False)
    after_reply.push(reply)
    if after_reply.is_checkmate():
        return f"{lead} After it, {reply_san} is checkmate."
    if board.is_capture(reply) and victim and victim.color == mover:
        points = PIECE_POINTS.get(victim.piece_type, 0)
        loss = line_gain(chess.Board(fen), [uci] + [m.uci() for m in after.pv], mover)
        if points >= 3 and loss is not None and loss <= -MIN_GAIN:
            # The size of the loss is not stated: it moves with the depth searched.
            owner = "their" if their else "your"
            return (f"{lead} After it, {reply_san} takes {owner} {PIECE_NAMES[victim.piece_type]} "
                    f"on {chess.square_name(reply.to_square)}.")
    return None


def hint(drill: Drill) -> str:
    """A nudge about what to look for. Never names a square or a move."""
    if drill.kind == "basic":
        key = method_card_key(drill.fen)
        return METHOD_CARDS[key][-1] if key else "Check that the enemy king still has a move."
    if drill.kind == "opening":
        return OPENING_HINT  # the checklist, not the card: the card must not give the answer away
    if drill.kind == "quiet":
        return "Nothing is wrong here. Look at what each side can capture, then play a sensible move."
    board = chess.Board(_fen(drill))
    try:
        move = chess.Move.from_uci(drill.best_uci)
        forcing = move in board.legal_moves and (board.is_capture(move) or board.gives_check(move))
        checking = move in board.legal_moves and board.gives_check(move)
    except ValueError:
        forcing = checking = False
    if drill.kind == "finish" and drill.point == "mate":
        return "Look for checks that leave the king fewer squares."
    if drill.point == "mate":
        if checking:
            if drill.mate_in == 1:
                return "Look at every check. Is there one that leaves the king nowhere to go?"
            if drill.mate_in:
                return (f"Look at every check. One of them starts a forced checkmate "
                        f"in {drill.mate_in}.")
            return "Look at every check. One of them leads to a forced checkmate."
        return ("Look for a move that takes away the king's last squares, but do not leave it "
                "with no move unless it is check.")
    if drill.point == "win_piece":
        if forcing:
            return "Look at every check and capture. One of them wins something."
        return "The best move is not a check or a capture. Look for a quiet move that wins something."
    if drill.point == "save_piece":
        return "Before you move, ask what the other side can take. Does your move leave a piece loose?"
    return ("Keep your lead. Before each move, ask whether the other king still has a move, "
            "unless you are giving checkmate.")
