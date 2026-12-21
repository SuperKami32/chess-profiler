"""Idea 2, checks, captures and threats: fixed lesson and test content, checked before it ships.

Written 2026-12-20 from the brief (scratchpad mastery/ideas-brief.md) and the owner-approved design
docs/superpowers/specs/2026-12-20-idea-mastery-design.md. Every teaching sentence is a Claim with a
label (see openings_cards.LABELS): engine, measured or coach. Engine claims carry their Checks.

Engine numbers are Stockfish 16, one thread, win chance x 100 for the side to move in the Check fen:
  - lesson steps: depth 18 (also searched at depth 16 when written; both numbers are in the comments);
  - Know checks: depth 20;
  - Explain lines: the punisher moves are within PASS_TOLERANCE of the best at depth 18 and 20, the
    defender moves are the depth-18 best, and the line was replayed as the Explain test does
    (depth 16, stored replies) to check the proof is reached within max_moves.

A lesson Goal is measured like an Explain goal: from the position after the leading "bad" step (or
from fen when the first step is not "bad"), by drills.settle on the remaining steps, for the side that
plays the "good" steps. try_from holds step indexes: the owner may try a move in the position before
that step.

Measured numbers come from the brief: 241 standard games, 2023-01-18 to 2026-12-19, analysis cache at
depth 12 and refutations at depth 14. The adversarial ChatGPT review is recorded in reviews.py.
"""

from src.trainer.ideas import (
    ExplainItem, Goal, Idea, KnowItem, Lesson, LessonPosition, Option, Step,
)
from src.trainer.openings_cards import Check, Claim
from src.trainer.ideas.reviews import REVIEWS

CHECKED_ON = "2026-12-20"
ENGINE_NOTE = "Stockfish 16: lesson steps depth 18, Know checks depth 20, Explain lines depth 18 (replayed at 16)"

RULE = Claim("Before every move, list every check, capture and threat on the board: first your opponent's, then your own. Follow the forcing ones to the end, and only then choose your move.", "coach")

WHY = (
    Claim("A check has to be answered at once, and a capture or a threat to win a piece nearly always has to be answered too. So after a forcing move the other side has only a few sensible replies, and you can follow the line to its end.", "coach"),
    Claim("A quiet move gives the other side a free move. If one of your pieces is loose or your king is open, that free move is the one they use against it; if theirs is, it is the move they use to fix it.", "coach"),
    Claim("Their forcing moves come first because they can cancel your plan: if their next move wins your queen, the attack you were planning never happens.", "coach"),
    Claim("Finding a forcing move is not the same as playing it. A check that lets the king walk away, or that puts the checking piece where it can be taken, gives away time or the piece.", "coach"),
    Claim("In your games, 337 of 599 big mistakes (56%) came in positions where the best move was a check or a capture.", "measured"),
    Claim("In 259 of those 599 (43%), a threat was already on the board before your move.", "measured"),
    Claim("Mate in one was missed 72 of 119 times, and in 49 of those 72 no check was played at all.", "measured"),
    Claim("Moves that missed a mate in one were played about as fast as your other moves: median 5.7 seconds against 5.9.", "measured"),
    Claim("So time is not what is missing: the list is. It takes a few seconds once it is a habit.", "coach"),
)

APPLIES = "Every move, before any plan. It matters most when a king is open, when a piece is loose, and right after the opponent's move puts a piece on a new square or opens a line."

NOT_APPLIES = "The habit never switches off, but the list can be quick: when no piece is loose and neither king is open, a quiet plan is fine. And a move on the list is not an order: a check or capture that wins nothing at the end of its line is just a move, and sometimes a losing one. The near misses: 'look for checks only when attacking the king', 'play every check', 'look at your own moves first', 'a capture only counts if it wins material at once', and 'a threat is only a piece attacked right now'."

HABIT = "Before each move: their checks, captures and threats, then yours, then choose."

