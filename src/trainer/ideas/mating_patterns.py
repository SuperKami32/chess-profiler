"""Idea 3, mating patterns: count the king's squares, then find the check that covers them all.

Fixed content for the idea-mastery mode (docs/superpowers/specs/2026-12-20-idea-mastery-design.md,
"Content format"). Every sentence that states a fact about a position is a Claim with an evidence label:
  engine    Stockfish 16: Check.points are win chance times 100 for the side to move at depth 20,
            written 2026-12-20; mate lengths searched at depth 20 to 24
  measured  counted from the owner's saved games (brief: 241 games, quick scan at depth 12 to 14;
            mate in one counted with progress.measure over all 244 saved games)
  coach     a teaching sentence that is not proven; shown as advice, never as fact

Statements about which squares a piece covers are facts of the rules of chess; they were checked
with python-chess (attack maps around the king after the move) and the Claim carries the engine
Check of the mating move. Scripts: /tmp/claude-1000/s/897928992337/scratchpad/mastery/3/
(vlib.py, anal.py, facts.py, cnums.py, verify_explain.py, verify3.py).

Mate goals count the punisher's (or the lesson side's) moves: Goal(kind="mate", moves=2) is mate in two.
Win chance is capped at 1500 centipawns, so a mate and a crushing lead both show as 100.
"""

from ..openings_cards import Check, Claim
from src.trainer.ideas.reviews import REVIEWS
from . import ExplainItem, Goal, Idea, KnowItem, Lesson, LessonPosition, Option, Step

CHECKED_ON = "2026-12-20"
ENGINE_NOTE = "Stockfish 16, depth 20"

# Games of the owner used below (chess.com).
G_B1 = "https://www.chess.com/game/live/171842732632"   # 2026-07-20, owner Black
G_B2 = "https://www.chess.com/game/live/67953078677"    # 2023-01-20, owner Black
G_B3 = "https://www.chess.com/game/live/190195869940"   # 2026-12-19, owner Black
G_C3 = "https://www.chess.com/game/daily/474490827"     # 2023-02-07, owner Black

# --- Lesson positions (FENs) ---
F_A1 = "r3r3/5p1k/1p1p2p1/pP1bpNQ1/P7/2q4P/2P2PP1/2R3K1 w - - 2 38"      # Lichess puzzle sf6pR
F_A1_3 = "r3r1k1/5p2/1p1p2pQ/pP1bpN2/P7/2q4P/2P2PP1/2R3K1 w - - 4 39"   # after 38.Qh6+ Kg8
F_A2 = "6k1/5ppp/4p3/2rp4/R7/6PP/5PK1/8 w - - 0 36"                     # Lichess puzzle A9COQ
F_A2_3 = "R1r3k1/5ppp/4p3/3p4/8/6PP/5PK1/8 w - - 2 37"                  # after 36.Ra8+ Rc8
F_A3 = "r5rk/4p1bp/1q1p2p1/2p3N1/2B2P2/PP2P3/R5PP/5RK1 w - - 0 24"      # Lichess puzzle uuKht
F_B1 = "8/1p3R1p/3R4/6k1/5Np1/8/r6r/5K2 b - - 0 36"                     # own, Jul 20 2026, move 36
F_B2 = "8/p3pk2/3p2p1/KNqP4/P1B3b1/8/3r4/1q6 b - - 9 40"                # own, Jan 20 2023, move 40
F_B3 = "2bN4/K3R3/7r/2Pk4/8/1q6/8/8 b - - 2 41"                         # own, Dec 19 2026, move 41
F_C1 = "r2q1rk1/2pbbpp1/2n1pn1p/p5N1/1p1PN3/3QP3/PP1B1PPP/R3KB1R w KQ - 0 14"  # Lichess puzzle Q1Qcd
F_C1_3 = "r2q1rk1/2pbbp2/2n1pp1p/p5N1/1p1P4/3QP3/PP1B1PPP/R3KB1R w KQ - 0 15"  # after 14.Nxf6+ gxf6
F_C2 = "r3r1k1/pp3ppp/2b2q2/5Q2/8/2P3b1/PPB2PPP/R3R1K1 w - - 0 20"      # Lichess puzzle PmvqI
F_C2_3 = "r3rk2/pp3ppQ/2b2q2/8/8/2P3b1/PPB2PPP/R3R1K1 w - - 1 21"       # after 20.Qxh7+ Kf8
F_C3 = "r4rk1/pN5p/1Pp3p1/4Pb1n/4n3/1P6/2PPN1PP/b1BQ2RK b - - 2 20"     # own, Feb 7 2023, move 20


def _e(text: str, *checks: Check) -> Claim:
    return Claim(text, "engine", checks=checks)


def _c(text: str) -> Claim:
    return Claim(text, "coach")


def _m(text: str) -> Claim:
    return Claim(text, "measured")


def _o(text: str, why: str, right: bool = False) -> Option:
    return Option(text=text, right=right, why=why)


# ---------------------------------------------------------------------------------------------
# Rule, why, when
# ---------------------------------------------------------------------------------------------

RULE = _c(
    "When their king has two free squares or fewer, stop and count them. Then look for a check that "
    "covers every one of those squares and that nothing can take or block: most often a queen or rook "
    "right next to the king with another piece protecting it."
)

WHY = (
    _c("A check can be answered in only three ways: move the king to a square that is not attacked, take "
       "the checking piece, or put a piece in between. A check is mate when all three fail, so those are "
       "the only three things you have to test."),
    _c("Counting turns a hard question (can I mate?) into a short one. A king with two free squares needs a "
       "check that covers those two; you only have to try your checks against them, which takes seconds."),
    _c("A queen or rook right next to the king cannot be blocked, because there is no square in between. "
       "If another piece protects it, the king cannot take it either, since a king may never move onto an "
       "attacked square. Then only the squares around the king are left to cover, and the queen next to "
       "the king already covers most of them."),
    _c("The board edge and the king's own pieces take squares away for free. A king on the back rank "
       "behind unmoved pawns has no square in front of it, so a rook or queen check along that rank is "
       "mate unless something can block it or take the checker."),
    # measured: brief "3. Mating patterns", mates.py shape classifier over 72 missed mates in one,
    # and over the 33 games where the owner was checkmated
    _m("In your games the queen next to the king, protected, was the mate you missed most (27 of 72 missed "
       "mates in one) and also the way you were mated most often (12 of 33 games)."),
    # measured: progress.measure over all 244 saved games
    _m("You took mate in one 47 of the 119 times it was there."),
)

APPLIES = (
    "Every move, for both kings: when their king has two free squares or fewer; when your queen or rook can "
    "reach a square next to their king with another piece protecting it; when their king sits on the back "
    "rank behind its own pawns; when a knight can check a king that is boxed in by its own pieces. Use the "
    "same count on your own king before you move."
)

NOT_APPLIES = (
    "A check is not mate when any piece (not only the king) can take the checker, when a piece can step in "
    "between, or when the king still has one free square after the check; then count again before you give "
    "it. And when their king has no free square but is not in check, a move that is not check can leave them "
    "with no legal move at all: that is stalemate, a draw (idea 4, converting)."
)

HABIT = "Before every move, look at their king: if it has two free squares or fewer, count them and try every check."


# ---------------------------------------------------------------------------------------------
# Lessons
# ---------------------------------------------------------------------------------------------

