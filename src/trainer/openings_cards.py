"""The opening reply cards and the Pirc checklist: fixed data, checked before it ships.

Every rule, plan, idea and trap line is a Claim: plain text plus the evidence behind it.
An "engine" claim carries the positions (Check) it rests on, with the moves it compares;
tests/test_openings_cards.py searches each of them again, so the app never shows a claim
that fails its check. The records ("Your record: ...") are not stored here: they are
worked out from the games (see openings.record).

Where each line came from is in the evidence label; the sheet prints the label in small type:
  engine    Stockfish, with the position, the moves and the win-chance points
  measured  counted from the player's saved games
  source    a named opening reference (none yet: the opening-book check is still to do)
  owner     the player's own statement
  coach     a reading that is not proven; the page shows it as advice, never as fact
"""

from dataclasses import dataclass

CHECKED_ON = "2026-12-20"  # when the engine numbers below were measured
ENGINE_NOTE = "Stockfish 16, depth 20"  # the depth of the numbers in Check.points
CARD_SIDES = ("white", "black")

LABELS = {
    "engine": "engine check",
    "measured": "measured in your games",
    "source": "opening reference",
    "owner": "your own statement",
    "coach": "coach's advice, not proven",
}


@dataclass(frozen=True)
class Check:
    """A position the engine compared moves in. Moves are SAN, from the side to move.

    good: moves within PASS_TOLERANCE of the best move. bad: moves at least MISTAKE
    below it. points: win chance times 100 at depth 20 when the card was written.
    where: "line" for a normal opening line, or the Chess.com game the position is from.
    """

    fen: str
    good: tuple[str, ...]
    bad: tuple[str, ...] = ()
    points: tuple[tuple[str, int], ...] = ()
    where: str = "line"


@dataclass(frozen=True)
class Claim:
    text: str
    label: str  # a key of LABELS
    checks: tuple[Check, ...] = ()  # engine claims only
    more: bool = False  # detail the printed sheet leaves out, so that it fits two pages


@dataclass(frozen=True)
class Card:
    key: str
    side: str  # white | black: the colour the player has
    title: str
    applies: str  # the trigger, in words
    rule: Claim  # keep or react, as a rule of thumb
    plan: tuple[Claim, ...]  # one to three moves, each with a short reason
    idea: Claim
    trap: tuple[Claim, ...]  # the traps to avoid
    notes: tuple[Claim, ...] = ()  # measured facts that do not fit above


@dataclass(frozen=True)
class Checklist:
    key: str
    side: str
    title: str
    applies: str
    items: tuple[Claim, ...]  # the three questions, each followed by its examples (more=True)


def questions(checklist: Checklist) -> list[Claim]:
    return [c for c in checklist.items if not c.more]


def claims_of(card: Card) -> list[Claim]:
    return [card.rule, *card.plan, card.idea, *card.trap, *card.notes]


