"""What the student reads. Friendly, short, clearly formatted Telegram messages (HTML mode).

The style, for every message:
1. A one-line headline with one emoji, saying what this is.
2. The facts, with dates and what to do in bold.
3. Evidence as a quote block, with who said it underneath.
4. One closing line: what Homing did, or will do.
No weights, no jargon, a handful of lines, in the tone of a mate who has your back.

Code writes every message from the database, so every date, quote and name is real.
to_plain() turns the same message into clean terminal text.
"""

from __future__ import annotations

import html
import json
import re
import sqlite3
from collections.abc import Iterable, Sequence
from datetime import datetime, timedelta, tzinfo

from homing.verify.people import People

_BASIS = {
    "first_hand": "was there",
    "passed_on": "passing it on",
    "document": "has the document",
    "unknown": "no source given",
}


# Small pieces

def esc(text: object) -> str:
    return html.escape(str(text), quote=False)


def clock(moment: datetime, *, noon_word: bool = True) -> str:
    """10am, 5:30pm, and '12 noon' for a deadline (a class range says 10am–12pm)."""
    if (moment.hour, moment.minute) == (12, 0) and noon_word:
        return "12 noon"
    hour = moment.hour % 12 or 12
    suffix = "am" if moment.hour < 12 else "pm"
    return f"{hour}{suffix}" if moment.minute == 0 else f"{hour}:{moment.minute:02d}{suffix}"


def clock_text(hhmm: str) -> str:
    hour, minute = (int(x) for x in hhmm.split(":"))
    return clock(datetime(2000, 1, 1, hour, minute), noon_word=False)


def when(moment: datetime, tz: tzinfo, now: datetime | None = None) -> str:
    """'Sun 29 Nov, 10am (tomorrow)'. A deadline with no time given (23:59) shows the day only."""
    local = moment.astimezone(tz)
    text = f"{local:%a} {local.day} {local:%b}"
    if (local.hour, local.minute) != (23, 59):
        text += f", {clock(local)}"
    if now is not None:
        days = (local.date() - now.astimezone(tz).date()).days
        text += {0: " (today)", 1: " (tomorrow)"}.get(days, "")
    return text


def parse(iso_text: str | None) -> datetime | None:
    return datetime.fromisoformat(iso_text.replace("Z", "+00:00")) if iso_text else None


def title(course: str, item: str) -> str:
    """'CSC 505 Assignment 1'; work with no course is just 'Essay'."""
    work = item[:1].upper() + item[1:]
    return work if course == "General" else f"{course} {work}"


def who(claim: sqlite3.Row | dict, reps: Iterable[str] = (), trusted: Iterable[str] = ()) -> str:
    """'Ada (rep)', 'Kemi (trusted)' or just the name."""
    sender = claim["sender"] or "someone"
    return sender + People.of(reps, trusted).tag(claim["sender"])


def quote(text: str, limit: int = 220) -> str:
    cleaned = " ".join(text.split())
    if len(cleaned) > limit:
        cleaned = cleaned[:limit].rsplit(" ", 1)[0] + "…"
    return f"<blockquote>{esc(cleaned)}</blockquote>"


def to_plain(message: str) -> str:
    """The same message for a terminal: quote blocks indented, tags removed."""
    text = re.sub(r"<blockquote>(.*?)</blockquote>", lambda m: f"  │ {m.group(1)}", message, flags=re.S)
    text = re.sub(r"</?(b|i|u|s|code)>", "", text)
    return html.unescape(text)


# Alerts

def _positions(claims: Sequence) -> list[tuple[datetime, list]]:
    """Dated claims grouped by date, earliest first."""
    groups: dict[str, list] = {}
    for claim in claims:
        if claim["due_at"]:
            groups.setdefault(claim["due_at"], []).append(claim)
    return sorted(((parse(k), v) for k, v in groups.items()), key=lambda pair: pair[0])


def _strongest(claims: Sequence):
    """The heaviest claim; among equals, whoever said it first (the source, not the echo)."""
    return sorted(claims, key=lambda c: (-c["weight"], c["sent_at"]))[0]


CONFIRMED = "✅ From a rep or the official group, so treat it as confirmed."
UNCONFIRMED = ("⚠️ Not from a rep or the official group yet, so it isn't confirmed. I'll tell you when one of "
               "them confirms it, or if someone gives a different date.")
WITH_DOCUMENT = "📎 It came with a document, but it's not from a rep or the official group yet."


def _is_official(claim, reps: Iterable[str], officials: Iterable[str]) -> bool:
    return claim["channel"] in set(officials) or People.of(reps, ()).is_rep(claim["sender"])


def _has_document(claim) -> bool:
    if "attachments" not in claim.keys() or not claim["attachments"]:
        return False
    return any(a.get("kind") in ("document", "image") for a in json.loads(claim["attachments"]))


