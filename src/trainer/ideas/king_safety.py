"""Idea 5, king safety: the fixed lesson content (written 2026-12-20, before shipping).

The format is the one in docs/superpowers/specs/2026-12-20-idea-mastery-design.md ("Content format").
Every sentence that states a fact about a position is a Claim with a label from openings_cards.LABELS:
"engine" (carries its Checks), "measured" (counted in the owner's games, see the brief), or "coach"
(teaching advice, shown as advice and never as fact).

Engine numbers in the comments and in Check.points are win chance times 100 for the side to move,
Stockfish 16. Lesson steps were searched at depth 16 and 18; Check points, Know options and the bad
moves of Explain items at depth 20 (bad moves also at depth 18); Explain lines were built at depth 18
(each move re-searched) and the proof was replayed at depth 16 the way the server judges it.
The scripts are in /tmp/claude-1000/s/897928992337/scratchpad/mastery/5/ (eng.py, survey.py,
esurvey.py, steps2.py, opts.py, mpv.py, verify.py).

Sources: "own:<url>" positions are from the owner's Chess.com games (candidates from the brief,
/tmp/claude-1000/s/897928992337/scratchpad/mastery/ideas-brief.md); "lichess:<id>" positions are
Lichess puzzles (CC0, see puzzles/CREDITS.md) taken from the engine-checked pool, none of them in a
Spot file; "constructed" positions are standard opening lines.

The adversarial ChatGPT review is recorded in reviews.py; an idea without one is not shown.
"""

from src.trainer.ideas import ExplainItem, Goal, Idea, KnowItem, Lesson, LessonPosition, Option, Step
from src.trainer.openings_cards import Check, Claim
from src.trainer.ideas.reviews import REVIEWS

RULE = Claim(
    "Castle early and keep the pawns in front of your king. Before you move one of those pawns, or move a piece that guards your king, ask which line or square it opens to your king and whether an enemy piece can use it next move.",
    "coach",
)

WHY = (
    Claim(
        "Checkmate needs only the squares next to the king. Behind three unmoved pawns those squares are few, so the attacker needs a way in: an open file or diagonal, a square that only the king guards (f7 or f2 before castling; h7, h2, g7 or g2 after castling short), or the back rank.",
        "coach",
    ),
    Claim(
        "A pawn never moves backwards. The squares it stops guarding when it moves are never guarded by that pawn again; only a piece can take over the job, and that costs moves. So a pawn move next to your king cannot be taken back.",
        "coach",
    ),
    Claim(
        "The king defends the squares next to it, but it may never take a protected piece. So a square next to your king that two enemy pieces attack and only the king defends is lost: the first attacker lands there and the second protects it.",
        "coach",
    ),
    Claim(
        "A piece next to your king can defend by standing in the way. A knight or bishop that blocks a line to your king is a defender even when it guards nothing, and moving it opens the line.",
        "coach",
    ),
    Claim(
        "While the centre is closed, a king on e1 or e8 is fine. When centre pawns are traded, the e-file and the diagonals to e1 and e8 open, and a king still there has no pawns in front of it on those lines. Castling puts it behind pawns that have not moved.",
        "coach",
    ),
    Claim(
        "The same unmoved pawns that cover a castled king also wall it in. If an enemy rook or queen can reach your back rank with check, the king has no square; one pawn move such as h3 (or ...h6), made at a quiet moment, gives it one.",
        "coach",
    ),
    Claim(
        "In your 241 games, castling by move 10 scored 0.53, castling later 0.54 and never castling 0.50, so when you castled mattered little. But 26 of the 33 times you were checkmated came after you had castled: the mates came through the cover.",
        "measured",
    ),
    Claim(
        "33 of your big mistakes allowed a forced mate. At least 8 of them, by move 15, were a pawn move or a defender leaving that allowed mate in one, such as 9.f4 and then 9...Qxh2#.",
        "measured",
    ),
)

APPLIES = (
    "From the opening on, whenever you think about a pawn move on the side where your king is (the f-, g- and "
    "h-pawns after castling short, the a-, b- and c-pawns after castling long, the f-pawn before castling), a move "
    "that takes a piece away from your king, or a capture that pulls one of those pawns away. Most urgent when the "
    "enemy queen is near your king together with a bishop, knight or rook."
)

NOT_APPLIES = (
    "Not every pawn move next to the king is wrong: h3 (or ...h6) that chases a piece from g4 (g5), or that gives "
    "the king a square against back-rank checks, is often the best move, because it opens nothing an enemy piece "
    "can use now. Pawn moves away from your king belong to pawn breaks (idea 7). With the queens off and few pieces "
    "left, the king should come out and help (converting, idea 4)."
)

