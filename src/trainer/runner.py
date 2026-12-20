"""State machine for one practice item: find a move, replay a moment, or finish a game.

The state is a plain JSON-ready dict, so the server can save it after every action
and bring the same board back after a refresh. Nothing here knows about Flask or the
store: `act` changes a state, `view` draws one.

Phases: plan (opening items only), move, safety, recheck, passed, failed, slipped (and
done, for a finished session, which the server adds). The best move, the plan answer and
the opening card are never in a view until the item has ended or the move is revealed.
"""

from dataclasses import dataclass, replace

import chess
import chess.engine

from src.scoring import BIG_MISTAKE, PASS_TOLERANCE, STILL_WINNING
from src.trainer import explain, openings
from src.trainer.drills import Drill
from src.trainer.explain import PIECE_NAMES
from src.trainer.judge import REPLY_DEPTH, evaluate, judge_move, judge_safety

QUIET_PRAISE_LOSS = 0.03  # "nothing was wrong" is said only when the move is this close to the best
LEAVE_MOVES = 2  # a replay ends this many owner moves after the player leaves the game's line
MAIN_PROMPT = "Play your move."
SAFETY_QUESTION = ("Before your move is played: what is the most dangerous check or capture "
                   "the other side could answer with? Move one of their pieces, or press None.")
FINISH_KINDS = ("finish", "basic")
PLAN_ACTIONS = {"plan_keep": "keep", "plan_react": "react"}  # "keep" alone is the safety recheck's button
PLAN_DONE = "Now play your move."

SLIP_ENDING = "Your last move is shown. Try again from before it."
RESTART_ENDING = "Start this exercise again from the beginning."
_RESTART = (chess.Termination.FIFTY_MOVES, chess.Termination.SEVENTYFIVE_MOVES)  # a retry from before would end the same way

_DRAWS = {
    chess.Termination.STALEMATE: "That is stalemate, so the game is a draw. "
                                 "Always leave the enemy king a square to move to, unless you give checkmate.",
    chess.Termination.INSUFFICIENT_MATERIAL: "That leaves too few pieces to checkmate: a draw.",
    chess.Termination.THREEFOLD_REPETITION: "The same position came up three times: a draw.",
    chess.Termination.FIVEFOLD_REPETITION: "The same position came up five times: a draw.",
    chess.Termination.FIFTY_MOVES: "Fifty moves passed without a capture or a pawn move, so it is a draw.",
    chess.Termination.SEVENTYFIVE_MOVES: "Seventy-five moves passed without a capture or a pawn move, so it is a draw.",
}


class ActionError(ValueError):
    """The action or move is not allowed now. The state is left as it was."""


@dataclass(frozen=True)
class _Judged:
    passed: bool
    checkmate: bool
    repeat: bool  # a replay move that repeats the mistake
    win_before: float | None = None  # win chance with the best move, None when not judged
    win_after: float | None = None  # win chance after the move played


def drill_of(item: dict) -> Drill:
    return Drill(**item["drill"])


def new_state(item: dict) -> dict:
    """A fresh state for the item, or the saved place when the player stopped on it."""
    if item.get("resume"):
        return item["resume"]
    drill = drill_of(item)
    asks_plan = bool(drill.opening) and drill.opening["answer"] != "none"
    return {
        "phase": "plan" if asks_plan else "move", "plan": None, "plan_right": None,
        "moves": [], "last_move": None, "misses": 0, "hinted": False,
        "shown": False, "message": None, "tone": "info", "reveal": None,
        "card_open": drill.kind == "basic", "held": None, "asked": None, "safety": None,
        "result": None, "recorded": False, "tried": None,
        # replay
        "run": 1, "idx": 0, "left": None, "repeated": False, "fixed": False, "ref_win": None,
        # finish
        "missed": False, "mark": 0, "retry_last": None,
    }


# --- Board helpers ---

