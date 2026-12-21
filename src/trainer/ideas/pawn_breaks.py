"""Idea 7, pawn breaks: which pawn to push, and what a push gives up. Fixed content, checked before it ships.

Content format: docs/superpowers/specs/2026-12-20-idea-mastery-design.md ("Content format").
Measured numbers and candidates: the idea-mastery brief (section 7), counted from the saved games
(241 standard games, 2023-01-18 to 2026-12-19) and the depth-12 analysis cache.

Evidence labels (src/trainer/openings_cards.LABELS):
  engine    Stockfish 16, the position and the moves are in the Check; points are win chance x 100
  measured  counted from the owner's saved games (numbers from the brief, or counted where noted)
  coach     a teaching sentence that is not proven; shown as advice, never as fact

How the engine numbers were made (scripts in the scratchpad mastery/7/ folder, 2026-12-20):
  - every lesson step, Know check and Explain item was searched at depth 18 (Threads 1), and again
    at depth 16, the depth the engine tests use; the numbers in Check.points are the depth-18 ones;
  - lesson steps: "good" and "reply" moves are within PASS_TOLERANCE (0.05) of the best move at both
    depths, "bad" moves lose at least MISTAKE (0.10) at both depths;
  - Know checks: the right move is within PASS_TOLERANCE of the best move and every wrong move loses
    at least MISTAKE, at both depths;
  - Explain items: the bad move loses at least BIG_MISTAKE (0.20) for its side, with the best move at
    0.15 or more; the stored line is the depth-20 best line for both sides, cut where the proof on the
    board is reached (ideas.proof_reached), or the whole forced mate; each owner move is the engine's best;
    playing it with the stored replies reaches the goal (the material the owner is up by after a reply,
    with no exchange taking it back; ideas.proof_reached) within max_moves.

Lesson goals: the material gained, from the lesson's fen to the end of its steps, by the side that
punishes the "bad" move or, when there is no bad move, by the side playing the "good" moves.
try_from holds step indexes: "Try your own move" is offered in the position before that step.

Positions: lichess:<id> positions are from the Lichess puzzle database (CC0), from puzzles that are not
in any Spot file. own:<url> positions are from the owner's Chess.com games.
"""

from src.trainer.ideas import (
    ExplainItem,
    Goal,
    Idea,
    KnowItem,
    Lesson,
    LessonPosition,
    Option,
    Step,
)
from src.trainer.openings_cards import Check, Claim
from src.trainer.ideas.reviews import REVIEWS

CHECKED_ON = "2026-12-20"
ENGINE_NOTE = "Stockfish 16, depth 18 (rechecked at depth 16)"

RULE = Claim(
    "Before you push a pawn, ask which squares it stops guarding and which line it opens. "
    "Push it when it attacks a piece, opens a line for your pieces, blocks a line aimed at you, "
    "or makes a passed pawn; otherwise move a piece.",
    "coach",
)

WHY = (
    Claim(
        "A pawn can never move back. The squares it guarded before the push stay unguarded for the rest "
        "of the game, unless a piece takes over the job.",
        "coach",
    ),
    Claim(
        "A pawn also blocks lines. When it moves, the file or diagonal it stood on opens, for your pieces "
        "and for theirs.",
        "coach",
    ),
    Claim(
        "A pawn is worth less than any piece, so a piece it attacks must move or be lost, and a pawn that "
        "attacks two pieces at once usually wins one of them.",
        "coach",
    ),
    # measured (brief, section 7): 154 of 599 big mistakes were pawn moves; 57 of them left a piece
    # to be taken or allowed mate.
    Claim(
        "In your games, 154 of 599 big mistakes (26%) were pawn moves, and 57 of those 154 left a piece "
        "to be taken or allowed mate.",
        "measured",
    ),
    # measured (brief, section 7): in 51 big mistakes the best move was a quiet pawn move.
    Claim(
        "In 51 big mistakes the best move was a quiet pawn move: good pawn pushes get missed too.",
        "measured",
    ),
    # measured (brief, section 7): 2026-08-13 ...g6 then Bxa8; 2026-07-25 ...g6 then Bxh8;
    # 2026-07-19 ...b6 then Bxa8.
    Claim(
        "Three times in July and August 2026, a ...g6 or ...b6 left the long diagonal open and a bishop "
        "took your rook in the corner.",
        "measured",
    ),
)

APPLIES = (
    "Every time you think about a pawn move, yours or theirs, captures with a pawn included. Most of all "
    "in the opening (...g6, ...b6 and the f-pawn), when a pawn stands between an enemy bishop or rook and "
    "one of your pieces, and when a pawn stands in front of your king."
)

NOT_APPLIES = (
    "Forced moves come first: when you are in check, or a piece of yours is attacked, answer that before "
    "any plan (ideas 2 and 6). A pawn push can be that answer, for example blocking a check with a pawn "
    "that attacks; that is the rule working, not an exception. In an endgame with a passed pawn, pushing "
    "it is usually the plan, but still ask what the push leaves behind."
)


