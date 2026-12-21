# Idea mastery: learn the rule, prove it, spot it

Status: design for the builder, 2026-12-20. The owner approved this design in conversation on 2026-12-20 (owner statement). Nothing is built yet, apart from the Spot puzzle files in src/trainer/ideas/puzzles/.

It extends the trainer described in docs/superpowers/specs/2026-12-19-personal-trainer-design.md and docs/superpowers/specs/2026-12-20-openings-step-design.md. It keeps their rules, thresholds (src/scoring.py), wording style and evidence labels unless this one says otherwise.

## Intent

The owner, in their own words:

> "reviewing games doesnt teach me shit and memorizing openings also doesnt help. im a systematic person who needs to understand why something works or doesnt so that when a situation does pop up i know exactly how to handle it without ever knowing the answer by heart."

They want tests with pass marks: "failing them means the program didnt teach me well enough or i need more experience with that thing." Understanding means three things, and each gets its own test:

- **Know:** know the rule and when it applies.
- **Explain:** explain why, on the board, by playing the line that proves it.
- **Spot:** spot it fast in a position you have never seen.

The daily practice session stays as it is. This adds about 15 minutes a day on one idea at a time, a map of all seven ideas, and retests that show whether a passed idea stuck.

## Evidence

The measured numbers and every candidate position are in /tmp/claude-1000/s/897928992337/scratchpad/mastery/ideas-brief.md.

- **Measured.** 241 standard games, 2023-01-18 to 2026-12-19, analysis cache at depth 12, refutations at depth 14. 599 moves lost 20 or more points of win chance while the owner was not already lost. Of those:
  - in 356 (59%) a piece was left loose or a free piece was not taken;
  - in 337 (56%) the best move was a check or a capture;
  - in 259 (43%) a threat was already on the board before the move;
  - 154 (26%) were pawn moves.
- **Measured.** Mate in one was taken 47 of 119 times. The most-missed shape is the queen next to the king, protected: 27 of the 72 misses. The same shape is the most common way the owner was mated: 12 of 33.
- **Measured.** 36 of 119 games with a +5 lead were not won. In 22 of them the first big mistake after reaching +5 hung a piece. Four were drawn by a stalemate the owner gave.
- **Measured.** Castling by move 10 or not changes the score little (0.53 against 0.50). 26 of the 33 checkmates against the owner came after castling.

## Goals

1. Seven ideas, taught in a fixed order, each with a short lesson, three tests with pass marks, and retests after 1, 3 and 8 weeks.
2. Every right answer is provable: a fixed option, an engine-checked line, or an engine-checked puzzle move. No opinion is ever graded.
3. A failed test says what to do next. Failing Know or Explain brings a lesson taught another way, with new examples. Failing only Spot brings practice on a gentler clock.
4. A map showing each idea as not started, learning, passed or slipping, with evidence from real games.
5. About 15 minutes a day, after the daily session or on its own.

## Non-goals

