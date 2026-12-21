"""Evidence from real games: does each idea show up in the player's own games?

Quick-scan numbers from the cached depth-12 analysis and the PGN, with the static board tests that
the drills already use. No new engine time. The measures are in the design's table; an idea's
primary measure is shown on the map and decides T12 (a passed idea slipping by the games).
"""

from dataclasses import dataclass, fields
from datetime import date

import chess

from src.scoring import BIG_MISTAKE, MATE_SCORE, MISTAKE
from src.trainer.drills import PIECE_POINTS, _game_date, _headers, _plies, _wins_a_capture, material_balance
from src.trainer.ideas import SLIP_MIN
from src.trainer.progress import MIN_CHANCES, _held_five

MATE_BAND = 100  # |eval| above MATE_SCORE - MATE_BAND means a forced mate
EARLY_MOVE = 25  # king safety: a mate by this move
CASTLE_BY = 10
BIG_VICTIM = 3  # a knight or more


@dataclass
class GameFacts:
    """Counts from one game, from the owner's side."""

    date: str = ""
    loose_left: int = 0          # big mistakes that left a piece loose
    free_chances: int = 0        # a loose enemy piece could be taken and was, or a mistake was made
    free_hits: int = 0           # it was taken and the move lost less than MISTAKE
    missed_forcing: int = 0      # big mistakes where the best move was a check or a capture
    mate_chances: int = 0        # a mate in one was on the board
    mate_taken: int = 0
    mates_allowed: int = 0       # moves that allowed a forced mate that was not there before
    held_five: int = 0           # 1 when +5 was held for four positions
    won: int = 0
    won_from_five: int = 0       # 1 when +5 was held and the game was won
    stalemates_given: int = 0    # stalemates given while at least three points ahead
    early_mate: int = 0          # mated, or a forced mate in 3 allowed, by move 25
    castled_by_10: int = 0
    threat_chances: int = 0      # owner turns with a threat on the board
    threat_hits: int = 0         # ... answered without losing MISTAKE
    pawn_costly: int = 0         # pawn moves that lost at least BIG_MISTAKE
    pawn_loose: int = 0          # ... and left a piece loose


# What each idea counts. kind per10: count per 10 games (lower is better); ratio: hits of chances
# (higher is better). The "slip" rule of T12 uses the primary measure only.
MEASURES: dict[str, dict] = {
    "loose_pieces": {
        "primary": ("per10", "loose_left", None, "pieces left loose"),
        "second": ("ratio", "free_hits", "free_chances", "free pieces taken"),
    },
    "forcing_moves": {
        "primary": ("per10", "missed_forcing", None, "missed checks and captures"),
        "second": None,
    },
    "mating_patterns": {
        "primary": ("ratio", "mate_taken", "mate_chances", "mate in one taken"),
        "second": ("per10", "mates_allowed", None, "forced mates allowed"),
    },
    "converting": {
        "primary": ("ratio", "won_from_five", "held_five", "won from +5"),
        "second": ("count", "stalemates_given", None, "stalemates given while ahead"),
    },
    "king_safety": {
        "primary": ("per10", "early_mate", None, "mated or mate allowed by move 25"),
        "second": ("ratio", "castled_by_10", "games", "castled by move 10"),
    },
    "react_to_threats": {
        "primary": ("ratio", "threat_hits", "threat_chances", "threats answered"),
        "second": None,
    },
    "pawn_breaks": {
        "primary": ("per10", "pawn_costly", None, "pawn moves that cost"),
        "second": ("count", "pawn_loose", None, "pawn moves that left a piece loose"),
    },
}


def _mate_in_one(board: chess.Board) -> bool:
    for move in board.legal_moves:
        board.push(move)
        mate = board.is_checkmate()
        board.pop()
        if mate:
            return True
    return False


