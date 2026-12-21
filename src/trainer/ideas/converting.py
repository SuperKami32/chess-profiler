"""Idea 4, converting a won game: the lesson content, fixed data checked before it ships.

Format: docs/superpowers/specs/2026-12-20-idea-mastery-design.md, "Content format".
Measured numbers: /tmp/claude-1000/s/897928992337/scratchpad/mastery/ideas-brief.md, section 4
(241 standard games, analysis cache at depth 12, refutations at depth 14 and 18).

Evidence labels (openings_cards.LABELS):
  engine    Stockfish 16, depth 20, numbers are win chance x 100 for the side to move (Check.points);
            every engine claim carries the Check it rests on
  measured  counted from the player's saved games (the brief)
  coach     a teaching sentence that is not proven; the page shows it as advice

How it was checked (2026-12-20, scripts in /tmp/claude-1000/s/897928992337/scratchpad/mastery/4/):
  - every lesson move: within PASS_TOLERANCE of the best move (good, reply) or at least MISTAKE
    below it (bad), Stockfish 16 at depth 20 (play.py, pts.py);
  - every Check: good moves within PASS_TOLERANCE, bad moves at least MISTAKE below the best, depth 20;
    a stalemating move counts as 50, a mating move as 100 (pts.py);
  - every Explain item (xcheck.py): the bad move loses at least BIG_MISTAKE at depth 16 and 20; the
    stored line is the depth-20 principal variation cut at its first quiet position (drills.settle) or
    at mate; each punisher move is within PASS_TOLERANCE at depth 16; replaying the stored line and
    settling the depth-16 line after each punisher move reaches the goal within max_moves.
Lesson way C (contrast pairs) was written after the ChatGPT review of ways A and B; see reviews.py.
"""

from src.trainer.ideas import (
    ExplainItem, Goal, Idea, KnowItem, Lesson, LessonPosition, Option, Step,
)
from src.trainer.openings_cards import Check, Claim
from src.trainer.ideas.reviews import REVIEWS

KEY = "converting"

# --- Lesson positions (FENs used once each) ---

A1 = "4r1k1/pR3ppp/8/8/8/2N5/P4PPP/6K1 w - - 0 30"  # constructed
A2 = "6k1/ppp2pp1/3q3p/4Q3/8/8/PP3PPP/4R1K1 w - - 0 30"  # constructed
A3 = "8/7k/5Q2/8/2K5/8/8/8 w - - 0 1"  # constructed
C1 = "7k/8/7K/8/3R4/8/8/8 w - - 0 1"  # constructed: king and rook against a bare king in the corner
C2 = "7k/p7/7K/8/3R4/8/8/8 w - - 0 1"  # constructed: the same, with a black pawn that can still move
C3 = "7k/8/p6K/P7/3R4/8/8/8 w - - 0 1"  # constructed: the black pawn is there but blocked by a white pawn
B1 = "2k5/ppp4R/3b4/3B4/4K3/1QPR3P/PP2r3/5r2 w - - 3 27"  # own game, Jan 19, 2023, move 27
B2 = "8/B4pbk/6pp/1p2p3/2p5/2P4P/1q2NPP1/5K2 b - - 0 27"  # own game, Jul 20, 2026, move 27
B3 = "8/7k/8/8/6qp/8/8/7K b - - 1 65"  # own game, Jul 20, 2026, move 65

GAME_B1 = "https://www.chess.com/game/live/67894574707"
GAME_B23 = "https://www.chess.com/game/live/171850457134"

RULE = Claim(
    "When you are a piece or more ahead, the win only slips away if you give material back, "
    "allow a mate or give stalemate. So every move: check their checks, captures and threats first, "
    "trade pieces (queens first), push your passed pawn, finish with a mate you know, and before any "
    "move that is not check make sure they still have a legal move.",
    "coach",
)

WHY = (
    Claim(
        "In your games, 119 reached +5 and held it for two moves; 36 of them were not won. In 22 of "
        "those 36, the first big mistake after +5 left a piece to be taken.",
        "measured",
    ),
    Claim(
        "Four of your games were drawn by a stalemate you gave, each time 9 to 11 points ahead.",
        "measured",
    ),
    Claim(
        "An even trade takes one of their pieces and one of yours, but your extra piece stays. Four "
        "pieces against three is a small edge; one piece against none wins on its own. So each trade "
        "makes the lead count for more, and leaves them less to attack or defend with.",
        "coach",
    ),
    Claim(
        "Stalemate is a draw however far ahead you are: the side to move has no legal move and is not "
        "in check. Here Qg7 is checkmate (100) and Qg6 is stalemate (50).",
        "engine",
        checks=(
            Check(
                fen="7k/8/5K2/8/8/8/8/6Q1 w - - 0 1",
                good=("Qg7#",),
                bad=("Qg6",),
                points=(("Qg7#", 100), ("Qg6", 50)),
                where="constructed",
            ),
        ),
    ),
    Claim(
        "A check can never be a stalemate: a king in check either has a move or is checkmated. So "
        "the stalemate count is only needed before quiet moves.",
        "coach",
    ),
)

APPLIES = (
    "You are about a piece (3 points) or more ahead and your own king is not under attack; always "
    "once they have only a king and pawns; and whenever you have a mate you can force."
)

NOT_APPLIES = (
    "Level or behind: then trading down helps them, not you. A pawn up with every piece still on: "
    "trades are a choice there, not a rule. And a lead that is only on paper, when they have a "
    "mating attack or a pawn about to queen: stop that first (react to threats, idea 6)."
)

HABIT = "When ahead: check their checks, captures and threats, trade, and count their moves before a quiet move."

# --- Lessons ---