LESSON_A = Lesson(
    way="A",
    title="Count the squares, then cover them",
    angle="Rule first: the three ways out of check, then one position for each of three patterns: the queen "
          "next to the king, the back rank and the smothered king.",
    intro=(
        _c("A check is answered in three ways only: the king moves, the checker is taken, or a piece steps in "
           "between. Mate is a check where all three fail."),
        _c("So when their king is short of squares, count its free squares first, then try each of your checks "
           "against them: does it cover them all, and can anything take it or block it?"),
    ),
    positions=(
        LessonPosition(
            fen=F_A1,
            question="White to move. The black king is on h7. Which of its squares are free, and which check "
                     "can the king not escape?",
            steps=(
                # d20: Qh6+ 100 (mate in 2); Qxg6+ 3, Qh5+ 3, Qh4+ 15
                Step(
                    uci="g5h6",
                    text=_e("38.Qh6+. The knight on f5 protects h6, so the king cannot take the queen, and the "
                            "knight and queen together cover g7. The only free square left is g8. Compare "
                            "38.Qxg6+: also a check, but the pawn on f7 simply takes the queen (Qxg6+ drops to 3 "
                            "points from 100).",
                            Check(fen=F_A1, good=("Qh6+",), bad=("Qxg6+",),
                                  points=(("Qh6+", 100), ("Qxg6+", 3)))),
                    role="good",
                    marks=("h6", "g7", "g8", "f5"),
                ),
                # forced: Kg8 is Black's only legal move
                Step(
                    uci="h7g8",
                    text=_c("38...Kg8, the only legal move."),
                    role="reply",
                    marks=("g8",),
                ),
                # d20: Qg7# mate
                Step(
                    uci="h6g7",
                    text=_e("39.Qg7#. The queen is right next to the king and the knight on f5 protects her. She "
                            "covers f8, h8 and h7, and f7 is Black's own pawn. No square, no capture, no block: mate.",
                            Check(fen=F_A1_3, good=("Qg7#",), points=(("Qg7#", 100),))),
                    role="good",
                    marks=("g7", "f5", "f8", "h8", "h7"),
                ),
            ),
            try_from=(0,),
            source="lichess:sf6pR",
            goal=Goal(kind="mate", moves=2),
        ),
        LessonPosition(
            fen=F_A2,
            question="White to move. Count the black king's squares. What is stopping it from moving forward?",
            steps=(
                # d20: Ra8+ 100 (mate in 2)
                Step(
                    uci="a4a8",
                    text=_e("36.Ra8+. The squares in front of the king, f7, g7 and h7, hold its own pawns, and the "
                            "rook on the back rank covers f8, and h8 behind the king. Black can only put a piece in between.",
                            Check(fen=F_A2, good=("Ra8+",), points=(("Ra8+", 100),))),
                    role="good",
                    marks=("a8", "f7", "g7", "h7", "f8", "h8"),
                ),
                # forced: Rc8 is Black's only legal move
                Step(
                    uci="c5c8",
                    text=_c("36...Rc8, the only legal move: the rook steps in between."),
                    role="reply",
                    marks=("c8",),
                ),
                # d20: Rxc8# mate
                Step(
                    uci="a8c8",
                    text=_e("37.Rxc8#. The rook takes the blocker with check, and this time nothing can step in "
                            "between or take the rook. That is the back-rank mate: the king's own pawns did the "
                            "covering.",
                            Check(fen=F_A2_3, good=("Rxc8#",), points=(("Rxc8#", 100),))),
                    role="good",
                    marks=("c8", "f7", "g7", "h7"),
                ),
            ),
            try_from=(0,),
            source="lichess:A9COQ",
            goal=Goal(kind="mate", moves=2),
        ),
        LessonPosition(
            fen=F_A3,
            question="White to move. The black king on h8 has three neighbours. What stands on them?",
            steps=(
                # d20: Nf7# mate
                Step(
                    uci="g5f7",
                    text=_e("24.Nf7#. The king's three squares, g8, g7 and h7, are filled by its own rook, bishop "
                            "and pawn. A knight check can never be blocked, because a knight jumps, and no black "
                            "piece can take on f7. This is the smothered mate.",
                            Check(fen=F_A3, good=("Nf7#",), points=(("Nf7#", 100),))),
                    role="good",
                    marks=("f7", "g8", "g7", "h7"),
                ),
            ),
            try_from=(0,),
            source="lichess:uuKht",
            goal=Goal(kind="mate", moves=1),
        ),
    ),
)

LESSON_B = Lesson(
    way="B",
    title="The mates you missed",
    angle="Your own games: what you played, and what counting the king's squares would have shown.",
    intro=(
        # measured: progress.measure over 244 saved games; mates.py shapes over the 72 misses
        _m("Mate in one was on the board 119 times in your games and you took it 47 times. Of the 72 you "
           "missed, 27 were a queen next to the king, protected, 14 a long-range check with the escape squares "
           "already covered, 13 two heavy pieces on the edge and 7 a rook next to the king, protected."),
        # measured: out/missed_m1.json, game 67953078677 moves 39-42 and game 171842732632 moves 29, 30,
        # 32, 33, 34 and 36
        _m("The same mate can stay on the board for several moves: in your game of Jan 20, 2023 a queen mate "
           "next to the king was there on four moves in a row (39 to 42), and in your game of Jul 20, 2026 "
           "Rh1# was there on six of your moves between moves 29 and 36."),
        _c("In each position below the mate was one move away, and counting the king's squares finds it in "
           "a few seconds."),
    ),
    positions=(
        LessonPosition(
            fen=F_B1,
            question="Black to move (your game of Jul 20, 2026, move 36). You played Raf2+. Count the white "
                     "king's squares first.",
            steps=(
                # d20: Rh1# 100; Raf2+ 50, Rhf2+ 50
                Step(
                    uci="h2h1",
                    text=_e("36...Rh1#. The rook on a2 covers the whole second rank (e2, f2 and g2), and Rh1 checks along the "
                            "first rank, so g1 and e1 are both on its line. Nothing can take the rook or step in between. Your 36...Raf2+ "
                            "was a check too, but it left e1 and g1 free (100 points down to 50).",
                            Check(fen=F_B1, good=("Rh1#",), bad=("Raf2+",),
                                  points=(("Rh1#", 100), ("Raf2+", 50)), where="game 171842732632")),
                    role="good",
                    marks=("h1", "a2", "e1", "g1", "e2", "f2", "g2"),
                ),
            ),
            try_from=(0,),
            source="own:" + G_B1,
            goal=Goal(kind="mate", moves=1),
        ),
        LessonPosition(
            fen=F_B2,
            question="Black to move (your game of Jan 20, 2023, move 40). You played Rd4. How many free squares "
                     "does the white king on a5 have?",
            steps=(
                # d20: Qb6# 100 (Rd4 kept a mate in 2, 100)
                Step(
                    uci="c5b6",
                    text=_e("40...Qb6#. The queen from c5 lands next to the king and the pawn on a7 protects her. "
                            "She covers a6, the other queen covers b4, and a4 and b5 hold White's own pawn and "
                            "knight.",
                            Check(fen=F_B2, good=("Qb6#",), points=(("Qb6#", 100),), where="game 67953078677")),
                    role="good",
                    marks=("b6", "a7", "a6", "b4", "a4", "b5"),
                ),
            ),
            try_from=(0,),
            source="own:" + G_B2,
            goal=Goal(kind="mate", moves=1),
        ),
        LessonPosition(
            fen=F_B3,
            question="Black to move (your game of Dec 19, 2026, move 41). You played Qb7+. Which check leaves the "
                     "king on a7 no way out?",
            steps=(
                # d20: Ra6# 100; Qb7+ 50
                Step(
                    uci="h6a6",
                    text=_e("41...Ra6#. The rook is next to the king and the bishop on c8 protects it. The queen on "
                            "b3 covers b6, b7 and b8, and a8 is on the rook's line behind the king. Your 41...Qb7+ "
                            "was also next to the king and protected against the king, but the rook on e7 (or the "
                            "knight on d8) takes her (100 points down to 50). A checker must be safe from every piece, not only from "
                            "the king.",
                            Check(fen=F_B3, good=("Ra6#",), bad=("Qb7+",),
                                  points=(("Ra6#", 100), ("Qb7+", 50)), where="game 190195869940")),
                    role="good",
                    marks=("a6", "c8", "b6", "b7", "b8", "a8", "e7"),
                ),
            ),
            try_from=(0,),
            source="own:" + G_B3,
            goal=Goal(kind="mate", moves=1),
        ),
    ),
)