def _takes_loose_or_more(board: chess.Board, move: chess.Move) -> bool:
    """The move captures a knight or more that is loose or worth more than the capturing piece."""
    if not board.is_capture(move):
        return False
    victim = board.piece_at(move.to_square)
    victim_points = PIECE_POINTS.get(victim.piece_type, 0) if victim else 1
    if victim_points < BIG_VICTIM:
        return False
    taker = PIECE_POINTS.get(board.piece_at(move.from_square).piece_type, 0)
    return victim_points > taker or not board.is_attacked_by(not board.turn, move.to_square)


def facts_of_game(game, analysis, color: str) -> GameFacts | None:
    """The counts of one game for the player of `color`; None when the PGN and the analysis disagree."""
    plies = _plies(game.pgn)
    moves = analysis.moves
    if not plies or len(plies) != len(moves):
        return None
    owner = chess.WHITE if color == "white" else chess.BLACK
    sign = 1 if color == "white" else -1
    facts = GameFacts(date=_game_date(_headers(game.pgn)))
    evals = [m.eval_before for m in moves] + ([moves[-1].eval_after] if moves else [])
    facts.held_five = int(_held_five(evals, sign))
    mated_early = False
    for ply, m in zip(plies, moves):
        if m.color != color:
            continue
        board = chess.Board(ply.fen)
        move = chess.Move.from_uci(ply.uci)
        big, mistake = m.win_loss >= BIG_MISTAKE, m.win_loss >= MISTAKE
        in_check = board.is_check()
        after = board.copy(stack=False)
        after.push(move)
        loose_after = _wins_a_capture(after, BIG_VICTIM)
        opponent_mate_one = _mate_in_one(after)
        threat = False
        if not in_check:
            passed = board.copy(stack=False)
            passed.push(chess.Move.null())
            threat = _wins_a_capture(passed, BIG_VICTIM) or _mate_in_one(passed)

        # 1 loose pieces
        facts.loose_left += big and loose_after
        if _wins_a_capture(board, BIG_VICTIM):
            took = _takes_loose_or_more(board, move)
            if took or mistake:
                facts.free_chances += 1
                facts.free_hits += took and not mistake
        # 2 forcing moves
        if big and m.best_move_uci:
            best = chess.Move.from_uci(m.best_move_uci)
            if best in board.legal_moves and (board.is_capture(best) or board.gives_check(best)):
                facts.missed_forcing += 1
        # 3 mating patterns
        chance = m.missed_mate_in_one or sign * m.eval_before == MATE_SCORE - 1
        facts.mate_chances += chance
        facts.mate_taken += chance and not m.missed_mate_in_one
        lost_to_mate = sign * m.eval_after <= -(MATE_SCORE - MATE_BAND)
        before_mate = sign * m.eval_before <= -(MATE_SCORE - MATE_BAND)
        facts.mates_allowed += lost_to_mate and not before_mate
        # 5 king safety
        if m.move_number <= EARLY_MOVE and sign * m.eval_after <= -(MATE_SCORE - 3):
            mated_early = True
        if board.is_castling(move) and m.move_number <= CASTLE_BY:
            facts.castled_by_10 = 1
        # 6 react to threats
        if threat:
            facts.threat_chances += 1
            facts.threat_hits += not mistake
        # 7 pawn breaks
        if board.piece_type_at(move.from_square) == chess.PAWN and big:
            facts.pawn_costly += 1
            facts.pawn_loose += loose_after
    final = chess.Board(plies[-1].fen)
    final.push(chess.Move.from_uci(plies[-1].uci))
    if final.is_checkmate() and final.turn == owner and final.fullmove_number <= EARLY_MOVE:
        mated_early = True
    facts.early_mate = int(mated_early)
    # 4 converting: a stalemate the owner gave while ahead
    if final.is_stalemate() and final.turn != owner and material_balance(final, owner) >= 3:
        facts.stalemates_given = 1
    return facts


def game_facts(games: list, analyses: list, username: str) -> list[GameFacts]:
    """The counts of every game that has an analysis, with the player's result."""
    by_url = {a.game_url: a for a in analyses}
    out = []
    for game in games:
        color, analysis = game.player_color(username), by_url.get(game.url)
        if color is None or analysis is None:
            continue
        facts = facts_of_game(game, analysis, color)
        if facts is not None:
            facts.won = int(game.player_result(username) == "win")
            facts.won_from_five = facts.won * facts.held_five
            out.append(facts)
    return out