LESSON_A = Lesson(
    way="A",
    title="Converting a won game: the rule first",
    angle="The rule, then three positions where one part of it decides the game.",
    intro=(
        Claim(
            "Once you are clearly ahead you do not need a brilliant move. You need moves that keep "
            "the lead: nothing of yours left loose, no mate allowed, no stalemate.",
            "coach",
        ),
        Claim(
            "In your games, 36 of 119 games with a +5 lead were not won, and in 22 of them the first "
            "big mistake after +5 left a piece to be taken.",
            "measured",
        ),
        Claim(
            "So the order is: safety first, then trade, then push the passed pawn, then finish with a "
            "mate you know, counting their moves before every quiet move.",
            "coach",
        ),
    ),
    positions=(
        LessonPosition(
            fen=A1,
            question="White to move. You are a knight up. What does Black threaten?",
            steps=(
                Step(
                    "h2h3",
                    Claim(
                        "Safety first. Black threatens ...Re1, which is checkmate: your king is shut "
                        "in by its own pawns. h3 gives it a square on h2 and keeps 85. Grabbing a "
                        "pawn with Rxa7 loses to ...Re1 mate (0), and so does Nd5.",
                        "engine",
                        checks=(
                            Check(
                                fen=A1,
                                good=("h3", "g3", "Kf1"),
                                bad=("Rxa7", "Nd5"),
                                # d20: best Kf1 86
                                points=(("h3", 85), ("g3", 86), ("Kf1", 86), ("Rxa7", 0), ("Nd5", 0)),
                                where="constructed",
                            ),
                        ),
                    ),
                    "good",
                    ("e1", "h2"),
                ),
                Step(
                    "a7a6",
                    Claim("With the mate gone, Black has no threat left and makes a pawn move.", "coach"),
                    "reply",
                ),
                Step(
                    "g1f1",
                    Claim(
                        "Kf1 brings the king towards the middle, where it guards e1 and e2 and can "
                        "later help the a-pawn. It keeps 85 (the best move, Kh2, is 86).",
                        "engine",
                        checks=(
                            Check(
                                fen="4r1k1/1R3ppp/p7/8/8/2N4P/P4PP1/6K1 w - - 0 31",
                                good=("Kf1",),
                                points=(("Kf1", 85),),
                                where="constructed",
                            ),
                        ),
                    ),
                    "good",
                ),
                Step(
                    "e8c8",
                    Claim("Black's rook goes to the open c-file to look for something to attack.", "coach"),
                    "reply",
                ),
                Step(
                    "c3e2",
                    Claim(
                        "Ne2 puts the knight next to your king, out of the rook's way. It keeps 86, as "
                        "much as the best move (Nd5). Now push the a-pawn with the king and knight close by.",
                        "engine",
                        checks=(
                            Check(
                                fen="2r3k1/1R3ppp/p7/8/8/2N4P/P4PP1/5K2 w - - 2 32",
                                good=("Ne2", "Nd5"),
                                points=(("Ne2", 86), ("Nd5", 86)),
                                where="constructed",
                            ),
                        ),
                    ),
                    "good",
                ),
            ),
            try_from=(0, 4),
            source="constructed",
            goal=None,
        ),
        LessonPosition(
            fen=A2,
            question="White to move. You are a rook up and the queens attack each other. What does the rule say?",
            steps=(
                Step(
                    "e5d6",
                    Claim(
                        "Trade queens. Qxd6 keeps 89, as much as the best move (Qe8+, 90). After the "
                        "trade Black has only a king and pawns, so nothing of theirs can attack your king.",
                        "engine",
                        checks=(
                            Check(
                                fen=A2,
                                good=("Qxd6", "Qe8+"),
                                points=(("Qxd6", 89), ("Qe8+", 90)),
                                where="constructed",
                            ),
                        ),
                    ),
                    "good",
                    ("d6",),
                ),
                Step("c7d6", Claim("Black has to take back.", "coach"), "reply"),
                Step(
                    "e1e7",
                    Claim(
                        "Re7: the rook goes to the seventh rank, where it attacks Black's pawns from the "
                        "side. It is the best move (90).",
                        "engine",
                        checks=(
                            Check(
                                fen="6k1/pp3pp1/3p3p/8/8/8/PP3PPP/4R1K1 w - - 0 31",
                                good=("Re7",),
                                points=(("Re7", 90),),
                                where="constructed",
                            ),
                        ),
                    ),
                    "good",
                ),
                Step("g8f8", Claim("The black king comes over to chase the rook.", "coach"), "reply"),
                Step(
                    "e7b7",
                    Claim(
                        "Rxb7 takes a pawn and is the best move (90). Taking is safe here because Black has "
                        "no piece left that could hit back.",
                        "engine",
                        checks=(
                            Check(
                                fen="5k2/pp2Rpp1/3p3p/8/8/8/PP3PPP/6K1 w - - 2 32",
                                good=("Rxb7",),
                                points=(("Rxb7", 90),),
                                where="constructed",
                            ),
                        ),
                    ),
                    "good",
                ),
                Step("d6d5", Claim("Black runs with the d-pawn, the only counterplay left.", "coach"), "reply"),
                Step(
                    "b7a7",
                    Claim(
                        "Rxa7 is the best move (91). White now has two passed pawns on the a- and b-files "
                        "and the black king is far from them: push them with the rook behind.",
                        "engine",
                        checks=(
                            Check(
                                fen="5k2/pR3pp1/7p/3p4/8/8/PP3PPP/6K1 w - - 0 33",
                                good=("Rxa7",),
                                points=(("Rxa7", 91),),
                                where="constructed",
                            ),
                        ),
                    ),
                    "good",
                ),
            ),
            try_from=(0,),
            source="constructed",
            goal=None,
        ),
        LessonPosition(
            fen=A3,
            question="White to move: king and queen against a bare king. How do you finish without a stalemate?",
            steps=(
                Step(
                    "c4d5",
                    Claim(
                        "The queen already keeps the black king on the last two ranks. Now the king walks "
                        "up: Kd5 keeps a mate in 5 (100).",
                        "engine",
                        checks=(
                            Check(fen=A3, good=("Kd5", "Qg5"), points=(("Kd5", 100), ("Qg5", 100)), where="constructed"),
                        ),
                    ),
                    "good",
                ),
                Step("h7g8", Claim("Black's only move.", "coach"), "reply"),
                Step("d5e6", Claim("The king keeps walking towards the black king.", "coach"), "good"),
                Step("g8h7", Claim("Black's only move.", "coach"), "reply"),
                Step(
                    "f6g5",
                    Claim(
                        "Careful here. Kf7 looks natural, but it is stalemate: the king on h7 would have no "
                        "square and is not in check, so the game is drawn (50). Qg5 leaves the king h8 and "
                        "keeps the mate (100).",
                        "engine",
                        checks=(
                            Check(
                                fen="8/7k/4KQ2/8/8/8/8/8 w - - 4 3",
                                good=("Qg5",),
                                bad=("Kf7",),
                                points=(("Qg5", 100), ("Kf7", 50)),
                                where="constructed",
                            ),
                        ),
                    ),
                    "good",
                    ("f7", "h7"),
                ),
                Step("h7h8", Claim("Black's only move.", "coach"), "reply"),
                Step(
                    "e6f7",
                    Claim(
                        "Now Kf7 is fine, because the king on h8 still has h7: mate in 2 (100). The same "
                        "move was stalemate one move ago, so count their moves every time.",
                        "engine",
                        checks=(
                            Check(
                                fen="7k/8/4K3/6Q1/8/8/8/8 w - - 6 4",
                                good=("Kf7", "Kf6"),
                                points=(("Kf7", 100), ("Kf6", 100)),
                                where="constructed",
                            ),
                        ),
                    ),
                    "good",
                    ("h7",),
                ),
                Step("h8h7", Claim("Black's only move.", "coach"), "reply"),
                Step(
                    "g5g7",
                    Claim(
                        "Qg7 is checkmate: the queen is guarded by your king on f7.",
                        "engine",
                        checks=(
                            Check(fen="8/5K1k/8/6Q1/8/8/8/8 w - - 8 5", good=("Qg7#",), points=(("Qg7#", 100),), where="constructed"),
                        ),
                    ),
                    "good",
                ),
            ),
            try_from=(4,),
            source="constructed",
            goal=Goal(kind="mate", moves=5),
        ),
    ),
)

LESSON_B = Lesson(
    way="B",
    title="Converting a won game: your own games",
    angle="Three moments from your games where a won position slipped, and the part of the rule that keeps it.",
    intro=(
        Claim(
            "In 22 of the 36 games you did not win from +5, the first big mistake after +5 left a piece "
            "to be taken. Four games were drawn by a stalemate you gave, each time 9 to 11 points ahead.",
            "measured",
        ),
        Claim(
            "Each position shows what you played, what it allowed, and what the rule says. Use "
            "\"Try your own move\" to test the move the rule points to.",
            "coach",
        ),
    ),
    positions=(
        LessonPosition(
            fen=B1,
            question="Your game of Jan 19, 2023. White to move, 10 points up. You played Kd4. What does Black get?",
            steps=(
                Step(
                    "e4d4",
                    Claim(
                        "You played Kd4. It walks into the rooks' checks: Black now has a mate in 3 (0 for "
                        "you). Re3, blocking the e-file, kept the win (100).",
                        "engine",
                        checks=(
                            Check(fen=B1, good=("Re3",), bad=("Kd4",), points=(("Re3", 100), ("Kd4", 0)), where="game 67894574707"),
                        ),
                    ),
                    "bad",
                    ("d4",),
                ),
                Step("f1f4", Claim("Check.", "coach"), "reply"),
                Step("d5e4", Claim("The bishop has to block.", "coach"), "reply"),
                Step("e2e4", Claim("The rook takes it, with check again.", "coach"), "reply"),
                Step("d4d5", Claim("The king's only square.", "coach"), "reply"),
                Step(
                    "e4e5",
                    Claim(
                        "Checkmate. Safety first: before a king move, list every check the opponent gets "
                        "after it. Ten points up, the only way to lose was to walk into this.",
                        "coach",
                    ),
                    "reply",
                ),
            ),
            try_from=(0,),
            source="own:" + GAME_B1,
            goal=Goal(kind="mate", moves=3),
        ),
        LessonPosition(
            fen=B2,
            question="Your game of Jul 20, 2026. Black to move, 8 points up. You played Qxc3. What was wrong with it?",
            steps=(
                Step(
                    "b2c3",
                    Claim(
                        "You took the pawn on c3 with the queen, but the knight on e2 guards c3. Qb1+, Qa1+ "
                        "or b4 kept the win (100); Qxc3 gave it back (50).",
                        "engine",
                        checks=(
                            Check(
                                fen=B2,
                                good=("Qb1+", "Qa1+", "b4"),
                                bad=("Qxc3",),
                                points=(("Qb1+", 100), ("Qa1+", 100), ("b4", 100), ("Qxc3", 50)),
                                where="game 171850457134",
                            ),
                        ),
                    ),
                    "bad",
                    ("c3", "e2"),
                ),
                Step(
                    "e2c3",
                    Claim(
                        "Nxc3 wins the queen for a pawn. Before you take something when ahead, ask: is it "
                        "guarded, and what can take back? A pawn is never worth the lead.",
                        "coach",
                    ),
                    "reply",
                ),
            ),
            try_from=(0,),
            source="own:" + GAME_B23,
            goal=None,
        ),
        LessonPosition(
            fen=B3,
            question="Same game, move 65. Black to move: queen and pawn against a bare king. You played Qg3. What happened?",
            steps=(
                Step(
                    "h4h3",
                    Claim(
                        "In the game Qg3 was stalemate: the white king on h1 had no legal move and was not "
                        "in check, so the game was drawn (50). h3 keeps a mate in 2 (100): it leaves the "
                        "king one square, h2.",
                        "engine",
                        checks=(
                            Check(fen=B3, good=("h3",), bad=("Qg3",), points=(("h3", 100), ("Qg3", 50)), where="game 171850457134"),
                        ),
                    ),
                    "good",
                    ("g3", "h2"),
                ),
                Step("h1h2", Claim("White's only move.", "coach"), "reply"),
                Step(
                    "g4g2",
                    Claim(
                        "Qg2 is checkmate: the pawn on h3 guards the queen.",
                        "engine",
                        checks=(
                            Check(fen="8/7k/8/8/6q1/7p/7K/8 b - - 1 66", good=("Qg2#",), points=(("Qg2#", 100),), where="game 171850457134"),
                        ),
                    ),
                    "good",
                ),
            ),
            try_from=(0,),
            source="own:" + GAME_B23,
            goal=Goal(kind="mate", moves=2),
        ),
    ),
)