CARDS: dict[str, Card] = {card.key: card for card in (
    Card(
        key="W_Nc6",
        side="white",
        title="Black plays 1...Nc6",
        applies="You are White, 1.d4, and Black's first move is ...Nc6.",
        rule=Claim(
            "Keep your setup, but start with Nf3: at move 2 every setup move is within 5 points of the best move, 2.d5 (Nf3 loses 1, c4 loses 2, g3 loses 4).",
            "engine",
            checks=(
                Check(
                    fen="r1bqkbnr/pppppppp/2n5/8/3P4/8/PPP1PPPP/RNBQKBNR w KQkq - 1 2",
                    good=("d5", "Nf3", "c4", "g3"),
                    points=(("d5", 57), ("Nf3", 56), ("c4", 55), ("g3", 53)),
                    where="your games",
                ),
            ),
        ),
        plan=(
            Claim(
                "Play 2.Nf3. It keeps e5 covered.",
                "engine",
                checks=(
                    Check(
                        fen="r1bqkbnr/pppppppp/2n5/8/3P4/8/PPP1PPPP/RNBQKBNR w KQkq - 1 2",
                        good=("Nf3",),
                        points=(("Nf3", 56),),
                        where="your games",
                    ),
                ),
            ),
            Claim(
                "After 2...d5, play 3.c4, the best move (55 points).",
                "engine",
                checks=(
                    Check(
                        fen="r1bqkbnr/ppp1pppp/2n5/3p4/3P4/5N2/PPP1PPPP/RNBQKB1R w KQkq - 0 3",
                        good=("c4", "e3", "Bf4", "g3"),
                        points=(("c4", 55), ("e3", 54), ("Bf4", 54), ("g3", 53)),
                        where="game 68721728945, game 94189103334",
                    ),
                ),
            ),
            Claim(
                "After 2...e5, take or push at once: 3.d5 is best (64) and 3.dxe5 loses 3, while 3.c4 loses 15.",
                "engine",
                checks=(
                    Check(
                        fen="r1bqkbnr/pppp1ppp/2n5/4p3/3P4/5N2/PPP1PPPP/RNBQKB1R w KQkq - 0 3",
                        good=("d5", "dxe5"),
                        bad=("c4",),
                        points=(("d5", 64), ("dxe5", 62), ("c4", 50)),
                        where="game 94091038666, game 67896159545",
                    ),
                ),
            ),
        ),
        idea=Claim(
            "The knight on c6 wants ...e5 to hit d4. Nf3 first keeps e5 covered, and when ...e5 comes anyway, answer it at once with dxe5 or d5.",
            "coach",
        ),
        trap=(
            Claim(
                "After 2.Nf3 e5 3.dxe5 d6 4.c4 dxe5, trade queens with 5.Qxd8+ (49 points). 5.Nxe5 loses 35 to 5...Qxd1+.",
                "engine",
                checks=(
                    Check(
                        fen="r1bqkbnr/ppp2ppp/2n5/4p3/2P5/5N2/PP2PPPP/RNBQKB1R w KQkq - 0 5",
                        good=("Qxd8+",),
                        bad=("Nxe5",),
                        points=(("Qxd8+", 49), ("Nxe5", 14)),
                        where="game 67896159545",
                    ),
                ),
            ),
            Claim(
                "After 2.Bf4 Nxd4, 3.Qxd4 wins a knight (76). 3.e3 loses 42.",
                "engine",
                checks=(
                    Check(
                        fen="r1bqkbnr/pppppppp/8/8/3n1B2/8/PPP1PPPP/RN1QKBNR w KQkq - 0 3",
                        good=("Qxd4",),
                        bad=("e3",),
                        points=(("Qxd4", 76), ("e3", 34)),
                        where="game 68716303041",
                    ),
                ),
                more=True,
            ),
            Claim(
                "If you play 2.c4 first, 2...e5 needs 3.d5, the best move (55).",
                "engine",
                checks=(
                    Check(
                        fen="r1bqkbnr/pppp1ppp/2n5/4p3/2PP4/8/PP2PPPP/RNBQKBNR w KQkq - 0 3",
                        good=("d5",),
                        points=(("d5", 55),),
                        where="line",
                    ),
                ),
                more=True,
            ),
        ),
        notes=(),
    ),
    Card(
        key="W_e5",
        side="white",
        title="Black plays ...e5 early",
        applies="You are White, 1.d4, and Black plays ...e5 within their first three moves, hitting d4.",
        rule=Claim(
            "React: take the pawn. After 1...e5, 2.dxe5 is best (62), while 2.c4 loses 13, 2.Nf3 loses 15 and 2.Bf4 loses 47; after 1...d5 2.c4 e5, 3.dxe5 is best (56) and 3.g3 loses 13.",
            "engine",
            checks=(
                Check(
                    fen="rnbqkbnr/pppp1ppp/8/4p3/3P4/8/PPP1PPPP/RNBQKBNR w KQkq - 0 2",
                    good=("dxe5",),
                    bad=("c4", "Nf3", "Bf4"),
                    points=(("dxe5", 62), ("c4", 49), ("Nf3", 47), ("Bf4", 15)),
                    where="game 67950857343",
                ),
                Check(
                    fen="rnbqkbnr/ppp2ppp/8/3pp3/2PP4/8/PP2PPPP/RNBQKBNR w KQkq - 0 3",
                    good=("dxe5",),
                    bad=("g3",),
                    points=(("dxe5", 56), ("g3", 43)),
                    where="game 170347613054, game 172085364064",
                ),
            ),
        ),
        plan=(
            Claim(
                "Take with dxe5.",
                "engine",
                checks=(
                    Check(
                        fen="rnbqkbnr/pppp1ppp/8/4p3/3P4/8/PPP1PPPP/RNBQKBNR w KQkq - 0 2",
                        good=("dxe5",),
                        points=(("dxe5", 62),),
                        where="game 67950857343",
                    ),
                ),
            ),
            Claim(
                "Then play Nf3. After 2...Nc6 it is best (62), and Bf4 is nearly as good (loses 3).",
                "engine",
                checks=(
                    Check(
                        fen="r1bqkbnr/pppp1ppp/2n5/4P3/8/8/PPP1PPPP/RNBQKBNR w KQkq - 1 3",
                        good=("Nf3", "Bf4"),
                        points=(("Nf3", 62), ("Bf4", 59)),
                        where="game 67950866347",
                    ),
                ),
            ),
            Claim(
                "If Black's queen comes to e7, Bf4 is fine, but know the Englund trap below before you play it.",
                "engine",
                checks=(
                    Check(
                        fen="r1b1kbnr/ppppqppp/2n5/4P3/8/5N2/PPP1PPPP/RNBQKB1R w KQkq - 3 4",
                        good=("Bf4", "Nc3", "Bg5"),
                        points=(("Bf4", 62), ("Nc3", 61), ("Bg5", 62)),
                        where="line",
                    ),
                ),
            ),
        ),
        idea=Claim(
            "...e5 hits d4 and opens lines toward your king and toward a bishop on f4. Take the pawn, then watch b2 and any bishop on f4.",
            "coach",
        ),
        trap=(
            Claim(
                "Englund trap. Board cue: Black queen on e7, your bishop on f4. After 2.dxe5 Nc6 3.Nf3 Qe7 4.Bf4 Qb4+ the check also hits f4 and b2, so only 5.Bd2 holds (64). 5.Nc3 loses 14 (5...Qxf4), and 5.Nbd2, 5.Qd2 and 5.c3 all lose 43 or more.",
                "engine",
                checks=(
                    Check(
                        fen="r1b1kbnr/pppp1ppp/2n5/4P3/1q3B2/5N2/PPP1PPPP/RN1QKB1R w KQkq - 5 5",
                        good=("Bd2",),
                        bad=("Nc3", "Nbd2", "Qd2", "c3"),
                        points=(("Bd2", 64), ("Nc3", 50), ("Nbd2", 21), ("Qd2", 21), ("c3", 20)),
                        where="line",
                    ),
                ),
            ),
            Claim(
                "After 5.Bd2 Qxb2, play 6.Nc3 (67). 6.Bc3 loses 47 to 6...Bb4.",
                "engine",
                checks=(
                    Check(
                        fen="r1b1kbnr/pppp1ppp/2n5/4P3/8/5N2/PqPBPPPP/RN1QKB1R w KQkq - 0 6",
                        good=("Nc3",),
                        bad=("Bc3",),
                        points=(("Nc3", 67), ("Bc3", 20)),
                        where="line",
                    ),
                ),
                more=True,
            ),
            Claim(
                "With your bishop already on f4, ...e5 attacks it. After 1.d4 d5 2.Bf4 Nc6 3.e3 e5, 4.dxe5 is best (59), while 4.Bd3 loses 46 and 4.Nf3 loses 43. After 1.d4 d5 2.Bf4 e5, 3.Bxe5 or 3.dxe5 (61 and 60), and 3.e3 loses 46.",
                "engine",
                checks=(
                    Check(
                        fen="r1bqkbnr/ppp2ppp/2n5/3pp3/3P1B2/4P3/PPP2PPP/RN1QKBNR w KQkq - 0 4",
                        good=("dxe5", "Bxe5"),
                        bad=("Bd3", "Nf3"),
                        points=(("dxe5", 59), ("Bxe5", 57), ("Bd3", 13), ("Nf3", 16)),
                        where="game 67925592787, game 69066161009",
                    ),
                    Check(
                        fen="rnbqkbnr/ppp2ppp/8/3pp3/3P1B2/8/PPP1PPPP/RN1QKBNR w KQkq - 0 3",
                        good=("Bxe5", "dxe5"),
                        bad=("e3",),
                        points=(("Bxe5", 61), ("dxe5", 60), ("e3", 15)),
                        where="game 70019593543, game 94141633652",
                    ),
                ),
                more=True,
            ),
            Claim(
                "Budapest. After 1.d4 Nf6 2.c4 e5, take: 3.dxe5 is best (56). After 3...Ng4 4.Nf3 Nc6 5.Bf4 Bb4+, block with a minor piece: 6.Nc3, 6.Nbd2 or 6.Bd2 (54, 53 and 53), and 6.Qd2 loses 43. The same rule holds after 1.d4 Nf6 2.c4 g6 3.g3 e5: 4.dxe5 is best (64).",
                "engine",
                checks=(
                    Check(
                        fen="rnbqkb1r/pppp1ppp/5n2/4p3/2PP4/8/PP2PPPP/RNBQKBNR w KQkq - 0 3",
                        good=("dxe5",),
                        points=(("dxe5", 56),),
                        where="line",
                    ),
                    Check(
                        fen="r1bqk2r/pppp1ppp/2n5/4P3/1bP2Bn1/5N2/PP2PPPP/RN1QKB1R w KQkq - 5 6",
                        good=("Nc3", "Nbd2", "Bd2"),
                        bad=("Qd2",),
                        points=(("Nc3", 54), ("Nbd2", 53), ("Bd2", 53), ("Qd2", 11)),
                        where="line",
                    ),
                    Check(
                        fen="rnbqkb1r/pppp1p1p/5np1/4p3/2PP4/6P1/PP2PP1P/RNBQKBNR w KQkq - 0 4",
                        good=("dxe5",),
                        points=(("dxe5", 64),),
                        where="line",
                    ),
                ),
                more=True,
            ),
            Claim(
                "A knight on d4. After 1.d4 e5 2.c4 Bb4+ 3.Nc3 Bf8 4.Nf3 Qf6 5.g3 Nc6 6.Bg2 Nxd4, 7.Nxd4 wins a piece (70) and 7.e3 loses 27.",
                "engine",
                checks=(
                    Check(
                        fen="r1b1kbnr/pppp1ppp/5q2/4p3/2Pn4/2N2NP1/PP2PPBP/R1BQK2R w KQkq - 0 7",
                        good=("Nxd4",),
                        bad=("e3",),
                        points=(("Nxd4", 70), ("e3", 43)),
                        where="game 70540918013",
                    ),
                ),
                more=True,
            ),
        ),
        notes=(),
    ),
    Card(
        key="W_Bg4",
        side="white",
        title="A bishop on g4 (watching your knight on f3)",
        applies="You are White, 1.d4, and Black plays ...Bg4 within their first ten moves while your knight stands on f3.",
        rule=Claim(
            "Keep your setup, because the bishop does not break it: after 1.d4 d5 2.Nf3 Bg4, 3.c4 loses less than 1 point and 3.Ne5 is best, and after 1.d4 d6 2.Nf3 Nf6 3.g3 Bg4, 4.Bg2 is best.",
            "engine",
            checks=(
                Check(
                    fen="rn1qkbnr/ppp1pppp/8/3p4/3P2b1/5N2/PPP1PPPP/RNBQKB1R w KQkq - 2 3",
                    good=("c4", "Ne5"),
                    points=(("c4", 56), ("Ne5", 56)),
                    where="game 67897924185",
                ),
                Check(
                    fen="rn1qkb1r/ppp1pppp/3p1n2/8/3P2b1/5NP1/PPP1PP1P/RNBQKB1R w KQkq - 1 4",
                    good=("Bg2", "c4"),
                    points=(("Bg2", 55), ("c4", 55)),
                    where="game 94155212964",
                ),
            ),
        ),
        plan=(
            Claim(
                "Play Bg2 and O-O, as usual. Bg2 is the engine's first choice in the ...d6/...Nf6 line and in the ...dxc4/...c5 line.",
                "engine",
                checks=(
                    Check(
                        fen="rn1qkb1r/ppp1pppp/3p1n2/8/3P2b1/5NP1/PPP1PP1P/RNBQKB1R w KQkq - 1 4",
                        good=("Bg2",),
                        points=(("Bg2", 55),),
                        where="game 94155212964",
                    ),
                    Check(
                        fen="rn1qkbnr/pp2pppp/8/2p5/2pP2b1/5NP1/PP2PP1P/RNBQKB1R w KQkq - 2 5",
                        good=("Bg2",),
                        points=(("Bg2", 61),),
                        where="game 171803247198",
                    ),
                ),
            ),
            Claim(
                "Ne5 hits the bishop when the knight is safe there. It is best in the two tested positions with ...d5 and the knight on f3.",
                "engine",
                checks=(
                    Check(
                        fen="rn1qkbnr/ppp1pppp/8/3p4/3P2b1/5N2/PPP1PPPP/RNBQKB1R w KQkq - 2 3",
                        good=("Ne5",),
                        points=(("Ne5", 56),),
                        where="game 67897924185",
                    ),
                    Check(
                        fen="r2qkb1r/ppp1pppp/2n2n2/3p4/2PP2b1/5NP1/PP2PP1P/RNBQKB1R w KQkq - 1 5",
                        good=("Ne5",),
                        points=(("Ne5", 58),),
                        where="game 94189103334",
                    ),
                ),
            ),
            Claim(
                "h3 asks the bishop to decide. After 1.d4 d6 2.c4 Bg4, 3.h3 is best (59), and Nc3, g3 and Nf3 are all within 2.",
                "engine",
                checks=(
                    Check(
                        fen="rn1qkbnr/ppp1pppp/3p4/8/2PP2b1/8/PP2PPPP/RNBQKBNR w KQkq - 1 3",
                        good=("h3", "Nc3", "g3", "Nf3"),
                        points=(("h3", 59), ("Nc3", 58), ("g3", 58), ("Nf3", 57)),
                        where="game 172728068462",
                    ),
                ),
            ),
        ),
        idea=Claim(
            "The knight on f3 guards d4 and e5. While the bishop watches it, count d4's defenders as if the knight were gone before you push a centre pawn.",
            "coach",
        ),
        trap=(
            Claim(
                "e4 into the pin. After 1.d4 Nc6 2.Nf3 d5 3.c4 Nf6 4.g3 Bg4, 5.e4 loses 47 (5...dxe4, and the knight on f3 falls). 5.Ne5 is best (58).",
                "engine",
                checks=(
                    Check(
                        fen="r2qkb1r/ppp1pppp/2n2n2/3p4/2PP2b1/5NP1/PP2PP1P/RNBQKB1R w KQkq - 1 5",
                        good=("Ne5",),
                        bad=("e4",),
                        points=(("Ne5", 58), ("e4", 12)),
                        where="game 94189103334",
                    ),
                ),
            ),
            Claim(
                "The pin is not real while e2 stands. Board cue: your e2 pawn is still at home and Black's knight takes on d4. Nxd4 wins a knight (90), because the bishop on g4 cannot reach d1 through e2. 9.e3 loses 50.",
                "engine",
                checks=(
                    Check(
                        fen="r2qkb1r/ppp1pppp/5n2/8/2Nn2b1/5NP1/PP2PPBP/R1BQ1RK1 w kq - 0 9",
                        good=("Nxd4",),
                        bad=("e3",),
                        points=(("Nxd4", 90), ("e3", 40)),
                        where="game 94192218578",
                    ),
                ),
                more=True,
            ),
        ),
        notes=(),
    ),
    Card(
        key="W_e6",
        side="white",
        title="Black plays 1...e6",
        applies="You are White, 1.d4, and Black's first move is ...e6.",
        rule=Claim(
            "Keep your setup: at move 2, c4 loses 1, Nf3 loses 1 and g3 loses 2, and the engine's top moves, Nc3 and e4, are only 1 point better.",
            "engine",
            checks=(
                Check(
                    fen="rnbqkbnr/pppp1ppp/4p3/8/3P4/8/PPP1PPPP/RNBQKBNR w KQkq - 0 2",
                    good=("c4", "Nf3", "g3", "Nc3", "e4"),
                    points=(("c4", 53), ("Nf3", 53), ("g3", 52), ("Nc3", 54), ("e4", 54)),
                    where="game 18 games",
                ),
            ),
        ),
        plan=(
            Claim(
                "Play c4 and Nf3 (or Nc3).",
                "engine",
                checks=(
                    Check(
                        fen="rnbqkbnr/pppp1ppp/4p3/8/3P4/8/PPP1PPPP/RNBQKBNR w KQkq - 0 2",
                        good=("c4", "Nf3", "Nc3"),
                        points=(("c4", 53), ("Nf3", 53), ("Nc3", 54)),
                        where="game 18 games",
                    ),
                ),
            ),
            Claim(
                "Against an early queen, develop a knight with tempo. After 2.c4 Qh4, 3.Nf3 is best (61), and after 2.c4 Qf6, 3.Nc3 or 3.Nf3 (60 and 59).",
                "engine",
                checks=(
                    Check(
                        fen="rnb1kbnr/pppp1ppp/4p3/8/2PP3q/8/PP2PPPP/RNBQKBNR w KQkq - 1 3",
                        good=("Nf3", "Nc3"),
                        points=(("Nf3", 61), ("Nc3", 60)),
                        where="game 122489578942, game 171842226756",
                    ),
                    Check(
                        fen="rnb1kbnr/pppp1ppp/4pq2/8/2PP4/8/PP2PPPP/RNBQKBNR w KQkq - 1 3",
                        good=("Nc3", "Nf3"),
                        points=(("Nc3", 60), ("Nf3", 59)),
                        where="game 122401029178, game 171851243416, game 172131592982",
                    ),
                ),
            ),
            Claim(
                "Against ...Bb4+, block with Bd2 and never with the queen. After 2.c4 Bb4+ Bd2 is best (54) and Qd2 loses 43; after 1.d4 d5 2.c4 e6 3.Nf3 Nf6 4.g3 dxc4 5.Bg2 Bb4+ it is best too (53), so do not chase the c4 pawn first.",
                "engine",
                checks=(
                    Check(
                        fen="rnbqk1nr/pppp1ppp/4p3/8/1bPP4/8/PP2PPPP/RNBQKBNR w KQkq - 1 3",
                        good=("Bd2",),
                        bad=("Qd2",),
                        points=(("Bd2", 54), ("Qd2", 11)),
                        where="line",
                    ),
                    Check(
                        fen="rnbqk2r/ppp2ppp/4pn2/8/1bpP4/5NP1/PP2PPBP/RNBQK2R w KQkq - 2 6",
                        good=("Bd2",),
                        points=(("Bd2", 53),),
                        where="line",
                    ),
                ),
            ),
        ),
        idea=Claim(
            "Against ...e6 your setup is right. The danger is Black's queen and the check on b4. After each queen move, ask what it attacks now: d4, b2, h2.",
            "coach",
        ),
        trap=(
            Claim(
                "The bishop left on b4. After 2.c4 Qh4 3.g3 Qg4 4.Bg2 Bb4+ 5.Bd2 Qxd4, take the bishop with 6.Bxb4 (79). 6.Nf3 loses 42.",
                "engine",
                checks=(
                    Check(
                        fen="rnb1k1nr/pppp1ppp/4p3/8/1bPq4/6P1/PP1BPPBP/RN1QK1NR w KQkq - 0 6",
                        good=("Bxb4",),
                        bad=("Nf3",),
                        points=(("Bxb4", 79), ("Nf3", 37)),
                        where="game 171842226756",
                    ),
                ),
            ),
            Claim(
                "The h2 pawn. With Black's queen on h6 and a knight on g4, 9.h3 is best (88). 9.f4 allows 9...Qxh2#, and 9.e3 allows it too.",
                "engine",
                checks=(
                    Check(
                        fen="rnb1kb1r/pppp1p1p/7q/6p1/2PN2n1/2N3P1/PP2PPBP/R1BQ1RK1 w kq - 2 9",
                        good=("h3",),
                        bad=("f4", "e3"),
                        points=(("h3", 88), ("f4", 0), ("e3", 0)),
                        where="game 171851243416",
                    ),
                ),
                more=True,
            ),
            Claim(
                "The queen in front of d4. After 7...Bb4 with a knight on g4, 8.Nbd2 or 8.Bd2 holds (60). 8.Qc2 loses 36 (8...Nxd4).",
                "engine",
                checks=(
                    Check(
                        fen="r2qk2r/pppb1ppp/2n1p3/3p4/1bPP2n1/5NP1/PP2PPBP/RNBQR1K1 w kq - 6 8",
                        good=("Nbd2", "Bd2"),
                        bad=("Qc2",),
                        points=(("Nbd2", 60), ("Bd2", 60), ("Qc2", 24)),
                        where="game 122517409794",
                    ),
                ),
                more=True,
            ),
        ),
        notes=(),
    ),
    Card(
        key="B_queen",
        side="black",
        title="An early White queen (Qh5 or Qf3)",
        applies="You are Black, 1.e4, and White's queen goes to f3 or h5 within White's first six moves.",
        rule=Claim(
            "Usually keep your setup, with ...Nf6 first: after 2.Qh5, 2...Nf6 is best (54) and 2...g6 loses 1, and after 2.Qf3, ...g6 and ...Nf6 are both within 1.",
            "engine",
            checks=(
                Check(
                    fen="rnbqkbnr/ppp1pppp/3p4/7Q/4P3/8/PPPP1PPP/RNB1KBNR b KQkq - 1 2",
                    good=("Nf6", "g6"),
                    points=(("Nf6", 54), ("g6", 53)),
                    where="game 72600239795",
                ),
                Check(
                    fen="rnbqkbnr/ppp1pppp/3p4/8/4P3/5Q2/PPPP1PPP/RNB1KBNR b KQkq - 1 2",
                    good=("g6", "Nf6"),
                    points=(("g6", 52), ("Nf6", 52)),
                    where="game 94154418734, game 172085450898, game 172314045896",
                ),
            ),
        ),
        plan=(
            Claim(
                "Play ...Nf6. It hits a queen on h5 and shuts a queen on f3 out of f7.",
                "engine",
                checks=(
                    Check(
                        fen="rnbqkbnr/ppp1pp1p/3p2p1/8/2B1P3/5Q2/PPPP1PPP/RNB1K1NR b KQkq - 1 3",
                        good=("Nf6",),
                        bad=("Bg7",),
                        points=(("Nf6", 52), ("Bg7", 9)),
                        where="game 94192180732",
                    ),
                ),
            ),
            Claim(
                "Then ...g6 and ...Bg7. After 2.Qh5 g6 3.Qf3, ...Bg7 is best (56).",
                "engine",
                checks=(
                    Check(
                        fen="rnbqkbnr/ppp1pp1p/3p2p1/8/4P3/5Q2/PPPP1PPP/RNB1KBNR b KQkq - 1 3",
                        good=("Bg7", "Nf6", "e5"),
                        bad=("f5",),
                        points=(("Bg7", 56), ("Nf6", 55), ("e5", 55), ("f5", 42)),
                        where="game 111352874215",
                    ),
                ),
            ),
            Claim(
                "Then ...O-O. After 1.e4 d6 2.Qf3 Nf6 3.Bc4 g6 4.Nh3 Bg7 5.Ng5, 5...O-O is best (60) and 5...Nc6 loses 27.",
                "engine",
                checks=(
                    Check(
                        fen="rnbqk2r/ppp1ppbp/3p1np1/6N1/2B1P3/5Q2/PPPP1PPP/RNB1K2R b KQkq - 3 5",
                        good=("O-O", "e6"),
                        bad=("Nc6",),
                        points=(("O-O", 60), ("e6", 58), ("Nc6", 33)),
                        where="game 172314045896",
                    ),
                ),
            ),
        ),
        idea=Claim(
            "An early queen is both a target and an attacker of f7. Look for a free queen first, then develop with tempo. React and run the Pirc checklist when the queen can be taken, f7 is hit twice, or a pawn attacks your knight.",
            "coach",
        ),
        trap=(
            Claim(
                "Bg7 before f7 is covered. After 1.e4 d6 2.Bc4 g6 3.Qf3, 3...Nf6 is best (52), while 3...Bg7 loses 43 (4.Qxf7+).",
                "engine",
                checks=(
                    Check(
                        fen="rnbqkbnr/ppp1pp1p/3p2p1/8/2B1P3/5Q2/PPPP1PPP/RNB1K1NR b KQkq - 1 3",
                        good=("Nf6", "e6"),
                        bad=("Bg7",),
                        points=(("Nf6", 52), ("e6", 50), ("Bg7", 9)),
                        where="game 94192180732",
                    ),
                ),
            ),
            Claim(
                "A queen left hanging. After 2.Qh5 g6 3.Bc4, 3...gxh5 wins the queen (93) and 3...Bg7 loses 40. After 2.Qh5 Nf6 3.Qf5, 3...Bxf5 wins the queen (91) and 3...g6 loses 33.",
                "engine",
                checks=(
                    Check(
                        fen="rnbqkbnr/ppp1pp1p/3p2p1/7Q/2B1P3/8/PPPP1PPP/RNB1K1NR b KQkq - 1 3",
                        good=("gxh5",),
                        bad=("Bg7",),
                        points=(("gxh5", 93), ("Bg7", 54)),
                        where="game 122538466248",
                    ),
                    Check(
                        fen="rnbqkb1r/ppp1pppp/3p1n2/5Q2/4P3/8/PPPP1PPP/RNB1KBNR b KQkq - 3 3",
                        good=("Bxf5",),
                        bad=("g6",),
                        points=(("Bxf5", 91), ("g6", 58)),
                        where="game 72600239795",
                    ),
                ),
                more=True,
            ),
            Claim(
                "A pawn hitting your knight. After 1.e4 d6 2.Qf3 Nf6 3.e5, 3...dxe5 is best (66), while 3...Bg4 loses 49 and 3...Nd5 loses 48.",
                "engine",
                checks=(
                    Check(
                        fen="rnbqkb1r/ppp1pppp/3p1n2/4P3/8/5Q2/PPPP1PPP/RNB1KBNR b KQkq - 0 3",
                        good=("dxe5",),
                        bad=("Bg4", "Nd5"),
                        points=(("dxe5", 66), ("Bg4", 17), ("Nd5", 18)),
                        where="game 172085450898",
                    ),
                ),
                more=True,
            ),
            Claim(
                "After a queen check on b5. After 2.Qh5 Nf6 3.Qb5+, 3...c6 is best (57), and 3...Bd7, 3...Nbd7 and 3...Qd7 are within 5.",
                "engine",
                checks=(
                    Check(
                        fen="rnbqkb1r/ppp1pppp/3p1n2/1Q6/4P3/8/PPPP1PPP/RNB1KBNR b KQkq - 3 3",
                        good=("c6", "Bd7", "Nbd7", "Qd7"),
                        points=(("c6", 57), ("Bd7", 54), ("Nbd7", 53), ("Qd7", 53)),
                        where="game 68721206693",
                    ),
                ),
                more=True,
            ),
        ),
        notes=(),
    ),
    Card(
        key="B_f4",
        side="black",
        title="The Austrian attack (White plays f4)",
        applies="You are Black, 1.e4, and White plays f2-f4 within White's first five moves.",
        rule=Claim(
            "Keep your setup while nothing is attacked: after 1.e4 d6 2.d4 Nf6 3.Nc3 g6 4.f4, 4...Bg7 is best (45), and after 5.Nf3, 5...c5 is best and 5...O-O loses 1.",
            "engine",
            checks=(
                Check(
                    fen="rnbqkb1r/ppp1pp1p/3p1np1/8/3PPP2/2N5/PPP3PP/R1BQKBNR b KQkq - 0 4",
                    good=("Bg7",),
                    points=(("Bg7", 45),),
                    where="game 95813126278, game 131411939999",
                ),
                Check(
                    fen="rnbqk2r/ppp1ppbp/3p1np1/8/3PPP2/2N2N2/PPP3PP/R1BQKB1R b KQkq - 2 5",
                    good=("c5", "O-O"),
                    points=(("c5", 45), ("O-O", 44)),
                    where="game 95813126278, game 131411939999",
                ),
            ),
        ),
        plan=(
            Claim(
                "Play ...Bg7.",
                "engine",
                checks=(
                    Check(
                        fen="rnbqkb1r/ppp1pp1p/3p1np1/8/3PPP2/2N5/PPP3PP/R1BQKBNR b KQkq - 0 4",
                        good=("Bg7",),
                        points=(("Bg7", 45),),
                        where="game 95813126278, game 131411939999",
                    ),
                ),
            ),
            Claim(
                "Then ...O-O or ...c5, which hits d4.",
                "engine",
                checks=(
                    Check(
                        fen="rnbqk2r/ppp1ppbp/3p1np1/8/3PPP2/2N2N2/PPP3PP/R1BQKB1R b KQkq - 2 5",
                        good=("c5", "O-O"),
                        points=(("c5", 45), ("O-O", 44)),
                        where="game 95813126278, game 131411939999",
                    ),
                ),
            ),
            Claim(
                "If e5 hits your knight, answer it now. In one line ...Nfd7 is best (49), ...dxe5 loses 4, ...Ng4 loses 11 and ...Nh5 loses 21.",
                "engine",
                checks=(
                    Check(
                        fen="rnbqk2r/ppp1ppbp/3p1np1/4P3/3P1P2/2N5/PPP3PP/R1BQKBNR b KQkq - 0 5",
                        good=("Nfd7", "dxe5"),
                        bad=("Ng4", "Nh5"),
                        points=(("Nfd7", 49), ("dxe5", 46), ("Ng4", 38), ("Nh5", 28)),
                        where="line",
                    ),
                ),
            ),
        ),
        idea=Claim(
            "f4 and e4 both point at e5. Your counter is ...c5 against d4. Before you play ...e5, count: after dxe5 you must take back with the d-pawn.",
            "coach",
        ),
        trap=(
            Claim(
                "Taking back with the knight. After 8.dxe5, 8...dxe5 holds (51), while 8...Nxe5 loses 37 (9.fxe5).",
                "engine",
                checks=(
                    Check(
                        fen="r2qk2r/ppp2pbp/2np1np1/4P3/4PPb1/2NBBN2/PPP3PP/R2QK2R b KQkq - 0 8",
                        good=("dxe5",),
                        bad=("Nxe5",),
                        points=(("dxe5", 51), ("Nxe5", 14)),
                        where="game 95813126278",
                    ),
                ),
            ),
            Claim(
                "...e5 too soon. After 5.Nf3, 5...e5 loses 16 (6.dxe5).",
                "engine",
                checks=(
                    Check(
                        fen="rnbqk2r/ppp1ppbp/3p1np1/8/3PPP2/2N2N2/PPP3PP/R1BQKB1R b KQkq - 2 5",
                        good=("c5",),
                        bad=("e5",),
                        points=(("c5", 45), ("e5", 28)),
                        where="game 95813126278, game 131411939999",
                    ),
                ),
                more=True,
            ),
            Claim(
                "A pawn on e5 hitting your knight needs an answer now. In 1.e4 d6 2.d4 Nf6 3.Nc3 g6 4.Bc4 Bg7 5.Nf3 O-O 6.O-O Nbd7 7.e5, ...Nh5, ...Ng4 and ...dxe5 are within 2, while 7...c6 loses 16.",
                "engine",
                checks=(
                    Check(
                        fen="r1bq1rk1/pppnppbp/3p1np1/4P3/2BP4/2N2N2/PPP2PPP/R1BQ1RK1 b - - 0 7",
                        good=("Nh5", "Ng4", "dxe5"),
                        bad=("c6",),
                        points=(("Nh5", 35), ("Ng4", 34), ("dxe5", 33), ("c6", 19)),
                        where="line",
                    ),
                ),
                more=True,
            ),
        ),
        notes=(),
    ),
    Card(
        key="B_Bb5",
        side="black",
        title="A check from b5 (Bb5+)",
        applies="You are Black, and White gives check with a bishop on b5 within White's first eight moves.",
        rule=Claim(
            "Block with ...c6: it was best in every position tested. ...Bd7 is usually within 5 points, but it loses 35 when your knight sits on d5, and ...Nc6 loses 12 after 1.e4 d6 2.d4 Nf6 3.Nc3 g6 4.Bb5+.",
            "engine",
            checks=(
                Check(
                    fen="rnbqkbnr/ppp1pppp/3p4/1B6/4P3/8/PPPP1PPP/RNBQK1NR b KQkq - 1 2",
                    good=("c6",),
                    points=(("c6", 50),),
                    where="game 13 games",
                ),
                Check(
                    fen="rnbqkb1r/ppp1pp1p/3p1np1/1B6/3PP3/2N5/PPP2PPP/R1BQK1NR b KQkq - 1 4",
                    good=("c6",),
                    bad=("Nc6",),
                    points=(("c6", 47), ("Nc6", 35)),
                    where="game 94435975255, game 171810124372",
                ),
                Check(
                    fen="rnbqkb1r/ppp1pppp/3p1n2/1B6/4P3/2N5/PPPP1PPP/R1BQK1NR b KQkq - 3 3",
                    good=("c6",),
                    points=(("c6", 49),),
                    where="game 94192894246, game 70539119725",
                ),
                Check(
                    fen="rnbqkb1r/ppp1pppp/8/1B1nP3/8/8/PPP2PPP/RNBQK1NR b KQkq - 2 5",
                    good=("c6",),
                    points=(("c6", 51),),
                    where="game 94155138646",
                ),
                Check(
                    fen="rnbqk2r/ppp1ppbp/3p1np1/1B6/3PP3/2N2N2/PPP2PPP/R1BQK2R b KQkq - 2 5",
                    good=("c6",),
                    points=(("c6", 46),),
                    where="game 122517942756",
                ),
                Check(
                    fen="rnbqkb1r/ppp1pp1p/6p1/1B1nP3/5B2/8/PPP2PPP/RN1QK1NR b KQkq - 2 6",
                    good=("c6",),
                    bad=("Bd7",),
                    points=(("c6", 56), ("Bd7", 21)),
                    where="game 171842732632",
                ),
            ),
        ),
        plan=(
            Claim(
                "Play ...c6.",
                "engine",
                checks=(
                    Check(
                        fen="rnbqkbnr/ppp1pppp/3p4/1B6/4P3/8/PPPP1PPP/RNBQK1NR b KQkq - 1 2",
                        good=("c6",),
                        points=(("c6", 50),),
                        where="game 13 games",
                    ),
                ),
            ),
            Claim(
                "After Ba4, play ...Nf6 or ...b5 (52 and 51).",
                "engine",
                checks=(
                    Check(
                        fen="rnbqkbnr/pp2pppp/2pp4/8/B3P3/8/PPPP1PPP/RNBQK1NR b KQkq - 1 3",
                        good=("Nf6", "b5"),
                        points=(("Nf6", 52), ("b5", 51)),
                        where="game 67925040123",
                    ),
                ),
            ),
            Claim(
                "Then go back to your own setup: ...g6, ...Bg7, ...O-O.",
                "owner",
            ),
        ),
        idea=Claim(
            "The c-pawn block hits the bishop and keeps your knight and bishop free for the setup.",
            "coach",
        ),
        trap=(
            Claim(
                "After the bishop retreats, look for a free capture before you go back to the setup. After 1.e4 d6 2.d4 Nf6 3.e5 dxe5 4.dxe5 Nd5 5.Bb5+ c6 6.Ba4 g6 7.Nc3, 7...Nxc3 is best (55) and 7...Bg7 loses 36.",
                "engine",
                checks=(
                    Check(
                        fen="rnbqkb1r/pp2pp1p/2p3p1/3nP3/B7/2N5/PPP2PPP/R1BQK1NR b KQkq - 1 7",
                        good=("Nxc3",),
                        bad=("Bg7",),
                        points=(("Nxc3", 55), ("Bg7", 19)),
                        where="game 94155138646",
                    ),
                ),
            ),
            Claim(
                "Never block with ...Bd7 when your knight sits on d5: it loses 35 (7.Qxd5 follows), while ...c6 is best (56).",
                "engine",
                checks=(
                    Check(
                        fen="rnbqkb1r/ppp1pp1p/6p1/1B1nP3/5B2/8/PPP2PPP/RN1QK1NR b KQkq - 2 6",
                        good=("c6",),
                        bad=("Bd7",),
                        points=(("c6", 56), ("Bd7", 21)),
                        where="game 171842732632",
                    ),
                ),
                more=True,
            ),
        ),
        notes=(),
    ),
    Card(
        key="B_d4",
        side="black",
        title="White plays 1.d4",
        applies="You are Black, and White's first move is d4.",
        rule=Claim(
            "Keep your setup: at move 1, ...Nf6 loses less than 1 point and ...d6 loses 2; after 1.d4 d6 2.e4, ...Nf6 is best and ...g6 loses 1; and after White pushes d5, ...O-O loses less than 1.",
            "engine",
            checks=(
                Check(
                    fen="rnbqkbnr/pppppppp/8/8/3P4/8/PPP1PPPP/RNBQKBNR b KQkq - 0 1",
                    good=("Nf6", "d6"),
                    points=(("Nf6", 47), ("d6", 45)),
                    where="game 23 games",
                ),
                Check(
                    fen="rnbqkbnr/ppp1pppp/3p4/8/3PP3/8/PPP2PPP/RNBQKBNR b KQkq - 0 2",
                    good=("Nf6", "g6"),
                    points=(("Nf6", 44), ("g6", 44)),
                    where="your games",
                ),
                Check(
                    fen="rnbqk2r/ppp1ppbp/3p1np1/3P4/4P3/2N2N2/PPP2PPP/R1BQKB1R b KQkq - 0 5",
                    good=("O-O", "c6"),
                    points=(("O-O", 50), ("c6", 50)),
                    where="game 95757276186",
                ),
            ),
        ),
        plan=(
            Claim(
                "Play ...Nf6, ...g6, ...Bg7, ...d6 and ...O-O, the King's Indian shape.",
                "owner",
            ),
            Claim(
                "If e5 hits the knight on f6, try ...dxe5 first. It is a candidate, not a rule: the Austrian card has a position where ...Nfd7 is better. Here it is best in both tested positions.",
                "engine",
                checks=(
                    Check(
                        fen="rnbqk2r/ppp1ppbp/3p1np1/4P3/3P4/2N2P2/PPP3PP/R1BQKBNR b KQkq - 0 5",
                        good=("dxe5", "Nfd7"),
                        points=(("dxe5", 52), ("Nfd7", 50)),
                        where="game 168672462012",
                    ),
                    Check(
                        fen="rnbqkb1r/ppp1pp1p/3p1np1/4P3/3P1B2/8/PPP2PPP/RN1QKBNR b KQkq - 0 4",
                        good=("dxe5", "Nh5", "Nd5"),
                        points=(("dxe5", 54), ("Nh5", 52), ("Nd5", 51)),
                        where="game 171842732632",
                    ),
                ),
            ),
            Claim(
                "If White adds Bg5 after ...Nfd7, still take with the pawn: ...dxe5 (58).",
                "engine",
                checks=(
                    Check(
                        fen="rnbqk2r/pppnppbp/3p2p1/4P1B1/3P4/2N2P2/PPP3PP/R2QKBNR b KQkq - 2 6",
                        good=("dxe5",),
                        bad=("Nxe5",),
                        points=(("dxe5", 58), ("Nxe5", 27)),
                        where="game 168672462012",
                    ),
                ),
            ),
        ),
        idea=Claim(
            "Against 1.d4 there is no reason to change your setup. The only urgent moment is a pawn attacking your knight.",
            "coach",
        ),
        trap=(
            Claim(
                "Taking with the knight. After 1.d4 d6 2.e4 Nf6 3.Nc3 g6 4.f3 Bg7 5.e5 Nfd7 6.Bg5, 6...dxe5 is best (58), while 6...Nxe5 loses 31.",
                "engine",
                checks=(
                    Check(
                        fen="rnbqk2r/pppnppbp/3p2p1/4P1B1/3P4/2N2P2/PPP3PP/R2QKBNR b KQkq - 2 6",
                        good=("dxe5",),
                        bad=("Nxe5",),
                        points=(("dxe5", 58), ("Nxe5", 27)),
                        where="game 168672462012",
                    ),
                ),
            ),
            Claim(
                "...Bd7 against Bb5+ with a knight on d5 loses 35. Block with ...c6 (56); see the Bb5 card.",
                "engine",
                checks=(
                    Check(
                        fen="rnbqkb1r/ppp1pp1p/6p1/1B1nP3/5B2/8/PPP2PPP/RN1QK1NR b KQkq - 2 6",
                        good=("c6",),
                        bad=("Bd7",),
                        points=(("c6", 56), ("Bd7", 21)),
                        where="game 171842732632",
                    ),
                ),
                more=True,
            ),
        ),
        notes=(
            Claim(
                "When you kept the Pirc setup against 1.d4 you took 7 of 10 points. In your other games against 1.d4 you took 3 of 13 points.",
                "measured",
            ),
        ),
    ),
)}