# ---- Way A: The three questions ----
LESSON_A = Lesson(
    way="A",
    title="The three questions",
    angle="Rule first: the rule, then three positions where one forcing move decides the game.",
    intro=(
        Claim("Three kinds of move force a reply: a check, a capture, and a threat (a move that wins something or mates next move if it is ignored).", "coach"),
        Claim("Every move, ask in this order: what are their checks, captures and threats? Then: what are mine?", "coach"),
        Claim("In each position below one side makes a move that ignores the list. Run the list yourself before you step on.", "coach"),
    ),
    positions=(
        LessonPosition(
            fen="5r2/p4kpp/Pp3p2/1N6/4PP2/5KPP/1P6/8 b - - 2 33",
            question="Black to move plays ...Rc8. After it, White is to move: what are White's checks?",
            # Line: 33... Rc8 34. Nd6+ Ke6 35. Nxc8 Kd7 36. Nxa7 h5
            steps=(
                # Rc8 (bad): depth 16 best 58 vs 11; depth 18 best 57 vs 10
                Step(
                    uci="f8c8",
                    text=Claim(
                        "33...Rc8? puts the rook where a knight check can also hit it: from d6 the knight would attack both f7 and c8. Rd8 or Kg8 was best.",
                        "engine",
                        checks=(
                            Check(
                                fen="5r2/p4kpp/Pp3p2/1N6/4PP2/5KPP/1P6/8 b - - 2 33",
                                good=("Rd8", "Kg8", "Kg6"),
                                bad=("Rc8",),
                                points=(("Rd8", 57), ("Kg8", 57), ("Kg6", 56), ("Rc8", 10)),
                                where="line",
                            ),
                        ),
                    ),
                    role="bad",
                    marks=("c8",),
                ),
                # Nd6+ (good): depth 16 best 91 vs 90; depth 18 best 91 vs 91
                Step(
                    uci="b5d6",
                    text=Claim(
                        "34.Nd6+ checks the king on f7 and attacks the rook on c8 at the same time: a fork with check.",
                        "engine",
                        checks=(
                            Check(
                                fen="2r5/p4kpp/Pp3p2/1N6/4PP2/5KPP/1P6/8 w - - 3 34",
                                good=("Nd6+",),
                                points=(("Nd6+", 91),),
                                where="line",
                            ),
                        ),
                    ),
                    role="good",
                    marks=("d6", "f7", "c8"),
                ),
                # Ke6 (reply): depth 16 best 9 vs 9; depth 18 best 8 vs 8
                Step(
                    uci="f7e6",
                    text=Claim(
                        "The king has to answer the check first, so the rook gets no move to escape.",
                        "engine",
                        checks=(
                            Check(
                                fen="2r5/p4kpp/Pp1N1p2/8/4PP2/5KPP/1P6/8 b - - 4 34",
                                good=("Ke7", "Kf8", "Ke6"),
                                points=(("Ke7", 8), ("Kf8", 8), ("Ke6", 8)),
                                where="line",
                            ),
                        ),
                    ),
                    role="reply",
                    marks=(),
                ),
                # Nxc8 (good): depth 16 best 92 vs 92; depth 18 best 92 vs 93
                Step(
                    uci="d6c8",
                    text=Claim(
                        "35.Nxc8 takes the rook.",
                        "engine",
                        checks=(
                            Check(
                                fen="2r5/p5pp/Pp1Nkp2/8/4PP2/5KPP/1P6/8 w - - 5 35",
                                good=("Nxc8",),
                                points=(("Nxc8", 93),),
                                where="line",
                            ),
                        ),
                    ),
                    role="good",
                    marks=("c8",),
                ),
                # Kd7 (reply): depth 16 best 7 vs 7; depth 18 best 7 vs 7
                Step(
                    uci="e6d7",
                    text=Claim(
                        "35...Kd7 attacks the knight on c8.",
                        "engine",
                        checks=(
                            Check(
                                fen="2N5/p5pp/Pp2kp2/8/4PP2/5KPP/1P6/8 b - - 0 35",
                                good=("g5", "h5", "Kd7"),
                                points=(("g5", 7), ("h5", 7), ("Kd7", 7)),
                                where="line",
                            ),
                        ),
                    ),
                    role="reply",
                    marks=("c8",),
                ),
                # Nxa7 (good): depth 16 best 93 vs 93; depth 18 best 93 vs 93
                Step(
                    uci="c8a7",
                    text=Claim(
                        "36.Nxa7: the knight escapes and takes a pawn on the way.",
                        "engine",
                        checks=(
                            Check(
                                fen="2N5/p2k2pp/Pp3p2/8/4PP2/5KPP/1P6/8 w - - 1 36",
                                good=("Nxa7",),
                                points=(("Nxa7", 93),),
                                where="line",
                            ),
                        ),
                    ),
                    role="good",
                    marks=("a7",),
                ),
                # h5 (reply): depth 16 best 6 vs 6; depth 18 best 7 vs 6
                Step(
                    uci="h7h5",
                    text=Claim(
                        "White has won a rook and a pawn. One check on the list, a knight fork of king and rook, decided the game.",
                        "engine",
                        checks=(
                            Check(
                                fen="8/N2k2pp/Pp3p2/8/4PP2/5KPP/1P6/8 b - - 0 36",
                                good=("b5", "h6", "Kd6", "h5"),
                                points=(("b5", 7), ("h6", 6), ("Kd6", 6), ("h5", 6)),
                                where="line",
                            ),
                        ),
                    ),
                    role="reply",
                    marks=(),
                ),
            ),
            try_from=(1,),
            source="lichess:WMHNi",
            goal=Goal(kind="material", points=6),  # settled gain 6 at ply 6 of the remaining steps
        ),
        LessonPosition(
            fen="8/3Q4/3p2pk/3Pb3/8/1r4PK/8/8 w - - 2 45",
            question="White to move plays Qg4 next. After it, Black is to move: what are Black's captures?",
            # Line: 45. Qg4 Rxg3+ 46. Qxg3 Bxg3 47. Kg4 Be5
            steps=(
                # Qg4 (bad): depth 16 best 49 vs 8; depth 18 best 50 vs 8
                Step(
                    uci="d7g4",
                    text=Claim(
                        "45.Qg4? brings the queen after the black king, but on g4 it stands right in front of the pawn on g3, so a capture on g3 also hits the queen. A king move such as Kg2 kept the game level.",
                        "engine",
                        checks=(
                            Check(
                                fen="8/3Q4/3p2pk/3Pb3/8/1r4PK/8/8 w - - 2 45",
                                good=("Kg2", "Kh2", "Qe7"),
                                bad=("Qg4",),
                                points=(("Kg2", 50), ("Kh2", 50), ("Qe7", 49), ("Qg4", 8)),
                                where="line",
                            ),
                        ),
                    ),
                    role="bad",
                    marks=("g4", "g3"),
                ),
                # Rxg3+ (good): depth 16 best 92 vs 92; depth 18 best 93 vs 93
                Step(
                    uci="b3g3",
                    text=Claim(
                        "45...Rxg3+ takes the pawn with check. The bishop on e5 guards g3, so the king cannot take the rook.",
                        "engine",
                        checks=(
                            Check(
                                fen="8/8/3p2pk/3Pb3/6Q1/1r4PK/8/8 b - - 3 45",
                                good=("Rxg3+",),
                                points=(("Rxg3+", 93),),
                                where="line",
                            ),
                        ),
                    ),
                    role="good",
                    marks=("g3", "e5"),
                ),
                # Qxg3 (reply): depth 16 best 7 vs 7; depth 18 best 7 vs 7
                Step(
                    uci="g4g3",
                    text=Claim(
                        "Any king move lets the rook take the queen on g4, so White takes the rook.",
                        "engine",
                        checks=(
                            Check(
                                fen="8/8/3p2pk/3Pb3/6Q1/6rK/8/8 w - - 0 46",
                                good=("Qxg3",),
                                points=(("Qxg3", 7),),
                                where="line",
                            ),
                        ),
                    ),
                    role="reply",
                    marks=(),
                ),
                # Bxg3 (good): depth 16 best 93 vs 93; depth 18 best 93 vs 93
                Step(
                    uci="e5g3",
                    text=Claim(
                        "46...Bxg3 takes the queen: a rook given, a queen won.",
                        "engine",
                        checks=(
                            Check(
                                fen="8/8/3p2pk/3Pb3/8/6QK/8/8 b - - 0 46",
                                good=("Bxg3",),
                                points=(("Bxg3", 93),),
                                where="line",
                            ),
                        ),
                    ),
                    role="good",
                    marks=("g3",),
                ),
                # Kg4 (reply): depth 16 best 7 vs 7; depth 18 best 7 vs 7
                Step(
                    uci="h3g4",
                    text=Claim(
                        "47.Kg4 attacks the bishop.",
                        "engine",
                        checks=(
                            Check(
                                fen="8/8/3p2pk/3P4/8/6bK/8/8 w - - 0 47",
                                good=("Kg2", "Kxg3", "Kg4"),
                                points=(("Kg2", 7), ("Kxg3", 6), ("Kg4", 7)),
                                where="line",
                            ),
                        ),
                    ),
                    role="reply",
                    marks=(),
                ),
                # Be5 (good): depth 16 best 93 vs 93; depth 18 best 93 vs 93
                Step(
                    uci="g3e5",
                    text=Claim(
                        "47...Be5: the bishop steps back, and Black has a bishop against nothing.",
                        "engine",
                        checks=(
                            Check(
                                fen="8/8/3p2pk/3P4/6K1/6b1/8/8 b - - 1 47",
                                good=("Bh2", "Be1", "Be5"),
                                points=(("Bh2", 93), ("Be1", 93), ("Be5", 93)),
                                where="line",
                            ),
                        ),
                    ),
                    role="good",
                    marks=(),
                ),
            ),
            try_from=(1,),
            source="lichess:1CIJg",
            goal=Goal(kind="material", points=5),  # settled gain 5 at ply 5 of the remaining steps
        ),
        LessonPosition(
            fen="r3kb1r/p4ppp/1pn1p3/5q2/3P4/1Qn1PP2/PP5P/R1B1KBNR w KQkq - 0 14",
            question="White to move. The black knight on c3 can be taken by the queen or by the b-pawn. Before you take, ask what Black can do after each capture.",
            # Line: 14. Qxc3 Bb4 15. Bd2 Bxc3 16. Bxc3 O-O
            steps=(
                # Qxc3 (bad): depth 16 best 83 vs 17; depth 18 best 85 vs 18
                Step(
                    uci="b3c3",
                    text=Claim(
                        "14.Qxc3? takes the knight with the queen. 14.bxc3 was best: after it the queen is still safe.",
                        "engine",
                        checks=(
                            Check(
                                fen="r3kb1r/p4ppp/1pn1p3/5q2/3P4/1Qn1PP2/PP5P/R1B1KBNR w KQkq - 0 14",
                                good=("bxc3",),
                                bad=("Qxc3",),
                                points=(("bxc3", 86), ("Qxc3", 18)),
                                where="line",
                            ),
                        ),
                    ),
                    role="bad",
                    marks=("c3",),
                ),
                # Bb4 (good): depth 16 best 81 vs 81; depth 18 best 81 vs 81
                Step(
                    uci="f8b4",
                    text=Claim(
                        "14...Bb4 is not a check and not a capture. It is a threat: the bishop pins the queen to the king on e1, so the queen may only move along the diagonal, and Qxb4 loses it to the knight on c6.",
                        "engine",
                        checks=(
                            Check(
                                fen="r3kb1r/p4ppp/1pn1p3/5q2/3P4/2Q1PP2/PP5P/R1B1KBNR b KQkq - 0 14",
                                good=("Bb4",),
                                points=(("Bb4", 81),),
                                where="line",
                            ),
                        ),
                    ),
                    role="good",
                    marks=("b4", "c3", "e1"),
                ),
                # Bd2 (reply): depth 16 best 19 vs 18; depth 18 best 18 vs 18
                Step(
                    uci="c1d2",
                    text=Claim(
                        "15.Bd2 adds a defender, but the queen is still lost.",
                        "engine",
                        checks=(
                            Check(
                                fen="r3k2r/p4ppp/1pn1p3/5q2/1b1P4/2Q1PP2/PP5P/R1B1KBNR w KQkq - 1 15",
                                good=("Nh3", "Ne2", "Bd2"),
                                points=(("Nh3", 18), ("Ne2", 18), ("Bd2", 18)),
                                where="line",
                            ),
                        ),
                    ),
                    role="reply",
                    marks=(),
                ),
                # Bxc3 (good): depth 16 best 82 vs 82; depth 18 best 82 vs 82
                Step(
                    uci="b4c3",
                    text=Claim(
                        "15...Bxc3 takes the queen.",
                        "engine",
                        checks=(
                            Check(
                                fen="r3k2r/p4ppp/1pn1p3/5q2/1b1P4/2Q1PP2/PP1B3P/R3KBNR b KQkq - 2 15",
                                good=("Bxc3",),
                                points=(("Bxc3", 82),),
                                where="line",
                            ),
                        ),
                    ),
                    role="good",
                    marks=("c3",),
                ),
                # Bxc3 (reply): depth 16 best 18 vs 18; depth 18 best 18 vs 18
                Step(
                    uci="d2c3",
                    text=Claim(
                        "16.Bxc3 takes the bishop back.",
                        "engine",
                        checks=(
                            Check(
                                fen="r3k2r/p4ppp/1pn1p3/5q2/3P4/2b1PP2/PP1B3P/R3KBNR w KQkq - 0 16",
                                good=("bxc3", "Bxc3"),
                                points=(("bxc3", 19), ("Bxc3", 18)),
                                where="line",
                            ),
                        ),
                    ),
                    role="reply",
                    marks=(),
                ),
                # O-O (good): depth 16 best 83 vs 82; depth 18 best 83 vs 83
                Step(
                    uci="e8g8",
                    text=Claim(
                        "16...O-O. Black gave a knight and a bishop and won the queen.",
                        "engine",
                        checks=(
                            Check(
                                fen="r3k2r/p4ppp/1pn1p3/5q2/3P4/2B1PP2/PP5P/R3KBNR b KQkq - 0 16",
                                good=("b5", "Ne7", "O-O"),
                                points=(("b5", 82), ("Ne7", 81), ("O-O", 83)),
                                where="line",
                            ),
                        ),
                    ),
                    role="good",
                    marks=(),
                ),
            ),
            try_from=(0,),
            source="lichess:Veq0Q",
            goal=Goal(kind="material", points=6),  # settled gain 6 at ply 5 of the remaining steps
        ),
    ),
)