# --- Know bank: 8 rule, 6 why, 6 applies ---

KNOW = (
    KnowItem(
        id="cv-k01",
        type="rule",
        question="You are a knight up in the middlegame and nothing of yours is attacked. Which plan is the converting rule?",
        fen=None,
        options=(
            Option("Keep checking their checks, captures and threats, trade pieces when you can, then push a passed pawn.", True, "This is the rule: keep the lead safe, make it count for more by trading, then turn it into a new queen."),
            Option("Throw all your pieces at their king, because you have more of them.", False, "An all-out attack leaves pieces loose and gives them chances to win material back; the extra piece wins on its own if it stays safe."),
            Option("Avoid trades, so you keep more pieces for the attack.", False, "Avoiding trades keeps their defenders on the board; each even trade makes your extra piece a bigger share of what is left."),
            Option("Win every pawn you can, since each pawn makes the lead bigger.", False, "A pawn grab can leave a piece loose or let them in, and one lost piece is worth three pawns."),
        ),
        checks=(),
        way="A",
    ),
    KnowItem(
        id="cv-k02",
        type="rule",
        question="When you are ahead, what does the rule say about trades?",
        fen=None,
        options=(
            Option("Trade pieces, the queens first, and keep your pawns.", True, "Trading pieces takes away their attackers and defenders; your pawns are what you will promote."),
            Option("Trade pawns, so the board opens up for your pieces.", False, "Pawns are how you win in the end; trading them leaves fewer pawns to promote while their pieces all stay."),
            Option("Trade nothing until a trade wins material.", False, "An even trade is already good for the side that is ahead: the difference stays the same and they have less to fight with."),
            Option("Trade queens only when you are behind.", False, "That is backwards: behind, you keep queens on for chances; ahead, their queen is their best piece for checks and tricks."),
        ),
        checks=(),
        way="A",
    ),
    KnowItem(
        id="cv-k03",
        type="rule",
        question="Before which moves must you count their legal moves, to avoid stalemate?",
        fen=None,
        options=(
            Option("Before every move that is not check, whenever they have only a few legal moves left.", True, "Stalemate needs no legal move and no check, so a quiet move is the only kind that can give it."),
            Option("Only when they have a bare king.", False, "Blocked pawns cannot move either: a king with only blocked pawns left can be stalemated."),
            Option("Only before queen moves.", False, "Any quiet move can take the last free square: a king move or a pawn push can give stalemate too."),
            Option("Never: a stalemate counts as a win for the side with more material.", False, "Stalemate is a draw, whatever the material."),
        ),
        checks=(),
        way="A",
    ),
    KnowItem(
        id="cv-k04",
        type="rule",
        question="When does the converting rule apply?",
        fen=None,
        options=(
            Option("From about a piece (3 points) ahead with your own king safe, and always when they have only a king and pawns.", True, "That is when the lead is usually big enough that playing safe wins, as long as you keep pawns or enough pieces to mate (a lone bishop or knight cannot)."),
            Option("Only once you are a queen ahead.", False, "A piece is already enough to win; waiting for more means playing risky chess to get it."),
            Option("Only in the endgame, after the queens are off.", False, "Trading the queens is part of the rule, so it starts before the endgame."),
            Option("Whenever you have more time on the clock than them.", False, "The rule is about material and safety; the clock does not decide it."),
        ),
        checks=(),
        way="A",
    ),
    KnowItem(
        id="cv-k05",
        type="rule",
        question="You are ahead and see a check you can give. What does the rule say?",
        fen=None,
        options=(
            Option("Look first at what the check allows: a check that leaves a piece loose or hands one over is not safe just because it is check.", True, "A checked player can answer by taking the checking piece; the safety question comes before the check."),
            Option("Always give it: a check cannot be answered by a counter-attack.", False, "It can be answered by taking the checking piece; a check that hangs a piece throws the lead away."),
            Option("Give every check, because checks keep their king busy.", False, "Checks that achieve nothing chase the king to better squares and can leave your pieces loose."),
            Option("Never give check when ahead; play only quiet moves.", False, "A check that mates or wins material is often the fastest win; the rule is to look before checking, not to avoid it."),
        ),
        checks=(),
        way="B",
    ),
    KnowItem(
        id="cv-k06",
        type="rule",
        question="They have only a king; you have king and queen. What does the rule say?",
        fen=None,
        options=(
            Option("Push their king to the edge with the queen a knight's move away, walk your king up, and count their moves before every quiet move.", True, "That is the known method: the queen makes the box, the king helps mate, and the count stops a stalemate."),
            Option("Give check every move so their king never gets a rest.", False, "Checks alone chase the king around the board; the queen cannot mate without your king's help."),
            Option("Bring the queen right next to their king as fast as possible.", False, "Next to their king the queen can be taken unless your king guards it, and squeezing the king too tight can stalemate it."),
            Option("Make a second queen first; one queen is not enough.", False, "King and one queen always mate a bare king; one queen is enough."),
        ),
        checks=(),
        way="A",
    ),
    KnowItem(
        id="cv-k07",
        type="rule",
        question="What comes first on every move when you are winning?",
        fen=None,
        options=(
            Option("Check their checks, captures and threats, and whether any piece of yours is loose.", True, "That is safety first: it catches the mistakes that cost most of your lost wins."),
            Option("Look for the fastest checkmate first.", False, "Take a mate when it is there, but looking only at your own attack is how pieces get left loose: that was the first big mistake after +5 in 22 of the 36 games you did not win from +5."),
            Option("Move quickly: the game is won anyway.", False, "36 of your 119 games with a +5 lead were not won; a won position still needs safe moves."),
            Option("Push your passed pawn every move.", False, "A pawn push does not answer a threat; safety comes before the pawn."),
        ),
        checks=(),
        way="B",
    ),
    KnowItem(
        id="cv-k08",
        type="rule",
        question="Which pawn does the rule tell you to push when you are ahead?",
        fen=None,
        options=(
            Option("Your passed pawn, with your king or a piece close enough to support it.", True, "A passed pawn has no enemy pawn ahead of it on its own file or the files next to it, so only pieces can stop it; with support it becomes a queen."),
            Option("The pawns in front of your own king, to make room for your pieces.", False, "Those pawns shelter your king; pushing them opens lines towards it."),
            Option("Any pawn that can move, as fast as possible.", False, "A pawn that can be blocked or taken does not promote; push the passed one."),
            Option("A pawn that runs ahead alone, far from your pieces.", False, "A lone pawn far from your pieces can be stopped and taken; support it."),
        ),
        checks=(),
        way="A",
    ),
    KnowItem(
        id="cv-k09",
        type="why",
        question="Why does trading pieces help the side that is ahead?",
        fen=None,
        options=(
            Option("Each even trade takes away one of their pieces that could attack or defend, while your extra piece stays and counts for more on an emptier board.", True, "Four pieces against three is a small edge; one against none wins by itself."),
            Option("Because every trade wins material.", False, "An even trade wins nothing: the difference stays the same, only what is left changes."),
            Option("Because with fewer pieces a stalemate cannot happen.", False, "Stalemate gets more likely with fewer pieces, not less."),
            Option("Because trades use up their time on the clock.", False, "Trades do not win time; the gain is that they have fewer pieces to fight back with."),
        ),
        checks=(),
        way="A",
    ),
    KnowItem(
        id="cv-k10",
        type="why",
        question="Why is stalemate a disaster when you are far ahead?",
        fen=None,
        options=(
            Option("Stalemate ends the game at once as a draw, whatever the material.", True, "No legal move and no check is a draw by the rules, even nine points up."),
            Option("Because the side that is stalemated wins.", False, "No side wins: stalemate is a draw."),
            Option("Because you lose your queen.", False, "Nothing is taken; the game simply ends as a draw."),
            Option("Because your opponent gets to move twice.", False, "Stalemate ends the game; there is no extra move."),
        ),
        checks=(),
        way="A",
    ),
    KnowItem(
        id="cv-k11",
        type="why",
        question="Why can a check never be a stalemate?",
        fen=None,
        options=(
            Option("Stalemate means no legal move while not in check; a king in check with no legal move is checkmated instead.", True, "That is the definition, and why the stalemate count matters only before quiet moves."),
            Option("Because checks are always good moves.", False, "Checks can lose material; the reason is the definition of stalemate."),
            Option("Because after a check they get an extra move.", False, "There is no extra move; a checked king with no move is mated."),
            Option("It can: a check that leaves no legal move is a stalemate.", False, "A check that leaves no legal move is checkmate."),
        ),
        checks=(),
        way="A",
    ),
    KnowItem(
        id="cv-k12",
        type="why",
        question="Why does your king have to help the queen mate a bare king?",
        fen=None,
        options=(
            Option("A queen alone cannot do it: next to their king it can be taken, and from further away it cannot cover every escape square. Your king guards the queen or takes the last squares.", True, "That is why the method walks the king up after the queen has made the box."),
            Option("Because a queen cannot give check on the edge of the board.", False, "It can; the problem is covering every escape square at the same time."),
            Option("Because the rules do not allow mate with the queen alone.", False, "There is no such rule; it simply cannot be done with the queen alone."),
            Option("It does not have to; the queen can mate alone.", False, "A queen alone cannot cover all the squares around a king and stay safe at the same time."),
        ),
        checks=(),
        way="A",
    ),
    KnowItem(
        id="cv-k13",
        type="why",
        question="In your games, what most often threw away a +5 lead?",
        fen=None,
        options=(
            Option("A piece left to be taken: it was the first big mistake after +5 in 22 of the 36 games not won.", True, "Measured in your games: loose pieces cost more wins than anything else."),
            Option("Stalemate.", False, "Stalemate drew 5 of the 36, far fewer than the 22 lost through a loose piece."),
            Option("Running out of time.", False, "Only 2 of the 36 were lost on time."),
            Option("Walking into a forced mate.", False, "The first big mistake allowed a mate in 5 of the 36, against 22 that hung a piece."),
        ),
        checks=(),
        way="B",
    ),
    KnowItem(
        id="cv-k14",
        type="why",
        question="Why does safety come before everything else once you are winning?",
        fen=None,
        options=(
            Option("Ahead, you lose the win only by your own mistake: a piece left loose, a mate allowed or a stalemate. The safety check catches the first two before they happen.", True, "Your lead wins by itself if you do not give it back, so preventing give-backs matters most."),
            Option("Because the winning side should defend and never attack.", False, "Attacking is fine once nothing of yours is loose; the rule is to check first, not to stop attacking."),
            Option("Because safe moves always win faster than active moves.", False, "They often win more slowly; the point is that they do not hand the lead back."),
            Option("Because the side that is behind is not allowed to attack.", False, "They may attack whenever they like; that is exactly why you look at their checks, captures and threats."),
        ),
        checks=(),
        way="B",
    ),
    KnowItem(
        id="cv-k15",
        type="applies",
        question="White to move, a queen up. Which move follows the rule?",
        fen="7k/4Q3/8/5K2/8/8/8/8 w - - 25 75",
        options=(
            Option("Kg6: the queen already boxes the king in, so bring your king up; mate comes next move.", True, "Kg6 (or Kf6) mates in 2 (100)."),
            Option("Qf7: take away the king's last squares.", False, "Qf7 is stalemate: the black king has no legal move and is not in check, so the game is drawn (50). You played this in your game of Jan 29, 2023."),
            Option("Qg7+: check, right next to the king.", False, "Kxg7: your king on f5 does not guard g7, so the queen is lost and the game is a draw (50)."),
            Option("Qh7+: check from the side.", False, "Kxh7: nothing guards h7, so the queen is lost and the game is a draw (50)."),
        ),
        checks=(
            Check(
                fen="7k/4Q3/8/5K2/8/8/8/8 w - - 25 75",
                good=("Kg6", "Kf6",),
                bad=("Qf7", "Qg7+", "Qh7+",),
                points=(("Kg6", 100), ("Kf6", 100), ("Qf7", 50), ("Qg7+", 50), ("Qh7+", 50)),
                where="game 68714025517",
            ),
        ),
        way="A",
    ),
    KnowItem(
        id="cv-k16",
        type="applies",
        question="Black to move, 9 points up. White has only a king and a pawn. What does the rule say here?",
        fen="K5k1/P7/1r4p1/6bp/8/8/8/8 b - - 0 49",
        options=(
            Option("White has no legal move right now, so give the king a square: move the rook off the b-file, for example ...Ra6.", True, "The white pawn on a7 is blocked by its own king, and the rook covers b7 and b8. ...Ra6 (or ...Re6, ...Rd6) keeps the win (100)."),
            Option("...Bf4: take the b8 square as well.", False, "Stalemate: White has no legal move and is not in check (50). You played this in your game of Jan 27, 2023."),
            Option("...h4: push the passed pawn to make a queen.", False, "Stalemate: after the pawn move White still has no legal move (50)."),
            Option("...Kf7: bring the king over to help.", False, "Stalemate: a king move far away changes nothing for White, who has no legal move (50)."),
        ),
        checks=(
            Check(
                fen="K5k1/P7/1r4p1/6bp/8/8/8/8 b - - 0 49",
                good=("Ra6", "Re6", "Rd6",),
                bad=("Bf4", "h4", "Kf7",),
                points=(("Ra6", 100), ("Re6", 100), ("Rd6", 100), ("Bf4", 50), ("h4", 50), ("Kf7", 50)),
                where="game 68543653877",
            ),
        ),
        way="A",
    ),
    KnowItem(
        id="cv-k17",
        type="applies",
        question="Black to move, 11 points up against a bare king. What does the rule say?",
        fen="1K6/8/2q3p1/k7/3p4/8/8/8 b - - 9 50",
        options=(
            Option("Count White's moves after each candidate: ...Kb6 and ...Ka6 leave White none, so play another move, such as ...Qd7.", True, "...Qd7 mates in 3 (100); ...Kb6 and ...Ka6 are stalemate (50)."),
            Option("...Kb6: bring the king up to help the queen.", False, "Stalemate: the white king on b8 has no square left and is not in check (50). You played this in your game of Jan 21, 2023."),
            Option("...Ka6: step closer while keeping the queen where it is.", False, "Stalemate too: every square next to the white king is covered and it is not in check (50)."),
            Option("Any move wins here: with 11 points more nothing can go wrong.", False, "Two moves draw at once by stalemate, ...Kb6 and ...Ka6."),
        ),
        checks=(
            Check(
                fen="1K6/8/2q3p1/k7/3p4/8/8/8 b - - 9 50",
                good=("Qd7",),
                bad=("Kb6", "Ka6",),
                points=(("Qd7", 100), ("Kb6", 50), ("Ka6", 50)),
                where="game 68026958695",
            ),
        ),
        way="A",
    ),
    KnowItem(
        id="cv-k18",
        type="applies",
        question="Black to move, queen against rook. What does the rule say first?",
        fen="6k1/5ppp/8/8/8/8/Pq3PPP/4R1K1 b - - 0 1",
        options=(
            Option("Safety first: White threatens Re8 mate, so give your king a square first, for example ...h6.", True, "...h6 (or ...g6, ...h5, ...Kf8) keeps 81 to 82; the threat is gone."),
            Option("...Qxa2: take a free pawn.", False, "Re8 is mate at once (0)."),
            Option("...Qd4: bring the queen to the centre.", False, "Re8 is still mate: the queen does not cover e8 or f8 (0)."),
            Option("...Qxf2+: check whenever you can.", False, "Kxf2: the king takes the queen, and you are lost (7)."),
        ),
        checks=(
            Check(
                fen="6k1/5ppp/8/8/8/8/Pq3PPP/4R1K1 b - - 0 1",
                good=("h6", "g6", "h5", "Kf8",),
                bad=("Qxa2", "Qd4", "Qxf2+",),
                points=(("h6", 81), ("g6", 82), ("h5", 82), ("Kf8", 82), ("Qxa2", 0), ("Qd4", 0), ("Qxf2+", 7)),
                where="constructed",
            ),
        ),
        way="A",
    ),
    KnowItem(
        id="cv-k19",
        type="applies",
        question="White to move: king and queen against a bare king in the corner. Which move follows the rule?",
        fen="k7/8/3Q4/2K5/8/8/8/8 w - - 0 1",
        options=(
            Option("Kc6: walk the king up while the black king still has a7.", True, "Kc6 keeps a mate in 3 (100), and Black can still move."),
            Option("Qc7: take b7 and b8 away.", False, "Stalemate: the king on a8 has no square and is not in check (50)."),
            Option("Qb6: put the queen right in front of the king.", False, "Stalemate: a7, b7 and b8 are all covered and there is no check (50)."),
            Option("Kb6: bring the king next to theirs.", False, "Stalemate: with your king on b6 and the queen covering b8, Black has no legal move (50)."),
        ),
        checks=(
            Check(
                fen="k7/8/3Q4/2K5/8/8/8/8 w - - 0 1",
                good=("Kc6",),
                bad=("Qc7", "Qb6", "Kb6",),
                points=(("Kc6", 100), ("Qc7", 50), ("Qb6", 50), ("Kb6", 50)),
                where="constructed",
            ),
        ),
        way="A",
    ),
    KnowItem(
        id="cv-k20",
        type="applies",
        question="White to move: rook against a blocked pawn. Which move follows the rule?",
        fen="7k/5K1p/7P/8/8/8/8/R7 w - - 0 1",
        options=(
            Option("Ra8: it is check, and the king has no square, so it is mate.", True, "Ra8 is checkmate (100)."),
            Option("Rg1: take the g-file away first.", False, "Stalemate: the black pawn is blocked by your pawn on h6, the king has no square and there is no check (50)."),
            Option("Ra7: pin the king to the back rank and wait.", False, "Stalemate: Black has no legal move and is not in check (50)."),
            Option("Kf8: bring the king closer.", False, "Stalemate: the king on h8 and the pawn on h7 both have no move (50)."),
        ),
        checks=(
            Check(
                fen="7k/5K1p/7P/8/8/8/8/R7 w - - 0 1",
                good=("Ra8#",),
                bad=("Rg1", "Ra7", "Kf8",),
                points=(("Ra8#", 100), ("Rg1", 50), ("Ra7", 50), ("Kf8", 50)),
                where="constructed",
            ),
        ),
        way="A",
    ),
)

