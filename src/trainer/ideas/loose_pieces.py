"""Idea 1, loose pieces: the lesson and test content. Fixed data, checked before it ships.

The format is in docs/superpowers/specs/2026-12-20-idea-mastery-design.md ("Content format").
Evidence labels are openings_cards.LABELS:
  engine    Stockfish 16. The Check holds the position, the moves and the win chance times 100.
  measured  counted from the saved games (ideas brief of 2026-12-20: 241 standard games,
            2023-01-18 to 2026-12-19, analysis cache at depth 12, refutations at depth 14).
  coach     a teaching sentence that is not proven: shown as advice, never as fact.
Every move here was searched with Stockfish 16 at depth 20 on 2026-12-20: each lesson step, each Know
check and each ply of each Explain line (the Explain lines were first found at depth 18). The numbers
are in Check.points and in the comments ("d20: ..."). Board facts in the texts ("nothing defends it")
were checked with python-chess attackers() on the same positions.

Sources: "own:<Chess.com game url>" is a game of the player; "lichess:<puzzle id>" is a position from
the Lichess puzzle database (CC0), taken from the puzzles verified for this idea and used in no Spot file.
For a Lichess Explain item, fen_before is the puzzle FEN and bad_uci its opening move; for a Lichess lesson
position, fen is the position after that move, or before it when the lesson plays the mistake as a "bad" step.

Goal of a lesson position: counted for the side to move at its fen (drills.settle on its steps).
The adversarial ChatGPT review is recorded in reviews.py; an idea without one is not shown.
"""

from src.trainer.ideas import ExplainItem, Goal, Idea, KnowItem, Lesson, LessonPosition, Option, Step
from src.trainer.openings_cards import Check, Claim
from src.trainer.ideas.reviews import REVIEWS

CHECKED_ON = "2026-12-20"
ENGINE_NOTE = "Stockfish 16, depth 20"

# --- Lessons: way A rule first, way B the player's own games, way C contrast (loose or not?) ---

LESSON_A = Lesson(
    way="A",
    title="Find every loose piece",
    angle="Rule first: what makes a piece loose, then three positions where one decides the game.",
    intro=(
        Claim(
            "A piece is loose when it is attacked and nothing defends it, or when a cheaper piece attacks it. Count values as pawn 1, knight or bishop 3, rook 5, queen 9.",
            "coach",
        ),
        Claim(
            "The habit has two halves. Before you move: what of theirs is loose, and what of mine? After the move you plan, look again: did that move leave anything of mine loose?",
            "coach",
        ),
    ),
    positions=(
        LessonPosition(
            fen="8/5k1p/p2pnpp1/8/qPQ2N2/8/P4PPP/3R2K1 b - - 8 29",
            question="Black to move. White has just played Nf4. What is loose?",
            steps=(
                Step(
                    uci="a4d1",
                    # d20: Qxd1+ 86, best Qxd1+ 87
                    text=Claim(
                        "Qxd1+ takes the rook. The rook on d1 was attacked by your queen on a4 and nothing defended it: it was loose.",
                        "engine",
                        checks=(
                            Check(
                                fen="8/5k1p/p2pnpp1/8/qPQ2N2/8/P4PPP/3R2K1 b - - 8 29",
                                good=("Qxd1+",),
                                points=(("Qxd1+", 86),),
                                where="lichess:hOd8i",
                            ),
                        ),
                    ),
                    role="good",
                    marks=("d1",),
                ),
                Step(
                    uci="c4f1",
                    # d20: Qf1 13, best Qf1 14
                    text=Claim(
                        "Qf1 is White's best answer: it blocks the check and offers to trade queens.",
                        "engine",
                        checks=(
                            Check(
                                fen="8/5k1p/p2pnpp1/8/1PQ2N2/8/P4PPP/3q2K1 w - - 0 30",
                                good=("Qf1",),
                                points=(("Qf1", 13),),
                                where="lichess:hOd8i",
                            ),
                        ),
                    ),
                    role="reply",
                    marks=(),
                ),
                Step(
                    uci="d1f1",
                    # d20: Qxf1+ 88, best Qxf1+ 88
                    text=Claim(
                        "Qxf1+ trades the queens. Material is level now, but one more loose piece is still on the board.",
                        "engine",
                        checks=(
                            Check(
                                fen="8/5k1p/p2pnpp1/8/1P3N2/8/P4PPP/3q1QK1 b - - 1 30",
                                good=("Qxf1+",),
                                points=(("Qxf1+", 88),),
                                where="lichess:hOd8i",
                            ),
                        ),
                    ),
                    role="good",
                    marks=(),
                ),
                Step(
                    uci="g1f1",
                    # d20: Kxf1 12, best Kxf1 12
                    text=Claim(
                        "Kxf1 takes back.",
                        "engine",
                        checks=(
                            Check(
                                fen="8/5k1p/p2pnpp1/8/1P3N2/8/P4PPP/5qK1 w - - 0 31",
                                good=("Kxf1",),
                                points=(("Kxf1", 12),),
                                where="lichess:hOd8i",
                            ),
                        ),
                    ),
                    role="reply",
                    marks=(),
                ),
                Step(
                    uci="e6f4",
                    # d20: Nxf4 88, best Nxf4 88
                    text=Claim(
                        "Nxf4 takes the knight as well. The knight on f4 was loose the whole time: your knight on e6 attacked it and nothing defended it. The check forced the queen trade, and after it nothing had changed around f4: look again after every forcing sequence. Two captures, and now you are a knight ahead.",
                        "engine",
                        checks=(
                            Check(
                                fen="8/5k1p/p2pnpp1/8/1P3N2/8/P4PPP/5K2 b - - 0 31",
                                good=("Nxf4",),
                                points=(("Nxf4", 88),),
                                where="lichess:hOd8i",
                            ),
                        ),
                    ),
                    role="good",
                    marks=("f4",),
                ),
                Step(
                    uci="a2a3",
                    # d20: a3 12, best g3 12
                    text=Claim(
                        "a3. White has no way to win the knight back.",
                        "engine",
                        checks=(
                            Check(
                                fen="8/5k1p/p2p1pp1/8/1P3n2/8/P4PPP/5K2 w - - 0 32",
                                good=("a3",),
                                points=(("a3", 12), ("g3", 12)),
                                where="lichess:hOd8i",
                            ),
                        ),
                    ),
                    role="reply",
                    marks=(),
                ),
            ),
            try_from=(0,),
            source="lichess:hOd8i",
            # goal: settled gain +8 for the side to move, at ply 6 (drills.settle)
            goal=Goal(kind="material", points=8),
        ),
        LessonPosition(
            fen="r3k3/p1b5/bpn1pp2/8/3P4/8/PP3KB1/R1B5 w q - 0 24",
            question="White to move. Black has just taken on f6 with the pawn. What is loose?",
            steps=(
                Step(
                    uci="g2c6",
                    # d20: Bxc6+ 86, best Bxc6+ 86
                    text=Claim(
                        "Bxc6+ takes the knight with check. The knight on c6 was attacked by your bishop on g2 and nothing defended it.",
                        "engine",
                        checks=(
                            Check(
                                fen="r3k3/p1b5/bpn1pp2/8/3P4/8/PP3KB1/R1B5 w q - 0 24",
                                good=("Bxc6+",),
                                points=(("Bxc6+", 86),),
                                where="lichess:zApmh",
                            ),
                        ),
                    ),
                    role="good",
                    marks=("c6",),
                ),
                Step(
                    uci="e8d8",
                    # d20: Kd8 14, best Kd8 14
                    text=Claim(
                        "Kd8 gets out of check.",
                        "engine",
                        checks=(
                            Check(
                                fen="r3k3/p1b5/bpB1pp2/8/3P4/8/PP3K2/R1B5 b q - 0 24",
                                good=("Kd8",),
                                points=(("Kd8", 14),),
                                where="lichess:zApmh",
                            ),
                        ),
                    ),
                    role="reply",
                    marks=(),
                ),
                Step(
                    uci="c6a8",
                    # d20: Bxa8 86, best Bxa8 86
                    text=Claim(
                        "Bxa8 takes the rook. After every capture, look again: from c6 your bishop attacked a second loose piece, the rook on a8.",
                        "engine",
                        checks=(
                            Check(
                                fen="r2k4/p1b5/bpB1pp2/8/3P4/8/PP3K2/R1B5 w - - 1 25",
                                good=("Bxa8",),
                                points=(("Bxa8", 86),),
                                where="lichess:zApmh",
                            ),
                        ),
                    ),
                    role="good",
                    marks=("a8",),
                ),
                Step(
                    uci="d8c8",
                    # d20: Kc8 14, best Kc8 14
                    text=Claim(
                        "Kc8 is Black's best try, aiming at your bishop in the corner.",
                        "engine",
                        checks=(
                            Check(
                                fen="B2k4/p1b5/bp2pp2/8/3P4/8/PP3K2/R1B5 b - - 0 25",
                                good=("Kc8",),
                                points=(("Kc8", 14),),
                                where="lichess:zApmh",
                            ),
                        ),
                    ),
                    role="reply",
                    marks=(),
                ),
            ),
            try_from=(0, 2),
            source="lichess:zApmh",
            # goal: settled gain +8 for the side to move, at ply 4 (drills.settle)
            goal=Goal(kind="material", points=8),
        ),
        LessonPosition(
            fen="r1b1r3/5kp1/2pN3p/p3p1b1/5pP1/2P2K2/PP3P1P/3RR3 b - - 1 24",
            question="Black to move. Your king is on f7. Which of your pieces does the king defend?",
            steps=(
                Step(
                    uci="f7g8",
                    # d20: Kg8 22, best Kf8 67: loses 44
                    text=Claim(
                        "Kg8 is a mistake. The king was the only defender of the rook on e8, which the knight on d6 attacks. After Kg8 the rook is loose. Kf8 was the best move: the king stays next to the rook.",
                        "engine",
                        checks=(
                            Check(
                                fen="r1b1r3/5kp1/2pN3p/p3p1b1/5pP1/2P2K2/PP3P1P/3RR3 b - - 1 24",
                                good=("Kf8",),
                                bad=("Kg8",),
                                points=(("Kg8", 22), ("Kf8", 67)),
                                where="lichess:O9fF2",
                            ),
                        ),
                    ),
                    role="bad",
                    marks=("e8", "d6"),
                ),
                Step(
                    uci="d6e8",
                    # d20: Nxe8 79, best Nxe8 78
                    text=Claim(
                        "Nxe8 takes the rook for nothing.",
                        "engine",
                        checks=(
                            Check(
                                fen="r1b1r1k1/6p1/2pN3p/p3p1b1/5pP1/2P2K2/PP3P1P/3RR3 w - - 2 25",
                                good=("Nxe8",),
                                points=(("Nxe8", 79),),
                                where="lichess:O9fF2",
                            ),
                        ),
                    ),
                    role="reply",
                    marks=("e8",),
                ),
                Step(
                    uci="g5f6",
                    # d20: Bf6 20, best Bxg4+ 22
                    text=Claim(
                        "Bf6 saves the bishop. Black was 3 points up before Kg8 and is now 2 points down: moving the king took the guard away from the rook.",
                        "engine",
                        checks=(
                            Check(
                                fen="r1b1N1k1/6p1/2p4p/p3p1b1/5pP1/2P2K2/PP3P1P/3RR3 b - - 0 25",
                                good=("Bf6",),
                                points=(("Bf6", 20), ("Bxg4+", 22)),
                                where="lichess:O9fF2",
                            ),
                        ),
                    ),
                    role="reply",
                    marks=(),
                ),
            ),
            try_from=(0,),
            source="lichess:O9fF2",
            # goal None: the line plays a mistake on purpose (role "bad")
            goal=None,
        ),
    ),
)