# --- Windows and text ---

def _window(facts: list[GameFacts], measure: tuple) -> dict:
    kind, top, bottom, _ = measure
    games = len(facts)
    count = sum(getattr(g, top) for g in facts)
    if kind == "ratio":
        chances = games if bottom == "games" else sum(getattr(g, bottom) for g in facts)
        enough = chances >= MIN_CHANCES
        rate = count / chances if chances else None
    else:
        chances = games
        enough = games >= SLIP_MIN if kind == "per10" else True
        rate = 10 * count / games if (games and kind == "per10") else None
    return {"count": count, "chances": chances, "games": games, "rate": rate, "enough": enough}


def split(facts: list[GameFacts], state: dict | None) -> tuple[list[GameFacts], list[GameFacts]]:
    """(baseline, since) games for an idea: before it was started, and from evidence_from on.

    An idea not started has all dated games as its baseline and nothing since.
    """
    dated = [g for g in facts if g.date]
    if not state or not state.get("started_on"):
        return dated, []
    baseline = [g for g in dated if g.date < state["started_on"]]
    since = [g for g in dated if state.get("evidence_from") and g.date >= state["evidence_from"]]
    return baseline, since


def _day_text(iso: str | None) -> str:
    return date.fromisoformat(iso).strftime("%b %-d") if iso else ""


def _value(w: dict, measure: tuple) -> str:
    kind = measure[0]
    if kind == "per10":
        return f"{w['rate']:.1f} per 10 games" if w["rate"] is not None else "no games"
    if kind == "count":
        return f"{w['count']} in {w['games']} games"
    return f"{w['count']} of {w['chances']}"


def _line(measure: tuple, baseline: dict, since: dict, started: bool, from_day: str | None) -> str:
    label = measure[3]
    if not started or not since["games"]:
        return f"In your games: {label} {_value(baseline, measure)}" + (
            "" if baseline["enough"] else " (too few games)")
    note = "" if since["enough"] else " (too few games yet)"
    return (f"In your games: {label} {_value(since, measure)} since {_day_text(from_day)}{note} "
            f"(before: {_value(baseline, measure)})")


def summarize(key: str, facts: list[GameFacts], state: dict | None) -> dict:
    """The evidence for one idea: baseline and since windows, and the lines the map shows."""
    spec = MEASURES[key]
    baseline_games, since_games = split(facts, state)
    started = bool(state and state.get("started_on"))
    out = {}
    for name in ("primary", "second"):
        measure = spec[name]
        if measure is None:
            out[name] = None
            continue
        base, since = _window(baseline_games, measure), _window(since_games, measure)
        out[name] = {"label": measure[3], "kind": measure[0], "baseline": base, "since": since,
                     "text": _line(measure, base, since, started, (state or {}).get("evidence_from"))}
    out["label"] = "measured, quick scan"
    return out


def slipping(key: str, facts: list[GameFacts], state: dict) -> bool:
    """T12: the "since" window is big enough and the primary measure is no better than before."""
    measure = MEASURES[key]["primary"]
    baseline_games, since_games = split(facts, state)
    base, since = _window(baseline_games, measure), _window(since_games, measure)
    if not since["enough"] or not base["games"]:
        return False
    if measure[0] == "ratio":
        return bool(base["chances"]) and since["rate"] <= base["rate"]
    return bool(base["rate"]) and since["rate"] >= base["rate"]  # a perfect baseline cannot be matched


def badness(key: str, facts: list[GameFacts], state: dict | None) -> float:
    """How far the primary measure is from good, 0 to 1 (used to pick the practice idea)."""
    measure = MEASURES[key]["primary"]
    baseline_games, since_games = split(facts, state)
    w = _window(since_games if since_games else baseline_games, measure)
    if w["rate"] is None:
        return 0.5
    if measure[0] == "ratio":
        return 1 - w["rate"]
    base = _window(baseline_games, measure)["rate"]
    return min(1.0, w["rate"] / base) if base else 0.0
