import os
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"
STOCKFISH = "/usr/games/stockfish"


def pytest_collection_modifyitems(config, items):
    """Tests marked `engine` need the Stockfish binary; skip them without it."""
    from src import engine

    if os.path.exists(engine.STOCKFISH_PATH):
        return
    skip = pytest.mark.skip(reason="Stockfish is not installed")
    for item in items:
        if "engine" in item.keywords:
            item.add_marker(skip)


@pytest.fixture(scope="session")
def sf():
    """One running Stockfish for the tests that need it."""
    import chess.engine

    engine = chess.engine.SimpleEngine.popen_uci(STOCKFISH)
    yield engine
    engine.quit()


@pytest.fixture
def fresh():
    """A new engine with an empty hash: some cases only fail on a cold search."""
    import chess.engine

    engine = chess.engine.SimpleEngine.popen_uci(STOCKFISH)
    yield engine
    engine.quit()


@pytest.fixture(scope="session")
def dec19_pgn() -> str:
    return (FIXTURES / "dec19.pgn").read_text()
