"""Explaining a deadline to the student, in plain words, from the evidence.

For now the wording comes from a code template (the S5 fallback), so every date and
quote in it comes straight from the database. A model-written version can replace it
later, as long as code checks its quotes and dates the same way.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, tzinfo

from homing.privacy import Masker
from homing.verify.people import People

_BASIS = {
    "first_hand": "heard it first-hand",
    "passed_on": "passing it on",
    "document": "with a document",
    "unknown": "source unclear",
}


def _when(iso_text: str | None, tz: tzinfo) -> str:
    if not iso_text:
        return "no readable date"
    moment = datetime.fromisoformat(iso_text.replace("Z", "+00:00")).astimezone(tz)
    return f"{moment:%a %d %b}" + ("" if (moment.hour, moment.minute) == (23, 59) else f" {moment:%H:%M}")


def explain(
    deadline: sqlite3.Row,
    claims: list[sqlite3.Row],
    tz: tzinfo,
    *,
    masker: Masker | None = None,
    people: People | None = None,
) -> str:
    name = masker.add_name if masker else (lambda n: n)
    people = people or People()
    text = masker.mask if masker else (lambda t: t)
    title = f"{deadline['course']} {deadline['item']}"
    status = deadline["status"]
    planning = _when(deadline["planning_due_at"], tz)
    moments = sorted({c["due_at"] for c in claims if c["due_at"]})  # ISO UTC strings sort in time order
    dates = list(dict.fromkeys(_when(m, tz) for m in moments))

    if status == "disputed":
        head = f"{title}: {' or '.join(dates) or 'date unclear'}, not settled yet."
    elif status == "cancelled":
        head = f"{title}: cancelled."
    elif status == "past":
        head = f"{title}: was due {planning}."
    elif status == "undated":
        head = f"{title}: no date yet."
    else:
        head = f"{title}: due {planning}."

    lines = [head]
    for claim in claims:
        sent = datetime.fromisoformat(claim["sent_at"].replace("Z", "+00:00")).astimezone(tz)
        who = (name(claim["sender"]) or "someone") + people.tag(claim["sender"])
        lines.append(
            f"- {_when(claim['due_at'], tz) if claim['due_at'] else (claim['due_text'] or 'no date')}: "
            f"{who}, {sent:%a %H:%M}, {_BASIS.get(claim['basis'], claim['basis'])}: "
            f"“{text(claim['quote'])}” (weight {int(claim['weight'])})"
        )
    if status == "disputed" and deadline["planning_due_at"]:
        lines.append(f"Plan for {planning} until it's settled: being early costs nothing.")
    return "\n".join(lines)