LESSONS = (
    Lesson(
        way="A",
        title="The squares only your king guards",
        angle="Rule first: the rule, then three positions where it decides the game.",
        intro=(
            Claim(
                "Look in three places: f7 (or f2) before you castle, the line a pawn move next to your king opens, and your back rank after you castle.",
                "coach",
            ),
            Claim(
                "For each square next to your king, count the enemy pieces that attack it and your pieces that defend it. The king counts as a defender, but it can never take a protected piece, so two attackers against the king alone is already too many.",
                "coach",
            ),
        ),
        positions=(
            # Two Knights Defence, 1.e4 e5 2.Nf3 Nc6 3.Bc4 Nf6 4.Ng5. Steps checked at depth 16 and 18 (scratchpad mastery/5/steps1.json).
            LessonPosition(
                fen="r1bqkb1r/pppp1ppp/2n2n2/4p1N1/2B1P3/8/PPPP1PPP/RNBQK2R b KQkq - 5 4",
                question="Black to move. White's knight on g5 and bishop on c4 both attack f7. Who defends f7?",
                steps=(
                    Step(
                        uci="h7h6",  # h6; depth 18: best 49, this move 13 (for the side moving)
                        text=Claim(
                            "4...h6? attacks the knight but does nothing for f7: f7 is still attacked twice and defended once, by the king. It gives away 35 points of winning chance. 4...d5, the best move (49), puts a pawn on the bishop's line c4-d5-e6-f7, so f7 is attacked only once.",
                            "engine",
                            checks=(
                                Check(fen="r1bqkb1r/pppp1ppp/2n2n2/4p1N1/2B1P3/8/PPPP1PPP/RNBQK2R b KQkq - 5 4", good=("d5",), bad=("h6",), points=(("d5", 49), ("h6", 14)), where="line"),
                            ),
                        ),
                        role="bad",
                        marks=("f7", "g5", "c4"),
                    ),
                    Step(
                        uci="g5f7",  # Nxf7; depth 18: best 87, this move 87 (for the side moving)
                        text=Claim(
                            "5.Nxf7. The king cannot take back, because the bishop on c4 protects the knight. The knight now attacks the queen on d8 and the rook on h8 at the same time.",
                            "engine",
                            checks=(
                                Check(fen="r1bqkb1r/pppp1pp1/2n2n1p/4p1N1/2B1P3/8/PPPP1PPP/RNBQK2R w KQkq - 0 5", good=("Nxf7",), bad=(), points=(("Nxf7", 88),), where="line"),
                            ),
                        ),
                        role="good",
                        marks=("f7", "d8", "h8"),
                    ),
                    Step(
                        uci="d8e7",  # Qe7; depth 18: best 13, this move 13 (for the side moving)
                        text=Claim(
                            "5...Qe7 saves the queen (the best defence). The rook on h8 cannot be saved.",
                            "engine",
                            checks=(
                                Check(fen="r1bqkb1r/pppp1Np1/2n2n1p/4p3/2B1P3/8/PPPP1PPP/RNBQK2R b KQkq - 0 5", good=("Qe7",), bad=(), points=(("Qe7", 14),), where="line"),
                            ),
                        ),
                        role="reply",
                        marks=("h8",),
                    ),
                    Step(
                        uci="f7h8",  # Nxh8; depth 18: best 88, this move 87 (for the side moving)
                        text=Claim(
                            "6.Nxh8. White has taken a pawn and a rook. The knight on h8 may still be trapped later, but White stays far ahead: 87 points of winning chance. All of it came from one square with two attackers and one defender.",
                            "engine",
                            checks=(
                                Check(fen="r1b1kb1r/ppppqNp1/2n2n1p/4p3/2B1P3/8/PPPP1PPP/RNBQK2R w KQkq - 1 6", good=("Nxh8",), bad=(), points=(("Nxh8", 87),), where="line"),
                            ),
                        ),
                        role="good",
                        marks=("h8",),
                    ),
                ),
                try_from=(0,),
                source="constructed",
                goal=None,
            ),
            # Fool's mate, 1.f3 e5 2.g4?? Qh4#. Depth 18: 2.g4 loses 0.432.
            LessonPosition(
                fen="rnbqkbnr/pppp1ppp/8/4p3/8/5P2/PPPPP1PP/RNBQKBNR w KQkq - 0 2",
                question="White to move. White has already played f3, a pawn move next to the king. What would a second one, g4, open?",
                steps=(
                    Step(
                        uci="g2g4",  # g4; depth 18: best 44, this move 0 (for the side moving)
                        text=Claim(
                            "2.g4?? is a second pawn move next to the king. With f3 and g4 played, the diagonal h4-g3-f2-e1 is empty, and no white piece can reach g3 or f2 to block it. It loses 44 points; 2.Nc3 (44) or 2.e4 (43) keep the game level.",
                            "engine",
                            checks=(
                                Check(fen="rnbqkbnr/pppp1ppp/8/4p3/8/5P2/PPPPP1PP/RNBQKBNR w KQkq - 0 2", good=("Nc3", "e4"), bad=("g4",), points=(("Nc3", 44), ("e4", 43), ("g4", 0)), where="line"),
                            ),
                        ),
                        role="bad",
                        marks=("h4", "g3", "f2", "e1"),
                    ),
                    Step(
                        uci="d8h4",  # Qh4#; depth 18: best 100, this move 100 (for the side moving)
                        text=Claim(
                            "2...Qh4#. The queen checks down the open diagonal. The king cannot step to f2 (the queen covers it), and d1, d2, e2 and f1 hold its own pieces. Two pawn moves were enough to lose the game.",
                            "engine",
                            checks=(
                                Check(fen="rnbqkbnr/pppp1ppp/8/4p3/6P1/5P2/PPPPP2P/RNBQKBNR b KQkq - 0 2", good=("Qh4#",), bad=(), points=(("Qh4#", 100),), where="line"),
                            ),
                        ),
                        role="good",
                        marks=("h4", "e1"),
                    ),
                ),
                try_from=(0,),
                source="constructed",
                goal=Goal(kind="mate", moves=1),
            ),
            # Lichess puzzle t0UyP (CC0), position before the blunder. Back rank. Depth 20: Qb7 0.51, h6 0.50, g6 0.50, Rc8 0.128.
            LessonPosition(
                fen="5rk1/p3qppp/1p1np3/8/3P4/P3PN2/2Q2PPP/2R3K1 b - - 4 21",
                question="Black to move. Your king on g8 sits behind unmoved pawns on f7, g7 and h7. If a white rook or queen reached your back rank with check, where could the king go?",
                steps=(
                    Step(
                        uci="f8c8",  # Rc8; depth 18: best 51, this move 13 (for the side moving)
                        text=Claim(
                            "21...Rc8? looks natural: it meets White's rook on the open c-file. But the king has no square at all, because f7, g7 and h7 hold its own pawns. It loses 38 points. 21...h6 (51), 21...Qb7 (50) and 21...g6 (50) all hold; h6 and g6 give the king a square.",
                            "engine",
                            checks=(
                                Check(fen="5rk1/p3qppp/1p1np3/8/3P4/P3PN2/2Q2PPP/2R3K1 b - - 4 21", good=("Qb7", "h6", "g6"), bad=("Rc8",), points=(("Qb7", 50), ("h6", 51), ("g6", 50), ("Rc8", 13)), where="line"),
                            ),
                        ),
                        role="bad",
                        marks=("f7", "g7", "h7", "c8"),
                    ),
                    Step(
                        uci="c2c8",  # Qxc8+; depth 18: best 87, this move 87 (for the side moving)
                        text=Claim(
                            "22.Qxc8+ gives the queen for the rook, with check.",
                            "engine",
                            checks=(
                                Check(fen="2r3k1/p3qppp/1p1np3/8/3P4/P3PN2/2Q2PPP/2R3K1 w - - 5 22", good=("Qxc8+",), bad=(), points=(("Qxc8+", 87),), where="line"),
                            ),
                        ),
                        role="good",
                        marks=("c8",),
                    ),
                    Step(
                        uci="d6c8",  # Nxc8; depth 18: best 13, this move 13 (for the side moving)
                        text=Claim(
                            "22...Nxc8 is the best defence.",
                            "engine",
                            checks=(
                                Check(fen="2Q3k1/p3qppp/1p1np3/8/3P4/P3PN2/5PPP/2R3K1 b - - 0 22", good=("Nxc8",), bad=(), points=(("Nxc8", 13),), where="line"),
                            ),
                        ),
                        role="reply",
                        marks=(),
                    ),
                    Step(
                        uci="c1c8",  # Rxc8+; depth 18: best 87, this move 87 (for the side moving)
                        text=Claim(
                            "23.Rxc8+. The rook checks on the back rank, and the king still has no square.",
                            "engine",
                            checks=(
                                Check(fen="2n3k1/p3qppp/1p2p3/8/3P4/P3PN2/5PPP/2R3K1 w - - 0 23", good=("Rxc8+",), bad=(), points=(("Rxc8+", 87),), where="line"),
                            ),
                        ),
                        role="good",
                        marks=("c8", "g8"),
                    ),
                    Step(
                        uci="e7f8",  # Qf8; depth 18: best 13, this move 13 (for the side moving)
                        text=Claim(
                            "23...Qf8 blocks (the best defence). The queen is now pinned in front of the king.",
                            "engine",
                            checks=(
                                Check(fen="2R3k1/p3qppp/1p2p3/8/3P4/P3PN2/5PPP/6K1 b - - 0 23", good=("Qf8",), bad=(), points=(("Qf8", 13),), where="line"),
                            ),
                        ),
                        role="reply",
                        marks=("f8",),
                    ),
                    Step(
                        uci="c8f8",  # Rxf8+; depth 18: best 87, this move 87 (for the side moving)
                        text=Claim(
                            "24.Rxf8+ takes the queen.",
                            "engine",
                            checks=(
                                Check(fen="2R2qk1/p4ppp/1p2p3/8/3P4/P3PN2/5PPP/6K1 w - - 1 24", good=("Rxf8+",), bad=(), points=(("Rxf8+", 87),), where="line"),
                            ),
                        ),
                        role="good",
                        marks=("f8",),
                    ),
                    Step(
                        uci="g8f8",  # Kxf8; depth 18: best 13, this move 13 (for the side moving)
                        text=Claim(
                            "24...Kxf8. White gave the queen and a rook and got back a rook, a knight and the queen: White is a knight up, 87 points of winning chance. The pawns that covered the king are the pawns that trapped it.",
                            "engine",
                            checks=(
                                Check(fen="5Rk1/p4ppp/1p2p3/8/3P4/P3PN2/5PPP/6K1 b - - 0 24", good=("Kxf8",), bad=(), points=(("Kxf8", 13),), where="line"),
                            ),
                        ),
                        role="reply",
                        marks=(),
                    ),
                ),
                try_from=(0,),
                source="lichess:t0UyP",
                goal=None,
            ),
        ),
    ),
    Lesson(
        way="B",
        title="Your own games",
        angle="Your games: you played this, it allowed that, and here is what the rule says.",
        intro=(
            Claim(
                "In your games, 26 of the 33 times you were checkmated came after you had castled, and at least 8 positions by move 15 allowed mate in one after a pawn move or a defender leaving.",
                "measured",
            ),
            Claim(
                "Each position below is a move you played. Before you step forward, find the square next to your king that the move left open.",
                "coach",
            ),
        ),
        positions=(
            # Own game 2026-07-20, move 9, owner White. Depth 18: best 9.h3 0.878, 9.f4 0.004 (loss 0.874). Depth 20: h3 0.858, Nf3 0.83, f4 0.004.
            LessonPosition(
                fen="rnb1kb1r/pppp1p1p/7q/6p1/2PN2n1/2N3P1/PP2PPBP/R1BQ1RK1 w kq - 2 9",
                question="Your game, Jul 20 2026. You are White, to move. Black's queen on h6 and knight on g4 both attack h2. Who defends h2?",
                steps=(
                    Step(
                        uci="f2f4",  # f4; depth 18: best 88, this move 0 (for the side moving)
                        text=Claim(
                            "You played 9.f4?. It attacks the pawn on g5, but h2 is still attacked twice and defended once, by the king. It loses 86 points. 9.h3 (86), a pawn move next to the king, was the best move: it chases the knight and opens no line Black can use. 9.Nf3 (82) also holds: it adds a defender to h2.",
                            "engine",
                            checks=(
                                Check(fen="rnb1kb1r/pppp1p1p/7q/6p1/2PN2n1/2N3P1/PP2PPBP/R1BQ1RK1 w kq - 2 9", good=("h3", "Nf3"), bad=("f4",), points=(("h3", 86), ("Nf3", 82), ("f4", 0)), where="game 171851243416"),
                            ),
                        ),
                        role="bad",
                        marks=("h2", "h6", "g4"),
                    ),
                    Step(
                        uci="h6h2",  # Qxh2#; depth 18: best 100, this move 100 (for the side moving)
                        text=Claim(
                            "9...Qxh2#. The knight protects the queen, so the king cannot take it, and f2 is covered by the knight too.",
                            "engine",
                            checks=(
                                Check(fen="rnb1kb1r/pppp1p1p/7q/6p1/2PN1Pn1/2N3P1/PP2P1BP/R1BQ1RK1 b kq - 0 9", good=("Qxh2#",), bad=(), points=(("Qxh2#", 100),), where="game 171851243416"),
                            ),
                        ),
                        role="good",
                        marks=("h2", "f2"),
                    ),
                ),
                try_from=(0,),
                source="own:https://www.chess.com/game/live/171851243416",
                goal=Goal(kind="mate", moves=1),
            ),
            # Own game 2023-11-22, move 11, owner Black. Depth 18: best 11...Bxe6 0.92, 11...Nxd3 0.004. In the game White missed 12.Qg7# and played 12.cxd3; 12...c6 then allowed the same mate (not used as a test item, too close to this one).
            LessonPosition(
                fen="rn1q1rk1/ppp1pp1p/3pN1p1/4n3/1P2P1b1/N2B4/P1PP1PPP/Q4RK1 b - - 2 11",
                question="Your game, Nov 22 2023. You are Black, to move. Your dark-squared bishop is gone, so g7 has no bishop on it. White's queen on a1 looks down the long diagonal and the knight on e6 attacks g7. What stops Qg7# right now?",
                steps=(
                    Step(
                        uci="e5d3",  # Nxd3; depth 18: best 92, this move 0 (for the side moving)
                        text=Claim(
                            "You played 11...Nxd3?, taking a bishop. But your knight on e5 was the only thing between White's queen and g7: it was a defender, even though it guarded nothing. It loses 92 points. 11...Bxe6 (92) takes the knight that attacks g7 and keeps your win.",
                            "engine",
                            checks=(
                                Check(fen="rn1q1rk1/ppp1pp1p/3pN1p1/4n3/1P2P1b1/N2B4/P1PP1PPP/Q4RK1 b - - 2 11", good=("Bxe6",), bad=("Nxd3",), points=(("Bxe6", 92), ("Nxd3", 0)), where="game 94412586503"),
                            ),
                        ),
                        role="bad",
                        marks=("e5", "g7", "a1", "e6"),
                    ),
                    Step(
                        uci="a1g7",  # Qg7#; depth 18: best 100, this move 100 (for the side moving)
                        text=Claim(
                            "12.Qg7#. The knight on e6 protects the queen. The king's other squares hold your own rook and pawns (f8, f7, h7), and h8 is covered by the queen.",
                            "engine",
                            checks=(
                                Check(fen="rn1q1rk1/ppp1pp1p/3pN1p1/8/1P2P1b1/N2n4/P1PP1PPP/Q4RK1 w - - 0 12", good=("Qg7#",), bad=(), points=(("Qg7#", 100),), where="game 94412586503"),
                            ),
                        ),
                        role="good",
                        marks=("g7", "h8"),
                    ),
                ),
                try_from=(0,),
                source="own:https://www.chess.com/game/live/94412586503",
                goal=Goal(kind="mate", moves=1),
            ),
            # Own game 2025-01-24, move 14, owner White. Depth 18: best 14.Bxf4 0.956, 14.cxd5 0.004; after it, mate in 6 (14...Rxg2+). Too long for an Explain item, so it is a lesson.
            LessonPosition(
                fen="rnbqk1r1/ppp4p/8/2NpN3/2P2n2/8/PP2PPBP/R1BQ1RK1 w q - 1 14",
                question="Your game, Jan 24 2025. You are White, to move. Count the black pieces that attack g2, and your pieces that defend it.",
                steps=(
                    Step(
                        uci="c4d5",  # cxd5; depth 18: best 96, this move 0 (for the side moving)
                        text=Claim(
                            "You played 14.cxd5?, winning a pawn. But g2 was attacked twice, by the rook on g8 down the open g-file and by the knight on f4, and defended once, by the king. It loses 96 points. 14.Bxf4 (96) takes one attacker away.",
                            "engine",
                            checks=(
                                Check(fen="rnbqk1r1/ppp4p/8/2NpN3/2P2n2/8/PP2PPBP/R1BQ1RK1 w q - 1 14", good=("Bxf4",), bad=("cxd5",), points=(("Bxf4", 96), ("cxd5", 0)), where="game 122380473268"),
                            ),
                        ),
                        role="bad",
                        marks=("g2", "g8", "f4"),
                    ),
                    Step(
                        uci="g8g2",  # Rxg2+; depth 18: best 100, this move 100 (for the side moving)
                        text=Claim(
                            "14...Rxg2+. The rook takes with check, and the king cannot take back because the knight on f4 protects g2.",
                            "engine",
                            checks=(
                                Check(fen="rnbqk1r1/ppp4p/8/2NPN3/5n2/8/PP2PPBP/R1BQ1RK1 b q - 0 14", good=("Rxg2+",), bad=(), points=(("Rxg2+", 100),), where="game 122380473268"),
                            ),
                        ),
                        role="good",
                        marks=("g2",),
                    ),
                    Step(
                        uci="g1h1",  # Kh1; depth 18: best 0, this move 0 (for the side moving)
                        text=Claim(
                            "15.Kh1, the only legal move.",
                            "engine",
                            checks=(
                                Check(fen="rnbqk3/ppp4p/8/2NPN3/5n2/8/PP2PPrP/R1BQ1RK1 w q - 0 15", good=("Kh1",), bad=(), points=(("Kh1", 0),), where="game 122380473268"),
                            ),
                        ),
                        role="reply",
                        marks=(),
                    ),
                    Step(
                        uci="g2h2",  # Rxh2+; depth 18: best 100, this move 100 (for the side moving)
                        text=Claim(
                            "15...Rxh2+. The rook gives itself up to pull the king onto the open h-file.",
                            "engine",
                            checks=(
                                Check(fen="rnbqk3/ppp4p/8/2NPN3/5n2/8/PP2PPrP/R1BQ1R1K b q - 1 15", good=("Rxh2+",), bad=(), points=(("Rxh2+", 100),), where="game 122380473268"),
                            ),
                        ),
                        role="good",
                        marks=("h2",),
                    ),
                    Step(
                        uci="h1h2",  # Kxh2; depth 18: best 0, this move 0 (for the side moving)
                        text=Claim(
                            "16.Kxh2.",
                            "engine",
                            checks=(
                                Check(fen="rnbqk3/ppp4p/8/2NPN3/5n2/8/PP2PP1r/R1BQ1R1K w q - 0 16", good=("Kxh2",), bad=(), points=(("Kxh2", 0),), where="game 122380473268"),
                            ),
                        ),
                        role="reply",
                        marks=(),
                    ),
                    Step(
                        uci="d8h4",  # Qh4+; depth 18: best 100, this move 100 (for the side moving)
                        text=Claim(
                            "16...Qh4+. The two pawns that covered your king, g2 and h2, are gone, and the queen comes in with check.",
                            "engine",
                            checks=(
                                Check(fen="rnbqk3/ppp4p/8/2NPN3/5n2/8/PP2PP1K/R1BQ1R2 b q - 0 16", good=("Qh4+",), bad=(), points=(("Qh4+", 100),), where="game 122380473268"),
                            ),
                        ),
                        role="good",
                        marks=("h4",),
                    ),
                    Step(
                        uci="h2g1",  # Kg1; depth 18: best 0, this move 0 (for the side moving)
                        text=Claim(
                            "17.Kg1, the only legal move.",
                            "engine",
                            checks=(
                                Check(fen="rnb1k3/ppp4p/8/2NPN3/5n1q/8/PP2PP1K/R1BQ1R2 w q - 1 17", good=("Kg1",), bad=(), points=(("Kg1", 0),), where="game 122380473268"),
                            ),
                        ),
                        role="reply",
                        marks=(),
                    ),
                    Step(
                        uci="h4g5",  # Qg5+; depth 18: best 100, this move 100 (for the side moving)
                        text=Claim(
                            "17...Qg5+.",
                            "engine",
                            checks=(
                                Check(fen="rnb1k3/ppp4p/8/2NPN3/5n1q/8/PP2PP2/R1BQ1RK1 b q - 2 17", good=("Qg5+",), bad=(), points=(("Qg5+", 100),), where="game 122380473268"),
                            ),
                        ),
                        role="good",
                        marks=(),
                    ),
                    Step(
                        uci="e5g4",  # Ng4; depth 18: best 0, this move 0 (for the side moving)
                        text=Claim(
                            "18.Ng4 blocks.",
                            "engine",
                            checks=(
                                Check(fen="rnb1k3/ppp4p/8/2NPN1q1/5n2/8/PP2PP2/R1BQ1RK1 w q - 3 18", good=("Ng4",), bad=(), points=(("Ng4", 0),), where="game 122380473268"),
                            ),
                        ),
                        role="reply",
                        marks=(),
                    ),
                    Step(
                        uci="g5g4",  # Qxg4+; depth 18: best 100, this move 100 (for the side moving)
                        text=Claim(
                            "18...Qxg4+.",
                            "engine",
                            checks=(
                                Check(fen="rnb1k3/ppp4p/8/2NP2q1/5nN1/8/PP2PP2/R1BQ1RK1 b q - 4 18", good=("Qxg4+",), bad=(), points=(("Qxg4+", 100),), where="game 122380473268"),
                            ),
                        ),
                        role="good",
                        marks=(),
                    ),
                    Step(
                        uci="g1h1",  # Kh1; depth 18: best 0, this move 0 (for the side moving)
                        text=Claim(
                            "19.Kh1.",
                            "engine",
                            checks=(
                                Check(fen="rnb1k3/ppp4p/8/2NP4/5nq1/8/PP2PP2/R1BQ1RK1 w q - 0 19", good=("Kh1",), bad=(), points=(("Kh1", 0),), where="game 122380473268"),
                            ),
                        ),
                        role="reply",
                        marks=(),
                    ),
                    Step(
                        uci="g4g2",  # Qg2#; depth 18: best 100, this move 100 (for the side moving)
                        text=Claim(
                            "19...Qg2#. The knight on f4 protects the queen. From the first capture on g2 to mate took six black moves, every one a check.",
                            "engine",
                            checks=(
                                Check(fen="rnb1k3/ppp4p/8/2NP4/5nq1/8/PP2PP2/R1BQ1R1K b q - 1 19", good=("Qg2#",), bad=(), points=(("Qg2#", 100),), where="game 122380473268"),
                            ),
                        ),
                        role="good",
                        marks=("g2", "f4"),
                    ),
                ),
                try_from=(0,),
                source="own:https://www.chess.com/game/live/122380473268",
                goal=Goal(kind="mate", moves=6),
            ),
        ),
    ),
    Lesson(
        way="C",
        title="Same move, opposite verdict",
        angle="Contrast pair: the same move loses in one position and is the right defence in the next.",
        intro=(
            Claim(
                "A rule remembered as 'never play Nf6 there' breaks in the next game. Here the same move is wrong in one position and right in the other. Each time, count the white pieces that still attack f7 after Black's move.",
                "coach",
            ),
        ),
        positions=(
            # Scholar's mate, 1.e4 e5 2.Bc4 Nc6 3.Qh5 Nf6?? 4.Qxf7#. Depth 20: g6 0.529, Qe7 0.508, Nf6 0.004.
            LessonPosition(
                fen="r1bqkbnr/pppp1ppp/2n5/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR b KQkq - 3 3",
                question="Black to move. White's queen on h5 and bishop on c4 both attack f7. Does 3...Nf6 help f7?",
                steps=(
                    Step(
                        uci="g8f6",  # Nf6; depth 18: best 53, this move 0 (for the side moving)
                        text=Claim(
                            "3...Nf6?? attacks the queen but does not block it: the queen reaches f7 along h5-g6-f7, and f6 is not on that line. f7 is still attacked twice and defended once. It loses 52 points. 3...g6 (52) blocks the line and 3...Qe7 (50) adds a defender.",
                            "engine",
                            checks=(
                                Check(fen="r1bqkbnr/pppp1ppp/2n5/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR b KQkq - 3 3", good=("g6", "Qe7"), bad=("Nf6",), points=(("g6", 52), ("Qe7", 50), ("Nf6", 0)), where="line"),
                            ),
                        ),
                        role="bad",
                        marks=("f7", "h5", "g6", "c4"),
                    ),
                    Step(
                        uci="h5f7",  # Qxf7#; depth 18: best 100, this move 100 (for the side moving)
                        text=Claim(
                            "4.Qxf7#. The bishop protects the queen, so the king cannot take it, and e7 is covered by the queen.",
                            "engine",
                            checks=(
                                Check(fen="r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4", good=("Qxf7#",), bad=(), points=(("Qxf7#", 100),), where="line"),
                            ),
                        ),
                        role="good",
                        marks=("f7", "e7"),
                    ),
                ),
                try_from=(0,),
                source="constructed",
                goal=Goal(kind="mate", moves=1),
            ),
            # Scholar's mate try, 1.e4 e5 2.Bc4 Nc6 3.Qh5 g6 4.Qf3. Depth 20: Nf6 0.523, Qf6 0.515, d6 0.004.
            LessonPosition(
                fen="r1bqkbnr/pppp1p1p/2n3p1/4p3/2B1P3/5Q2/PPPP1PPP/RNB1K1NR b KQkq - 1 4",
                question="Black to move. After 3...g6 4.Qf3 the queen and bishop aim at f7 again, this time down the f-file. Is 4...Nf6 right here?",
                steps=(
                    Step(
                        uci="g8f6",  # Nf6; depth 18: best 51, this move 52 (for the side moving)
                        text=Claim(
                            "4...Nf6 is the best move here (53). The knight stands on f6, on the queen's line f3-f4-f5-f6-f7, so the queen no longer attacks f7: one attacker (the bishop), one defender (the king), and nothing falls. 4...d6?, which does nothing for f7, would lose to 5.Qxf7#.",
                            "engine",
                            checks=(
                                Check(fen="r1bqkbnr/pppp1p1p/2n3p1/4p3/2B1P3/5Q2/PPPP1PPP/RNB1K1NR b KQkq - 1 4", good=("Nf6",), bad=("d6",), points=(("Nf6", 53), ("d6", 0)), where="line"),
                            ),
                        ),
                        role="good",
                        marks=("f6", "f3", "f7"),
                    ),
                    Step(
                        uci="g1e2",  # Ne2; depth 18: best 47, this move 47 (for the side moving)
                        text=Claim(
                            "5.Ne2, White's best move, and the game goes on level. The same move as in the last position, the opposite verdict: what decides is whether the move closes the line to the square next to the king.",
                            "engine",
                            checks=(
                                Check(fen="r1bqkb1r/pppp1p1p/2n2np1/4p3/2B1P3/5Q2/PPPP1PPP/RNB1K1NR w KQkq - 2 5", good=("Ne2",), bad=(), points=(("Ne2", 48),), where="line"),
                            ),
                        ),
                        role="reply",
                        marks=(),
                    ),
                ),
                try_from=(0,),
                source="constructed",
                goal=None,
            ),
        ),
    ),
)

