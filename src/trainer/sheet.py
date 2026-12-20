"""The before-game sheet: the opening reply cards on one printable page.

It is plain server-rendered HTML with no script. It is for reading before a game, never
during one: using notes in a Chess.com game breaks its fair-play rules, and the page says so.
"""

from html import escape

from src.trainer.openings import Record
from src.trainer.openings_cards import (
    BLACK_CARDS, CHECKED_ON, ENGINE_NOTE, LABELS, PIRC_CHECKLIST, WHITE_CARDS, Card, Claim,
)

NOT_DURING = "For reading before a game, not during it."
RULE_OF_THUMB = ("A card is a rule of thumb. In a practice position the engine's answer for "
                 "that exact position always wins.")


def _claim(claim: Claim, tag: str = "li") -> str:
    """One line with its evidence label in small type. Coach lines are marked as advice."""
    label = LABELS[claim.label]
    advice = '<b class="advice">Advice: </b>' if claim.label == "coach" else ""
    more = " more" if claim.more else ""
    return (f'<{tag} class="claim claim-{escape(claim.label)}{more}">{advice}{escape(claim.text)} '
            f'<small class="label">[{escape(label)}]</small></{tag}>')


def _list(heading: str, claims, name: str = "") -> str:
    if not claims:
        return ""
    return (f'<h3>{escape(heading)}</h3><ul class="{escape(name)}">'
            f"{''.join(_claim(c) for c in claims)}</ul>")


def _card(card: Card, records: dict[str, Record]) -> str:
    rec = records.get(card.key) or Record(0, 0, 0, 0)
    return f"""
<article class="card" id="{escape(card.key)}">
  <h2>{escape(card.title)}</h2>
  <p class="applies">{escape(card.applies)}</p>
  {_list("Rule of thumb", [card.rule], "rule")}
  {_list("Plan", card.plan, "plan")}
  {_list("The one idea", [card.idea], "idea")}
  {_list("Traps to avoid", card.trap, "traps")}
  {_list("Measured", card.notes, "notes")}
  <p class="record">{escape(rec.text())}</p>
</article>"""


def _checklist() -> str:
    """The three questions; each is followed by its engine-checked examples (left out in print)."""
    groups: list[tuple[Claim, list[Claim]]] = []
    for claim in PIRC_CHECKLIST.items:
        if claim.more and groups:
            groups[-1][1].append(claim)
        else:
            groups.append((claim, []))
    rows = []
    for question, examples in groups:
        inner = f'<ul class="examples">{"".join(_claim(e) for e in examples)}</ul>' if examples else ""
        rows.append(_claim(question).replace("</li>", f"{inner}</li>"))
    return f"""
<article class="card checklist" id="{escape(PIRC_CHECKLIST.key)}">
  <h2>{escape(PIRC_CHECKLIST.title)}</h2>
  <p class="applies">{escape(PIRC_CHECKLIST.applies)}</p>
  <ol>{''.join(rows)}</ol>
</article>"""


def render_sheet(records: dict[str, Record]) -> str:
    """The whole page. `records` maps a card key to the player's record against it."""
    white = "".join(_card(c, records) for c in WHITE_CARDS)
    black = "".join(_card(c, records) for c in BLACK_CARDS)
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="color-scheme" content="light dark">
  <title>Before-game sheet</title>
  <link rel="stylesheet" href="/static/style.css">
  <link rel="stylesheet" href="/static/sheet.css">
  <link rel="stylesheet" href="/static/sheet-print.css" media="print">
</head>
<body class="sheet">
  <header class="sheet-top">
    <a class="back" href="/">Back to the trainer</a>
    <h1>Before-game sheet</h1>
    <p class="quiet">{escape(NOT_DURING)} {escape(RULE_OF_THUMB)}</p>
  </header>
  <main id="main">
    <section aria-label="Pirc checklist">
      {_checklist()}
    </section>
    <section aria-labelledby="white-cards">
      <h2 id="white-cards" class="side">When you are White (1.d4)</h2>
      {white}
    </section>
    <section aria-labelledby="black-cards">
      <h2 id="black-cards" class="side">When you are Black (the Pirc)</h2>
      {black}
    </section>
  </main>
  <footer class="sheet-foot">
    <p>Engine checks run on {escape(CHECKED_ON)} ({escape(ENGINE_NOTE)}). Records come from your saved games.</p>
    <p>{escape(NOT_DURING)}</p>
  </footer>
</body>
</html>
"""
