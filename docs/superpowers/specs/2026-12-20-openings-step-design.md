# Openings step: keep your setup or react

Status: design for the builder, 2026-12-20. The owner approved the plan in conversation on 2026-12-20 (owner statement). Nothing is built yet. It follows "Next step: openings" in docs/superpowers/specs/2026-12-19-personal-trainer-design.md and keeps that design's rules, thresholds and wording unless this one says otherwise.

## Intent

The owner plays the Catalan setup as White (d4, c4, Nf3, g3, Bg2, O-O) and the Pirc as Black (...d6, ...Nf6, ...g6, ...Bg7, ...O-O). In the owner's words, the trouble starts when the opponent does something unusual against the setup. The owner then does not know whether to keep setting up or to set up differently. They already run a checks, captures and threats checklist. Strong and weak opponents both beat them.

The step trains that single decision on the owner's own games. It takes the moment the opponent left the expected path and asks two questions: "Keep your setup or react?" and then "Which move?". It then shows a short reply card for that opponent reply, with the owner's own record against it. The same cards also form a printable sheet to read before playing.

## Evidence

The measured numbers come from the recon at /tmp/claude-1000/s/897928992337/scratchpad/openings/recon.md (244 saved games, Stockfish 16 at depth 12). Its two reports group the games a little differently; both are measured.

- **Measured.** The setup itself is not the main cost. The Catalan scored 0.55 in 58 games and the Pirc 0.57 in 80 games. Black games outside the Pirc scored 0.37 in 43 games.
- **Measured.** Some opponent replies score badly:
  - White against ...e5 in the first three moves: 28 games, 9 won, 19 lost.
  - White against 1...Nc6: 8 standard games, 2 won, 1 drawn, 5 lost (0.31).
  - Black against the Austrian f4: 6 games, 2 won, 4 lost.
- **Measured** (engine checks for the card drafts, Stockfish 16 at depth 20, in /tmp/claude-1000/s/897928992337/scratchpad/openings/verify_out_main.txt).
  - In 18 of the owner's own positions checked for the cards, the move played lost at least 25 win-chance points.
  - In 17 of those 18, the best move was not a setup move. It was a capture, a block or a defence.
  - 6 of the 18 moves played were setup moves played while something was attacked. Four of them were ...Bg7 (into a threat on f7, or instead of taking a free knight or queen).
- **Measured, prototype.** /tmp/claude-1000/s/897928992337/scratchpad/openings/proto_rules.py applies the detection rules below at depth 16 without the depth-20 recheck. Over all saved games it finds 87 different positions:

  | Answer | Positions |
  |---|---|
  | react | 35 |
  | keep | 20 |
  | move only (in check, or the setup is complete) | 24 |
  | unclear, dropped | 7 |
  | already lost, dropped | 1 |

  Every card has at least six positions. The 86 usable ones are about six weeks of new items at two a day, before the review ladder brings them back.

## Goals

1. Practice positions from the owner's own games at the moment the opponent left the expected path, judged as strictly as the existing drills.
2. A provable right answer to "keep or react", defined by the engine and never by opinion.
3. About eight short reply cards, each with the owner's record against that reply, computed from the games and not typed in. The cards are:
   - White against ...Nc6, against ...e5, against a bishop on g4 and against ...e6;
   - Black against an early queen (Qf3 or Qh5), the Austrian f4, Bb5+ and 1.d4;
   - a Pirc checklist.
4. A printable before-game sheet at /sheet.
5. At most two opening items in a daily session, using the existing review ladder.

## Non-goals

- An opening course, a repertoire tree or move-order theory beyond the eight cards.
- New openings for the owner. Changing the White setup to something other than the Catalan is the owner's call, not the trainer's.
- Opening books, databases or an online opening explorer at run time. Cards are fixed data checked before they ship.
- Cards written by AI at run time.
- Help during a live game. The sheet is for reading before a game, and the page says so. Using notes during a Chess.com game breaks its fair-play rules.

## Words used here

- **Owner setup moves.** White: d2d4, c2c4, g1f3, g2g3, f1g2, e1g1. Black: d7d6, g8f6, g7g6, f8g7, e8g8. They are kept in UCI form in the openings module. A setup move is "available" in a position when it is legal there.
- **Card trigger.** An opponent move pattern from the list below. The first opponent move that matches it is the trigger move.
- **Deviation moment.** The position right after the trigger move, with the owner to move.
- **Mistake moment.** The first later owner turn in the window where the owner's move lost a lot (rule 4 below).

## How opening drills are found

Everything here is a fixed rule on the move list and the analysis cache. Only the final keep-or-react answer uses the engine.