LESSONS = (
    Lesson(
        way="A",
        title="Two questions, four reasons",
        angle="Rule first: the two questions that find the cost of a push, then positions where one push decides the game.",
        intro=(
            RULE,
            Claim(
                "The two questions find what a push gives up. The four reasons say what it must buy. The first "
                "board shows the cost, the second an attack, the third a passed pawn.",
                "coach",
            ),
        ),
        positions=(
            # engine, depth 18 (and depth 16 in verify.py): f6 bad 30 (best Qd6 66); d6+ good 71 (best d6+ 71); Kh8 reply 29 (best Kh8 30); dxe7 good 71 (best dxe7 71); Qxe7 reply 30 (best Qxe7 30)
            LessonPosition(
                fen="r1bq1rk1/1pp1nppp/1p6/3Pp1B1/2B5/8/P4PPP/R2QR1K1 b - - 1 16",
                question="Black to move, and Black wants ...f6 to chase the bishop on g5. Before the push: what does the f7 pawn block?",
                steps=(
                    Step(uci="f7f6", role="bad", text=Claim("...f6 attacks the bishop on g5, but the f7 pawn was blocking the diagonal from c4 to g8. Now only White's own pawn on d5 stands between that bishop and Black's king.", "engine", checks=(Check(fen="r1bq1rk1/1pp1nppp/1p6/3Pp1B1/2B5/8/P4PPP/R2QR1K1 b - - 1 16", good=("Qd6",), bad=("f6",), points=(("Qd6", 66), ("f6", 30),), where="lichess c7DJ5"),)), marks=("f7", "c4", "g8",)),
                    Step(uci="d5d6", role="good", text=Claim("d6+ moves the d5 pawn out of the bishop's way, so it is check, and the pawn now attacks the knight on e7.", "engine", checks=(Check(fen="r1bq1rk1/1pp1n1pp/1p3p2/3Pp1B1/2B5/8/P4PPP/R2QR1K1 w - - 0 17", good=("d6+",), bad=("Bxf6",), points=(("d6+", 71), ("Bxf6", 36),), where="lichess c7DJ5"),)), marks=("d6", "e7", "g8",)),
                    Step(uci="g8h8", role="reply", text=Claim("Black must answer the check first: ...Kh8.", "engine", checks=(Check(fen="r1bq1rk1/1pp1n1pp/1p1P1p2/4p1B1/2B5/8/P4PPP/R2QR1K1 b - - 0 17", good=("Kh8",), points=(("Kh8", 29),), where="lichess c7DJ5"),))),
                    Step(uci="d6e7", role="good", text=Claim("dxe7 takes the knight.", "engine", checks=(Check(fen="r1bq1r1k/1pp1n1pp/1p1P1p2/4p1B1/2B5/8/P4PPP/R2QR1K1 w - - 1 18", good=("dxe7",), points=(("dxe7", 71),), where="lichess c7DJ5"),))),
                    Step(uci="d8e7", role="reply", text=Claim("...Qxe7 takes the pawn back. White is a knight for a pawn up: one pawn push opened the line.", "engine", checks=(Check(fen="r1bq1r1k/1pp1P1pp/1p3p2/4p1B1/2B5/8/P4PPP/R2QR1K1 b - - 0 18", good=("Qxe7",), points=(("Qxe7", 30),), where="lichess c7DJ5"),))),
                ),
                try_from=(1,),
                source="lichess:c7DJ5",
                goal=Goal(kind="material", points=2),
            ),
            # engine, depth 18 (and depth 16 in verify.py): d5 good 83 (best d5 83); Ne5 reply 19 (best Ne5 18); dxe6 good 81 (best dxe6 82); Nf3+ reply 19 (best Nf3+ 19); Kd1 good 81 (best Kd1 81); Qxe6 reply 19 (best Qxe6 19)
            LessonPosition(
                fen="1r2k1r1/ppp2qp1/2npb2p/5p1P/2PPp3/1Q2P1P1/PP3P2/R1B1KB1R w KQ - 1 17",
                question="White to move. Which pawn can attack two Black pieces at once?",
                steps=(
                    Step(uci="d4d5", role="good", text=Claim("d5 attacks the knight on c6 and the bishop on e6 at once. A pawn is worth less than either, so one of them is lost.", "engine", checks=(Check(fen="1r2k1r1/ppp2qp1/2npb2p/5p1P/2PPp3/1Q2P1P1/PP3P2/R1B1KB1R w KQ - 1 17", good=("d5",), bad=("Bd2",), points=(("d5", 83), ("Bd2", 58),), where="lichess X0aYn"),)), marks=("d5", "c6", "e6",)),
                    Step(uci="c6e5", role="reply", text=Claim("...Ne5 saves the knight and aims at f3, where it would give check.", "engine", checks=(Check(fen="1r2k1r1/ppp2qp1/2npb2p/3P1p1P/2P1p3/1Q2P1P1/PP3P2/R1B1KB1R b KQ - 0 17", good=("Ne5",), points=(("Ne5", 19),), where="lichess X0aYn"),))),
                    Step(uci="d5e6", role="good", text=Claim("dxe6 takes the bishop anyway.", "engine", checks=(Check(fen="1r2k1r1/ppp2qp1/3pb2p/3Pnp1P/2P1p3/1Q2P1P1/PP3P2/R1B1KB1R w KQ - 1 18", good=("dxe6",), points=(("dxe6", 81),), where="lichess X0aYn"),))),
                    Step(uci="e5f3", role="reply", text=Claim("...Nf3+ is check, but it wins nothing back.", "engine", checks=(Check(fen="1r2k1r1/ppp2qp1/3pP2p/4np1P/2P1p3/1Q2P1P1/PP3P2/R1B1KB1R b KQ - 0 18", good=("Nf3+",), points=(("Nf3+", 19),), where="lichess X0aYn"),))),
                    Step(uci="e1d1", role="good", text=Claim("Kd1 steps out of check.", "engine", checks=(Check(fen="1r2k1r1/ppp2qp1/3pP2p/5p1P/2P1p3/1Q2PnP1/PP3P2/R1B1KB1R w KQ - 1 19", good=("Kd1",), points=(("Kd1", 81),), where="lichess X0aYn"),))),
                    Step(uci="f7e6", role="reply", text=Claim("...Qxe6 takes the pawn back. White is a bishop for a pawn up.", "engine", checks=(Check(fen="1r2k1r1/ppp2qp1/3pP2p/5p1P/2P1p3/1Q2PnP1/PP3P2/R1BK1B1R b - - 2 19", good=("Qxe6",), points=(("Qxe6", 19),), where="lichess X0aYn"),))),
                ),
                try_from=(0,),
                source="lichess:X0aYn",
                goal=Goal(kind="material", points=2),
            ),
            # engine, depth 18 (and depth 16 in verify.py): e7+ good 88 (best e7+ 88); cxd5 reply 12 (best cxd5 12); Qxc8+ good 88 (best Qxc8+ 88); Nxc8 reply 12 (best Nxc8 11); e8=Q+ good 89 (best e8=Q+ 88); Bf8 reply 12 (best Bf8 12); Qxc8 good 89 (best Qxc8 89)
            LessonPosition(
                fen="2q3k1/r5pp/1ppnP3/p1bB4/6Q1/7P/PPP3P1/2B4K w - - 0 32",
                question="White to move. The pawn on e6 is passed. What does pushing it do?",
                steps=(
                    Step(uci="e6e7", role="good", text=Claim("The e6 pawn is passed: no Black pawn stands on the d, e or f file to stop it. e7+ uncovers the bishop on d5, so it is check, and the pawn now threatens e8=Q.", "engine", checks=(Check(fen="2q3k1/r5pp/1ppnP3/p1bB4/6Q1/7P/PPP3P1/2B4K w - - 0 32", good=("e7+",), points=(("e7+", 88),), where="lichess ceGV0"),)), marks=("e6", "e7", "e8", "d5", "g8",)),
                    Step(uci="c6d5", role="reply", text=Claim("...cxd5 takes the bishop that gave check.", "engine", checks=(Check(fen="2q3k1/r3P1pp/1ppn4/p1bB4/6Q1/7P/PPP3P1/2B4K b - - 0 32", good=("cxd5",), points=(("cxd5", 12),), where="lichess ceGV0"),))),
                    Step(uci="g4c8", role="good", text=Claim("Qxc8+ gives up the queen to remove Black's queen, which guarded e8, and to pull the knight away from d6, the other guard of e8.", "engine", checks=(Check(fen="2q3k1/r3P1pp/1p1n4/p1bp4/6Q1/7P/PPP3P1/2B4K w - - 0 33", good=("Qxc8+",), points=(("Qxc8+", 88),), where="lichess ceGV0"),)), marks=("c8", "d6", "e8",)),
                    Step(uci="d6c8", role="reply", text=Claim("...Nxc8 takes the queen.", "engine", checks=(Check(fen="2Q3k1/r3P1pp/1p1n4/p1bp4/8/7P/PPP3P1/2B4K b - - 0 33", good=("Nxc8",), points=(("Nxc8", 12),), where="lichess ceGV0"),))),
                    Step(uci="e7e8q", role="good", text=Claim("e8=Q+ makes a new queen with check.", "engine", checks=(Check(fen="2n3k1/r3P1pp/1p6/p1bp4/8/7P/PPP3P1/2B4K w - - 0 34", good=("e8=Q+",), points=(("e8=Q+", 89),), where="lichess ceGV0"),))),
                    Step(uci="c5f8", role="reply", text=Claim("...Bf8 blocks the check.", "engine", checks=(Check(fen="2n1Q1k1/r5pp/1p6/p1bp4/8/7P/PPP3P1/2B4K b - - 0 34", good=("Bf8",), points=(("Bf8", 12),), where="lichess ceGV0"),))),
                    Step(uci="e8c8", role="good", text=Claim("Qxc8 takes the knight. White gave a bishop and a queen, and got a queen, a knight and a new queen: 8 points up.", "engine", checks=(Check(fen="2n1Qbk1/r5pp/1p6/p2p4/8/7P/PPP3P1/2B4K w - - 1 35", good=("Qxc8",), points=(("Qxc8", 89),), where="lichess ceGV0"),))),
                ),
                try_from=(0,),
                source="lichess:ceGV0",
                goal=Goal(kind="material", points=8),
            ),
        ),
    ),
    Lesson(
        way="B",
        title="Your own pawn moves",
        angle="Your games: what you played, what it allowed, and what the rule would have asked.",
        intro=(
            WHY[3],
            WHY[4],
            Claim(
                "Each board is a moment from your games. Before each step, ask the two questions yourself.",
                "coach",
            ),
        ),
        positions=(
            # engine, depth 18 (and depth 16 in verify.py): g6 bad 24 (best Nc6 64); Bxh8 reply 75 (best Bxh8 76)
            LessonPosition(
                fen="rnbqkb1r/ppp1pppp/3pn3/8/8/1P3Q2/PBPP1PPP/RN2KBNR b KQkq - 5 6",
                question="Your game, Jul 25, 2026. You are Black, move 6, and you want ...g6 for your bishop. Look along the long diagonal from b2 first.",
                steps=(
                    Step(uci="g7g6", role="bad", text=Claim("You played ...g6. The g7 pawn was the only thing between White's bishop on b2 and your rook on h8.", "engine", checks=(Check(fen="rnbqkb1r/ppp1pppp/3pn3/8/8/1P3Q2/PBPP1PPP/RN2KBNR b KQkq - 5 6", good=("Nc6",), bad=("g6",), points=(("Nc6", 64), ("g6", 24),), where="game 172085297922"),)), marks=("g7", "b2", "h8",)),
                    Step(uci="b2h8", role="reply", text=Claim("Bxh8 takes the rook. The rule's first question, what does this pawn stop guarding or blocking, would have found it: g7 was blocking the diagonal.", "engine", checks=(Check(fen="rnbqkb1r/ppp1pp1p/3pn1p1/8/8/1P3Q2/PBPP1PPP/RN2KBNR w KQkq - 0 7", good=("Bxh8",), points=(("Bxh8", 75),), where="game 172085297922"),))),
                ),
                try_from=(0,),
                source="own:https://www.chess.com/game/live/172085297922",
                goal=Goal(kind="material", points=5),
            ),
            # engine, depth 18 (and depth 16 in verify.py): dxc4 bad 52 (best Kf7 76); Rxe4 reply 48 (best Rxe4 48); d5 reply 52 (best d5 52)
            LessonPosition(
                fen="4r1k1/8/1R1p1pp1/r2pp2p/p1P1n3/8/P4PPP/2N1R1K1 b - - 0 28",
                question="Your game, Jul 20, 2026. You are Black, move 28, two pawns up, and you want to take on c4. What does the d5 pawn guard?",
                steps=(
                    Step(uci="d5c4", role="bad", text=Claim("You played ...dxc4. The d5 pawn was the only guard of your knight on e4, and White's rook on e1 was looking at it.", "engine", checks=(Check(fen="4r1k1/8/1R1p1pp1/r2pp2p/p1P1n3/8/P4PPP/2N1R1K1 b - - 0 28", good=("Kf7",), bad=("dxc4",), points=(("Kf7", 76), ("dxc4", 52),), where="game 171851341016"),)), marks=("d5", "e4", "e1",)),
                    Step(uci="e1e4", role="reply", text=Claim("Rxe4 takes the knight for nothing.", "engine", checks=(Check(fen="4r1k1/8/1R1p1pp1/r3p2p/p1p1n3/8/P4PPP/2N1R1K1 w - - 0 29", good=("Rxe4",), points=(("Rxe4", 48),), where="game 171851341016"),))),
                    Step(uci="d6d5", role="reply", text=Claim("...d5 hits the rook, but the knight is gone and the game is about level.", "engine", checks=(Check(fen="4r1k1/8/1R1p1pp1/r3p2p/p1p1R3/8/P4PPP/2N3K1 b - - 0 29", good=("d5",), points=(("d5", 52),), where="game 171851341016"),))),
                ),
                try_from=(0,),
                source="own:https://www.chess.com/game/live/171851341016",
                goal=Goal(kind="material", points=2),
            ),
            # engine, depth 18 (and depth 16 in verify.py): c6 good 88 (best c6 88); Qf4 reply 12 (best Qg5 12); cxb5 good 88 (best e5 89)
            LessonPosition(
                fen="rnbqkb1r/ppp1pp1p/3p1np1/1B3Q2/4P3/8/PPPP1PPP/RNB1K1NR b KQkq - 1 4",
                question="Your game, Mar 15, 2023. You are Black, move 4, and White's bishop on b5 gives check. How do you block it?",
                steps=(
                    Step(uci="c7c6", role="good", text=Claim("Block the check with the pawn: ...c6 stops the check, attacks the bishop, and leaves your bishop on c8 aimed at the queen on f5. You played ...Nc6.", "engine", checks=(Check(fen="rnbqkb1r/ppp1pp1p/3p1np1/1B3Q2/4P3/8/PPPP1PPP/RNB1K1NR b KQkq - 1 4", good=("c6",), bad=("Nc6",), points=(("c6", 88), ("Nc6", 56),), where="game 72600239795"),)), marks=("c6", "b5", "c8", "f5",)),
                    Step(uci="f5f4", role="reply", text=Claim("White can save only one of the two pieces. The queen moves: Qf4.", "engine", checks=(Check(fen="rnbqkb1r/pp2pp1p/2pp1np1/1B3Q2/4P3/8/PPPP1PPP/RNB1K1NR w KQkq - 0 5", good=("Qf4",), points=(("Qf4", 12),), where="game 72600239795"),))),
                    Step(uci="c6b5", role="good", text=Claim("...cxb5 wins the bishop.", "engine", checks=(Check(fen="rnbqkb1r/pp2pp1p/2pp1np1/1B6/4PQ2/8/PPPP1PPP/RNB1K1NR b KQkq - 1 5", good=("cxb5",), points=(("cxb5", 88),), where="game 72600239795"),))),
                ),
                try_from=(0,),
                source="own:https://www.chess.com/game/live/72600239795",
                goal=Goal(kind="material", points=3),
            ),
        ),
    ),
    Lesson(
        way="C",
        title="Same push, different board",
        angle="Contrast: the same kind of push is fine on one board and loses on the next, so you see where the line is.",
        intro=(
            Claim(
                "Each pair asks the same question about the same kind of push. Look for what changed: a piece "
                "that still blocks the line, or a pawn push that attacks nothing.",
                "coach",
            ),
            # measured: counted in data/raw for this lesson (mastery/7/findpos.py): the first board's position
            # came up in 7 of your games (2023-11-28 to 2026-07-20) and you played ...g6 in all 7.
            Claim(
                "You reached the first board's position in 7 games and played ...g6 every time.",
                "measured",
            ),
            WHY[5],
        ),
        positions=(
            # engine, depth 18 (and depth 16 in verify.py): g6 good 44 (best e5 45)
            LessonPosition(
                fen="rnbqkb1r/ppp1pppp/3p1n2/8/3PP3/2N5/PPP2PPP/R1BQKBNR b KQkq - 1 3",
                question="Your game, Jul 20, 2026. You are Black, move 3, and ...g6 is your usual move. Is it safe? Look along the diagonal from h8 to a1.",
                steps=(
                    Step(uci="g7g6", role="good", text=Claim("...g6 is fine here, within 5 points of the best move. Your knight on f6 still stands on the long diagonal and no White bishop is on it, so nothing can reach h8.", "engine", checks=(Check(fen="rnbqkb1r/ppp1pppp/3p1n2/8/3PP3/2N5/PPP2PPP/R1BQKBNR b KQkq - 1 3", good=("g6",), points=(("g6", 44),), where="game 171810124372"),)), marks=("f6", "h8", "a1",)),
                ),
                try_from=(),
                source="own:https://www.chess.com/game/live/171810124372",
                goal=None,
            ),
            # engine, depth 18 (and depth 16 in verify.py): b6 bad 26 (best e5 73); Bxa8 reply 75 (best Bxa8 76)
            LessonPosition(
                fen="r1bq1rk1/pppnppbp/3p1np1/8/8/1PN2B1N/P1PP1PPP/R1BQ1RK1 b - - 3 11",
                question="Your game, Jul 19, 2026. You are Black, move 11, and you want ...b6 for your bishop. Look along the diagonal from a8 to h1.",
                steps=(
                    Step(uci="b7b6", role="bad", text=Claim("Same kind of push, but here nothing else blocks: the b7 pawn was the only thing between White's bishop on f3 and your rook on a8.", "engine", checks=(Check(fen="r1bq1rk1/pppnppbp/3p1np1/8/8/1PN2B1N/P1PP1PPP/R1BQ1RK1 b - - 3 11", good=("e5",), bad=("b6",), points=(("e5", 73), ("b6", 26),), where="game 171799356672"),)), marks=("b7", "f3", "a8",)),
                    Step(uci="f3a8", role="reply", text=Claim("Bxa8 takes the rook. The difference from the last position is the blocker: there your knight stayed on the diagonal, here nothing did.", "engine", checks=(Check(fen="r1bq1rk1/p1pnppbp/1p1p1np1/8/8/1PN2B1N/P1PP1PPP/R1BQ1RK1 w - - 0 12", good=("Bxa8",), points=(("Bxa8", 75),), where="game 171799356672"),))),
                ),
                try_from=(0,),
                source="own:https://www.chess.com/game/live/171799356672",
                goal=Goal(kind="material", points=5),
            ),
            # engine, depth 18 (and depth 16 in verify.py): g4 good 75 (best g4 74); Qg6 reply 25 (best Qf7 25); gxh5 good 74 (best gxh5 75); Qxh5 reply 25 (best Qxh5 25)
            LessonPosition(
                fen="3r2k1/2pr2p1/1pn4p/2p1pq1n/8/pPPPBPPP/P2RQ2K/3R1N2 w - - 0 29",
                question="White to move. Two pawn pushes look alike: g4 and h4. Which one attacks something?",
                steps=(
                    Step(uci="g3g4", role="good", text=Claim("g4 attacks the queen on f5 and the knight on h5 at once. The other pawn push, h4, attacks nothing.", "engine", checks=(Check(fen="3r2k1/2pr2p1/1pn4p/2p1pq1n/8/pPPPBPPP/P2RQ2K/3R1N2 w - - 0 29", good=("g4",), bad=("h4",), points=(("g4", 75), ("h4", 41),), where="lichess MNDFJ"),)), marks=("g4", "f5", "h5",)),
                    Step(uci="f5g6", role="reply", text=Claim("The queen must move. ...Qg6 also guards the knight.", "engine", checks=(Check(fen="3r2k1/2pr2p1/1pn4p/2p1pq1n/6P1/pPPPBP1P/P2RQ2K/3R1N2 b - - 0 29", good=("Qg6",), points=(("Qg6", 25),), where="lichess MNDFJ"),))),
                    Step(uci="g4h5", role="good", text=Claim("gxh5 takes the knight anyway.", "engine", checks=(Check(fen="3r2k1/2pr2p1/1pn3qp/2p1p2n/6P1/pPPPBP1P/P2RQ2K/3R1N2 w - - 1 30", good=("gxh5",), points=(("gxh5", 74),), where="lichess MNDFJ"),))),
                    Step(uci="g6h5", role="reply", text=Claim("...Qxh5 takes the pawn back. White is a knight for a pawn up.", "engine", checks=(Check(fen="3r2k1/2pr2p1/1pn3qp/2p1p2P/8/pPPPBP1P/P2RQ2K/3R1N2 b - - 0 30", good=("Qxh5",), points=(("Qxh5", 25),), where="lichess MNDFJ"),))),
                ),
                try_from=(0,),
                source="lichess:MNDFJ",
                goal=Goal(kind="material", points=2),
            ),
        ),
    ),
)