def backing(claims: Sequence, reps: Iterable[str] = (), officials: Iterable[str] = ()) -> str:
    """Who stands behind a date, said plainly, so the student knows how far to trust it."""
    reps, officials = list(reps), list(officials)
    if any(_is_official(c, reps, officials) for c in claims):
        return CONFIRMED
    if any(_has_document(c) for c in claims):
        return WITH_DOCUMENT
    return UNCONFIRMED


def alert(
    reason: str,
    deadline: sqlite3.Row,
    claims: Sequence,
    tz: tzinfo,
    now: datetime,
    *,
    before_planning: str | None = None,
    reps: Iterable[str] = (),
    trusted: Iterable[str] = (),
    officials: Iterable[str] = (),
) -> str:
    """The message for a deadline that can't wait for the next brief."""
    reps, trusted, officials = list(reps), list(trusted), list(officials)
    name = esc(title(deadline["course"], deadline["item"]))
    planning = parse(deadline["planning_due_at"])
    due = when(planning, tz, now) if planning else "no date yet"

    if reason == "now disputed":
        positions = _positions(claims)
        count = {2: "two", 3: "three", 4: "four"}.get(len(positions), str(len(positions)))
        lines = [f"⚠️ <b>{name}: {count} dates going round</b>", ""]
        for moment, group in positions:
            best = _strongest(group)
            others = len({c["sender"] for c in group}) - 1
            extra = {0: "", 1: ", 1 other agrees"}.get(others, f", {others} others agree")
            lines.append(f"• <b>{esc(when(moment, tz))}</b>: {esc(who(best, reps, trusted))}, {_BASIS.get(best['basis'], 'no source given')}{extra}")
        lines += [
            "",
            f"👉 <b>Plan for {esc(due)}</b> for now. Early costs you nothing; late costs marks.",
            "",
            "I'll message you the moment it's settled.",
        ]
        return "\n".join(lines)

    at_plan = [c for c in claims if c["due_at"] == deadline["planning_due_at"]] or list(claims)
    if reason == "cancelled":
        cancels = [c for c in claims if not c["due_at"]] or list(claims)
        best = _strongest(cancels)
        return "\n".join([
            f"❌ <b>{name}: cancelled</b>",
            "",
            quote(best["quote"]),
            f"— {esc(who(best, reps, trusted))}, {esc(best['channel'])}",
            "",
            "I've kept it on your calendar, marked cancelled, just in case.",
        ])
    backed_by = backing(at_plan, reps, officials)
    if reason == "confirmed":
        rep = max([c for c in at_plan if _is_official(c, reps, officials)] or list(at_plan), key=lambda c: c["sent_at"])
        return "\n".join([
            f"✅ <b>Confirmed: {name} is {esc(due)}</b>",
            "",
            quote(rep["quote"]),
            f"— {esc(who(rep, reps, trusted))}, {esc(rep['channel'])}",
            "",
            "Same date you already had, so nothing changes. It's on your calendar ✅",
        ])
    if reason == "settled":
        best = _strongest(at_plan)
        return "\n".join([
            f"✅ <b>Settled: {name} is {esc(due)}</b>",
            "",
            quote(best["quote"]),
            f"— {esc(who(best, reps, trusted))}, {esc(best['channel'])}",
            "",
            *([backed_by, ""] if backed_by != CONFIRMED else []),
            "Calendar updated ✅",
        ])
    if reason == "date changed":
        newest = max(at_plan, key=lambda c: c["sent_at"])
        was = parse(before_planning)
        return "\n".join([
            f"🔄 <b>{name} has moved</b>",
            f"Now due <b>{esc(due)}</b>" + (f" (was {esc(when(was, tz))})" if was else ""),
            "",
            quote(newest["quote"]),
            f"— {esc(who(newest, reps, trusted))}, {esc(newest['channel'])}",
            "",
            backed_by,
            "",
            "Calendar updated ✅",
        ])
    best = _strongest(at_plan)  # new, and due soon
    return "\n".join([
        f"📌 <b>New: {name}</b>",
        f"Due <b>{esc(due)}</b>",
        "",
        quote(best["quote"]),
        f"— {esc(who(best, reps, trusted))}, {esc(best['channel'])}",
        "",
        backed_by,
        "",
        "On your calendar ✅",
    ])


# Briefs

def due_line(deadline: sqlite3.Row, tz: tzinfo, now: datetime) -> str:
    moment = parse(deadline["planning_due_at"])
    note = {
        "disputed": " ⚠️ <i>not settled: plan for this</i>",
        "cancelled": " ❌ <i>cancelled</i>",
    }.get(deadline["status"], "")
    return f"• <b>{esc(when(moment, tz, now))}</b> · {esc(title(deadline['course'], deadline['item']))}{note}"


def class_line(lesson: dict) -> str:
    return (
        f"• <b>{esc(clock_text(lesson['start']))}</b> {esc(lesson['course'])} · {esc(lesson['venue'])}"
    )