PIRC_CHECKLIST = Checklist(
    key="B_pirc",
    side="black",
    title="Pirc checklist",
    applies="You are Black and playing the Pirc. Run these three questions before each of your first ten moves.",
    items=(
        Claim(
            "Is f7 safe? Count the White pieces aimed at f7: a bishop on c4, a queen on f3, h5 or b3, a knight on g5. If two of them hit it and your next setup move does nothing about it, cover f7 first, with ...e6, or with ...Nf6 when the queen is on f3.",
            "coach",
        ),
        Claim(
            "After 1.e4 d6 2.Bc4 Nf6 3.Nf3 g6 4.Ng5, 4...e6 is best (54) and 4...Bg7 loses 34.",
            "engine",
            checks=(
                Check(
                    fen="rnbqkb1r/ppp1pp1p/3p1np1/6N1/2B1P3/8/PPPP1PPP/RNBQK2R b KQkq - 1 4",
                    good=("e6",),
                    bad=("Bg7",),
                    points=(("e6", 54), ("Bg7", 21)),
                    where="game 122401104754",
                ),
            ),
            more=True,
        ),
        Claim(
            "After 1.e4 d6 2.Bc4 g6 3.Qf3, 3...Nf6 is best (52) and 3...Bg7 loses 43.",
            "engine",
            checks=(
                Check(
                    fen="rnbqkbnr/ppp1pp1p/3p2p1/8/2B1P3/5Q2/PPPP1PPP/RNB1K1NR b KQkq - 1 3",
                    good=("Nf6", "e6"),
                    bad=("Bg7",),
                    points=(("Nf6", 52), ("e6", 50), ("Bg7", 9)),
                    where="game 94192180732",
                ),
            ),
            more=True,
        ),
        Claim(
            "With a knight already on f6 the queen on f3 is shut out: after 1.e4 d6 2.Bc4 Nf6 3.Nc3 g6 4.Qf3, ...Bg7 is fine.",
            "engine",
            checks=(
                Check(
                    fen="rnbqkb1r/ppp1pp1p/3p1np1/8/2B1P3/2N2Q2/PPPP1PPP/R1B1K1NR b KQkq - 1 4",
                    good=("Bg7", "Nc6"),
                    points=(("Bg7", 53), ("Nc6", 52)),
                    where="line",
                ),
            ),
            more=True,
        ),
        Claim(
            "With the queen on b3 instead, only 4...e6 holds: 4...Bg7 loses 16 and 4...Nc6 is mated by 5.Bxf7+ Kd7 6.Qe6#.",
            "engine",
            checks=(
                Check(
                    fen="rnbqkb1r/ppp1pp1p/3p1np1/8/2B1P3/1Q6/PPPP1PPP/RNB1K1NR b KQkq - 1 4",
                    good=("e6",),
                    bad=("Bg7", "Nc6"),
                    points=(("e6", 57), ("Bg7", 41), ("Nc6", 0)),
                    where="line",
                ),
            ),
            more=True,
        ),
        Claim(
            "Is there a free capture? Look first for a White queen or piece you can take for nothing, then check whether a pawn attacks one of your pieces.",
            "coach",
        ),
        Claim(
            "After 1.e4 d6 2.Qh5 g6 3.Bc4, 3...gxh5 wins the queen (93) and 3...Bg7 loses 40.",
            "engine",
            checks=(
                Check(
                    fen="rnbqkbnr/ppp1pp1p/3p2p1/7Q/2B1P3/8/PPPP1PPP/RNB1K1NR b KQkq - 1 3",
                    good=("gxh5",),
                    bad=("Bg7",),
                    points=(("gxh5", 93), ("Bg7", 54)),
                    where="game 122538466248",
                ),
            ),
            more=True,
        ),
        Claim(
            "After 1.e4 d6 2.Qh5 Nf6 3.Qf5, 3...Bxf5 wins the queen (91) and 3...g6 loses 33.",
            "engine",
            checks=(
                Check(
                    fen="rnbqkb1r/ppp1pppp/3p1n2/5Q2/4P3/8/PPPP1PPP/RNB1KBNR b KQkq - 3 3",
                    good=("Bxf5",),
                    bad=("g6",),
                    points=(("Bxf5", 91), ("g6", 58)),
                    where="game 72600239795",
                ),
            ),
            more=True,
        ),
        Claim(
            "After 7.Nc3 in a Bb5+ line, 7...Nxc3 is best (55) and 7...Bg7 loses 36.",
            "engine",
            checks=(
                Check(
                    fen="rnbqkb1r/pp2pp1p/2p3p1/3nP3/B7/2N5/PPP2PPP/R1BQK1NR b KQkq - 1 7",
                    good=("Nxc3",),
                    bad=("Bg7",),
                    points=(("Nxc3", 55), ("Bg7", 19)),
                    where="game 94155138646",
                ),
            ),
            more=True,
        ),
        Claim(
            "Castle when it is legal and nothing above is urgent. Do not castle instead of answering a threat. This is measured, not proven, and the link may run the other way, because games that go wrong early never get to castle: as Black, the 83 games castled by move 12 scored 55 percent, while the 18 games still uncastled at move 13 scored 33 percent. Part of the gap may come from game length.",
            "measured",
        ),
    ),
)

WHITE_CARDS = [c for c in CARDS.values() if c.side == "white"]
BLACK_CARDS = [c for c in CARDS.values() if c.side == "black"]