LESSON_C = Lesson(
    way="C",
    title="Nearly mate: what is missing",
    angle="Contrast: each position has a check that looks like a pattern but fails, because one condition is "
          "missing (a guard, an escape square, or a piece that can take the checker), and the move that "
          "supplies it.",
    intro=(
        _c("A pattern is mate only when all three ways out are shut. Before you give a check that looks right, "
           "ask which of the three it leaves open."),
        _c("When one is still open, look for a move that shuts it first: take the guard, chase the king onto a "
           "square you can cover, or choose a checker nothing can take."),
    ),
    positions=(
        LessonPosition(
            fen=F_C1,
            question="White to move. Qh7 would be a queen next to the king, protected by the knight on g5. Why "
                     "can White not play it now, and what fixes that?",
            steps=(
                # d20: Nxf6+ 100 (mate in 2)
                Step(
                    uci="e4f6",
                    text=_e("14.Nxf6+. Right now Qh7 is impossible: the knight on e4 stands on the queen's diagonal, "
                            "and the knight on f6 guards h7. Nxf6+ does both jobs at once: it takes the guard and it "
                            "opens the diagonal from d3 to h7.",
                            Check(fen=F_C1, good=("Nxf6+",), points=(("Nxf6+", 100),))),
                    role="good",
                    marks=("f6", "e4", "h7", "d3"),
                ),
                # every Black reply (gxf6, Bxf6, Kh8) allows mate in one: python-chess finds Qh7# as the
                # only mate after each; d20 mate -1 for all three
                Step(
                    uci="g7f6",
                    text=_e("14...gxf6. Bxf6 and Kh8 are no better: after each of them Qh7 is mate too.",
                            Check(fen=F_C1_3, good=("Qh7#",), points=(("Qh7#", 100),)),
                            Check(fen="r2q1rk1/2pb1pp1/2n1pb1p/p5N1/1p1P4/3QP3/PP1B1PPP/R3KB1R w KQ - 0 15",
                                  good=("Qh7#",), points=(("Qh7#", 100),)),
                            Check(fen="r2q1r1k/2pbbpp1/2n1pN1p/p5N1/1p1P4/3QP3/PP1B1PPP/R3KB1R w KQ - 1 15",
                                  good=("Qh7#",), points=(("Qh7#", 100),))),
                    role="reply",
                    marks=("f6",),
                ),
                # d20: Qh7# mate
                Step(
                    uci="d3h7",
                    text=_e("15.Qh7#. Now the queen stands next to the king, the knight on g5 protects her, she "
                            "covers g7 and h8, and f7 and f8 hold Black's own pawn and rook.",
                            Check(fen=F_C1_3, good=("Qh7#",), points=(("Qh7#", 100),))),
                    role="good",
                    marks=("h7", "g5", "g7", "h8", "f8"),
                ),
            ),
            try_from=(0,),
            source="lichess:Q1Qcd",
            goal=Goal(kind="mate", moves=2),
        ),
        LessonPosition(
            fen=F_C2,
            question="White to move. Qxh7+ is a queen next to the king, protected by the bishop on c2. Is it "
                     "mate? Count the king's squares after it.",
            steps=(
                # d20: Qxh7+ 100 (mate in 2); Rxe8+ 55
                Step(
                    uci="f5h7",
                    text=_e("20.Qxh7+ is not mate yet: f8 is free. But it is still the right check, because it "
                            "drives the king to f8, where you can count again. (20.Rxe8+ instead only trades a "
                            "pair of rooks: 100 points down to 55.)",
                            Check(fen=F_C2, good=("Qxh7+",), bad=("Rxe8+",),
                                  points=(("Qxh7+", 100), ("Rxe8+", 55)))),
                    role="good",
                    marks=("h7", "c2", "f8"),
                ),
                # forced: Kf8 is Black's only legal move
                Step(
                    uci="g8f8",
                    text=_c("20...Kf8, the only legal move."),
                    role="reply",
                    marks=("f8",),
                ),
                # d20: Qh8# mate
                Step(
                    uci="h7h8",
                    text=_e("21.Qh8#. Count: e8 is Black's own rook, f7 and g7 its own pawns, g8 is covered by the "
                            "queen, and e7 by the rook on e1 down the open file. The queen on h8 is not protected, "
                            "but the king cannot reach her and no black piece attacks h8.",
                            Check(fen=F_C2_3, good=("Qh8#",), points=(("Qh8#", 100),))),
                    role="good",
                    marks=("h8", "e7", "e1", "g8", "e8"),
                ),
            ),
            try_from=(0,),
            source="lichess:PmvqI",
            goal=Goal(kind="mate", moves=2),
        ),
        LessonPosition(
            fen=F_C3,
            question="Black to move (your game of Feb 7, 2023, move 20). Both your knights can give check. "
                     "Which one is mate?",
            steps=(
                # d20: Nf2# 100; Nhg3+ 72, Neg3+ 14
                Step(
                    uci="e4f2",
                    text=_e("20...Nf2#. The king's squares g1, g2 and h2 hold its own rook and pawns, a knight check "
                            "cannot be blocked, and nothing can take on f2. Both knight checks on g3 fail because "
                            "the knight can be taken there, by the h2 pawn or the knight on e2 (Nhg3+ 72, Neg3+ 14).",
                            Check(fen=F_C3, good=("Nf2#",), bad=("Nhg3+", "Neg3+"),
                                  points=(("Nf2#", 100), ("Nhg3+", 72), ("Neg3+", 14)), where="game 474490827")),
                    role="good",
                    marks=("f2", "g1", "g2", "h2", "g3"),
                ),
            ),
            try_from=(0,),
            source="own:" + G_C3,
            goal=Goal(kind="mate", moves=1),
        ),
    ),
)


# ---------------------------------------------------------------------------------------------
# Know: 7 rule, 8 applies, 6 why
# ---------------------------------------------------------------------------------------------