# --- Explain bank. line = the stored proof, from the position after bad_uci: the owner's move, the engine's best
# reply, and so on, ending where the proof on the board does (proof_reached in ideas/__init__.py). max_moves is the
# owner moves in the line plus one (at most 5). Every number is Stockfish 16 at depth 20: the bad move loses at least
# 22 points, every owner move of the line is the engine's best and every reply is the engine's best; the proof is the
# first position after a reply where the owner's material is up by the goal and no exchange takes it back (a mate
# goal ends in the mating move). Each item was also played through the real judge with the engine's best move for
# the owner searched to depth 16 and to depth 20 (with the engine's replies, and with the stored ones): it is proved
# every time, so is every near-equal defence along the line, and no capture or check proves it with one owner move when
# the line has more (tests/test_ideas_engine.py). Items whose proof is one move (a capture or a mate in one) are drawn
# at most once per test.

EXPLAIN = (
    # d20: Rad8 loses 99 for Black (best Qf2+, 100 -> 0).
    #   20. Rxg7+ Kh8; owner moves are the engine's best, replies best; proof: +3 on the board after owner move 1 and the reply.
    ExplainItem(
        id="cv-e01",
        fen_before="r4rk1/ppN3b1/3p4/n2P4/2P1p2q/1P5b/PB1K3P/R2Q2R1 b - - 0 19",
        bad_uci="a8d8",
        line=("g1g7", "g8h8"),
        goal=Goal(kind="material", points=3),
        max_moves=2,
        source="own:https://www.chess.com/game/live/190195869940",
        side_note="You play White here: your opponent's side in your game of Dec 19, 2026.",
    ),
    # d20: Ne6 loses 32 for White (best Ne4, 90 -> 58).
    #   13... Bxe6 14. c5; owner moves are the engine's best, replies best; proof: +3 on the board after owner move 1 and the reply.
    ExplainItem(
        id="cv-e02",
        fen_before="r1b2rk1/ppp3pp/2np2pn/2N5/2P5/5NP1/PP2PPBP/R1B2RK1 w - - 0 13",
        bad_uci="c5e6",
        line=("c8e6", "c4c5"),
        goal=Goal(kind="material", points=3),
        max_moves=2,
        source="own:https://www.chess.com/game/live/172131592982",
        side_note="You play Black here: your opponent's side in your game of Jul 26, 2026.",
    ),
    # d20: Qxd6+ loses 42 for White (best b3, 94 -> 53).
    #   26... Nxd6 27. Re1; owner moves are the engine's best, replies best; proof: +9 on the board after owner move 1 and the reply.
    ExplainItem(
        id="cv-e03",
        fen_before="2b2k1r/1p1p1ppp/1p1n4/8/1Qn5/P4NPP/1P3PB1/R5K1 w - - 0 26",
        bad_uci="b4d6",
        line=("c4d6", "a1e1"),
        goal=Goal(kind="material", points=9),
        max_moves=2,
        source="own:https://www.chess.com/game/live/171856776348",
        side_note="You play Black here: your opponent's side in your game of Jul 20, 2026.",
    ),
    # d20: Nh4+ loses 50 for Black (best Ne1+, 80 -> 30).
    #   34. Rxh4 R8d4; owner moves are the engine's best, replies best; proof: +3 on the board after owner move 1 and the reply.
    ExplainItem(
        id="cv-e04",
        fen_before="3r2k1/5p1p/5Rp1/p1p5/R7/3r1n1N/P4PKP/8 b - - 0 33",
        bad_uci="f3h4",
        line=("a4h4", "d8d4"),
        goal=Goal(kind="material", points=3),
        max_moves=2,
        source="own:https://www.chess.com/game/live/171799356672",
        side_note="You play White here: your opponent's side in your game of Jul 19, 2026.",
    ),
    # d20: Rb6+ loses 62 for White (best Rd3, 83 -> 21).
    #   30... axb6 31. Rb4+; owner moves are the engine's best, replies best; proof: +5 on the board after owner move 1 and the reply.
    ExplainItem(
        id="cv-e05",
        fen_before="q7/p6p/3R2p1/8/2R2P2/P7/1k2PP1P/6K1 w - - 1 30",
        bad_uci="d6b6",
        line=("a7b6", "c4b4"),
        goal=Goal(kind="material", points=5),
        max_moves=2,
        source="own:https://www.chess.com/game/daily/986079640",
        side_note="You play Black here: your opponent's side in your game of Jun 14, 2026.",
    ),
    # d20: Qa2 loses 32 for Black (best Qc3, 81 -> 49).
    #   25. Qxa8 Bc7; owner moves are the engine's best, replies best; proof: +5 on the board after owner move 1 and the reply.
    ExplainItem(
        id="cv-e06",
        fen_before="r1b1r1k1/p2n1p1p/6p1/1Pp1b3/4Q2P/1P1BBNP1/1q3PK1/1R6 b - - 4 24",
        bad_uci="b2a2",
        line=("e4a8", "e5c7"),
        goal=Goal(kind="material", points=5),
        max_moves=2,
        source="own:https://www.chess.com/game/live/122610345458",
        side_note="You play White here: your opponent's side in your game of Feb 3, 2025.",
    ),
    # d20: Qxg2 loses 89 for Black (best Qxc4, 90 -> 0).
    #   29. Bxe6+ Kf8 30. Qf6+ Ke8 31. Qf7+ Kd8 32. Qd7#; owner moves are the engine's best, replies best; proof: checkmate on owner move 4.
    ExplainItem(
        id="cv-e07",
        fen_before="r5k1/7p/4b1pb/p2q4/2B5/2Q5/PPP2PPP/1K5R b - - 3 28",
        bad_uci="d5g2",
        line=("c4e6", "g8f8", "c3f6", "f8e8", "f6f7", "e8d8", "f7d7"),
        goal=Goal(kind="mate", moves=4),
        max_moves=5,
        source="own:https://www.chess.com/game/live/122487097126",
        side_note="You play White here: your opponent's side in your game of Jan 29, 2025.",
    ),
    # d20: Re1+ loses 92 for Black (best Qd1#, 100 -> 7).
    #   35. Qxe1 Qd7; owner moves are the engine's best, replies best; proof: +5 on the board after owner move 1 and the reply.
    ExplainItem(
        id="cv-e08",
        fen_before="5k2/7p/3qr1pR/Q7/8/8/PPP2P2/1K6 b - - 0 34",
        bad_uci="e6e1",
        line=("a5e1", "d6d7"),
        goal=Goal(kind="material", points=5),
        max_moves=2,
        source="own:https://www.chess.com/game/live/122487097126",
        side_note="You play White here: your opponent's side in your game of Jan 29, 2025.",
    ),
    # d20: Qxf2 loses 70 for Black (best Qf4, 90 -> 20).
    #   21. Rxf2 Kg7; owner moves are the engine's best, replies best; proof: +9 on the board after owner move 1 and the reply.
    ExplainItem(
        id="cv-e09",
        fen_before="1r3rk1/5p1p/p2p1qp1/1p2p3/4P2P/1B6/PPPR1P2/2K4R b - - 0 20",
        bad_uci="f6f2",
        line=("d2f2", "g8g7"),
        goal=Goal(kind="material", points=9),
        max_moves=2,
        source="own:https://www.chess.com/game/live/95757276186",
        side_note="You play White here: your opponent's side in your game of Dec 14, 2023.",
    ),
    # d20: g3 loses 71 for White (best Qe3, 93 -> 21).
    #   17... Qxc3+ 18. Kf1 Qxa1+ 19. Kg2; owner moves are the engine's best, replies best; proof: +8 on the board after owner move 2 and the reply.
    ExplainItem(
        id="cv-e12",
        fen_before="r1b1k2r/pp1p1pp1/5n1p/1BB1q3/1P2P3/P1N5/2P1QPPP/R3K2R w KQkq - 0 17",
        bad_uci="g2g3",
        line=("e5c3", "e1f1", "c3a1", "f1g2"),
        goal=Goal(kind="material", points=8),
        max_moves=3,
        source="own:https://www.chess.com/game/live/82139657676",
        side_note="You play Black here: your opponent's side in your game of Nov 11, 2023.",
    ),
    # d20: Qa4 loses 58 for White (best Ne7+, 99 -> 41).
    #   16... Bxa4 17. Ne7+; owner moves are the engine's best, replies best; proof: +9 on the board after owner move 1 and the reply.
    ExplainItem(
        id="cv-e13",
        fen_before="2kr1r2/pppb1ppp/7n/3Np3/2P5/4PBP1/P4P1P/R2Q1RK1 w - - 0 16",
        bad_uci="d1a4",
        line=("d7a4", "d5e7"),
        goal=Goal(kind="material", points=9),
        max_moves=2,
        source="own:https://www.chess.com/game/live/70540918013",
        side_note="You play Black here: your opponent's side in your game of Feb 19, 2023.",
    ),
    # d20: Re2 loses 29 for Black (best Kg7, 91 -> 62).
    #   31. Rxe2 Rd7; owner moves are the engine's best, replies best; proof: +5 on the board after owner move 1 and the reply.
    ExplainItem(
        id="cv-e14",
        fen_before="6k1/p1p2p1p/2p3p1/2B5/2P1R3/3r4/3r4/K7 b - - 0 30",
        bad_uci="d2e2",
        line=("e4e2", "d3d7"),
        goal=Goal(kind="material", points=5),
        max_moves=2,
        source="own:https://www.chess.com/game/live/70535519095",
        side_note="You play White here: your opponent's side in your game of Feb 19, 2023.",
    ),
    # d20: e5 loses 66 for Black (best Qxb7, 95 -> 30).
    #   18. axb6 axb6; owner moves are the engine's best, replies best; proof: +8 on the board after owner move 1 and the reply.
    ExplainItem(
        id="cv-e15",
        fen_before="r4rk1/pN1np2p/1qp3p1/P4b1n/5P2/1P6/2PPN1PP/b1BQ1R1K b - - 0 17",
        bad_uci="e7e5",
        line=("a5b6", "a7b6"),
        goal=Goal(kind="material", points=8),
        max_moves=2,
        source="own:https://www.chess.com/game/daily/474490827",
        side_note="You play White here: your opponent's side in your game of Feb 7, 2023.",
    ),
    # d20: c7 loses 76 for White (best Qd6+, 88 -> 12).
    #   43... Bxd7 44. h4; owner moves are the engine's best, replies best; proof: +9 on the board after owner move 1 and the reply.
    ExplainItem(
        id="cv-e16",
        fen_before="4rk2/3Q1p1p/2P3p1/4P3/b7/8/5PPP/6K1 w - - 0 43",
        bad_uci="c6c7",
        line=("a4d7", "h2h4"),
        goal=Goal(kind="material", points=9),
        max_moves=2,
        source="own:https://www.chess.com/game/live/69066161009",
        side_note="You play Black here: your opponent's side in your game of Feb 2, 2023.",
    ),
    # d20: Qf8+ loses 79 for White (best Bg5, 94 -> 14).
    #   16... Bxf8 17. Bxe5; owner moves are the engine's best, replies best; proof: +8 on the board after owner move 1 and the reply.
    ExplainItem(
        id="cv-e18",
        fen_before="r2k4/1pp3Q1/3b1n2/p2pp3/5Bb1/2P1P3/PPnN1PPP/5K1R w - - 0 16",
        bad_uci="g7f8",
        line=("d6f8", "f4e5"),
        goal=Goal(kind="material", points=8),
        max_moves=2,
        source="own:https://www.chess.com/game/live/67932161197",
        side_note="You play Black here: your opponent's side in your game of Jan 19, 2023.",
    ),
    # d20: Qxa1 loses 31 for Black (best Qxf3+, 98 -> 67).
    #   23. Bxa1 Ne8; owner moves are the engine's best, replies best; proof: +9 on the board after owner move 1 and the reply.
    ExplainItem(
        id="cv-e19",
        fen_before="Bn3b2/p3kp1p/2P2n2/4p3/4P3/3K1P2/PB6/R6q b - - 0 22",
        bad_uci="h1a1",
        line=("b2a1", "f6e8"),
        goal=Goal(kind="material", points=9),
        max_moves=2,
        source="own:https://www.chess.com/game/live/67925040123",
        side_note="You play White here: your opponent's side in your game of Jan 19, 2023.",
    ),
    # d20: Kd4 loses 80 for White (best Kc4, 80 -> 0).
    #   30... R2e4#; owner moves are the engine's best, replies best; proof: checkmate on owner move 1.
    ExplainItem(
        id="cv-e20",
        fen_before="2k5/ppp4R/3b4/3Kr3/8/1QPR3P/PP2r3/8 w - - 2 30",
        bad_uci="d5d4",
        line=("e2e4",),
        goal=Goal(kind="mate", moves=1),
        max_moves=2,
        source="own:https://www.chess.com/game/live/67894574707",
        side_note="You play Black here: your opponent's side in your game of Jan 19, 2023.",
    ),
    # d20: Re8 loses 68 for White (best Be3, 85 -> 17).
    #   38... Kxe8 39. Be3; owner moves are the engine's best, replies best; proof: +5 on the board after owner move 1 and the reply.
    ExplainItem(
        id="cv-e21",
        fen_before="8/1p1k4/p4p2/8/1P3BP1/r7/2PK4/4R3 w - - 0 38",
        bad_uci="e1e8",
        line=("d7e8", "f4e3"),
        goal=Goal(kind="material", points=5),
        max_moves=2,
        source="own:https://www.chess.com/game/live/67770173915",
        side_note="You play Black here: your opponent's side in your game of Jan 18, 2023.",
    ),
    # d20: Qa7 loses 40 for White (best Kf1, 60 -> 20).
    #   35... Qxa7+ 36. Nxa7 Bb6+ 37. Kf1 Bxa7 38. g3; owner moves are the engine's best, replies best; proof: +3 on the board after owner move 3 and the reply.
    ExplainItem(
        id="cv-e22",
        fen_before="3b4/2q4k/Q1Np2p1/p2Pp2p/Pp2P3/1P5P/6P1/6K1 w - - 2 35",
        bad_uci="a6a7",
        line=("c7a7", "c6a7", "d8b6", "g1f1", "b6a7", "g2g3"),
        goal=Goal(kind="material", points=3),
        max_moves=4,
        source="lichess:lPCjB",
        side_note="You play Black here: a position from a Lichess puzzle.",
    ),
    # d20: Rh4 loses 36 for White (best Re5, 50 -> 14).
    #   77... Rd4+ 78. Kf5 Rxh4 79. Ke5; owner moves are the engine's best, replies best; proof: +5 on the board after owner move 2 and the reply.
    ExplainItem(
        id="cv-e23",
        fen_before="3r4/8/8/7R/2k1K3/8/8/8 w - - 9 77",
        bad_uci="h5h4",
        line=("d8d4", "e4f5", "d4h4", "f5e5"),
        goal=Goal(kind="material", points=5),
        max_moves=3,
        source="lichess:ZVlni",
        side_note="You play Black here: a position from a Lichess puzzle.",
    ),
    # d20: Bd4 loses 39 for White (best Qd2, 48 -> 10).
    #   41... Nd3+ 42. Kg1 Nxb2 43. Bxb2; owner moves are the engine's best, replies best; proof: +6 on the board after owner move 2 and the reply.
    ExplainItem(
        id="cv-e24",
        fen_before="8/4pk1p/3p1pp1/2n5/q3P2P/2B2PP1/PQ3K2/8 w - - 4 41",
        bad_uci="c3d4",
        line=("c5d3", "f2g1", "d3b2", "d4b2"),
        goal=Goal(kind="material", points=6),
        max_moves=3,
        source="lichess:yuK4S",
        side_note="You play Black here: a position from a Lichess puzzle.",
    ),
    # d20: Kf3 loses 41 for White (best Rc4, 50 -> 9).
    #   41... Rh3+ 42. Ke2 Rxc3 43. Kd2; owner moves are the engine's best, replies best; proof: +5 on the board after owner move 2 and the reply.
    ExplainItem(
        id="cv-e25",
        fen_before="6k1/5p2/4p3/8/7r/1PR5/5PK1/8 w - - 0 41",
        bad_uci="g2f3",
        line=("h4h3", "f3e2", "h3c3", "e2d2"),
        goal=Goal(kind="material", points=5),
        max_moves=3,
        source="lichess:est4m",
        side_note="You play Black here: a position from a Lichess puzzle.",
    ),
    # d20: Qf4 loses 41 for White (best Qe1, 50 -> 10).
    #   28... Ne2+ 29. Kf1 Nxf4 30. Nd3; owner moves are the engine's best, replies best; proof: +9 on the board after owner move 2 and the reply.
    ExplainItem(
        id="cv-e26",
        fen_before="8/p3q1kp/1pp3p1/2p1P3/4Q3/1Pn4P/P1P2NP1/6K1 w - - 3 28",
        bad_uci="e4f4",
        line=("c3e2", "g1f1", "e2f4", "f2d3"),
        goal=Goal(kind="material", points=9),
        max_moves=3,
        source="lichess:UEwGT",
        side_note="You play Black here: a position from a Lichess puzzle.",
    ),
    # d20: Bg7 loses 41 for Black (best Qb7, 51 -> 10).
    #   54. Re8+ Qxe8 55. Qxe8+ Rf8; owner moves are the engine's best, replies best; proof: +4 on the board after owner move 2 and the reply.
    ExplainItem(
        id="cv-e27",
        fen_before="1q4k1/5r2/4R2p/2p2P2/P1PbQ3/1P6/6P1/7K b - - 2 53",
        bad_uci="d4g7",
        line=("e6e8", "b8e8", "e4e8", "f7f8"),
        goal=Goal(kind="material", points=4),
        max_moves=3,
        source="lichess:P2u3W",
        side_note="You play White here: a position from a Lichess puzzle.",
    ),
    # d20: Kd6 loses 37 for White (best Rh6, 50 -> 13).
    #   55... Rd3+ 56. Ke5 Kxc6 57. Ke4; owner moves are the engine's best, replies best; proof: +5 on the board after owner move 2 and the reply.
    ExplainItem(
        id="cv-e28",
        fen_before="8/1k6/2R5/2K5/8/1r6/8/8 w - - 17 55",
        bad_uci="c5d6",
        line=("b3d3", "d6e5", "b7c6", "e5e4"),
        goal=Goal(kind="material", points=5),
        max_moves=3,
        source="lichess:41TVf",
        side_note="You play Black here: a position from a Lichess puzzle.",
    ),
    # d20: Qe4 loses 71 for White (best Qh1, 75 -> 4).
    #   26... Nd2+ 27. Ka2 Nxe4 28. c3; owner moves are the engine's best, replies best; proof: +9 on the board after owner move 2 and the reply.
    ExplainItem(
        id="cv-e29",
        fen_before="2r4r/5kpp/p4p2/1p6/2nB1PP1/P7/1PP4P/1K2Q3 w - - 1 26",
        bad_uci="e1e4",
        line=("c4d2", "b1a2", "d2e4", "c2c3"),
        goal=Goal(kind="material", points=9),
        max_moves=3,
        source="lichess:bkYyN",
        side_note="You play Black here: a position from a Lichess puzzle.",
    ),
    # d20: Rxd2 loses 47 for White (best h4, 47 -> 0).
    #   35... Rb1+ 36. Rd1 Rxd1#; owner moves are the engine's best, replies best; proof: checkmate on owner move 2.
    ExplainItem(
        id="cv-e33",
        fen_before="8/p1p2R2/2k4p/4Ppr1/3P4/1r2P3/3p3P/3R3K w - - 0 35",
        bad_uci="d1d2",
        line=("b3b1", "d2d1", "b1d1"),
        goal=Goal(kind="mate", moves=2),
        max_moves=3,
        source="lichess:9nMMn",
        side_note="You play Black here: a position from a Lichess puzzle.",
    ),
    # d20: Kh3 loses 50 for Black (best Rg7, 50 -> 0).
    #   63. Rh8+ Rh5 64. Rxh5#; owner moves are the engine's best, replies best; proof: checkmate on owner move 2.
    ExplainItem(
        id="cv-e34",
        fen_before="4R3/8/8/5pr1/7k/5K2/5P2/8 b - - 2 62",
        bad_uci="h4h3",
        line=("e8h8", "g5h5", "h8h5"),
        goal=Goal(kind="mate", moves=2),
        max_moves=3,
        source="lichess:C5pp4",
        side_note="You play White here: a position from a Lichess puzzle.",
    ),
    # d20: Bb2 loses 37 for Black (best h5, 50 -> 13).
    #   39. Rf5+ Kg6 40. Rd5+ Kf6 41. Rxd7 Bxa3; owner moves are the engine's best, replies best; proof: +4 on the board after owner move 3 and the reply.
    ExplainItem(
        id="cv-e36",
        fen_before="8/3r4/7p/6k1/p2b2p1/P7/6PP/1B3R1K b - - 1 38",
        bad_uci="d4b2",
        line=("f1f5", "g5g6", "f5d5", "g6f6", "d5d7", "b2a3"),
        goal=Goal(kind="material", points=4),
        max_moves=4,
        source="lichess:P4IFU",
        side_note="You play White here: a position from a Lichess puzzle.",
    ),
    # d20: Ke3 loses 42 for White (best Kg3, 50 -> 8).
    #   41... Rxe4+ 42. Kxe4 Re6+ 43. Kd5 Rxe1 44. Kxc5; owner moves are the engine's best, replies best; proof: +4 on the board after owner move 3 and the reply.
    ExplainItem(
        id="cv-e37",
        fen_before="8/4r2k/p4r1p/2p4P/4RK2/1P6/P7/4R3 w - - 1 41",
        bad_uci="f4e3",
        line=("e7e4", "e3e4", "f6e6", "e4d5", "e6e1", "d5c5"),
        goal=Goal(kind="material", points=4),
        max_moves=4,
        source="lichess:b3x8t",
        side_note="You play Black here: a position from a Lichess puzzle.",
    ),
    # d20: Rbc2 loses 50 for White (best Rbb1, 50 -> 0).
    #   33... Rd1+ 34. Rxd1 Rxd1+ 35. Qxd1 Qxd1+ 36. Kg2 Qxc2 37. g4; owner moves are the engine's best, replies best; proof: +9 on the board after owner move 4 and the reply.
    ExplainItem(
        id="cv-e38",
        fen_before="3r2k1/1p4pp/5p2/8/8/3rPqP1/1R3P1P/Q1R3K1 w - - 2 33",
        bad_uci="b2c2",
        line=("d3d1", "c1d1", "d8d1", "a1d1", "f3d1", "g1g2", "d1c2", "g3g4"),
        goal=Goal(kind="material", points=9),
        max_moves=5,
        source="lichess:aZrRf",
        side_note="You play Black here: a position from a Lichess puzzle.",
    ),
    # d20: Nxf1 loses 40 for Black (best Kxf1, 51 -> 11).
    #   53. g7 d2 54. g8=Q Ne3; owner moves are the engine's best, replies best; proof: +8 on the board after owner move 2 and the reply.
    ExplainItem(
        id="cv-e39",
        fen_before="8/8/6P1/8/1P6/3pn3/PK2k2P/5R2 b - - 0 52",
        bad_uci="e3f1",
        line=("g6g7", "d3d2", "g7g8q", "f1e3"),
        goal=Goal(kind="material", points=8),
        max_moves=3,
        source="lichess:1hQX6",
        side_note="You play White here: a position from a Lichess puzzle.",
    ),
    # d20: Rxd4 loses 48 for White (best Rg6+, 49 -> 0).
    #   58... Rb1+ 59. Rd1 Rxd1#; owner moves are the engine's best, replies best; proof: checkmate on owner move 2.
    ExplainItem(
        id="cv-e40",
        fen_before="8/1P6/3R4/8/3p3p/1r4k1/8/6K1 w - - 3 58",
        bad_uci="d6d4",
        line=("b3b1", "d4d1", "b1d1"),
        goal=Goal(kind="mate", moves=2),
        max_moves=3,
        source="lichess:gzlbs",
        side_note="You play Black here: a position from a Lichess puzzle.",
    ),
    # d20: Rh8 loses 43 for Black (best a5, 55 -> 12).
    #   32. e6+ Bxe6 33. Bxh8 Bc8; owner moves are the engine's best, replies best; proof: +4 on the board after owner move 2 and the reply.
    ExplainItem(
        id="cv-e41",
        fen_before="r7/pp3k2/2p3p1/2PbPp2/1P6/P3K1R1/1B5P/8 b - - 1 31",
        bad_uci="a8h8",
        line=("e5e6", "d5e6", "b2h8", "e6c8"),
        goal=Goal(kind="material", points=4),
        max_moves=3,
        source="lichess:H5YuE",
        side_note="You play White here: a position from a Lichess puzzle.",
    ),
)