# ---- Way B: In your games ----
LESSON_B = Lesson(
    way="B",
    title="In your games",
    angle="Your own games: the move you played, the forcing move it allowed, and what the list would have shown.",
    intro=(
        Claim("In 337 of your 599 big mistakes the best move was a check or a capture.", "measured"),
        Claim("In each game below, the forcing move was on the board one move before it was played. Run the list at the first board, before you step on.", "coach"),
    ),
    positions=(
        LessonPosition(
            fen="r5k1/B2P1pb1/6pp/qp2p3/2p1n3/7P/PPP1NPP1/3R1RK1 b - - 0 21",
            question="Your game of Jul 20 2026. You are Black and ahead. The pawn on a2 is free. Before you take it: what are White's checks?",
            # Line: 21... Qxa2 22. d8=Q+ Rxd8 23. Rxd8+ Kh7 24. Be3
            steps=(
                # Qxa2 (bad): depth 16 best 84 vs 64; depth 18 best 84 vs 63
                Step(
                    uci="a5a2",
                    text=Claim(
                        "21...Qxa2? You took the pawn. 21...Rd8, blocking the d-pawn, was best.",
                        "engine",
                        checks=(
                            Check(
                                fen="r5k1/B2P1pb1/6pp/qp2p3/2p1n3/7P/PPP1NPP1/3R1RK1 b - - 0 21",
                                good=("Rd8", "Kh7", "f5"),
                                bad=("Qxa2",),
                                points=(("Rd8", 85), ("Kh7", 84), ("f5", 84), ("Qxa2", 63)),
                                where="line",
                            ),
                        ),
                    ),
                    role="bad",
                    marks=("a2",),
                ),
                # d8=Q+ (good): depth 16 best 36 vs 39; depth 18 best 35 vs 34
                Step(
                    uci="d7d8q",
                    text=Claim(
                        "22.d8=Q+: the pawn promotes with check. A pawn one step from the last rank is on the list every move.",
                        "engine",
                        checks=(
                            Check(
                                fen="r5k1/B2P1pb1/6pp/1p2p3/2p1n3/7P/qPP1NPP1/3R1RK1 w - - 0 22",
                                good=("d8=R+", "Ra1", "d8=Q+"),
                                points=(("d8=R+", 37), ("Ra1", 36), ("d8=Q+", 34)),
                                where="line",
                            ),
                        ),
                    ),
                    role="good",
                    marks=("d8", "g8"),
                ),
                # Rxd8 (reply): depth 16 best 64 vs 64; depth 18 best 62 vs 62
                Step(
                    uci="a8d8",
                    text=Claim(
                        "22...Rxd8: anything else leaves White with a new queen.",
                        "engine",
                        checks=(
                            Check(
                                fen="r2Q2k1/B4pb1/6pp/1p2p3/2p1n3/7P/qPP1NPP1/3R1RK1 b - - 0 22",
                                good=("Rxd8",),
                                points=(("Rxd8", 62),),
                                where="line",
                            ),
                        ),
                    ),
                    role="reply",
                    marks=(),
                ),
                # Rxd8+ (good): depth 16 best 40 vs 38; depth 18 best 39 vs 36
                Step(
                    uci="d1d8",
                    text=Claim(
                        "23.Rxd8+ takes back with check. White gave a pawn and won your rook.",
                        "engine",
                        checks=(
                            Check(
                                fen="3r2k1/B4pb1/6pp/1p2p3/2p1n3/7P/qPP1NPP1/3R1RK1 w - - 0 23",
                                good=("Rxd8+",),
                                points=(("Rxd8+", 36),),
                                where="line",
                            ),
                        ),
                    ),
                    role="good",
                    marks=("d8",),
                ),
                # Kh7 (reply): depth 16 best 64 vs 64; depth 18 best 62 vs 62
                Step(
                    uci="g8h7",
                    text=Claim(
                        "23...Kh7.",
                        "engine",
                        checks=(
                            Check(
                                fen="3R2k1/B4pb1/6pp/1p2p3/2p1n3/7P/qPP1NPP1/5RK1 b - - 0 23",
                                good=("Kh7",),
                                points=(("Kh7", 62),),
                                where="line",
                            ),
                        ),
                    ),
                    role="reply",
                    marks=(),
                ),
                # Be3 (good): depth 16 best 39 vs 35; depth 18 best 37 vs 36
                Step(
                    uci="a7e3",
                    text=Claim(
                        "24.Be3 saves the bishop from your queen. White has won a rook for a pawn.",
                        "engine",
                        checks=(
                            Check(
                                fen="3R4/B4pbk/6pp/1p2p3/2p1n3/7P/qPP1NPP1/5RK1 w - - 1 24",
                                good=("Rd7", "Be3"),
                                points=(("Rd7", 37), ("Be3", 36)),
                                where="line",
                            ),
                        ),
                    ),
                    role="good",
                    marks=(),
                ),
            ),
            try_from=(0,),
            source="own:https://www.chess.com/game/live/171850457134",
            goal=Goal(kind="material", points=4),  # settled gain 4 at ply 5 of the remaining steps
        ),
        LessonPosition(
            fen="r2qr1k1/ppp2pbp/2np2p1/8/2BPPB2/1QP2P1P/PP6/R4RK1 b - - 2 14",
            question="Your game of Jan 23 2025. You are Black. White's bishop on c4 and queen on b3 both aim at f7. What does White threaten?",
            # Line: 14... Qh4 15. Bxf7+ Kh8 16. Bxe8 Qxf4 17. Bd7
            steps=(
                # Qh4 (bad): depth 16 best 51 vs 35; depth 18 best 51 vs 33
                Step(
                    uci="d8h4",
                    text=Claim(
                        "14...Qh4? attacks the bishop on f4 but does nothing about the threat that was already on the board. 14...Qf6, guarding f7, was best.",
                        "engine",
                        checks=(
                            Check(
                                fen="r2qr1k1/ppp2pbp/2np2p1/8/2BPPB2/1QP2P1P/PP6/R4RK1 b - - 2 14",
                                good=("Qf6",),
                                bad=("Qh4",),
                                points=(("Qf6", 51), ("Qh4", 33)),
                                where="line",
                            ),
                        ),
                    ),
                    role="bad",
                    marks=("f7",),
                ),
                # Bxf7+ (good): depth 16 best 67 vs 67; depth 18 best 68 vs 67
                Step(
                    uci="c4f7",
                    text=Claim(
                        "15.Bxf7+ takes the pawn with check, and from f7 the bishop also attacks your rook on e8.",
                        "engine",
                        checks=(
                            Check(
                                fen="r3r1k1/ppp2pbp/2np2p1/8/2BPPB1q/1QP2P1P/PP6/R4RK1 w - - 3 15",
                                good=("Bxf7+",),
                                points=(("Bxf7+", 67),),
                                where="line",
                            ),
                        ),
                    ),
                    role="good",
                    marks=("f7", "g8", "e8"),
                ),
                # Kh8 (reply): depth 16 best 32 vs 32; depth 18 best 32 vs 31
                Step(
                    uci="g8h8",
                    text=Claim(
                        "15...Kh8: the king has to move first.",
                        "engine",
                        checks=(
                            Check(
                                fen="r3r1k1/ppp2Bbp/2np2p1/8/3PPB1q/1QP2P1P/PP6/R4RK1 b - - 0 15",
                                good=("Kf8", "Kh8"),
                                points=(("Kf8", 31), ("Kh8", 31)),
                                where="line",
                            ),
                        ),
                    ),
                    role="reply",
                    marks=(),
                ),
                # Bxe8 (good): depth 16 best 68 vs 67; depth 18 best 69 vs 70
                Step(
                    uci="f7e8",
                    text=Claim(
                        "16.Bxe8 takes the rook.",
                        "engine",
                        checks=(
                            Check(
                                fen="r3r2k/ppp2Bbp/2np2p1/8/3PPB1q/1QP2P1P/PP6/R4RK1 w - - 1 16",
                                good=("Bxe8",),
                                points=(("Bxe8", 70),),
                                where="line",
                            ),
                        ),
                    ),
                    role="good",
                    marks=("e8",),
                ),
                # Qxf4 (reply): depth 16 best 30 vs 30; depth 18 best 32 vs 32
                Step(
                    uci="h4f4",
                    text=Claim(
                        "16...Qxf4: you win the bishop on f4 back.",
                        "engine",
                        checks=(
                            Check(
                                fen="r3B2k/ppp3bp/2np2p1/8/3PPB1q/1QP2P1P/PP6/R4RK1 b - - 0 16",
                                good=("Qxf4",),
                                points=(("Qxf4", 32),),
                                where="line",
                            ),
                        ),
                    ),
                    role="reply",
                    marks=(),
                ),
                # Bd7 (good): depth 16 best 68 vs 70; depth 18 best 71 vs 70
                Step(
                    uci="e8d7",
                    text=Claim(
                        "17.Bd7: the bishop gets out. White has won a rook and a pawn for a bishop.",
                        "engine",
                        checks=(
                            Check(
                                fen="r3B2k/ppp3bp/2np2p1/8/3PPq2/1QP2P1P/PP6/R4RK1 w - - 0 17",
                                good=("Bd7",),
                                points=(("Bd7", 70),),
                                where="line",
                            ),
                        ),
                    ),
                    role="good",
                    marks=(),
                ),
            ),
            try_from=(0,),
            source="own:https://www.chess.com/game/live/131411939999",
            goal=Goal(kind="material", points=3),  # settled gain 3 at ply 5 of the remaining steps
        ),
        LessonPosition(
            fen="2kr1b1r/ppp2ppp/8/3p4/4b3/1QP2n1P/PP2BPK1/3R1R2 w - - 0 16",
            question="Your game of Jan 19 2023. You are White. A black knight stands on f3, next to your king. What are your captures, and what are Black's checks?",
            # Line: 16. Kh1 Nd2+ 17. f3 Nxb3 18. fxe4 Nc5
            steps=(
                # Kh1 (bad): depth 16 best 87 vs 13; depth 18 best 87 vs 11
                Step(
                    uci="g2h1",
                    text=Claim(
                        "16.Kh1? steps aside but leaves the knight where it is. Your capture 16.Bxf3 was best.",
                        "engine",
                        checks=(
                            Check(
                                fen="2kr1b1r/ppp2ppp/8/3p4/4b3/1QP2n1P/PP2BPK1/3R1R2 w - - 0 16",
                                good=("Bxf3",),
                                bad=("Kh1",),
                                points=(("Bxf3", 86), ("Kh1", 11)),
                                where="line",
                            ),
                        ),
                    ),
                    role="bad",
                    marks=("f3",),
                ),
                # Nd2+ (good): depth 16 best 89 vs 90; depth 18 best 89 vs 90
                Step(
                    uci="f3d2",
                    text=Claim(
                        "16...Nd2+ is a discovered check: the knight moves, and the bishop on e4 now checks your king on h1. From d2 the knight also attacks your queen on b3.",
                        "engine",
                        checks=(
                            Check(
                                fen="2kr1b1r/ppp2ppp/8/3p4/4b3/1QP2n1P/PP2BP2/3R1R1K b - - 1 16",
                                good=("Nd4+", "Nd2+"),
                                points=(("Nd4+", 89), ("Nd2+", 90)),
                                where="line",
                            ),
                        ),
                    ),
                    role="good",
                    marks=("d2", "e4", "h1", "b3"),
                ),
                # f3 (reply): depth 16 best 11 vs 11; depth 18 best 11 vs 10
                Step(
                    uci="f2f3",
                    text=Claim(
                        "17.f3 blocks the check.",
                        "engine",
                        checks=(
                            Check(
                                fen="2kr1b1r/ppp2ppp/8/3p4/4b3/1QP4P/PP1nBP2/3R1R1K w - - 2 17",
                                good=("f3",),
                                points=(("f3", 10),),
                                where="line",
                            ),
                        ),
                    ),
                    role="reply",
                    marks=(),
                ),
                # Nxb3 (good): depth 16 best 89 vs 90; depth 18 best 89 vs 89
                Step(
                    uci="d2b3",
                    text=Claim(
                        "17...Nxb3 takes your queen.",
                        "engine",
                        checks=(
                            Check(
                                fen="2kr1b1r/ppp2ppp/8/3p4/4b3/1QP2P1P/PP1nB3/3R1R1K b - - 0 17",
                                good=("Nxb3",),
                                points=(("Nxb3", 89),),
                                where="line",
                            ),
                        ),
                    ),
                    role="good",
                    marks=("b3",),
                ),
                # fxe4 (reply): depth 16 best 10 vs 11; depth 18 best 10 vs 10
                Step(
                    uci="f3e4",
                    text=Claim(
                        "18.fxe4 takes the bishop.",
                        "engine",
                        checks=(
                            Check(
                                fen="2kr1b1r/ppp2ppp/8/3p4/4b3/1nP2P1P/PP2B3/3R1R1K w - - 0 18",
                                good=("fxe4",),
                                points=(("fxe4", 10),),
                                where="line",
                            ),
                        ),
                    ),
                    role="reply",
                    marks=(),
                ),
                # Nc5 (good): depth 16 best 90 vs 90; depth 18 best 90 vs 89
                Step(
                    uci="b3c5",
                    text=Claim(
                        "18...Nc5: Black has won a queen for a bishop.",
                        "engine",
                        checks=(
                            Check(
                                fen="2kr1b1r/ppp2ppp/8/3p4/4P3/1nP4P/PP2B3/3R1R1K b - - 0 18",
                                good=("Nc5",),
                                points=(("Nc5", 89),),
                                where="line",
                            ),
                        ),
                    ),
                    role="good",
                    marks=(),
                ),
            ),
            try_from=(0,),
            source="own:https://www.chess.com/game/live/67894574707",
            goal=Goal(kind="material", points=6),  # settled gain 6 at ply 5 of the remaining steps
        ),
    ),
)