F_K_P01 = "r5k1/ppp4p/7B/n2q4/4b3/2Q1P3/PP3nPP/R4RK1 w - - 0 22"      # own, Feb 13 2023, move 22
F_K_P02 = "3k3r/Q4p1p/2P1p1pn/8/2PpP3/6P1/PP3PBP/RN2R1K1 w - - 0 20"  # own, Nov 21 2023, move 20
F_K_P03 = "1k3b1r/ppp2p2/4p1p1/4P2p/4pBn1/2P5/PPB2PPP/3R2K1 w - - 0 17"  # own, Jan 31 2025, move 17
F_K_P04 = "r6k/p6p/4b1pb/3q4/8/3B4/PPP2PPP/1K2Q2R b - - 4 26"          # own, Jan 29 2025, move 26
F_K_P05 = "r4k1r/p1pQ2pp/8/1q1B1p2/3P1b2/4P1P1/PP3P1P/R1B2RK1 w - - 1 18"  # own, Dec 13 2023, move 18
F_K_P06 = "1q6/5pkp/6pb/r4b2/3K4/8/1P2P1PP/3N1B1R b - - 1 27"          # own, Jan 29 2025, move 27
F_K_P07 = "4r1k1/pp3pb1/5n1p/8/P4p2/1PP5/3nrqPP/R1R4K b - - 1 25"      # own, Feb 2 2025, move 25
F_K_P08 = "3r2k1/R6p/6p1/8/BP4n1/6PK/P4r1P/3q4 b - - 0 29"             # own, Jan 24 2023, move 29

