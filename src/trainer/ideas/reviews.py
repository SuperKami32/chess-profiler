"""The recorded adversarial reviews of the idea content (spec: "Checking content before it ships").

Each Review says what ChatGPT was asked, what was changed and what was rejected, and how each point was
checked. An idea without a Review is not shown. Only points that held up against python-chess and
Stockfish were applied; the others are listed here with the reason.
"""

from src.trainer.ideas import Review

DATE = "2026-12-20"
SUMMARY = "One ChatGPT adversarial review message through the Proxima MCP plus the follow-up 'Dig deeper than that and be a little more innovative'. Only lesson text, positions, moves and Know items were sent, with source links and personal details removed. Every point was checked with python-chess and Stockfish at depth 18 before anything was changed (raw answers and checks: scratchpad mastery/gpt/)."

REVIEWS: dict[str, Review] = {
    "loose_pieces": Review(
        date=DATE, reviewers=("chatgpt",), summary=SUMMARY,
        changes=(
            "Applied: lesson A position 1 text now says the check forced the queen trade and that you look again "
            "after a forcing sequence; K09 right option no longer garbles the arithmetic (lost the knight (3), took "
            "a pawn (1), 2 points down); K16 why is limited to its position (Rf1 is +33.8 at depth 18). "
            "Rejected, checked wrong: C2 claim that Qh4 defends e7 (the g5 pawn blocks the diagonal; python-chess "
            "finds no defender); K07, K15, K17 and K19 king-capture wording ('nothing defends it' is right for king "
            "captures at this level). Not applied: new near-miss twin items it proposed, each of which needs a "
            "legality check and a depth-18 check first."
        ),
    ),
    "forcing_moves": Review(
        date=DATE, reviewers=("chatgpt",), summary=SUMMARY,
        changes=(
            "Applied: lesson A3 14...Bb4 says the queen may only move along the diagonal and that Qxb4 loses it to "
            "Nc6 (Black about -4 after every reply); fm-k09 why limits 'every fork with check' to a fork whose "
            "checking piece cannot be taken; the lesson B closing text names the cause (a knight fork of king and "
            "rook, Rc8? Nd6+ is +6.0 at depth 18). Rejected, checked wrong: '15.Qxb4 refutes the pin' (Nc6 takes "
            "back; its FEN had dropped the knight); 'A2 describes the mechanism wrongly' (the steps already explain "
            "Rxg3+, Bxg3 and the guarded g3, and depth 18 confirms Rxg3+ at +7.05)."
        ),
    ),
    "mating_patterns": Review(
        date=DATE, reviewers=("chatgpt",), summary=SUMMARY,
        changes=(
            "No change was applied. ChatGPT could not audit Know items k08 to k15 from the dump (some carried no "
            "FEN), so those items were not reviewed by it; they rest on the engine checks of the Check objects. "
            "Not applied: its suggestion of a mate certificate lesson (check, every flight square, capture, block) "
            "is a design idea for later."
        ),
    ),
    "converting": Review(
        date=DATE, reviewers=("chatgpt",), summary=SUMMARY,
        changes=(
            "Applied: cv-k08 why now says the passed pawn has no enemy pawn ahead of it on its own file or the files "
            "next to it; cv-k04 why adds that a lone bishop or knight cannot mate, so 'a piece ahead' needs pawns or "
            "enough mating material. Rejected, checked wrong: the claim that Kg6 is stalemate in cv-k15 (ChatGPT "
            "corrected itself: depth 18 gives Kg8 forced, then Qg7#). Lesson way C (stalemate contrast, three positions) "
            "was written after that review and reviewed separately by ChatGPT: applied, the habit is now 'name one "
            "legal move they will still have' instead of 'count their moves', the claim says 'not a stalemate' "
            "instead of 'safe', and a third position (blocked pawn, still stalemate) was added so the lesson cannot "
            "be read as 'an extra pawn means no stalemate'. Only the first answer was reviewed; no second round."
        ),
    ),
    "king_safety": Review(
        date=DATE, reviewers=("chatgpt",), summary=SUMMARY,
        changes=(
            "Applied: the intro and ks-k08 right option no longer say a pawn move leaves the square unguarded 'for "
            "the rest of the game'; they say it is never guarded by that pawn again and only a piece can take over, "
            "which costs moves. Rejected, checked wrong: ks-k09 'two attackers against a king alone' (the item "
            "already says 'defended only by your king')."
        ),
    ),
    "react_to_threats": Review(
        date=DATE, reviewers=("chatgpt",), summary=SUMMARY,
        changes=(
            "No change was applied: nothing it raised held up against the engine or the rules. Not applied: a "
            "'plan versus threat' split of the lesson, which is a design idea for later."
        ),
    ),
    "pawn_breaks": Review(
        date=DATE, reviewers=("chatgpt",), summary=SUMMARY,
        changes=(
            "No change was applied to the text. Rejected, checked wrong: 'a knight on f6 blocks Bxh8' in B1 and "
            "pb-k09 (the knight is on e6, f6 is empty, and Bxh8 is legal after ...g6). Not applied: its remark that "
            "'pawn_breaks' is misnamed because most items are pawn moves rather than breaks; that is a scope "
            "question for the owner."
        ),
    ),
}