LESSON_B = Lesson(
    way="B",
    title="Loose pieces in your games",
    angle="Your own games: what you played, what it left on the board, and what the rule says.",
    intro=(
        Claim(
            "In your games, 116 big mistakes were a free piece of theirs that you did not take, and 272 left one of your pieces to be taken.",
            "measured",
        ),
        Claim(
            "Here are three free pieces from your own games. In each, the rule's first question, what of theirs is loose, finds the move.",
            "coach",
        ),
    ),
    positions=(
        LessonPosition(
            fen="B2qk2r/Q1pbppbp/1pnp1np1/8/7P/2P2NP1/PP1PPP2/RNB1K2R b KQk - 0 8",
            question="Your game of 13 Aug 2026. You are Black, to move. What is loose?",
            steps=(
                Step(
                    uci="c6a7",
                    # d20: Nxa7 90, best Nxa7 90; played in the game: O-O 20
                    text=Claim(
                        "Nxa7 takes the queen. The queen on a7 was attacked by your knight on c6 and nothing defended it. In your game you castled, and the queen stayed loose for another move.",
                        "engine",
                        checks=(
                            Check(
                                fen="B2qk2r/Q1pbppbp/1pnp1np1/8/7P/2P2NP1/PP1PPP2/RNB1K2R b KQk - 0 8",
                                good=("Nxa7",),
                                bad=("O-O",),
                                points=(("Nxa7", 90), ("O-O", 20)),
                                where="own:https://www.chess.com/game/live/172944933748",
                            ),
                        ),
                    ),
                    role="good",
                    marks=("a7",),
                ),
                Step(
                    uci="a8b7",
                    # d20: Bb7 11, best Bb7 10
                    text=Claim(
                        "Bb7: White's bishop on a8 was loose too, attacked by your queen on d8, so White moves it.",
                        "engine",
                        checks=(
                            Check(
                                fen="B2qk2r/n1pbppbp/1p1p1np1/8/7P/2P2NP1/PP1PPP2/RNB1K2R w KQk - 0 9",
                                good=("Bb7",),
                                points=(("Bb7", 11),),
                                where="own:https://www.chess.com/game/live/172944933748",
                            ),
                        ),
                    ),
                    role="reply",
                    marks=("a8",),
                ),
                Step(
                    uci="d8b8",
                    # d20: Qb8 89, best c5 90
                    text=Claim(
                        "Qb8 attacks the bishop again. Before Nxa7 you were 6 points down; now you are 3 points up.",
                        "engine",
                        checks=(
                            Check(
                                fen="3qk2r/nBpbppbp/1p1p1np1/8/7P/2P2NP1/PP1PPP2/RNB1K2R b KQk - 1 9",
                                good=("Qb8",),
                                points=(("Qb8", 89), ("c5", 90)),
                                where="own:https://www.chess.com/game/live/172944933748",
                            ),
                        ),
                    ),
                    role="good",
                    marks=("b7",),
                ),
                Step(
                    uci="b7a6",
                    # d20: Ba6 11, best Ba6 11
                    text=Claim(
                        "Ba6 runs, and the game goes on with you 3 points up.",
                        "engine",
                        checks=(
                            Check(
                                fen="1q2k2r/nBpbppbp/1p1p1np1/8/7P/2P2NP1/PP1PPP2/RNB1K2R w KQk - 2 10",
                                good=("Ba6",),
                                points=(("Ba6", 11),),
                                where="own:https://www.chess.com/game/live/172944933748",
                            ),
                        ),
                    ),
                    role="reply",
                    marks=(),
                ),
            ),
            try_from=(0,),
            source="own:https://www.chess.com/game/live/172944933748",
            # goal: settled gain +9 for the side to move, at ply 2 (drills.settle)
            goal=Goal(kind="material", points=9),
        ),
        LessonPosition(
            fen="rnb1k1nr/pppp1ppp/4p3/8/1bPq4/6P1/PP1BPPBP/RN1QK1NR w KQkq - 0 6",
            question="Your game of 20 Jul 2026. You are White, to move. What is loose?",
            steps=(
                Step(
                    uci="d2b4",
                    # d20: Bxb4 80, best Bxb4 80; played in the game: Nf3 37
                    text=Claim(
                        "Bxb4 takes the bishop. The bishop on b4 was attacked by your bishop on d2 and nothing defended it: the queen on d4 cannot reach b4 past your pawn on c4. In your game you played Nf3.",
                        "engine",
                        checks=(
                            Check(
                                fen="rnb1k1nr/pppp1ppp/4p3/8/1bPq4/6P1/PP1BPPBP/RN1QK1NR w KQkq - 0 6",
                                good=("Bxb4",),
                                bad=("Nf3",),
                                points=(("Bxb4", 80), ("Nf3", 37)),
                                where="own:https://www.chess.com/game/live/171842226756",
                            ),
                        ),
                    ),
                    role="good",
                    marks=("b4",),
                ),
                Step(
                    uci="d4c4",
                    # d20: Qxc4 20, best Qxc4 20
                    text=Claim(
                        "Qxc4 takes a pawn back. You have still won 2 points: a bishop (3) for a pawn (1).",
                        "engine",
                        checks=(
                            Check(
                                fen="rnb1k1nr/pppp1ppp/4p3/8/1BPq4/6P1/PP2PPBP/RN1QK1NR b KQkq - 0 6",
                                good=("Qxc4",),
                                points=(("Qxc4", 20),),
                                where="own:https://www.chess.com/game/live/171842226756",
                            ),
                        ),
                    ),
                    role="reply",
                    marks=(),
                ),
                Step(
                    uci="b4c3",
                    # d20: Bc3 81, best Bc3 82
                    text=Claim(
                        "Bc3 brings the bishop back to safety, where your b2 pawn defends it.",
                        "engine",
                        checks=(
                            Check(
                                fen="rnb1k1nr/pppp1ppp/4p3/8/1Bq5/6P1/PP2PPBP/RN1QK1NR w KQkq - 0 7",
                                good=("Bc3",),
                                points=(("Bc3", 81),),
                                where="own:https://www.chess.com/game/live/171842226756",
                            ),
                        ),
                    ),
                    role="good",
                    marks=(),
                ),
                Step(
                    uci="f7f6",
                    # d20: f6 18, best f6 19
                    text=Claim(
                        "f6 shuts out your bishop on c3. You keep the extra piece.",
                        "engine",
                        checks=(
                            Check(
                                fen="rnb1k1nr/pppp1ppp/4p3/8/2q5/2B3P1/PP2PPBP/RN1QK1NR b KQkq - 1 7",
                                good=("f6",),
                                points=(("f6", 18),),
                                where="own:https://www.chess.com/game/live/171842226756",
                            ),
                        ),
                    ),
                    role="reply",
                    marks=(),
                ),
            ),
            try_from=(0,),
            source="own:https://www.chess.com/game/live/171842226756",
            # goal: settled gain +2 for the side to move, at ply 4 (drills.settle)
            goal=Goal(kind="material", points=2),
        ),
        LessonPosition(
            fen="r2q1rk1/pppn1pbp/3p2p1/3P2N1/2Pp4/5BPb/PP3P2/R1BQ1RK1 b - - 3 15",
            question="Another game of 20 Jul 2026. You are Black, to move. What is loose?",
            steps=(
                Step(
                    uci="h3f1",
                    # d20: Bxf1 84, best Bxf1 85; played in the game: Nf6 26
                    text=Claim(
                        "Bxf1 takes the rook. The king defends f1, but your bishop is cheaper than the rook: you give 3 and get 5. In your game you played Nf6.",
                        "engine",
                        checks=(
                            Check(
                                fen="r2q1rk1/pppn1pbp/3p2p1/3P2N1/2Pp4/5BPb/PP3P2/R1BQ1RK1 b - - 3 15",
                                good=("Bxf1",),
                                bad=("Nf6",),
                                points=(("Bxf1", 84), ("Nf6", 26)),
                                where="own:https://www.chess.com/game/live/171848471716",
                            ),
                        ),
                    ),
                    role="good",
                    marks=("f1",),
                ),
                Step(
                    uci="g1f1",
                    # d20: Kxf1 16, best Kxf1 16
                    text=Claim(
                        "Kxf1 takes back. You have won 2 points: a rook (5) for your bishop (3).",
                        "engine",
                        checks=(
                            Check(
                                fen="r2q1rk1/pppn1pbp/3p2p1/3P2N1/2Pp4/5BP1/PP3P2/R1BQ1bK1 w - - 0 16",
                                good=("Kxf1",),
                                points=(("Kxf1", 16),),
                                where="own:https://www.chess.com/game/live/171848471716",
                            ),
                        ),
                    ),
                    role="reply",
                    marks=(),
                ),
                Step(
                    uci="f8e8",
                    # d20: Re8 84, best Qe7 85
                    text=Claim(
                        "Re8 brings your rook to the open e-file.",
                        "engine",
                        checks=(
                            Check(
                                fen="r2q1rk1/pppn1pbp/3p2p1/3P2N1/2Pp4/5BP1/PP3P2/R1BQ1K2 b - - 0 16",
                                good=("Re8",),
                                points=(("Re8", 84), ("Qe7", 85)),
                                where="own:https://www.chess.com/game/live/171848471716",
                            ),
                        ),
                    ),
                    role="good",
                    marks=(),
                ),
            ),
            try_from=(0,),
            source="own:https://www.chess.com/game/live/171848471716",
            # goal: settled gain +2 for the side to move, at ply 3 (drills.settle)
            goal=Goal(kind="material", points=2),
        ),
    ),
)

