"""Idea 6, react to threats: answer the threat before you finish the setup.

Fixed content for the idea-mastery mode (docs/superpowers/specs/2026-12-20-idea-mastery-design.md,
"Content format"). Every sentence that states a fact about a position is a Claim with an evidence label:
  engine    Stockfish 16, depth 18 (MultiPV 3 to 5), numbers in Check.points and in the comments
  measured  counted from the owner's saved games (quick scan, depth 12 to 14; see the brief)
  coach     a teaching sentence that is not proven; shown as advice, never as fact

Check.points are win chance times 100 for the side to move, at depth 18, written 2026-12-20.
Every lesson step, Know check and Explain item was searched again at depth 18 (and the Explain items
at depth 16, as the trainer judges them) by the scripts in
/tmp/claude-1000/s/897928992337/scratchpad/mastery/6/ (lib.py, steps.py, numbers.py, explain6.py, verify6.py).

Lesson goals of kind "material" count the settled gain (drills.settle from the lesson start position)
for the side that answers the bad move.
"""

from ..openings_cards import Check, Claim
from src.trainer.ideas.reviews import REVIEWS
from . import ExplainItem, Goal, Idea, KnowItem, Lesson, LessonPosition, Option, Step

CHECKED_ON = "2026-12-20"
ENGINE_NOTE = "Stockfish 16, depth 18"

# Game ids used below (chess.com live games of the owner).
G_B1 = "https://www.chess.com/game/live/122603619196"  # 2025-02-03, owner White
G_B2 = "https://www.chess.com/game/live/172944933748"  # 2026-08-13, owner Black
G_B3 = "https://www.chess.com/game/live/171851243416"  # 2026-07-20, owner White
G_C3 = "https://www.chess.com/game/live/171996856110"  # 2026-07-23, owner Black

# --- Lesson positions (FENs) ---
# Constructed positions come from normal opening moves played from the start position, not from
# edited games: A1 1.e4 e5 2.Bc4 Nc6 3.Qh5; A2 1.e4 e5 2.Nf3 Nc6 3.Bc4 Nf6 4.Ng5;
# A3 1.e4 c6 2.d4 d5 3.e5 Bf5 4.g4; C1 1.e4 d6 2.d4 Nf6 3.Nc3 g6 4.f3; C2 the same with 4.e5.
F_A1 = "r1bqkbnr/pppp1ppp/2n5/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR b KQkq - 3 3"
F_A2 = "r1bqkb1r/pppp1ppp/2n2n2/4p1N1/2B1P3/8/PPPP1PPP/RNBQK2R b KQkq - 5 4"
F_A3 = "rn1qkbnr/pp2pppp/2p5/3pPb2/3P2P1/8/PPP2P1P/RNBQKBNR b KQkq - 0 4"
F_B1 = "r1bqkbnr/ppp2ppp/2n5/3pp3/3P1B2/2P5/PP2PPPP/RN1QKBNR w KQkq - 0 4"
F_B2 = "rnbqkbnr/p1p1pppp/1p1p4/8/8/2P3P1/PP1PPPBP/RNBQK1NR b KQkq - 1 3"
F_B3 = "rnb1kb1r/pppp1p1p/7q/6p1/2PN2n1/2N3P1/PP2PPBP/R1BQ1RK1 w kq - 2 9"
F_C1 = "rnbqkb1r/ppp1pp1p/3p1np1/8/3PP3/2N2P2/PPP3PP/R1BQKBNR b KQkq - 0 4"
F_C2 = "rnbqkb1r/ppp1pp1p/3p1np1/4P3/3P4/2N5/PPP2PPP/R1BQKBNR b KQkq - 0 4"
F_C3 = "r2q1rk1/pQp2pb1/2npbnpp/4p3/4P3/3PB3/PPPN1PPP/RN2KB1R b KQ - 0 11"


def _e(text: str, *checks: Check) -> Claim:
    return Claim(text, "engine", checks=checks)


def _c(text: str) -> Claim:
    return Claim(text, "coach")


def _m(text: str) -> Claim:
    return Claim(text, "measured")


# ---------------------------------------------------------------------------------------------
# Rule, why, when
# ---------------------------------------------------------------------------------------------

RULE = _c(
    "After every move your opponent makes, ask: if I passed now, what would they play? "
    "If that wins material or mates, answer it first (move the piece, defend it, block the line, "
    "take the attacker, or make a bigger threat); only when nothing is threatened, go on with your setup."
)

WHY = (
    _c("A setup move pays off over the next several moves. A threat pays off on the very next move. "
       "So if you make the setup move, they carry out the threat first, and the piece or the king is gone "
       "before your setup can help."),
    _c("You get one move before theirs. If their threat wins 3 points and your setup move wins nothing you "
       "can count yet, you have swapped a sure loss now for a maybe-gain later."),
    _c("The passing question finds threats you do not see by looking at your own pieces: a pawn push that "
       "will hit a pinned piece, a queen and a knight aimed at one square next to your king, a bishop "
       "looking down a long diagonal at a rook."),
    _c("Answering a threat rarely costs development: moving the attacked piece to a good square, or "
       "developing a piece that guards it, is a developing move too."),
    # measured: brief "6. React to threats", null-move test at depth 14 over 241 games
    _m("In your games, 259 of your 599 big mistakes (43%) were made with a threat already on the board; "
       "in 198 of them the opponent's best reply then won 2 points or more."),
    # measured: 6/cand6.py over out/meas_cats.json: threat on board, owner move not a capture or a check,
    # and the engine's best reply (depth 14) was the first move of the threat line. 111 of 259.
    _m("In 111 of those 259, your move was a quiet one (no capture, no check) and the opponent's best reply "
       "was exactly the move they had threatened before you moved."),
    # measured: same data, owner White, threat line starting e5xf4 or g5xf4: 16, best reply took f4 in 11.
    # 10 of the 16 are from one day, 2023-01-19.
    _m("A pawn hitting your bishop on f4 (...e5 or ...g5 against your London setup) was on the board in 16 "
       "of those mistakes; in 11 of them the best reply after your move took the bishop."),
)

APPLIES = (
    "Every move, from move 1 to the end, and most of all in the opening, when you are playing a setup you "
    "know by heart (London: Bf4, e3, Nf3, Bd3; Pirc: ...d6, ...Nf6, ...g6, ...Bg7) and the next setup "
    "move comes by itself."
)

NOT_APPLIES = (
    "Not every attack is a threat. If taking would cost them as much as it wins (your piece is attacked by "
    "something worth as much or more, and it is defended at least as many times as it is attacked), nothing "
    "is threatened and the setup move is fine, as after 4.f3 in the Pirc. A check is not a choice: the "
    "rules make you answer it. And a bigger threat of your own (a check that wins something, a mate threat, "
    "an attack on a more valuable piece) may come first."
)

HABIT = "After each of their moves ask: if I passed, what would they play? Answer a threat before your setup."


# ---------------------------------------------------------------------------------------------
# Lessons
# ---------------------------------------------------------------------------------------------