def _board(item: dict, st: dict) -> chess.Board:
    board = chess.Board(drill_of(item).fen)
    for uci in st["moves"]:
        board.push_uci(uci)
    return board


def _legal(board: chess.Board, uci: str | None) -> chess.Move:
    try:
        move = chess.Move.from_uci(uci or "")
    except ValueError:
        raise ActionError("That is not a move.") from None
    if move not in board.legal_moves:
        raise ActionError("That move is not legal here.")
    return move


def _san(fen: str, uci: str) -> str:
    return chess.Board(fen).san(chess.Move.from_uci(uci))


def _line_san(fen: str, line: list[str]) -> list[str]:
    board = chess.Board(fen)
    out = []
    for uci in line:
        try:
            out.append(board.san(chess.Move.from_uci(uci)))
            board.push_uci(uci)
        except ValueError:
            break
    return out


def _best_fen(drill: Drill) -> str:
    """The position best_uci belongs to (a replay starts earlier than its mistake)."""
    return drill.replay["mistake_fen"] if drill.replay else drill.fen


def _set(st: dict, phase: str, message: str | None, tone: str = "info") -> None:
    st["phase"], st["message"], st["tone"] = phase, message, tone


def _end(st: dict, ok: bool, message: str, safety: dict | None = None,
         passed: bool | None = None) -> None:
    """Close the item. The server records st["result"] once.

    `ok` is how the item ended (reached the goal, or not); `passed` is what counts for
    the review schedule, which a slip or a repeated mistake can lower even when the item ended well.
    """
    _set(st, "passed" if ok else "failed", message, "good" if ok else "bad")
    st["result"] = {"passed": ok if passed is None else passed, "hinted": st["hinted"],
                    "safety": safety}


def _reveal(drill: Drill) -> dict:
    fen = _best_fen(drill)
    line = _line_san(fen, drill.best_line)
    return {"move": drill.best_uci, "san": _san(fen, drill.best_uci), "line": list(drill.best_line),
            "line_san": line}


# --- Actions ---

def actions(item: dict, st: dict) -> list[str]:
    """Buttons the page may show now. `next` and `stop` are carried out by the server."""
    drill, phase = drill_of(item), st["phase"]
    if phase in ("passed", "failed"):
        return ["next"]
    if phase == "plan":
        return list(PLAN_ACTIONS)
    if phase == "slipped":
        return ["retry"]
    if phase == "safety":
        return ["none"]
    if phase == "recheck":
        return ["keep"]
    if phase != "move":
        return []
    buttons = []
    if drill.kind in FINISH_KINDS:
        if drill.kind != "basic" and not st["hinted"]:  # a basic mate has its method card instead
            buttons.append("hint")
        buttons.append("stop")
        buttons.append("skip")  # "Stop" alone would make the unfinished item a gate to everything else
    elif drill.kind == "replay":
        buttons.append("stop")
    else:
        if not st["hinted"]:
            buttons.append("hint")
        buttons.append("answer")
    if drill.kind == "basic":
        buttons.append("card")
    return buttons


def act(engine, item: dict, st: dict, action: str, uci: str | None = None) -> None:
    """Carry out one action, changing `st`. Raises ActionError when it is not allowed.

    The caller keeps a copy: after an error `st` may be half changed.
    """
    drill = drill_of(item)
    if action == "move":
        if st["phase"] not in ("move", "recheck"):
            raise ActionError("No move is expected now.")
        _move(engine, item, st, uci)
    elif action in ("safety", "none"):
        if st["phase"] != "safety":
            raise ActionError("No safety question is open.")
        _answer(engine, item, st, None if action == "none" else uci)
    elif action in PLAN_ACTIONS:
        if st["phase"] != "plan":
            raise ActionError("No plan question is open.")
        _plan(drill, st, PLAN_ACTIONS[action])
    elif action not in actions(item, st):
        raise ActionError(f"'{action}' is not available now.")
    elif action == "hint":
        st["hinted"] = True
        st["message"], st["tone"] = explain.hint(drill), "info"
    elif action == "answer":
        st["hinted"] = st["shown"] = True
        _show_answer(engine, drill, st)
    elif action == "skip":
        _end(st, False, "Skipped for today. It comes back tomorrow.", st["safety"])
    elif action == "keep":
        _keep(engine, item, st)
    elif action == "retry":
        st["moves"] = st["moves"][:st["mark"]]
        st["last_move"] = st["retry_last"]
        _set(st, "move", "Try again from here.", "info")
    elif action == "card":
        st["card_open"] = not st["card_open"]
    else:
        raise ActionError(f"'{action}' is not available now.")


