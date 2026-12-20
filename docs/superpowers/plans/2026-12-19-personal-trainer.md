# Personal Trainer Implementation Plan

> **For agentic workers:** implement task by task. Sonnet builds, Opus reviews each stage (owner's model rule). Steps use checkbox syntax.

**Goal:** `python -m src.cli <username> --train` starts a local web page with a 10-15 minute daily practice session made from the player's own games.

**Architecture:** Finished games are saved locally, scanned once by Stockfish, and compiled into drills stored in SQLite. A Flask server owns all chess rules, judging and session state. The browser draws the state the server returns and sends moves back.

**Tech Stack:** Python 3.11+, chess (python-chess), Flask 3.1, SQLite, Stockfish 16, plain JavaScript modules, cm-chessboard 8.15.8 (MIT) with `standard.svg` pieces (CC BY-SA 3.0), pytest, Playwright (tests only).

**Spec:** `docs/superpowers/specs/2026-12-19-personal-trainer-design.md`

## Global Constraints

- Bind to 127.0.0.1 only. No paid services, API keys, CDN or other outside requests, except the existing Chess.com public API.
- Existing commands and flags keep working.
- Finished standard games only (`rules == "chess"`).
- The server decides legality and results. The browser holds no answers: the best move is never sent before it is revealed.
- Text is plain English for a 300-rated player. No centipawns, no engine jargon.
- Do not ship `staunty.svg`. Include the cm-chessboard LICENSE and a piece credit.
- Do not commit. The owner has not asked for commits; leave changes in the working tree.
- Tests must not need the network. Tests that need Stockfish use the marker `engine` and run by default when the binary exists.

## Fixed values

- `win_chance(cp) = 1 / (1 + exp(-0.00368208 * clamp(cp, -1500, 1500)))`, range 0 to 1, from the mover's side.
- `BIG_MISTAKE = 0.20`, `PASS_TOLERANCE = 0.05`, `QUIET_TOLERANCE = 0.10`, `ALREADY_LOST = 0.15` (skip critical drills below this), `STILL_WINNING = 0.80` (a finish slips below this), `DANGER = 0.10`.
- Scan depth 12 (`--depth` still overrides). Confirm and judge depth 16. Engine replies depth 14.
- Scores use `mate_score=10000`, so mate in one is 9999.
- Review steps in days: miss 1; passes 3, 7, 21, 60, then retired.
- Session: 3 warm-ups, 6 main (3 critical, 2 quiet, 1 replay), 1 finish: 10 items. At least 2 of the critical main places go to new drills when new ones exist.

## File Structure

- `src/scoring.py`: win chance and shared thresholds.
- `src/engine.py` (modify): versioned cache, one engine per worker, candidate data.
- `src/archive.py`: saved raw games and sync.
- `src/trainer/drills.py`: turns analysed games into drills.
- `src/trainer/judge.py`: judges moves and safety answers.
- `src/trainer/explain.py`: provable sentences and method cards.
- `src/trainer/store.py`: SQLite.
- `src/trainer/session.py`: lesson choice and session building.
- `src/trainer/runner.py`: state machine for one item (find, replay, finish).
- `src/trainer/progress.py`: real-game measurements.
- `src/trainer/app.py`: Flask app and startup.
- `src/trainer/static/`: page, styles, script, `vendor/cm-chessboard/`.
- `tests/`: one file per module, `tests/fixtures/dec19.pgn`, `tests/e2e/`.

## Review Focus

- Page refreshed or tab closed mid-drill: the same item and board come back (Task 6).
- Double click or a stale tab sends a move twice: the second gets 409 and changes nothing (Task 6).
- Damaged or old cache file: redone, not a crash (Task 1).
- Pawn promotion, castling and en passant: playable in the browser (Task 7).
- Few or no games (new player, offline first run): clear message, basic mates still playable (Tasks 2, 5).

---

### Task 1: Scoring and analysis

**Files:** create `src/scoring.py`, `tests/test_scoring.py`, `tests/test_engine.py`, `tests/fixtures/dec19.pgn`; modify `src/engine.py`, `src/cli.py`, `src/profiler.py`, `pyproject.toml`, `.gitignore`.

**Interfaces produced:**
- `win_chance(cp: int) -> float`; the constants above.
- `MoveAnalysis` gains `best_move_uci: str | None`, `played_uci: str`, `win_loss: float`, `clock: float | None`, `missed_mate_in_one: bool`.
- `GameAnalysis` gains `depth: int`, `engine: str`, `scoring_version: int`.
- `analyze_games(games, depth=12, progress_callback=None, workers=None) -> list[GameAnalysis]`, input order kept; `workers` defaults to `min(8, os.cpu_count())`. Attribute `analyze_games.skipped` is not used; unreadable games are returned through optional argument `skipped: list[str] | None`.
- `EngineMissing(RuntimeError)` with message `Stockfish not found. Install it with: sudo apt install stockfish`.

- [ ] Write failing tests: `win_chance(0) == 0.5`; symmetry; clamping; cache redone when depth, engine or `scoring_version` differs, or the file is damaged; missed mate in one keeps `fen` and `best_move_uci` even with a small loss; a slower mate (mate in 2 to mate in 4) is category `good`; order kept with several workers; missing engine raises `EngineMissing`; unreadable and zero-move games land in `skipped`.
- [ ] Implement. Category uses `win_loss`: blunder at 0.20, mistake at 0.10, inaccuracy at 0.05. Keep `cp_loss` for old reports. Save `fen` and best move for every inaccuracy or worse and every missed mate in one. Write cache files atomically. Worst-blunder sorting uses `win_loss`, then `cp_loss`.
- [ ] Old commands (`--analyze`, `--puzzles`, `--review`) still run on the fixture game. Add `flask>=3.1,<4`, a `dev` extra (pytest, playwright) and package data for static files. Ignore `data/`, `reports/`, `.omc/`.

### Task 2: Saved games

**Files:** create `src/archive.py`, `tests/test_archive.py`.

**Interfaces produced:** `sync_games(username, data_dir) -> SyncResult(games: list[Game], new_urls: list[str], offline: bool, skipped: list[str])`.

- [ ] Failing tests with a fake fetcher: first run saves all; later runs fetch only the newest saved month onward and merge by URL; network failure returns saved games with `offline=True`; failure with nothing saved returns an empty list and `offline=True`; a half-written file is not left behind; a username outside `[A-Za-z0-9_-]+` raises `ValueError`; malformed games are listed in `skipped`; variants are left out silently.
- [ ] Implement with request timeouts of 20 seconds. Raw games go to `data/raw/<lowercase username>.json`.

### Task 3: Drills, judging, explanations

**Files:** create `src/trainer/__init__.py`, `drills.py`, `judge.py`, `explain.py` and tests.

**Interfaces produced:**
- `Drill(id, skill, kind, fen, color, best_uci, best_line: list[str], played_uci, mate_in: int | None, point, game_url, game_date, move_number, replay: dict | None)`. `skill`: `see`, `safe`, `convert`. `kind`: `find`, `quiet`, `replay`, `finish`, `basic`. `point`: `mate`, `win_piece`, `save_piece`, `none`. `id` is a hash of kind and FEN. `best_line` is UCI. `game_date` is local time from `end_time`.
- `make_drills(games, analyses, username, engine) -> list[Drill]`; `BASIC_MATES: list[Drill]` (king and queen, king and rook, two rooks; 3 starts each, all legal, none stalemate or check).
- `judge_move(engine, drill, fen, uci) -> Verdict(passed, checkmate, win_before, win_after, mate_after)`.
- `judge_safety(engine, fen_after, answer_uci | None) -> SafetyVerdict(correct, worst_reply_uci | None)`.
- `explain_best(drill) -> str | None`, `explain_played(drill, engine) -> str | None`, `hint(drill) -> str`, `METHOD_CARDS: dict[str, list[str]]`.

Rules:
- Skill `see` is shown as "Look at every check and capture": a missed mate in three or less, or a best move that wins a piece. Skill `safe`: the engine's best reply to the played move captures an owner's piece (knight or larger) and wins at least 2 points of material along the line. Never use `blunder_type`.
- Material points 1, 3, 3, 5, 9. "Wins a piece" means the line, followed to its first quiet position, nets at least 2 points against the position before the move.
- Mate in one: only checkmate passes. Mate in two or three: passes when mate in three or less is still forced afterwards. Otherwise: win chance within `PASS_TOLERANCE` of the best; `QUIET_TOLERANCE` for quiet drills.
- A critical candidate whose original move passes its own judge is dropped, or becomes a finish start when it qualifies.
- Quiet drills: owner's move lost under 0.03, at least four moves within `QUIET_TOLERANCE`, no mate in three, not in check, after move 5.
- Finish starts: the owner is to move with win chance at least 0.95 and either mate in five or less, or at most three enemy units besides the king. One per game, games not won first.
- Replay: starts two owner moves before a critical mistake (later only if the game is too short) in the newest 20 games, and stores the game moves up to the mistake.
- Safety answers: list the opponent's checks and captures; dangerous means it lowers the owner's win chance by at least `DANGER` against the position before it. "None" is correct when nothing is dangerous. A named reply is correct within `PASS_TOLERANCE` of the worst.

- [ ] Failing tests: the December 19 game yields a mate-in-one drill at move 41 with Ra6; Qb7+ fails and Ra6 passes; a slower mate fails a mate-in-one drill but passes a mate-in-three drill; a piece left hanging by a different piece's move is `safe`; all four rules for quiet drills; safety "none" right and wrong; every `BASIC_MATES` position is legal; no explanation is produced when facts do not support it; a back-rank mate says the king has no escape; promotion moves work.
- [ ] Implement. Explanations check every claim on the board. Hints name what to look for, never a square or move.

### Task 4: Store and schedule

**Files:** create `src/trainer/store.py`, `tests/test_store.py`.

**Interfaces produced:** `Store(path)` with `add_drills(drills) -> int` (new only), `due(today)`, `unseen(kind)`, `record(drill_id, today, passed, hinted, safety: dict | None)`, `skill_results(days)`, `safety_stats()`, `replay_stats()`, `save_session(dict)`, `load_session() -> dict | None`, `mark_games_seen(urls)`.

- [ ] Failing tests: the 1/3/7/21/60/retired ladder; a miss resets the ladder; a hint or shown answer counts as a miss; adding the same drill keeps its history; a session survives reopening; a database file from a newer schema gives a clear error; use from several threads.
- [ ] Implement with `user_version` for the schema.

### Task 5: Sessions and progress

**Files:** create `src/trainer/session.py`, `progress.py` and tests.

**Interfaces produced:** `build_session(store, today, rng) -> dict`, `lessons(drills, analyses, games, username) -> list[Lesson(skill, title, detail)]` (at most 3, newest games first), `measure(games, analyses, username) -> Progress` with per-month and total `mate_one (taken, chances)`, `big_mistakes (count, games)`, `won_from_five (won, chances)`, `median_seconds_critical`, `median_seconds_quiet`; `baseline` is every game dated before 2026-12-19.

- [ ] Failing tests: the 10-item mix and order; due first with two places for new; main items in shuffled order so quiet ones are not predictable; fewer items with a plain message when drills run short; no drills at all still gives basic mates; basic and own-game finishes alternate; "+5" means four plies in a row at 500 or more; under 10 chances gives `too few games`; think time adds the increment and ignores moves 1-8 and daily games; games without clocks are skipped.
- [ ] Implement. With the safety check: every second critical or quiet main item; after 10 answers at 80% or better, every fourth; after 20, every eighth.

### Task 6: Item runner and server

**Files:** create `src/trainer/runner.py`, `app.py` and tests; modify `src/cli.py`.

**Interfaces produced:**
- `create_app(store, engine, username, state) -> Flask`; `run_trainer(username, port=8765, depth=12)`.
- Every item endpoint returns the same **view**: `{version, index, total, title, prompt, fen, orientation, legal: {from: [to]}, promotions: [from+to], last_move, source, phase, message, tone, card, actions: [..], reveal: {move, line} | null}`. `phase`: `move`, `safety`, `recheck`, `passed`, `failed`, `slipped`, `done`. `actions`: `hint`, `answer`, `retry`, `next`, `card`, `none`, `keep`, `stop`.
- `GET /api/home`, `POST /api/session` (start or resume), `GET /api/session`, `POST /api/session/act` with `{version, action, uci?}`; `action` also includes `move` and `safety`.

Rules:
- Find: first miss gives the hint; second shows the move, the reason and what the original move allowed. Main prompts are exactly "Play your move." Warm-up prompts may name the theme.
- Safety: the chosen move is held, the board shows it, and the player names the most dangerous reply by moving the opponent's piece, or presses "None". Then `recheck`: keep the move or pick another, with no verdict until committed. Store first move quality, answer quality and whether the player corrected a bad move.
- Replay: follow the game's replies while the player matches the game; otherwise the engine replies. It ends after the player passes the original mistake's move, or two moves after leaving the line. A drop of `BIG_MISTAKE` is a repeat: run it again once with the safety check on, and store whether that fixed it.
- Finish: until checkmate. Stalemate, any draw (including threefold and 50 moves) or a win chance under `STILL_WINNING` is a slip: show the move, then retry from before it. One retry passing does not turn the miss into a pass. `stop` saves the place without counting a miss, and the next session offers it first; `skip` (actions also include `skip` on finish items) records a miss and moves to the next item, so a carried finish is never a gate.
- `version` increases with every change; a mismatch returns 409 with the current view. Illegal moves return 400 and change nothing. Session state is saved after each action.
- Reject requests whose Host is not 127.0.0.1 or localhost, and POSTs that are not JSON.
- One engine guarded by a lock, restarted once if it dies.

- [ ] Failing tests for each rule above, plus: the answer never appears in a view before reveal; refresh returns the same board; results reach the store once.
- [ ] Implement. `--train` syncs, scans with progress in the terminal, makes drills, then prints `Open http://localhost:8765`. A busy port tries the next nine. Offline, skipped games and missing Stockfish show one clear line each. `--port` is optional.

### Task 7: Page

**Files:** create `src/trainer/static/index.html`, `style.css`, `app.js`, `vendor/cm-chessboard/`, `CREDITS.md`, `tests/e2e/test_session.py`.

- [ ] Vendor `src/`, `assets/` (without `staunty.svg`) and LICENSE from the 8.15.8 package. Use Markers and PromotionDialog.
- [ ] Home: new games, at most three lessons, one start or resume button, a small progress section with counts. Drill screen: board, prompt, buttons from `actions`, message. End screen: what was practised, what comes back tomorrow, and one habit for the next game.
- [ ] Board moves by drag or click and by a typed-move box for keyboard use. Readable at 360 px and on a desktop, light and dark. Status changes are announced to screen readers. Respect reduced motion. Server errors show a message and a retry, never a frozen board.
- [ ] Playwright test: a full session with fixture data from home to end screen, including a promotion, a safety check, a refresh mid-drill and zero outside requests.

### Task 8: Real run and notes

- [ ] Run the whole test suite. Run `--train` on the player's real games. Check the measured baselines against the spec (71 of 116 missed, 36 of 116 not won; small differences from rescoring are explained, not hidden).
- [ ] Review a sample of 30 real drills at depth 20 for wrong lessons or false explanations. Fix causes.
- [ ] Update `README.md` and `CLAUDE.md` with the command, architecture and licences. Note that python-chess is GPL-3.0-or-later, which matters if the app is ever distributed.