- AI-written text at run time, paid services, network access at run time.
- Importing bot games. Public app work: accounts, hosting, other users.
- Changing the existing daily session, its drills or its review ladder.
- Opening theory. The openings step covers the opening decision; ideas 5 and 6 cover the habits.
- Look-alike positions made by changing real ones (the first design's non-goal still holds).

## Anti-goals

- Tests that can be passed by remembering answers. Items are drawn unseen first, and a passed idea is retested with items not used before.
- A pass mark on a judgement call. If a position has two reasonable answers, it is not a test item.
- Grinding. Failing the same test three rounds in a row pauses the idea for a week (see Re-teach).

## Words used here

- **Idea:** one of the seven rules below, with its lessons, its test banks and its Spot puzzle file.
- **Way:** one way of teaching an idea. Each idea has at least three ways, A, B and C, each with its own positions.
- **Round:** one pass through lesson, then Know, then Explain, then Spot, for one idea.
- **Punisher:** in an Explain item, the side that refutes the bad move. The owner plays the punisher.
- **Settled gain:** material the punisher has gained, counted at the first quiet position of a line (drills.settle and drills.material_balance). It is compared with the position the item starts from.
- **Pass clock:** SPOT_CLOCK, 30 seconds from the moment a Spot puzzle is shown until the move is made.

## The seven ideas

Ordered by what costs the owner most (the order is the owner-approved one; the measured numbers above support it). The key names the content module and the puzzle file.

| # | Key | Title | Rule in one line (draft, see the brief) |
|---|---|---|---|
| 1 | loose_pieces | Loose pieces | Before every move find every loose piece, yours and theirs; take theirs, never leave yours. |
| 2 | forcing_moves | Checks, captures and threats | Every move, list their checks, captures and threats, then yours, then choose. |
| 3 | mating_patterns | Mating patterns | When the king has few squares, count them and find the check that covers them all; know the five patterns. |
| 4 | converting | Converting a won game | When ahead: safety first, trade pieces, push the passed pawn, finish with a known method, never stalemate. |
| 5 | king_safety | King safety | Castle early, keep the pawns in front of your king, and ask which line a move opens to your king. |
| 6 | react_to_threats | React to threats | After every opponent move ask what it threatens; answer a threat before any setup move. |
| 7 | pawn_breaks | Pawn breaks | Before pushing a pawn ask what it stops guarding and what it opens; push it to attack, to open a line for you, or to make a passer. |

The final wording of each rule, its "why", its "when it applies" and its near-miss wrong rules are content. They are drafted in the brief and must pass the checks in "Checking content before it ships".

## Content format

Content is fixed data written before shipping, one Python module per idea, like src/trainer/openings_cards.py: Python so tests can import it and so engine checks sit next to the text they support.

### Files

- src/trainer/ideas/__init__.py: the IDEAS tuple in the order above, the dataclasses below, load_puzzles(key) and a validate() used at server start (structure only, no engine).
- src/trainer/ideas/loose_pieces.py, forcing_moves.py, mating_patterns.py, converting.py, king_safety.py, react_to_threats.py and pawn_breaks.py. Each defines IDEA = Idea(...).
- src/trainer/ideas/puzzles/<key>.json: the Spot puzzles (written now, see "Spot").
- src/trainer/ideas/puzzles/CREDITS.md: the source and licence; src/trainer/static/CREDITS.md points to it.
- src/trainer/ideas/evidence.py: the real-game measures.
- src/trainer/ideas/mastery.py: the state machine.
- src/trainer/ideas/block.py: the daily block planner and the step runner.

### Claims and checks

Reuse Claim, Check and LABELS from src/trainer/openings_cards.py. The builder may move them to a shared module such as src/trainer/claims.py and import them back into openings_cards, so nothing that uses them breaks. Every sentence of teaching text that states a fact about a position is a Claim with a label (engine, measured, source, owner, coach), and engine claims carry their Checks. A coach line is shown as advice, never as fact, as on the opening cards.

### The dataclasses

**Idea** has these fields:

| Field | Content |
|---|---|
| key, number, title | as in the table above |
| rule | Claim: the rule, one or two sentences |
| why | tuple of Claims, why it works |
| applies, not_applies | text: when the rule applies, and the closest cases where it does not |
| lessons | tuple of Lesson, at least three, with ways "A", "B", "C" |
| know | tuple of KnowItem, at least MIN_KNOW_BANK (20) |
| explain | tuple of ExplainItem, at least MIN_EXPLAIN_BANK (20), of which at least MIN_MULTI_EXPLAIN (16) need two or more owner moves |
| spot_file | "<key>.json" |
| habit | one sentence for the end-of-session summary, like app.HABITS |
| review | Review or None (see "Checking content before it ships"); an idea with review None is not shown |

**Lesson** has these fields:

| Field | Content |
|---|---|
| way | "A", "B" or "C" |
| title | the lesson's title |
| angle | one line saying how this way teaches |
| intro | tuple of Claims shown before the first board |
| positions | tuple of LessonPosition, two or three |

Way A teaches rule first: the rule, then positions where it decides the game. Way B uses the owner's own games: "you played this, it allowed that, here is what the rule says". Way C uses contrast pairs: two close positions where the rule applies in one and not in the other, so the boundary is seen. No FEN may appear in two ways of the same idea, or in a lesson and a test item.

**LessonPosition** has these fields:

| Field | Content |
|---|---|
| fen | the starting position |
| question | text shown before the first step, such as "White to move. What is loose?" |
| steps | tuple of Step |
| try_from | step indexes where "Try your own move" is offered; empty means none |
| source | "own:<game url>", "lichess:<puzzle id>" or "constructed" |
| goal | Goal or None: what the line proves (checked by tests) |

**Step** has these fields:

| Field | Content |
|---|---|
| uci | the move |
| text | Claim shown after the move |
| role | "good" (the side the lesson recommends, must be within PASS_TOLERANCE of best), "bad" (a mistake on purpose, must lose at least MISTAKE), or "reply" (best defence, must be within PASS_TOLERANCE of best for that side) |
| marks | optional squares to highlight |

**KnowItem** has these fields:

| Field | Content |
|---|---|
| id | for example "lp-k07", unique across all ideas |
| type | "rule" (which statement is the rule), "applies" (a position: does the rule say to act here, and how) or "why" (which reason explains it) |
| question | the question text |
| fen | position, or None |
| options | tuple of Option(text, right: bool, why: str); exactly four, exactly one right |
| checks | tuple of Check: every fact an "applies" option states about the position (a piece is loose, a move wins material, a move mates) |
| way | the lesson way it fits best, or None |

The three wrong options are near misses taken from the idea's list of wrong rules, or near-miss readings of the position. Each wrong option's why says in one sentence why it is wrong. The test shows it only after the answer.

**ExplainItem** has these fields:

| Field | Content |
|---|---|
| id | for example "lp-e03" |
| fen_before | the position before the bad move |
| bad_uci | the bad move |
| line | the stored refutation in UCI, from the position after the bad move, the punisher first, alternating with the best defence; searched at depth 18 when written |
| goal | Goal |
| max_moves | the punisher moves allowed (see "Explain") |
| source | "own:<game url>" or "lichess:<puzzle id>" |
| side_note | text such as "You play Black here: your opponent's side in your game of Jul 20" |

**Goal** is either kind "mate" with moves (the stored forced-mate length), or kind "material" with points, the settled gain of the stored line, at least MIN_GAIN (2).

**Review** has these fields: date, reviewers (for example ("chatgpt",)), summary, and changes (text of what was changed and how each change was checked).

## Data model (SQLite)

The store goes to SCHEMA_VERSION 3. The upgrade adds four tables, in the same way that version 2 added meta: create them if they do not exist, then set the version. A version-0 file gets the whole schema. Existing tables do not change.

**idea_state**, one row per idea that has been started:

| Column | Content |
|---|---|
| idea | TEXT PRIMARY KEY |
| status | not_started, learning, passed or slipping |
| phase | lesson, know, explain, spot or done |
| know_ok, explain_ok, spot_ok | INTEGER 0 or 1, for the current round |
| way | the lesson way to teach next |
| ways_used | JSON list of the ways taught in the current status |
| fails | JSON object: failed rounds in a row per test, for example {"know": 2} |
| spot_clock | seconds: 30, 45 or 60 |
| started_on, passed_on | dates |
| retest_step | 0 to 3 |
| retest_due | date or NULL |
| evidence_from | date: real-game evidence after a pass is counted from here |
| slip_reason | "test", "games" or NULL |
| resting_until | date or NULL |
| updated_on | date |

**idea_attempts**, one row per finished test or practice set:

| Column | Content |
|---|---|
| id | INTEGER PRIMARY KEY |
| idea | the idea key |
| test | know, explain or spot |
| kind | learn, retest or practice |
| day | date |
| score, out_of | for example 4 and 5 |
| passed | INTEGER |
| clock | Spot only, the seconds per puzzle |
| way | the way taught before this attempt |
| items | JSON list of {id, right, seconds (Spot), answer (Know option text or moves played)} |

Lessons finished are also stored here as test "lesson", kind "learn", with score 1 of 1, so the history is one table.

**idea_seen**, one row per test item ever shown:

| Column | Content |
|---|---|
| key | TEXT PRIMARY KEY: "<idea>:<test>:<item id>" |
| idea, test | the idea and the test |
| first_day, last_day | dates |
| times | how often it was shown |
| last_right | INTEGER |

**idea_block:** one row, id 1, data JSON: today's block, its version and its current step. It works like the session table, with a version for the 409 check, so a stale page cannot act twice.

An idea with no idea_state row is not started.

## Mastery states and transitions

The map shows four states. Inside "learning" and "slipping", phase says what comes next. All dates are the trainer's day (TrainerState.today).

| # | When | From | Change |
|---|---|---|---|
| T1 | The owner starts the idea's lesson (from the block or the map) | not_started | status learning, phase lesson, way A, started_on today, spot_clock 30 |
| T2 | The last step of the lesson's last position is reached | learning or slipping, phase lesson | add the way to ways_used, record a lesson row; phase becomes the first of know, explain, spot whose _ok is 0, in that order |
| T3 | Know test passed (at least 4 of 5) | phase know | know_ok 1, fails.know 0, phase to the next test not ok, or T8 |
| T4 | Know test failed | phase know | know_ok 0, fails.know +1, way to the next way not in ways_used (cycling A, B, C), phase lesson; T10 if fails.know reaches 3 |
| T5 | Explain test passed (at least 4 of 5) or failed | phase explain | as T3 or T4, for explain |
| T6 | Spot set at the pass clock (30 s), at least 8 of 10 in time | phase spot | spot_ok 1, fails.spot 0; then T8 if all three are ok |
| T7 | Spot set failed, or a practice set at a gentler clock | phase spot | below 8 of 10 at 30 s: spot_ok 0, fails.spot +1, spot_clock 60. At 60 or 45 with 8 or more of 10: spot_clock one step down (60 to 45 to 30). Below 8: same clock, new puzzles. No lesson is planned. |
| T8 | know_ok, explain_ok and spot_ok are all 1 | learning or slipping | status passed, phase done, passed_on today, retest_step 0, retest_due today + 7 days, evidence_from today, slip_reason NULL, ways_used [], fails {} |
| T9 | A retest is finished and all three of its tests passed | passed, retest due | retest_step +1. After the third retest, retest_due is NULL: the idea is held for good, though game evidence can still mark it slipping. Otherwise retest_due = passed_on + 21 or 56 days; if the retest was done after its date, at least the ladder's own gap (14 or 35 days) from today; never on or before today (see "The next retest after a late one"). |
| T10 | Three failed rounds in a row of the same test | learning or slipping | resting_until today + 7; the block skips the idea until then; way resets to A; fails for that test resets to 0 |
| T11 | A retest is finished and any of its tests failed | passed | status slipping, slip_reason test, each _ok set from that retest. If Know or Explain failed: way is the next way, phase lesson. If only Spot failed: phase spot, spot_clock 60. |
| T12 | Game evidence says slipping (see "Evidence from real games") | passed | status slipping, slip_reason games, know_ok explain_ok spot_ok 0, phase know, retest_due today. Passing all three again gives T8, which restarts the ladder and the evidence window. |

Rules around the table:
- **Retests** come at 1, 3 and 8 weeks: day 7, 21 and 56 after passed_on. A retest is the same three tests, Know, Explain and Spot, with the same pass marks and the pass clock, using items never shown before. All three are always run, so the remedy knows which failed.
- **A retest left unfinished** keeps the tests already run (with their results and the retest date, in meta `idea_retest:<idea>`); the next retest block starts with the tests not yet run, and T9 or T11 apply when the third is done. A Know or Explain test left half done is judged on what was answered, the unanswered items counting as wrong: five answered then Stop is a pass, four right and one unanswered is a pass, three right is a fail (T4 and a re-teach). An Explain item counts as answered when it ends and its line is shown, so it cannot be thrown away by leaving.
- **The next retest after a late one.** The ladder stays counted from the pass (day 7, 21, 56), but a retest is never due on or before the day the one before it was done. A retest done after its date gives the next one at least the ladder's own gap from that day (14 days after the first retest, 35 after the second); a retest done on time gives the ladder date.
- **An overdue retest** does not change the status. The map says "retest due", and the block puts due retests first.
- **The same test at most twice a day,** counting learn and retest attempts but not Spot practice sets. This stops a Know bank being worked out by trial.
- **Order inside a round.** A test is offered only when the tests before it in the order Know, Explain, Spot are ok in this round. After a re-teach, the owner redoes only the test that failed; tests already passed in the round stay passed.
- **The current idea** for the block, in order:
  1. an idea with a retest due, the oldest due first;
  2. a slipping idea, the oldest slip first;
  3. the learning idea with the lowest number that is not resting;
  4. the not-started idea with the lowest number.

  The owner can start or continue any idea from the map, and that idea becomes the current one until it is passed.

## Know

- **Drawing.** KNOW_ITEMS = 5 items from the idea's bank: at least one of each type (rule, applies, why), never-shown items first. After that, items shown longest ago, but only those last shown at least REUSE_AFTER_DAYS (21) earlier. Items are drawn without repeats in a test.
- **Showing.** One item at a time. The server shuffles the four options with the block's random generator and sends them with ids a to d. Which id is right stays on the server.
- **Judging.** Exact: the chosen id is right or wrong. There is no partial credit, no hint and no second try in a test.
- **Feedback.** After each answer: right or wrong, the right option, and the why of the option chosen. A test is not a lesson, but hiding the reason teaches nothing. After the fifth item: the score and "Passed" or "Not yet".
- **Pass:** at least KNOW_PASS = 4 of 5.

## Explain

The owner is shown a position, sees the bad move played, and must prove on the board why it loses by playing the refutation against the engine's best defence.

- **Drawing:** EXPLAIN_ITEMS = 5 from the idea's bank, chosen as for Know (unseen first, then reuse after 21 days), with two rules on top. At most EXPLAIN_ONE_MOVERS = 1 of the five is a one-move item (its proof is the first owner move: a capture that stands, or a mate in one), so a test makes the owner play a line, not one move like a Spot puzzle without a clock; the cap gives way only when the bank has no other items. At least two items come from the owner's own games when the bank has them (the cap comes first: own-game items that are one-movers count against it). A bank has at least 20 items with at least 16 of two or more owner moves, so a learn test and three retests (four tests of five) draw items never shown before. This holds on the real retest dates (days 0, 7, 21, 56): the own-game preference takes never-shown items only, and a seen item is reused only when no unseen one is left. Know does the same: after the one-of-each-type minimum it fills from the type with the most unseen items left.
- **Showing.**
  - The board starts at fen_before, oriented for the punisher. The bad move is played on the board and highlighted as the last move.
  - The prompt is always: "<SAN> was a mistake. Prove why: play the best moves for <colour>." The side_note says whose side this is.
  - The goal is not named ("win material" or "mate"), because that would give the answer away.
  - Only the punisher's legal moves are sent.
- **Engine replies.**
  - After each owner move that does not prove the item, the defender plays its best move at CONFIRM_DEPTH (16).
  - While the game is still on the stored line, the reply is the stored line's move, so the item plays out the same way every time. That line was searched at depth 20 when written: every reply in it is the engine's best (or within 10 centipawns of it).
  - Off the line, the reply comes from a fresh depth-16 search.
- **Each owner move must hold** (the same rule as judge.judge_free_move):
  - The move's win chance for the punisher is within PASS_TOLERANCE (0.05) of the best move's, at depth 16.
  - A close call (within RECHECK_BAND) is searched again at RECHECK_DEPTH (20).
  - For a mate goal, the move must give mate, or keep a forced mate that fits in the moves left (judge.moves_to_mate). A slower mate within the budget passes.
  - A move that fails ends the item as failed.
- **Proof reached: on the board, never from an engine line.** What the engine says would happen after a move never counts; the owner has to play the line until the gain is really on the board.
  - **Mate goal:** the board is checkmate with the defender to move, within max_moves owner moves.
  - **Material goal:** after an owner move and the defender's best reply, the owner's material (material_balance) is up by the goal (no slack) on where the item began (right after the bad move), and at least MIN_GAIN, and the exchanges on the board do not take it back (ideas.exchange_balance: the captures are played out to EXCHANGE_PLIES = 8, a side in check must answer the check, the side not in check may stop capturing; its value must be at least the material now). A capture that is about to be recaptured, or a gain that a check is about to cost, does not count until it has been played out. A check that costs nothing, or a piece that is merely attacked while the owner is to move, does not stop the proof: an owner who plays the engine's best move every time is proved in the moves allowed. This is ideas.proof_reached.
  - Checkmate also proves a material goal.
- **Budget.** max_moves is the owner moves the stored line needs to reach the proof, plus one, and at most EXPLAIN_MAX_MOVES (5). The stored line has at most MAX_STORED_LINE_MOVES = 4 owner moves (a longer one is a lesson position), and it ends where the proof does: the last owner move and, for a material goal, the reply to it (a content test replays every line with the proof rule and checks this). Running out of moves without the proof fails the item.
- **Feedback when the item ends:**
  - The stored line in SAN, step by step on the board.
  - One proven sentence from the explain module: "After it, Qxh2 is checkmate." or "After it, Bxa8 takes your rook on a8."
  - On a failure, which move broke and how many points of win chance it gave away.
  - The builder adds a function to explain.py that takes a FEN and a move instead of a Drill (the logic of explain._explain_move), so Explain and try-your-own-move can reuse it.
- **Pass:** at least EXPLAIN_PASS = 4 of 5. No hints in a test.
- **Where items come from:**
  - **Own games first.** The brief lists eight verified candidates per idea, with FEN, bad move, refutation and proof.
  - **Then Lichess puzzles.** A Lichess puzzle begins with the opponent's blunder, so "why does their last move lose?" fits exactly. These must not be in the Spot files: /tmp/claude-1000/s/897928992337/scratchpad/mastery/out/verified.json holds 3,267 engine-checked puzzles, of which 1,050 are used for Spot.
  - **Constructed positions** last.

## Spot

- **Source.** src/trainer/ideas/puzzles/<key>.json, written now, from the Lichess puzzle database (CC0).
  - 150 puzzles per idea, 1,050 in all, rated 400 to 1300 and spread over 100-point bands.
  - One puzzle per Lichess game, and no position in two files.
  - Each was verified with Stockfish 16 at depth 16 (MultiPV 3): the first solution move is the best move, or mates as fast.
  - The fields are described at the top of each file. How the subset was chosen is in src/trainer/ideas/puzzles/CREDITS.md.
- **Drawing.**
  - SPOT_ITEMS = 10: the ten lowest-rated puzzles of the idea never shown, then shuffled. So sets get slowly harder as the owner works through the file.
  - When fewer than ten unseen remain, the rest are those shown longest ago and answered right, at least 60 days earlier.
  - With 150 per idea that is fifteen sets before any reuse.
- **Showing.**
  - The board is shown at lichess_fen, and opponent_move is played and highlighted, so the owner sees what just happened.
  - The prompt is "Your move." with no theme name, since the idea is known from the block.
  - A countdown bar runs for the current clock.
  - The server records shown_at when it sends the puzzle. It counts the time as received_at − shown_at, plus a GRACE of 1 second for the page.
- **Judging.** The first move only:
  - Right when it equals first, is in also_ok, or gives checkmate. also_ok was computed when the file was made.
  - Right and in time counts. Right but late is shown as "right, but too slow" and does not count.
  - When the countdown ends, the page sends "timeout"; the server also checks the time on any action.
  - After the move or timeout, the rest of the Lichess solution plays out as a step-through. It is shown, not judged, because Spot measures noticing, and the line was proven when the file was made.
- **No engine.** Spot needs no engine at run time.
- **Pass:** at least SPOT_PASS = 8 of 10 in time, at SPOT_CLOCK = 30 seconds.
- **Gentler clock.** After a fail, practice sets run at 60 seconds, then 45, then 30 again (T7). Only a set at 30 seconds can pass the test.
- **Stopping.** Stopping during a Spot set throws the set away without a result. Its puzzles count as shown, so stopping cannot be used to see answers.
- **King safety:** the file trains defending your own king. Its puzzles are Lichess defensiveMove puzzles (no mate theme) where the side to move faces a threat against its own king: the opponent threatens mate in 3 or less, or a check-led attack that wins 3 points or more (Stockfish 16, null move at depth 16), or (at most 15 of the 150, rated 900 or more, six or more legal moves, a first move that is not a king move) it is in check; the first solution move leaves no forced mate in 3 or less and does not merely take a piece that cannot be retaken. The Spot test draws the lowest-rated unseen puzzles first, so the file is built so that those are threats to the king, not check escapes in endgames. All of it is re-checked at depth 20. The map says so (SPOT_NOTES). The punishing side, winning an exposed king, is what the Explain items of this idea test. How the file was made is in puzzles/CREDITS.md.
- **Converting** (measured on the file): Lichess puzzles start from a nearly level position, so this file trains endgame finishing (promotion, endgame tactics, endgame mates), not trading down when ahead. Trading down and stalemate are covered by Know and Explain.

## Lessons and try-your-own-move

- **Stepping.** A lesson opens with the rule and the intro Claims, then each position:
  - The board shows the position and its question.
  - Next and Back step through the line, one move at a time, each with its fixed text and highlighted squares.
- **Try your own move.**
  - At a step listed in try_from, a button lets the owner move the side to move.
  - The engine answers at depth 16 for up to TRY_MAX_PLIES (12) plies.
  - After each owner move the server says, in fixed templates, whether it holds or breaks:
    - "Holds: your move keeps nearly all of the winning chance (within 5 points of the best)."
    - "Breaks: this gives away 31 points of winning chance." Then the proven sentence from explain, when there is one.
  - "Back to the lesson" returns to the step.
  - Nothing is graded or stored except a count of tries.
- **Reaching the end** of the last position finishes the lesson (T2).
- **Reading again.** From the map the owner can read any lesson of a started idea at any time. Reading outside the block changes no state.

## Re-teach and practice

- **Know or Explain failed:**
  - The next lesson is the next way not yet used in this status (A, then B, then C), with its own positions.
  - It opens with a short screen of the items the owner got wrong, each with the right answer and the why.
  - The retaken test draws items not yet shown, so the examples are new.
  - When all three ways have been used, the cycle starts again at A.
  - Three failed rounds of the same test in a row rest the idea for a week (T10). The map then says "Resting until Jan 4: play some games and come back to it." This answers the owner's "or i need more experience with that thing".
- **Only Spot failed:** no lesson. Practice sets on the gentler clock (T7), ten new puzzles each, until a set at 30 seconds reaches 8 of 10.

## Evidence from real games

- **What is counted.** For each idea, a primary measure (shown on the map, used for slipping) and sometimes a second one (shown only).
- **What it is computed from:**
  - the cached depth-12 analysis (win_loss, best_move_uci, eval_before and eval_after);
  - the PGN replayed with drills._plies;
  - static board tests that already exist: drills._wins_a_capture with min_victim 3, which finds a loose piece of a knight or more, and material_balance.

  No new engine time is needed.
- **Where it runs.** In run_trainer at start, after the games are analysed. The results are cached in memory in TrainerState, like the opening records.
- **Words for the measures:**
  - A **loose owner piece after a move:** with the opponent to move, _wins_a_capture is true at min_victim 3.
  - A **threat on the board before the owner's move:**
    - the owner is not in check;
    - and, on the board with a null move pushed (the opponent to move), either _wins_a_capture at min_victim 3 is true or the opponent has a mate in one.

| Idea | Primary measure | Second measure |
|---|---|---|
| 1 Loose pieces | Pieces left loose: owner moves with win_loss ≥ BIG_MISTAKE that leave a loose owner piece. Per 10 games, lower is better. | Free pieces taken. Chances are owner turns where a loose enemy piece of a knight or more could be taken, and the owner either took one or lost at least MISTAKE. A hit is taking one and losing less than MISTAKE. |
| 2 Checks, captures, threats | Missed forcing moves: owner moves with win_loss ≥ BIG_MISTAKE whose cached best move gives check or captures. Per 10 games. | The trainer's safety-question results (store.safety_stats), shown as drill practice, not game evidence. |
| 3 Mating patterns | Mate in one taken, x of y (progress.measure's Rate) | Forced mates allowed: owner moves where eval_after shows a mate for the opponent and eval_before did not. Per 10 games. |
| 4 Converting | Won from +5, x of y (progress.measure's Wins) | Stalemates given while ahead: count. |
| 5 King safety | Mated or mate allowed by move 25: games where the owner was checkmated, or allowed a forced mate in 3 or less, at move 25 or earlier. Per 10 games. | Castled by move 10: x of y games (shown only). |
| 6 React to threats | Threats answered, x of y. Chances are owner turns with a threat on the board. A miss is win_loss ≥ MISTAKE with a loose owner piece, or a mate in one for the opponent, still there after the move. A hit is win_loss < MISTAKE. | none |
| 7 Pawn breaks | Pawn moves that cost: owner pawn moves with win_loss ≥ BIG_MISTAKE. Per 10 games. | Pawn moves that left a piece loose: count. |

- **Windows.** The baseline is every owner game dated before the idea's started_on. "Since" is every game dated on or after evidence_from.
- **The map shows both,** as x of y or per 10 games with the counts, and "too few games" below MIN_CHANCES (10) chances or 10 games, as progress.py does.
- **Slipping by games (T12):** a passed idea becomes slipping when the "since" window has at least SLIP_MIN (10) chances, or 10 games for per-10-games measures, and the primary measure is no better than the baseline. For a rate, the since rate is at most the baseline rate. For a per-10-games count, it is at least the baseline.

  This is a rough rule on small numbers, and the map says so. Since it only ever triggers a retest, a false alarm costs one 15-minute block.
- **Labels.** These are quick-scan numbers at depth 12, labelled "measured, quick scan" like the first design's.

## The daily block and the session

- **Where it sits.** The daily session (warm-ups, opening, main drills, finish) does not change.
- **After the session,** the summary screen gets a button "Continue with today's idea (about 15 minutes)".
- **On the home screen,** a card under the session card shows the current idea, its state and its next step ("Loose pieces: Explain test next"), with Start or Continue. The owner can run the block without the session (standalone), and from the map.
- **Planning.** One block per day, in idea_block. At the start the planner picks the current idea (see the transition rules) and lays out steps until the estimate reaches IDEA_MINUTES (15). The estimates are lesson 6, Know 3, Explain 7, Spot set 5 and retest 15 minutes.
  - **A retest** is the whole block: Know, Explain and Spot.
  - **Learning:**
    - phase lesson: the lesson, then the next test;
    - phase know: Know, then Explain if time is left;
    - phase explain: Explain, then Spot;
    - phase spot: Spot sets, up to three.
  - **After every step** the planner looks again, because a failed test changes the phase. It goes on while time is left and the twice-a-day limit allows. Otherwise the block ends with "Done for today" and the next step.
  - **When everything is passed and nothing is due,** the block offers one Spot practice set for the idea whose real-game primary measure is furthest from good. It records the set as practice and changes no state.
- **No idea started yet.** The first block starts idea 1 with lesson way A (T1).
- **Home JSON** gains an "idea" object: key, title, status, phase, next step text, minutes, and whether today's block is done.
- **Summary.** The end-of-session summary is unchanged. Each idea's habit line appears on the block's done screen.

## Pages and interface

- **Pages.** The page stays one HTML file with plain JavaScript and the vendored cm-chessboard. New views are reached by hash routes: #/ideas (the map), #/block (today's block: lessons and tests inside it), and #/idea/<key>/lesson/<way> (reading a lesson again).
- **Rules.** The server owns all rules and state, and the browser never receives an answer before it is earned. Every new route keeps the only_local check and the JSON-only POST rule. POST actions carry the block version, as /api/session/act does, and a stale version gets 409 with the current view.

### API

- GET /api/ideas: the map. For each idea, in order:
  - number, title and status;
  - the phase and the tests passed in this round;
  - the next retest date and resting_until;
  - the primary and second evidence lines, with baseline and since;
  - the lesson ways read;
  - whether content is ready (review set).
- POST /api/idea/block: start or resume today's block. Returns the current view.
- GET /api/idea/block: the current view.
- POST /api/idea/block/act with {version, action, uci?, option?}. Actions:
  - next, back: lesson steps;
  - try, try_move, try_back: try your own move;
  - answer: Know, with an option id;
  - move: Explain or Spot, with uci;
  - timeout: Spot;
  - continue: to the next step;
  - stop.
- GET /api/idea/<key>/lesson/<way>: reading a lesson outside the block. Read-only, with its own small state in the page. Try-your-own-move here uses POST /api/idea/try {fen, moves, uci}, which the server replays and judges; it changes no state.

### What each view carries

- **Common fields:** title, prompt, fen, orientation, legal (a map, empty when no move is expected), last_move, message, tone, actions, step "3 of 5", and the block's version, index and total.
- **Know:** question; options as [{id, text}]; then, after the answer only, right_id and why.
- **Explain:** side_note. The line and the sentences come only after the item ends.
- **Spot:** clock_seconds and shown_at, so the page can draw the countdown. The solution, also_ok and the seconds taken come only after the move or the timeout.
- **Results screen:** the score, pass or not yet, the per-item list, and what comes next ("Next: a different lesson on loose pieces" or "Next: Spot practice at 60 seconds").

### The map

- **Rows.** Seven rows in order. Each row has:
  - the title and a state chip: not started, learning, passed or slipping (resting and retest due show as small notes);
  - one detail line, for example "Know passed, Explain next", "Passed Jan 2; retest Jan 9" or "Slipping: Spot 6 of 10 on Feb 3";
  - the evidence line, for example "In your games: pieces left loose 1.2 per 10 games since Jan 2 (before: 4.6)";
  - buttons: Start, Continue, or Read lessons.
- **Content not ready.** An idea whose review is missing shows "Not ready yet" and cannot be started.

## Checking content before it ships

The approved design says every line is Stockfish-checked, and an adversarial ChatGPT pass is verified before use.

- **Structure tests** (tests/test_ideas_content.py, no engine):
  - every idea is in IDEAS, in order, with at least three lesson ways, at least 20 Know items with at least 6 of each type, and at least 20 Explain items, of which at least 16 need two or more owner moves, and every stored line ends where its proof on the board does;
  - every Know item has exactly four options with exactly one right, and a why for each;
  - every Claim label is valid;
  - every FEN parses and every move is legal in its position;
  - no FEN is shared between lesson ways, lessons and test items, or test items and puzzle files (compared with drills.pos_key);
  - item ids are unique;
  - every puzzle file loads, has 150 puzzles and the documented fields, and every move in it is legal;
  - no puzzle is in two files;
  - every idea that ships has review set.
- **Engine tests** (tests/test_ideas_engine.py, skip without Stockfish):
  - lesson Steps: a good or reply move is within PASS_TOLERANCE of the best at depth 16, and a bad move loses at least MISTAKE;
  - each lesson goal is reached by its line;
  - every Check of a Know item holds as on the opening cards;
  - for every Explain item:
    - the bad move loses at least BIG_MISTAKE for the side that played it;
    - the stored line's first move is within PASS_TOLERANCE of the best;
    - playing the stored line against depth-16 best defence reaches the goal within max_moves, using the same judging code the test uses;
  - 20 puzzles per file, chosen at random, still have first as the best move at depth 16. The full file check is marked slow.
- **Adversarial review.** For each idea the builder sends the rule, why, applies, near misses, lesson texts and Know items to ChatGPT through the Proxima MCP, as one round. The material leaves out game links, dates, the username and anything personal.
  - Ask for an adversarial critique: wrong claims, rules that are too absolute, near misses that are actually right, and options with two defensible answers.
  - Check every point with the engine or the rules of chess before changing anything.
  - Record the result in the idea's Review: what was changed, what was rejected and why.
  - If Proxima is not available, say so and leave review None, so the idea is not shown.
  - Gemini as a second reviewer is optional.
  - The outcome also goes in the commit message and the project vault.

## Errors

- **Stockfish missing:** the existing single message. Lessons can still be read and Know and Spot still work. Explain and try-your-own-move say "The chess engine is needed for this step."
- **A missing or damaged puzzle file:** Spot for that idea is unavailable. The map says so and the content test fails. Other ideas are unaffected.
- **A content module that fails validate() at start:** that idea is hidden and a notice is printed, as for unreadable games.
- **The database:** schema newer than the program gives the existing StoreError. Save failures return 500 with "Your progress could not be saved." as now. A result and the block state reach the file together or not at all, as record_and_save does for sessions.

## Tests

The layout is the existing one: unit tests in tests/, engine tests that skip without Stockfish, and browser tests in tests/e2e/.

- **Mastery** (no engine): every transition T1 to T12 from a fixed state, including:
  - re-teach picking the next way;
  - three fails causing rest;
  - the retest dates 7, 21 and 56 days after passed_on, and the late-retest rule;
  - a retest failing only Spot giving slipping with phase spot at 60 s;
  - a games slip giving phase know with all three tests reset;
  - the twice-a-day limit;
  - the current-idea order (retest due, slipping, learning, new).
- **Drawing:** unseen first, the 21-day and 60-day reuse rules, one of each Know type, lowest-rated unseen puzzles, and no item twice in a test.
- **Know:** options are shuffled, the right id is not in the view before the answer, and 4 of 5 passes while 3 does not.
- **Explain**, with a stub engine and with real positions:
  - first move within tolerance passes, beyond it fails;
  - a mate goal is reached;
  - a material goal is reached with the slack, and not reached beyond the budget;
  - stored-line replies are used on the line and engine replies off it;
  - the line is not in the view before the end.
- **Spot:**
  - first, also_ok and any mate pass;
  - in time against late, using a fake clock;
  - timeout;
  - stopping throws the set away and marks its puzzles as shown;
  - 8 of 10 passes only at 30 s;
  - the clock steps 60, 45, 30.
- **Evidence:** each measure on fixed small games, including the static threat test with and without check. The baseline and since windows, "too few", and the slipping rule.
- **Store:** upgrade from schema 2 and from 0, that old sessions and drills still load, and that idea_block has the same version check as the session.
- **Block planner:** the 15-minute plan for each phase, replanning after a fail, retests first, and practice when all are passed.
- **App:** each new route answers 200 locally and 403 from a non-local address; a stale version gets 409; the map lists seven ideas; a non-reviewed idea cannot be started.
- **Browser** (e2e): one block from the start:
  - read a lesson and try one move;
  - answer a Know test;
  - play one Explain item to its proof;
  - make one Spot move before the clock ends;
  - see the map change from not started to learning.

## Constants

| Name | Value |
|---|---|
| KNOW_ITEMS, KNOW_PASS | 5, 4 |
| EXPLAIN_ITEMS, EXPLAIN_PASS | 5, 4 |
| EXPLAIN_MAX_MOVES | 5 |
| EXCHANGE_PLIES | 8 |
| SPOT_ITEMS, SPOT_PASS | 10, 8 |
| SPOT_CLOCK | 30 s |
| SPOT_PRACTICE_CLOCKS | 60, 45 |
| GRACE | 1 s |
| RETEST_DAYS | 7, 21, 56 |
| REST_AFTER_FAILS | 3 |
| REST_DAYS | 7 |
| MAX_TEST_TRIES_PER_DAY | 2 |
| MIN_KNOW_BANK, MIN_EXPLAIN_BANK | 20, 20 |
| MIN_MULTI_EXPLAIN | 16 |
| EXPLAIN_ONE_MOVERS | 1 per test |
| REUSE_AFTER_DAYS | 21 (Know and Explain) |
| PUZZLE_REUSE_DAYS | 60 |
| TRY_MAX_PLIES | 12 |
| IDEA_MINUTES | 15 |
| SLIP_MIN | 10 chances or 10 games |

PASS_TOLERANCE, MISTAKE, BIG_MISTAKE, MIN_GAIN, CONFIRM_DEPTH, RECHECK_DEPTH and RECHECK_BAND come from src/scoring.py and src/trainer/judge.py, unchanged.

## Left to the builder

- **Wording.** Exact text on buttons, prompts and results screens, within the rules above.
- **Content.** Writing the content: 7 ideas, each with three lesson ways, 20 or more Know items and 20 or more Explain items. Start from the brief's drafts and candidates, then run the engine tests and the ChatGPT review.
- **Lesson style.** How many positions a lesson has (two or three) and how many steps.
- **Clock and grace.** Whether the 30-second pass clock should differ per idea (mates in two may need more). Change it only with a recorded reason.
- **Look.** Page styling, the map's layout and the countdown's look.
- **Where Claim and Check live.** Whether they move to a shared module.
- **Vault.** Updating the project vault after each phase, as the global instructions ask.

## Decision: how much of the line Explain makes the owner play

Measured earlier at depth 20 along the stored lines: with the first design (the settled engine line after the first owner move gains the goal), the proof was complete after the first owner move for 91 of 93 material items and 22 of 33 mate items were mate in one, so about 113 of 126 Explain items were one-move tests, close to Spot without a clock.

The owner decided that he learns by proving why on the board. So (all done): the proof is only what is on the board (see "Proof reached"); stored lines end where that proof does; a test has at most one one-move item (an item whose first owner move already proves it on the board counts as one, even when its stored line is longer: an engine test scans every item for such a shortcut); each idea has at least 20 items, at least 16 of them with two or more owner moves, taken from the owner's games and from Lichess puzzles that are in no Spot file (every owner move within tolerance and every defender reply best at Stockfish 16 depth 20, with the line of 2 to 4 owner moves). Not done: the own-game items of mating_patterns, king_safety and converting are mostly mates in one or captures that stand (only 1, 0 and 8 of them need two moves), so those tests rarely hold two own-game items.