def _plan(drill: Drill, st: dict, plan: str) -> None:
    """The keep-or-react answer. It is recorded, and judged together with the move."""
    right = plan == drill.opening["answer"]
    st["plan"], st["plan_right"] = plan, right
    st["safety"] = {"plan": plan, "plan_right": right}  # the attempt's JSON column; not a safety answer
    _set(st, "move", PLAN_DONE)  # no word on whether it was right: the move must not be helped by it


def _plan_text(drill: Drill, st: dict) -> str:
    """Feedback on the plan answer, with only checked facts (empty for a move-only item)."""
    if not drill.opening or st.get("plan") is None:
        return ""
    op = drill.opening
    setup = _san(drill.fen, op["setup"])
    if op["answer"] == "keep":
        fact = f"Your setup move {setup} was fine here: it keeps nearly all of your winning chance."
    else:
        points = round(op["loss"] * 100)
        fact = (f"This needed a reaction. The best setup move, {setup}, gives away {points} points "
                f"of winning chance; the best move was {_san(drill.fen, drill.best_uci)}.")
    lead = f"You chose to {st['plan']}. " + ("Right. " if st["plan_right"] else "Not this time. ")
    return lead + fact


def _with_plan(drill: Drill, st: dict, text: str) -> str:
    plan = _plan_text(drill, st)
    return f"{plan} {text}" if plan else text


def _show_answer(engine, drill: Drill, st: dict) -> None:
    st["reveal"] = _reveal(drill)
    st["moves"], st["last_move"] = [], None
    _end(st, False, _with_plan(drill, st, _answer_text(engine, drill, st.get("tried"))), st["safety"],
         passed=False)


def _answer_text(engine, drill: Drill, tried: str | None) -> str:
    """Why the best move is best, what the move just tried allowed, and what the game move allowed."""
    text = [explain.explain_best(drill, engine),
            explain.explain_tried(drill, tried, engine) if tried else None,
            explain.explain_played(drill, engine)]
    return " ".join(t for t in text if t) or "Here is the best move."


# --- Moves ---

def _safety_on(item: dict, st: dict, ply: int) -> bool:
    drill = drill_of(item)
    if st["asked"] == ply:  # once per position
        return False
    if drill.kind == "replay":
        return st["run"] == 2
    return bool(item.get("safety")) and drill.kind in ("find", "quiet")


def _at_mistake(drill: Drill, st: dict) -> bool:
    return st["left"] is None and st["idx"] == len(drill.replay["moves"])


def _judge(engine, drill: Drill, st: dict, fen: str, uci: str):
    """The engine's verdict, or None when no judgement is needed (a replay move the game made)."""
    if drill.kind == "replay":
        if _at_mistake(drill, st):
            return judge_move(engine, drill, fen, uci)
        if st["run"] == 1 and st["left"] is None and uci == drill.replay["moves"][st["idx"]]:
            return None
        drill = replace(drill, kind="find", mate_in=None, replay=None, best_uci="")
    return judge_move(engine, drill, fen, uci)


