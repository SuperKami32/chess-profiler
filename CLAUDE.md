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
- `src/trainer/ideas/` — Idea mastery mode (spec: `docs/superpowers/specs/2026-12-20-idea-mastery-design.md`). `__init__.py` has the dataclasses (Idea, Lesson, KnowItem, ExplainItem, Puzzle), the constants (pass marks, clocks, retest days, block minutes) and `validate()`/`ready()`; one module per idea (`loose_pieces`, `forcing_moves`, `mating_patterns`, `converting`, `king_safety`, `react_to_threats`, `pawn_breaks`) holds its lessons and test banks; `reviews.py` records the ChatGPT review (an idea without a Review is hidden); `puzzles/<key>.json` are 150 Lichess puzzles per idea (CC0, `puzzles/CREDITS.md`); `SPOT_NOTES` says on the map what a Spot file really trains (converting, king_safety); `mastery.py` is the pure state machine (transitions T1-T12, item drawing); `evidence.py` measures real-game facts and slipping; `block.py` is the 15-minute block (lesson, Know, Explain, Spot; plans, judges, saves result and block in one transaction). Routes in `app.py`: `/api/ideas`, `/api/idea/block`, `/api/idea/block/act`, `/api/idea/<key>/lesson/<way>`, `/api/idea/try`; front end `static/ideas.js` (hash routes `#/ideas`, `#/block`, `#/idea/<key>/lesson/<way>`). Explain judging uses `judge.judge_free_move` and `explain.explain_fen_move`. The re-teach items of a failed Know/Explain are kept in the `meta` table (key `idea_reteach:<idea>`, written in the same transaction as the result, cleared when the lesson is finished) so they survive the day's block; a Know/Explain test half done when its block is replaced (the next day, or another idea picked) is judged like a finished one with the unanswered items counted wrong (`block._close_unfinished`: five answered right then Stop is a pass); an Explain item counts as answered the moment it ends and its line is shown, not when Next is pressed; the tests of an unfinished retest that were already run are kept in the `meta` table (key `idea_retest:<idea>`, tied to the retest date) and not run again, and T9/T11 apply when the third is done; Spot puzzles are marked seen when shown; tests that had to repeat items say so (`repeats`, `repeat_note`). The Explain proof is only what is on the board (`ideas.proof_reached`: checkmate, or the owner's material up by the goal, no slack, after his move and the engine's best reply, with no exchange taking it back: `ideas.exchange_balance` plays the captures out and answers checks; a check that costs nothing or a chased piece does not stop the proof); stored lines are the depth-20 best line for both sides and end where it does (content test), a test draws at most one one-move item (`mastery.draw_explain`), and each bank has 20+ items, 16+ needing two or more owner moves. Content tests check each stored defender reply against the best defence, and play every item through the real judge with the engine's best owner moves (depth 16, and 20 under `-m slow`; engine replies and stored replies) and require the proof in the moves allowed. `block.choose_idea` is the one place that names the current idea (the map pick is meta `idea_focus`, read by the home card, the map and `begin`), and `block.after_close`/`block.current` look at the states as `begin` will have them once a half-done test of an earlier day has been closed, so the card, the map and Start agree; the next retest is never closer to the day a retest was done than the ladder's own gap (14 days after the first retest, 35 after the second). The board in `ideas.js` is changed through one queue (`queueBoard`) because the board library warns on overlapping changes, and it is destroyed (`dropBoard`) whenever the board is hidden because a hidden board is redrawn by its resize observer in the middle of an animation; the e2e tests fail on any console warning. Store schema is v3 (`idea_state`, `idea_attempts`, `idea_seen`, `idea_block`; older files are upgraded in place). Tests: `tests/test_ideas_*.py` (`tests/ideas_helpers.py` has a one-ply stub engine), engine content checks in `tests/test_ideas_engine.py` (the full Spot check is marked `slow`, run with `-m slow`), browser tests in `tests/e2e/test_ideas.py`.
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