# ---- Way C: Same move, different result ----
LESSON_C = Lesson(
    way="C",
    title="Same move, different result",
    angle="Contrast: positions that look alike, where the forcing move works in one and fails in the other, so you see what decides it.",
    intro=(
        Claim("A forcing move on your list is a candidate, not an order. Before you play it, ask two more things: can the piece be taken where it lands, and what forcing move does the other side get after it?", "coach"),
    ),
    positions=(
        LessonPosition(
            fen="r3kb1r/ppp2ppp/8/3N4/8/8/PPP2PPP/R3K2R w KQkq - 0 1",
            question="White to move. Nxc7+ is a capture and a check, and from c7 the knight would attack the rook on a8. Can Black take the knight on c7?",
            # Line: 1. Nxc7+ Kd7 2. Nxa8 Kc6
            steps=(
                # Nxc7+ (good): depth 16 best 86 vs 86; depth 18 best 87 vs 87
                Step(
                    uci="d5c7",
                    text=Claim(
                        "1.Nxc7+. No black piece guards c7, so the check stands.",
                        "engine",
                        checks=(
                            Check(
                                fen="r3kb1r/ppp2ppp/8/3N4/8/8/PPP2PPP/R3K2R w KQkq - 0 1",
                                good=("Nxc7+",),
                                points=(("Nxc7+", 87),),
                                where="line",
                            ),
                        ),
                    ),
                    role="good",
                    marks=("c7", "e8", "a8"),
                ),
                # Kd7 (reply): depth 16 best 13 vs 14; depth 18 best 13 vs 13
                Step(
                    uci="e8d7",
                    text=Claim(
                        "1...Kd7: the king has to get out of check, and the rook on a8 gets no move.",
                        "engine",
                        checks=(
                            Check(
                                fen="r3kb1r/ppN2ppp/8/8/8/8/PPP2PPP/R3K2R b KQkq - 0 1",
                                good=("Kd8", "Ke7", "Kd7"),
                                points=(("Kd8", 12), ("Ke7", 12), ("Kd7", 13)),
                                where="line",
                            ),
                        ),
                    ),
                    role="reply",
                    marks=(),
                ),
                # Nxa8 (good): depth 16 best 87 vs 86; depth 18 best 87 vs 87
                Step(
                    uci="c7a8",
                    text=Claim(
                        "2.Nxa8 takes the rook.",
                        "engine",
                        checks=(
                            Check(
                                fen="r4b1r/ppNk1ppp/8/8/8/8/PPP2PPP/R3K2R w KQ - 1 2",
                                good=("Nxa8",),
                                points=(("Nxa8", 87),),
                                where="line",
                            ),
                        ),
                    ),
                    role="good",
                    marks=("a8",),
                ),
                # Kc6 (reply): depth 16 best 13 vs 13; depth 18 best 14 vs 14
                Step(
                    uci="d7c6",
                    text=Claim(
                        "2...Kc6 hems the knight in, but White has won a rook and a pawn and stays clearly better.",
                        "engine",
                        checks=(
                            Check(
                                fen="N4b1r/pp1k1ppp/8/8/8/8/PPP2PPP/R3K2R b KQ - 0 2",
                                good=("Bc5", "Bd6", "Kc6"),
                                points=(("Bc5", 14), ("Bd6", 13), ("Kc6", 14)),
                                where="line",
                            ),
                        ),
                    ),
                    role="reply",
                    marks=(),
                ),
            ),
            try_from=(0,),
            source="constructed",
            goal=Goal(kind="material", points=6),  # settled gain 6 at ply 4 of the remaining steps
        ),
        LessonPosition(
            fen="r3k2r/ppp2ppp/3b4/3N4/8/8/PPP2PPP/R3K2R w KQkq - 0 1",
            question="Almost the same position, but the black bishop stands on d6 instead of f8. Does Nxc7+ still work?",
            # Line: 1. Nxc7+ Bxc7 2. O-O-O
            steps=(
                # Nxc7+ (bad): depth 16 best 48 vs 18; depth 18 best 48 vs 18
                Step(
                    uci="d5c7",
                    text=Claim(
                        "1.Nxc7+? The same check, but now the bishop on d6 guards c7. A quiet move such as 1.g3 or 1.O-O-O was best.",
                        "engine",
                        checks=(
                            Check(
                                fen="r3k2r/ppp2ppp/3b4/3N4/8/8/PPP2PPP/R3K2R w KQkq - 0 1",
                                good=("g3", "O-O-O", "Ne3"),
                                bad=("Nxc7+",),
                                points=(("g3", 48), ("O-O-O", 48), ("Ne3", 48), ("Nxc7+", 18)),
                                where="line",
                            ),
                        ),
                    ),
                    role="bad",
                    marks=("c7", "d6"),
                ),
                # Bxc7 (good): depth 16 best 83 vs 84; depth 18 best 83 vs 83
                Step(
                    uci="d6c7",
                    text=Claim(
                        "1...Bxc7 takes the knight. A check from a guarded square wins nothing: the king never had to move.",
                        "engine",
                        checks=(
                            Check(
                                fen="r3k2r/ppN2ppp/3b4/8/8/8/PPP2PPP/R3K2R b KQkq - 0 1",
                                good=("Bxc7",),
                                points=(("Bxc7", 83),),
                                where="line",
                            ),
                        ),
                    ),
                    role="good",
                    marks=("c7",),
                ),
                # O-O-O (reply): depth 16 best 17 vs 18; depth 18 best 17 vs 17
                Step(
                    uci="e1c1",
                    text=Claim(
                        "2.O-O-O. White has a pawn for the knight.",
                        "engine",
                        checks=(
                            Check(
                                fen="r3k2r/ppb2ppp/8/8/8/8/PPP2PPP/R3K2R w KQkq - 0 2",
                                good=("O-O-O",),
                                points=(("O-O-O", 17),),
                                where="line",
                            ),
                        ),
                    ),
                    role="reply",
                    marks=(),
                ),
            ),
            try_from=(0,),
            source="constructed",
            goal=Goal(kind="material", points=3),  # settled gain 3 at ply 2 of the remaining steps
        ),
        LessonPosition(
            fen="4r1k1/5ppp/8/3n4/8/1N6/5PPP/3R2K1 w - - 0 1",
            question="White to move. The black knight on d5 is loose: no black piece guards it. Before you take it, what are Black's checks after Rxd5?",
            # Line: 1. Rxd5 Re1#
            steps=(
                # Rxd5 (bad): depth 16 best 50 vs 0; depth 18 best 50 vs 0
                Step(
                    uci="d1d5",
                    text=Claim(
                        "1.Rxd5?? takes the knight, but the rook leaves the first rank. Making room for the king first, with 1.f3, 1.g3 or 1.h4, was best.",
                        "engine",
                        checks=(
                            Check(
                                fen="4r1k1/5ppp/8/3n4/8/1N6/5PPP/3R2K1 w - - 0 1",
                                good=("f3", "g3", "h4"),
                                bad=("Rxd5",),
                                points=(("f3", 50), ("g3", 50), ("h4", 50), ("Rxd5", 0)),
                                where="line",
                            ),
                        ),
                    ),
                    role="bad",
                    marks=("d5", "d1"),
                ),
                # Re1# (good): depth 16 best 100 vs 100; depth 18 best 100 vs 100, mate 0
                Step(
                    uci="e8e1",
                    text=Claim(
                        "1...Re1# is checkmate: your own pawns on f2, g2 and h2 take the king's squares, and nothing can block or take the rook. With the pawn on h3 instead of h2 the king has a square after ...Re1+, and 1.Rxd5 simply wins the knight.",
                        "engine",
                        checks=(
                            Check(
                                fen="4r1k1/5ppp/8/3R4/8/1N6/5PPP/6K1 b - - 0 1",
                                good=("Re1#",),
                                points=(("Re1#", 100),),
                                where="line",
                            ),
                            Check(
                                fen="4r1k1/5ppp/8/3n4/8/1N5P/5PP1/3R2K1 w - - 0 1",
                                good=("Rxd5",),
                                points=(("Rxd5", 83),),
                                where="constructed",
                            ),
                        ),
                    ),
                    role="good",
                    marks=("e1", "f2", "g2", "h2"),
                ),
            ),
            try_from=(0,),
            source="constructed",
            goal=Goal(kind="mate", moves=1),  # mate in 1
        ),
    ),
)