1. **Games used.** Standard chess only, as elsewhere in the trainer. That means the Chess.com rules field is "chess" and there is no SetUp or FEN header. The owner's colour must be known and the game text must read cleanly. A game that cannot be read is skipped and listed, as elsewhere. The recon copy holds one odds-chess game (99364434043, which starts without White's f-, g- and h-pawns). The first record count for card W_Nc6 included it by mistake; the rule above leaves it out.
2. **Triggers**, one per card. A game can match several cards.

   | Card | Owner | Trigger |
   |---|---|---|
   | W_Nc6 | White | first move 1.d4, Black's first move ...Nc6 |
   | W_e5 | White | 1.d4, then the first ...e5 among Black's first three moves |
   | W_Bg4 | White | 1.d4, then the first ...Bg4 among Black's first ten moves, made while a White knight stands on f3 |
   | W_e6 | White | 1.d4, Black's first move ...e6 |
   | B_queen | Black | White's first move 1.e4, then the first White queen move to f3 or h5 among White's first six moves |
   | B_f4 | Black | 1.e4, then f2-f4 among White's first five moves |
   | B_Bb5 | Black | a White bishop move to b5 that gives check, among White's first eight moves |
   | B_d4 | Black | White's first move 1.d4 |

3. **Deviation moment.** It is used only if every earlier owner move in the game was a setup move, or was played when no setup move was available (for example a forced block of a check). This keeps the question honest: the owner really was still in the setup.
4. **Mistake moment.** This is the first owner move from the deviation moment through the next six owner moves, and no later than move 15, whose cached win_loss is at least MISTAKE (0.10). It is used even when the owner had left the setup before it. The deviation moment itself is not used twice.
5. **Two cards, one position.** If two cards reach the same position, it belongs to the card whose trigger came last, because that card is about the newest thing on the board. Positions are compared without their move counters (session._pos). A position found in several games is stored once, from the newest game.
6. **At most two positions per card per game:** the deviation moment and the mistake moment.

## The keep-or-react answer

The answer is fixed when the drill is made and stored with it. It is never worked out in the browser.

- Search the position at CONFIRM_DEPTH (16) for the owner's side. W is the best win chance. Skip the position if W is below ALREADY_LOST (0.15).
- If no setup move is available, there is no plan question. This happens when the owner is in check, or when the setup is complete. The item asks only "Which move?". Such items are "move only".
- Otherwise search each available setup move at the same depth. S is the best win chance among them, and the loss is L = W - S.
  - **Keep** is right when L is at most PASS_TOLERANCE (0.05). A setup move keeps nearly all the winning chance. That is the same test that passes a move in a find drill.
  - **React** is right when L is at least MISTAKE (0.10). Every setup move gives away at least ten points.
  - Between the two the position is **unclear** and is not used. A drill must have one provable answer.
- **Borderline positions.** If L is within 0.02 of either line, both searches are run again at RECHECK_DEPTH (20). The deeper result decides, and a position still unclear is dropped. The 0.02 band is a builder's choice; record it as a constant.
- **What is stored:** the answer (keep, react or none), the best setup move and its loss, the engine's best move and line, the card key and which moment it was. They go in a new optional Drill field, opening: dict | None = None. Rows saved before this field existed still load, because the field has a default.
- **What the answer does not mean.** "Keep" does not forbid other good moves, and "react" does not mean the setup was wrong for the whole game. The question is only whether a setup move is still good enough in this position. The card's rule of thumb can disagree with a single position; the position's engine answer always wins.

## How the move is judged

The move is judged by judge.judge_move, exactly as a find drill. The tolerance is PASS_TOLERANCE, with the same deeper recheck of close calls and the same rule that a move keeping a forced mate is never punished. The new kind is "opening" and its skill is "opening". If the engine's best move mates in three or less, mate_in is set and the existing mate rules apply.

- **Pass:** the plan answer was right (or no plan question was asked), and the move passed without a hint or a shown answer. Anything else is a miss, so the drill comes back the next day.
- **Hints and answers.** The first wrong move gets a hint and the second shows the answer, as in find drills. The hint comes from the checklist, not from the card, so it does not give the card away: "What did your opponent's last move attack? Can anything be taken for free?"
- **No feedback in between.** After the plan answer the page says only "Now play your move." Feedback on both answers comes together after the move, so the first answer does not give away the second.
- **Result sentences.** They use fixed templates and only facts that were checked:
  - Keep was right: "Your setup move Bg2 was fine here: it keeps nearly all of your winning chance."
  - React was right: "This needed a reaction. The best setup move, Bg7, gives away 36 points of winning chance; the best move was Nxc3." The number is win chance times 100.
  - After that, explain.explain_best adds its proven sentence (a mate, a piece won, a piece saved) when there is one.