LESSON_C = Lesson(
    way="C",
    title="Loose or not?",
    angle="Contrast: in each position ask the same question, is it loose? Count the defenders, the king included, and compare values.",
    intro=(
        Claim(
            "A piece that looks free is only free when nothing can take back, or when what you take is worth more than the piece you take it with.",
            "coach",
        ),
        Claim(
            "Three positions: a pawn that is not free, a bishop that is, and a free pawn that is worth less than your own loose bishop.",
            "coach",
        ),
    ),
    positions=(
        LessonPosition(
            fen="8/1B6/8/4k3/3p1p2/2q2Pp1/2P5/2K5 b - - 3 57",
            question="Black to move. Your queen on c3 can take the pawn on f3. Is that pawn loose?",
            steps=(
                Step(
                    uci="c3f3",
                    # d20: Qxf3 7, best g2 100: loses 93
                    text=Claim(
                        "Qxf3 is a mistake. The pawn on f3 is defended by the bishop on b7, and the queen (9) is worth more than the pawn (1). It was not loose. g2 was the best move.",
                        "engine",
                        checks=(
                            Check(
                                fen="8/1B6/8/4k3/3p1p2/2q2Pp1/2P5/2K5 b - - 3 57",
                                good=("g2",),
                                bad=("Qxf3",),
                                points=(("Qxf3", 7), ("g2", 100)),
                                where="lichess:XmSaf",
                            ),
                        ),
                    ),
                    role="bad",
                    marks=("f3", "b7"),
                ),
                Step(
                    uci="b7f3",
                    # d20: Bxf3 94, best Bxf3 93
                    text=Claim(
                        "Bxf3 takes the queen. Black was winning before this move; now White is.",
                        "engine",
                        checks=(
                            Check(
                                fen="8/1B6/8/4k3/3p1p2/5qp1/2P5/2K5 w - - 0 58",
                                good=("Bxf3",),
                                points=(("Bxf3", 94),),
                                where="lichess:XmSaf",
                            ),
                        ),
                    ),
                    role="reply",
                    marks=("f3",),
                ),
                Step(
                    uci="d4d3",
                    # d20: d3 4, best Ke6 6
                    text=Claim(
                        "d3 tries to make a passed pawn.",
                        "engine",
                        checks=(
                            Check(
                                fen="8/8/8/4k3/3p1p2/5Bp1/2P5/2K5 b - - 0 58",
                                good=("d3",),
                                points=(("d3", 4), ("Ke6", 6)),
                                where="lichess:XmSaf",
                            ),
                        ),
                    ),
                    role="reply",
                    marks=(),
                ),
                Step(
                    uci="c2d3",
                    # d20: cxd3 97, best cxd3 97
                    text=Claim(
                        "cxd3. White has a bishop against pawns.",
                        "engine",
                        checks=(
                            Check(
                                fen="8/8/8/4k3/5p2/3p1Bp1/2P5/2K5 w - - 0 59",
                                good=("cxd3",),
                                points=(("cxd3", 97),),
                                where="lichess:XmSaf",
                            ),
                        ),
                    ),
                    role="reply",
                    marks=(),
                ),
            ),
            try_from=(0,),
            source="lichess:XmSaf",
            # goal None: the line plays a mistake on purpose (role "bad")
            goal=None,
        ),
        LessonPosition(
            fen="3r2k1/1Q2b3/p3pp1B/6p1/7q/2N4P/PP3PP1/6K1 w - - 1 31",
            question="White to move. Black has just moved the rook from a8 to d8. Is the bishop on e7 loose?",
            steps=(
                Step(
                    uci="b7e7",
                    # d20: Qxe7 90, best Qxe7 90
                    text=Claim(
                        "Yes. The bishop on e7 is attacked by your queen and nothing defends it. Qxe7 takes it.",
                        "engine",
                        checks=(
                            Check(
                                fen="3r2k1/1Q2b3/p3pp1B/6p1/7q/2N4P/PP3PP1/6K1 w - - 1 31",
                                good=("Qxe7",),
                                points=(("Qxe7", 90),),
                                where="lichess:rXle3",
                            ),
                        ),
                    ),
                    role="good",
                    marks=("e7",),
                ),
                Step(
                    uci="h4h6",
                    # d20: Qxh6 10, best Qxh6 10
                    text=Claim(
                        "Qxh6 takes your bishop on h6. It was loose too: the queen on h4 attacked it and nothing defended it. Both sides had a loose bishop, and the side to move took first.",
                        "engine",
                        checks=(
                            Check(
                                fen="3r2k1/4Q3/p3pp1B/6p1/7q/2N4P/PP3PP1/6K1 b - - 0 31",
                                good=("Qxh6",),
                                points=(("Qxh6", 10),),
                                where="lichess:rXle3",
                            ),
                        ),
                    ),
                    role="reply",
                    marks=("h6",),
                ),
                Step(
                    uci="e7d8",
                    # d20: Qxd8+ 90, best Qxd8+ 90
                    text=Claim(
                        "Qxd8+ takes the rook as well: from e7 your queen attacked it and nothing defended it.",
                        "engine",
                        checks=(
                            Check(
                                fen="3r2k1/4Q3/p3pp1q/6p1/8/2N4P/PP3PP1/6K1 w - - 0 32",
                                good=("Qxd8+",),
                                points=(("Qxd8+", 90),),
                                where="lichess:rXle3",
                            ),
                        ),
                    ),
                    role="good",
                    marks=("d8",),
                ),
                Step(
                    uci="h6f8",
                    # d20: Qf8 10, best Qf8 10
                    text=Claim(
                        "Qf8 blocks the check.",
                        "engine",
                        checks=(
                            Check(
                                fen="3Q2k1/8/p3pp1q/6p1/8/2N4P/PP3PP1/6K1 b - - 0 32",
                                good=("Qf8",),
                                points=(("Qf8", 10),),
                                where="lichess:rXle3",
                            ),
                        ),
                    ),
                    role="reply",
                    marks=(),
                ),
                Step(
                    uci="d8d7",
                    # d20: Qd7 90, best Qd7 90
                    text=Claim(
                        "Qd7 keeps your queen active. From the start of this position you have won 5 points, and you are 4 points ahead.",
                        "engine",
                        checks=(
                            Check(
                                fen="3Q1qk1/8/p3pp2/6p1/8/2N4P/PP3PP1/6K1 w - - 1 33",
                                good=("Qd7",),
                                points=(("Qd7", 90),),
                                where="lichess:rXle3",
                            ),
                        ),
                    ),
                    role="good",
                    marks=(),
                ),
            ),
            try_from=(0,),
            source="lichess:rXle3",
            # goal: settled gain +5 for the side to move, at ply 5 (drills.settle)
            goal=Goal(kind="material", points=5),
        ),
        LessonPosition(
            fen="7k/8/3N4/7P/5P2/1r1B1Kp1/8/8 w - - 2 73",
            question="White to move. Your king can take the pawn on g3 for free. What else is loose?",
            steps=(
                Step(
                    uci="f3g3",
                    # d20: Kxg3 12, best Nf7+ 74: loses 62
                    text=Claim(
                        "Kxg3 is a mistake. The pawn was free, but your bishop on d3 was loose: the rook on b3 attacks it and nothing defends it. A free pawn (1) is not worth a loose bishop (3). Nf7+ was the best move.",
                        "engine",
                        checks=(
                            Check(
                                fen="7k/8/3N4/7P/5P2/1r1B1Kp1/8/8 w - - 2 73",
                                good=("Nf7+",),
                                bad=("Kxg3",),
                                points=(("Kxg3", 12), ("Nf7+", 75)),
                                where="lichess:jHQO7",
                            ),
                        ),
                    ),
                    role="bad",
                    marks=("d3", "b3"),
                ),
                Step(
                    uci="b3d3",
                    # d20: Rxd3+ 88, best Rxd3+ 88
                    text=Claim(
                        "Rxd3+ takes the bishop with check.",
                        "engine",
                        checks=(
                            Check(
                                fen="7k/8/3N4/7P/5P2/1r1B2K1/8/8 b - - 0 73",
                                good=("Rxd3+",),
                                points=(("Rxd3+", 88),),
                                where="lichess:jHQO7",
                            ),
                        ),
                    ),
                    role="reply",
                    marks=("d3",),
                ),
                Step(
                    uci="g3g4",
                    # d20: Kg4 12, best Kg4 12
                    text=Claim(
                        "Kg4 gets out of check.",
                        "engine",
                        checks=(
                            Check(
                                fen="7k/8/3N4/7P/5P2/3r2K1/8/8 w - - 0 74",
                                good=("Kg4",),
                                points=(("Kg4", 12),),
                                where="lichess:jHQO7",
                            ),
                        ),
                    ),
                    role="reply",
                    marks=(),
                ),
                Step(
                    uci="d3d6",
                    # d20: Rxd6 88, best Rxd6 88
                    text=Claim(
                        "Rxd6 takes the knight too: after the check, nothing defended it.",
                        "engine",
                        checks=(
                            Check(
                                fen="7k/8/3N4/7P/5PK1/3r4/8/8 b - - 1 74",
                                good=("Rxd6",),
                                points=(("Rxd6", 88),),
                                where="lichess:jHQO7",
                            ),
                        ),
                    ),
                    role="reply",
                    marks=("d6",),
                ),
            ),
            try_from=(0,),
            source="lichess:jHQO7",
            # goal None: the line plays a mistake on purpose (role "bad")
            goal=None,
        ),
    ),
)