KNOW = (
    KnowItem(
        id="fm-k01",
        type="rule",
        question="Which of these is the rule for every move?",
        fen=None,
        options=(
            Option("List their checks, captures and threats, then yours, and choose only after that.", True, "This is the rule: both sides' forcing moves, theirs first, before any plan."),
            Option("Look for checks only when you are attacking the king.", False, "A check also wins material when it forks or skewers, for example a king and a rook; you need to look for checks every move."),
            Option("Whenever you have a check, play it: a check forces a reply.", False, "A check that lets the king walk away, or puts your piece where it can be taken, loses time or the piece. List the checks, then play the one that wins."),
            Option("List your own checks, captures and threats first; look at theirs only if you have none.", False, "Their check or capture may win your queen first, and then your plan never happens. Theirs come first."),
        ),
        checks=(),
        way="A",
    ),
    KnowItem(
        id="fm-k02",
        type="rule",
        question="In what order do you make the list?",
        fen=None,
        options=(
            Option("Their forcing moves first, then yours.", True, "You need to know what you must answer before you decide whether you have time for your own idea."),
            Option("Yours first, because attacking is the best defence.", False, "If they have a forcing move that wins material, your attack comes too late; you have to see it before you choose."),
            Option("Only yours: their moves can wait until they play them.", False, "By then it is too late: the move that wins your piece is played on their turn, so you must see it on yours."),
            Option("Captures first for both sides, then checks; threats only in the endgame.", False, "Threats matter at every stage, and checks are the most forcing moves of all. The order is by side, theirs then yours, not by kind of move."),
        ),
        checks=(),
        way="A",
    ),
    KnowItem(
        id="fm-k03",
        type="rule",
        question="What counts as a threat?",
        fen=None,
        options=(
            Option("Anything they could do next move if you ignored it: win a piece, fork two pieces, or mate.", True, "A threat is a forcing move waiting to happen, so it goes on the list with the checks and captures."),
            Option("Only a piece of yours that is attacked right now.", False, "A threat also includes a fork square or a mate square they can reach next move, such as a knight check that would also hit your rook."),
            Option("Only a check.", False, "A check is the most forcing move, but a quiet move that pins or attacks two pieces is a threat too, such as a bishop pinning a queen to its king."),
            Option("Only a move aimed at your king.", False, "A threat to win a piece counts just as much as a threat to the king."),
        ),
        checks=(),
        way="A",
    ),
    KnowItem(
        id="fm-k04",
        type="rule",
        question="Which statement about captures is right?",
        fen=None,
        options=(
            Option("A capture belongs on the list even when it does not win material at once: it can remove a defender or come with a check.", True, "Captures are forcing, so you follow each one to the end before you judge it."),
            Option("A capture is only worth looking at if it wins material straight away.", False, "A capture can be the first move of a line that wins later, such as giving a rook with check to win the queen behind it."),
            Option("Captures are only for the side that is ahead in material.", False, "Material alone decides nothing here; a capture can be the best move for either side."),
            Option("When a piece of yours is taken, always take back at once.", False, "Often right, but a check or a bigger capture may come first. The list decides, not the habit."),
        ),
        checks=(),
        way="A",
    ),
    KnowItem(
        id="fm-k05",
        type="rule",
        question="You found a check on your list. What does the rule say?",
        fen=None,
        options=(
            Option("Follow it to the end: play it only if it still wins something after their best reply.", True, "A check is a candidate. You play it when the line after it wins material or mates."),
            Option("Play it at once: a check can never hurt.", False, "A check from a square the other side guards just gives the piece away, as Nxc7+ does when a bishop guards c7."),
            Option("Do not play it: checks only drive the king to a better square.", False, "Some do, but a check that forks or skewers wins material. You find out which by following the line."),
            Option("Play it only if it is checkmate.", False, "A check that wins a rook or a queen, such as a skewer of a king and a rook, is worth playing too."),
        ),
        checks=(),
        way="C",
    ),
    KnowItem(
        id="fm-k06",
        type="rule",
        question="When can the list be short?",
        fen=None,
        options=(
            Option("When no piece is loose and neither king is open; but you still make it every move.", True, "Then the list takes a second and comes up empty, and a quiet plan is fine."),
            Option("In the opening: forcing moves only happen in the middlegame.", False, "Forcing moves decide openings too: a queen and a bishop aimed at f7 can win material in the first few moves."),
            Option("When you are short of time: skip it and play fast.", False, "Your moves that missed a mate in one were played as fast as your other moves. The list takes a few seconds; a fast move that skips it is the one that loses."),
            Option("When you are ahead: then only your own moves matter.", False, "Being ahead is when their checks hurt most: in 22 of the 36 games you led by 5 or more and did not win, the first big mistake after that hung a piece."),
        ),
        checks=(),
        way="A",
    ),
    KnowItem(
        id="fm-k07",
        type="why",
        question="Why do you work out forcing moves before quiet ones?",
        fen=None,
        options=(
            Option("They leave the other side few replies, so you can follow the line to its end.", True, "A check must be answered and a capture or threat usually must be, so the line stays short enough to see."),
            Option("They are always the best moves.", False, "Often they are not: a check can lose the piece. They come first because they can be worked out, not because they always win."),
            Option("They save time on the clock.", False, "The list costs a few seconds. The reason is that the replies are few, so the line can be seen to its end."),
            Option("Quiet moves belong to the endgame.", False, "Quiet moves are fine at any stage when no forcing move wins; the order is about what you look at first."),
        ),
        checks=(),
        way="A",
    ),
    KnowItem(
        id="fm-k08",
        type="why",
        question="Why do their forcing moves come before yours?",
        fen=None,
        options=(
            Option("Their check or capture can win material before your plan happens, so you must know what you have to answer.", True, "If they have nothing, you are free to play your own idea; you can only know that after looking."),
            Option("Because defending is always better than attacking.", False, "Not always: if they have nothing, attack. You look at theirs first only to know whether you can."),
            Option("Because their threats are always bigger than yours.", False, "Sometimes yours are bigger, and then you play yours, often with check. You can only decide that after seeing both."),
            Option("Because the rules of chess make you answer their last move.", False, "The rules only force you to answer a check. The reason is that a capture or a threat you ignore usually costs material."),
        ),
        checks=(),
        way="A",
    ),
    KnowItem(
        id="fm-k09",
        type="why",
        question="A knight gives check and attacks a rook at the same time. Why does the rook usually fall?",
        fen=None,
        options=(
            Option("The king must get out of check first, so there is no move left to save the rook.", True, "This is how a fork with check works when the checking piece cannot be taken: the check uses up the other side's move."),
            Option("Because the king is worth more than the rook.", False, "Value has nothing to do with it; the rules make the side in check answer the check before anything else."),
            Option("Because the rook is pinned to the king.", False, "It is not pinned: it could move, but the side in check gets no free move to move it."),
            Option("Because the knight is protected.", False, "It does not need to be: a knight that gives check is never next to the king, so the king cannot take it. Only another piece could."),
        ),
        checks=(),
        way="A",
    ),
    KnowItem(
        id="fm-k10",
        type="why",
        question="Why is a check from a square the other side guards usually a mistake?",
        fen=None,
        options=(
            Option("They answer the check by taking the piece, so the check wins nothing and loses the piece.", True, "Before you check, count who guards the square you check from."),
            Option("Because checks are only good in the endgame.", False, "Checks are good at any stage when the piece cannot be taken and the line wins."),
            Option("Because the king gets a free move.", False, "The king does not move at all: the defender takes the checking piece instead."),
            Option("Because the rules do not allow a check from a guarded square.", False, "It is legal; it just loses the piece."),
        ),
        checks=(),
        way="C",
    ),
    KnowItem(
        id="fm-k11",
        type="why",
        question="After their move you see no check and no capture for them. Why do you still ask what it threatens?",
        fen=None,
        options=(
            Option("A quiet move can set up a check, capture or mate for next move, such as a pin or a piece aimed at a weak square.", True, "Threats are the third item on the list for this reason."),
            Option("Because every move is a threat.", False, "Most moves threaten nothing; you ask so that you catch the ones that do."),
            Option("To find a reason to attack the piece that moved.", False, "Attacking it may be fine, but the question is what it can do to you next move."),
            Option("Because quiet moves always prepare a mate.", False, "Some prepare a mate, more often they aim to win material; you ask to know which."),
        ),
        checks=(),
        way="A",
    ),
    KnowItem(
        id="fm-k12",
        type="why",
        question="Why is this idea second on your list?",
        fen=None,
        options=(
            Option("In 337 of your 599 big mistakes (56%), the best move was a check or a capture.", True, "It is one of the two largest groups in your big mistakes, next to loose pieces (idea 1), and the two overlap."),
            Option("Because most of your games were lost in the opening.", False, "The count is not about the stage of the game: it is about the kind of best move, a check or a capture, at any stage."),
            Option("Because you play too many checks.", False, "The count is the other way round: the best move was a forcing one and you played something else. You missed mate in one 72 of 119 times, and in 49 of those 72 you played no check at all."),
            Option("Because checks and captures are rare in your games.", False, "They are common: in more than half of your big mistakes the best move was one of them."),
        ),
        checks=(),
        way="B",
    ),
    KnowItem(
        id="fm-k13",
        type="applies",
        question="White to move. Black's king has just gone to e4. Run the list: what does it find?",
        fen="r7/7p/PK4p1/1B3p2/4kP1P/6P1/8/8 w - - 2 51",
        options=(
            Option("Bc6+: a check that also attacks the rook on a8. The king must move, and then Bxa8.", True, "A check on the same line as a loose rook: the king's reply uses up Black's move."),
            Option("Bd3+: a check, and checks come first.", False, "Nothing guards d3, so the king just takes the bishop (Kxd3). A check next to the king from an unguarded square loses the piece."),
            Option("a7: push the passed pawn towards a8.", False, "The rook takes it (Rxa7) and the chance to win the rook is gone: about 48 points against 93 for Bc6+."),
            Option("Kb7: attack the rook with the king.", False, "A threat, but a slow one: Black gives the rook for the a-pawn with ...Rxa6, and Bc6+ would have won it for nothing."),
        ),
        # depth 20: engine best Bc6+ 92; Bc6+ 93, Bd3+ 6, a7 48, Kb7 47
        checks=(
            Check(
                fen="r7/7p/PK4p1/1B3p2/4kP1P/6P1/8/8 w - - 2 51",
                good=("Bc6+",),
                bad=("Bd3+", "a7", "Kb7"),
                points=(("Bc6+", 93), ("Bd3+", 6), ("a7", 48), ("Kb7", 47)),
                where="line",
            ),
        ),
        way="C",
    ),
    KnowItem(
        id="fm-k14",
        type="applies",
        question="White to move. Black's king has just gone to f6. Run the list: what does it find?",
        fen="8/4p3/p1r2k2/1p5R/1P3p1p/2P2P1P/4K3/8 w - - 12 49",
        options=(
            Option("Rh6+: the rook checks along the sixth rank; when the king moves, Rxc6 takes the rook behind it.", True, "A skewer: the check forces the king off the line, and the piece behind it falls."),
            Option("Rxh4: a free pawn is a capture on the list, so take it.", False, "It is on the list, but so is Rh6+, which wins a rook. Follow every forcing move before you choose: about 49 points for Rxh4, 93 for Rh6+."),
            Option("Rf5+: a check comes first.", False, "f5 is next to the king and nothing guards it: Kxf5 takes the rook."),
            Option("Kd3: bring the king to the centre first.", False, "A quiet move while a skewer is on the board gives Black a free move to step off the line."),
        ),
        # depth 20: engine best Rh6+ 93; Rh6+ 93, Rxh4 49, Rf5+ 2, Kd3 50
        checks=(
            Check(
                fen="8/4p3/p1r2k2/1p5R/1P3p1p/2P2P1P/4K3/8 w - - 12 49",
                good=("Rh6+",),
                bad=("Rxh4", "Rf5+", "Kd3"),
                points=(("Rh6+", 93), ("Rxh4", 49), ("Rf5+", 2), ("Kd3", 50)),
                where="line",
            ),
        ),
        way="C",
    ),
    KnowItem(
        id="fm-k15",
        type="applies",
        question="White to move. Black has just played ...b5, and White has no checks. Run the list: what does it find?",
        fen="r4rk1/4bppp/p3pn2/qp1p4/3N1B2/1QP5/PP3PPP/2R2RK1 w - - 0 18",
        options=(
            Option("Nc6: a threat. The knight attacks the queen on a5 and the bishop on e7 at once; the queen must move, and Nxe7+ follows.", True, "When there is no good check or capture, the third question, threats, still finds a move that wins a piece."),
            Option("Qxb5: take the pawn.", False, "The a6 pawn guards b5: after ...axb5 you have given your queen for a pawn."),
            Option("Nxe6: a capture that opens the king.", False, "...fxe6 takes back, and you have given a knight for a pawn."),
            Option("a4: attack the b5 pawn.", False, "A small threat that Black meets with ...Qxa4, winning a pawn; Nc6 wins the bishop instead (about 76 points against 32)."),
        ),
        # depth 20: engine best Nc6 76; Nc6 76, Qxb5 9, Nxe6 14, a4 32
        checks=(
            Check(
                fen="r4rk1/4bppp/p3pn2/qp1p4/3N1B2/1QP5/PP3PPP/2R2RK1 w - - 0 18",
                good=("Nc6",),
                bad=("Qxb5", "Nxe6", "a4"),
                points=(("Nc6", 76), ("Qxb5", 9), ("Nxe6", 14), ("a4", 32)),
                where="line",
            ),
        ),
        way="A",
    ),
    KnowItem(
        id="fm-k16",
        type="applies",
        question="Black to move. White's rook has just gone to f8 and attacks your bishop on b8, which your rook on a8 guards. Run the list: what does it find?",
        fen="rb3R2/6pk/p6p/2P5/1P6/P6P/5PP1/6K1 b - - 2 32",
        options=(
            Option("...Bh2+: move the bishop with check. White must answer the check, and then your rook on a8 takes the rook on f8.", True, "Moving a piece with check is the way to open a line without giving the other side a move to use it."),
            Option("...Be5: put the bishop on a safe square.", False, "Moving the bishop without check opens the eighth rank for White: Rxa8 takes your rook."),
            Option("...Ra7: move the rook off the eighth rank.", False, "Then nothing guards the bishop, and Rxb8 takes it."),
            Option("...a5: nothing is attacked that is not guarded, so push a pawn.", False, "Not the worst move, but it misses the win: ...Bh2+ wins White's rook (about 84 points against 38)."),
        ),
        # depth 20: engine best Bh2+ 83; Bh2+ 84, Be5 8, Ra7 11, a5 38
        checks=(
            Check(
                fen="rb3R2/6pk/p6p/2P5/1P6/P6P/5PP1/6K1 b - - 2 32",
                good=("Bh2+",),
                bad=("Be5", "Ra7", "a5"),
                points=(("Bh2+", 84), ("Be5", 8), ("Ra7", 11), ("a5", 38)),
                where="line",
            ),
        ),
        way="A",
    ),
    KnowItem(
        id="fm-k17",
        type="applies",
        question="White to move. Black's knight has just gone to c4 and attacks your rook on e3. Run the list: what does it find?",
        fen="3q2k1/5pp1/3r1b1p/8/2n5/3PR3/4QPPP/3R2K1 w - - 0 37",
        options=(
            Option("Re8+: the queen must take, Qxe8+ takes the queen back, and after the king moves, Qe4+ attacks the king and the knight on c4.", True, "Three forcing moves in a row: a check, a capture with check, and a fork with check. Black never gets a free move."),
            Option("dxc4: take the knight, a free piece.", False, "The d-pawn was blocking the d-file: after dxc4, ...Rxd1+ takes your rook on d1 with check, backed by the queen on d8."),
            Option("Re4: move the attacked rook and attack the knight.", False, "Safe, but slow: Black guards the knight with ...Ne5 and the chance is gone (about 50 points against 88 for Re8+)."),
            Option("Rf3: move the rook away and aim at f7.", False, "It saves the rook but wins nothing, and Black is better (about 31 points)."),
        ),
        # depth 20: engine best Re8+ 88; Re8+ 88, dxc4 11, Re4 50, Rf3 31
        checks=(
            Check(
                fen="3q2k1/5pp1/3r1b1p/8/2n5/3PR3/4QPPP/3R2K1 w - - 0 37",
                good=("Re8+",),
                bad=("dxc4", "Re4", "Rf3"),
                points=(("Re8+", 88), ("dxc4", 11), ("Re4", 50), ("Rf3", 31)),
                where="line",
            ),
        ),
        way="A",
    ),
    KnowItem(
        id="fm-k18",
        type="applies",
        question="Black to move. White's queen has just gone to c2. Your rook on e4 stands between your queen on f5 and that square. Run the list: what does it find?",
        fen="8/p5pk/1p1p3p/3P1q2/2p1rp2/P1P2R1P/2Q2BP1/6K1 b - - 1 31",
        options=(
            Option("...Re1+: the rook moves with check and opens the diagonal; after Bxe1, ...Qxc2 takes the queen.", True, "A discovered attack with check: the check uses up White's move, so the queen on c2 has no time to escape."),
            Option("...Qxd5: take the free pawn.", False, "A capture, but only a pawn, while ...Re1+ wins the queen (about 10 points against 86)."),
            Option("...Qxh3: take the pawn next to the king and attack.", False, "Moving the queen leaves your rook on e4 unguarded: Qxe4+ takes it with check, and the engine finds a forced mate for White."),
            Option("...Re5: pull the rook back to guard the queen.", False, "White trades queens with Qxf5+ and the chance to win the queen is gone (about 22 points against 86)."),
        ),
        # depth 20: engine best Re1+ 87; Re1+ 86, Qxd5 10, Qxh3 0 (mate -6), Re5 22
        checks=(
            Check(
                fen="8/p5pk/1p1p3p/3P1q2/2p1rp2/P1P2R1P/2Q2BP1/6K1 b - - 1 31",
                good=("Re1+",),
                bad=("Qxd5", "Qxh3", "Re5"),
                points=(("Re1+", 86), ("Qxd5", 10), ("Qxh3", 0), ("Re5", 22)),
                where="line",
            ),
        ),
        way="A",
    ),
    KnowItem(
        id="fm-k19",
        type="applies",
        question="White to move. You have a bishop against Black's queen, and the queen has just gone to b2, attacking your pawn on a2. Run the list: what does it find?",
        fen="8/6k1/p7/7p/4K3/1P3PB1/Pq5P/8 w - - 7 44",
        options=(
            Option("Be5+: the bishop checks the king on g7 and, on the same diagonal, attacks the queen on b2. After the check is answered, the queen falls.", True, "One move, two targets on one line, and one of them is the king: the other one cannot be saved."),
            Option("Kd3: bring the king over to guard the pawns.", False, "It saves nothing: ...Qxa2 and Black stays a queen up (about 10 points)."),
            Option("Bd6: put the bishop on a better square.", False, "A quiet bishop move gives Black a free move: ...Qxa2. The check on e5 was there because the king and the queen stood on one diagonal."),
            Option("f4: push the passed pawn.", False, "...Qxa2 and Black is still a queen up (about 8 points)."),
        ),
        # depth 20: engine best Be5+ 93; Be5+ 92, Kd3 10, Bd6 9, f4 8
        checks=(
            Check(
                fen="8/6k1/p7/7p/4K3/1P3PB1/Pq5P/8 w - - 7 44",
                good=("Be5+",),
                bad=("Kd3", "Bd6", "f4"),
                points=(("Be5+", 92), ("Kd3", 10), ("Bd6", 9), ("f4", 8)),
                where="line",
            ),
        ),
        way="A",
    ),
    KnowItem(
        id="fm-k20",
        type="applies",
        question="Your game of Dec 17 2023. You are White, and Black's queen on g3 is checking your king. Run the list: what does it find?",
        fen="r4rk1/pp3ppp/3b4/2nQ4/6P1/P5qP/5PK1/2R1R3 w - - 1 23",
        options=(
            Option("fxg3: a capture comes first. The pawn takes the queen, and if the bishop takes back, your king takes the bishop.", True, "Answer a check with a capture when the capture wins: here it wins the queen (about 79 points)."),
            Option("Kf1: step away from the check.", False, "This was the game move. Then ...Qxh3+ and Black keeps the queen (about 3 points)."),
            Option("Kh1: step into the corner.", False, "...Qh2 is checkmate."),
            Option("Any king move: the bishop on d6 guards the queen, so taking it wins nothing.", False, "A pawn for a queen wins material even if the pawn is lost, and here Kxg3 takes the bishop back."),
        ),
        # depth 20: engine best fxg3 79; fxg3 79, Kf1 3, Kh1 0 (mate -1)
        checks=(
            Check(
                fen="r4rk1/pp3ppp/3b4/2nQ4/6P1/P5qP/5PK1/2R1R3 w - - 1 23",
                good=("fxg3",),
                bad=("Kf1", "Kh1"),
                points=(("fxg3", 79), ("Kf1", 3), ("Kh1", 0)),
                where="your games",
            ),
        ),
        way="B",
    ),
    KnowItem(
        id="fm-k21",
        type="applies",
        question="Your game of Nov 22 2023. You are White. Black's rooks on c1 and f7 both aim at f1. Run the list: what does it find?",
        fen="6k1/ppq2r1p/8/3B2p1/6P1/8/PP1N3R/2r2RK1 w - - 1 29",
        options=(
            Option("Bxf7+: take one of the attackers, with check. It keeps the game level (about 50 points).", True, "Their threat on f1 comes first; a capture with check removes it and leaves Black no time to start again."),
            Option("Rh5: attack the g5 pawn.", False, "This was the game move. It ignores Black's threat on f1, and the engine finds a forced mate for Black."),
            Option("Rxc1: take the rook on c1.", False, "...Qxc1+ takes back with check, f1 is still attacked by the rook on f7, and the engine finds a forced mate for Black."),
            Option("Kh1: step off the line first.", False, "Black still takes on f1 with check, ...Rxf1+, and White is lost (about 12 points)."),
        ),
        # depth 20: engine best Bxf7+ 50; Bxf7+ 50, Rh5 0 (mate -11), Rxc1 0 (mate -7), Kh1 12
        checks=(
            Check(
                fen="6k1/ppq2r1p/8/3B2p1/6P1/8/PP1N3R/2r2RK1 w - - 1 29",
                good=("Bxf7+",),
                bad=("Rh5", "Rxc1", "Kh1"),
                points=(("Bxf7+", 50), ("Rh5", 0), ("Rxc1", 0), ("Kh1", 12)),
                where="your games",
            ),
        ),
        way="B",
    ),
    KnowItem(
        id="fm-k22",
        type="applies",
        question="Black to move. White's queen has just gone to c3, and the white king is still on e1. Run the list: what does it find?",
        fen="r3k2r/p3q1pp/2pbP3/1p2p3/5p2/2QP4/PPP2PPP/R1B1K2R b KQkq - 1 15",
        options=(
            Option("...Bb4: a threat. The bishop pins the queen to the king on e1, so the queen cannot escape and is lost for the bishop.", True, "A pin on a queen is a threat that cannot be answered by moving the queen."),
            Option("...O-O: castle first; the queen can wait.", False, "Castling is quiet: White gets a free move to take the queen off the diagonal. The pin is only there now."),
            Option("...Qxe6: win back the pawn on e6.", False, "A capture, but only a pawn; ...Bb4 wins the queen (about 39 points against 88)."),
            Option("...Rc8: guard the pawn on c6.", False, "Quiet and slow: White's queen leaves c3 and the chance is gone (about 49 points against 88)."),
        ),
        # depth 20: engine best Bb4 88; Bb4 88, O-O 50, Qxe6 39, Rc8 49
        checks=(
            Check(
                fen="r3k2r/p3q1pp/2pbP3/1p2p3/5p2/2QP4/PPP2PPP/R1B1K2R b KQkq - 1 15",
                good=("Bb4",),
                bad=("O-O", "Qxe6", "Rc8"),
                points=(("Bb4", 88), ("O-O", 50), ("Qxe6", 39), ("Rc8", 49)),
                where="line",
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
    # d20: fxe5 loses 31 for White (best Bxh6, 55 -> 24).
    #   16... Bc5+ 17. Kh1 fxg5 18. e6+; owner moves are the engine's best, replies best; proof: +3 on the board after owner move 2 and the reply.
    ExplainItem(
        id="fm-e01",
        fen_before="1r2r3/p1pk2pp/3b1p1n/3Bp1B1/2P1PP2/6P1/PP5P/1R3RK1 w - - 1 16",
        bad_uci="f4e5",
        line=("d6c5", "g1h1", "f6g5", "e5e6"),
        goal=Goal(kind="material", points=3),
        max_moves=3,
        source="own:https://www.chess.com/game/live/172728068462",
        side_note="You play Black here: your opponent's side in your game of Aug 8 2026.",
    ),
    # d20: Qc3 loses 25 for White (best Qd2, 32 -> 7).
    #   10... Nxe2+ 11. Kf1 Nxc3 12. Nxc3; owner moves are the engine's best, replies best; proof: +7 on the board after owner move 2 and the reply.
    ExplainItem(
        id="fm-e02",
        fen_before="r2qk2r/pppb1ppp/4p3/3p4/2Pn2n1/6P1/PPQ1PPBP/RNB1N1K1 w kq - 0 10",
        bad_uci="c2c3",
        line=("d4e2", "g1f1", "e2c3", "b1c3"),
        goal=Goal(kind="material", points=7),
        max_moves=3,
        source="own:https://www.chess.com/game/live/122517409794",
        side_note="You play Black here: your opponent's side in your game of Jan 30 2025.",
    ),
    # d20: Kd6 loses 36 for Black (best Ra4, 86 -> 50).
    #   51. Rf6+ Kd5 52. Rxa6 e4; owner moves are the engine's best, replies best; proof: +5 on the board after owner move 2 and the reply.
    ExplainItem(
        id="fm-e03",
        fen_before="6K1/5R2/r3k3/4p3/8/8/8/8 b - - 5 50",
        bad_uci="e6d6",
        line=("f7f6", "d6d5", "f6a6", "e5e4"),
        goal=Goal(kind="material", points=5),
        max_moves=3,
        source="own:https://www.chess.com/game/live/95741186102",
        side_note="You play White here: your opponent's side in your game of Dec 12 2023.",
    ),
    # d20: Bg7 loses 41 for Black (best Nf6, 51 -> 10).
    #   4. Qxf7+ Kd7 5. Qxg7 Nf6; owner moves are the engine's best, replies best; proof: +4 on the board after owner move 2 and the reply.
    ExplainItem(
        id="fm-e04",
        fen_before="rnbqkbnr/ppp1pp1p/3p2p1/8/2B1P3/5Q2/PPPP1PPP/RNB1K1NR b KQkq - 1 3",
        bad_uci="f8g7",
        line=("f3f7", "e8d7", "f7g7", "g8f6"),
        goal=Goal(kind="material", points=4),
        max_moves=3,
        source="own:https://www.chess.com/game/live/94192180732",
        side_note="You play White here: your opponent's side in your game of Dec 4 2023.",
    ),
    # d20: g4 loses 75 for Black (best Rb5, 92 -> 16).
    #   48. b8=Q+ Kh7; owner moves are the engine's best, replies best; proof: +8 on the board after owner move 1 and the reply.
    ExplainItem(
        id="fm-e07",
        fen_before="6k1/1P3p2/2R1p3/4r1p1/3K4/8/4r3/8 b - - 0 47",
        bad_uci="g5g4",
        line=("b7b8q", "g8h7"),
        goal=Goal(kind="material", points=8),
        max_moves=2,
        source="own:https://www.chess.com/game/live/68715119273",
        side_note="You play White here: your opponent's side in your game of Jan 29 2023.",
    ),
    # d20: Nh5 loses 34 for Black (best b5, 71 -> 36).
    #   14. Bxf7+ Kh8 15. Bxe8 Qxe8; owner moves are the engine's best, replies best; proof: +3 on the board after owner move 2 and the reply.
    ExplainItem(
        id="fm-e08",
        fen_before="r2qr1k1/pp1n1pbp/2p2np1/4p3/1PB1P3/2N2Q1P/P1P2P2/R1B1K1R1 b Q - 3 13",
        bad_uci="f6h5",
        line=("c4f7", "g8h8", "f7e8", "d8e8"),
        goal=Goal(kind="material", points=3),
        max_moves=3,
        source="own:https://www.chess.com/game/live/68542943447",
        side_note="You play White here: your opponent's side in your game of Jan 27 2023.",
    ),
    # d20: Kb3 loses 79 for White (best Kc1, 79 -> 0).
    #   28... Rb8+ 29. Qb6 Rxb6#; owner moves are the engine's best, replies best; proof: checkmate on owner move 2.
    ExplainItem(
        id="fm-e09",
        fen_before="3r3r/p1Q1bkp1/2p3R1/3pp3/4q3/2P2N2/PPK5/6R1 w - - 0 28",
        bad_uci="c2b3",
        line=("d8b8", "c7b6", "b8b6"),
        goal=Goal(kind="mate", moves=2),
        max_moves=3,
        source="own:https://www.chess.com/game/live/68042114641",
        side_note="You play Black here: your opponent's side in your game of Jan 21 2023.",
    ),
    # d20: Nd2 loses 30 for White (best Bf2, 40 -> 10).
    #   11... Nxe3+ 12. Kf2 Nxd1+ 13. Raxd1; owner moves are the engine's best, replies best; proof: +7 on the board after owner move 2 and the reply.
    ExplainItem(
        id="fm-e10",
        fen_before="r1bqk2r/pppp2pp/5p2/1B3n2/1b5B/2P1PP2/PP5P/RN1Q1K1R w kq - 1 11",
        bad_uci="b1d2",
        line=("f5e3", "f1f2", "e3d1", "a1d1"),
        goal=Goal(kind="material", points=7),
        max_moves=3,
        source="own:https://www.chess.com/game/live/68044422803",
        side_note="You play Black here: your opponent's side in your game of Jan 21 2023.",
    ),
    # d20: Bc3 loses 38 for White (best Be1, 50 -> 12).
    #   31... Ra1+ 32. Kd2 Rxh1 33. Bd4; owner moves are the engine's best, replies best; proof: +5 on the board after owner move 2 and the reply.
    ExplainItem(
        id="fm-e12",
        fen_before="r4nk1/6p1/4p1p1/B3P3/2p5/5P2/1PP5/2K4R w - - 1 31",
        bad_uci="a5c3",
        line=("a8a1", "c1d2", "a1h1", "c3d4"),
        goal=Goal(kind="material", points=5),
        max_moves=3,
        source="lichess:bfCnm",
        side_note="You play Black here. The position is from a Lichess game.",
    ),
    # d20: Rxb2 loses 42 for Black (best Ke7, 54 -> 12).
    #   30. Rg8+ Ke7 31. Rxc8 f5; owner moves are the engine's best, replies best; proof: +5 on the board after owner move 2 and the reply.
    ExplainItem(
        id="fm-e13",
        fen_before="2r1k3/1p3p2/p3p3/8/6R1/P6P/1P3rP1/6RK b - - 0 29",
        bad_uci="f2b2",
        line=("g4g8", "e8e7", "g8c8", "f7f5"),
        goal=Goal(kind="material", points=5),
        max_moves=3,
        source="lichess:onXCq",
        side_note="You play White here. The position is from a Lichess game.",
    ),
    # d20: Qe4 loses 54 for Black (best Qd4, 63 -> 9).
    #   53. Rxf6+ Kg7 54. Qxe4 Kxf6; owner moves are the engine's best, replies best; proof: +5 on the board after owner move 2 and the reply.
    ExplainItem(
        id="fm-e14",
        fen_before="8/1p6/p4p1k/P1p1b1p1/6Pp/1P2qR1K/6Q1/8 b - - 4 52",
        bad_uci="e3e4",
        line=("f3f6", "h6g7", "g2e4", "g7f6"),
        goal=Goal(kind="material", points=5),
        max_moves=3,
        source="lichess:gNLN0",
        side_note="You play White here. The position is from a Lichess game.",
    ),
    # d20: Qe6 loses 56 for Black (best g4, 88 -> 33).
    #   26. Rf8+ Rxf8 27. Qxe6+ Kb8; owner moves are the engine's best, replies best; proof: +4 on the board after owner move 2 and the reply.
    ExplainItem(
        id="fm-e15",
        fen_before="2k4r/1bp5/1p3q1p/5Rp1/3r4/7Q/P1P2PPP/R5K1 b - - 0 25",
        bad_uci="f6e6",
        line=("f5f8", "h8f8", "h3e6", "c8b8"),
        goal=Goal(kind="material", points=4),
        max_moves=3,
        source="lichess:EqRXW",
        side_note="You play White here. The position is from a Lichess game.",
    ),
    # d20: d3 loses 57 for Black (best Nc3, 87 -> 30).
    #   36. Rxd3+ Qxd3 37. Rxd3+ Nd4; owner moves are the engine's best, replies best; proof: +5 on the board after owner move 2 and the reply.
    ExplainItem(
        id="fm-e16",
        fen_before="8/5pp1/p7/3k4/3p2p1/1q4P1/3RnP1P/3R1K2 b - - 1 35",
        bad_uci="d4d3",
        line=("d2d3", "b3d3", "d1d3", "e2d4"),
        goal=Goal(kind="material", points=5),
        max_moves=3,
        source="lichess:4gtyg",
        side_note="You play White here. The position is from a Lichess game.",
    ),
    # d20: Qg6 loses 59 for Black (best Qd7, 68 -> 10).
    #   16. Ne7+ Kh8 17. Nxg6+ hxg6; owner moves are the engine's best, replies best; proof: +6 on the board after owner move 2 and the reply.
    ExplainItem(
        id="fm-e17",
        fen_before="r2nqrk1/1pp3bp/p4n2/3PpN2/2P5/2N5/PP3PPP/R2Q1RK1 b - - 0 15",
        bad_uci="e8g6",
        line=("f5e7", "g8h8", "e7g6", "h7g6"),
        goal=Goal(kind="material", points=6),
        max_moves=3,
        source="lichess:hV1n2",
        side_note="You play White here. The position is from a Lichess game.",
    ),
    # d20: Qxc5 loses 65 for Black (best a5, 84 -> 18).
    #   21. Rxe6+ fxe6 22. Qxc5 Rd5; owner moves are the engine's best, replies best; proof: +5 on the board after owner move 2 and the reply.
    ExplainItem(
        id="fm-e18",
        fen_before="3rk2r/pp3ppp/2n1p3/2Pq4/5PP1/2P1R3/PP3Q1P/R5K1 b k - 3 20",
        bad_uci="d5c5",
        line=("e3e6", "f7e6", "f2c5", "d8d5"),
        goal=Goal(kind="material", points=5),
        max_moves=3,
        source="lichess:iCl8Z",
        side_note="You play White here. The position is from a Lichess game.",
    ),
    # d20: Rc7 loses 74 for Black (best Rb7, 82 -> 8).
    #   47. d6+ Kd7 48. dxc7 Kxc7; owner moves are the engine's best, replies best; proof: +4 on the board after owner move 2 and the reply.
    ExplainItem(
        id="fm-e19",
        fen_before="8/3rk3/p6p/3PK3/6PP/1P6/P7/8 b - - 0 46",
        bad_uci="d7c7",
        line=("d5d6", "e7d7", "d6c7", "d7c7"),
        goal=Goal(kind="material", points=4),
        max_moves=3,
        source="lichess:yYnq7",
        side_note="You play White here. The position is from a Lichess game.",
    ),
    # d20: Rxc2 loses 70 for Black (best Qf8+, 81 -> 11).
    #   62. Rd8+ Qxd8+ 63. Kxd8 Re2; owner moves are the engine's best, replies best; proof: +4 on the board after owner move 2 and the reply.
    ExplainItem(
        id="fm-e20",
        fen_before="2q3k1/3RK3/6p1/4P1P1/5P2/2B5/1PP3r1/8 b - - 20 61",
        bad_uci="g2c2",
        line=("d7d8", "c8d8", "e7d8", "c2e2"),
        goal=Goal(kind="material", points=4),
        max_moves=3,
        source="lichess:mm7sd",
        side_note="You play White here. The position is from a Lichess game.",
    ),
    # d20: Qc3 loses 39 for White (best Qd1, 51 -> 12).
    #   15... Bb4 16. O-O Bxc3 17. bxc3; owner moves are the engine's best, replies best; proof: +6 on the board after owner move 2 and the reply.
    ExplainItem(
        id="fm-e21",
        fen_before="1rq2rk1/p3bppp/2p1p1b1/8/2BP4/1Q2P3/PP3PPP/R1B1K2R w KQ - 2 15",
        bad_uci="b3c3",
        line=("e7b4", "e1g1", "b4c3", "b2c3"),
        goal=Goal(kind="material", points=6),
        max_moves=3,
        source="lichess:Wrx65",
        side_note="You play Black here. The position is from a Lichess game.",
    ),
    # d20: Qxe4 loses 39 for Black (best g5, 52 -> 14).
    #   16. Re1 Qxe1+ 17. Qxe1+ Kd7; owner moves are the engine's best, replies best; proof: +4 on the board after owner move 2 and the reply.
    ExplainItem(
        id="fm-e22",
        fen_before="r3k1r1/ppp1qp1p/2np2p1/8/2P1PP2/8/PP1Q2PP/2KR1B1R b q - 0 15",
        bad_uci="e7e4",
        line=("d1e1", "e4e1", "d2e1", "e8d7"),
        goal=Goal(kind="material", points=4),
        max_moves=3,
        source="lichess:3jUC3",
        side_note="You play White here. The position is from a Lichess game.",
    ),
    # d20: Qxd4 loses 62 for White (best Qxc6, 80 -> 17).
    #   15... Bc5 16. Qxc5 Nxc5 17. dxc6; owner moves are the engine's best, replies best; proof: +5 on the board after owner move 2 and the reply.
    ExplainItem(
        id="fm-e23",
        fen_before="r4bkr/p2n2pp/2p5/1p1P4/2Qp2b1/8/PPPN2PP/R1B3K1 w - - 0 15",
        bad_uci="c4d4",
        line=("f8c5", "d4c5", "d7c5", "d5c6"),
        goal=Goal(kind="material", points=5),
        max_moves=3,
        source="lichess:Hlzd9",
        side_note="You play Black here. The position is from a Lichess game.",
    ),
)

IDEA = Idea(
    key="forcing_moves",
    number=2,
    title="Checks, captures and threats",
    rule=RULE,
    why=WHY,
    applies=APPLIES,
    not_applies=NOT_APPLIES,
    lessons=(LESSON_A, LESSON_B, LESSON_C),
    know=KNOW,
    explain=EXPLAIN,
    spot_file="forcing_moves.json",
    habit=HABIT,
    review=REVIEWS["forcing_moves"],
)