def _judged(drill: Drill, st: dict, verdict, uci: str) -> _Judged:
    if verdict is None:
        return _Judged(True, False, False)
    repeat = verdict.win_before - verdict.win_after >= BIG_MISTAKE
    if drill.kind == "replay":
        if _at_mistake(drill, st):
            # a small slip is leaving the line; only the old mistake, a big drop or a missed mate repeats
            repeat = repeat or (not verdict.passed
                                and (uci == drill.played_uci or drill.mate_in is not None))
        elif st["left"] is None and st["idx"] < len(drill.replay["moves"]) \
                and uci == drill.replay["moves"][st["idx"]]:
            repeat = False  # following the game's own moves is never a repeat
    return _Judged(verdict.passed, verdict.checkmate, repeat, verdict.win_before, verdict.win_after)


def _move(engine, item: dict, st: dict, uci: str | None) -> None:
    drill = drill_of(item)
    board = _board(item, st)
    _legal(board, uci)
    if drill.kind in FINISH_KINDS:
        _finish_move(engine, drill, st, board, uci)
        return
    verdict = _judge(engine, drill, st, board.fen(), uci)
    judged = _judged(drill, st, verdict, uci)
    ply = len(st["moves"])
    if st["phase"] == "recheck":
        held = st["held"]
        if st["safety"] is not None:
            st["safety"]["corrected"] = bool(
                not held["passed"] and judged.passed and uci != held["uci"])
    elif (verdict is not None and not judged.checkmate and _draw_after(board, uci) is None
          and _safety_on(item, st, ply)):  # no question about a move that ends the game
        st["held"] = {"uci": uci, "win_before": verdict.win_before, "win_after": verdict.win_after,
                      "passed": judged.passed,
                      "repeat": judged.repeat, "checkmate": False}
        st["asked"] = ply
        _set(st, "safety", SAFETY_QUESTION)
        return
    st["held"] = None
    _commit(engine, item, st, board, uci, judged)


def _answer(engine, item: dict, st: dict, uci: str | None) -> None:
    held = st["held"]
    after = _board(item, st)
    held_san = after.san(chess.Move.from_uci(held["uci"]))
    after.push_uci(held["uci"])
    if uci is not None:
        _legal(after, uci)
    verdict = judge_safety(engine, after.fen(), uci, held["win_before"])
    drill = drill_of(item)
    if drill.kind != "replay":
        st["safety"] = {"answer_correct": verdict.correct, "move_bad": not held["passed"],
                        "corrected": False}
    if verdict.correct and uci is not None:  # name the player's own answer, not the engine's pick
        reply = f"{after.san(chess.Move.from_uci(uci))} is dangerous."
    elif verdict.worst_reply_uci and not verdict.correct:
        reply = f"The most dangerous reply is {after.san(chess.Move.from_uci(verdict.worst_reply_uci))}."
    else:
        reply = "No check or capture there is dangerous."
    lead = "Right. " if verdict.correct else "Not quite. "
    _set(st, "recheck", f"{lead}{reply} Keep {held_san}, or pick another.",
         "good" if verdict.correct else "warn")


def _keep(engine, item: dict, st: dict) -> None:
    held = st["held"]
    board = _board(item, st)
    st["held"] = None
    _commit(engine, item, st, board, held["uci"],
            _Judged(held["passed"], held["checkmate"], held["repeat"], held.get("win_before"),
                    held.get("win_after")))


def _commit(engine, item: dict, st: dict, board: chess.Board, uci: str, judged: _Judged) -> None:
    drill = drill_of(item)
    if drill.kind == "replay":
        _commit_replay(engine, drill, st, board, uci, judged)
        return
    if judged.passed:
        st["moves"], st["last_move"] = [uci], uci
        _end(st, True, _with_plan(drill, st, _pass_text(engine, drill, uci, judged)), st["safety"],
             passed=st.get("plan_right") is not False)  # a wrong plan answer is a miss
        return
    st["misses"] += 1
    st["tried"] = uci
    st["moves"], st["last_move"] = [], None
    if st["misses"] == 1:
        st["hinted"] = True
        ending = _draw_after(board, uci)
        lead = _DRAWS.get(ending, "That ends the game as a draw.") if ending else "Not the best move."
        _set(st, "move", f"{lead} {explain.hint(drill)}", "warn")
    else:
        _show_answer(engine, drill, st)


