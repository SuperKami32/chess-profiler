"""Stockfish engine analysis — move-by-move evaluation and blunder detection."""

import io
import json
import os
import queue
import signal
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import suppress
from dataclasses import dataclass, asdict
from pathlib import Path

import chess
import chess.engine
import chess.pgn

from .scoring import (
    BIG_MISTAKE, INACCURACY, MATE_SCORE, MISTAKE, SCORING_VERSION, win_chance,
)

STOCKFISH_PATH = "/usr/games/stockfish"
CACHE_DIR = Path(__file__).parent.parent / "data" / "processed"
MAX_WORKERS = 8


class EngineMissing(RuntimeError):
    """Stockfish is not installed where we expect it."""

    def __init__(self):
        super().__init__("Stockfish not found. Install it with: sudo apt install stockfish")


@dataclass
class MoveAnalysis:
    move_number: int
    color: str  # "white" or "black"
    move_san: str
    eval_before: int  # centipawns from white's perspective
    eval_after: int
    best_move_san: str | None
    cp_loss: int  # always positive, from the moving player's perspective
    category: str  # "good", "inaccuracy", "mistake", "blunder" (by win_loss)
    blunder_type: str | None = None  # "hung_piece", "missed_tactic", "bad_trade", "missed_mate", "other"
    fen: str | None = None  # position before the move; kept for every inaccuracy or worse
    best_move_uci: str | None = None
    played_uci: str = ""
    win_loss: float = 0.0  # win chance lost by this move, 0 to 1, from the mover's side
    clock: float | None = None  # seconds left on the mover's clock after the move
    missed_mate_in_one: bool = False


@dataclass
class GameAnalysis:
    game_url: str
    moves: list[MoveAnalysis]
    depth: int
    engine: str  # engine name, e.g. "Stockfish 16"
    scoring_version: int

    @property
    def blunders(self) -> list[MoveAnalysis]:
        return [m for m in self.moves if m.category == "blunder"]

    @property
    def mistakes(self) -> list[MoveAnalysis]:
        return [m for m in self.moves if m.category == "mistake"]

    @property
    def inaccuracies(self) -> list[MoveAnalysis]:
        return [m for m in self.moves if m.category == "inaccuracy"]

    def player_blunders(self, color: str) -> list[MoveAnalysis]:
        return [m for m in self.blunders if m.color == color]

    def player_mistakes(self, color: str) -> list[MoveAnalysis]:
        return [m for m in self.mistakes if m.color == color]

    def to_dict(self) -> dict:
        return {
            "game_url": self.game_url,
            "depth": self.depth,
            "engine": self.engine,
            "scoring_version": self.scoring_version,
            "moves": [asdict(m) for m in self.moves],
        }

    @classmethod
    def from_dict(cls, data: dict) -> "GameAnalysis":
        """Rebuild from a cache file; raises if the data is damaged or old."""
        moves = [MoveAnalysis(**m) for m in data["moves"]]
        return cls(
            game_url=data["game_url"], moves=moves, depth=data["depth"],
            engine=data["engine"], scoring_version=data["scoring_version"],
        )


def _open_engine() -> chess.engine.SimpleEngine:
    try:
        # its own process group: Ctrl+C stops this program, which then closes the engines
        return chess.engine.SimpleEngine.popen_uci(STOCKFISH_PATH, setpgrp=True)
    except OSError:
        raise EngineMissing from None


def open_into(engines: list) -> None:
    """Open one engine and add it to `engines`, even when Ctrl+C arrives while it starts.

    An engine that is not in the list when a stop comes is never closed, and its thread
    keeps the program from ending. So a Ctrl+C that arrives during the start is held back
    until the engine is in the list, then raised.
    """
    if threading.current_thread() is not threading.main_thread():
        engines.append(_open_engine())
        return
    stopped = []
    previous = signal.signal(signal.SIGINT, lambda signum, frame: stopped.append(signum))
    try:
        engines.append(_open_engine())
    finally:
        signal.signal(signal.SIGINT, previous)
    if stopped:
        raise KeyboardInterrupt


def close_engines(engines) -> None:
    """Quit every engine, holding Ctrl+C back until all are closed.

    A Ctrl+C that lands while one engine quits would skip the rest and leave their
    threads keeping the program alive. The stop is dropped: the caller is already
    leaving. The handler is restored afterwards.
    """
    held = threading.current_thread() is threading.main_thread()
    previous = signal.signal(signal.SIGINT, lambda signum, frame: None) if held else None
    try:
        for engine in list(engines):
            with suppress(Exception):  # already gone
                engine.quit()
    finally:
        if held:
            signal.signal(signal.SIGINT, previous)


