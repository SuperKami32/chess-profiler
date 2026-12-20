"""Small builders shared by the trainer tests."""

import chess
import chess.pgn

from src.models import Game, game_from_api
from src.trainer.drills import Drill, drill_id

OWNER = "superkami32"
RIVAL = "Usamie10"


def pgn_from_fen(fen: str, *ucis: str) -> str:
    """A PGN that starts from `fen` and plays the given moves."""
    game = chess.pgn.Game()
    game.setup(fen)
    node = game
    for uci in ucis:
        node = node.add_variation(chess.Move.from_uci(uci))
    return str(game)


def make_game(pgn: str, owner_color: str = "white", url: str = "https://www.chess.com/game/live/1",
              won: bool = False) -> Game:
    """A Game as the API parser would build it, with the owner on `owner_color`."""
    owner = {"username": OWNER, "rating": 300, "result": "win" if won else "resigned"}
    rival = {"username": RIVAL, "rating": 300, "result": "resigned" if won else "win"}
    return game_from_api({
        "url": url, "pgn": pgn, "time_class": "rapid", "time_control": "900+10",
        "rated": True, "rules": "chess",
        "white": owner if owner_color == "white" else rival,
        "black": owner if owner_color == "black" else rival,
    })


def fen_before(pgn_text: str, move_number: int, color: str) -> str:
    """The position before a move of the PGN, found by number and colour."""
    import io

    game = chess.pgn.read_game(io.StringIO(pgn_text))
    board = game.board()
    for move in game.mainline_moves():
        if board.fullmove_number == move_number and board.turn == (color == "white"):
            return board.fen()
        board.push(move)
    raise ValueError("move not found")


def make_drill(fen: str, best: str, mate_in: int | None = None, kind: str = "find",
               point: str | None = None, played: str = "", line: list[str] | None = None) -> Drill:
    return Drill(
        id=drill_id(kind, fen), skill="see", kind=kind, fen=fen,
        color="white" if chess.Board(fen).turn else "black", best_uci=best,
        best_line=line or [best], played_uci=played, mate_in=mate_in,
        point=point or ("mate" if mate_in else "win_piece"), game_url="",
        game_date="2026-12-19", move_number=1,
    )


def line_ucis(text: str) -> list[str]:
    """The UCI moves of a line given in SAN from the starting position, e.g. "d4 Nc6 Nf3"."""
    board = chess.Board()
    out = []
    for san in text.split():
        move = board.parse_san(san)
        out.append(move.uci())
        board.push(move)
    return out


def pgn_of(text: str, headers: dict | None = None) -> str:
    """A PGN of a standard game from a SAN line, with optional extra headers."""
    game = chess.pgn.Game()
    game.headers.update(headers or {})
    node = game
    for uci in line_ucis(text):
        node = node.add_variation(chess.Move.from_uci(uci))
    return str(game)