KNOW = (
    # --- rule ---
    KnowItem(
        id="mp-k01", type="rule", fen=None, checks=(), way="A",
        question="Which of these is the rule for finding a mate?",
        options=(
            _o("When their king has two free squares or fewer, count them and look for a check that covers them "
               "all and that nothing can take or block.",
               "This is the rule: count first, then test each check against the three ways out.", right=True),
            _o("Mate needs two heavy pieces working together, like the ladder.",
               "One queen and one piece protecting her is enough. That shape was 27 of your 72 missed mates in one."),
            _o("Look for mate only when you have several pieces near their king.",
               "Two pieces are often enough, and a long-range check can mate from across the board when the "
               "escape squares are already covered."),
            _o("Give every check you can; one of them will turn out to be mate.",
               "A check that is not mate often loses the checking piece or lets the king run. Count first, "
               "then give the check that covers everything."),
        ),
    ),
    KnowItem(
        id="mp-k02", type="rule", fen=None, checks=(), way="A",
        question="Your queen gives check from the square right next to their king. When is it mate?",
        options=(
            _o("When another piece protects her, no other enemy piece can take her, and the king's other squares "
               "are covered or blocked.",
               "Right: no capture (by the king or anything else), no block (she is adjacent), and no free square.",
               right=True),
            _o("Always: a king cannot escape a queen that close.",
               "If nothing protects her, the king simply takes her."),
            _o("Whenever she is protected, whatever else is on the board.",
               "Protection only stops the king. Another enemy piece may still take her, as the rook on e7 could "
               "have taken Qb7+ in your game of Dec 19, 2026."),
            _o("Only when she checks along the edge of the board.",
               "The queen next to the king mates in the middle of the board too, as Qb6# did against the "
               "king on a5 in Lesson B."),
        ),
    ),
    KnowItem(
        id="mp-k03", type="rule", fen=None, checks=(), way="A",
        question="When is a rook check along the back rank mate?",
        options=(
            _o("When the squares in front of the king are blocked by its own pawns or covered, and no piece can "
               "step in between or take the rook.",
               "Right: the pawns take away the squares in front, so only a block or a capture is left to rule out.",
               right=True),
            _o("Whenever the king is on its back rank.",
               "If one of the pawns in front has moved (h6 or g6), the king has a square and walks out."),
            _o("Only when you have two rooks or a rook and a queen.",
               "One rook is enough when the king's own pawns box it in and nothing can block or take."),
            _o("When the rook is protected.",
               "On the back rank the king usually cannot reach the rook anyway. What matters is whether another "
               "piece can take it or step in between."),
        ),
    ),
    KnowItem(
        id="mp-k04", type="rule", fen=None, checks=(), way="C",
        question="Their king has no free square, but it is not in check. It is your move. What does the rule tell you?",
        options=(
            _o("Look for a check that keeps every square covered. A move that is not check could leave them with "
               "no legal move, which is stalemate, a draw.",
               "Right: no squares is only half of mate. It also has to be check.", right=True),
            _o("Any move wins now, because the king cannot move.",
               "If they have no legal move and are not in check, the game is a draw by stalemate."),
            _o("Take material first; the king is trapped, so mate can wait.",
               "Taking can free a square or leave them with no legal move. Look for the check now, while the "
               "squares are covered."),
            _o("Bring your king closer before you give any check.",
               "That can be right when nothing mates yet, but first test your checks: a king with no squares is "
               "the moment a single check can end the game."),
        ),
    ),
    KnowItem(
        id="mp-k05", type="rule", fen=None, checks=(), way="B",
        question="When should you stop and count the enemy king's squares?",
        options=(
            _o("Whenever their king has two free squares or fewer, or your queen or rook can reach a square next "
               "to it.",
               "Right: those are the moments when one check can be mate.", right=True),
            _o("Only in the endgame, when few pieces are left.",
               "Mates come in the middlegame too: the h7 and back-rank patterns need nothing more than a castled "
               "king and one or two of your pieces."),
            _o("Only after they have castled.",
               "Kings that never castled are mated too, like the king on a5 in Lesson B."),
            _o("Only when you are ahead in material.",
               "Mate ends the game whatever the material, so it is worth looking for when you are behind too."),
        ),
    ),
    KnowItem(
        id="mp-k06", type="rule", fen=None, checks=(), way="A",
        question="A knight checks the king. When is it mate?",
        options=(
            _o("When every square next to the king is filled by its own pieces or covered, and nothing can take "
               "the knight.",
               "Right: a knight check cannot be blocked, so only the squares and a capture are left.", right=True),
            _o("When the knight is protected.",
               "A king can never take a knight that checks it (a knight is never next to the king it checks), "
               "so protection does not matter; what matters is whether any other piece can take it."),
            _o("Never: a knight cannot mate.",
               "The smothered mate is a knight check against a king boxed in by its own pieces."),
            _o("Whenever the king is in the corner.",
               "The corner helps, but the king's neighbours must still be filled or covered, and nothing may "
               "take the knight."),
        ),
    ),
    KnowItem(
        id="mp-k07", type="rule", fen=None, checks=(), way="C",
        question="Which three things must all fail for a check to be mate?",
        options=(
            _o("The king moving to a free square, taking the checking piece, and putting a piece in between.",
               "Right: these are the only three answers to a check.", right=True),
            _o("The king moving, and the king taking the checking piece.",
               "That forgets two things: another piece may take the checker, and a piece may block."),
            _o("The king moving, and the defender giving a check back.",
               "A check back is not an answer to check; a player in check must get out of it."),
            _o("The king being on the edge, and the checking piece being protected.",
               "The edge removes some squares, not all; and a protected checker can still be taken by another "
               "piece or blocked."),
        ),
    ),
    # --- applies (positions from the owner's games) ---
    KnowItem(
        id="mp-k08", type="applies", fen=F_K_P01, way="B",
        question="White to move (your game of Feb 13, 2023, move 22). You played Rxf2. What does the rule say here?",
        # d20: Qg7# 100; Qh8+ 10; Rxf2 100 (mate in 9 still)
        checks=(Check(fen=F_K_P01, good=("Qg7#",), bad=("Qh8+",), points=(("Qg7#", 100), ("Qh8+", 10)),
                      where="game 70019593543"),),
        options=(
            _o("Qg7#: the queen lands next to the king and the bishop on h6 protects her.",
               "Right: f7, f8 and h8 are covered by the queen, h7 is Black's own pawn, and the king cannot take "
               "her.", right=True),
            _o("Rxf2: take back the knight first; the attack will still be there.",
               "Qg7 is mate now. Taking back the knight is fine, but mate ends the game."),
            _o("Qh8+: a check in the corner.",
               "Nothing protects h8, so the king just takes the queen."),
            _o("There is no mate: the king takes a queen on g7.",
               "The bishop on h6 protects g7, so taking her would put the king in check."),
        ),
    ),
    KnowItem(
        id="mp-k09", type="applies", fen=F_K_P02, way="B",
        question="White to move (your game of Nov 21, 2023, move 20). You played Rd1. Is there a mate?",
        # d20: Qd7# 100; Qc7+ 99; Rd1 100 (mate in 6)
        checks=(Check(fen=F_K_P02, good=("Qd7#",), points=(("Qd7#", 100),), where="game 94335758605"),),
        options=(
            _o("Yes, Qd7#: the pawn on c6 protects the queen, and she covers c7, e7, c8 and e8.",
               "Right: the queen next to the king, protected by a pawn.", right=True),
            _o("Yes, Qc7+: the queen next to the king covers more squares from c7.",
               "Nothing protects c7, so the king takes her."),
            _o("No: a queen check on d7 is answered by Kxd7.",
               "The c6 pawn protects d7, so the king cannot take."),
            _o("No: first Rd1, to pin along the d-file.",
               "That was the game move; Qd7 was mate at once."),
        ),
    ),
    KnowItem(
        id="mp-k10", type="applies", fen=F_K_P03, way="B",
        question="White to move (your game of Jan 31, 2025, move 17). You played Bxe4. Count the black king's "
                 "squares. What does the rule say?",
        # d20: Rd8# 100; Bxe4 45
        checks=(Check(fen=F_K_P03, good=("Rd8#",), bad=("Bxe4",), points=(("Rd8#", 100), ("Bxe4", 45)),
                      where="game 122536438806"),),
        options=(
            _o("Rd8#: a7, b7 and c7 are Black's own pawns, the rook covers a8 and c8, and nothing can block or "
               "take it.",
               "Right: the back-rank mate.", right=True),
            _o("Bxe4: win back the pawn first.",
               "Rd8 is mate at once; after Bxe4 the chance was gone (100 points down to 45)."),
            _o("Rd8+ is not mate: the rook on h8 takes it.",
               "The bishop on f8 stands between h8 and d8."),
            _o("Rd8+ is not mate: the king escapes to a8.",
               "a8 is on the rook's line, so the king cannot go there."),
        ),
    ),
    KnowItem(
        id="mp-k11", type="applies", fen=F_K_P04, way="B",
        question="Black to move (your game of Jan 29, 2025, move 26). You played a5. What does the rule say?",
        # d20: Qxa2# 100; a5 86
        checks=(Check(fen=F_K_P04, good=("Qxa2#",), points=(("Qxa2#", 100),), where="game 122487097126"),),
        options=(
            _o("Qxa2#: the bishop on e6 protects the queen, she covers a1, and the bishop on h6 covers c1.",
               "Right: b2 and c2 are White's own pawns, so every square is gone.", right=True),
            _o("Qxa2+ is not mate: the king goes to c1.",
               "The bishop on h6 covers c1 along the long diagonal."),
            _o("Qxa2+ is not mate: the king takes the queen.",
               "The bishop on e6 protects a2."),
            _o("Push a5 first to open lines on the queenside.",
               "That was the game move; Qxa2 was mate at once."),
        ),
    ),
    KnowItem(
        id="mp-k12", type="applies", fen=F_K_P05, way="B",
        question="White to move (your game of Dec 13, 2023, move 18). You played Qxb5, taking the queen. "
                 "Was there something better?",
        # d20: Qf7# 100; Qxg7+ 53; Qe8+ 16; Qxb5 99
        checks=(Check(fen=F_K_P05, good=("Qf7#",), bad=("Qxg7+", "Qe8+"),
                      points=(("Qf7#", 100), ("Qxg7+", 53), ("Qe8+", 16)), where="game 96247419925"),),
        options=(
            _o("Yes, Qf7#: the bishop on d5 protects the queen next to the king, and she covers e7, e8 and g8.",
               "Right: g7 is Black's own pawn, so the king has nowhere to go.", right=True),
            _o("No: winning a whole queen is always the best move.",
               "Mate ends the game at once, so it beats any material."),
            _o("Yes, Qxg7+: take a pawn with check next to the king.",
               "Nothing protects g7, so the king takes the queen."),
            _o("Yes, Qe8+: a back-rank check.",
               "Nothing protects e8: the king or the rook on a8 takes the queen."),
        ),
    ),
    KnowItem(
        id="mp-k13", type="applies", fen=F_K_P06, way="B",
        question="Black to move (your game of Jan 29, 2025, move 27). The white king stands in the middle of the "
                 "board on d4. Count its free squares. What does the rule say?",
        # d20: Qb4# 100; Qxb2+ 82; Qe5+ 100 (mate in 3). Free squares before the move: c3 and c4.
        checks=(Check(fen=F_K_P06, good=("Qb4#",), bad=("Qxb2+",), points=(("Qb4#", 100), ("Qxb2+", 82)),
                      where="game 122489746712"),),
        options=(
            _o("It has two free squares, c3 and c4; Qb4# covers both, and nothing can take the queen.",
               "Right: the rook on a5 and the two bishops already cover the other six squares.", right=True),
            _o("Qe5+: the queen next to the king, protected by the rook.",
               "Protected, yes, but the king still has c4; it is check, not mate."),
            _o("Qxb2+: take a pawn with check.",
               "It is check, but the queen is not safe: the knight on d1 takes her, and the mate is gone "
               "(100 points down to 82)."),
            _o("There is no mate: a king in the middle always has a way out.",
               "Count first: six of its eight squares were already covered by your rook and bishops."),
        ),
    ),
    KnowItem(
        id="mp-k14", type="applies", fen=F_K_P07, way="B",
        question="Black to move (your game of Feb 2, 2025, move 25). You played Re1+. What does the rule say?",
        # d20: Qxg2# 100; Re1+ 100 (mate in 3)
        checks=(Check(fen=F_K_P07, good=("Qxg2#",), points=(("Qxg2#", 100),), where="game 122580034954"),),
        options=(
            _o("Qxg2#: the rook on e2 protects the queen, she covers g1, and h2 is White's own pawn.",
               "Right: the queen next to the king, protected.", right=True),
            _o("Re1+ is mate: a rook check on the back rank.",
               "The rook on c1 takes it."),
            _o("Qxg2+ is not mate: the king takes the queen.",
               "The rook on e2 protects g2."),
            _o("Qxg2+ is not mate: the king escapes to g1.",
               "The queen on g2 covers g1."),
        ),
    ),
    KnowItem(
        id="mp-k15", type="applies", fen=F_K_P08, way="B",
        question="Black to move (your game of Jan 24, 2023, move 29). You played Qh1. What does the rule say?",
        # d20: Rxh2# 100; Qh1 100 (mate in 6)
        checks=(Check(fen=F_K_P08, good=("Rxh2#",), points=(("Rxh2#", 100),), where="game 68286263789"),),
        options=(
            _o("Rxh2#: the knight on g4 protects the rook, the rook covers g2 and h4, g3 is White's own pawn, and "
               "the queen on d1 protects the knight.",
               "Right: a rook next to the king, protected.", right=True),
            _o("Qh1, threatening Qxh2 mate next move.",
               "That was the game move. Rxh2 was mate at once; Qh1 gave White a move."),
            _o("Rxh2+ is not mate: the king takes the knight on g4.",
               "The queen on d1 protects g4."),
            _o("Rxh2+ is not mate: the king takes the rook.",
               "The knight on g4 protects h2."),
        ),
    ),
    # --- why ---
    KnowItem(
        id="mp-k16", type="why", fen=None, checks=(), way="A",
        question="Why does a queen next to the king need a protector to give mate?",
        options=(
            _o("Without one the king just takes her; with one, taking her would put the king in check, which "
               "is not allowed.",
               "Right: a king may never move onto an attacked square.", right=True),
            _o("Because an unprotected queen can be pinned.",
               "Pins are not the point: the king itself takes an unprotected queen next to it."),
            _o("Because a protected queen covers more squares.",
               "The queen covers the same squares either way; the protector only stops the king from taking her."),
            _o("Because the rules say a queen cannot give mate alone.",
               "No such rule: Qh8# in Lesson C was given by a queen no other piece protected."),
        ),
    ),
    KnowItem(
        id="mp-k17", type="why", fen=None, checks=(), way="A",
        question="Why is the back rank dangerous for a castled king?",
        options=(
            _o("Its own unmoved pawns take away the squares in front of it, so a check along the back rank "
               "leaves it nowhere to go.",
               "Right: the pawns do the covering for the attacker.", right=True),
            _o("Because the king is far from the centre.",
               "Distance from the centre is not what mates it; the missing squares in front are."),
            _o("Because rooks are stronger on the back rank.",
               "A rook is just as strong on any open line; the back rank is dangerous for the king, not good "
               "for the rook."),
            _o("Because a castled king is not allowed to move after a check.",
               "There is no such rule; it simply has no free square."),
        ),
    ),
    KnowItem(
        id="mp-k18", type="why", fen=None, checks=(), way="C",
        question="Why is counting the king's squares quicker than calculating?",
        options=(
            _o("A mate in one has few candidates, your checks, and the count tells you at once which squares a "
               "check must cover.",
               "Right: you test a handful of checks against two or three squares instead of reading long lines.",
               right=True),
            _o("Because counting also finds every mate in two or three.",
               "It finds mates in one and shows which squares a longer attack must take away; deeper mates still "
               "need calculation."),
            _o("Because a king with two free squares is always mated.",
               "Often it is not; the count only tells you which check to look for."),
            _o("Because the opponent cannot see you counting.",
               "That is not why it works; it works because it shrinks the question."),
        ),
    ),
    KnowItem(
        id="mp-k19", type="why", fen=None, checks=(), way="B",
        question="Why does the queen on h7 (or h2) mate so often against a castled king?",
        options=(
            _o("On h7 she is next to the king; once a bishop or knight protects her, the king cannot take her, "
               "and its pawns and rook block most of its other squares.",
               "Right: the king's own pieces do half the work.", right=True),
            _o("Because h7 is always a weak square.",
               "h7 is only weak when your pieces attack it more than theirs defend it."),
            _o("Because the queen attacks the king from far away on h7.",
               "She is right next to the king; that is why no piece can block."),
            _o("Because a castled king cannot move after a check.",
               "It can, if a square is free; often f8 is free, as in Lesson C."),
        ),
    ),
    KnowItem(
        id="mp-k20", type="why", fen=None, checks=(), way="C",
        question="Your check is protected and next to the king. Why might it still not be mate?",
        options=(
            _o("Another enemy piece may take the checker, or the king may still have a free square the checker "
               "does not cover.",
               "Right: protection rules out only the king's capture.", right=True),
            _o("Because the king can always take a checking piece next to it.",
               "Not when the piece is protected."),
            _o("Because a check from next to the king can be blocked.",
               "There is no square in between, so it cannot be blocked."),
            _o("Because protected checks are mate only on the edge of the board.",
               "The edge is not needed: a queen next to the king, protected, mates in the middle of the "
               "board too, as Qb6# did in Lesson B."),
        ),
    ),
    KnowItem(
        id="mp-k21", type="why", fen=None, checks=(), way="A",
        question="Why can a knight check never be blocked?",
        options=(
            _o("A knight jumps: there is no square between it and the king for a piece to step into.",
               "Right: so against a knight check only a king move or a capture helps.", right=True),
            _o("Because knights are always protected by pawns.",
               "Often they are not, and protection has nothing to do with blocking."),
            _o("Because a knight check is always a double attack.",
               "A knight check can attack only the king."),
            _o("Because the rules forbid blocking a knight.",
               "No rule is needed: there is simply no square between."),
        ),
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
    # d20: Kxg7 loses 50 for White (best Qxb8+, 50 -> 0).
    #   29... Qf6#; owner moves are the engine's best, replies best; proof: checkmate on owner move 1.
    ExplainItem(
        id="mp-e01",
        fen_before="Bn2k1nr/p1p3p1/6K1/8/6p1/1Q6/5q1p/8 w k - 0 29",
        bad_uci="g6g7",
        line=("f2f6",),
        goal=Goal(kind="mate", moves=1),
        max_moves=2,
        source="own:https://www.chess.com/game/live/171842226756",
        side_note="You play Black here: your opponent's side in your game of Jul 20, 2026.",
    ),
    # d20: Ke5 loses 96 for Black (best gxf5, 96 -> 0).
    #   28. Nd7#; owner moves are the engine's best, replies best; proof: checkmate on owner move 1.
    ExplainItem(
        id="mp-e02",
        fen_before="r3r3/1p6/3pkNp1/q1pn1PP1/4p3/4P3/P6P/5RK1 b - - 0 27",
        bad_uci="e6e5",
        line=("f6d7",),
        goal=Goal(kind="mate", moves=1),
        max_moves=2,
        source="own:https://www.chess.com/game/live/122517514328",
        side_note="You play White here: your opponent's side in your game of Jan 30, 2025.",
    ),
    # d20: Kd8 loses 38 for Black (best Kf6, 38 -> 0).
    #   24. Nc6#; owner moves are the engine's best, replies best; proof: checkmate on owner move 1.
    ExplainItem(
        id="mp-e03",
        fen_before="1N2r3/pQ2k2p/6p1/4p3/8/3P4/PPP1KP1P/q7 b - - 0 23",
        bad_uci="e7d8",
        line=("b8c6",),
        goal=Goal(kind="mate", moves=1),
        max_moves=2,
        source="own:https://www.chess.com/game/live/122380586836",
        side_note="You play White here: your opponent's side in your game of Jan 24, 2025.",
    ),
    # d20: Nd7 loses 99 for White (best Ra7+, 100 -> 0).
    #   27... Qxh2#; owner moves are the engine's best, replies best; proof: checkmate on owner move 1.
    ExplainItem(
        id="mp-e04",
        fen_before="Q7/5kp1/1rp1p2p/2NpPp1q/1P1P2n1/6P1/1P3PBP/R4RK1 w - - 3 27",
        bad_uci="c5d7",
        line=("h5h2",),
        goal=Goal(kind="mate", moves=1),
        max_moves=2,
        source="own:https://www.chess.com/game/live/94336944513",
        side_note="You play Black here: your opponent's side in your game of Nov 21, 2023.",
    ),
    # d20: R1g5 loses 99 for White (best Rxg7+, 100 -> 0).
    #   30... Qd1#; owner moves are the engine's best, replies best; proof: checkmate on owner move 1.
    ExplainItem(
        id="mp-e05",
        fen_before="3r4/p3bkp1/2p3R1/3pQ2r/8/1KP2q2/PP6/6R1 w - - 1 30",
        bad_uci="g1g5",
        line=("f3d1",),
        goal=Goal(kind="mate", moves=1),
        max_moves=2,
        source="own:https://www.chess.com/game/live/68042114641",
        side_note="You play Black here: your opponent's side in your game of Jan 21, 2023.",
    ),
    # d20: Bg5 loses 99 for White (best Qxd7+, 100 -> 0).
    #   23... Bxg2#; owner moves are the engine's best, replies best; proof: checkmate on owner move 1.
    ExplainItem(
        id="mp-e06",
        fen_before="5b1r/p1Np1kp1/4p3/2R2p1p/1p3BnP/1P2PN2/P4qP1/3Q1b1K w - - 2 23",
        bad_uci="f4g5",
        line=("f1g2",),
        goal=Goal(kind="mate", moves=1),
        max_moves=2,
        source="own:https://www.chess.com/game/live/67931004617",
        side_note="You play Black here: your opponent's side in your game of Jan 19, 2023.",
    ),
    # d20: dxe6 loses 82 for White (best Qa4+, 83 -> 0).
    #   17... Rxh2+ 18. Kxh2 Qg2#; owner moves are the engine's best, replies best; proof: checkmate on owner move 2.
    ExplainItem(
        id="mp-e07",
        fen_before="rn2k3/ppp4p/4b3/3PN1q1/5n2/8/PP2PPrP/R1BQ1R1K w q - 0 17",
        bad_uci="d5e6",
        line=("g2h2", "h1h2", "g5g2"),
        goal=Goal(kind="mate", moves=2),
        max_moves=3,
        source="own:https://www.chess.com/game/live/122380473268",
        side_note="You play Black here: your opponent's side in your game of Jan 24, 2025.",
    ),
    # d20: Rxe2 loses 34 for Black (best Kf8, 34 -> 0).
    #   20. Rd8+ Re8 21. Rxe8#; owner moves are the engine's best, replies best; proof: checkmate on owner move 2.
    ExplainItem(
        id="mp-e08",
        fen_before="1rb1r1k1/pp3ppp/8/8/2pR1P2/2P3PP/P1P1P1B1/2K4R b - - 3 19",
        bad_uci="e8e2",
        line=("d4d8", "e2e8", "d8e8"),
        goal=Goal(kind="mate", moves=2),
        max_moves=3,
        source="lichess:sgTJ2",
        side_note="You play White here. This position is from a Lichess game, not one of yours.",
    ),
    # d20: Nd7 loses 81 for White (best Nf3, 81 -> 0).
    #   31... Re1+ 32. Rxe1 Rxe1#; owner moves are the engine's best, replies best; proof: checkmate on owner move 2.
    ExplainItem(
        id="mp-e09",
        fen_before="4r1k1/pp4p1/4r2p/2BpN2n/P7/2P5/2B2PPP/R5K1 w - - 3 31",
        bad_uci="e5d7",
        line=("e6e1", "a1e1", "e8e1"),
        goal=Goal(kind="mate", moves=2),
        max_moves=3,
        source="lichess:zw2AG",
        side_note="You play Black here. This position is from a Lichess game, not one of yours.",
    ),
    # d20: Nh2 loses 50 for White (best Bh2, 51 -> 0).
    #   18... Ng3#; owner moves are the engine's best, replies best; proof: checkmate on owner move 1.
    ExplainItem(
        id="mp-e10",
        fen_before="3rr1k1/1b3pbp/1qnpp1p1/p1p4n/1p2PP2/2PP1N1P/PP1NB1P1/1R1Q1RBK w - - 2 18",
        bad_uci="f3h2",
        line=("h5g3",),
        goal=Goal(kind="mate", moves=1),
        max_moves=2,
        source="lichess:YVqnR",
        side_note="You play Black here. This position is from a Lichess game, not one of yours.",
    ),
    # d20: Kh4 loses 42 for White (best Kf3, 42 -> 0).
    #   53... Rh1#; owner moves are the engine's best, replies best; proof: checkmate on owner move 1.
    ExplainItem(
        id="mp-e11",
        fen_before="8/1p4k1/2p5/p1P4P/P2PnRP1/6K1/1P6/4r3 w - - 3 53",
        bad_uci="g3h4",
        line=("e1h1",),
        goal=Goal(kind="mate", moves=1),
        max_moves=2,
        source="lichess:qEawx",
        side_note="You play Black here. This position is from a Lichess game, not one of yours.",
    ),
    # d20: Rxf2 loses 67 for White (best Kh1, 67 -> 0).
    #   18... Qe1+ 19. Rf1 Rxf1#; owner moves are the engine's best, replies best; proof: checkmate on owner move 2.
    ExplainItem(
        id="mp-e12",
        fen_before="r4r1k/pp1Q2pp/8/q7/8/8/PPP2bPP/RNB2RK1 w - - 0 18",
        bad_uci="f1f2",
        line=("a5e1", "f2f1", "f8f1"),
        goal=Goal(kind="mate", moves=2),
        max_moves=3,
        source="lichess:ICNeL",
        side_note="You play Black here. This position is from a Lichess game, not one of yours.",
    ),
    # d20: Kf1 loses 44 for White (best Rc1, 44 -> 0).
    #   28... Rxe1+ 29. Kxe1 Rd1#; owner moves are the engine's best, replies best; proof: checkmate on owner move 2.
    ExplainItem(
        id="mp-e13",
        fen_before="3r2k1/5pbp/2N1p1p1/4P3/1p6/1Pn4P/P1R2PPB/3rR1K1 w - - 3 28",
        bad_uci="g1f1",
        line=("d1e1", "f1e1", "d8d1"),
        goal=Goal(kind="mate", moves=2),
        max_moves=3,
        source="lichess:Soj8P",
        side_note="You play Black here. This position is from a Lichess game, not one of yours.",
    ),
    # d20: Rcxc2 loses 42 for White (best Kf1, 42 -> 0).
    #   29... Rd1+ 30. Re1 Rxe1#; owner moves are the engine's best, replies best; proof: checkmate on owner move 2.
    ExplainItem(
        id="mp-e14",
        fen_before="2r3k1/p4ppp/p7/3r4/8/1P6/P1p1RPPP/2R3K1 w - - 0 29",
        bad_uci="c1c2",
        line=("d5d1", "e2e1", "d1e1"),
        goal=Goal(kind="mate", moves=2),
        max_moves=3,
        source="lichess:qzMLJ",
        side_note="You play Black here. This position is from a Lichess game, not one of yours.",
    ),
    # d20: cxd3 loses 49 for White (best Qxe8+, 49 -> 0).
    #   26... Qe1+ 27. Rxe1 Rxe1#; owner moves are the engine's best, replies best; proof: checkmate on owner move 2.
    ExplainItem(
        id="mp-e15",
        fen_before="4r2k/5Qpp/p7/8/8/3rq3/PPP2NPP/R5K1 w - - 0 26",
        bad_uci="c2d3",
        line=("e3e1", "a1e1", "e8e1"),
        goal=Goal(kind="mate", moves=2),
        max_moves=3,
        source="lichess:HxwtW",
        side_note="You play Black here. This position is from a Lichess game, not one of yours.",
    ),
    # d20: Qc2 loses 75 for White (best Qf2, 76 -> 0).
    #   23... Ng3#; owner moves are the engine's best, replies best; proof: checkmate on owner move 1.
    ExplainItem(
        id="mp-e16",
        fen_before="1kr4r/pp3p2/4p2n/2NpPn1p/1P3Ppq/P2B4/3Q2PP/R4RBK w - - 5 23",
        bad_uci="d2c2",
        line=("f5g3",),
        goal=Goal(kind="mate", moves=1),
        max_moves=2,
        source="lichess:27cr8",
        side_note="You play Black here. This position is from a Lichess game, not one of yours.",
    ),
    # d20: Qxd3 loses 62 for White (best Nxh8, 63 -> 0).
    #   14... Qxc1+ 15. Qf1 Qxf1#; owner moves are the engine's best, replies best; proof: checkmate on owner move 2.
    ExplainItem(
        id="mp-e17",
        fen_before="2k2bnr/pp2pNpp/5p2/2q5/5P2/3r4/PP1P2PP/RNB2Q1K w - - 2 14",
        bad_uci="f1d3",
        line=("c5c1", "d3f1", "c1f1"),
        goal=Goal(kind="mate", moves=2),
        max_moves=3,
        source="lichess:cKyzQ",
        side_note="You play Black here: a position from a Lichess puzzle.",
    ),
    # d20: Rg8 loses 44 for Black (best Rc7, 45 -> 0).
    #   28. Qxh7+ Kxh7 29. Rh4+ Qh5 30. Rxh5#; owner moves are the engine's best, replies best; proof: checkmate on owner move 3.
    ExplainItem(
        id="mp-e18",
        fen_before="r6k/4rqpp/5p2/1p1p1P2/p1pPpR2/P1P1P2Q/1P4PP/5RK1 b - - 4 27",
        bad_uci="a8g8",
        line=("h3h7", "h8h7", "f4h4", "f7h5", "h4h5"),
        goal=Goal(kind="mate", moves=3),
        max_moves=4,
        source="lichess:8jrJL",
        side_note="You play White here: a position from a Lichess puzzle.",
    ),
    # d20: Nxf4 loses 36 for Black (best Rfe8, 36 -> 0).
    #   16. Ne7+ Bxe7 17. Qxh7#; owner moves are the engine's best, replies best; proof: checkmate on owner move 2.
    ExplainItem(
        id="mp-e19",
        fen_before="r4rk1/3q1ppp/p3b1n1/1pbp1N1Q/5N2/3BP3/PPP2PPP/R4RK1 b - - 0 15",
        bad_uci="g6f4",
        line=("f5e7", "c5e7", "h5h7"),
        goal=Goal(kind="mate", moves=2),
        max_moves=3,
        source="lichess:Swycb",
        side_note="You play White here: a position from a Lichess puzzle.",
    ),
    # d20: gxh6 loses 34 for White (best b3, 35 -> 0).
    #   27... Qa2+ 28. Kc1 Qa1#; owner moves are the engine's best, replies best; proof: checkmate on owner move 2.
    ExplainItem(
        id="mp-e20",
        fen_before="2r4k/5bp1/5p1p/pp2p1P1/2q4P/P7/1PPQ4/1K1RN3 w - - 1 27",
        bad_uci="g5h6",
        line=("c4a2", "b1c1", "a2a1"),
        goal=Goal(kind="mate", moves=2),
        max_moves=3,
        source="lichess:w832C",
        side_note="You play Black here: a position from a Lichess puzzle.",
    ),
    # d20: Kd1 loses 78 for White (best Kb1, 79 -> 0).
    #   35... Nc3+ 36. Ke1 Qc1#; owner moves are the engine's best, replies best; proof: checkmate on owner move 2.
    ExplainItem(
        id="mp-e21",
        fen_before="2r5/5Q2/2p1R1pk/p2n2qp/3P4/P7/2P2PPP/2K4R w - - 3 35",
        bad_uci="c1d1",
        line=("d5c3", "d1e1", "g5c1"),
        goal=Goal(kind="mate", moves=2),
        max_moves=3,
        source="lichess:dDxfI",
        side_note="You play Black here: a position from a Lichess puzzle.",
    ),
    # d20: Kh7 loses 68 for Black (best Qc7, 69 -> 0).
    #   27. Qg6+ Kh8 28. Qxg7#; owner moves are the engine's best, replies best; proof: checkmate on owner move 2.
    ExplainItem(
        id="mp-e22",
        fen_before="r4rk1/6p1/2q2p1p/p1p4Q/P1P5/6RP/1P6/2R3K1 b - - 1 26",
        bad_uci="g8h7",
        line=("h5g6", "h7h8", "g6g7"),
        goal=Goal(kind="mate", moves=2),
        max_moves=3,
        source="lichess:sqkhw",
        side_note="You play White here: a position from a Lichess puzzle.",
    ),
    # d20: Qc8 loses 89 for Black (best Ne8, 89 -> 0).
    #   34. Qxc8+ Rxc8 35. Rxc8+ Ne8 36. Rxe8#; owner moves are the engine's best, replies best; proof: checkmate on owner move 3.
    ExplainItem(
        id="mp-e23",
        fen_before="1Q4k1/5ppp/p1q1pn2/3p4/2r5/4PP2/6PP/2R3K1 b - - 1 33",
        bad_uci="c6c8",
        line=("b8c8", "c4c8", "c1c8", "f6e8", "c8e8"),
        goal=Goal(kind="mate", moves=3),
        max_moves=4,
        source="lichess:XaOn7",
        side_note="You play White here: a position from a Lichess puzzle.",
    ),
    # d20: g5 loses 77 for White (best Kf1, 77 -> 0).
    #   58... Ra1+ 59. Rb1 Rxb1#; owner moves are the engine's best, replies best; proof: checkmate on owner move 2.
    ExplainItem(
        id="mp-e24",
        fen_before="8/8/7P/8/6P1/1R3Pk1/r7/6K1 w - - 3 58",
        bad_uci="g4g5",
        line=("a2a1", "b3b1", "a1b1"),
        goal=Goal(kind="mate", moves=2),
        max_moves=3,
        source="lichess:xWr0X",
        side_note="You play Black here: a position from a Lichess puzzle.",
    ),
    # d20: Kxh7 loses 50 for Black (best f6, 50 -> 0).
    #   24. Rh1+ Kg8 25. Rh8#; owner moves are the engine's best, replies best; proof: checkmate on owner move 2.
    ExplainItem(
        id="mp-e25",
        fen_before="4rrk1/pb3p1R/2q3p1/3p1p2/3Q4/6P1/PPP2PK1/R7 b - - 0 23",
        bad_uci="g8h7",
        line=("a1h1", "h7g8", "h1h8"),
        goal=Goal(kind="mate", moves=2),
        max_moves=3,
        source="lichess:SiK8Q",
        side_note="You play White here: a position from a Lichess puzzle.",
    ),
    # d20: Kf1 loses 50 for White (best Kg1, 51 -> 0).
    #   23... Qh3+ 24. Kg1 Qg2#; owner moves are the engine's best, replies best; proof: checkmate on owner move 2.
    ExplainItem(
        id="mp-e26",
        fen_before="r7/pp2rp1k/2p3p1/3pP3/5nq1/2P3N1/PP1QBPK1/R3R3 w - - 2 23",
        bad_uci="g2f1",
        line=("g4h3", "f1g1", "h3g2"),
        goal=Goal(kind="mate", moves=2),
        max_moves=3,
        source="lichess:ceeyy",
        side_note="You play Black here: a position from a Lichess puzzle.",
    ),
)


IDEA = Idea(
    key="mating_patterns",
    number=3,
    title="Mating patterns",
    rule=RULE,
    why=WHY,
    applies=APPLIES,
    not_applies=NOT_APPLIES,
    lessons=(LESSON_A, LESSON_B, LESSON_C),
    know=KNOW,
    explain=EXPLAIN,
    spot_file="mating_patterns.json",
    habit=HABIT,
    review=REVIEWS["mating_patterns"],
)