# --- Know: 20 items (rule 7, why 6, applies 7) ---

KNOW = (
    KnowItem(
        id="lp-k01",
        type="rule",
        question="Which of these is the rule for loose pieces?",
        fen=None,
        options=(
            Option(
                "Before every move, find every loose piece, theirs and yours: take theirs, and never leave one of yours loose.",
                True,
                "This is the rule: it asks about both sides, before the move and after the move you plan.",
            ),
            Option(
                "Before every move, check that the piece you are about to move will be defended.",
                False,
                "Too narrow: moving one piece can leave a different piece loose, and the opponent's move can attack a piece you are not moving.",
            ),
            Option(
                "Before every move, look for their loose pieces and take them.",
                False,
                "Only half of it: it never asks whether your own pieces are loose, and 272 of your 356 loose-piece mistakes were your own pieces.",
            ),
            Option(
                "Before every move, count attackers and defenders on each piece: more defenders means it is safe.",
                False,
                "Value comes first: a rook defended twice but attacked by a knight is still lost for a knight.",
            ),
        ),
        checks=(),
        way="A",
    ),
    KnowItem(
        id="lp-k02",
        type="rule",
        question="When is a piece loose?",
        fen=None,
        options=(
            Option(
                "When it is attacked and nothing defends it, or when a cheaper piece attacks it.",
                True,
                "Both cases lose material: nothing takes back, or the taker is worth less than what it takes.",
            ),
            Option(
                "When it is attacked and nothing defends it.",
                False,
                "Misses the second case: a defended queen attacked by a knight is still loose, because the knight is cheaper.",
            ),
            Option(
                "Whenever it is attacked, however well it is defended.",
                False,
                "Attack alone does not make a piece loose: a bishop attacked by a rook and defended by a pawn is safe, because the rook would be lost for a bishop. Look at what defends it and at what is attacking it.",
            ),
            Option(
                "When it is far away from your king.",
                False,
                "Distance does not decide it. A piece next to your king can be loose, and a piece far away can be safe.",
            ),
        ),
        checks=(),
        way="A",
    ),
    KnowItem(
        id="lp-k03",
        type="rule",
        question="When does the rule say to look for loose pieces?",
        fen=None,
        options=(
            Option(
                "Every move: before you choose, and again on the board as it will be after the move you plan.",
                True,
                "Loose pieces appear on quiet moves as well as captures, so the check is every move, twice.",
            ),
            Option(
                "When the opponent has just captured something.",
                False,
                "Too rare: most loose pieces come from quiet moves, a piece moving to an attacked square or a defender walking away.",
            ),
            Option(
                "In the middlegame, when there are many pieces on the board.",
                False,
                "Endgames have loose pieces too: a rook next to the enemy king, or a knight the king can walk to.",
            ),
            Option(
                "When you have plenty of time on the clock.",
                False,
                "The check takes a few seconds, and it is the check that saves the most points in your games.",
            ),
        ),
        checks=(),
        way="A",
    ),
    KnowItem(
        id="lp-k04",
        type="rule",
        question="A piece of theirs is loose. What does the rule say?",
        fen=None,
        options=(
            Option(
                "Take it, after checking that the capture does not let them mate you or win something bigger.",
                True,
                "A loose piece is usually just free; the one check is what the capture allows.",
            ),
            Option(
                "Take it at once, every time.",
                False,
                "A free piece is not free when taking it lets them mate you or win your queen, so look at what the capture allows.",
            ),
            Option(
                "Leave it alone: a free piece is usually a trap.",
                False,
                "Most free pieces at your level are simply free: 116 of your big mistakes were a free piece you did not take.",
            ),
            Option(
                "Attack it a second time first, so the capture is safer.",
                False,
                "While you add an attacker, they move it or defend it. A loose piece is taken now.",
            ),
        ),
        checks=(),
        way="B",
    ),
    KnowItem(
        id="lp-k05",
        type="rule",
        question="One of your pieces is attacked and loose. What does the rule allow?",
        fen=None,
        options=(
            Option(
                "Any move that ends the danger: move it, defend it with something cheap enough, block the attack, take the attacker, or make a bigger threat.",
                True,
                "The rule only asks that the piece is not loose after your move; there are several ways to do that.",
            ),
            Option(
                "Only moving it away.",
                False,
                "Defending it, blocking the attack or taking the attacker can be just as good.",
            ),
            Option(
                "Defending it with another piece: that is always enough.",
                False,
                "Not when the attacker is cheaper: a rook defended by a pawn is still lost for a pawn if a pawn attacks it.",
            ),
            Option(
                "Ignoring it and attacking one of their pieces instead.",
                False,
                "An equal threat just lets them take first; only a bigger threat, such as a mate, can ignore it.",
            ),
        ),
        checks=(),
        way="A",
    ),
    KnowItem(
        id="lp-k06",
        type="rule",
        question="You have chosen a move. What is the last check before you play it?",
        fen=None,
        options=(
            Option(
                "Picture the board after the move: is any of my pieces now loose, including one the moving piece used to defend?",
                True,
                "This is the second half of the rule: a move can leave another piece without its defender.",
            ),
            Option(
                "Check that the moving piece lands on a square nothing attacks.",
                False,
                "Only half: the piece left behind is often the one lost, like a rook that the king stops defending.",
            ),
            Option(
                "Check that the move develops a piece.",
                False,
                "Development says nothing about whether a piece is left loose.",
            ),
            Option(
                "Check that the move is not a pawn move.",
                False,
                "Any move can leave a piece loose. A pawn move is a problem only when the pawn was defending something.",
            ),
        ),
        checks=(),
        way="C",
    ),
    KnowItem(
        id="lp-k07",
        type="rule",
        question="Which of these is true about the king and loose pieces?",
        fen=None,
        options=(
            Option(
                "The king defends and attacks like a piece: a piece next to the enemy king with nothing else defending it can be taken by the king.",
                True,
                "The king takes anything next to it that nothing defends, even a piece that gives check.",
            ),
            Option(
                "A check is always safe, because the opponent has to answer it.",
                False,
                "Taking the checking piece is an answer: a rook that checks next to the king with nothing defending it is taken by the king.",
            ),
            Option(
                "The king cannot take a piece that is giving it check.",
                False,
                "It can, whenever nothing defends the checking piece.",
            ),
            Option(
                "The king does not count as a defender.",
                False,
                "It does: a pawn next to the king is defended by it, so a queen that takes that pawn is taken by the king.",
            ),
        ),
        checks=(),
        way="C",
    ),
    KnowItem(
        id="lp-k08",
        type="why",
        question="Why does a loose piece matter so much?",
        fen=None,
        options=(
            Option(
                "It can be taken without anything being taken back, or for less than it is worth, so you lose material for nothing.",
                True,
                "Material lost for nothing is what decides most games at your level.",
            ),
            Option(
                "Because a loose piece cannot move.", False, "It can move; the trouble is that it can be taken first."
            ),
            Option(
                "Because the opponent's pieces become more active.",
                False,
                "That can follow, but the direct cost is the material you lose.",
            ),
            Option(
                "Because a loose piece makes your king unsafe.",
                False,
                "Sometimes, but a loose rook in the corner is lost however safe your king is.",
            ),
        ),
        checks=(),
        way="A",
    ),
    KnowItem(
        id="lp-k09",
        type="why",
        question="A pawn attacks your knight, and your knight is defended. Why is the knight still loose?",
        fen=None,
        options=(
            Option(
                "If the pawn takes and you take back, you have lost your knight (3) and taken their pawn (1): you are 2 points down.",
                True,
                "Being defended only helps when the attacker is worth as much as the piece or more.",
            ),
            Option(
                "It is not loose, because it is defended.",
                False,
                "Defended is not enough when the attacker is cheaper: the trade itself loses 2 points.",
            ),
            Option(
                "Because a pawn that takes cannot be taken back.",
                False,
                "It can be taken back; the problem is the trade, 1 for 3.",
            ),
            Option(
                "Because knights are worth less than pawns in the endgame.",
                False,
                "A knight is worth 3 and a pawn 1 at every stage; that is why the trade loses.",
            ),
        ),
        checks=(),
        way="C",
    ),
    KnowItem(
        id="lp-k10",
        type="why",
        question="Why look at the board again after the move you plan?",
        fen=None,
        options=(
            Option(
                "Because the move can take a defender away from another piece, or open a line to it, and then that piece is loose.",
                True,
                "Pieces defend each other; when one moves, its old job is left undone.",
            ),
            Option(
                "Because the opponent may have moved in the meantime.",
                False,
                "Nothing has moved yet: the only change to picture is your own move.",
            ),
            Option(
                "To check only that the moving piece is defended on its new square.",
                False,
                "That is part of it, but the piece left behind is often the one lost, as when a king walks away from its rook.",
            ),
            Option(
                "To find a better square for the same piece.",
                False,
                "Useful, but not the reason here: the rule asks what your move leaves loose.",
            ),
        ),
        checks=(),
        way="C",
    ),
    KnowItem(
        id="lp-k11",
        type="why",
        question="Why can a queen not safely take a pawn that a bishop defends?",
        fen=None,
        options=(
            Option(
                "The bishop takes the queen back: you give 9 points for 1.",
                True,
                "The defended pawn is not loose against a queen, because the queen is worth more.",
            ),
            Option("Because a queen may not take pawns.", False, "It may; it is the trade that loses."),
            Option(
                "Because defended pieces can never be taken.",
                False,
                "They can be taken; it only loses when the taker is worth more than what it takes.",
            ),
            Option(
                "Because the bishop pins the queen.",
                False,
                "No pin is needed: the bishop simply takes back on the same square.",
            ),
        ),
        checks=(),
        way="C",
    ),
    KnowItem(
        id="lp-k12",
        type="why",
        question="Why look for loose pieces right after your opponent's move?",
        fen=None,
        options=(
            Option(
                "Their move may attack one of your pieces, or leave one of theirs without a defender: both make new loose pieces.",
                True,
                "The board has just changed, so the loose pieces may have changed too.",
            ),
            Option(
                "Because their move always threatens something.",
                False,
                "Not always, but when it does you must see it before you move.",
            ),
            Option(
                "Because pieces can only be taken right after the opponent moves.",
                False,
                "Pieces can be taken on any move; right after theirs is when the board has just changed.",
            ),
            Option(
                "To judge whether their move was good or bad.",
                False,
                "Grading their move does not help; the rule asks what is loose now.",
            ),
        ),
        checks=(),
        way="B",
    ),
    KnowItem(
        id="lp-k13",
        type="why",
        question="Why does winning one loose piece usually decide a game at your level?",
        fen=None,
        options=(
            Option(
                "The material stays won: unless you leave something loose in return, they have nothing to win it back with.",
                True,
                "An extra piece is a lasting advantage; the danger is giving it back by leaving one of yours loose.",
            ),
            Option(
                "Because the opponent usually resigns.",
                False,
                "Most players play on; the point is that the material stays.",
            ),
            Option(
                "Because an extra piece always leads to a quick mate.",
                False,
                "Not always quickly: it gives you more material, which wins as long as you do not give it back.",
            ),
            Option(
                "Because it opens lines to their king.",
                False,
                "Sometimes, but the lasting gain is the extra material itself.",
            ),
        ),
        checks=(),
        way="A",
    ),
    # d20: best Ke3 50; Ne5 50, Ke3 50, Kd3 50, Nh6 4
    KnowItem(
        id="lp-k14",
        type="applies",
        question="White to move. Which of these moves leaves a piece loose?",
        fen="6n1/4k1P1/4p3/8/5PN1/8/3K4/8 w - - 5 55",
        options=(
            Option(
                "Nh6: the knight on g8 attacks h6, and nothing would defend your knight there.",
                True,
                "Nh6 puts the knight on an attacked square with no defender: Nxh6 wins it.",
            ),
            Option(
                "Ne5: the knight goes to the centre.",
                False,
                "Nothing of Black's attacks e5, so the knight is safe there.",
            ),
            Option("Ke3: the king steps forward.", False, "No piece is left loose: the knight on g4 is not attacked."),
            Option("Kd3: the king steps forward.", False, "No piece is left loose: the knight on g4 is not attacked."),
        ),
        checks=(
            Check(
                fen="6n1/4k1P1/4p3/8/5PN1/8/3K4/8 w - - 5 55",
                good=("Ne5", "Ke3", "Kd3"),
                bad=("Nh6",),
                points=(("Ne5", 50), ("Ke3", 50), ("Kd3", 50), ("Nh6", 4)),
                where="lichess:92FPS",
            ),
        ),
        way="A",
    ),
    # d20: best Na4 47; Ne4 47, Ke5 0, Kf5 0
    KnowItem(
        id="lp-k15",
        type="applies",
        question="White to move. What does the rule say?",
        fen="8/8/1p6/1P6/2k2K2/2N5/8/8 w - - 5 61",
        options=(
            Option(
                "Your knight on c3 is attacked by the king and nothing defends it: move it to safety, for example Ne4.",
                True,
                "The king can take any piece next to it that nothing defends; Ne4 keeps the knight.",
            ),
            Option(
                "Nothing is loose: kings do not take pieces.",
                False,
                "The king takes like any piece: Kxc3 would win the knight.",
            ),
            Option(
                "Ke5: bring your king over to help.",
                False,
                "From e5 the king does not reach c3, so Kxc3 wins the knight.",
            ),
            Option(
                "Kf5: keep the king active.",
                False,
                "From f5 the king does not reach c3 either, so Kxc3 wins the knight.",
            ),
        ),
        checks=(
            Check(
                fen="8/8/1p6/1P6/2k2K2/2N5/8/8 w - - 5 61",
                good=("Ne4",),
                bad=("Ke5", "Kf5"),
                points=(("Ne4", 47), ("Ke5", 0), ("Kf5", 0)),
                where="lichess:9GOPS",
            ),
        ),
        way="C",
    ),
    # d20: best Rf8 100; Rf1 100, Ke6 0, Ke7 0
    KnowItem(
        id="lp-k16",
        type="applies",
        question="White to move. What does the rule say?",
        fen="8/8/3K2k1/3P3p/6p1/5R2/8/8 w - - 0 64",
        options=(
            Option(
                "The rook on f3 is attacked by the pawn on g4, a cheaper piece: move the rook, for example Rf1.",
                True,
                "If the rook stays, gxf3 wins 4 points (5 for 1) even if something takes back, and White has nothing stronger here; Rf1 keeps it.",
            ),
            Option("Ke6: push on with the king, the rook can wait.", False, "Then gxf3 takes the rook."),
            Option(
                "Ke7: bring the king to the kingside first, the rook can wait.",
                False,
                "Then gxf3 takes the rook; the rook must move first.",
            ),
            Option(
                "Nothing is loose: a pawn cannot take a rook.",
                False,
                "A pawn takes diagonally forward: the g4 pawn takes on f3.",
            ),
        ),
        checks=(
            Check(
                fen="8/8/3K2k1/3P3p/6p1/5R2/8/8 w - - 0 64",
                good=("Rf1",),
                bad=("Ke6", "Ke7"),
                points=(("Rf1", 100), ("Ke6", 0), ("Ke7", 0)),
                where="lichess:20CSj",
            ),
        ),
        way="A",
    ),
    # d20: best Bc6 67; Bc6 66, Rb5+ 20, Rd4+ 11
    KnowItem(
        id="lp-k17",
        type="applies",
        question="Black to move. What does the rule say?",
        fen="2r3k1/3p1p2/1B2p1p1/3rP2p/bK3P2/2R3P1/1R5P/8 b - - 13 42",
        options=(
            Option(
                "Your bishop on a4 is next to White's king and nothing defends it: save it with Bc6.",
                True,
                "The king attacks a4 and nothing guards it; Bc6 moves it to a safe square.",
            ),
            Option(
                "Rb5+: give check first, the bishop can wait.",
                False,
                "The king answers the check by taking the bishop: Kxa4.",
            ),
            Option(
                "Nothing is loose: kings do not take pieces.",
                False,
                "The king takes like any piece: Kxa4 would win the bishop.",
            ),
            Option(
                "Rd4+: give check with the other rook.",
                False,
                "The rook lands on a square the bishop on b6 attacks, and nothing defends it there: Bxd4 takes it.",
            ),
        ),
        checks=(
            Check(
                fen="2r3k1/3p1p2/1B2p1p1/3rP2p/bK3P2/2R3P1/1R5P/8 b - - 13 42",
                good=("Bc6",),
                bad=("Rb5+", "Rd4+"),
                points=(("Bc6", 66), ("Rb5+", 20), ("Rd4+", 11)),
                where="lichess:TP6Mx",
            ),
        ),
        way="A",
    ),
    # d20: best Qe1 73; Qe1 74, Ne7+ 15
    KnowItem(
        id="lp-k18",
        type="applies",
        question="White to move. You would like to give check with Ne7+. What does the rule say?",
        fen="5rk1/5pp1/1np1r1qp/1p2PN2/p2P4/P2R2QP/1P4P1/5RK1 w - - 5 30",
        options=(
            Option(
                "Do not play it: e7 is attacked by the rook on e6 and nothing of yours defends it, so Rxe7 wins the knight.",
                True,
                "A check is not safe when the checking piece can simply be taken.",
            ),
            Option(
                "Play it: a check is always safe, because they must answer it.",
                False,
                "Rxe7 answers the check by taking the knight.",
            ),
            Option(
                "Play it: the queen on g3 defends e7.",
                False,
                "The queen on g3 does not reach e7; nothing of yours defends that square.",
            ),
            Option(
                "Play it: the knight is worth less than the rook, so they will not take.",
                False,
                "Taking a loose knight costs them nothing: no piece takes back on e7.",
            ),
        ),
        checks=(
            Check(
                fen="5rk1/5pp1/1np1r1qp/1p2PN2/p2P4/P2R2QP/1P4P1/5RK1 w - - 5 30",
                good=("Qe1",),
                bad=("Ne7+",),
                points=(("Qe1", 74), ("Ne7+", 15)),
                where="lichess:Rx5Pr",
            ),
        ),
        way="B",
    ),
    # d20: best Rxd8 90; e3 90, Qxc2+ 11
    KnowItem(
        id="lp-k19",
        type="applies",
        question="Black to move. Is the pawn on c2 free to take?",
        fen="r2R4/7k/2q1p1p1/4PnPp/1B2p2P/pP6/P1P5/1K1R4 b - - 0 35",
        options=(
            Option(
                "No: the king on b1 defends it, so Qxc2+ gives your queen (9) for a pawn (1).",
                True,
                "The king counts as a defender; the pawn is not loose against a queen.",
            ),
            Option(
                "Yes: nothing defends it, so Qxc2+ wins a pawn with check.",
                False,
                "The king on b1 defends c2 and takes the queen back.",
            ),
            Option(
                "Yes: a queen that gives check cannot be taken.",
                False,
                "A checking queen can be taken; here the king takes it.",
            ),
            Option(
                "Yes: taking with check is always safe.",
                False,
                "A capture with check is still a trade when the piece can be taken back, here 9 for 1.",
            ),
        ),
        checks=(
            Check(
                fen="r2R4/7k/2q1p1p1/4PnPp/1B2p2P/pP6/P1P5/1K1R4 b - - 0 35",
                good=("e3",),
                bad=("Qxc2+",),
                points=(("e3", 90), ("Qxc2+", 11)),
                where="lichess:DPNxl",
            ),
        ),
        way="C",
    ),
    # d20: best Rxa4 100; Rxa4 100, Kxb4 100, Kb3 8
    KnowItem(
        id="lp-k20",
        type="applies",
        question="Black to move. What does the rule say?",
        fen="8/8/6p1/r6p/PP6/2k3K1/8/8 b - - 0 56",
        options=(
            Option(
                "Your rook on a5 is attacked by the b4 pawn: take care of it first, for example Rxa4.",
                True,
                "A pawn attacking a rook wins the rook for a pawn; Rxa4 moves the rook and takes a pawn.",
            ),
            Option("Kb3: walk the king to the a-pawn first.", False, "Then bxa5 takes the rook."),
            Option(
                "Nothing is loose: the rook is attacked by only one pawn.",
                False,
                "One cheaper attacker is enough: bxa5 wins the rook.",
            ),
            Option(
                "Leave the rook: it is worth more than a pawn, so the pawn will not dare to take it.",
                False,
                "That is exactly why the pawn takes it: bxa5 wins 4 points.",
            ),
        ),
        checks=(
            Check(
                fen="8/8/6p1/r6p/PP6/2k3K1/8/8 b - - 0 56",
                good=("Rxa4", "Kxb4"),
                bad=("Kb3",),
                points=(("Rxa4", 100), ("Kxb4", 100), ("Kb3", 8)),
                where="lichess:xozjW",
            ),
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
    # d20: Rxd2 loses 28 for Black (best Bc5, 43 -> 15).
    #   27. Rxc6 Rb2; owner moves are the engine's best, replies best; proof: +3 on the board after owner move 1 and the reply.
    ExplainItem(
        id="lp-e01",
        fen_before="6k1/2p1bp1p/1pb3p1/6N1/P2r3P/1P2N1P1/3PPK2/2R5 b - - 1 26",
        bad_uci="d4d2",
        line=("c1c6", "d2b2"),
        goal=Goal(kind="material", points=3),
        max_moves=2,
        source="own:https://www.chess.com/game/live/172944933748",
        side_note="You play White here: your opponent's side in your game of 13 Aug 2026.",
    ),
    # d20: Ng4 loses 36 for Black (best Nxe4, 42 -> 7).
    #   15. fxg4 Bxg4 16. Bxg4 c4; owner moves are the engine's best, replies best; proof: +5 on the board after owner move 2 and the reply.
    ExplainItem(
        id="lp-e02",
        fen_before="r4rk1/pp3pb1/1n1p1npp/q1pPp2b/4P3/2P2PQN/PP2B1PP/RNB2RK1 b - - 1 14",
        bad_uci="f6g4",
        line=("f3g4", "h5g4", "e2g4", "c5c4"),
        goal=Goal(kind="material", points=5),
        max_moves=3,
        source="own:https://www.chess.com/game/live/172314045896",
        side_note="You play White here: your opponent's side in your game of 30 Jul 2026.",
    ),
    # d20: Qb6 loses 71 for Black (best Nxd5, 90 -> 18).
    #   13. Nxb6 Nxb6; owner moves are the engine's best, replies best; proof: +6 on the board after owner move 1 and the reply.
    ExplainItem(
        id="lp-e03",
        fen_before="r2q1rk1/pp2ppbp/3p1np1/2pN4/2n1P3/7P/PPPPQPP1/R1B2RK1 b - - 1 12",
        bad_uci="d8b6",
        line=("d5b6", "c4b6"),
        goal=Goal(kind="material", points=6),
        max_moves=2,
        source="own:https://www.chess.com/game/live/172264232450",
        side_note="You play White here: your opponent's side in your game of 29 Jul 2026.",
    ),
    # d20: Qc1+ loses 58 for Black (best Nxe3, 61 -> 3).
    #   15. Bxc1 Nf6; owner moves are the engine's best, replies best; proof: +9 on the board after owner move 1 and the reply.
    ExplainItem(
        id="lp-e04",
        fen_before="r4rk1/p1p2pb1/2Qpb1pp/4p3/4P1n1/1N1PB3/PqP1BPPP/RN2K2R b KQ - 1 14",
        bad_uci="b2c1",
        line=("e3c1", "g4f6"),
        goal=Goal(kind="material", points=9),
        max_moves=2,
        source="own:https://www.chess.com/game/live/171996856110",
        side_note="You play White here: your opponent's side in your game of 23 Jul 2026.",
    ),
    # d20: Rf1+ loses 67 for Black (best Rfg2+, 87 -> 20).
    #   41. Kxf1 Rf2+; owner moves are the engine's best, replies best; proof: +5 on the board after owner move 1 and the reply.
    ExplainItem(
        id="lp-e05",
        fen_before="8/1p4Rp/8/8/6R1/4k1p1/5r1r/6K1 b - - 3 40",
        bad_uci="f2f1",
        line=("g1f1", "h2f2"),
        goal=Goal(kind="material", points=5),
        max_moves=2,
        source="own:https://www.chess.com/game/live/171842732632",
        side_note="You play White here: your opponent's side in your game of 20 Jul 2026.",
    ),
    # d20: Bb7 loses 47 for Black (best Rb8, 69 -> 21).
    #   13. Bxb7 Rb8; owner moves are the engine's best, replies best; proof: +3 on the board after owner move 1 and the reply.
    ExplainItem(
        id="lp-e06",
        fen_before="r1bq1rk1/p1pnppbp/1p1p1np1/8/8/1PN2B1N/P1PP1PPP/R1BQR1K1 b - - 1 12",
        bad_uci="c8b7",
        line=("f3b7", "a8b8"),
        goal=Goal(kind="material", points=3),
        max_moves=2,
        source="own:https://www.chess.com/game/live/171799356672",
        side_note="You play White here: your opponent's side in your game of 19 Jul 2026.",
    ),
    # d20: Rg4 loses 57 for White (best Rd4, 78 -> 21).
    #   30... Qxg4 31. Rf4; owner moves are the engine's best, replies best; proof: +5 on the board after owner move 1 and the reply.
    ExplainItem(
        id="lp-e07",
        fen_before="1k5r/1r1qb1pp/1p1p1p2/8/P1R5/1P2B3/2PQ2PP/5R1K w - - 1 30",
        bad_uci="c4g4",
        line=("d7g4", "f1f4"),
        goal=Goal(kind="material", points=5),
        max_moves=2,
        source="lichess:JtVnq",
        side_note="A position from a Lichess game. You play Black.",
    ),
    # d20: Bb7 loses 43 for Black (best b5, 62 -> 18).
    #   27. Bxb7 Rxe1 28. Kxe1 Ke5; owner moves are the engine's best, replies best; proof: +3 on the board after owner move 2 and the reply.
    ExplainItem(
        id="lp-e09",
        fen_before="4r3/p2p1p1p/bp3kp1/2p5/2P1B3/1P3P2/P4KPP/4R3 b - - 2 26",
        bad_uci="a6b7",
        line=("e4b7", "e8e1", "f2e1", "f6e5"),
        goal=Goal(kind="material", points=3),
        max_moves=3,
        source="lichess:N67iW",
        side_note="A position from a Lichess game. You play White.",
    ),
    # d20: e3 loses 80 for Black (best Rf2+, 100 -> 19).
    #   59. Kxf3 g2; owner moves are the engine's best, replies best; proof: +5 on the board after owner move 1 and the reply.
    ExplainItem(
        id="lp-e10",
        fen_before="8/6k1/8/6Pp/4p2P/5rp1/6K1/8 b - - 7 58",
        bad_uci="e4e3",
        line=("g2f3", "g3g2"),
        goal=Goal(kind="material", points=5),
        max_moves=2,
        source="lichess:D5cA1",
        side_note="A position from a Lichess game. You play White.",
    ),
    # d20: Rxc3 loses 70 for Black (best Bf6, 86 -> 15).
    #   29. Rxd8+ Kh7 30. Rxa8 Rc1+; owner moves are the engine's best, replies best; proof: +6 on the board after owner move 2 and the reply.
    ExplainItem(
        id="lp-e11",
        fen_before="b1rb3k/5pp1/1P1Rp1p1/8/8/2N4P/P4PP1/6K1 b - - 0 28",
        bad_uci="c8c3",
        line=("d6d8", "h8h7", "d8a8", "c3c1"),
        goal=Goal(kind="material", points=6),
        max_moves=3,
        source="lichess:H5tv6",
        side_note="A position from a Lichess game. You play White.",
    ),
    # d20: Bxa3 loses 56 for Black (best Rb3, 82 -> 26).
    #   25. Bxa3 Rxb1+ 26. Nxb1 Nd5; owner moves are the engine's best, replies best; proof: +3 on the board after owner move 2 and the reply.
    ExplainItem(
        id="lp-e13",
        fen_before="1r4k1/4bppp/4pn2/p7/2pP4/P1N5/1B3PPP/1R4K1 b - - 3 24",
        bad_uci="e7a3",
        line=("b2a3", "b8b1", "c3b1", "f6d5"),
        goal=Goal(kind="material", points=3),
        max_moves=3,
        source="lichess:a4j2v",
        side_note="A position from a Lichess game. You play White.",
    ),
    # d20: Nf2+ loses 49 for Black (best Rxe1, 73 -> 24).
    #   19. Qxf2 Rxe1+ 20. Qxe1 Bd7; owner moves are the engine's best, replies best; proof: +3 on the board after owner move 2 and the reply.
    ExplainItem(
        id="lp-e14",
        fen_before="r1b3k1/1p4bp/pq4p1/2pPrp2/6n1/P1NB4/1P4PP/R1B1RQ1K b - - 1 18",
        bad_uci="g4f2",
        line=("f1f2", "e5e1", "f2e1", "c8d7"),
        goal=Goal(kind="material", points=3),
        max_moves=3,
        source="lichess:z53Pr",
        side_note="A position from a Lichess game. You play White.",
    ),
    # d20: a7 loses 86 for White (best Rxa4, 100 -> 13).
    #   49... Rxa5 50. Ke4; owner moves are the engine's best, replies best; proof: +5 on the board after owner move 1 and the reply.
    ExplainItem(
        id="lp-e15",
        fen_before="8/8/P4k2/R6P/r7/3K4/8/8 w - - 3 49",
        bad_uci="a6a7",
        line=("a4a5", "d3e4"),
        goal=Goal(kind="material", points=5),
        max_moves=2,
        source="lichess:dQWGR",
        side_note="A position from a Lichess game. You play Black.",
    ),
    # d20: Nxe6 loses 51 for Black (best Rh1+, 86 -> 35).
    #   36. Bxe6+ Kf8 37. Bxh3 Kf7; owner moves are the engine's best, replies best; proof: +8 on the board after owner move 2 and the reply.
    ExplainItem(
        id="lp-e17",
        fen_before="5nk1/p5pp/1p2P3/2pB4/2P4P/7r/P7/K7 b - - 0 35",
        bad_uci="f8e6",
        line=("d5e6", "g8f8", "e6h3", "f8f7"),
        goal=Goal(kind="material", points=8),
        max_moves=3,
        source="lichess:vTt9P",
        side_note="A position from a Lichess game. You play White.",
    ),
    # d20: Rxe2+ loses 49 for White (best Kf3, 50 -> 0).
    #   69... Kxe2 70. Ke5; owner moves are the engine's best, replies best; proof: +5 on the board after owner move 1 and the reply.
    ExplainItem(
        id="lp-e18",
        fen_before="8/8/8/4R3/3p1K2/8/3kp3/8 w - - 2 69",
        bad_uci="e5e2",
        line=("d2e2", "f4e5"),
        goal=Goal(kind="material", points=5),
        max_moves=2,
        source="lichess:PA8uO",
        side_note="A position from a Lichess game. You play Black.",
    ),
    # d20: Qxf5 loses 34 for Black (best Re8, 45 -> 11).
    #   29. Nxe7+ Kh8 30. Nxf5 Nd8; owner moves are the engine's best, replies best; proof: +14 on the board after owner move 2 and the reply.
    ExplainItem(
        id="lp-e19",
        fen_before="6k1/1p2r1p1/4n1Np/p1q2Q2/8/4P2P/5PP1/1R4K1 b - - 3 28",
        bad_uci="c5f5",
        line=("g6e7", "g8h8", "e7f5", "e6d8"),
        goal=Goal(kind="material", points=14),
        max_moves=3,
        source="lichess:azaX4",
        side_note="You play White here: a position from a Lichess puzzle.",
    ),
    # d20: Rxb2 loses 44 for Black (best h5, 56 -> 12).
    #   26. Qxa8+ Nf8 27. Rxb2 Qd7; owner moves are the engine's best, replies best; proof: +10 on the board after owner move 2 and the reply.
    ExplainItem(
        id="lp-e21",
        fen_before="rr4k1/2q2ppp/4p1n1/p1p5/P1P1Q3/6P1/BR3P1P/1R4K1 b - - 0 25",
        bad_uci="b8b2",
        line=("e4a8", "g6f8", "b1b2", "c7d7"),
        goal=Goal(kind="material", points=10),
        max_moves=3,
        source="lichess:uk47T",
        side_note="You play White here: a position from a Lichess puzzle.",
    ),
    # d20: Bxh2+ loses 31 for Black (best Rb8, 64 -> 32).
    #   12. Kxh2 Ng4+; owner moves are the engine's best, replies best; proof: +3 on the board after owner move 1 and the reply.
    ExplainItem(
        id="lp-e22",
        fen_before="r2q1rk1/p1p3pp/2pb1n2/3p1bB1/8/8/PPP1BPPP/RN1QR1K1 b - - 5 11",
        bad_uci="d6h2",
        line=("g1h2", "f6g4"),
        goal=Goal(kind="material", points=3),
        max_moves=2,
        source="lichess:VnpbF",
        side_note="You play White here: a position from a Lichess puzzle.",
    ),
    # d20: Rxf3 loses 66 for White (best g5, 79 -> 13).
    #   33... Qxf3 34. Qf5+; owner moves are the engine's best, replies best; proof: +5 on the board after owner move 1 and the reply.
    ExplainItem(
        id="lp-e24",
        fen_before="4r2r/1p3kb1/p2p1q2/3Pp3/6P1/2P1BpP1/PPQ2R2/R5K1 w - - 6 33",
        bad_uci="f2f3",
        line=("f6f3", "c2f5"),
        goal=Goal(kind="material", points=5),
        max_moves=2,
        source="lichess:DzIYz",
        side_note="You play Black here: a position from a Lichess puzzle.",
    ),
    # d20: Bxf7+ loses 30 for White (best Bxf6, 69 -> 39).
    #   11... Kxf7 12. Bxf6 Bxf6 13. Nd5; owner moves are the engine's best, replies best; proof: +3 on the board after owner move 2 and the reply.
    ExplainItem(
        id="lp-e25",
        fen_before="rn1qk2r/1b2bppp/p2pBn2/6B1/1p1NP3/2N2Q2/PPP2PPP/R3K2R w KQkq - 0 11",
        bad_uci="e6f7",
        line=("e8f7", "g5f6", "e7f6", "c3d5"),
        goal=Goal(kind="material", points=3),
        max_moves=3,
        source="lichess:2DH1v",
        side_note="You play Black here: a position from a Lichess puzzle.",
    ),
    # d20: Rxd6 loses 27 for Black (best Rd8, 81 -> 54).
    #   30. exd6 Rxe1+ 31. Qxe1 Qxg4+; owner moves are the engine's best, replies best; proof: +4 on the board after owner move 2 and the reply.
    ExplainItem(
        id="lp-e26",
        fen_before="4r1k1/6p1/p2Nrpq1/1p2P3/6P1/2P3Q1/PP6/4R1K1 b - - 1 29",
        bad_uci="e6d6",
        line=("e5d6", "e8e1", "g3e1", "g6g4"),
        goal=Goal(kind="material", points=4),
        max_moves=3,
        source="lichess:5XA5P",
        side_note="You play White here: a position from a Lichess puzzle.",
    ),
    # d20: Rxc8 loses 58 for White (best g4, 75 -> 17).
    #   24... Qxd1+ 25. Kg2 Rxc8 26. d7; owner moves are the engine's best, replies best; proof: +10 on the board after owner move 2 and the reply.
    ExplainItem(
        id="lp-e27",
        fen_before="2rr2k1/1p3p1p/p2P2p1/5n2/4NQ2/1q4P1/5P1P/2RR2K1 w - - 0 24",
        bad_uci="c1c8",
        line=("b3d1", "g1g2", "d8c8", "d6d7"),
        goal=Goal(kind="material", points=10),
        max_moves=3,
        source="lichess:eSgmS",
        side_note="You play Black here: a position from a Lichess puzzle.",
    ),
    # d20: Nxc2+ loses 44 for Black (best Nxg2+, 67 -> 23).
    #   16. Bxc2 g6 17. Qxa8 Qb6; owner moves are the engine's best, replies best; proof: +8 on the board after owner move 2 and the reply.
    ExplainItem(
        id="lp-e28",
        fen_before="rn1q1rk1/4bppp/p2p4/4p3/P3Q3/1N1BnP2/1PP3PP/R3K2R b KQ - 1 15",
        bad_uci="e3c2",
        line=("d3c2", "g7g6", "e4a8", "d8b6"),
        goal=Goal(kind="material", points=8),
        max_moves=3,
        source="lichess:JKk8R",
        side_note="You play White here: a position from a Lichess puzzle.",
    ),
    # d20: Nc2+ loses 49 for Black (best Nxf3+, 84 -> 36).
    #   15. Qxc2 Qxe3 16. Qxc8+ Ke7 17. Qxb7+ Nd7; owner moves are the engine's best, replies best; proof: +4 on the board after owner move 3 and the reply.
    ExplainItem(
        id="lp-e29",
        fen_before="rnb1k2r/pp3pb1/1q2p1p1/3p2Np/3n3P/1N2BP2/PP2B1P1/R2QK2R b KQkq - 1 14",
        bad_uci="d4c2",
        line=("d1c2", "b6e3", "c2c8", "e8e7", "c8b7", "b8d7"),
        goal=Goal(kind="material", points=4),
        max_moves=4,
        source="lichess:8buP1",
        side_note="You play White here: a position from a Lichess puzzle.",
    ),
    # d20: Ra7 loses 85 for White (best Bf2, 98 -> 13).
    #   30... Nxe3+ 31. Ke2 Nxd5 32. Rxc7+ Nxc7 33. Ra7; owner moves are the engine's best, replies best; proof: +8 on the board after owner move 3 and the reply.
    ExplainItem(
        id="lp-e30",
        fen_before="3r1r2/2q1k1bp/3N2p1/1pPQPp2/2n2P2/2P1B3/R6P/R4K2 w - - 2 30",
        bad_uci="a2a7",
        line=("c4e3", "f1e2", "e3d5", "a7c7", "d5c7", "a1a7"),
        goal=Goal(kind="material", points=8),
        max_moves=4,
        source="lichess:F9yg6",
        side_note="You play Black here: a position from a Lichess puzzle.",
    ),
    # d20: Nxe7+ loses 43 for White (best Bxc6, 63 -> 20).
    #   11... Nxe7 12. Bxd7+ Rxd7 13. Rxd7 Kxd7 14. h3; owner moves are the engine's best, replies best; proof: +3 on the board after owner move 3 and the reply.
    ExplainItem(
        id="lp-e31",
        fen_before="2kr3r/pppbppbp/2n3p1/1B1NP3/5Bn1/5N2/PPP2PPP/3RK2R w K - 5 11",
        bad_uci="d5e7",
        line=("c6e7", "b5d7", "d8d7", "d1d7", "c8d7", "h2h3"),
        goal=Goal(kind="material", points=3),
        max_moves=4,
        source="lichess:TQShS",
        side_note="You play Black here: a position from a Lichess puzzle.",
    ),
    # d20: g3 loses 46 for Black (best Na8, 50 -> 4).
    #   63. Kxc7 g2 64. a8=Q g1=Q 65. Qc8+ Kd5 66. Qxf5+ Kc4; owner moves are the engine's best, replies best; proof: +4 on the board after owner move 4 and the reply.
    ExplainItem(
        id="lp-e32",
        fen_before="8/P1n5/2K1k1Bp/5p1P/6p1/8/8/8 b - - 4 62",
        bad_uci="g4g3",
        line=("c6c7", "g3g2", "a7a8q", "g2g1q", "a8c8", "e6d5", "c8f5", "d5c4"),
        goal=Goal(kind="material", points=4),
        max_moves=5,
        source="lichess:htjgG",
        side_note="You play White here: a position from a Lichess puzzle.",
    ),
    # d20: Rg8+ loses 69 for Black (best Qxd3, 87 -> 18).
    #   21. Bxg8 Qxd3 22. Rxd3 Ke7; owner moves are the engine's best, replies best; proof: +5 on the board after owner move 2 and the reply.
    ExplainItem(
        id="lp-e33",
        fen_before="r2kr3/pppb4/3b4/8/7P/1B1Q1P2/PP2qP2/3R2KR b - - 0 20",
        bad_uci="e8g8",
        line=("b3g8", "e2d3", "d1d3", "d8e7"),
        goal=Goal(kind="material", points=5),
        max_moves=3,
        source="lichess:K0TwX",
        side_note="You play White here: a position from a Lichess puzzle.",
    ),
    # d20: Nxd6 loses 58 for White (best Rxd1, 87 -> 30).
    #   26... Rxf1+ 27. Kh2 Be5+ 28. g3 Bxg3+ 29. Qxg3 Rxg3 30. Kxg3; owner moves are the engine's best, replies best; proof: +7 on the board after owner move 4 and the reply.
    ExplainItem(
        id="lp-e34",
        fen_before="1k4r1/p4p1p/3q1b2/5N2/2p5/2P2Q1P/PP3PP1/3r1R1K w - - 0 26",
        bad_uci="f5d6",
        line=("d1f1", "h1h2", "f6e5", "g2g3", "e5g3", "f3g3", "g8g3", "h2g3"),
        goal=Goal(kind="material", points=7),
        max_moves=5,
        source="lichess:o5vWh",
        side_note="You play Black here: a position from a Lichess puzzle.",
    ),
)

IDEA = Idea(
    key="loose_pieces",
    number=1,
    title="Loose pieces",
    rule=Claim(
        "Before every move, find every loose piece on the board, theirs and yours. A piece is loose when it is attacked and nothing defends it, or when a cheaper piece attacks it: take theirs, and never finish your move with one of yours loose.",
        "coach",
    ),
    why=(
        Claim(
            "A loose piece is taken for less than it is worth. If nothing defends it, the taker is never taken back. If a cheaper piece attacks it, the taker is taken back but has already won more than it gave: a pawn (1) that takes a knight (3) and is taken back still wins 2 points.",
            "coach",
        ),
        Claim(
            "In your games this costs more than anything else: 356 of your 599 big mistakes (59%) left one of your pieces to be taken (272) or missed a free piece of theirs (116).",
            "measured",
        ),
        Claim("Each of those 272 hung pieces cost you at least 20 points of winning chance in one move.", "measured"),
        Claim(
            "Pieces become loose in three ways: a piece moves onto an attacked square; a piece moves away and stops defending another one; or the opponent's move attacks something that was safe. So look at the whole board, not only at the piece you are moving.",
            "coach",
        ),
        Claim(
            "The king counts too. It defends the squares next to it, and it can take a piece next to it that nothing else defends, even a piece that gives check.",
            "coach",
        ),
    ),
    applies="Every move. Look hardest right after your opponent's move (what does it attack now, and what did it stop defending?), after any capture or trade (who is defended now?), and before you move a piece that is defending something, the king included.",
    not_applies="A piece defended against a more valuable attacker is not loose: a queen that takes a pawn defended by a bishop is lost for a pawn. A loose piece of theirs is not free when taking it lets them mate you or win something bigger, so check what the capture allows first. When the attackers and defenders are worth the same, count them: two attackers against one defender also win the piece, which this rule does not cover on its own.",
    lessons=(LESSON_A, LESSON_B, LESSON_C),
    know=KNOW,
    explain=EXPLAIN,
    spot_file="loose_pieces.json",
    habit="Before every move: what is loose, theirs and mine? After the move I plan: is anything of mine loose now?",
    review=REVIEWS["loose_pieces"],
)