def _draw_after(board: chess.Board, uci: str) -> chess.Termination | None:
    """How `uci` ends the game as a draw (stalemate, too few pieces), or None."""
    after = board.copy(stack=False)
    after.push_uci(uci)
    outcome = after.outcome()
    return outcome.termination if outcome and outcome.winner is None else None


def _pass_text(engine, drill: Drill, uci: str, judged: _Judged) -> str:
    if drill.kind == "quiet":
        loss = (judged.win_before - judged.win_after
                if judged.win_before is not None and judged.win_after is not None else 0.0)
        if loss <= QUIET_PRAISE_LOSS or not drill.best_uci or uci == drill.best_uci:
            return "Good. Nothing was wrong here: a sensible move was all it needed."
        return (f"Good enough. The engine liked {_san(drill.fen, drill.best_uci)} a little more, "
                "but your move is fine too.")
    lead = "Checkmate!" if judged.checkmate else "Good move."
    why = explain.explain_best(drill, engine) if uci == drill.best_uci else None
    if why and not judged.checkmate:
        return f"{lead} {why}"
    if why:
        return why
    if uci != drill.best_uci:
        return f"{lead} Your move works. The engine's first choice was {_san(drill.fen, drill.best_uci)}."
    return lead


# --- Replay ---

def _engine_reply(engine, board: chess.Board) -> chess.Move:
    return engine.play(board, chess.engine.Limit(depth=REPLY_DEPTH)).move


def _repeat_replay(engine, drill: Drill, st: dict, at_mistake: bool, uci: str,
                   first: str, again: str) -> None:
    """A replay move that repeats the mistake: run it again once with the safety check, then fail."""
    if st["run"] == 1:
        st.update(run=2, moves=[], idx=0, left=None, ref_win=None, repeated=True, asked=None,
                  last_move=None)
        _set(st, "move", f"{first} Let's play it once more, this time with a safety check.", "warn")
        return
    if at_mistake:
        st["tried"] = uci
        st["reveal"] = _reveal(drill)
        _end(st, False, _answer_text(engine, drill, uci), _replay_safety(st))
    else:
        _end(st, False, again, _replay_safety(st))


def _commit_replay(engine, drill: Drill, st: dict, board: chess.Board, uci: str,
                   judged: _Judged) -> None:
    at_mistake = _at_mistake(drill, st)
    if judged.repeat:
        first = ("You missed the checkmate." if at_mistake and drill.mate_in is not None
                 else "That move gave a lot away.")
        _repeat_replay(engine, drill, st, at_mistake, uci, first,
                       "That move gave a lot away again. Look for it in your next game.")
        return
    board.push_uci(uci)
    st["moves"].append(uci)
    st["last_move"] = uci
    if (at_mistake and judged.passed) or board.is_game_over():
        st["fixed"] = st["repeated"]
        text = ("You found a good move here, where the game went wrong." if at_mistake
                else "Checkmate!" if board.is_checkmate() else "The game is over.")
        if st["repeated"]:
            text += " The safety check helped: you fixed it on the second try."
        _end(st, True, text, _replay_safety(st), passed=not st["repeated"])
        return
    if not at_mistake and st["left"] is None and uci == drill.replay["moves"][st["idx"]]:
        reply = drill.replay["moves"][st["idx"] + 1]
        st["idx"] += 2
    else:
        if st["left"] is None:  # the player leaves the game's line here: remember what was possible
            st["ref_win"] = judged.win_before
        st["left"] = (st["left"] or 0) + 1
        if st["left"] > LEAVE_MOVES:
            _end_left_line(engine, drill, st, board, uci, at_mistake)
            return
        reply = _engine_reply(engine, board).uci()
    board.push_uci(reply)
    st["moves"].append(reply)
    st["last_move"] = reply
    if board.is_checkmate():  # the engine mated the player
        _repeat_replay(engine, drill, st, at_mistake, uci, "That allowed checkmate.",
                       "That allowed checkmate again. Look for it in your next game.")
        return
    if board.is_game_over():
        st["fixed"] = st["repeated"]
        _end(st, True, "The game is over.", _replay_safety(st), passed=not st["repeated"])
        return
    _set(st, "move", None)