LESSON_A = Lesson(
    way="A",
    title="Answer the threat first",
    angle="Rule first: three openings where one natural move either ignores the threat and loses, or answers it and holds.",
    intro=(
        _c("One question, asked after every move they make: if I passed now, what would they play? "
           "If that wins something or mates, it is a threat, and it comes before your plan."),
        _c("Five ways to answer a threat: move the piece, defend it, block the line, take the attacker, "
           "or make a bigger threat they must answer first."),
    ),
    positions=(
        LessonPosition(
            fen=F_A1,
            question="Black to move, after 1.e4 e5 2.Bc4 Nc6 3.Qh5. If Black passed, what would White play?",
            steps=(
                # d18: g6 54, Qe7 52, Qf6 48; Nf6 0 (mate in 1)
                Step(
                    uci="g8f6",
                    text=_e("3...Nf6 develops and even attacks the queen, but it does nothing about f7: the "
                            "queen and the bishop on c4 both hit f7, and only the king guards it. 3...g6 (54) "
                            "or 3...Qe7 (52) answer the threat; after 3...Nf6 Black is at 0.",
                            Check(fen=F_A1, good=("g6", "Qe7"), bad=("Nf6",),
                                  points=(("g6", 54), ("Qe7", 52), ("Nf6", 0)))),
                    role="bad",
                    marks=("f7", "c4", "h5"),
                ),
                # d18: Qxf7# mate in 1
                Step(
                    uci="h5f7",
                    text=_e("4.Qxf7 is checkmate. Attacking the queen was a threat too, but mate comes first.",
                            Check(fen="r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4",
                                  good=("Qxf7#",), points=(("Qxf7#", 100),))),
                    role="reply",
                    marks=("f7",),
                ),
            ),
            try_from=(0,),
            source="constructed",
            goal=Goal(kind="mate", moves=1),
        ),
        LessonPosition(
            fen=F_A2,
            question="Black to move, after 1.e4 e5 2.Nf3 Nc6 3.Bc4 Nf6 4.Ng5. What does 4.Ng5 threaten?",
            steps=(
                # d18: d5 49, Bc5 36, Nxe4 33; Be7 11
                Step(
                    uci="f8e7",
                    text=_e("4...Be7 gets ready to castle, but f7 is now attacked twice (knight and bishop) "
                            "and guarded only by the king. 4...d5 (49) blocks the bishop's line to f7; after "
                            "4...Be7 Black is at 11.",
                            Check(fen=F_A2, good=("d5",), bad=("Be7",),
                                  points=(("d5", 49), ("Bc5", 36), ("Be7", 11)))),
                    role="bad",
                    marks=("f7", "g5", "c4"),
                ),
                # d18: Nxf7 89, Bxf7+ 66
                Step(
                    uci="g5f7",
                    text=_e("5.Nxf7 takes the pawn and attacks the queen on d8 and the rook on h8 at once: a fork.",
                            Check(fen="r1bqk2r/ppppbppp/2n2n2/4p1N1/2B1P3/8/PPPP1PPP/RNBQK2R w KQkq - 6 5",
                                  good=("Nxf7",), points=(("Nxf7", 89), ("Bxf7+", 66)))),
                    role="reply",
                    marks=("d8", "h8"),
                ),
                # d18: Na5 11, d5 10, Nxe4 10
                Step(
                    uci="c6a5",
                    text=_e("5...Na5 is Black's best try: it attacks the bishop instead of saving the queen (11).",
                            Check(fen="r1bqk2r/ppppbNpp/2n2n2/4p3/2B1P3/8/PPPP1PPP/RNBQK2R b KQkq - 0 5",
                                  good=("Na5",), points=(("Na5", 11), ("d5", 10)))),
                    role="reply",
                ),
                # d18: Nxd8 89, Bd5 88
                Step(
                    uci="f7d8",
                    text=_e("6.Nxd8 takes the queen (89 for White). One setup move, and the queen is gone.",
                            Check(fen="r1bqk2r/ppppbNpp/5n2/n3p3/2B1P3/8/PPPP1PPP/RNBQK2R w KQkq - 1 6",
                                  good=("Nxd8",), points=(("Nxd8", 89), ("Bd5", 88)))),
                    role="reply",
                    marks=("d8",),
                ),
            ),
            try_from=(0,),
            source="constructed",
            goal=None,  # the line ends before material settles
        ),
        LessonPosition(
            fen=F_A3,
            question="Black to move, after 1.e4 c6 2.d4 d5 3.e5 Bf5 4.g4. What is attacked?",
            steps=(
                # d18: Be4 50, Bg6 48, Bd7 46; e6 14 (5.gxf5)
                Step(
                    uci="f5e4",
                    text=_e("The pawn on g4 attacks the bishop on f5, and a pawn is worth less than a bishop, so "
                            "this is a threat. 4...Be4 moves the bishop and keeps the balance (50). The setup "
                            "move 4...e6 drops to 14, because 5.gxf5 takes the bishop.",
                            Check(fen=F_A3, good=("Be4", "Bg6", "Bd7"), bad=("e6",),
                                  points=(("Be4", 50), ("Bg6", 48), ("Bd7", 46), ("e6", 14)))),
                    role="good",
                    marks=("g4", "f5"),
                ),
                # d18: f3 51, Nf3 50
                Step(
                    uci="f2f3",
                    text=_e("5.f3 attacks the bishop again (51 for White).",
                            Check(fen="rn1qkbnr/pp2pppp/2p5/3pP3/3Pb1P1/8/PPP2P1P/RNBQKBNR w KQkq - 1 5",
                                  good=("f3",), points=(("f3", 51), ("Nf3", 50)))),
                    role="reply",
                    marks=("f3", "e4"),
                ),
                # d18: Bg6 49; e6 27, Bxc2 22
                Step(
                    uci="e4g6",
                    text=_e("5...Bg6 answers the new threat too (49). Ignoring it with 5...e6 would drop to 27.",
                            Check(fen="rn1qkbnr/pp2pppp/2p5/3pP3/3Pb1P1/5P2/PPP4P/RNBQKBNR b KQkq - 0 5",
                                  good=("Bg6",), bad=("e6",), points=(("Bg6", 49), ("e6", 27), ("Bxc2", 22)))),
                    role="good",
                    marks=("g6",),
                ),
            ),
            try_from=(0, 2),
            source="constructed",
            goal=None,
        ),
    ),
)

