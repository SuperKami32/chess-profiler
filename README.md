# chess-profiler
knows me and teaches me chess on my terms.

Pulls your games from the Chess.com public API, finds where you lose them, and
turns your own mistakes into a short daily practice session.

## Daily trainer

```bash
python3 -m venv .venv && .venv/bin/pip install -e .
.venv/bin/python -m src.cli <username> --train            # http://localhost:8765
.venv/bin/python -m src.cli <username> --train --port 9000
```

The first run saves your games to `data/raw/`, scans each one with Stockfish (system
install at `/usr/games/stockfish`) and builds practice positions. With about 240 games
the practice-position step took about 5 minutes on a 16-core computer (longer with fewer
cores), and each step shows a count; later runs only scan new games. Ctrl+C is safe: games already scanned
and practice positions already made are kept, and the next run carries on from there. The page opens on 127.0.0.1 only. A session is
10 items: 3 warm-ups, 6 main (positions where you missed something, quiet positions, a
replay of a real mistake) and 1 finish. Your place is saved, so a refresh brings the
same position back. Review dates and progress are kept in `data/trainer.db`.

Without internet the saved games are used. Other commands (`--analyze`, `--review`,
`--prep`, reports) work as before; see `CLAUDE.md`.

Tests: first `.venv/bin/pip install -e '.[dev]'` (and `.venv/bin/playwright install chromium` for the browser tests), then `.venv/bin/pytest` (tests marked `engine` need Stockfish; `tests/e2e` needs
Playwright with a browser installed).

## Licences

- python-chess is GPL-3.0-or-later. That matters if this app is ever distributed.
- cm-chessboard 8.15.8 is MIT (`src/trainer/static/vendor/cm-chessboard/LICENSE`).
- The piece images are CC BY-SA 3.0 (Wikimedia Commons standard pieces). Keep the credit
  in `src/trainer/static/CREDITS.md`. The CC BY-NC-SA `staunty.svg` set is not included.
- Stockfish is GPL-3.0 and is run as a separate program.
