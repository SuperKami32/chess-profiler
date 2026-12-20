# Personal chess trainer: design

Status: approved by the owner on 2026-12-19. Nothing is built yet.

## Intent and why

The owner is returning to chess after a long break, is rated about 300 rapid on Chess.com, plays two openings, gets lost after them, and struggles to finish won games without a ladder mate. Paid coaching products are out of reach. The README states the goal: "knows me and teaches me chess on my terms."

The current program reports mistakes. This design makes it train the owner on them: pull new games, name the few lessons that matter, let the owner replay those positions on a real board, and bring missed ones back later.

## Evidence

Measured from 242 standard games (January 2023 to August 2026) with Stockfish 16 at depth 12. These are quick-scan numbers, not exact truth.

- Mate in one was available on 116 of the owner's turns. It was missed on 71 of them (61%). In 2026: 9 of 14.
- The owner held a lead of at least +5 for four plies in a row in 116 games and did not win 36. In 2026: 7 of 17. (Re-measured with the final scan: 117 games, because rescoring adds one won game, https://www.chess.com/game/live/122601122024; the not-won count is still 36.)
- 592 owner moves lowered the estimated winning chance by 20 points or more. 244 were labelled missed tactics and 116 hung pieces, using the current labels.
- 775 further moves count as "blunders" by raw centipawns but barely change the winning chance. The current scoring overstates them.
- The owner stalemated the opponent four times while far ahead.
- After move 10 the owner is usually already better in both main openings. Openings are not the first problem.
- The December 2026 win had three missed Qh4+ checks, a missed mate on move 41 (Ra6#), and 13 of 15 minutes left on the clock.

- Clock data from 207 rapid games, after move 8: missed mates in one were played in a median 5.7 seconds, about the same as ordinary moves (5.9), with a median 78% of the starting time left. In 46 of 66 misses the owner played no check at all. This fits "did not stop to look" better than "ran out of time". It does not prove it.

## Goals

1. A 10 to 15 minute daily session made from the owner's own games.
2. First version teaches three skills: see checks and mates; keep pieces safe; convert won games.
3. Explain each lesson in plain English suited to a 300-rated player.
4. Show whether the skills improve in real games, not only in drills.

## Non-goals for the first version

Accounts, hosting, other users, phone app, style analysis, opening courses, automatically altered look-alike positions, importing pasted bot games, AI-written explanations, human-style opponent models. Openings come next; see "Next step: openings".

## Anti-goals

- A nice-looking page that does not train. Pieces must move and answers must be checked.
- Walls of statistics. The home screen shows at most three lessons.
- Punishing a move that still wins easily because the engine prefers another.
- Promises of master strength.

## Constraints

- Runs on the owner's computer (WSL2, browser on Windows) at a localhost address. Works offline except when fetching new games.
- Python, reusing `src/api.py`, `src/models.py` and `src/engine.py`. Existing commands keep working.
- No paid services or API keys. Bind to 127.0.0.1 only.
- Never to be used for help during a live game. It reads finished games only.

## Approaches

1. **Local trainer in the browser (chosen by the owner).** Real board, reuses the code. Needs a small local server and some browser code.
2. **Text coach.** Fastest, but no moving pieces, so weak practice.
3. **Public app.** Closest to the long-term vision, but accounts, hosting and support come before better coaching. Revisit after the local version has helped the owner.

## What the owner sees

Start: `.venv/bin/python -m src.cli superkami32 --train`. It prints an address to open.

```
TODAY                                   3 new games found
1. Look at every check      missed mate in one: 2 times
2. Keep pieces safe         lost a knight for nothing
3. Finish the win           game of Dec 19, move 41
[ Start today's practice: about 12 minutes ]

DRILL 3 of 10                 from your game, Dec 19
+-----------------+   You are winning. Find the best finish.
|      board      |   [Hint]  [Show answer]
+-----------------+
```

A session has warm-up (two or three mate or check positions), main drills (about six from the owner's games), and one finish-the-game exercise played against the engine.

### Drill rules

- **No giveaways:** main drills say only "Play your move." They mix critical positions with quiet ones where any sensible move passes, so the owner must notice when to stop. Only warm-ups name the theme.
- **Safety check:** on some drills, after the owner picks a move and before it is played, the page asks for the opponent's most dangerous check or capture, or "none". The owner may then change the move. Safe moves get the question too, so it does not signal a mistake. Catching a bad move here is recorded separately as progress. The question appears less often as results improve.
- **Replay the moment:** for a recent game, start two or three moves before the mistake without saying where it is. If the mistake repeats, try again with the safety check on. Record whether the prompt fixed it. If play leaves the original line, continue against the engine for a few moves.

- **Find-the-move drill:** the owner moves a piece. A move passes when it keeps nearly all of the winning chance of the best move. For "mate in one", only mate passes.
- In a mate-in-two or mate-in-three drill, a move passes only if it still forces mate within three moves. If the owner's original move would pass a drill, do not use that position as a find-the-move drill; use it for finishing practice.
- First miss: a hint naming what to look for. Second miss: show the move, the reason, and what the original move allowed.
- **Finish-the-game drill:** the owner plays a won position from their own game, or a basic mate (king and queen, king and rook, two rooks), against the engine until checkmate. Stalemate, a draw, or losing the winning advantage fails it, shows the move where it slipped, and offers a retry from there. The engine plays its normal best defence and never resigns. Own-game finishes start close to the end (a short forced mate, or very few enemy pieces). The owner can stop and resume without it counting as a miss. A finish can also be skipped for today: that counts as a miss and brings it back by the schedule, so one hard finish never blocks the rest of the session. Losing a rook or queen in a basic mate ends the attempt with a retry, because the exercise has turned into a harder one.
- **Method cards:** each basic mate opens with a short card, for example: box the king in, bring your king up, check that the enemy king still has a move. The card can be reopened during the drill.
- **Bringing drills back:** a missed drill returns the next day. Passed drills return after about 3, 7, 21 and 60 days, then retire. Using a hint or the answer counts as a miss. Due drills come first, but at least two main-drill places are kept for new drills, newest games first. Leftovers wait for the next session.

### Explanations

Fixed sentence templates filled from facts checked on the board, for example "Ra6 is checkmate: the king has no escape." If no template can be proven true, show the moves without a claimed reason.

## Parts

- **Analysis:** keep `engine.py`, add engine version, depth and a scoring version to the cache so old results are redone. Judge mistakes by lost winning chance, not raw centipawns. A slower mate is not a mistake, except in mate-in-one drills. Use one engine per batch, not one per game. Save the position and best move for every drill candidate, including missed mates in one where the centipawn loss is small (the current format lacks both for 38 of 71). Standard chess games only.
- **Drill maker:** turns analysed moves into drills in three skills. Candidates are confirmed at a higher depth before use. Skip positions already lost, and duplicates. Use a position only if its point can be shown on the board: mate in three or less, winning a piece, or saving an attacked piece. Do not assign skills from the current `blunder_type` label: about 16% of its hung-piece labels are wrong. File a drill under "keep pieces safe" only when the engine's best reply wins material by capturing an owner's piece, whether or not that piece just moved.
- **Schedule and history:** one local SQLite file, `data/trainer.db`, ignored by git. Stores drills, attempts and due dates.
- **Local server:** serves the page and a small JSON interface. The server, using python-chess, decides legal moves and results; the browser only draws and sends moves.
- **Page:** plain HTML, CSS and JavaScript with a board library stored in the project. No build step.
- **Progress:** per month from real games: mate in one taken, big mistakes per game, wins from +5. Also compare thinking time on critical and quiet moves, using the clock times in the game record. Always show the counts, and say "too few games" below ten chances. Compute the old baselines with this same code and the Evidence definitions before comparing new games.

## Errors

- Chess.com unreachable: use saved games and say so.
- Stockfish missing: one clear message with the install command.
- A game that cannot be read is skipped and listed, never silently dropped.

## Testing

Automated tests for scoring, drill rules, stalemate, scheduling and the server interface, using fixed positions, including the December 19 game. One real-browser check of a complete session before calling it done.

## Success

- The owner can finish a session in 15 minutes without instructions.
- After 30 new games (about 14 chances of each kind), show both results as x of y beside the baselines: 39% of mates in one taken, 69% of +5 games won. Count mate in one as improved only at about 60% or more. Report wins from +5 without a pass mark until there are more games.

## Next step: openings

Built after the first version works, with its own short design. The owner asked for:

- **Stay or switch:** when not to continue with the Catalan setup (d4, c4, g3) or the Pirc (d6, Nf6, g6), and what to play instead.
- **Read the setup, pick the plan:** which variation fits the board, which pawn to push, and whether to move the bishop or knight.

Drills use positions from the owner's games: choose a plan, see why, then play it out. Every recommended line is checked with the engine and a trusted opening source before it is taught.

## Left to the builder

Server library, board library (its licence and the piece images' licence must suit later release), exact thresholds, page styling, file layout.