LESSON_B = Lesson(
    way="B",
    title="Your games: the threat you walked past",
    angle="Three moments from your own games: a threat was on the board, you made a setup move, and it was carried out next move.",
    intro=(
        _m("In your games, 259 of your 599 big mistakes came with a threat already on the board."),
        _c("In each position below, stop before your move and ask the passing question. The answer was on "
           "the board each time."),
    ),
    positions=(
        LessonPosition(
            fen=F_B1,
            question="Your game of Feb 3, 2025. You are White; Black has just played 3...e5. If you passed, what would Black play?",
            steps=(
                # d18: Bxe5 54, dxe5 53, Bg3 48; e3 16
                Step(
                    uci="e2e3",
                    text=_e("4.e3 is the London setup move, but the pawn on e5 attacks the bishop on f4, and a "
                            "pawn is worth less than a bishop. 4.Bxe5 (54) or 4.dxe5 (53) answer it; after "
                            "4.e3 you are at 16.",
                            Check(fen=F_B1, good=("Bxe5", "dxe5"), bad=("e3",),
                                  points=(("Bxe5", 54), ("dxe5", 53), ("e3", 16)), where="game 122603619196")),
                    role="bad",
                    marks=("e5", "f4"),
                ),
                # d18: exf4 84
                Step(
                    uci="e5f4",
                    text=_e("4...exf4 takes the bishop.",
                            Check(fen="r1bqkbnr/ppp2ppp/2n5/3pp3/3P1B2/2P1P3/PP3PPP/RN1QKBNR b KQkq - 0 4",
                                  good=("exf4",), points=(("exf4", 84), ("h5", 65)), where="game 122603619196")),
                    role="reply",
                    marks=("f4",),
                ),
                # d18: exf4 16, Qe2 12
                Step(
                    uci="e3f4",
                    text=_e("5.exf4 takes a pawn back: a bishop for a pawn, 2 points down.",
                            Check(fen="r1bqkbnr/ppp2ppp/2n5/3p4/3P1p2/2P1P3/PP3PPP/RN1QKBNR w KQkq - 0 5",
                                  good=("exf4",), points=(("exf4", 16), ("Qe2", 12)), where="game 122603619196")),
                    role="reply",
                ),
                # d18: Bd6 84, a5 84, Nf6 84
                Step(
                    uci="f8d6",
                    text=_e("5...Bd6 develops and hits the pawn on f4. Black keeps the extra 2 points (84 for Black).",
                            Check(fen="r1bqkbnr/ppp2ppp/2n5/3p4/3P1P2/2P5/PP3PPP/RN1QKBNR b KQkq - 0 5",
                                  good=("Bd6",), points=(("Bd6", 84), ("Nf6", 84)), where="game 122603619196")),
                    role="reply",
                    marks=("d6", "f4"),
                ),
            ),
            try_from=(0,),
            source="own:" + G_B1,
            goal=Goal(kind="material", points=2),
        ),
        LessonPosition(
            fen=F_B2,
            question="Your game of Aug 13, 2026. You are Black. Look down the long diagonal from White's bishop on g2. What does it hit?",
            steps=(
                # d18: d5 45, c6 43, Nf6 16; g6 15
                Step(
                    uci="g7g6",
                    text=_e("3...g6 gets ready for ...Bg7, but the bishop on g2 sees all the way to your rook on "
                            "a8 and nothing guards it. 3...d5 (45) or 3...c6 (43) block the diagonal; after "
                            "3...g6 you are at 15.",
                            Check(fen=F_B2, good=("d5", "c6"), bad=("g6",),
                                  points=(("d5", 45), ("c6", 43), ("g6", 15)), where="game 172944933748")),
                    role="bad",
                    marks=("g2", "a8"),
                ),
                # d18: Bxa8 85, h4 56
                Step(
                    uci="g2a8",
                    text=_e("4.Bxa8 takes the rook: 5 points.",
                            Check(fen="rnbqkbnr/p1p1pp1p/1p1p2p1/8/8/2P3P1/PP1PPPBP/RNBQK1NR w KQkq - 0 4",
                                  good=("Bxa8",), points=(("Bxa8", 85), ("h4", 56)), where="game 172944933748")),
                    role="reply",
                    marks=("a8",),
                ),
                # d18: c6 15, d5 12
                Step(
                    uci="c7c6",
                    text=_e("4...c6 is Black's best reply (15), but the rook is gone for nothing.",
                            Check(fen="Bnbqkbnr/p1p1pp1p/1p1p2p1/8/8/2P3P1/PP1PPP1P/RNBQK1NR b KQk - 0 4",
                                  good=("c6",), points=(("c6", 15), ("d5", 12)), where="game 172944933748")),
                    role="reply",
                ),
            ),
            try_from=(0,),
            source="own:" + G_B2,
            goal=Goal(kind="material", points=5),
        ),
        LessonPosition(
            fen=F_B3,
            question="Your game of Jul 20, 2026. You are White. Black's queen on h6 and knight on g4 both look at h2. If you passed, what would Black play?",
            steps=(
                # d18: h3 86, Nf3 83, h4 82; f4 0 (mate in 1)
                Step(
                    uci="f2f4",
                    text=_e("9.f4 attacks the pawn on g5, but h2 is attacked twice (queen and knight) and only the "
                            "king guards it. 9.h3 (86), 9.Nf3 (83) or 9.h4 (82) stop the mate; after 9.f4 you "
                            "are at 0.",
                            Check(fen=F_B3, good=("h3", "Nf3", "h4"), bad=("f4",),
                                  points=(("h3", 86), ("Nf3", 83), ("h4", 82), ("f4", 0)), where="game 171851243416")),
                    role="bad",
                    marks=("h2", "h6", "g4"),
                ),
                Step(
                    uci="h6h2",
                    text=_e("9...Qxh2 is checkmate.",
                            Check(fen="rnb1kb1r/pppp1p1p/7q/6p1/2PN1Pn1/2N3P1/PP2P1BP/R1BQ1RK1 b kq - 0 9",
                                  good=("Qxh2#",), points=(("Qxh2#", 100),), where="game 171851243416")),
                    role="reply",
                    marks=("h2",),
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
    title="Threat or no threat?",
    angle="Contrast: the same setup move is right in one position and loses in the next, then a counter-attack that is too small.",
    intro=(
        _c("A setup move is not wrong in itself. It is wrong when something is threatened. The first two "
           "positions differ by one White move, and the passing question tells them apart."),
        _c("Attacking something of theirs answers a threat only if it is bigger: a check that wins something, "
           "a mate threat, or an attack on a piece worth more than the one they are after. Otherwise they take first."),
    ),
    positions=(
        LessonPosition(
            fen=F_C1,
            question="Pirc Defence, Black to move after 1.e4 d6 2.d4 Nf6 3.Nc3 g6 4.f3. If Black passed, what would White win?",
            steps=(
                # d18: c6 44, Bg7 44, a6 44. Null-move test d18: with Black passing, White's best line
                # (5.Be3 c6 6.a4 Bg7) settles with no material won, so nothing is threatened.
                Step(
                    uci="f8g7",
                    text=_e("Nothing: 4.f3 guards e4 and attacks nothing. So the setup move is right: 4...Bg7 "
                            "is level with the engine's first choice (44).",
                            Check(fen=F_C1, good=("Bg7", "c6"), points=(("c6", 44), ("Bg7", 44)))),
                    role="good",
                    marks=("g7",),
                ),
                # d18: Nge2 56, Be3 56
                Step(
                    uci="c1e3",
                    text=_e("5.Be3 is one of White's best moves (56).",
                            Check(fen="rnbqk2r/ppp1ppbp/3p1np1/8/3PP3/2N2P2/PPP3PP/R1BQKBNR w KQkq - 1 5",
                                  good=("Be3", "Nge2"), points=(("Nge2", 56), ("Be3", 56)))),
                    role="reply",
                ),
                # d18: O-O 44, a6 44, c6 44
                Step(
                    uci="e8g8",
                    text=_e("5...O-O finishes the setup (44). No threat was on the board, so the plan could go on.",
                            Check(fen="rnbqk2r/ppp1ppbp/3p1np1/8/3PP3/2N1BP2/PPP3PP/R2QKBNR b KQkq - 2 5",
                                  good=("O-O",), points=(("O-O", 44), ("c6", 44)))),
                    role="good",
                ),
            ),
            try_from=(0,),
            source="constructed",
            goal=None,
        ),
        LessonPosition(
            fen=F_C2,
            question="Same opening, but White played 4.e5 instead. Black to move. Now what would White play if Black passed?",
            steps=(
                # d18: dxe5 54, Nfd7 48, Nh5 41; Bg7 16
                Step(
                    uci="f8g7",
                    text=_e("The same setup move, 4...Bg7, now loses: the pawn on e5 attacks the knight on f6. "
                            "4...dxe5 (54) takes the attacker; after 4...Bg7 Black is at 16.",
                            Check(fen=F_C2, good=("dxe5",), bad=("Bg7",),
                                  points=(("dxe5", 54), ("Nfd7", 48), ("Bg7", 16)))),
                    role="bad",
                    marks=("e5", "f6"),
                ),
                # d18: exf6 84, Bg5 54
                Step(
                    uci="e5f6",
                    text=_e("5.exf6 takes the knight.",
                            Check(fen="rnbqk2r/ppp1ppbp/3p1np1/4P3/3P4/2N5/PPP2PPP/R1BQKBNR w KQkq - 1 5",
                                  good=("exf6",), points=(("exf6", 84), ("Bg5", 54)))),
                    role="reply",
                    marks=("f6",),
                ),
                # d18: Bxf6 16, exf6 16
                Step(
                    uci="g7f6",
                    text=_e("5...Bxf6 takes a pawn back: a knight for a pawn, 2 points down.",
                            Check(fen="rnbqk2r/ppp1ppbp/3p1Pp1/8/3P4/2N5/PPP2PPP/R1BQKBNR b KQkq - 0 5",
                                  good=("Bxf6", "exf6"), points=(("Bxf6", 16), ("exf6", 16)))),
                    role="reply",
                ),
                # d18: Bh6 84, Be2 83, Nf3 83
                Step(
                    uci="c1h6",
                    text=_e("6.Bh6 develops and covers f8, so Black cannot castle short. White keeps the extra 2 points (84).",
                            Check(fen="rnbqk2r/ppp1pp1p/3p1bp1/8/3P4/2N5/PPP2PPP/R1BQKBNR w KQkq - 0 6",
                                  good=("Bh6",), points=(("Bh6", 84), ("Be2", 83)))),
                    role="reply",
                    marks=("h6", "f8"),
                ),
            ),
            try_from=(0,),
            source="constructed",
            goal=Goal(kind="material", points=2),
        ),
        LessonPosition(
            fen=F_C3,
            question="Your game of Jul 23, 2026. You are Black. White's queen on b7 attacks your knight on c6, and nothing guards it. Is attacking the queen an answer?",
            steps=(
                # d18 (searched after each move): Qd7 73, Nd4 62, Qe8 62, Qb8 29; best line 72
                Step(
                    uci="d8b8",
                    text=_e("11...Qb8 attacks the queen, but an attacked queen simply moves, and here it moves by "
                            "taking: their threat beats your counter-threat. 11...Qd7 (72) guards the knight, and the "
                            "rook on f8 takes over guarding a8; after 11...Qb8 you are at 29.",
                            Check(fen=F_C3, good=("Qd7",), bad=("Qb8",),
                                  points=(("Qd7", 72), ("Nd4", 62), ("Qe8", 62), ("Qb8", 29)), where="game 171996856110")),
                    role="bad",
                    marks=("b7", "c6"),
                ),
                # d18: Qxc6 70, Qxb8 51
                Step(
                    uci="b7c6",
                    text=_e("12.Qxc6 takes the knight, and your attack on the queen is gone with it (70 for White).",
                            Check(fen="rq3rk1/pQp2pb1/2npbnpp/4p3/4P3/3PB3/PPPN1PPP/RN2KB1R w KQ - 1 12",
                                  good=("Qxc6",), points=(("Qxc6", 70), ("Qxb8", 51)), where="game 171996856110")),
                    role="reply",
                    marks=("c6",),
                ),
            ),
            try_from=(0,),
            source="own:" + G_C3,
            goal=None,
        ),
    ),
)


# ---------------------------------------------------------------------------------------------
# Know: 7 rule, 6 why, 8 applies
# ---------------------------------------------------------------------------------------------

# Positions for the "applies" items (owner games, not used in lessons or Explain).
K_A1 = "r1bqkbnr/ppp2ppp/2n5/3pp3/3P1B2/3BP3/PPP2PPP/RN1QK1NR w KQkq - 0 5"  # 2023-01-19, game 67932161197, played Nf3
K_A2 = "r2qkb1r/1pp2pp1/p1n1pn2/3p1b1p/3P1B2/2PBP3/PP1N1PPP/R2QK1NR w KQkq - 0 8"  # 2023-01-29, game 68719484393, played g3
K_A3 = "r1bq1rk1/p1p1ppbp/2pp2p1/4P3/4nP2/2P2N2/PP1PQ1PP/RNB1K2R b KQ - 2 9"  # 2023-01-27, game 68543653877, played Bg4
K_A4 = "r1bqk2r/2ppb1pp/p1p5/4P1B1/4n3/2P2N2/PP3PPP/RN1QK2R w KQkq - 3 11"  # 2023-11-22, game 94091038666, played Nbd2
K_A5 = "r1bqk1nr/ppp3pp/2n5/8/8/2b2NB1/P2N1PPP/R2QKB1R w KQkq - 0 11"  # 2023-01-29, game 68721728945, played Qb3
K_A6 = "rn1q1rk1/ppp1pp1p/3pN1p1/8/1P2P1b1/N2P4/P2P1PPP/Q4RK1 b - - 0 12"  # 2023-11-22, game 94412586503, played c6
K_A7 = "r1bqkbnr/ppp1pppp/2np4/8/Q1PP4/8/PP2PPPP/RNB1KBNR b KQkq - 0 3"  # 2025-01-29, game 122489746712, played Nf6
K_A8 = "rn2kbnr/ppp1pppp/3q4/3p1b2/3P1B2/2P5/PP2PPPP/RN1QKBNR w KQkq - 1 4"  # 2023-01-19, game 67894574707, played Nf3


def _o(text: str, why: str, right: bool = False) -> Option:
    return Option(text=text, right=right, why=why)


KNOW = (
    # ----- rule -----
    KnowItem(
        id="rt-k01", type="rule", fen=None, checks=(), way="A",
        question="Which of these is the rule for threats?",
        options=(
            _o("After every opponent move, ask what they would play if you passed; if that wins material or mates, answer it before any setup move.",
               "This is the rule: the passing question finds the threat, and the threat is answered before the plan.", right=True),
            _o("Finish your development first; a threat can wait one move.",
               "It cannot wait: a threat is carried out on the very next move. In your games 198 of 259 such mistakes were punished by a reply that won 2 points or more."),
            _o("React only when your queen or your king is attacked.",
               "Too narrow: most threats are against knights, bishops and rooks, such as a pawn on your bishop or a bishop on your rook."),
            _o("When a piece is attacked, move it at once.",
               "Moving it is one answer of five. Defending, blocking, taking the attacker or a bigger threat can be better, and sometimes the piece cannot move (it is pinned)."),
        ),
    ),
    KnowItem(
        id="rt-k02", type="rule", fen=None, checks=(), way="C",
        question="When may you go on with your setup or plan?",
        options=(
            _o("When, if you passed, they would win nothing and could not mate.",
               "Right: no threat, so the setup move is free to play.", right=True),
            _o("When all your knights and bishops are developed.",
               "Development has nothing to do with it: a threat can come at move 3 or at move 30."),
            _o("When the attacked piece is defended once.",
               "A defended piece can still be lost: when the attacker is cheaper (a pawn on a bishop), or when it is attacked more times than it is defended."),
            _o("When you can attack one of their pieces in reply.",
               "A counter-attack works only if it is bigger. Otherwise they take first and then deal with your attack."),
        ),
    ),
    KnowItem(
        id="rt-k03", type="rule", fen=None, checks=(), way="A",
        question="Which question finds a threat?",
        options=(
            _o("If I passed now, what would they play?",
               "Right: their best move with you passing is exactly what they threaten.", right=True),
            _o("What is my next setup move?",
               "That is your plan. It comes last, after their threats."),
            _o("Is my queen attacked?",
               "Too narrow: it misses attacks on your other pieces and mate threats."),
            _o("What did their last move attack?",
               "Close, but not enough: a move can threaten something without attacking it yet, like a pawn push that will hit a pinned piece, or a queen lining up with a knight on h2."),
        ),
    ),
    KnowItem(
        id="rt-k04", type="rule", fen=None, checks=(), way="B",
        question="Which of these counts as a threat?",
        options=(
            _o("Anything they could do next move that wins material or mates: taking a loose piece, a cheaper piece taking a dearer one, a fork, or a mate.",
               "Right: a threat is measured by what it wins next move.", right=True),
            _o("Only an attack on a piece that nothing defends.",
               "A pawn attacking your bishop is a threat even if the bishop is defended: a bishop for a pawn still loses 2 points."),
            _o("Only a check.",
               "A check must be answered by the rules anyway. Most threats are quiet: an attack you are free to ignore, and then lose material for."),
            _o("Only an attack on your queen.",
               "Too narrow: losing a bishop or a rook loses games too."),
        ),
    ),
    KnowItem(
        id="rt-k05", type="rule", fen=None, checks=(), way="C",
        question="When is a threat of your own a good answer to their threat?",
        options=(
            _o("When it is bigger: a check that wins something, a mate threat, or an attack on something worth more than what they are after.",
               "Right: then they must answer yours first, and you gain the move you need.", right=True),
            _o("Always: the best defence is attack.",
               "If your threat is smaller, they carry out theirs first. In the Scholar's Mate line, 3...Nf6 attacks the queen and is mated by 4.Qxf7."),
            _o("Whenever it attacks one of their pieces.",
               "Attacking a piece worth less than what they win, or a piece that can simply move away while taking, does not stop them."),
            _o("Never: always defend.",
               "A bigger threat can be stronger than defending; it is one of the five answers in the rule."),
        ),
    ),
    KnowItem(
        id="rt-k06", type="rule", fen=None, checks=(), way="A",
        question="Which list gives the five ways to answer a threat?",
        options=(
            _o("Move the piece, defend it, block the line, take the attacker, or make a bigger threat.",
               "Right: these are the five answers. Choose the one that keeps the most.", right=True),
            _o("Move the piece, castle, develop, trade queens, or push a pawn.",
               "Castling and developing are setup moves. They answer a threat only if they happen to defend, block or move the attacked piece."),
            _o("Move the piece, defend it, or give it up and attack somewhere else.",
               "Giving up material on purpose is not an answer to the threat: it is losing the material."),
            _o("Move the piece, defend it, or make any threat of your own.",
               "Your threat must be bigger than theirs, otherwise they take first."),
        ),
    ),
    KnowItem(
        id="rt-k07", type="rule", fen=None, checks=(), way="B",
        question="When does the rule apply?",
        options=(
            _o("Every move, but most of all in the opening, when you play a setup you know by heart and the next setup move comes by itself.",
               "Right: the danger is the move you play without looking.", right=True),
            _o("Only in the middlegame, when the pieces are in contact.",
               "Threats start at move 3: 3.Qh5 in the Scholar's Mate line, or ...e5 hitting your bishop on f4 in the London."),
            _o("Only after the opponent captures something.",
               "A threat usually comes from a quiet move: a pawn push, a knight jump, a queen move. Nothing is captured yet, which is why it is easy to miss."),
            _o("Only when you are already losing.",
               "Threats come in every kind of position: the 259 mistakes counted in your games were all made when you were not already lost."),
        ),
    ),
    # ----- why -----
    KnowItem(
        id="rt-k08", type="why", fen=None, checks=(), way="A",
        question="Why does a setup move usually lose when a threat is on the board?",
        options=(
            _o("The threat pays off next move; the setup move pays off several moves later. They collect first.",
               "Right: it is a race of one move, and the threat is faster.", right=True),
            _o("Because setup moves are bad moves.",
               "They are not: with no threat on the board, 4...Bg7 after 4.f3 in the Pirc is one of Black's best moves (engine, 44)."),
            _o("Because the threat might be a trap.",
               "Trap or not, the material is gone next move if you do nothing about it."),
            _o("Because development does not matter for club players.",
               "Development matters; it simply cannot be bought with a piece."),
        ),
    ),
    KnowItem(
        id="rt-k09", type="why", fen=None, checks=(), way="B",
        question="Why can a defended piece still be lost?",
        options=(
            _o("If the attacker is worth less than the piece, or there are more attackers than defenders, they win material even after you take back.",
               "Right: count what is traded, not only whether it is defended.", right=True),
            _o("It cannot: a defended piece is always safe.",
               "In your London games the pawn on e3 defended the bishop on f4, yet ...exf4 exf4 still cost a bishop for a pawn."),
            _o("Only when it is pinned.",
               "A pin is one way, but the common way is simpler: a pawn takes a bishop, you take back, and you are 2 points down."),
            _o("Only when the defender is a pawn.",
               "The kind of defender does not matter. What matters is what the attacker is worth and how many attackers there are."),
        ),
    ),
    KnowItem(
        id="rt-k10", type="why", fen=None, checks=(), way="C",
        question="Why is taking the attacker often the best answer?",
        options=(
            _o("It removes the threat and keeps or wins material in the same move, so you lose no time.",
               "Right: one move both answers the threat and gains, as 4...dxe5 does in the Pirc after 4.e5.", right=True),
            _o("Because captures are always the best moves.",
               "They are not: a capture can lose material when the piece you take is guarded by something cheaper."),
            _o("Because it develops a piece.",
               "It may or may not. The point is that the threat is gone and nothing was given up."),
            _o("Because trades are always good when you are threatened.",
               "A trade helps only if it removes the threat without losing material; a bad trade is just another way to lose it."),
        ),
    ),
    KnowItem(
        id="rt-k11", type="why", fen=None, checks=(), way="C",
        question="Their queen attacks your loose knight. Why does attacking their queen usually not save the knight?",
        options=(
            _o("Their queen simply moves, and it can move by taking your knight; your attack on it is then gone.",
               "Right: a threat to a piece that can escape by capturing is no answer.", right=True),
            _o("Because a queen cannot be attacked by a queen.",
               "It can; the attack just does not help, because the queen escapes by taking."),
            _o("Because only checks count as threats.",
               "Attacks on the queen are threats too. This one fails because the queen escapes with a capture."),
            _o("Because the knight is worth more than the queen.",
               "It is the other way round (knight 3, queen 9). The queen escapes, and the knight is lost anyway."),
        ),
    ),
    KnowItem(
        id="rt-k12", type="why", fen=None, checks=(), way="A",
        question="Why ask 'if I passed, what would they play?' rather than only 'what did their last move attack?'",
        options=(
            _o("It also finds threats that attack nothing yet: a pawn push about to win a pinned piece, two pieces aimed at one square near your king, a long diagonal opened to your rook.",
               "Right: the passing question sees the next move, not only the last one.", right=True),
            _o("It is faster.",
               "It is not faster; it is more complete."),
            _o("It tells you their whole plan.",
               "It shows only their best next move. That is enough to find a threat, not to read a plan."),
            _o("It tells you your best move.",
               "It tells you what to stop. You still choose how, from the five answers."),
        ),
    ),
    KnowItem(
        id="rt-k13", type="why", fen=None, checks=(), way="C",
        question="Why can a check be a bigger threat than theirs?",
        options=(
            _o("The rules force them to answer a check, so they cannot carry out their threat that move; it helps only if your check also wins something or solves your problem.",
               "Right: a check buys exactly one move, and you must use it.", right=True),
            _o("Because a check always wins material.",
               "Most checks win nothing. A check is bigger only because it must be answered."),
            _o("Because the king is worth the most points.",
               "The king has no points. It is the rules, not the points, that force the answer."),
            _o("Because after a check you get two moves in a row.",
               "You do not: they answer the check, and then their threat is still there unless your check changed something."),
        ),
    ),
    # ----- applies (owner games) -----
    KnowItem(
        id="rt-k14", type="applies", fen=K_A1, way="B",
        question="You are White. Black has just played 4...e5. What does the rule say?",
        # d18 move searches: dxe5 61, Bxe5 56, Bg3 41, Nf3 18, c3 17, Bb5 14
        checks=(Check(fen=K_A1, good=("dxe5",), bad=("Nf3", "c3", "Bb5"),
                      points=(("dxe5", 61), ("Bxe5", 56), ("Nf3", 18), ("c3", 17), ("Bb5", 14)), where="game 67932161197"),),
        options=(
            _o("The pawn on e5 attacks the bishop on f4: answer it now with 5.dxe5.",
               "Right: 5.dxe5 takes the attacker (61).", right=True),
            _o("The bishop is defended by the pawn on e3, so finish the setup with 5.Nf3.",
               "After 5.Nf3 exf4 6.exf4 you have given a bishop for a pawn: 18 against 61 (engine)."),
            _o("Make the centre solid with 5.c3 first, then deal with e5.",
               "5...exf4 comes first: 17 (engine)."),
            _o("Counter-attack with 5.Bb5, pinning the knight.",
               "Not bigger: 5...exf4 takes the bishop anyway, 14 (engine)."),
        ),
    ),
    KnowItem(
        id="rt-k15", type="applies", fen=K_A2, way="B",
        question="You are White. Black's bishop has just come to f5. What does the rule say?",
        # d18: Bxf5 52, Qc2 52, Bb1 51; g3 11, Ngf3 11, Qb3 18
        checks=(Check(fen=K_A2, good=("Bxf5", "Qc2", "Bb1"), bad=("g3", "Ngf3", "Qb3"),
                      points=(("Bxf5", 52), ("Qc2", 52), ("Bb1", 51), ("Qb3", 18), ("g3", 11), ("Ngf3", 11)), where="game 68719484393"),),
        options=(
            _o("Your bishop on d3 is attacked and nothing guards it (the knight on d2 blocks the queen): take, guard or move it with 8.Bxf5, 8.Qc2 or 8.Bb1.",
               "Right: all three keep the balance (52, 52, 51).", right=True),
            _o("Play 8.g3 to prepare Bg2.",
               "8...Bxd3 takes the bishop: 11 (engine)."),
            _o("Develop with 8.Ngf3, then castle.",
               "8...Bxd3 takes the bishop: 11 (engine)."),
            _o("Counter-attack b7 with 8.Qb3.",
               "Smaller than their threat: 8...Bxd3 9.Qxb7 and you are still behind, 18 (engine)."),
        ),
    ),
    KnowItem(
        id="rt-k16", type="applies", fen=K_A3, way="B",
        question="You are Black. White's queen on e2 attacks your knight on e4. What does the rule say?",
        # d18: Nc5 53, f5 48; dxe5 35, Bg4 25, Re8 22
        checks=(Check(fen=K_A3, good=("Nc5",), bad=("Bg4", "dxe5", "Re8"),
                      points=(("Nc5", 53), ("dxe5", 35), ("Bg4", 25), ("Re8", 22)), where="game 68543653877"),),
        options=(
            _o("Move the knight to safety: 9...Nc5.",
               "Right: 53, the engine's first choice.", right=True),
            _o("9...Bg4, pinning the knight on f3 to the queen.",
               "Not bigger: 10.Qxe4 takes your knight, and the knight on f3 is guarded anyway. 25 (engine)."),
            _o("9...dxe5, opening the centre first.",
               "10.Qxe4 takes the knight: 35 (engine)."),
            _o("9...Re8, guarding along the e-file.",
               "The rook does not reach e4: the pawn on e7 is in the way. 10.Qxe4, 22 (engine)."),
        ),
    ),
    KnowItem(
        id="rt-k17", type="applies", fen=K_A4, way="A",
        question="You are White. Black's knight has just come to e4. What does the rule say?",
        # d18: Bxe7 62, Be3 60; O-O 26, Nbd2 22, Qd4 19
        checks=(Check(fen=K_A4, good=("Bxe7", "Be3"), bad=("Nbd2", "O-O", "Qd4"),
                      points=(("Bxe7", 62), ("Be3", 60), ("O-O", 26), ("Nbd2", 22), ("Qd4", 19)), where="game 94091038666"),),
        options=(
            _o("Your bishop on g5 is attacked twice (knight e4, bishop e7) and guarded once (knight f3): trade it with 11.Bxe7 or move it with 11.Be3.",
               "Right: 62 and 60.", right=True),
            _o("Develop with 11.Nbd2, which also attacks the knight.",
               "11...Nxg5 12.Nxg5 Bxg5 wins a bishop: 22 (engine)."),
            _o("Castle first with 11.O-O: the bishop is defended.",
               "Guarded once, attacked twice: 11...Nxg5 12.Nxg5 Bxg5 still wins it. 26 (engine)."),
            _o("Attack the knight with 11.Qd4.",
               "It does not save g5: 11...Nxg5. 19 (engine)."),
        ),
    ),
    KnowItem(
        id="rt-k18", type="applies", fen=K_A5, way="A",
        question="You are White. What is Black's bishop on c3 doing?",
        # d18: Rc1 51, Rb1 44; Qb3 26, Qc2 22, Bd3 11
        checks=(Check(fen=K_A5, good=("Rc1",), bad=("Qb3", "Qc2", "Bd3"),
                      points=(("Rc1", 51), ("Qb3", 26), ("Qc2", 22), ("Bd3", 11)), where="game 68721728945"),),
        options=(
            _o("It attacks the rook on a1, and it pins the knight on d2 to your king, so the knight cannot help: move the rook with 11.Rc1.",
               "Right: 51.", right=True),
            _o("Bring the queen out with 11.Qb3.",
               "11...Bxa1 takes the rook: 26 (engine)."),
            _o("Attack the bishop with 11.Qc2.",
               "It attacks the bishop but does not save the rook: 11...Bxa1, 22 (engine)."),
            _o("Develop with 11.Bd3 and get ready to castle.",
               "It walks into another capture: 11...Qxd3, 11 (engine)."),
        ),
    ),
    KnowItem(
        id="rt-k19", type="applies", fen=K_A6, way="B",
        question="You are Black. What does White threaten?",
        # d18: Bxe6 93, fxe6 91; f6 27 (13.Nxd8); c6, Bf3: 13.Qg7#
        checks=(Check(fen=K_A6, good=("Bxe6", "fxe6"), bad=("f6", "c6", "Bf3"),
                      points=(("Bxe6", 93), ("fxe6", 91), ("f6", 27), ("c6", 0), ("Bf3", 0)), where="game 94412586503"),),
        options=(
            _o("13.Qg7 mate: the queen on a1 sees g7 and the knight on e6 guards it. Take the knight now with 12...Bxe6 or 12...fxe6.",
               "Right: 93 and 91. Taking the knight also saves your queen and rook, which it attacks.", right=True),
            _o("Block the long diagonal with 12...f6.",
               "It stops the mate but leaves the knight: 13.Nxd8 takes your queen, 27 (engine)."),
            _o("Nothing urgent: play 12...c6 to give the queen room.",
               "13.Qg7 is checkmate (engine)."),
            _o("Counter-attack with 12...Bf3.",
               "Smaller than mate: 13.Qg7 is checkmate (engine)."),
        ),
    ),
    KnowItem(
        id="rt-k20", type="applies", fen=K_A7, way="A",
        question="You are Black. White's queen on a4 pins your knight on c6 to your king. What does the rule say?",
        # d18: Bd7 45, Qd7 43, d5 42; e5 23, Nf6 22, Kd7 15
        checks=(Check(fen=K_A7, good=("Bd7",), bad=("Nf6", "e5", "Kd7"),
                      points=(("Bd7", 45), ("Qd7", 43), ("d5", 42), ("e5", 23), ("Nf6", 22), ("Kd7", 15)), where="game 122489746712"),),
        options=(
            _o("The threat is 4.d5, attacking the pinned knight. Stop it now, for example by breaking the pin with 3...Bd7.",
               "Right: 45.", right=True),
            _o("Nothing is attacked yet, so develop with 3...Nf6.",
               "4.d5 wins the knight: 22 against 45 for 3...Bd7 (engine)."),
            _o("Fight for the centre with 3...e5.",
               "4.d5 still hits the pinned knight: 23 (engine)."),
            _o("Unpin by moving the king: 3...Kd7.",
               "It breaks the pin but costs too much: 15 (engine)."),
        ),
    ),
    KnowItem(
        id="rt-k21", type="applies", fen=K_A8, way="C",
        question="You are White. Black's queen on d6 attacks your bishop on f4. Which move is best?",
        # d18: Bxd6 92; e3 55, Bg3 50, Nf3 21
        checks=(Check(fen=K_A8, good=("Bxd6",), bad=("e3", "Bg3", "Nf3"),
                      points=(("Bxd6", 92), ("e3", 55), ("Bg3", 50), ("Nf3", 21)), where="game 67894574707"),),
        options=(
            _o("Take the attacker: 4.Bxd6 wins the queen for a bishop.",
               "Right: 92.", right=True),
            _o("Defend the bishop with 4.e3.",
               "Defending is one way to meet a threat, but the best move here is to take the attacker: 55 against 92 (engine)."),
            _o("Move the bishop away with 4.Bg3.",
               "Safe, but it leaves their queen alone: 50 against 92 (engine)."),
            _o("Develop with 4.Nf3: the queen will not take.",
               "It does: 4...Qxf4, 21 (engine)."),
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
    # d20: Nf6 loses 61 for Black (best Bxf1, 86 -> 24).
    #   16. Nxh3 Nd7; owner moves are the engine's best, replies best; proof: +3 on the board after owner move 1 and the reply.
    ExplainItem(
        id="rt-e01",
        fen_before="r2q1rk1/pppn1pbp/3p2p1/3P2N1/2Pp4/5BPb/PP3P2/R1BQ1RK1 b - - 3 15",
        bad_uci="d7f6",
        line=("g5h3", "f6d7"),
        goal=Goal(kind="material", points=3),
        max_moves=2,
        source="own:https://www.chess.com/game/live/171848471716",
        side_note="You play White here: your opponent's side in your game of Jul 20, 2026.",
    ),
    # d20: f6 loses 85 for White (best Ncxd6+, 85 -> 0).
    #   23... Qxg2#; owner moves are the engine's best, replies best; proof: checkmate on owner move 1.
    ExplainItem(
        id="rt-e02",
        fen_before="r1b1kbr1/pp2p1qp/n2p3n/3P1P2/2N1N2B/1P5P/P5B1/R2Q1RK1 w q - 1 23",
        bad_uci="f5f6",
        line=("g7g2",),
        goal=Goal(kind="mate", moves=1),
        max_moves=2,
        source="own:https://www.chess.com/game/live/171801242148",
        side_note="You play Black here: your opponent's side in your game of Jul 19, 2026.",
    ),
    # d20: e4 loses 50 for Black (best Nc6, 89 -> 39).
    #   14. Rd8+ Bf8 15. Rxc8 Re6; owner moves are the engine's best, replies best; proof: +3 on the board after owner move 2 and the reply.
    ExplainItem(
        id="rt-e03",
        fen_before="rnb3k1/pp2rpbp/3R2p1/4p3/8/5P2/PPP3PP/2K2BNR b - - 0 13",
        bad_uci="e5e4",
        line=("d6d8", "g7f8", "d8c8", "e7e6"),
        goal=Goal(kind="material", points=3),
        max_moves=3,
        source="own:https://www.chess.com/game/live/168672462012",
        side_note="You play White here: your opponent's side in your game of May 13, 2026.",
    ),
    # d20: e4 loses 37 for White (best exf4+, 54 -> 17).
    #   13... Qxd3 14. e5; owner moves are the engine's best, replies best; proof: +3 on the board after owner move 1 and the reply.
    ExplainItem(
        id="rt-e05",
        fen_before="rnb1kbnr/pp3p1p/3p4/3q4/5p2/2PBPN1P/PP1N1PP1/R3QRK1 w kq - 2 13",
        bad_uci="e3e4",
        line=("d5d3", "e4e5"),
        goal=Goal(kind="material", points=3),
        max_moves=2,
        source="own:https://www.chess.com/game/live/122600895212",
        side_note="You play Black here: your opponent's side in your game of Feb 3, 2025.",
    ),
    # d20: g3 loses 40 for White (best Ne5, 87 -> 47).
    #   12... Qxg4 13. Nf3; owner moves are the engine's best, replies best; proof: +3 on the board after owner move 1 and the reply.
    ExplainItem(
        id="rt-e06",
        fen_before="r1b1k2r/ppp2ppp/8/2bp4/6Nq/2PBP3/PP1N1PPP/R2QK2R w KQkq - 3 12",
        bad_uci="g2g3",
        line=("h4g4", "d2f3"),
        goal=Goal(kind="material", points=3),
        max_moves=2,
        source="own:https://www.chess.com/game/live/122579599228",
        side_note="You play Black here: your opponent's side in your game of Feb 2, 2025.",
    ),
    # d20: c3 loses 64 for White (best Qe2, 64 -> 0).
    #   5... Qxf2#; owner moves are the engine's best, replies best; proof: checkmate on owner move 1.
    ExplainItem(
        id="rt-e07",
        fen_before="rnb1kb1r/pppp1ppp/8/4B3/3Pn2q/4P3/PPP2PPP/RN1QKBNR w KQkq - 1 5",
        bad_uci="c2c3",
        line=("h4f2",),
        goal=Goal(kind="mate", moves=1),
        max_moves=2,
        source="own:https://www.chess.com/game/live/122580618724",
        side_note="You play Black here: your opponent's side in your game of Feb 2, 2025.",
    ),
    # d20: e5 loses 40 for Black (best Nxf4, 66 -> 25).
    #   9. Nxd5 exd4; owner moves are the engine's best, replies best; proof: +2 on the board after owner move 1 and the reply.
    ExplainItem(
        id="rt-e09",
        fen_before="rn1q1rk1/ppp1ppbp/3p2p1/3n2P1/3P1N2/5P2/PPP1P2P/RNBQK2R b KQ - 2 8",
        bad_uci="e7e5",
        line=("f4d5", "e5d4"),
        goal=Goal(kind="material", points=2),
        max_moves=2,
        source="own:https://www.chess.com/game/live/122517514328",
        side_note="You play White here: your opponent's side in your game of Jan 30, 2025.",
    ),
    # d20: Ne6 loses 91 for White (best Qa4+, 92 -> 0).
    #   16... Rxh2+ 17. Kxh2 Qg2#; owner moves are the engine's best, replies best; proof: checkmate on owner move 2.
    ExplainItem(
        id="rt-e10",
        fen_before="rnb1k3/ppp4p/8/2NPN1q1/5n2/8/PP2PPrP/R1BQ1R1K w q - 2 16",
        bad_uci="c5e6",
        line=("g2h2", "h1h2", "g5g2"),
        goal=Goal(kind="mate", moves=2),
        max_moves=3,
        source="own:https://www.chess.com/game/live/122380473268",
        side_note="You play Black here: your opponent's side in your game of Jan 24, 2025.",
    ),
    # d20: Rfe8 loses 83 for Black (best Qxb7, 97 -> 15).
    #   19. Qxh1 e4; owner moves are the engine's best, replies best; proof: +9 on the board after owner move 1 and the reply.
    ExplainItem(
        id="rt-e11",
        fen_before="r4rk1/pQ5p/5bp1/4p3/8/3P4/PPP1KP1P/RN5q b - - 1 18",
        bad_uci="f8e8",
        line=("b7h1", "e5e4"),
        goal=Goal(kind="material", points=9),
        max_moves=2,
        source="own:https://www.chess.com/game/live/122380586836",
        side_note="You play White here: your opponent's side in your game of Jan 24, 2025.",
    ),
    # d20: Bd4 loses 46 for White (best Rxc1, 47 -> 0).
    #   36... Qh1#; owner moves are the engine's best, replies best; proof: checkmate on owner move 1.
    ExplainItem(
        id="rt-e12",
        fen_before="6k1/5pp1/1B6/7p/8/R5PP/5PK1/R1rq4 w - - 0 36",
        bad_uci="b6d4",
        line=("d1h1",),
        goal=Goal(kind="mate", moves=1),
        max_moves=2,
        source="own:https://www.chess.com/game/live/122352284444",
        side_note="You play Black here: your opponent's side in your game of Jan 23, 2025.",
    ),
    # d20: Bd4 loses 45 for Black (best Re7, 89 -> 44).
    #   27. Bxe8 Rxe8; owner moves are the engine's best, replies best; proof: +2 on the board after owner move 1 and the reply.
    ExplainItem(
        id="rt-e13",
        fen_before="3rr1k1/p1p2pbp/2B3p1/8/4N3/6P1/5P1P/4R1K1 b - - 2 26",
        bad_uci="g7d4",
        line=("c6e8", "d8e8"),
        goal=Goal(kind="material", points=2),
        max_moves=2,
        source="own:https://www.chess.com/game/live/122415263642",
        side_note="You play White here: your opponent's side in your game of Jan 26, 2025.",
    ),
    # d20: Rhd8 loses 53 for Black (best Ba6+, 84 -> 31).
    #   28. Qxb7+ Kg8; owner moves are the engine's best, replies best; proof: +3 on the board after owner move 1 and the reply.
    ExplainItem(
        id="rt-e14",
        fen_before="r6r/pb3kpp/2p1np2/p7/P3p1P1/B3P2P/2PPK3/1Q6 b - - 2 27",
        bad_uci="h8d8",
        line=("b1b7", "f7g8"),
        goal=Goal(kind="material", points=3),
        max_moves=2,
        source="own:https://www.chess.com/game/live/95741281352",
        side_note="You play White here: your opponent's side in your game of Dec 12, 2023.",
    ),
    # d20: O-O loses 30 for White (best Bxe7, 47 -> 17).
    #   8... Bxg5 9. Nxg5 Qxg5 10. e4; owner moves are the engine's best, replies best; proof: +3 on the board after owner move 2 and the reply.
    ExplainItem(
        id="rt-e15",
        fen_before="rnbqk2r/pp2bppp/2p1p3/3n2B1/2pP4/2N2NP1/PP2PPBP/R2QK2R w KQkq - 4 8",
        bad_uci="e1g1",
        line=("e7g5", "f3g5", "d8g5", "e2e4"),
        goal=Goal(kind="material", points=3),
        max_moves=3,
        source="own:https://www.chess.com/game/live/94155161546",
        side_note="You play Black here: your opponent's side in your game of Nov 29, 2023.",
    ),
    # d20: Rd8 loses 48 for Black (best Qd7, 64 -> 15).
    #   15. Nxe8 Rdxe8; owner moves are the engine's best, replies best; proof: +6 on the board after owner move 1 and the reply.
    ExplainItem(
        id="rt-e16",
        fen_before="r3qrk1/ppN3bp/2np2p1/4pp2/P6P/BPNP2P1/2PP1P2/R2QK3 b Q - 0 14",
        bad_uci="a8d8",
        line=("c7e8", "d8e8"),
        goal=Goal(kind="material", points=6),
        max_moves=2,
        source="own:https://www.chess.com/game/live/68541070767",
        side_note="You play White here: your opponent's side in your game of Jan 26, 2023.",
    ),
    # d20: Qxg4 loses 82 for Black (best Qe8+, 92 -> 10).
    #   66. Ne3+ Kc5 67. Nxg4 Kd6; owner moves are the engine's best, replies best; proof: +9 on the board after owner move 2 and the reply.
    ExplainItem(
        id="rt-e17",
        fen_before="8/1p6/8/5N1q/2k1KPP1/8/8/8 b - - 0 65",
        bad_uci="h5g4",
        line=("f5e3", "c4c5", "e3g4", "c5d6"),
        goal=Goal(kind="material", points=9),
        max_moves=3,
        source="lichess:mJjMP",
        side_note="You play White here: a position from a Lichess puzzle. Your opponent's last move did not deal with your threat.",
    ),
    # d20: d4 loses 39 for White (best Qe1, 50 -> 11).
    #   21... Ng4+ 22. Kh1 Nxe3 23. Rxe3; owner moves are the engine's best, replies best; proof: +6 on the board after owner move 2 and the reply.
    ExplainItem(
        id="rt-e18",
        fen_before="4rrk1/1p4pp/p1pp1n2/4Pp2/5P1q/3PQR1P/PPP3BK/5R2 w - - 1 21",
        bad_uci="d3d4",
        line=("f6g4", "h2h1", "g4e3", "f3e3"),
        goal=Goal(kind="material", points=6),
        max_moves=3,
        source="lichess:SUXwK",
        side_note="You play Black here: a position from a Lichess puzzle. Your opponent's last move did not deal with your threat.",
    ),
    # d20: Bd5 loses 36 for Black (best Be6, 50 -> 14).
    #   26. Ne7+ Kg7 27. Nxd5 Rfd8; owner moves are the engine's best, replies best; proof: +3 on the board after owner move 2 and the reply.
    ExplainItem(
        id="rt-e19",
        fen_before="r4rk1/5p1p/1pN3p1/8/8/1b5P/PR3PP1/R5K1 b - - 1 25",
        bad_uci="b3d5",
        line=("c6e7", "g8g7", "e7d5", "f8d8"),
        goal=Goal(kind="material", points=3),
        max_moves=3,
        source="lichess:wtyJr",
        side_note="You play White here: a position from a Lichess puzzle. Your opponent's last move did not deal with your threat.",
    ),
    # d20: Rc2 loses 85 for Black (best Qxa3, 96 -> 11).
    #   32. Qxf3 Rc1+; owner moves are the engine's best, replies best; proof: +9 on the board after owner move 1 and the reply.
    ExplainItem(
        id="rt-e20",
        fen_before="2r1k3/3b1p1p/4p3/p2pP3/3P4/Q4q2/P5RP/7K b - - 4 31",
        bad_uci="c8c2",
        line=("a3f3", "c2c1"),
        goal=Goal(kind="material", points=9),
        max_moves=2,
        source="lichess:mw2xi",
        side_note="You play White here: a position from a Lichess puzzle. Your opponent's last move did not deal with your threat.",
    ),
    # d20: Qh3 loses 37 for White (best Qg6, 48 -> 12).
    #   38... Nf2+ 39. Kg1 Nxh3+ 40. gxh3; owner moves are the engine's best, replies best; proof: +6 on the board after owner move 2 and the reply.
    ExplainItem(
        id="rt-e22",
        fen_before="3k4/1p3q2/1pp2p1Q/5Pp1/P5n1/1PN5/2P3PP/7K w - - 1 38",
        bad_uci="h6h3",
        line=("g4f2", "h1g1", "f2h3", "g2h3"),
        goal=Goal(kind="material", points=6),
        max_moves=3,
        source="lichess:EeWjC",
        side_note="You play Black here: a position from a Lichess puzzle. Your opponent's last move did not deal with your threat.",
    ),
    # d20: h5 loses 67 for Black (best Bxe5, 81 -> 14).
    #   50. Nf7+ Kf5 51. Nxd6+ Ke6; owner moves are the engine's best, replies best; proof: +3 on the board after owner move 2 and the reply.
    ExplainItem(
        id="rt-e23",
        fen_before="8/p7/1p1b3p/3pN1k1/2pP1p2/2P2K2/PP3P2/8 b - - 3 49",
        bad_uci="h6h5",
        line=("e5f7", "g5f5", "f7d6", "f5e6"),
        goal=Goal(kind="material", points=3),
        max_moves=3,
        source="lichess:KmdEB",
        side_note="You play White here: a position from a Lichess puzzle. Your opponent's last move did not deal with your threat.",
    ),
    # d20: Qxa2 loses 39 for Black (best Rb8, 71 -> 32).
    #   36. Bxc8 Qb1+; owner moves are the engine's best, replies best; proof: +5 on the board after owner move 1 and the reply.
    ExplainItem(
        id="rt-e24",
        fen_before="k1r5/8/B1pQ1p2/6p1/7p/8/P1q2P1P/6K1 b - - 0 35",
        bad_uci="c2a2",
        line=("a6c8", "a2b1"),
        goal=Goal(kind="material", points=5),
        max_moves=2,
        source="lichess:lGsCR",
        side_note="You play White here: a position from a Lichess puzzle. Your opponent's last move did not deal with your threat.",
    ),
    # d20: cxd6 loses 69 for Black (best Bf4+, 95 -> 26).
    #   31. Bd5+ Kh8 32. Bxa2 Bf4+; owner moves are the engine's best, replies best; proof: +5 on the board after owner move 2 and the reply.
    ExplainItem(
        id="rt-e25",
        fen_before="5rk1/1pp4p/3P2pP/4b1P1/1P2B3/2p2P2/r7/2K3NR b - - 0 30",
        bad_uci="c7d6",
        line=("e4d5", "g8h8", "d5a2", "e5f4"),
        goal=Goal(kind="material", points=5),
        max_moves=3,
        source="lichess:zI9la",
        side_note="You play White here: a position from a Lichess puzzle. Your opponent's last move did not deal with your threat.",
    ),
    # d20: Rxa8 loses 42 for White (best Rxh2, 50 -> 8).
    #   61... h1=Q+ 62. Kc7 Qxa8 63. b7; owner moves are the engine's best, replies best; proof: +13 on the board after owner move 2 and the reply.
    ExplainItem(
        id="rt-e26",
        fen_before="r6R/8/1PK5/8/8/6k1/7p/8 w - - 0 61",
        bad_uci="h8a8",
        line=("h2h1q", "c6c7", "h1a8", "b6b7"),
        goal=Goal(kind="material", points=13),
        max_moves=3,
        source="lichess:1rJiT",
        side_note="You play Black here: a position from a Lichess puzzle. Your opponent's last move did not deal with your threat.",
    ),
    # d20: a3 loses 36 for White (best Kf1, 66 -> 31).
    #   25... Ne2+ 26. Kf1 Nxc1 27. Nb8; owner moves are the engine's best, replies best; proof: +3 on the board after owner move 2 and the reply.
    ExplainItem(
        id="rt-e27",
        fen_before="5bk1/5pp1/p1N1p2p/3p4/1P1P4/2n1P3/P4PPP/2B3K1 w - - 1 25",
        bad_uci="a2a3",
        line=("c3e2", "g1f1", "e2c1", "c6b8"),
        goal=Goal(kind="material", points=3),
        max_moves=3,
        source="lichess:E4yuR",
        side_note="You play Black here: a position from a Lichess puzzle. Your opponent's last move did not deal with your threat.",
    ),
    # d20: Bxh2+ loses 54 for Black (best Bxd4+, 78 -> 24).
    #   18. Kxh2 Bxe4 19. Qxe4 Qd5; owner moves are the engine's best, replies best; proof: +3 on the board after owner move 2 and the reply.
    ExplainItem(
        id="rt-e28",
        fen_before="r2q1rk1/ppp2pp1/2b1p2p/4b3/3PB3/2P5/P1PB2PP/R3QRK1 b - - 0 17",
        bad_uci="e5h2",
        line=("g1h2", "c6e4", "e1e4", "d8d5"),
        goal=Goal(kind="material", points=3),
        max_moves=3,
        source="lichess:HK7pg",
        side_note="You play White here: a position from a Lichess puzzle. Your opponent's last move did not deal with your threat.",
    ),
    # d20: Qc5+ loses 53 for Black (best f5, 66 -> 14).
    #   26. Be3 Qxe3+ 27. Kxe3 Rfe8; owner moves are the engine's best, replies best; proof: +6 on the board after owner move 2 and the reply.
    ExplainItem(
        id="rt-e29",
        fen_before="r4rk1/1bq1npb1/p3p1p1/8/2p1PP1Q/P2p2N1/BPP2KP1/R1B4R b - - 1 25",
        bad_uci="c7c5",
        line=("c1e3", "c5e3", "f2e3", "f8e8"),
        goal=Goal(kind="material", points=6),
        max_moves=3,
        source="lichess:9dSxh",
        side_note="You play White here: a position from a Lichess puzzle.",
    ),
    # d20: Qc7+ loses 64 for White (best Rxh7+, 80 -> 16).
    #   30... Re7 31. Rxh7+ Qxh7 32. Qf4+; owner moves are the engine's best, replies best; proof: +4 on the board after owner move 2 and the reply.
    ExplainItem(
        id="rt-e31",
        fen_before="8/5k1p/2p1r2R/p4q2/8/2P3Q1/PP2r1P1/2KR4 w - - 5 30",
        bad_uci="g3c7",
        line=("e6e7", "h6h7", "f5h7", "c7f4"),
        goal=Goal(kind="material", points=4),
        max_moves=3,
        source="lichess:KUFc5",
        side_note="You play Black here: a position from a Lichess puzzle.",
    ),
    # d20: Rg3+ loses 37 for Black (best Rd2+, 50 -> 13).
    #   55. Kf2 Ra3 56. Rxe5+ Kxe5 57. h8=Q+ Kd5; owner moves are the engine's best, replies best; proof: +6 on the board after owner move 3 and the reply.
    ExplainItem(
        id="rt-e33",
        fen_before="8/7P/6p1/3kbpN1/8/3r4/6K1/4R3 b - - 5 54",
        bad_uci="d3g3",
        line=("g2f2", "g3a3", "e1e5", "d5e5", "h7h8q", "e5d5"),
        goal=Goal(kind="material", points=6),
        max_moves=4,
        source="lichess:EEVRC",
        side_note="You play White here: a position from a Lichess puzzle.",
    ),
    # d20: Qh7 loses 62 for Black (best Bb6, 89 -> 27).
    #   44. Rxa6+ Kxa6 45. Bxh7 Kb6; owner moves are the engine's best, replies best; proof: +5 on the board after owner move 2 and the reply.
    ExplainItem(
        id="rt-e35",
        fen_before="7q/8/p5R1/kp6/4B1K1/4bPP1/8/8 b - - 3 43",
        bad_uci="h8h7",
        line=("g6a6", "a5a6", "e4h7", "a6b6"),
        goal=Goal(kind="material", points=5),
        max_moves=3,
        source="lichess:R3dUP",
        side_note="You play White here: a position from a Lichess puzzle.",
    ),
    # d20: Qd2+ loses 61 for Black (best Re5, 82 -> 21).
    #   26. Rf2 Qxf2+ 27. Kxf2 f5; owner moves are the engine's best, replies best; proof: +4 on the board after owner move 2 and the reply.
    ExplainItem(
        id="rt-e36",
        fen_before="4rr2/p4pk1/3p3p/1p1P2pQ/8/1P1Pq1N1/P5KP/5R2 b - - 3 25",
        bad_uci="e3d2",
        line=("f1f2", "d2f2", "g2f2", "f7f5"),
        goal=Goal(kind="material", points=4),
        max_moves=3,
        source="lichess:QY5NG",
        side_note="You play White here: a position from a Lichess puzzle.",
    ),
    # d20: h6 loses 47 for White (best Rg4+, 47 -> 0).
    #   51... d2 52. Rg4+ Kd3 53. Rg6 d1=Q 54. Rd6+; owner moves are the engine's best, replies best; proof: +8 on the board after owner move 3 and the reply.
    ExplainItem(
        id="rt-e37",
        fen_before="8/8/8/6RP/2r1k3/3p2PK/8/8 w - - 0 51",
        bad_uci="h5h6",
        line=("d3d2", "g5g4", "e4d3", "g4g6", "d2d1q", "g6d6"),
        goal=Goal(kind="material", points=8),
        max_moves=4,
        source="lichess:wIB0w",
        side_note="You play Black here: a position from a Lichess puzzle.",
    ),
)


IDEA = Idea(
    key="react_to_threats",
    number=6,
    title="React to threats",
    rule=RULE,
    why=WHY,
    applies=APPLIES,
    not_applies=NOT_APPLIES,
    lessons=(LESSON_A, LESSON_B, LESSON_C),
    know=KNOW,
    explain=EXPLAIN,
    spot_file="react_to_threats.json",
    habit=HABIT,
    review=REVIEWS["react_to_threats"],
)
