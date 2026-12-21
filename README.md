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
10 items, or 12 once opening positions exist: 3 warm-ups, up to 2 opening items, 6 main
(positions where you missed something, quiet positions, a replay of a real mistake) and
1 finish. Your place is saved, so a refresh brings the same position back. Review dates
and progress are kept in `data/trainer.db`.

### Openings: keep or react

When an opponent leaves the usual path against your setup (the Catalan as White, the
Pirc as Black), an opening item asks "Keep your setup or react?" and then "Which move?".
The answer to the first question is fixed by the engine, never by opinion, and the item
is taken from your own games (the first start scans every saved game once, about 90
positions, so it takes longer; after that only new games are scanned). When the item
ends, a short reply card for that opponent move is shown with your own record against it.

The same cards are on a printable page, **Before-game sheet**, at
`http://localhost:8765/sheet` (linked from the home screen and from each card). It
prints black on white, two A4 pages. It is for reading before a game, not during it:
using notes in a Chess.com game breaks its fair-play rules. Card text is in
`src/trainer/openings_cards.py`; each line carries an evidence label (engine check,
measured in your games, your own statement, or coach's advice, which is not proven).

### Idea mastery: seven ideas, each with tests

Beside the daily practice there is a second mode for understanding, not memory. Seven ideas
(loose pieces, checks/captures/threats, mating patterns, converting a won game, king safety,
reacting to threats, pawn breaks) each have a rule, a lesson told three ways (the rule first, your
own games, contrast pairs) and three tests. **Know** is five multiple-choice questions (pass 4),
**Explain** is five of your opponent's mistakes where you play the moves that prove why they were
mistakes (pass 4, judged by Stockfish), and **Spot** is ten Lichess puzzles with a clock (pass 8 at 30 s).
Failing a test means the lesson did not work yet: the next block teaches the idea a different way. A
passed idea is retested after 7, 21 and 56 days, and your real games are watched for it slipping.
The lesson that follows a failed Know or Explain opens with a screen of what you missed, with the right
answers and why, even when it comes on a later day. A Spot puzzle counts as shown the moment it appears, so
closing the page does not let you see answers for free; a Know or Explain test you walk away from (the
next day, or by picking another idea) counts as a failed round. If an idea's bank has no fresh items left,
the test says that some items repeat.
A block is about 15 minutes and is reached from the home page card or `http://localhost:8765/#/ideas`.
The design is in `docs/superpowers/specs/2026-12-20-idea-mastery-design.md`; lesson text, test items
and the reviewer notes are in `src/trainer/ideas/`, the Lichess puzzle subset (CC0) in
`src/trainer/ideas/puzzles/`. Progress is in `data/trainer.db` (an older file is upgraded in place).

Without internet the saved games are used. Other commands (`--analyze`, `--review`,
`--prep`, reports) work as before; see `CLAUDE.md`.

Tests: first `.venv/bin/pip install -e '.[dev]'` (and `.venv/bin/playwright install chromium` for the browser tests), then `.venv/bin/pytest` (tests marked `engine` need Stockfish; `tests/e2e` needs
Playwright with a browser installed). The full check of every Spot puzzle is marked `slow` and is skipped by default: `.venv/bin/pytest -m slow`.

## Licences

- python-chess is GPL-3.0-or-later. That matters if this app is ever distributed.
- cm-chessboard 8.15.8 is MIT (`src/trainer/static/vendor/cm-chessboard/LICENSE`).
- The piece images are CC BY-SA 3.0 (Wikimedia Commons standard pieces). Keep the credit
  in `src/trainer/static/CREDITS.md`. The CC BY-NC-SA `staunty.svg` set is not included.
- Stockfish is GPL-3.0 and is run as a separate program.