def morning(day: datetime, classes: list[dict], due: list, new_notes: list, tz: tzinfo, now: datetime,
            updates: dict | None = None) -> str:
    lines = [f"☀️ <b>Morning! Here's your {day:%A}, {day.day} {day:%b}</b>", ""]
    if classes:
        lines.append("📚 <b>Classes today</b>")
        for lesson in classes:
            lines.append(class_line(lesson))
            for update in (updates or {}).get(lesson["course"], []):
                lines.append(f"   📣 {update.removeprefix('• ')}")
    else:
        lines.append("📚 No classes today. Enjoy the breather 😌")
    lines.append("")
    if due:
        lines.append("📝 <b>Due this week</b>")
        lines += [due_line(d, tz, now) for d in due]
    else:
        lines.append("📝 Nothing due this week that I know of 🙌")
    if new_notes:
        lines += ["", "📎 <b>New in your library</b>"]
        lines += [library_line(item) for item in new_notes[:6]]
    return "\n".join(lines)


def library_line(item: dict) -> str:
    """'• <b>Week 6 slides.pdf</b> (CSC 505): 24 slides on scheduling and deadlock', plus what changed."""
    text = f"• <b>{esc(item['display_name'])}</b> ({esc(item['course'])})"
    if item.get("about"):
        text += f": {esc(item['about'])}"
    if item.get("changed"):
        text += f"\n   🔄 New version: {esc(item['changed'])}"
    return text


def before_class(lesson: dict, due: list, notes: list, tz: tzinfo, now: datetime, updates: list | tuple = ()) -> str:
    start, end = clock_text(lesson["start"]), clock_text(lesson["end"])
    lines = [
        f"⏰ <b>{esc(lesson['course'])} in an hour</b>",
        f"{esc(start)}–{esc(end)} · {esc(lesson['venue'])}",
        "",
    ]
    if updates:  # first, because a venue change matters more than anything else an hour out
        lines += ["📣 <b>Updates for this class</b>", *updates, ""]
    if due:
        lines += [due_line(d, tz, now) for d in due]
    else:
        lines.append(f"• Nothing due for {esc(lesson['course'])} that I know of")
    if notes:
        lines += ["", "📎 <b>Latest notes</b>"]
        lines += [library_line(item) for item in notes]
    return "\n".join(lines)


def friday(
    monday: datetime, week: list[tuple[datetime, list[dict]]], due: list, tz: tzinfo, now: datetime,
    new_files: list[dict] | tuple = (),
) -> str:
    friday_date = monday + timedelta(days=4)
    lines = [f"🗓️ <b>Your week ahead</b> ({monday.day} {monday:%b} – {friday_date.day} {friday_date:%b})", ""]
    for day, classes in week:
        if classes:
            joined = "; ".join(f"{esc(c['course'])} {esc(clock_text(c['start']))} · {esc(c['venue'])}" for c in classes)
            lines.append(f"<b>{day:%a}</b>  {joined}")
    lines.append("")
    if due:
        lines.append("📝 <b>Due before next weekend</b>")
        lines += [due_line(d, tz, now) for d in due]
    else:
        lines.append("📝 Nothing due before next weekend that I know of 🙌")
    if new_files:
        lines += ["", "📎 <b>New in your library this week</b>"]
        lines += [library_line(item) for item in new_files[:8]]
        lines.append("Notes on each are filed next to it: <code>homing library show NAME</code>")
    lines += ["", "Have a good weekend 👋"]
    return "\n".join(lines)


# Class updates


def class_update(update, tz: tzinfo, now: datetime, *, reps: Iterable[str] = (), trusted: Iterable[str] = ()) -> str:
    """'🏫 CPE 517: class update', the class it affects, the words, who said them, and whether it's confirmed."""
    message = update.message
    lines = [f"🏫 <b>{esc(update.course)}: class update</b>"]
    if update.lesson is not None and update.starts is not None:
        lines.append(f"Your next {esc(update.course)} class: <b>{esc(when(update.starts, tz, now))}</b>"
                     f" · {esc(update.lesson['venue'])} (your timetable)")
    lines += ["", quote(update.quote), f"— {esc(who({'sender': message.sender}, reps, trusted))}, {esc(message.channel)}", ""]
    if update.official:
        lines.append("✅ From a rep or the official group, so treat it as confirmed.")
    else:
        lines.append("⚠️ This differs from your timetable, and it's not from a rep or the official group yet. "
                     "I'll tell you if one of them confirms it.")
    if update.earlier:
        lines += ["", "<b>Said before about this class:</b>"]
        for row in update.earlier[-2:]:
            lines.append(f"• “{esc(short(row['quote'], 110))}” — {esc(who(row, reps, trusted))}")
    return "\n".join(lines)


def update_lines(rows: Sequence, reps: Iterable[str] = (), trusted: Iterable[str] = ()) -> list[str]:
    """Class updates as brief lines: the words, then who said them."""
    return [f"• “{esc(short(row['quote'], 120))}” — {esc(who(row, reps, trusted))}, {esc(row['channel'])}"
            for row in rows]


def short(text: str, limit: int) -> str:
    """Cut at a word, with an ellipsis, never mid-word."""
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(" ", 1)[0].rstrip(",;:") + "…"