LESSON_C = Lesson(
    way="C",
    title="The same move three times: do they still have a move?",
    angle="Contrast: one quiet rook move is a stalemate in two positions and fine in the third. Whether Black still has a legal move tells which.",
    intro=(
        Claim(
            "Three positions, almost the same. In each you have king and rook against a king in the corner, "
            "and the same quiet rook move is on the board. In some it is a draw and in one it still wins. The key "
            "is whether Black has any legal move left after your move: no legal move and no check is a stalemate, "
            "no legal move with check is checkmate.",
            "coach",
        ),
        Claim(
            "The habit: when their king is boxed in and little else of theirs can move, name one legal move "
            "they will still have after your quiet move. If you cannot, the move is a stalemate unless it is a "
            "check. Ask again on every move: having a pawn is not enough, the pawn must be able to move.",
            "coach",
        ),
    ),
    positions=(
        LessonPosition(
            fen=C1,
            question="White to move: king and rook against a bare king in the corner. Rg4 looks like a safe way to keep it boxed in. Is it?",
            steps=(
                Step(
                    uci="d4g4",
                    # d20: Rg4 is stalemate (50), best Rd8# (100)
                    text=Claim(
                        "Rg4 is stalemate: the king on h8 has no square (g7 and h7 are covered by your king, g8 by "
                        "the rook) and it is not in check, so the game is a draw. Rd8 is checkmate.",
                        "engine",
                        checks=(
                            Check(
                                fen=C1,
                                good=("Rd8#",),
                                bad=("Rg4",),
                                points=(("Rd8#", 100), ("Rg4", 50)),
                                where="constructed",
                            ),
                        ),
                    ),
                    role="bad",
                    marks=("g4", "h8"),
                ),
            ),
            try_from=(0,),
            source="constructed",
            goal=None,
        ),
        LessonPosition(
            fen=C2,
            question="Same position, but Black also has a pawn on a7 that can still move. Is Rg4 safe from stalemate now?",
            steps=(
                Step(
                    uci="d4g4",
                    # d20: Rg4 100 (mate in 7), best Rd8# 100
                    text=Claim(
                        "Rg4 is not a stalemate now: Black still has a legal move (the pawn goes to a6 or a5), and you "
                        "still win by force. Rd8 is checkmate at once, which is even simpler.",
                        "engine",
                        checks=(
                            Check(
                                fen=C2,
                                good=("Rd8#", "Rg4"),
                                points=(("Rd8#", 100), ("Rg4", 100)),
                                where="constructed",
                            ),
                        ),
                    ),
                    role="good",
                    marks=("a7", "g4"),
                ),
                Step(
                    uci="a7a6",
                    # d20: a6 0 (mate in 5), best a6 0
                    text=Claim(
                        "Black can play a6. That alone shows Rg4 was not a stalemate. On your next quiet move, "
                        "look at Black's legal moves again.",
                        "engine",
                        checks=(
                            Check(
                                fen="7k/p7/7K/8/6R1/8/8/8 b - - 1 1",
                                good=("a6", "a5"),
                                points=(("a6", 0), ("a5", 0)),
                                where="constructed",
                            ),
                        ),
                    ),
                    role="reply",
                    marks=("a6",),
                ),
            ),
            try_from=(0,),
            source="constructed",
            goal=None,
        ),
        LessonPosition(
            fen=C3,
            question="Black has a pawn on a6 now, but your pawn on a5 stands in front of it. Is Rg4 safe from stalemate?",
            steps=(
                Step(
                    uci="d4g4",
                    # d20: Rg4 is stalemate (50), best Rd8# (100)
                    text=Claim(
                        "Rg4 is stalemate again. Black has a pawn, but it is blocked by your pawn on a5, so Black still "
                        "has no legal move and is not in check. Having a pawn is not enough: it must be able to move.",
                        "engine",
                        checks=(
                            Check(
                                fen=C3,
                                good=("Rd8#",),
                                bad=("Rg4",),
                                points=(("Rd8#", 100), ("Rg4", 50)),
                                where="constructed",
                            ),
                        ),
                    ),
                    role="bad",
                    marks=("a5", "a6", "g4"),
                ),
            ),
            try_from=(0,),
            source="constructed",
            goal=None,
        ),
    ),
)

IDEA = Idea(
    key=KEY,
    number=4,
    title="Converting a won game",
    rule=RULE,
    why=WHY,
    applies=APPLIES,
    not_applies=NOT_APPLIES,
    lessons=(LESSON_A, LESSON_B, LESSON_C),
    know=KNOW,
    explain=EXPLAIN,
    spot_file="converting.json",
    habit=HABIT,
    review=REVIEWS["converting"],
)