- **Recording.** The plan answer goes into the attempt's JSON column as {"plan": "keep", "plan_right": true}. Store.safety_stats only counts rows with "answer_correct", so the safety numbers do not change. There is no new table.

## Runner and page

- A new phase, "plan", comes before "move" for items with a plan question. In it the board is shown and the legal-move map is empty, so no piece can move. There are two actions, plan_keep and plan_react. The runner already uses "keep" for the safety recheck, so these must not reuse that name.
- After the answer, the phase becomes "move" with the prompt "Which move?". The prompt for the plan phase is "Your opponent left the usual path. Keep your setup or react?" Both prompts are the same on every opening item, so they give nothing away.
- The safety question is never asked on an opening item: the plan question takes its place.
- **The card.** It is shown only once the item has ended. It travels in the view's card field, which basic mates already use for method cards, so the page needs no new panel. The browser never sees the answer, the stored best move or the card before the result; a test checks this.
- The source line reads as in other drills: "From your game on Dec 4".

## Card content

The cards are data in src/trainer/openings_cards.py. That is Python rather than JSON, so tests can import them and each trigger can sit next to its card. The trigger functions and the drill maker live in src/trainer/openings.py.

Each card has these fields:

| Field | Content |
|---|---|
| key, side, title | for example "W_e5", "white", "Black plays ...e5 early" |
| applies | one sentence describing the trigger, in words |
| rule | the keep-or-react rule of thumb, one sentence |
| plan | one to three moves with a short reason each |
| idea | the one idea, one sentence |
| trap | the trap to avoid, one or two sentences |

- **Claims and evidence.** Every rule, plan, idea and trap line is a Claim: text plus an evidence label. The labels are:
  - engine: with the FEN, the move, the depth and the measured numbers;
  - measured: computed from the owner's games;
  - source: a named opening reference, added after the review;
  - owner: an owner statement;
  - coach: a reading that is not proven.
  The page shows a coach line as advice, never as fact. The sheet prints each line's label in small type.
- **Engine claims are rechecked.** Each one carries its FEN and the moves it compares. An engine test checks it again (see Tests).
- **The record.** It is computed live by openings.record(card, games, username) from the same trigger function. It counts games, wins, draws and losses, and the score, and is worked out once at server start from the games already in memory. Below five games the page adds "few games, so this is a rough guide." The record is not stored, so it never goes stale.
- **Pirc checklist.** It is a separate entry with three questions:
  - Is f7 safe?
  - Is there a free capture?
  - Castle by move 8.
  Each has its engine-checked examples and the measured castling numbers.
- **Draft text.** The draft wording and every engine check are in /tmp/claude-1000/s/897928992337/scratchpad/openings/cards-draft.md. The builder copies the wording from there only after the ChatGPT review and the opening-book check, below.

## Session integration

- **Places.** Up to two opening items per session (OPENING_ITEMS = 2). They are a new stage, "opening", placed after the warm-ups and before the main drills, with the title "Opening". SESSION_SIZE grows by two, to 12; the session takes a couple of minutes longer.
- **Choosing.** Due opening drills come first, then new ones, newest games first, through session._fill with one place kept for a new drill. When both kinds are on offer, the two items are one keep and one react, so the answer cannot be guessed from habit. Move-only items fill a place when that mix is not possible.
- **Duplicates.** The existing usable() and take() checks keep a board from appearing twice in a session.
- **Review ladder.** The existing ladder is reused without change: a miss returns the next day, and passes return after 3, 7, 21 and 60 days, then the drill retires. The ladder in the code is Store.PASS_STEPS (3, 7, 21, 60) with MISS_STEP 1.
- **Titles and habits.** session._TITLES gets an "opening" entry ("Openings: keep or react"), because the end-of-session summary looks up _TITLES and app.HABITS by skill. Without the entry it would fail. HABITS["opening"]: "When your opponent leaves the usual path, check what their move attacks before your next setup move." Opening items do not create home-screen lessons in this version; the home screen keeps its three lessons and gains a link to the sheet.
- **Old games.** make_drills only sees games not yet seen, so on its own it would never find opening drills in old games. The opening scan therefore keeps its own record:
  - Constant OPENING_RULES = 1, in openings.py.
  - Meta key opening_scan_<OPENING_RULES>: the URLs of games scanned under these rules.
  - At start, run_trainer scans every game not in that list and saves progress as it goes, so a stop keeps the work. The first time that is all the games: about 90 positions, each searched for the best move and every available setup move at depth 16. After that only new games are scanned.
- **DRILL_RULES.** No bump is needed to ship, because no existing drill changes. Bumping it would also recheck every quiet and piece-winning drill for nothing. Later rule changes bump OPENING_RULES instead: needs_recheck() returns True for kind "opening", and still_valid() works out the keep-or-react answer again and drops a drill whose answer changed or became unclear.