def _score_to_cp(score: chess.engine.PovScore) -> int:
    """Convert a PovScore to centipawns from white's perspective.

    Mate scores are converted to large centipawn values.
    """
    return score.white().score(mate_score=MATE_SCORE)


def _categorize_loss(win_loss: float) -> str:
    if win_loss >= BIG_MISTAKE:
        return "blunder"
    if win_loss >= MISTAKE:
        return "mistake"
    if win_loss >= INACCURACY:
        return "inaccuracy"
    return "good"


def _classify_blunder(board_before: chess.Board, move: chess.Move,
                      best_move: chess.Move | None, eval_before: int, eval_after: int,
                      color: str) -> str:
    """Classify what kind of blunder this is by examining the board state.

    Categories:
    - hung_piece: moved a piece to a square where it's captured, or left a piece undefended
    - missed_mate: there was a forced mate that was missed
    - bad_trade: made a trade that lost material (e.g. bishop for pawn)
    - missed_tactic: best move was a capture/check that was missed
    - other: positional blunders that don't fit the above
    """
    # Check for missed mate
    mate_score = MATE_SCORE
    if color == "white":
        if eval_before >= mate_score - 50 and eval_after < mate_score - 50:
            return "missed_mate"
    else:
        if eval_before <= -(mate_score - 50) and eval_after > -(mate_score - 50):
            return "missed_mate"

    # Check if the piece we moved is immediately capturable
    board_after = board_before.copy()
    board_after.push(move)
    to_square = move.to_square
    if board_after.is_attacked_by(not board_before.turn, to_square):
        moved_piece = board_before.piece_at(move.from_square)
        # Check if the square was already defended or if it's a fair trade
        if moved_piece and moved_piece.piece_type != chess.PAWN:
            attackers = board_after.attackers(not board_before.turn, to_square)
            defenders = board_after.attackers(board_before.turn, to_square)
            if len(attackers) > len(defenders):
                return "hung_piece"

    # Check if the best move was a tactic (capture or check)
    if best_move:
        if board_before.is_capture(best_move):
            return "missed_tactic"
        board_test = board_before.copy()
        board_test.push(best_move)
        if board_test.is_check():
            return "missed_tactic"

    # Check for bad trades — we captured but lost material
    if board_before.is_capture(move):
        return "bad_trade"

    return "other"


def _read_game(pgn_text: str | None) -> chess.pgn.Game | None:
    """Parse a PGN; None when it is unreadable or has no moves."""
    if not pgn_text:
        return None
    try:
        game = chess.pgn.read_game(io.StringIO(pgn_text))
    except Exception:  # python-chess raises various errors on broken text
        return None
    if game is None or game.errors or game.next() is None:
        return None
    if type(game.board()) is not chess.Board:  # variants: Stockfish refuses them
        return None
    return game


def analyze_game(pgn_text: str, game_url: str, depth: int = 12,
                 engine: chess.engine.SimpleEngine | None = None) -> GameAnalysis | None:
    """Analyze a single game's PGN with Stockfish.

    Each position is searched once; its score is both the "after" of the move
    before it and the "before" of the move after it, and its first move is the
    best move. Pass `engine` to reuse a running engine.

    Returns None if the PGN can't be read or has no moves.
    """
    game = _read_game(pgn_text)
    if game is None:
        return None

    own_engine = engine is None
    if own_engine:
        engine = _open_engine()

    try:
        limit = chess.engine.Limit(depth=depth)
        board = game.board()
        info = engine.analyse(board, limit, game=game)
        move_analyses = []

        for node in game.mainline():
            move = node.move
            color = board.turn
            moving_color = "white" if color == chess.WHITE else "black"
            move_number = board.fullmove_number
            move_san = board.san(move)
            fen_before = board.fen()

            prev_eval = _score_to_cp(info["score"])
            mover_mates_in_one = info["score"].pov(color).mate() == 1
            best_move = info["pv"][0] if info.get("pv") else None

            board.push(move)
            info = engine.analyse(board, limit, game=game)
            current_eval = _score_to_cp(info["score"])

            sign = 1 if color == chess.WHITE else -1
            if move == best_move:
                # The engine's own choice cannot lose anything; any gap is search noise.
                cp_loss, win_loss = 0, 0.0
            else:
                cp_loss = max(0, sign * (prev_eval - current_eval))
                win_loss = max(0.0, win_chance(sign * prev_eval) - win_chance(sign * current_eval))
            category = _categorize_loss(win_loss)
            missed_mate_in_one = mover_mates_in_one and not board.is_checkmate()

            blunder_type = None
            if category == "blunder":
                board.pop()
                blunder_type = _classify_blunder(
                    board, move, best_move, prev_eval, current_eval, moving_color
                )
                board.push(move)

            keep_position = category != "good" or missed_mate_in_one
            best_move_san = None
            if keep_position and best_move:
                board.pop()
                best_move_san = board.san(best_move)
                board.push(move)

            move_analyses.append(MoveAnalysis(
                move_number=move_number,
                color=moving_color,
                move_san=move_san,
                eval_before=prev_eval,
                eval_after=current_eval,
                best_move_san=best_move_san,
                cp_loss=cp_loss,
                category=category,
                blunder_type=blunder_type,
                fen=fen_before if keep_position else None,
                best_move_uci=best_move.uci() if keep_position and best_move else None,
                played_uci=move.uci(),
                win_loss=win_loss,
                clock=node.clock(),
                missed_mate_in_one=missed_mate_in_one,
            ))

        return GameAnalysis(
            game_url=game_url, moves=move_analyses, depth=depth,
            engine=engine.id.get("name", "Stockfish"), scoring_version=SCORING_VERSION,
        )

    finally:
        if own_engine:
            engine.quit()


