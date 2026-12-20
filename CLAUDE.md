# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Chess Profiler pulls game data from the Chess.com public API and generates weakness analysis. Target username: `superkami32`.

## Commands

```bash
# Setup
python3 -m venv .venv && .venv/bin/pip install -e .

# Run
.venv/bin/python -m src.cli <username>              # text report to stdout
.venv/bin/python -m src.cli <username> -n 6          # last 6 months only
.venv/bin/python -m src.cli <username> -f html       # HTML report to reports/
.venv/bin/python -m src.cli <username> -o             # save text report to reports/
.venv/bin/python -m src.cli <username> --analyze      # run Stockfish blunder detection
.venv/bin/python -m src.cli <username> --analyze --depth 16  # deeper analysis (slower)
.venv/bin/python -m src.cli <username> --puzzles             # generate tactic puzzle HTML (implies --analyze)
.venv/bin/python -m src.cli <username> --review              # daily review (yesterday, implies --analyze)
.venv/bin/python -m src.cli <username> --review 2025.02.02   # review a specific date
.venv/bin/python -m src.cli <username> --prep <opponent>     # opponent scouting report
.venv/bin/python -m src.cli <username> --train               # daily practice trainer on http://localhost:8765
.venv/bin/python -m src.cli <username> --train --port 9000   # other port (the next nine are tried if busy)
# while --train runs: http://localhost:8765/sheet is the printable before-game sheet (opening cards)
.venv/bin/pip install -e '.[dev]'                            # pytest and playwright (once)
.venv/bin/playwright install chromium                        # browser tests (once)
.venv/bin/pytest                                             # full suite (engine tests need Stockfish)
```

## Architecture

Pipeline: **API fetch → Game model → Profiler → CLI output**

- `src/api.py` — Chess.com API client. Fetches monthly game archives as raw JSON dicts.
- `src/models.py` — `Game` dataclass and `game_from_api()` parser. Extracts opening names from Chess.com's ECO URLs. All player-relative queries (result, color, rating, accuracy) go through `Game` methods.
- `src/profiler.py` — `build_profile()` aggregates games into a `Profile` with stats by color, time control, opening, loss type, game length, and accuracy trends. `format_profile()` renders the text report.
- `src/report.py` — `generate_html()` produces a self-contained dark-theme HTML report with CSS bar charts and SVG sparklines. `save_report()` writes to `reports/`.
- `src/engine.py` — Stockfish integration via `python-chess`. `analyze_game()` walks PGN move-by-move, computes centipawn loss, classifies blunders (hung piece, missed tactic, missed mate, bad trade). Results cached as JSON in `data/processed/`. `analyze_games()` handles batch analysis with caching.
- `src/puzzles.py` — Extracts blunder positions as interactive HTML puzzles with SVG boards (via `chess.svg`). Click to reveal the best move.
- `src/patterns.py` — Blunder pattern recognition: which pieces you blunder with, tactical motifs missed (captures, checks, forks, discovered attacks), board region, eval context (blundering when winning/even/losing). Generates natural-language insights.
- `src/openings.py` — Opening recommendations: identifies problem openings (high frequency, low win rate) and strengths. Generates specific study suggestions.
- `src/review.py` — Daily review mode. Filters games by date, shows result + key mistake per game, identifies the pattern across the day's games. Text and HTML output.
- `src/prep.py` — Opponent prep. Fetches an opponent's games, profiles their openings/weaknesses by color, compares accuracy, generates specific recommendations for what to play.
- `src/scoring.py` — Win chance formula and shared thresholds for the trainer (BIG_MISTAKE, PASS_TOLERANCE, ...). The engine cache is versioned; old or damaged files are redone.
- `src/archive.py` — Saved raw games in `data/raw/<user>.json`; `sync_games()` fetches new months and works offline from the copy.
- `src/trainer/` — The personal trainer (`--train`). `drills.py` turns analysed games into drills (find, quiet, replay, finish, basic mates; opening drills carry `Drill.opening`); `openings.py` is the openings step (card triggers, deviation and mistake moments, the engine's keep-or-react answer, the resumable scan of saved games under `OPENING_RULES`, `record()`); `openings_cards.py` is the eight reply cards and the Pirc checklist as evidence-labelled data (engine claims are re-searched by `tests/test_openings_cards.py`); `sheet.py` renders the printable `/sheet` page; `judge.py` judges moves with Stockfish at depth 16; `explain.py` writes only provable sentences and method cards; `store.py` is SQLite (`data/trainer.db`) with review days 1, 3, 7, 21, 60; `session.py` builds the session (10 items, 12 with 2 opening items after the warm-ups) and lessons; `runner.py` is the state machine for one item (opening items start in a `plan` phase: `plan_keep` or `plan_react`, then the move; the card is only in the view once the item has ended); `progress.py` measures real-game results (mate in one taken, wins from +5, big mistakes) against the baselines; `app.py` is the Flask server on 127.0.0.1 that owns all rules and state (the browser never gets the answer early); `static/` is the page with vendored cm-chessboard. Tests: `tests/`, browser tests in `tests/e2e/`.
- `src/cli.py` — Argparse entry point, wires the pipeline together. Flags: `-n` months, `-f` format, `-o` save, `--analyze`, `--depth`, `--puzzles`, `--review`, `--prep`, `--train`, `--port`.

## Chess.com API

No auth required. Set `User-Agent` header to avoid blocks. Key endpoints:
- Archives list: `GET /pub/player/{username}/games/archives` → `{"archives": [url, ...]}`
- Monthly games: `GET /pub/player/{username}/games/{YYYY}/{MM}` → `{"games": [...]}`

Game objects include: `white`/`black` (username, rating, result), `time_class`, `time_control`, `accuracies`, `eco` (opening URL), `pgn`, `fen`.

## Environment

- `.venv/` — virtual environment (gitignored)
- `.env` — secrets (gitignored)
- `data/raw/`, `data/processed/` — cached game data (gitignored)
- Stockfish binary at `/usr/games/stockfish` (system-installed)
- `data/raw/`, `data/trainer.db` — saved games and trainer state (gitignored). Run test sessions with a temporary working directory, not the real `data/`. The analysis cache is the exception: `src/engine.py` always writes to the repository's `data/processed/` (safe, it is versioned and can be rebuilt).

## Licences

- python-chess is GPL-3.0-or-later: it matters if the app is ever distributed.
- cm-chessboard 8.15.8 (MIT) is vendored in `src/trainer/static/vendor/`; its LICENSE stays with it. Piece images are CC BY-SA 3.0; keep `src/trainer/static/CREDITS.md`. Do not ship `staunty.svg` (CC BY-NC-SA).