KNOW = (
        KnowItem(
            id="ks-k01",
            type="rule",
            question="Which of these is the rule for king safety?",
            fen=None,
            options=(
                Option("Castle early, then before you move a pawn next to your king or a piece that guards it, ask which line or square it opens and whether an enemy piece can use it next move.", True, "This is the rule: castling starts the job, and the question before each pawn or defender move keeps the cover."),
                Option("Once you have castled, your king is safe and you can stop thinking about it.", False, "In your games 26 of the 33 checkmates came after you had castled: the mates came through the cover, not the centre."),
                Option("Never move any pawn in front of your castled king.", False, "Too absolute: in your game of Jul 20 2026 the best move was 9.h3, a pawn move next to the king, because it chased the knight from g4 and opened nothing Black could use."),
                Option("Keep attacking: while you attack, the opponent has no time to attack your king.", False, "Your opponent moves too. In your game of Jul 20 2026, 9.f4 attacked a pawn and allowed Qxh2# at once."),
            ),
            checks=(),
            way="A",
        ),
        KnowItem(
            id="ks-k02",
            type="rule",
            question="When should you castle?",
            fen=None,
            options=(
                Option("Early, usually within the first ten moves, and before the centre opens.", True, "Castling moves the king behind pawns before files and diagonals through e1 and e8 open."),
                Option("Only once the opponent starts an attack.", False, "Then it is often too late: castling takes a move, and an open file or diagonal may already reach the king."),
                Option("Never: a king in the middle can run to either side.", False, "A king in the middle has no pawns in front of it on the lines that open when centre pawns are traded. In your games, an early king move without castling scored 0.43 (14 games, a rough number)."),
                Option("As late as possible, so the opponent cannot tell where to attack.", False, "Waiting gains nothing: while you wait, the centre can open with your king still in it."),
            ),
            checks=(),
            way="A",
        ),
        KnowItem(
            id="ks-k03",
            type="rule",
            question="You have castled short. Before you push your f-, g- or h-pawn, what does the rule tell you to ask?",
            fen=None,
            options=(
                Option("Which line or square does this open to my king, and can an enemy piece use it next move?", True, "That is the question: a pawn move next to the king is judged by what it opens, not by what it attacks."),
                Option("Does it attack something?", False, "Attacking is not the test: 9.f4 in your game of Jul 20 2026 attacked a pawn and allowed mate in one."),
                Option("Does it gain space?", False, "Space does not cover your king, and a pawn that has moved can never go back to guard the squares it left."),
                Option("Is the pawn protected on its new square?", False, "A protected pawn can still open a diagonal or file to your king; that is what matters here."),
            ),
            checks=(),
            way="A",
        ),
        KnowItem(
            id="ks-k04",
            type="rule",
            question="Which squares are the usual way into a king?",
            fen=None,
            options=(
                Option("f7 or f2 before castling; h7, h2, g7 or g2 after castling short; and the back rank when the pawns in front of the king have not moved.", True, "These are the squares that only the king guards, or the rank it cannot leave; the lesson positions came through f7, h2, g7, g2 and the back rank."),
                Option("The squares in front of the queen, d7 and d2.", False, "Those squares are normally guarded by several pieces; the mates in your games came on the king's side and the back rank."),
                Option("Only the corner squares a1, h1, a8 and h8.", False, "The corners matter little; the way in is through the squares next to the king."),
                Option("Only squares the enemy queen can already reach.", False, "Knights, bishops and rooks break in too: in the Two Knights the knight takes f7, and in your game of Jan 24 2025 the rook started with Rxg2+."),
            ),
            checks=(),
            way="A",
        ),
        KnowItem(
            id="ks-k05",
            type="rule",
            question="You have castled, the three pawns in front of your king have not moved, and an enemy rook or queen could reach your back rank. What does the rule say?",
            fen=None,
            options=(
                Option("At a quiet moment give the king one square, for example h3 (or ...h6), because the unmoved pawns also wall the king in.", True, "One square is enough, and h3 or h6 usually opens nothing an enemy piece can use."),
                Option("Nothing: unmoved pawns are the best cover there is.", False, "Against a check on the back rank the same pawns block the king: in lesson A, 21...Rc8? lost a piece to 22.Qxc8+ for exactly this reason."),
                Option("Push all three pawns forward to give the king room.", False, "Every pawn move opens a line; one escape square is enough."),
                Option("Walk the king to the centre, where it has more squares.", False, "With rooks and queens on the board the centre is where they meet; the king is safer behind its pawns with one square."),
            ),
            checks=(),
            way="A",
        ),
        KnowItem(
            id="ks-k06",
            type="rule",
            question="Which statement about f7 (or f2) is right?",
            fen=None,
            options=(
                Option("Before castling, f7 is defended only by the king, so two attackers on it are already too many.", True, "The king cannot take a protected piece, so two attackers against one defender win the pawn or mate."),
                Option("f7 is safe because the king defends it.", False, "One defender against two attackers loses: in the Two Knights, 4...h6? let 5.Nxf7 win a rook."),
                Option("f7 is only in danger when the queen attacks it.", False, "A knight and a bishop are enough, as with Ng5 and Bc4 in the Two Knights."),
                Option("Castling makes f7 weaker, so wait before castling.", False, "After castling short the rook on f8 defends f7 as well, so it has two defenders."),
            ),
            checks=(),
            way="C",
        ),
        KnowItem(
            id="ks-k07",
            type="rule",
            question="The enemy queen and a knight are both near your king, and you have a good attacking move of your own. What does the rule tell you to do first?",
            fen=None,
            options=(
                Option("Count what attacks each square next to your king and what defends it; if one is attacked more often than it is defended, fix that before you attack.", True, "A square next to the king with more attackers than defenders can mean mate next move, which no attack of yours can outweigh."),
                Option("Play the attacking move: attack is the best defence.", False, "In your game of Jul 20 2026, 9.f4 attacked but left h2 with two attackers and one defender, and Qxh2# followed."),
                Option("Offer a queen trade at any cost.", False, "A trade may not be on offer; the rule is to cover or clear the weak square (9.h3 or 9.Nf3 in that game)."),
                Option("Move your king to the other side of the board.", False, "A king walk takes several moves through open lines; covering the one weak square is quicker."),
            ),
            checks=(),
            way="B",
        ),
        KnowItem(
            id="ks-k08",
            type="why",
            question="Why is a pawn move next to your king a lasting weakness?",
            fen=None,
            options=(
                Option("A pawn can never move backwards, so the squares it stops guarding are never guarded by that pawn again; only a piece can take over, and that costs moves.", True, "That is the cause: the damage cannot be undone, so the question comes before the move."),
                Option("Because a pawn is worth only one point.", False, "Its value is not the problem; what it stops guarding is."),
                Option("Because the opponent can always capture the pawn that moved.", False, "Often it cannot be captured at all; the damage is the line or square it opens."),
                Option("Because it costs a move you could have used to develop.", False, "One move matters less than a permanent hole; h3 also costs a move and is often the best move."),
            ),
            checks=(),
            way="A",
        ),
        KnowItem(
            id="ks-k09",
            type="why",
            question="A square next to your king is attacked by two enemy pieces and defended only by your king. Why is it lost?",
            fen=None,
            options=(
                Option("The king cannot take a protected piece, so the first attacker can land there with the second one protecting it.", True, "This is why counting works: the king is a defender that can only take unprotected pieces."),
                Option("Because the king is worth less than the two attackers.", False, "The king is never captured; the point is that it may not step onto a square that is attacked."),
                Option("Because the king can only move one square at a time.", False, "Its range is not the issue; it could take on that square if the piece there were not protected."),
                Option("Because the square is on the edge of the board.", False, "Edge or not, two attackers against the king alone win the square."),
            ),
            checks=(),
            way="A",
        ),
        KnowItem(
            id="ks-k10",
            type="why",
            question="Why is it urgent to castle before the centre opens?",
            fen=None,
            options=(
                Option("When centre pawns are traded, the e-file and the diagonals to e1 and e8 open, and a king still in the middle has no pawns in front of it on those lines.", True, "Castling moves the king behind pawns that have not moved, away from the lines that open."),
                Option("Because castling attacks the enemy king.", False, "Castling attacks nothing; it hides the king and brings a rook out."),
                Option("Because castling is not allowed after move 10.", False, "There is no move limit: you may castle while king and rook have not moved, the squares between are empty, and the king is not in check and does not pass through or land on an attacked square."),
                Option("Because the king is worth more in the corner.", False, "Its value never changes; what changes is how many lines lead to it."),
            ),
            checks=(),
            way="A",
        ),
        KnowItem(
            id="ks-k11",
            type="why",
            question="Why do the pawns in front of a castled king protect it?",
            fen=None,
            options=(
                Option("They block the files and diagonals that lead to the king and guard the squares next to it, so an attacker has no easy way in.", True, "Their job is to stand there; each one that moves or is taken opens a way in."),
                Option("Because they can attack the enemy king later.", False, "Pushing them forward opens lines to your own king; their job is to stay as cover."),
                Option("Because pawns are worth more next to the king.", False, "A pawn is worth one point anywhere; its use here is what it blocks and guards."),
                Option("Because the opponent may not capture them.", False, "They can be captured like anything else: in your game of Jan 24 2025, 14...Rxg2+ took the cover by force."),
            ),
            checks=(),
            way="B",
        ),
        KnowItem(
            id="ks-k12",
            type="why",
            question="Why can h3 (or ...h6) be a good move when other pawn moves next to the king are bad?",
            fen=None,
            options=(
                Option("It can chase a piece from g4 (or g5), or give the king a square against back-rank checks, and often no enemy piece can use the square it stops guarding.", True, "The rule asks what a move opens; h3 often opens nothing usable, while f4 or g4 can open a diagonal at once."),
                Option("Because the h-pawn is the least important pawn.", False, "No pawn next to the king is unimportant; h3 is good only when what it opens cannot be used."),
                Option("Because pawn moves on the edge never weaken anything.", False, "h3 stops guarding g3; it is good when no enemy piece can use g3."),
                Option("Because it prepares g4 to attack.", False, "g4 after h3 opens even more; the reasons for h3 are the attacking piece and the back rank."),
            ),
            checks=(),
            way="B",
        ),
        KnowItem(
            id="ks-k13",
            type="why",
            question="Why does a piece moving away from your king matter even when nothing is attacked yet?",
            fen=None,
            options=(
                Option("A piece near your king may be the only thing blocking a line or guarding a square; when it leaves, mate can be one move away.", True, "Blocking is defending: in your game of Nov 22 2023 the knight on e5 blocked the queen's diagonal to g7."),
                Option("It does not matter until something is attacked.", False, "In your game of Nov 22 2023 nothing of yours was attacked, yet 11...Nxd3 moved the knight that blocked the diagonal and allowed Qg7#."),
                Option("Because pieces are stronger near the king.", False, "They are not stronger there; they matter there because of what they block and guard."),
                Option("Because the opponent can then castle.", False, "The opponent's castling has nothing to do with your king's cover."),
            ),
            checks=(),
            way="B",
        ),
        KnowItem(
            id="ks-k14",
            type="why",
            question="Why does castling not finish the job of king safety?",
            fen=None,
            options=(
                Option("After castling the danger comes through the cover: the squares next to the king, the pawn moves that open lines, and the back rank. In your games 26 of 33 mates came after you castled.", True, "Castling is the start; the cover has to be kept move by move."),
                Option("Because a castled king is easier to mate than a king in the centre.", False, "Not as a rule: a castled king behind its pawns is usually safer. In your games castling by move 10 scored 0.53 and never castling 0.50."),
                Option("Because castling can be undone by the opponent.", False, "Castling cannot be undone; the reason is that the cover can be broken."),
                Option("Because the opponent can castle as well.", False, "The opponent's castling does not change your king's cover."),
            ),
            checks=(),
            way="B",
        ),
        # Constructed: 1.e4 e5 2.Bc4 Bc5 3.Qf3. Depth 20: Nf6 0.505; Nc6, d6, h6 0.004 (mate).
        KnowItem(
            id="ks-k15",
            type="applies",
            question="Black to move. White's queen on f3 and bishop on c4 both aim at f7. What does the rule say?",
            fen="rnbqk1nr/pppp1ppp/8/2b1p3/2B1P3/5Q2/PPPP1PPP/RNB1K1NR b KQkq - 3 3",
            options=(
                Option("3...Nf6: the knight blocks the queen's line to f7, so f7 is attacked once and defended once.", True, "The best move (51 points). The question was what attacks f7 and what defends it."),
                Option("3...Nc6: develop a piece; the king defends f7.", False, "4.Qxf7# follows: two attackers, one defender, and the king cannot take the protected queen."),
                Option("3...d6: open the bishop on c8.", False, "4.Qxf7# follows: d6 does nothing for f7."),
                Option("3...h6: keep White's pieces off g5.", False, "4.Qxf7# follows: h6 does nothing for f7."),
            ),
            checks=(
                Check(fen="rnbqk1nr/pppp1ppp/8/2b1p3/2B1P3/5Q2/PPPP1PPP/RNB1K1NR b KQkq - 3 3", good=("Nf6",), bad=("Nc6", "d6", "h6"), points=(("Nf6", 51), ("Nc6", 0), ("d6", 0), ("h6", 0)), where="line"),
                Check(fen="r1bqk1nr/pppp1ppp/2n5/2b1p3/2B1P3/5Q2/PPPP1PPP/RNB1K1NR w KQkq - 4 4", good=("Qxf7#",), bad=(), points=(("Qxf7#", 100),), where="line"),
                Check(fen="rnbqk1nr/ppp2ppp/3p4/2b1p3/2B1P3/5Q2/PPPP1PPP/RNB1K1NR w KQkq - 0 4", good=("Qxf7#",), bad=(), points=(("Qxf7#", 100),), where="line"),
                Check(fen="rnbqk1nr/pppp1pp1/7p/2b1p3/2B1P3/5Q2/PPPP1PPP/RNB1K1NR w KQkq - 0 4", good=("Qxf7#",), bad=(), points=(("Qxf7#", 100),), where="line"),
            ),
            way="C",
        ),
        # Constructed: Petrov, 1.e4 e5 2.Nf3 Nf6 3.Nxe5 Nxe4 4.Qe2. Depth 20: Qe7 0.446, Nf6 0.096, Nc5 0.099, f5 0.242.
        KnowItem(
            id="ks-k16",
            type="applies",
            question="Black to move. Your king is still on e8, and White's queen on e2 stands on the open e-file behind the knight on e5. Your knight on e4 is attacked. What does the rule say?",
            fen="rnbqkb1r/pppp1ppp/8/4N3/4n3/8/PPPPQPPP/RNB1KB1R b KQkq - 1 4",
            options=(
                Option("4...Qe7: put a piece on the e-file between the queen and your king.", True, "The best move (44 points): the e-file was the open line to your king."),
                Option("4...Nf6: save the attacked knight.", False, "5.Nc6+ is a discovered check from the queen, and the knight on c6 also attacks your queen on d8: you lose the queen (loses 34 points)."),
                Option("4...Nc5: save the knight on another square.", False, "The same 5.Nc6+: the e-file to your king is still open (loses 34 points)."),
                Option("4...f5: protect the knight with a pawn.", False, "f5 opens a second line, the diagonal h5-e8: 5.Qh5+ breaks in (loses 20 points)."),
            ),
            checks=(
                Check(fen="rnbqkb1r/pppp1ppp/8/4N3/4n3/8/PPPPQPPP/RNB1KB1R b KQkq - 1 4", good=("Qe7",), bad=("Nf6", "Nc5", "f5"), points=(("Qe7", 44), ("Nf6", 10), ("Nc5", 10), ("f5", 24)), where="line"),
                Check(fen="rnbqkb1r/pppp1ppp/5n2/4N3/8/8/PPPPQPPP/RNB1KB1R w KQkq - 2 5", good=("Nc6+",), bad=(), points=(("Nc6+", 90),), where="line"),
                Check(fen="rnbqkb1r/pppp1ppp/8/2n1N3/8/8/PPPPQPPP/RNB1KB1R w KQkq - 2 5", good=("Nc6+",), bad=(), points=(("Nc6+", 90),), where="line"),
                Check(fen="rnbqkb1r/pppp2pp/8/4Np2/4n3/8/PPPPQPPP/RNB1KB1R w KQkq - 0 5", good=("Qh5+",), bad=(), points=(("Qh5+", 76),), where="line"),
            ),
            way="A",
        ),
        # Lichess puzzle KP0Sd (CC0), position before the blunder 16...h6. Depth 20: g6 0.506, h6 0.117, Bxf2+ 0.091, Re7 0.368.
        KnowItem(
            id="ks-k17",
            type="applies",
            question="Black to move. White's bishop on d3 and queen on c2 line up on the diagonal to h7, and the knight on g5 attacks h7 too. What does the rule say?",
            fen="r1bqrnk1/p4ppp/1p6/2p3N1/3b4/3B1N1P/PPQ2PP1/3R1RK1 b - - 1 16",
            options=(
                Option("16...g6: put a pawn on the diagonal, so the bishop no longer reaches h7.", True, "The best move (51 points): it closes the line instead of waiting for the attack."),
                Option("16...h6: chase the knight from g5.", False, "It leaves the diagonal open: 17.Bh7+ breaks in, and it loses 40 points."),
                Option("16...Bxf2+: give a check first.", False, "After 17.Rxf2 you have given a bishop for a pawn and h7 is still open to the bishop (loses 42)."),
                Option("16...Re7: guard the seventh rank with the rook.", False, "The pawn on f7 stands between the rook and h7, so the rook guards nothing there: 17.Bxh7+ takes the pawn (loses 14)."),
            ),
            checks=(
                Check(fen="r1bqrnk1/p4ppp/1p6/2p3N1/3b4/3B1N1P/PPQ2PP1/3R1RK1 b - - 1 16", good=("g6",), bad=("h6", "Bxf2+", "Re7"), points=(("g6", 51), ("h6", 11), ("Bxf2+", 9), ("Re7", 37)), where="line"),
                Check(fen="r1bqrnk1/p4pp1/1p5p/2p3N1/3b4/3B1N1P/PPQ2PP1/3R1RK1 w - - 0 17", good=("Bh7+",), bad=(), points=(("Bh7+", 88),), where="line"),
                Check(fen="r1bqrnk1/p4ppp/1p6/2p3N1/8/3B1N1P/PPQ2bP1/3R1RK1 w - - 0 17", good=("Rxf2",), bad=(), points=(("Rxf2", 91),), where="line"),
                Check(fen="r1bq1nk1/p3rppp/1p6/2p3N1/3b4/3B1N1P/PPQ2PP1/3R1RK1 w - - 2 17", good=("Bxh7+",), bad=(), points=(("Bxh7+", 63),), where="line"),
            ),
            way="A",
        ),
        # Lichess puzzle SyyUX (CC0), position before the blunder 25...Qe7. Depth 20: b6 0.756, Qe7 0.217, c6 0.50, Nd7 0.428.
        KnowItem(
            id="ks-k18",
            type="applies",
            question="Black to move. Your king is on c8 behind unmoved pawns on a7, b7 and c7, and White's rook on d1 threatens Rd8 with mate. What does the rule say?",
            fen="2k5/ppp2Np1/5n1p/2q5/4p3/7P/PPP3P1/3RR2K b - - 1 25",
            options=(
                Option("25...b6: give the king a square on b7, away from the open d-file.", True, "The best move (75 points): one escape square, made where White cannot use what b6 stops guarding."),
                Option("25...Qe7: guard the back rank with the queen.", False, "26.Rd8+ Qxd8 27.Nxd8 and White comes out a rook against a knight (loses 53)."),
                Option("25...c6: give the king the square c7.", False, "c6 frees d6 for the knight: 26.Nd6+ comes with check, and it loses 25 points."),
                Option("25...Nd7: bring the knight back to guard d8.", False, "The knight leaves the e4 pawn: 26.Rxe4 and Black is worse off (loses 34)."),
            ),
            checks=(
                Check(fen="2k5/ppp2Np1/5n1p/2q5/4p3/7P/PPP3P1/3RR2K b - - 1 25", good=("b6",), bad=("Qe7", "c6", "Nd7"), points=(("b6", 75), ("Qe7", 22), ("c6", 50), ("Nd7", 41)), where="line"),
                Check(fen="2k5/ppp1qNp1/5n1p/8/4p3/7P/PPP3P1/3RR2K w - - 2 26", good=("Rd8+",), bad=(), points=(("Rd8+", 80),), where="line"),
                Check(fen="2k5/pp3Np1/2p2n1p/2q5/4p3/7P/PPP3P1/3RR2K w - - 0 26", good=("Nd6+",), bad=(), points=(("Nd6+", 50),), where="line"),
                Check(fen="2k5/pppn1Np1/7p/2q5/4p3/7P/PPP3P1/3RR2K w - - 2 26", good=("Rxe4",), bad=(), points=(("Rxe4", 59),), where="line"),
            ),
            way="A",
        ),
        # Lichess puzzle 2H7ES (CC0), position before the blunder 14...Bf6. Depth 20: d4 0.561, Bf6 0.142, Bf8 0.187, Kf8 0.004 (mate).
        KnowItem(
            id="ks-k19",
            type="applies",
            question="Black to move. White's queen on e5 and bishop on b2 both aim down the long diagonal at g7, and Qxg7 would be mate. What does the rule say?",
            fen="r1bqr1k1/ppp1b1pp/8/3pQ3/8/1P6/PBPP1PPP/R3R1K1 b - - 3 14",
            options=(
                Option("14...d4: block the bishop's diagonal with a pawn, so a queen on g7 would not be protected.", True, "The best move (54 points): it cuts the line without moving the bishop that blocks the e-file."),
                Option("14...Bf6: block the long diagonal with the bishop.", False, "The bishop leaves e7 and opens the e-file: 15.Qxe8+ takes your rook (loses 40)."),
                Option("14...Bf8: defend g7 with the bishop.", False, "Again the e-file opens: 15.Qxe8 takes your rook (loses 35)."),
                Option("14...Kf8: step the king away from g7.", False, "15.Qxg7# is still mate: the bishop protects the queen."),
            ),
            checks=(
                Check(fen="r1bqr1k1/ppp1b1pp/8/3pQ3/8/1P6/PBPP1PPP/R3R1K1 b - - 3 14", good=("d4",), bad=("Bf6", "Bf8", "Kf8"), points=(("d4", 54), ("Bf6", 14), ("Bf8", 19), ("Kf8", 0)), where="line"),
                Check(fen="r1bqr1k1/ppp3pp/5b2/3pQ3/8/1P6/PBPP1PPP/R3R1K1 w - - 4 15", good=("Qxe8+",), bad=(), points=(("Qxe8+", 88),), where="line"),
                Check(fen="r1bqrbk1/ppp3pp/8/3pQ3/8/1P6/PBPP1PPP/R3R1K1 w - - 4 15", good=("Qxe8",), bad=(), points=(("Qxe8", 82),), where="line"),
                Check(fen="r1bqrk2/ppp1b1pp/8/3pQ3/8/1P6/PBPP1PPP/R3R1K1 w - - 4 15", good=("Qxg7#",), bad=(), points=(("Qxg7#", 100),), where="line"),
            ),
            way="C",
        ),
        # Lichess puzzle 2bHPJ (CC0), position before the blunder 14.hxg3. Depth 20: Rf2 0.477, hxg3 0.217, Bxc6 0.176, h3 0.173.
        KnowItem(
            id="ks-k20",
            type="applies",
            question="White to move. Black's queen is on h4 and a black knight has landed on g3, protected by the queen and attacking your rook on f1. What does the rule say?",
            fen="2krr3/ppp2ppp/2nb4/8/2PP3q/2NQPBn1/PP5P/R1B2RK1 w - - 0 14",
            options=(
                Option("14.Rf2: move the rook and leave the h-pawn in front of your king.", True, "The best move (50 points): hxg3 would take a piece but open the king."),
                Option("14.hxg3: take the knight; a piece is a piece.", False, "14...Qxg3+ and the queen is in front of your king with the h-pawn gone (loses 28)."),
                Option("14.Bxc6: take the other knight first.", False, "14...Nxf1 takes your rook (loses 30)."),
                Option("14.h3: give the king air.", False, "The knight on g3 still attacks your rook on f1 (loses 32)."),
            ),
            checks=(
                Check(fen="2krr3/ppp2ppp/2nb4/8/2PP3q/2NQPBn1/PP5P/R1B2RK1 w - - 0 14", good=("Rf2",), bad=("hxg3", "Bxc6", "h3"), points=(("Rf2", 50), ("hxg3", 22), ("Bxc6", 20), ("h3", 18)), where="line"),
                Check(fen="2krr3/ppp2ppp/2nb4/8/2PP3q/2NQPBP1/PP6/R1B2RK1 b - - 0 14", good=("Qxg3+",), bad=(), points=(("Qxg3+", 81),), where="line"),
                Check(fen="2krr3/ppp2ppp/2Bb4/8/2PP3q/2NQP1n1/PP5P/R1B2RK1 b - - 0 14", good=("Nxf1",), bad=(), points=(("Nxf1", 82),), where="line"),
            ),
            way="B",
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
    # d20: Qxh7 loses 81 for White (best h3, 82 -> 0).
    #   15... Qxh2#; owner moves are the engine's best, replies best; proof: checkmate on owner move 1.
    ExplainItem(
        id="ks-e01",
        fen_before="r1b1k3/ppp2p1p/2p4b/3PP2q/2P3n1/6P1/PPQ2PBP/RN3RK1 w q - 1 15",
        bad_uci="c2h7",
        line=("h5h2",),
        goal=Goal(kind="mate", moves=1),
        max_moves=2,
        source="own:https://www.chess.com/game/live/170380047788",
        side_note="You play Black here: your opponent's side in your game of Jun 18 2026.",
    ),
    # d20: c3 loses 64 for White (best Qe2, 64 -> 0).
    #   5... Qxf2#; owner moves are the engine's best, replies best; proof: checkmate on owner move 1.
    ExplainItem(
        id="ks-e02",
        fen_before="rnb1kb1r/pppp1ppp/8/4B3/3Pn2q/4P3/PPP2PPP/RN1QKBNR w KQkq - 1 5",
        bad_uci="c2c3",
        line=("h4f2",),
        goal=Goal(kind="mate", moves=1),
        max_moves=2,
        source="own:https://www.chess.com/game/live/122580618724",
        side_note="You play Black here: your opponent's side in your game of Feb 2 2025.",
    ),
    # d20: Nxe4 loses 82 for Black (best b5, 82 -> 0).
    #   12. Qxh7#; owner moves are the engine's best, replies best; proof: checkmate on owner move 1.
    ExplainItem(
        id="ks-e03",
        fen_before="rn3rk1/ppp1qpbp/3p1np1/6N1/N2pP3/7Q/PPP2PPP/R1B2RK1 b - - 1 11",
        bad_uci="f6e4",
        line=("h3h7",),
        goal=Goal(kind="mate", moves=1),
        max_moves=2,
        source="own:https://www.chess.com/game/live/122517942756",
        side_note="You play White here: your opponent's side in your game of Jan 30 2025.",
    ),
    # d20: Nxd8 loses 76 for Black (best h6, 76 -> 0).
    #   14. Rxh7#; owner moves are the engine's best, replies best; proof: checkmate on owner move 1.
    ExplainItem(
        id="ks-e04",
        fen_before="r2B1r1k/ppp2pbp/2np1Np1/4p3/3P4/6P1/PPP2PP1/3K1BNR b - - 0 13",
        bad_uci="c6d8",
        line=("h1h7",),
        goal=Goal(kind="mate", moves=1),
        max_moves=2,
        source="own:https://www.chess.com/game/live/94154418734",
        side_note="You play White here: your opponent's side in your game of Nov 29 2023.",
    ),
    # d20: b6 loses 46 for Black (best d5, 47 -> 0).
    #   5. Bxf7#; owner moves are the engine's best, replies best; proof: checkmate on owner move 1.
    ExplainItem(
        id="ks-e05",
        fen_before="r1bqkb1r/ppppnppp/2n5/4p1N1/2B1P3/8/PPPP1PPP/RNBQK2R b KQkq - 5 4",
        bad_uci="b7b6",
        line=("c4f7",),
        goal=Goal(kind="mate", moves=1),
        max_moves=2,
        source="own:https://www.chess.com/game/live/70588912405",
        side_note="You play White here: your opponent's side in your game of Feb 19 2023.",
    ),
    # d20: b5 loses 60 for Black (best Kc8, 60 -> 0).
    #   22. Re8#; owner moves are the engine's best, replies best; proof: checkmate on owner move 1.
    ExplainItem(
        id="ks-e06",
        fen_before="r2k4/p1p4p/1p1p1Np1/8/P1r2B2/8/2P3PP/3KR3 b - - 1 21",
        bad_uci="b6b5",
        line=("e1e8",),
        goal=Goal(kind="mate", moves=1),
        max_moves=2,
        source="own:https://www.chess.com/game/live/95740130988",
        side_note="You play White here: your opponent's side in your game of Dec 12 2023.",
    ),
    # d20: Rc8 loses 38 for Black (best Nc6, 39 -> 0).
    #   11. Nd6#; owner moves are the engine's best, replies best; proof: checkmate on owner move 1.
    ExplainItem(
        id="ks-e07",
        fen_before="r2qkb1r/pp1bn1pp/5p2/4p3/2NQP3/8/PPP2PPP/R1B1KB1R b KQkq - 2 10",
        bad_uci="a8c8",
        line=("c4d6",),
        goal=Goal(kind="mate", moves=1),
        max_moves=2,
        source="own:https://www.chess.com/game/live/67771861833",
        side_note="You play White here: your opponent's side in your game of Jan 18 2023.",
    ),
    # d20: gxh6 loses 49 for Black (best Kh8, 56 -> 7).
    #   16. Qg4+ Qg5 17. hxg5 Rfe8; owner moves are the engine's best, replies best; proof: +9 on the board after owner move 2 and the reply.
    ExplainItem(
        id="ks-e08",
        fen_before="3r1rk1/pbpnqppp/1p2p2N/8/7P/2B5/PPP1QPP1/4KB1R b K - 1 15",
        bad_uci="g7h6",
        line=("e2g4", "e7g5", "h4g5", "f8e8"),
        goal=Goal(kind="material", points=9),
        max_moves=3,
        source="lichess:4IP54",
        side_note="You play White here: a position from a Lichess puzzle.",
    ),
    # d20: bxc3 loses 40 for White (best Bc4, 57 -> 18).
    #   19... Qa3+ 20. Qb2 Rd1+ 21. Kxd1 Qxb2 22. Bxf6; owner moves are the engine's best, replies best; proof: +3 on the board after owner move 3 and the reply.
    ExplainItem(
        id="ks-e10",
        fen_before="3r2k1/ppp1q2p/2n1bp2/1Q6/4P2B/2b2N2/PP3P1P/2K2B1R w - - 0 19",
        bad_uci="b2c3",
        line=("e7a3", "b5b2", "d8d1", "c1d1", "a3b2", "h4f6"),
        goal=Goal(kind="material", points=3),
        max_moves=4,
        source="lichess:j5HWW",
        side_note="You play Black here: a position from a Lichess puzzle.",
    ),
    # d20: Rb1 loses 50 for White (best Qxe6+, 68 -> 18).
    #   33... Qxb1+ 34. Nxb1 Rxb1+ 35. Qf1 Rxf1+ 36. Kxf1; owner moves are the engine's best, replies best; proof: +3 on the board after owner move 3 and the reply.
    ExplainItem(
        id="ks-e11",
        fen_before="1r4k1/pq6/2b1p2n/2P2p2/2QPpPp1/2N1P1Pp/7P/5RKN w - - 2 33",
        bad_uci="f1b1",
        line=("b7b1", "c3b1", "b8b1", "c4f1", "b1f1", "g1f1"),
        goal=Goal(kind="material", points=3),
        max_moves=4,
        source="lichess:8oKmL",
        side_note="You play Black here: a position from a Lichess puzzle.",
    ),
    # d20: Ba3 loses 72 for White (best Rxd6, 88 -> 16).
    #   34... Rxd1+ 35. Rxd1 Rxd1+ 36. Bc1; owner moves are the engine's best, replies best; proof: +5 on the board after owner move 2 and the reply.
    ExplainItem(
        id="ks-e12",
        fen_before="3r4/5k1p/3rpp2/p5p1/Bn6/1P3P2/1BP3PP/1K1RR3 w - - 2 34",
        bad_uci="b2a3",
        line=("d6d1", "e1d1", "d8d1", "a3c1"),
        goal=Goal(kind="material", points=5),
        max_moves=3,
        source="lichess:wlsRB",
        side_note="You play Black here: a position from a Lichess puzzle.",
    ),
    # d20: g4 loses 46 for White (best Rxe7, 62 -> 16).
    #   30... Qxf3 31. Rxf3 Rxe1+ 32. Kf2; owner moves are the engine's best, replies best; proof: +5 on the board after owner move 2 and the reply.
    ExplainItem(
        id="ks-e13",
        fen_before="5n2/1r2rpkp/3p1p2/1BpP3P/P4P2/5QPq/8/4RRK1 w - - 3 30",
        bad_uci="g3g4",
        line=("h3f3", "f1f3", "e7e1", "g1f2"),
        goal=Goal(kind="material", points=5),
        max_moves=3,
        source="lichess:t0Tvr",
        side_note="You play Black here: a position from a Lichess puzzle.",
    ),
    # d20: Ngf6 loses 48 for Black (best Ndf6, 48 -> 0).
    #   6. Nd6#; owner moves are the engine's best, replies best; proof: checkmate on owner move 1.
    ExplainItem(
        id="ks-e14",
        fen_before="r1bqkbnr/pp1npppp/2p5/8/3PN3/8/PPP1QPPP/R1B1KBNR b KQkq - 2 5",
        bad_uci="g8f6",
        line=("e4d6",),
        goal=Goal(kind="mate", moves=1),
        max_moves=2,
        source="constructed",
        side_note="You play White here: a known opening trap.",
    ),
    # d20: Ke7 loses 52 for Black (best Nc6, 52 -> 0).
    #   3. Qxe5#; owner moves are the engine's best, replies best; proof: checkmate on owner move 1.
    ExplainItem(
        id="ks-e15",
        fen_before="rnbqkbnr/pppp1ppp/8/4p2Q/4P3/8/PPPP1PPP/RNB1KBNR b KQkq - 1 2",
        bad_uci="e8e7",
        line=("h5e5",),
        goal=Goal(kind="mate", moves=1),
        max_moves=2,
        source="constructed",
        side_note="You play White here: a known opening trap.",
    ),
    # d20: Kh1 loses 49 for White (best Bc5, 62 -> 13).
    #   37... Qf1+ 38. Qxf1 Rxf1+ 39. Bg1 Rxb1 40. h4; owner moves are the engine's best, replies best; proof: +3 on the board after owner move 3 and the reply.
    ExplainItem(
        id="ks-e18",
        fen_before="5r2/7k/p5pp/Pp1p1q2/1PpBp3/2P3bP/4R1P1/1B1Q2K1 w - - 3 37",
        bad_uci="g1h1",
        line=("f5f1", "d1f1", "f8f1", "d4g1", "f1b1", "h3h4"),
        goal=Goal(kind="material", points=3),
        max_moves=4,
        source="lichess:VuLu1",
        side_note="You play Black here: a position from a Lichess puzzle.",
    ),
    # d20: Nd3 loses 63 for Black (best Nc6, 76 -> 13).
    #   25. Rxe8+ Rxe8 26. Qxe8+ Kh7; owner moves are the engine's best, replies best; proof: +5 on the board after owner move 2 and the reply.
    ExplainItem(
        id="ks-e19",
        fen_before="r3r1k1/pp3pp1/1q5p/3pn3/Q2P1B2/P7/1P4PP/2R1R1K1 b - - 0 24",
        bad_uci="e5d3",
        line=("e1e8", "a8e8", "a4e8", "g8h7"),
        goal=Goal(kind="material", points=5),
        max_moves=3,
        source="lichess:S4mRl",
        side_note="You play White here: a position from a Lichess puzzle.",
    ),
    # d20: O-O loses 63 for Black (best Qf6, 76 -> 13).
    #   11. Bxh7+ Kxh7 12. Qxd4 Ne5; owner moves are the engine's best, replies best; proof: +7 on the board after owner move 2 and the reply.
    ExplainItem(
        id="ks-e20",
        fen_before="r1b1k2r/pp1n1ppp/2pb4/3p4/3q4/P1NB3P/1PPQ1PP1/R3K1NR b KQkq - 2 10",
        bad_uci="e8g8",
        line=("d3h7", "g8h7", "d2d4", "d7e5"),
        goal=Goal(kind="material", points=7),
        max_moves=3,
        source="lichess:ewHTa",
        side_note="You play White here: a position from a Lichess puzzle.",
    ),
    # d20: Kc8 loses 64 for Black (best Kd8, 79 -> 15).
    #   23. Nxd6+ cxd6 24. Rxe8+ Rxe8 25. Rxe8+ Kd7; owner moves are the engine's best, replies best; proof: +3 on the board after owner move 3 and the reply.
    ExplainItem(
        id="ks-e21",
        fen_before="4r2r/pppk3p/1n1p2p1/8/4N3/8/PPP1R1P1/2K1R3 b - - 4 22",
        bad_uci="d7c8",
        line=("e4d6", "c7d6", "e2e8", "h8e8", "e1e8", "c8d7"),
        goal=Goal(kind="material", points=3),
        max_moves=4,
        source="lichess:c0T8y",
        side_note="You play White here: a position from a Lichess puzzle.",
    ),
    # d20: Qd5 loses 40 for Black (best Qe7, 54 -> 15).
    #   23. Nf6+ Rxf6 24. Qxd5+ Kh8; owner moves are the engine's best, replies best; proof: +6 on the board after owner move 2 and the reply.
    ExplainItem(
        id="ks-e22",
        fen_before="1r3rk1/6pp/p2q2n1/1p2p3/2pPNp2/2P2Q2/PP3PPP/3R1K1R b - - 3 22",
        bad_uci="d6d5",
        line=("e4f6", "f8f6", "f3d5", "g8h8"),
        goal=Goal(kind="material", points=6),
        max_moves=3,
        source="lichess:u8Lmv",
        side_note="You play White here: a position from a Lichess puzzle.",
    ),
    # d20: Nd5 loses 61 for Black (best c4, 75 -> 14).
    #   24. Rxe8+ Rxe8 25. Qxe8+ Kh7; owner moves are the engine's best, replies best; proof: +5 on the board after owner move 2 and the reply.
    ExplainItem(
        id="ks-e23",
        fen_before="1r2r2k/2pq2p1/5n1p/p1p1Rb2/Pp6/1P1P1N1P/2P1QPP1/4R1K1 b - - 6 23",
        bad_uci="f6d5",
        line=("e5e8", "b8e8", "e2e8", "h8h7"),
        goal=Goal(kind="material", points=5),
        max_moves=3,
        source="lichess:VJCAT",
        side_note="You play White here: a position from a Lichess puzzle.",
    ),
    # d20: Bxb1 loses 70 for Black (best a5, 83 -> 14).
    #   21. Qxe8+ Rxe8 22. Rxe8+ Bf8 23. Bxf8 h6; owner moves are the engine's best, replies best; proof: +4 on the board after owner move 3 and the reply.
    ExplainItem(
        id="ks-e24",
        fen_before="r3r1k1/pp3pbp/1qp3p1/3p4/1B1Pb3/P1P2N1P/1P2QPP1/1R2R1K1 b - - 0 20",
        bad_uci="e4b1",
        line=("e2e8", "a8e8", "e1e8", "g7f8", "b4f8", "h7h6"),
        goal=Goal(kind="material", points=4),
        max_moves=4,
        source="lichess:IZK7p",
        side_note="You play White here: a position from a Lichess puzzle.",
    ),
    # d20: Re8 loses 39 for Black (best Bxe4, 53 -> 14).
    #   17. Bh7+ Kh8 18. Rxe7 Rxe7; owner moves are the engine's best, replies best; proof: +4 on the board after owner move 2 and the reply.
    ExplainItem(
        id="ks-e25",
        fen_before="rn3rk1/pbp1qpp1/1p5p/8/4B3/P7/2Q2PPP/R1B1R1K1 b - - 0 16",
        bad_uci="f8e8",
        line=("e4h7", "g8h8", "e1e7", "e8e7"),
        goal=Goal(kind="material", points=4),
        max_moves=3,
        source="lichess:ecVBX",
        side_note="You play White here: a position from a Lichess puzzle.",
    ),
    # d20: Nd4 loses 43 for White (best d4, 62 -> 19).
    #   23... Qxf1+ 24. Qxf1 Rxf1+ 25. Kxf1 cxd4 26. cxd4; owner moves are the engine's best, replies best; proof: +2 on the board after owner move 3 and the reply.
    ExplainItem(
        id="ks-e26",
        fen_before="5rk1/pb6/1p2p1p1/2ppPq1p/8/2PP1N2/PP2Q1PP/5RK1 w - - 0 23",
        bad_uci="f3d4",
        line=("f5f1", "e2f1", "f8f1", "g1f1", "c5d4", "c3d4"),
        goal=Goal(kind="material", points=2),
        max_moves=4,
        source="lichess:4N3GJ",
        side_note="You play Black here: a position from a Lichess puzzle.",
    ),
    # d20: Qxd4 loses 42 for Black (best g6, 52 -> 10).
    #   12. Bxh7+ Kxh7 13. Qxd4 f5; owner moves are the engine's best, replies best; proof: +7 on the board after owner move 2 and the reply.
    ExplainItem(
        id="ks-e27",
        fen_before="rn1q1rk1/pp2bppp/2p2p2/8/3P4/3B1P1P/PPP2P2/R1BQ1RK1 b - - 0 11",
        bad_uci="d8d4",
        line=("d3h7", "g8h7", "d1d4", "f6f5"),
        goal=Goal(kind="material", points=7),
        max_moves=3,
        source="lichess:DWoJ0",
        side_note="You play White here: a position from a Lichess puzzle.",
    ),
    # d20: Be4 loses 39 for Black (best g6, 52 -> 13).
    #   18. Nxf6+ gxf6 19. Qxe4 f5; owner moves are the engine's best, replies best; proof: +3 on the board after owner move 2 and the reply.
    ExplainItem(
        id="ks-e28",
        fen_before="r2q1rk1/1b3pp1/4pn1p/ppp5/3P2N1/3QP1P1/PPB2PP1/R4RK1 b - - 1 17",
        bad_uci="b7e4",
        line=("g4f6", "g7f6", "d3e4", "f6f5"),
        goal=Goal(kind="material", points=3),
        max_moves=3,
        source="lichess:0A3xr",
        side_note="You play White here: a position from a Lichess puzzle.",
    ),
    # d20: Qxf4 loses 51 for Black (best Bxe5, 83 -> 33).
    #   25. Rxd8+ Rxd8 26. Qxd8+ Kh7; owner moves are the engine's best, replies best; proof: +5 on the board after owner move 2 and the reply.
    ExplainItem(
        id="ks-e29",
        fen_before="2rr2k1/5pb1/1p2p1p1/p3N2p/Pn1q1B1P/R7/1P1R1PP1/3Q2K1 b - - 1 24",
        bad_uci="d4f4",
        line=("d2d8", "c8d8", "d1d8", "g8h7"),
        goal=Goal(kind="material", points=5),
        max_moves=3,
        source="lichess:5VM40",
        side_note="You play White here: a position from a Lichess puzzle.",
    ),
    # d20: Rf3 loses 71 for White (best Qxe8+, 100 -> 29).
    #   28... Re1+ 29. Rxe1 Qxe1+ 30. Kh2 Bxb5 31. Bf6; owner moves are the engine's best, replies best; proof: +9 on the board after owner move 3 and the reply.
    ExplainItem(
        id="ks-e30",
        fen_before="3Br1k1/5p1p/6p1/1Q6/8/2Pb2qP/1P4B1/R4RK1 w - - 1 28",
        bad_uci="f1f3",
        line=("e8e1", "a1e1", "g3e1", "g1h2", "d3b5", "d8f6"),
        goal=Goal(kind="material", points=9),
        max_moves=4,
        source="lichess:7sQze",
        side_note="You play Black here: a position from a Lichess puzzle.",
    ),
)

IDEA = Idea(
    key="king_safety",
    number=5,
    title="King safety",
    rule=RULE,
    why=WHY,
    applies=APPLIES,
    not_applies=NOT_APPLIES,
    lessons=LESSONS,
    know=KNOW,
    explain=EXPLAIN,
    spot_file="king_safety.json",
    habit="Before a pawn move next to your king, or moving a piece away from it, ask which line it opens.",
    review=REVIEWS["king_safety"],
)