def _cache_key(game_url: str) -> str:
    """Generate a cache filename from a game URL."""
    # URL like https://www.chess.com/game/live/122579599228
    game_id = game_url.rsplit("/", 1)[-1]
    return f"analysis_{game_id}.json"


def load_cached(game_url: str, depth: int, engine_name: str) -> GameAnalysis | None:
    """Load cached analysis for a game.

    Returns None when there is no cache file, it is damaged, or it was made with
    another depth, engine or scoring version, so the caller redoes it.
    """
    path = CACHE_DIR / _cache_key(game_url)
    try:
        analysis = GameAnalysis.from_dict(json.loads(path.read_text()))
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None
    if analysis.game_url != game_url:
        return None
    if (analysis.depth, analysis.engine, analysis.scoring_version) != (
            depth, engine_name, SCORING_VERSION):
        return None
    return analysis


def save_cache(analysis: GameAnalysis):
    """Save analysis results to the cache (written whole or not at all)."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path = CACHE_DIR / _cache_key(analysis.game_url)
    with tempfile.NamedTemporaryFile(
            "w", dir=CACHE_DIR, suffix=".tmp", delete=False) as tmp:
        tmp_path = Path(tmp.name)
        try:
            json.dump(analysis.to_dict(), tmp)
            tmp.flush()
            os.replace(tmp_path, path)
        except BaseException:
            tmp_path.unlink(missing_ok=True)
            raise


def analyze_games(games: list, depth: int = 12, progress_callback=None,
                  workers: int | None = None,
                  skipped: list[str] | None = None) -> list[GameAnalysis]:
    """Analyze multiple games in parallel, using the cache when it is current.

    games: list of (pgn_text, game_url) tuples or Game model objects.
    progress_callback: called with (current, total, cached=...) after each game.
    workers: engines running at once (default: CPU count, at most 8).
    skipped: if given, receives the URLs of games that could not be read.

    Results keep the input order; skipped games are left out.
    Raises EngineMissing when Stockfish is not installed.
    """
    from .models import Game

    total = len(games)
    engines: list = []
    results: list[GameAnalysis | None] = [None] * total
    unreadable: list[int] = []
    pending = []
    done = 0

    def report(cached: bool):
        nonlocal done
        done += 1
        if progress_callback:
            progress_callback(done, total, cached=cached)

    try:
        open_into(engines)
        first = engines[0]
        engine_name = first.id.get("name", "Stockfish")
        urls = []
        for i, game in enumerate(games):
            pgn, url = (game.pgn, game.url) if isinstance(game, Game) else game
            urls.append(url)
            cached = load_cached(url, depth, engine_name)
            if cached:
                results[i] = cached
                report(cached=True)
            else:
                pending.append((i, pgn, url))

        if pending:
            count = min(workers or min(MAX_WORKERS, os.cpu_count() or 1), len(pending))
            for _ in range(count - 1):
                open_into(engines)
            idle = queue.Queue()
            for engine in engines:
                idle.put(engine)

            def work(i, pgn, url):
                engine = idle.get()
                try:
                    analysis = analyze_game(pgn, url, depth=depth, engine=engine)
                    if analysis:
                        save_cache(analysis)
                    return i, analysis
                finally:
                    idle.put(engine)

            with ThreadPoolExecutor(max_workers=count) as pool:
                futures = [pool.submit(work, *job) for job in pending]
                try:
                    for future in as_completed(futures):
                        i, analysis = future.result()
                        if analysis:
                            results[i] = analysis
                        else:
                            unreadable.append(i)
                        report(cached=False)
                except BaseException:
                    pool.shutdown(wait=False, cancel_futures=True)
                    raise
    finally:
        close_engines(engines)

    if skipped is not None:
        skipped.extend(urls[i] for i in sorted(unreadable))
    return [a for a in results if a is not None]