def _end_left_line(engine, drill: Drill, st: dict, board: chess.Board, uci: str,
                   at_mistake: bool) -> None:
    """The player played on after leaving the game's line. Judge where that left them.

    A single move is only called a repeat when it loses BIG_MISTAKE; several smaller
    slips are added up here, against the best the player had when leaving the line.
    """
    owner = chess.WHITE if drill.color == "white" else chess.BLACK
    ref = st.get("ref_win")
    drop = 0.0 if ref is None else ref - evaluate(engine, board, owner).win
    if drop >= BIG_MISTAKE:
        _repeat_replay(engine, drill, st, at_mistake, uci,
                       "Your position got a lot worse over those moves.",
                       "Your position got a lot worse over those moves again. "
                       "Look for it in your next game.")
        return
    st["fixed"] = st["repeated"]
    text = ("You left the game's line and played on safely. Nice." if drop <= PASS_TOLERANCE
            else "You left the game's line. Your position got a little worse along the way, "
                 "so check each move for loose pieces.")
    _end(st, True, text, _replay_safety(st), passed=not st["repeated"])


def _replay_safety(st: dict) -> dict:
    return {"repeated": st["repeated"], "fixed": st["fixed"]}


# --- Finish ---

def _draw_ending(board: chess.Board) -> chess.Termination | None:
    """How the game is drawn right now (a repeat or fifty moves already on the board), or None."""
    outcome = board.outcome()
    if outcome:
        return outcome.termination
    if board.is_repetition(3):
        return chess.Termination.THREEFOLD_REPETITION
    if board.is_fifty_moves():
        return chess.Termination.FIFTY_MOVES
    return None


def _finish_move(engine, drill: Drill, st: dict, board: chess.Board, uci: str) -> None:
    owner = board.turn
    st["mark"], st["retry_last"] = len(st["moves"]), st["last_move"]
    board.push_uci(uci)
    st["moves"].append(uci)
    st["last_move"] = uci
    if board.is_checkmate():
        text = "Checkmate! Well done."
        if st["missed"]:
            text += " It counts as a miss for the review schedule, because the win slipped on the way."
        _end(st, True, text, passed=not st["missed"])
        return
    ending = _draw_ending(board)
    if ending:
        _draw_slip(st, ending)
        return
    fresh = board.copy(stack=False)  # judge the win, not the clock or the repetition count
    fresh.halfmove_clock = 0
    if evaluate(engine, fresh, owner).win < STILL_WINNING:
        _slip(st, "That move lets the other side back into the game. You were winning easily.")
        return
    reply = _engine_reply(engine, board)
    victim = board.piece_at(reply.to_square) if board.is_capture(reply) else None
    board.push(reply)
    st["moves"].append(reply.uci())
    st["last_move"] = reply.uci()
    if (drill.kind == "basic" and victim and victim.color == owner
            and victim.piece_type != chess.KING):
        # losing a mating piece turns the exercise into a different, much harder one
        _slip(st, f"The king took your {PIECE_NAMES[victim.piece_type]}. Keep each piece "
                  "out of its reach, on a square it cannot step to.",
              "Try again from before your last move.")
        return
    ending = _draw_ending(board)
    if ending or board.is_checkmate():  # the engine cannot mate a winning owner; guard anyway
        _draw_slip(st, ending)
        return
    _set(st, "move", None)