## The before-game sheet

- **Page.** GET /sheet returns one server-rendered HTML page, with no JavaScript, covered by the same only_local check as the rest of the app.
- **Layout.**
  - The Pirc checklist at the top.
  - The four White cards, then the four Black cards.
  - Each card shows its applies line, rule, plan moves, idea, trap and "Your record: 28 games, won 9, lost 19".
  - A footer with the date the engine checks were run, and the line "For reading before a game, not during it."
- **Printing.** Print CSS gives black text on white, no board images, at most two A4 pages, with no card split across pages. A screen version uses the app's existing style.
- **Links.** One from the home screen ("Before-game sheet") and one from each shown card.

## Checking the advice before it ships

The approved plan says ChatGPT checks the opening advice before it ships. The first design also asks for a trusted opening source.

- The builder sends the draft cards, without personal details, to ChatGPT (and to Gemini as a second reviewer if wanted). It asks for an adversarial check: wrong move claims, missing common replies, advice that is too absolute.
- Each reviewer point is checked with the engine before it changes a card.
- The coach lines are also checked against an opening reference, which then becomes the source label.
- The outcome is noted in the commit message and in the vault.

## Errors

- Stockfish missing: the existing single message.
- A card whose engine claim fails its test is not shown, and the test suite fails. The app never shows a claim that failed its check.
- No opening drills yet: the opening stage is simply empty and the session is as before. The sheet still works, with records of 0 games.

## Tests

These follow the existing layout: unit tests in tests/, engine tests that skip without Stockfish, and browser tests in tests/e2e/.

- **Triggers** (test_openings.py). Use fixed move lists, including every example game named in the card drafts.
  - Each card's trigger fires on its pattern and not on near misses: ...e5 on Black's fourth move, ...Bg4 with no knight on f3, Bb5 without check.
  - The deviation-moment prefix rule, the six-move, move-15 mistake window, the later-trigger-wins rule, and duplicates across games.
- **Keep-or-react logic,** with a stub engine that returns fixed scores:
  - keep at L = 0.05 exactly, react at L = 0.10, unclear between them and dropped;
  - move only when no setup move is legal;
  - already lost below 0.15;
  - the borderline recheck at depth 20 changing the answer.
- **Real positions** (engine test, depth 16). From the recon:
  - 94155138646 move 7 is react (Nxc3 best).
  - 94155212964 move 4 (1.d4 d6 2.Nf3 Nf6 3.g3 Bg4) is keep (Bg2 best).
  - 1.d4 Nc6 is keep.
  - 1.d4 e5 is react.
- **Card data.**
  - Every claim has a valid evidence label.
  - Every FEN parses and every move in it is legal.
  - Every card key has a trigger.
  - Every engine claim, searched at depth 16, still has its good moves within PASS_TOLERANCE of the best and its bad moves at least MISTAKE below. These are engine tests and skip without Stockfish.
- **Record.** openings.record on a small fixture of games gives the expected counts, with draws taken from the Chess.com result codes.
- **Runner.**
  - plan to move to result.
  - Plan wrong but move good is a miss; plan right and move good is a pass; a hint makes it a miss.
  - No plan phase for move-only items.
  - No moves are accepted in the plan phase.
  - The view before the result has no answer, best move or card.
- **Session.**
  - At most two opening items, and one keep plus one react when both exist.
  - Due before new, and no board twice.
  - The summary works with skill "opening".
  - Sessions still build with no opening drills.
- **Store.** Plan answers do not change safety_stats. Old drill rows without the opening field still load.
- **Scan.** The opening scan resumes from meta after a stop, runs once over old games, and runs again only for new games or a new OPENING_RULES.
- **App.**
  - /sheet returns 200 with all eight cards and the checklist, and shows records.
  - It is refused from a non-local address.
  - The print stylesheet is linked.
- **Browser** (e2e). One session reaching an opening item: answer the plan question, play the move, see the card. The /sheet page renders, and page.pdf() gives at most two pages.

## Left to the builder

- Exact wording on buttons and prompts, within the rules above.
- Page and sheet styling, and where the card sits on screen.
- The borderline recheck band (0.02 suggested).
- Whether the opening stage comes before or after the main drills. Before is suggested, while the owner is fresh.
- Whether records are worked out in TrainerState at start or on each request.
- File names, if openings.py and openings_cards.py clash with something.
- Running the ChatGPT review and the opening-book check, recording the outcome, and turning coach lines into source lines where a reference supports them.
- Adding cards later. Possible next cards: White against 1...d5 with an early e4 push, which scored 0.36 in 11 games (measured), and Black against Bc4.