# Know bank. "applies" items carry the Check of their position: the right move is "good", the three
# wrong moves are "bad" (engine, depth 18; held at depth 16 too). "rule" and "why" items have no
# position; the facts they cite from games are in the lessons above or in the measured claims.
KNOW = (
    KnowItem(
        id="pb-k01",
        type="rule",
        question="Which of these is the rule for pawn moves?",
        fen=None,
        options=(
            Option(text="Ask what the push stops guarding and what line it opens; push it to attack a piece, open a line for your pieces, block a line aimed at you, or make a passed pawn.", right=True, why="This is the rule: the two questions find the cost of the push, the four reasons find what it buys."),
            Option(text="Pawn moves are cheap: a pawn is worth only 1 point, so a bad push costs at most 1 point.", right=False, why="The cost of a push is the square or line it gives up for good, not the pawn: your ...g6 on Jul 25, 2026 cost a rook."),
            Option(text="Never push pawns in the opening; move only pieces until you have castled.", right=False, why="Too absolute: ...d6, d4, and ...g6 with a knight on f6 are sound opening pushes. The rule asks what a push does, not when it is played."),
            Option(text="Push a pawn whenever it attacks one of their pieces.", right=False, why="An attack is not enough: if their reply takes something of yours, or the push leaves a piece of yours loose, the push loses."),
        ),
        checks=(),
        way="A",
    ),
    KnowItem(
        id="pb-k02",
        type="rule",
        question="What are the two questions to ask before any pawn push?",
        fen=None,
        options=(
            Option(text="Which squares does it stop guarding, and which line does it open?", right=True, why="Right: a pawn cannot come back, so these two questions find what the push gives up for good."),
            Option(text="Can the pawn be taken, and is it defended?", right=False, why="That checks only the pawn itself. A push usually costs something behind it: a square it stopped guarding or a line it opened."),
            Option(text="Does it gain space, and does it fit my opening setup?", right=False, why="Space and setup do not show what the push gives up: ...b6 fitted your setup on Jul 19, 2026 and lost the rook on a8."),
            Option(text="Which piece does it attack, and how far can it go?", right=False, why="That is only the reward. The rule asks about the cost first, because a pawn cannot step back to repair it."),
        ),
        checks=(),
        way="A",
    ),
    KnowItem(
        id="pb-k03",
        type="rule",
        question="Which of these is one of the four reasons the rule gives for pushing a pawn?",
        fen=None,
        options=(
            Option(text="It makes a passed pawn: no enemy pawn can stop it on its own file or the files next to it.", right=True, why="Right: a passed pawn is a threat by itself, because every push brings it closer to a new queen."),
            Option(text="It is the setup move you always play in this opening.", right=False, why="A setup move is fine only when the board allows it; in three of your games ...g6 or ...b6 left the long diagonal open and lost the rook in the corner."),
            Option(text="It saves time, because pawns never need defending.", right=False, why="Pawns do need defending, and a push that buys nothing wastes the move. The four reasons are: attack a piece, open a line for you, block a line aimed at you, make a passed pawn."),
            Option(text="It makes the position look solid, with pawns side by side.", right=False, why="Looking solid is not one of the reasons. A push that attacks nothing, opens nothing and blocks nothing just leaves squares behind it."),
        ),
        checks=(),
        way="A",
    ),
    KnowItem(
        id="pb-k04",
        type="rule",
        question="Their bishop stands on the long diagonal and your rook is still in the corner. You want ...g6 (or ...b6). What does the rule say?",
        fen=None,
        options=(
            Option(text="Look along the diagonal first: if the pawn is the last thing between the bishop and your rook, do not push it yet.", right=True, why="Right: the pawn is the blocker, and pushing it opens the line to the rook at once."),
            Option(text="Play it: the fianchetto is part of your setup, and your bishop will cover the diagonal next move.", right=False, why="There is no next move: the bishop takes the rook at once, as on Jul 19 and Jul 25, 2026."),
            Option(text="Play it if your rook is defended.", right=False, why="A defended rook is still lost for a bishop: 5 points for 3."),
            Option(text="Play it, then move the rook if they attack it.", right=False, why="The push itself opens the line, so the rook is already attacked; the bishop takes it on the very next move."),
        ),
        checks=(),
        way="C",
    ),
    KnowItem(
        id="pb-k05",
        type="rule",
        question="A pawn push attacks one of their pieces. When is it still a mistake?",
        fen=None,
        options=(
            Option(text="When their reply takes something of yours or gives a strong check, or the push leaves a piece of yours loose.", right=True, why="Right: an attack is only good if their best reply does not win more than you threaten."),
            Option(text="Never: an attack with a pawn always gains time.", right=False, why="The attacked piece can answer with a capture or a check of its own, and then the time is theirs."),
            Option(text="Only when the attacked piece is a queen.", right=False, why="Any piece can hit back; what matters is what their best reply takes, not which piece was attacked."),
            Option(text="Only when the pawn is not defended.", right=False, why="A defended push still fails when the attacked piece moves away by taking something else, a loose piece of yours for example."),
        ),
        checks=(),
        way="B",
    ),
    KnowItem(
        id="pb-k06",
        type="rule",
        question="Which pawn moves does the rule ask you to check with its two questions?",
        fen=None,
        options=(
            Option(text="Every pawn move, pawn captures included.", right=True, why="Right: every pawn move, capture or not, changes which squares are guarded and which lines are open."),
            Option(text="Only the pawns in front of your king.", right=False, why="Those matter most (idea 5), but your fxe5 on Aug 8, 2026 was a capture in the centre, and it left your bishop on g5 with no guard."),
            Option(text="Only pawn moves in the opening.", right=False, why="Pawn moves cost games at every stage: your ...dxc4 at move 28 on Jul 20, 2026 left your knight on e4 to be taken."),
            Option(text="Only pawn moves that do not capture.", right=False, why="A capture moves the pawn too: fxe5 on Aug 8, 2026 took a pawn and stopped guarding g5."),
        ),
        checks=(),
        way="B",
    ),
    KnowItem(
        id="pb-k07",
        type="rule",
        question="You see a pawn push that attacks two of their pieces at once. What do you check before you play it?",
        fen=None,
        options=(
            Option(text="That neither attacked piece can take something of yours or give check, and that the push leaves nothing of yours loose.", right=True, why="Right: a fork wins only if their forcing replies do not win back as much."),
            Option(text="Nothing: a pawn fork always wins a piece.", right=False, why="A forked piece can sometimes escape with a capture or a check; look at their forcing replies first (idea 2)."),
            Option(text="That it is a centre pawn: forks with pawns on the side do not work.", right=False, why="Any pawn can fork: g4 in the lessons forked a queen and a knight on the side of the board."),
            Option(text="That the two pieces together are worth more than 3 points.", right=False, why="Any two pieces are worth more than the pawn; the danger is in their replies, not in the count."),
        ),
        checks=(),
        way="A",
    ),
    KnowItem(
        id="pb-k08",
        type="why",
        question="Why is a careless pawn move harder to repair than a careless knight move?",
        fen=None,
        options=(
            Option(text="A pawn can never move back, so the squares it stopped guarding stay unguarded; a knight can return next move.", right=True, why="Right: a pawn move is permanent."),
            Option(text="Because a pawn is worth less, so losing it hurts more.", right=False, why="Wrong way round, and the pawn is rarely what gets lost: the cost is the square or line behind it."),
            Option(text="Because pawns can only capture diagonally.", right=False, why="True, but not the reason: a push is hard to repair because the pawn cannot step back."),
            Option(text="Because pawn moves take longer to think about.", right=False, why="Time is not the problem: a pawn move is permanent, a piece move is not."),
        ),
        checks=(),
        way="A",
    ),
    KnowItem(
        id="pb-k09",
        type="why",
        question="On Jul 25, 2026 your ...g6 lost the rook on h8 to Bxh8. Why?",
        fen=None,
        options=(
            Option(text="The g7 pawn was the only thing between White's bishop on b2 and your rook on h8; pushing it opened the diagonal.", right=True, why="Right: the pawn was the blocker."),
            Option(text="The rook on h8 was not defended.", right=False, why="Defending it would not have helped: a bishop (3) for a rook (5) is still a loss."),
            Option(text="Your king had not castled.", right=False, why="The king had nothing to do with it; the open diagonal to h8 did."),
            Option(text="The pawn on g6 could be taken.", right=False, why="Nobody took the pawn; the bishop went past it to h8."),
        ),
        checks=(),
        way="B",
    ),
    KnowItem(
        id="pb-k10",
        type="why",
        question="Why does a pawn fork usually win a piece?",
        fen=None,
        options=(
            Option(text="The pawn is worth less than either piece, so neither can stay where it is, and only one can move away.", right=True, why="Right: two attacks, one move to answer them."),
            Option(text="Because pieces cannot capture pawns.", right=False, why="They can; the fork works because whichever piece moves, the other is lost."),
            Option(text="Because the two forked pieces are always undefended.", right=False, why="Defended pieces are lost too: a knight for a pawn is still 2 points lost."),
            Option(text="Because a fork is always check.", right=False, why="Most pawn forks are not check: d5 against the knight on c6 and the bishop on e6 in the lesson was not."),
        ),
        checks=(),
        way="A",
    ),
    KnowItem(
        id="pb-k11",
        type="why",
        question="On Aug 8, 2026 you played fxe5, and after ...Bc5+ and ...fxg5 your bishop on g5 was gone. Why did fxe5 cost the bishop?",
        fen=None,
        options=(
            Option(text="The f4 pawn was the only guard of the bishop on g5; once it left, ...fxg5 could take the bishop.", right=True, why="Right: the capture stopped the f4 pawn guarding g5, and ...Bc5+ saved Black's attacked bishop with check first."),
            Option(text="Taking a pawn with a pawn is always a mistake.", right=False, why="Pawn captures are often best; this one was wrong because of what the f4 pawn stopped guarding."),
            Option(text="Black's pawn on e5 was defended twice, so the capture lost a pawn.", right=False, why="The pawn count was not the problem: you lost the bishop on g5, which the f4 pawn had been guarding."),
            Option(text="Your king had no escape square.", right=False, why="The king stepped to g2 with no trouble; the bishop was lost because nothing guarded it."),
        ),
        checks=(),
        way="B",
    ),
    KnowItem(
        id="pb-k12",
        type="why",
        question="Why does a pawn push that uncovers your bishop's line (a discovered attack) often win material?",
        fen=None,
        options=(
            Option(text="Two things are attacked at once, by the pawn and by the bishop, and the opponent has only one move to answer both.", right=True, why="Right: two attacks need two answers."),
            Option(text="Because bishops are stronger than knights once pawns move.", right=False, why="That is a slow, general idea; the material is won now, because two attacks need two answers."),
            Option(text="Because the pawn is protected by the bishop behind it.", right=False, why="The bishop stands behind the pawn on the same diagonal; it does not guard the square the pawn goes to. The gain comes from the double attack."),
            Option(text="Because the opponent has to take the pawn.", right=False, why="They do not have to take it; the double attack wins material whatever they do."),
        ),
        checks=(),
        way="A",
    ),
    KnowItem(
        id="pb-k13",
        type="why",
        question="Why are pawn pushes in front of your castled king dangerous?",
        fen=None,
        options=(
            Option(text="The pawns cannot come back, so the squares next to your king stay weak for the rest of the game, and the lines they open lead to the king.", right=True, why="Right: in your games 26 of the 33 checkmates against you came after you had castled (idea 5)."),
            Option(text="Because those pawns are worth more than other pawns.", right=False, why="Every pawn counts 1; the danger is the squares and lines left behind."),
            Option(text="Because the king may not move again after castling.", right=False, why="The king can move; the problem is that the squares around it are no longer guarded."),
            Option(text="Because a castled king cannot be checked.", right=False, why="It can be, and the pushes in front of it are what open the lines for those checks."),
        ),
        checks=(),
        way="A",
    ),
    KnowItem(
        id="pb-k14",
        type="applies",
        question="Black to move. White's knight has just taken on d4. Which move does the rule point to?",
        fen="r2q1rk1/ppp2ppp/1b1p1n2/4p3/2PNP3/2NPB2P/P1P2PP1/R2Q1RK1 b - - 0 11",
        options=(
            Option(text="...exd4: the pawn takes back and attacks the knight on c3 and the bishop on e3 at once.", right=True, why="Right (engine: 77): a pawn capture is still a pawn move, and this one forks two pieces."),
            Option(text="...Bxd4: take back with the bishop.", right=False, why="It wins back the knight but attacks nothing else: 40 instead of 77."),
            Option(text="...d5: open the centre first.", right=False, why="It leaves White's knight on d4 alive: 16."),
            Option(text="...Nxe4: take a pawn.", right=False, why="It ignores the knight on d4: 14."),
        ),
        checks=(Check(fen="r2q1rk1/ppp2ppp/1b1p1n2/4p3/2PNP3/2NPB2P/P1P2PP1/R2Q1RK1 b - - 0 11", good=("exd4",), bad=("Bxd4", "d5", "Nxe4",), points=(("exd4", 77), ("Bxd4", 40), ("d5", 16), ("Nxe4", 14),), where="lichess zVbpI"),),
        way="A",
    ),
    KnowItem(
        id="pb-k15",
        type="applies",
        question="White to move. Black's knight has just taken on e5. Which move does the rule point to?",
        fen="r1bq1rk1/1pp2ppp/p2bpn2/3pn3/5P2/1P1PP3/PBP1B1PP/RN1Q1RK1 w - - 0 10",
        options=(
            Option(text="fxe5: the pawn takes back and attacks the bishop on d6 and the knight on f6.", right=True, why="Right (engine: 84): the recapture with the pawn is also a fork."),
            Option(text="Bxe5: take back with the bishop.", right=False, why="It gets the knight back but attacks only one piece: 48 instead of 84."),
            Option(text="e4: push in the centre.", right=False, why="It leaves Black's knight on e5 standing: 30."),
            Option(text="Qe1: bring the queen over.", right=False, why="It leaves Black's knight on e5 standing: 14."),
        ),
        checks=(Check(fen="r1bq1rk1/1pp2ppp/p2bpn2/3pn3/5P2/1P1PP3/PBP1B1PP/RN1Q1RK1 w - - 0 10", good=("fxe5",), bad=("Bxe5", "e4", "Qe1",), points=(("fxe5", 84), ("Bxe5", 48), ("e4", 30), ("Qe1", 14),), where="lichess 5ucml"),),
        way="A",
    ),
    KnowItem(
        id="pb-k16",
        type="applies",
        question="White to move. Which pawn move does the rule point to?",
        fen="3r2k1/1bq1npbp/pp4p1/3P4/5P2/4QB2/PP1R2PP/3R2K1 w - - 1 24",
        options=(
            Option(text="d6: the pawn attacks the queen on c7 and the knight on e7.", right=True, why="Right (engine: 88): a pawn fork of a queen and a knight."),
            Option(text="g4: gain space in front of your king.", right=False, why="It attacks nothing and loosens your own king: 30."),
            Option(text="h4: start a pawn storm.", right=False, why="It attacks nothing: 26."),
            Option(text="Be4: put the bishop on a better square.", right=False, why="A quiet piece move when a pawn can fork two pieces: 26."),
        ),
        checks=(Check(fen="3r2k1/1bq1npbp/pp4p1/3P4/5P2/4QB2/PP1R2PP/3R2K1 w - - 1 24", good=("d6",), bad=("g4", "h4", "Be4",), points=(("d6", 88), ("g4", 30), ("h4", 26), ("Be4", 26),), where="lichess zr1VW"),),
        way="A",
    ),
    KnowItem(
        id="pb-k17",
        type="applies",
        question="White to move. Black's bishop on g7 stands in front of its king on the g-file, facing your queen on g4. Which move does the rule point to?",
        fen="r2q1rk1/1b3pbp/pp6/4pP2/P1p1P1Q1/2N5/1PP3PP/R4RK1 w - - 0 19",
        options=(
            Option(text="f6: the pawn attacks the bishop, and the bishop cannot move off the g-file without leaving its king in check.", right=True, why="Right (engine: 90): attack a pinned piece with a pawn and it is lost."),
            Option(text="Rad1: bring your last rook into play.", right=False, why="Good development, but it gives Black time to untangle: 33 instead of 90."),
            Option(text="Rf3: lift the rook toward the king.", right=False, why="Too slow: Black answers ...f6 and the chance is gone: 27."),
            Option(text="Qh5: aim the queen at h7.", right=False, why="It lets go of the pin on the g-file: 25."),
        ),
        checks=(Check(fen="r2q1rk1/1b3pbp/pp6/4pP2/P1p1P1Q1/2N5/1PP3PP/R4RK1 w - - 0 19", good=("f6",), bad=("Rad1", "Rf3", "Qh5",), points=(("f6", 90), ("Rad1", 33), ("Rf3", 27), ("Qh5", 25),), where="lichess gwWjk"),),
        way="A",
    ),
    KnowItem(
        id="pb-k18",
        type="applies",
        question="Black to move. Three pawn pushes are possible on this board. Which one does the rule point to?",
        fen="5rk1/1bp5/1p1p1r1p/p2P2p1/P1PpPpP1/3R4/4B1RP/5NK1 b - - 1 27",
        options=(
            Option(text="...f3: the pawn attacks the bishop on e2 and the rook on g2.", right=True, why="Right (engine: 75): of the three pushes, only this one attacks pieces."),
            Option(text="...b5: open the queenside.", right=False, why="It attacks only pawns and gives White time: 31."),
            Option(text="...c5: fix the centre.", right=False, why="It attacks no piece: 27."),
            Option(text="...Bxd5: take a pawn.", right=False, why="It wins a pawn and gives up the bishop: 27."),
        ),
        checks=(Check(fen="5rk1/1bp5/1p1p1r1p/p2P2p1/P1PpPpP1/3R4/4B1RP/5NK1 b - - 1 27", good=("f3",), bad=("b5", "c5", "Bxd5",), points=(("f3", 75), ("b5", 31), ("c5", 27), ("Bxd5", 27),), where="lichess jKUyL"),),
        way="C",
    ),
    KnowItem(
        id="pb-k19",
        type="applies",
        question="Black to move. White has just played h3. Which move does the rule point to?",
        fen="r4r2/pp6/2p1p1kp/2PpP1qn/3PPppR/P2P3P/5QP1/2B1R1K1 b - - 0 31",
        options=(
            Option(text="...g3: the pawn attacks the queen on f2 and blocks the queen's guard of the rook on h4.", right=True, why="Right (engine: 88): one push attacks the queen and cuts off the rook's guard."),
            Option(text="...gxh3: take the pawn that just came.", right=False, why="A pawn capture that attacks nothing: 50 instead of 88."),
            Option(text="...Qe7: step the queen away.", right=False, why="It lets the rook take your g4 pawn with check: 30."),
            Option(text="...dxe4: take on e4.", right=False, why="It lets the rook take your g4 pawn: 19."),
        ),
        checks=(Check(fen="r4r2/pp6/2p1p1kp/2PpP1qn/3PPppR/P2P3P/5QP1/2B1R1K1 b - - 0 31", good=("g3",), bad=("gxh3", "Qe7", "dxe4",), points=(("g3", 88), ("gxh3", 50), ("Qe7", 30), ("dxe4", 19),), where="lichess SfQ8A"),),
        way="C",
    ),
    KnowItem(
        id="pb-k20",
        type="applies",
        question="Your game, Jun 5, 2024. You are Black, move 19. Which move does the rule point to?",
        fen="3r3k/ppp3bp/2np2p1/3QprB1/8/1PNP2P1/P1P4P/R6K b - - 0 19",
        options=(
            Option(text="...e4: the pawn steps off the long diagonal, so your bishop on g7 now attacks the knight on c3.", right=True, why="Right (engine: 55): the push opens a line for your bishop."),
            Option(text="...Rxg5: take the bishop at once.", right=False, why="It takes a bishop, but your e5 pawn still shuts the bishop on g7 out, and after White's Rf1 you are worse: 27."),
            Option(text="...Rdf8: double your rooks on the f-file.", right=False, why="A quiet move that opens nothing: 22."),
            Option(text="...Rf2: the move you played, the rook goes to the second rank.", right=False, why="It lets White take your rook on d8 with Bxd8: 13."),
        ),
        checks=(Check(fen="3r3k/ppp3bp/2np2p1/3QprB1/8/1PNP2P1/P1P4P/R6K b - - 0 19", good=("e4",), bad=("Rxg5", "Rdf8", "Rf2",), points=(("e4", 55), ("Rxg5", 27), ("Rdf8", 22), ("Rf2", 13),), where="game 111352874215"),),
        way="B",
    ),
    KnowItem(
        id="pb-k21",
        type="applies",
        question="Your game, Feb 19, 2023. You are White, move 6. Which pawn move does the rule point to?",
        fen="r1bqk2r/pppp1ppp/2nb1n2/8/2NPp3/8/PPPNPPPP/R1BQKB1R w KQkq - 6 6",
        options=(
            Option(text="d5: the pawn attacks the knight on c6.", right=True, why="Right (engine: 62): the push attacks a piece, and the knight must move."),
            Option(text="a3: stop ...Bb4.", right=False, why="It attacks nothing and opens nothing: 49."),
            Option(text="g3: prepare Bg2.", right=False, why="A setup move that attacks nothing: 48."),
            Option(text="f3: attack the pawn on e4.", right=False, why="It attacks only a pawn, and after fxe4 Black takes your d4 pawn back with the knight: 48. The rule asks for an attack on a piece."),
        ),
        checks=(Check(fen="r1bqk2r/pppp1ppp/2nb1n2/8/2NPp3/8/PPPNPPPP/R1BQKB1R w KQkq - 6 6", good=("d5",), bad=("a3", "g3", "f3",), points=(("d5", 62), ("a3", 49), ("g3", 48), ("f3", 48),), where="game 70537484825"),),
        way="B",
    ),
    KnowItem(
        id="pb-k22",
        type="applies",
        question="White to move. Black has just played ...c6. Which move does the rule point to?",
        fen="2r2rk1/4npp1/p1pqpn1p/1p1p4/1P1PP3/P1N2B2/2P1QPPP/3R1RK1 w - - 0 17",
        options=(
            Option(text="e5: the pawn attacks the queen on d6 and the knight on f6.", right=True, why="Right (engine: 83): a pawn fork of the queen and a knight."),
            Option(text="g3: make room for your king.", right=False, why="It attacks nothing, and Black takes on e4: 49."),
            Option(text="h4: start an attack on the king.", right=False, why="It attacks nothing, and Black takes on e4: 49."),
            Option(text="Rd3: lift the rook.", right=False, why="A quiet piece move, and Black takes on e4: 50."),
        ),
        checks=(Check(fen="2r2rk1/4npp1/p1pqpn1p/1p1p4/1P1PP3/P1N2B2/2P1QPPP/3R1RK1 w - - 0 17", good=("e5",), bad=("g3", "h4", "Rd3",), points=(("e5", 83), ("g3", 49), ("h4", 49), ("Rd3", 50),), where="lichess VFzHg"),),
        way="A",
    ),
    KnowItem(
        id="pb-k23",
        type="applies",
        question="Your game, Dec 3, 2023. You are Black, move 4. White's bishop on c4 and knight on g5 both aim at f7. Which move does the rule point to?",
        fen="rnbqk1nr/ppp1ppbp/3p2p1/6N1/2B1P3/8/PPPP1PPP/RNBQK2R b KQkq - 3 4",
        options=(
            Option(text="...e6: a pawn blocks the bishop's diagonal to f7.", right=True, why="Right (engine: 51): a pawn push that blocks a line aimed at you."),
            Option(text="...Be6: block with the bishop.", right=False, why="The bishop on e6 can be taken: Bxe6 fxe6 Nxe6 wins a pawn and hits your queen: 24."),
            Option(text="...Qd7: bring the queen over.", right=False, why="Your e7 pawn is in the way, so the queen does not guard f7, and Bxf7+ follows: 22."),
            Option(text="...f5: attack the pawn on e4.", right=False, why="The f7 pawn leaves, and Nf7 attacks your queen and your rook: 25."),
        ),
        checks=(Check(fen="rnbqk1nr/ppp1ppbp/3p2p1/6N1/2B1P3/8/PPPP1PPP/RNBQK2R b KQkq - 3 4", good=("e6",), bad=("Be6", "Qd7", "f5",), points=(("e6", 51), ("Be6", 24), ("Qd7", 22), ("f5", 25),), where="game 94185099964"),),
        way="B",
    ),
    KnowItem(
        id="pb-k24",
        type="applies",
        question="White to move. Black has just played ...a6. Which move does the rule point to?",
        fen="r2q1rk1/1ppbb1pp/p4n2/3Ppp2/2B5/2N5/PPP2PPP/R1BQ1RK1 w - - 0 14",
        options=(
            Option(text="d6+: the pawn steps off the bishop's diagonal, so it is check, and the pawn attacks the bishop on e7.", right=True, why="Right (engine: 78): the push opens a line for your bishop and attacks a piece at once."),
            Option(text="Ne4: attack the knight on f6.", right=False, why="It gives Black time to trade the knight off: 41."),
            Option(text="a4: stop ...b5.", right=False, why="It attacks nothing and opens nothing: 38."),
            Option(text="h3: make room for your king.", right=False, why="It attacks nothing and opens nothing: 36."),
        ),
        checks=(Check(fen="r2q1rk1/1ppbb1pp/p4n2/3Ppp2/2B5/2N5/PPP2PPP/R1BQ1RK1 w - - 0 14", good=("d6+",), bad=("Ne4", "a4", "h3",), points=(("d6+", 78), ("Ne4", 41), ("a4", 38), ("h3", 36),), where="lichess mycLw"),),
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
    # d20: g5 loses 99 for Black (best Rh1#, 100 -> 0).
    #   33. Nf5+ Kh8 34. Rd8#; owner moves are the engine's best, replies best; proof: checkmate on owner move 2.
    ExplainItem(
        id="pb-e01",
        fen_before="8/1p2Npkp/3R2p1/8/8/8/r6r/4RK2 b - - 5 32",
        bad_uci="g6g5",
        line=("e7f5", "g7h8", "d6d8"),
        goal=Goal(kind="mate", moves=2),
        max_moves=3,
        source="own:https://www.chess.com/game/live/171842732632",
        side_note="You play White here: your opponent's side in your game of Jul 20, 2026.",
    ),
    # d20: f5 loses 25 for Black (best Ne6, 38 -> 13).
    #   16. Qxg5 Kh7; owner moves are the engine's best, replies best; proof: +3 on the board after owner move 1 and the reply.
    ExplainItem(
        id="pb-e03",
        fen_before="rn2r1k1/ppp2pb1/3p2p1/6n1/N2p2Q1/8/PPP2PPP/R4RK1 b - - 1 15",
        bad_uci="f7f5",
        line=("g4g5", "g8h7"),
        goal=Goal(kind="material", points=3),
        max_moves=2,
        source="own:https://www.chess.com/game/live/122517942756",
        side_note="You play White here: your opponent's side in your game of Jan 30, 2025.",
    ),
    # d20: g5 loses 40 for Black (best Bc8, 47 -> 6).
    #   24. f6+ Qxf6 25. Rxf6 Kxf6; owner moves are the engine's best, replies best; proof: +3 on the board after owner move 2 and the reply.
    ExplainItem(
        id="pb-e04",
        fen_before="4rr2/1b3pk1/pp1q2pp/3p1P2/8/2PB3Q/PP4PP/R4R1K b - - 0 23",
        bad_uci="g6g5",
        line=("f5f6", "d6f6", "f1f6", "g7f6"),
        goal=Goal(kind="material", points=3),
        max_moves=3,
        source="lichess:bwLx9",
        side_note="You play White here. The position is from a Lichess game (puzzle bwLx9).",
    ),
    # d20: c5 loses 56 for White (best h6, 76 -> 20).
    #   31... b4+ 32. Ke1 bxc3 33. Rb4; owner moves are the engine's best, replies best; proof: +3 on the board after owner move 2 and the reply.
    ExplainItem(
        id="pb-e05",
        fen_before="1r3rk1/p2p2pp/b2Npp2/1p5P/2P3R1/P1B1PB2/5PP1/5K2 w - - 0 31",
        bad_uci="c4c5",
        line=("b5b4", "f1e1", "b4c3", "g4b4"),
        goal=Goal(kind="material", points=3),
        max_moves=3,
        source="lichess:FuujN",
        side_note="You play Black here. The position is from a Lichess game (puzzle FuujN).",
    ),
    # d20: h5 loses 59 for Black (best fxg5, 64 -> 5).
    #   21. g6+ Qxg6+ 22. fxg6+ Kxg6 23. Qxd7 f5; owner moves are the engine's best, replies best; proof: +10 on the board after owner move 3 and the reply.
    ExplainItem(
        id="pb-e07",
        fen_before="r3qrn1/3bp1bk/p1pp1p1p/2p2PP1/4PB2/3P1N1Q/PPP4P/R4RK1 b - - 0 20",
        bad_uci="h6h5",
        line=("g5g6", "e8g6", "f5g6", "h7g6", "h3d7", "f6f5"),
        goal=Goal(kind="material", points=10),
        max_moves=4,
        source="lichess:0lrV2",
        side_note="You play White here. The position is from a Lichess game (puzzle 0lrV2).",
    ),
    # d20: b5 loses 41 for Black (best Bd6, 52 -> 11).
    #   26. d6+ bxc4 27. dxc7 Rxc7; owner moves are the engine's best, replies best; proof: +5 on the board after owner move 2 and the reply.
    ExplainItem(
        id="pb-e10",
        fen_before="2r1rbk1/2q5/pp4p1/2nPppB1/2B5/8/PP3QPP/4RR1K b - - 2 25",
        bad_uci="b6b5",
        line=("d5d6", "b5c4", "d6c7", "c8c7"),
        goal=Goal(kind="material", points=5),
        max_moves=3,
        source="lichess:SlIeA",
        side_note="You play White here. The position is from a Lichess game (puzzle SlIeA).",
    ),
    # d20: e4 loses 54 for White (best Ne4, 71 -> 17).
    #   34... c4+ 35. Kxc4 Bf7+ 36. Nd5 Bxg8 37. Bf3; owner moves are the engine's best, replies best; proof: +4 on the board after owner move 3 and the reply.
    ExplainItem(
        id="pb-e11",
        fen_before="6R1/p2k2p1/1b4b1/1Np3P1/7p/2NKP2P/Pr6/7B w - - 6 34",
        bad_uci="e3e4",
        line=("c5c4", "d3c4", "g6f7", "c3d5", "f7g8", "h1f3"),
        goal=Goal(kind="material", points=4),
        max_moves=4,
        source="lichess:QY9Ex",
        side_note="You play Black here. The position is from a Lichess game (puzzle QY9Ex).",
    ),
    # d20: fxe5 loses 38 for White (best Kf1, 50 -> 12).
    #   15... d3+ 16. Kf1 dxe2+ 17. Kxe2; owner moves are the engine's best, replies best; proof: +2 on the board after owner move 2 and the reply.
    ExplainItem(
        id="pb-e15",
        fen_before="r1b1k2r/1p3ppp/p7/2b1p3/2PpPP2/P7/1P2B1PP/R1BR2K1 w kq - 1 15",
        bad_uci="f4e5",
        line=("d4d3", "g1f1", "d3e2", "f1e2"),
        goal=Goal(kind="material", points=2),
        max_moves=3,
        source="lichess:d97iy",
        side_note="You play Black here. The position is from a Lichess game (puzzle d97iy).",
    ),
    # d20: cxd5 loses 50 for White (best Bf6, 60 -> 10).
    #   19... c4+ 20. Kh1 cxb3 21. f5; owner moves are the engine's best, replies best; proof: +9 on the board after owner move 2 and the reply.
    ExplainItem(
        id="pb-e16",
        fen_before="1k2rb1r/pp1b3p/1q2p3/1NppP1B1/P1P2P2/1Q6/1P2B1PP/5RK1 w - - 1 19",
        bad_uci="c4d5",
        line=("c5c4", "g1h1", "c4b3", "f4f5"),
        goal=Goal(kind="material", points=9),
        max_moves=3,
        source="lichess:8fSOi",
        side_note="You play Black here. The position is from a Lichess game (puzzle 8fSOi).",
    ),
    # d20: Nf3 loses 38 for White (best Nf5, 54 -> 17).
    #   14... e4 15. Bxe4 Qxe4 16. Nd4; owner moves are the engine's best, replies best; proof: +2 on the board after owner move 2 and the reply.
    ExplainItem(
        id="pb-e18",
        fen_before="rnbr2k1/pp2qpp1/7p/4p3/3N4/2QBP3/PP3PPP/R4RK1 w - - 0 14",
        bad_uci="d4f3",
        line=("e5e4", "d3e4", "e7e4", "f3d4"),
        goal=Goal(kind="material", points=2),
        max_moves=3,
        source="lichess:y0KJ8",
        side_note="You play Black here: a position from a Lichess puzzle.",
    ),
    # d20: Nxc4 loses 36 for White (best e5, 59 -> 23).
    #   16... bxc4 17. Rxb8 Nxb8 18. Qa4; owner moves are the engine's best, replies best; proof: +3 on the board after owner move 2 and the reply.
    ExplainItem(
        id="pb-e19",
        fen_before="1rb2rk1/p2nqppp/4p3/1p6/2pPP3/2P1N1P1/P4PBP/1R1Q1RK1 w - - 0 16",
        bad_uci="e3c4",
        line=("b5c4", "b1b8", "d7b8", "d1a4"),
        goal=Goal(kind="material", points=3),
        max_moves=3,
        source="lichess:texi5",
        side_note="You play Black here: a position from a Lichess puzzle.",
    ),
    # d20: Nxf3+ loses 42 for Black (best Qc7, 70 -> 29).
    #   16. gxf3 Qc7 17. fxg4 a6; owner moves are the engine's best, replies best; proof: +6 on the board after owner move 2 and the reply.
    ExplainItem(
        id="pb-e20",
        fen_before="r5nr/pp2ppkp/6p1/1BqRn3/4P1b1/2N2N2/PP2Q1PP/4K2R b K - 11 15",
        bad_uci="e5f3",
        line=("g2f3", "c5c7", "f3g4", "a7a6"),
        goal=Goal(kind="material", points=6),
        max_moves=3,
        source="lichess:F2KT8",
        side_note="You play White here: a position from a Lichess puzzle.",
    ),
    # d20: O-O loses 39 for White (best d3, 61 -> 22).
    #   12... d3+ 13. Kh1 dxe2 14. Qxe2; owner moves are the engine's best, replies best; proof: +2 on the board after owner move 2 and the reply.
    ExplainItem(
        id="pb-e21",
        fen_before="r1bqr3/ppp2kpp/1bn5/8/3pN3/5P2/PPPPN1PP/R1BQK2R w KQ - 3 12",
        bad_uci="e1g1",
        line=("d4d3", "g1h1", "d3e2", "d1e2"),
        goal=Goal(kind="material", points=2),
        max_moves=3,
        source="lichess:CwE1P",
        side_note="You play Black here: a position from a Lichess puzzle.",
    ),
    # d20: Rxe4 loses 65 for White (best Qxe4, 84 -> 19).
    #   23... d3 24. Qc3 Qxe4 25. f3; owner moves are the engine's best, replies best; proof: +5 on the board after owner move 2 and the reply.
    ExplainItem(
        id="pb-e22",
        fen_before="3r1rk1/p4pp1/1p2q2p/8/1PPpn3/P5B1/2Q2PPP/3RR1K1 w - - 0 23",
        bad_uci="e1e4",
        line=("d4d3", "c2c3", "e6e4", "f2f3"),
        goal=Goal(kind="material", points=5),
        max_moves=3,
        source="lichess:50dOP",
        side_note="You play Black here: a position from a Lichess puzzle.",
    ),
    # d20: Rxe4 loses 38 for White (best Bxe4, 65 -> 27).
    #   18... dxe4 19. Nxd7+ Qxd7 20. d5; owner moves are the engine's best, replies best; proof: +5 on the board after owner move 2 and the reply.
    ExplainItem(
        id="pb-e23",
        fen_before="r3rk2/pbqn1pp1/1p1bp2p/3pN3/3PnP2/1P1B1NQR/PBP3PP/4R1K1 w - - 6 18",
        bad_uci="e1e4",
        line=("d5e4", "e5d7", "c7d7", "d4d5"),
        goal=Goal(kind="material", points=5),
        max_moves=3,
        source="lichess:6Rwqc",
        side_note="You play Black here: a position from a Lichess puzzle.",
    ),
    # d20: Nd5 loses 57 for White (best Qg3, 69 -> 12).
    #   17... exd5 18. Rxe7 Bxg4 19. Rxe8+ Rxe8 20. f3; owner moves are the engine's best, replies best; proof: +3 on the board after owner move 3 and the reply.
    ExplainItem(
        id="pb-e24",
        fen_before="r1b1r1k1/ppp1q2p/4pbpB/8/1P4Q1/2N5/P1P2PPP/3RR1K1 w - - 2 17",
        bad_uci="c3d5",
        line=("e6d5", "e1e7", "c8g4", "e7e8", "a8e8", "f2f3"),
        goal=Goal(kind="material", points=3),
        max_moves=4,
        source="lichess:6ayTA",
        side_note="You play Black here: a position from a Lichess puzzle.",
    ),
    # d20: exd5 loses 31 for Black (best Rxd5, 49 -> 19).
    #   25. h3 Qh5 26. g4 Qxh3 27. gxf5 Bh5; owner moves are the engine's best, replies best; proof: +4 on the board after owner move 3 and the reply.
    ExplainItem(
        id="pb-e25",
        fen_before="4b1k1/pp6/2p1p3/3P1rp1/3Pp1q1/1P2BrP1/P4PQP/R3R1K1 b - - 0 24",
        bad_uci="e6d5",
        line=("h2h3", "g4h5", "g3g4", "h5h3", "g4f5", "e8h5"),
        goal=Goal(kind="material", points=4),
        max_moves=4,
        source="lichess:6Glda",
        side_note="You play White here: a position from a Lichess puzzle.",
    ),
    # d20: Qxd4 loses 51 for White (best Qc2, 66 -> 15).
    #   28... exd4 29. Rxe8+ Bxe8 30. Bg3; owner moves are the engine's best, replies best; proof: +9 on the board after owner move 2 and the reply.
    ExplainItem(
        id="pb-e26",
        fen_before="4r2k/R5pp/2b2q2/4p3/3r4/7P/1P1Q1PPB/4R1K1 w - - 0 28",
        bad_uci="d2d4",
        line=("e5d4", "e1e8", "c6e8", "h2g3"),
        goal=Goal(kind="material", points=9),
        max_moves=3,
        source="lichess:8r5tl",
        side_note="You play Black here: a position from a Lichess puzzle.",
    ),
    # d20: Bg2+ loses 70 for White (best b5+, 91 -> 21).
    #   26... f3+ 27. Ke1 fxg2 28. Rh2; owner moves are the engine's best, replies best; proof: +3 on the board after owner move 2 and the reply.
    ExplainItem(
        id="pb-e27",
        fen_before="2r4r/1p2Rp1p/p1kP2pP/6q1/1P1Q1pb1/8/P2K4/5BNR w - - 4 26",
        bad_uci="f1g2",
        line=("f4f3", "d2e1", "f3g2", "h1h2"),
        goal=Goal(kind="material", points=3),
        max_moves=3,
        source="lichess:dRftj",
        side_note="You play Black here: a position from a Lichess puzzle.",
    ),
    # d20: Nxg5 loses 44 for Black (best g6, 70 -> 26).
    #   22. fxg7+ Kxg7 23. Qf6+ Kg8 24. Qxg5+ Kf7; owner moves are the engine's best, replies best; proof: +3 on the board after owner move 3 and the reply.
    ExplainItem(
        id="pb-e28",
        fen_before="r4k1r/ppp2npp/1bbp1P2/4n1B1/3pN1P1/8/PPP4P/R3RQ1K b - - 0 21",
        bad_uci="f7g5",
        line=("f6g7", "f8g7", "f1f6", "g7g8", "f6g5", "g8f7"),
        goal=Goal(kind="material", points=3),
        max_moves=4,
        source="lichess:fflHn",
        side_note="You play White here: a position from a Lichess puzzle.",
    ),
    # d20: Bxf4 loses 32 for Black (best Nf6, 43 -> 11).
    #   18. d6+ Kh8 19. dxc7 Nf6; owner moves are the engine's best, replies best; proof: +9 on the board after owner move 2 and the reply.
    ExplainItem(
        id="pb-e29",
        fen_before="r4rk1/p1qn2pp/1p1b4/2pP1p1b/5B2/1B3N1P/PP3PP1/R2QR1K1 b - - 1 17",
        bad_uci="d6f4",
        line=("d5d6", "g8h8", "d6c7", "d7f6"),
        goal=Goal(kind="material", points=9),
        max_moves=3,
        source="lichess:JARAf",
        side_note="You play White here: a position from a Lichess puzzle.",
    ),
)

IDEA = Idea(
    key="pawn_breaks",
    number=7,
    title="Pawn breaks",
    rule=RULE,
    why=WHY,
    applies=APPLIES,
    not_applies=NOT_APPLIES,
    lessons=LESSONS,
    know=KNOW,
    explain=EXPLAIN,
    spot_file="pawn_breaks.json",
    habit="Before every pawn move, ask what it stops guarding and what line it opens.",
    review=REVIEWS["pawn_breaks"],
)