def _draw_slip(st: dict, ending: chess.Termination | None) -> None:
    text = _DRAWS.get(ending, "That ends the game as a draw.") if ending else "The game ended without a win."
    if ending in _RESTART:  # a retry from before the move would end the same way
        st["mark"], st["retry_last"] = 0, None
        _slip(st, text, RESTART_ENDING)
    else:
        _slip(st, text)


def _slip(st: dict, text: str, ending: str = SLIP_ENDING) -> None:
    """The win slipped: show the move, then offer a retry from before it."""
    st["missed"] = True
    _set(st, "slipped", f"{text} {ending}", "bad")


# --- View ---

def view(item: dict, st: dict, records: dict | None = None) -> dict:
    """What the page draws for this item (the server adds version, index and total).

    `records` maps an opening card key to the player's record against it.
    """
    drill = drill_of(item)
    board = _board(item, st)
    phase = st["phase"]
    last = st["last_move"]
    held = None
    if phase in ("safety", "recheck"):
        held_move = chess.Move.from_uci(st["held"]["uci"])
        held = board.san(held_move)
        last = st["held"]["uci"]  # the held move is shown on the board, or marked while it is not played
        if phase == "safety":
            board.push(held_move)
    legal: dict[str, list[str]] = {}
    promotions: list[str] = []
    if phase in ("move", "safety", "recheck"):
        for move in board.legal_moves:
            legal.setdefault(chess.square_name(move.from_square), [])
            to = chess.square_name(move.to_square)
            if to not in legal[chess.square_name(move.from_square)]:
                legal[chess.square_name(move.from_square)].append(to)
            if move.promotion:
                key = chess.square_name(move.from_square) + to
                if key not in promotions:
                    promotions.append(key)
    card = None
    if drill.kind == "basic" and st["card_open"]:
        key = explain.method_card_key(board.fen())  # the pieces left, not the ones it began with
        card = explain.METHOD_CARDS.get(key) if key else None
    card_title = card_link = None
    if drill.kind == "basic" and card:
        card_title = "Method"
    elif drill.opening and phase in ("passed", "failed"):  # the card is the reward at the end, not a hint
        key = drill.opening["card"]
        card = openings.card_lines(key, (records or {}).get(key))
        card_title, card_link = openings.card_title(key), f"/sheet#{key}"
    if drill.opening and not last and phase in ("plan", "move"):
        last = drill.opening.get("last")  # the opponent's move that left the usual path
    return {
        "title": _title(item), "prompt": _prompt(item, drill, phase), "fen": board.fen(),
        "orientation": drill.color, "legal": legal, "promotions": promotions,
        "last_move": last, "source": _source(drill), "phase": phase,
        "message": st["message"], "tone": st["tone"], "card": card,
        "card_title": card_title, "card_link": card_link,
        "actions": actions(item, st), "reveal": st["reveal"], "held": held,
    }


def _title(item: dict) -> str:
    return {"warmup": "Warm-up", "opening": "Opening", "main": "Practice",
            "finish": "Finish the game"}[item["stage"]]


def _prompt(item: dict, drill: Drill, phase: str) -> str:
    if drill.opening:  # the same words on every opening item, so they give nothing away
        return openings.PLAN_PROMPT if phase == "plan" else openings.MOVE_PROMPT
    if item["stage"] == "warmup":
        return ("Warm-up: find the checkmate." if drill.point == "mate"
                else "Warm-up: look at every check and capture.")
    if item["stage"] == "finish":
        return ("Checkmate the lone king." if drill.kind == "basic"
                else "You are winning. Play on until checkmate.")
    return MAIN_PROMPT


def _source(drill: Drill) -> str:
    if drill.kind == "basic" or not drill.game_date:
        return "A basic checkmate"
    year, month, day = drill.game_date.split("-")
    months = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
    return f"From your game on {months[int(month) - 1]} {int(day)}"
