# Puzzle data credits

The files in this folder (`<idea>.json`) hold puzzles taken from the **Lichess puzzle database**:

- Source: https://database.lichess.org/#puzzles, file `lichess_db_puzzle.csv.zst`
  (the page said "This file was last updated on 2026-12-02"; downloaded on 2026-12-20, 311,006,374 bytes, 6,217,718 puzzles).
- Licence: the page states "Database exports are released under the Creative Commons CC0 license.
  Use them for research, commercial purpose, publication, anything you like. You can download,
  modify and redistribute them, without asking for permission." (CC0 1.0 Universal,
  https://creativecommons.org/publicdomain/zero/1.0/). No attribution is required; this credit is given anyway.
  The Lichess broadcast games on the same page are CC BY-SA 4.0; none are used here.
- Each puzzle keeps its Lichess `id` and `game_url`, so it can be traced back.

## How the subset was made

1. Kept puzzles rated 400 to 1300 with RatingDeviation at most 90, at least 300 plays and Popularity at least 85.
2. Gave each puzzle to one idea by its Lichess themes, in this order (first match wins):
   - `converting`: theme endgame, no named mate pattern, the solver not behind in material, and promotion, advancedPawn or crushing, or a mate in a rook, queen or pawn endgame;
   - `mating_patterns`: a mate theme with a named mate pattern (backRankMate, smotheredMate, hookMate, arabianMate, anastasiaMate, bodenMate, dovetailMate and others) or mateIn2 or mateIn3;
   - `pawn_breaks`: the first solution move is a pawn move that is not a promotion, theme advantage or crushing, not an endgame, not a mate;
   - `react_to_threats`: theme defensiveMove, not a mate;
   - `king_safety` is not made by theme order but by a different filter, see "King safety: defending your own king" below;
   - `loose_pieces`: theme hangingPiece, not a mate, and the first solution move takes a knight or more;
   - `forcing_moves`: fork, pin, skewer, discoveredAttack, doubleCheck, attraction, deflection, xRayAttack, clearance or interference, with a short solution, not a mate.
3. Drew up to 60 candidates per 100-point rating band per idea (the most popular 400 of the band, shuffled with seed 20261220).
4. Checked every candidate with Stockfish 16 at depth 16 (MultiPV 3, one thread). Kept a puzzle only if the first solution move
   is the engine's best move, or mates as fast as it. `also_ok` lists other moves within PASS_TOLERANCE (0.05 win chance) of the best,
   or other mates that are as fast; for mate in one it lists every mating move. Dropped puzzles whose second move was between 0.05 and 0.10 below the best.
5. Picked 150 per idea, spread evenly over the rating bands. A Lichess game gives at most one puzzle, and a position appears in only one file.

| Idea | Puzzles | Verified pool | Lowest rating | Median | Highest |
|---|---|---|---|---|---|
| loose_pieces | 150 | 460 | 480 | 889 | 1300 |
| forcing_moves | 150 | 492 | 429 | 870 | 1291 |
| mating_patterns | 150 | 540 | 400 | 843 | 1290 |
| converting | 150 | 539 | 403 | 858 | 1289 |
| king_safety | 150 | 336 | 846 | 1178 | 1300 |
| react_to_threats | 150 | 413 | 548 | 944 | 1290 |
| pawn_breaks | 150 | 330 | 715 | 1004 | 1299 |

Lichess has few puzzles below 700 for pawn_breaks and below 600 for react_to_threats, so those files start higher; king_safety starts at 846 (see below).
The scripts that made the files are outside the repository (scratchpad `mastery/scripts/filter.py`, `verify_puzzles.py`, `pick_puzzles.py`).

## King safety: defending your own king

`king_safety.json` was made again after the first version (puzzles that attack an exposed king) turned out to train the punishing
side, not the idea, then a second time after a play-through showed that its lowest-rated puzzles, which the Spot test draws first,
were check escapes in endgames, and a third time because most of its "king attack" puzzles were only the capture of an attacked
queen or rook that happens to give check (69 of 101, and 7 of the 10 lowest-rated). It now trains defending your own king against
a real threat of mate or of a king attack. The other six files are unchanged.

1. From the same CSV, kept puzzles with the theme `defensiveMove`, no mate theme and none of the themes zugzwang, fork, skewer,
   hangingPiece, intermezzo, deflection, attraction, discoveredAttack, trappedPiece, advancedPawn, promotion, sacrifice or quietMove
   (these are puzzles about another tactic), RatingDeviation at most 90, at least 300 plays, Popularity at least 80,
   rating 400 to 1300 (11,446 puzzles; 5,658 of them are not in check). No other idea file or Explain item may share a game or a position.
2. Kept those where the side to move faces a threat against its own king, searched with Stockfish 16 (one thread, depth 16, and again at
   depth 20: both must give the same class):
   - after a null move (it passes) the opponent has a forced mate in 5 or less ("mate threat"), or
   - after a null move the opponent's best line starts with a check that does not take a piece worth 3 or more, needs two or more
     checks before the line settles (the first quiet position), and nets 3 points or more there ("king attack"). A plain capture of
     an attacked queen or rook that happens to give check is not a king attack and is no longer kept.

   The first solution move must leave the opponent no forced mate within the length of the threat (3 for a king attack, 5 for a mate
   threat; depth 16). Puzzles that are in check ("in check") were kept only as a small share, see step 5.
3. Checked those with Stockfish 16 at depth 16 (MultiPV 3, one thread) as in step 4 above.
4. Checked the pool again at depth 20 (MultiPV 5): the first move is within PASS_TOLERANCE of the best, every `also_ok` move is too, no other
   move within 0.04 of the best is missing from `also_ok`, and no forced mate within the threat's length is left for the opponent after the
   first move or any `also_ok` move. Dropped puzzles whose first move only takes a piece worth 3 or more that the opponent cannot
   retake (that wins material, it does not defend the king) and puzzles with fewer than 6 legal moves.
5. Picked 150 rated 846 to 1300 (Lichess has no such puzzles below 846 in this pool), one per Lichess game and per position, spread over
   the rating bands with middlegames first inside a band: 97 "mate threat", 38 "king attack" and 15 "in check". The "in check" ones have a
   first move that is not a king move, no pawn, knight or bishop endgame and a rating of 1100 or more, so the 30 lowest-rated puzzles (the
   first three Spot sets: the test draws the ten lowest-rated unseen ones) are all real threats: 23 mate threats and 7 king attacks.
   They are endgames (low-rated Lichess puzzles that defend a king are), and the defence is often to take the attacking piece. The kind of
   threat is kept in the field `threat` of each puzzle; `tests/test_ideas_engine.py` searches the 30 lowest and 20 others again.

The scripts are outside the repository (scratchpad `mastery/8/ks_filter.py`, `ks_stage2.py`, `ks_verify.py` for the first threat pool,
and `w/ks3_threat.py`, `ks3_prep.py`, `ks3_check.py`, `ks3_pick.py`, `ks3_write.py` for this file).
