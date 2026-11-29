"""What the student reads. Friendly, short, clearly formatted Telegram messages (HTML mode).

The style, for every message (Isreal's rule, 29 Nov: write for a busy student juggling lots):
1. A headline with one emoji that says the news itself: "CSC 515 Assignment 2 is due Thu 3 Dec, 12pm".
2. Who posted it, where and when, in one plain line, then their words as a quote block.
3. How far to trust it: from the rep or official group, or not yet (and that Homing will say when).
4. Only what's useful. No model reasons, no step counts, no promise the code doesn't keep, and
   never ask the student to do something without saying why.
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


FROM_REP = "✅ It's from the rep, so it's confirmed."
FROM_GROUP = "✅ It's from the official group, so it's confirmed."
UNCONFIRMED = ("⚠️ The rep or official group hasn't said it yet, so it's likely, not confirmed. I'll tell you as "
               "soon as they do, or if anyone gives a different date.")
WITH_DOCUMENT = ("📎 It came with a document, but the rep or official group hasn't said it yet. "
                 "I'll tell you as soon as they do.")


def _is_rep(claim, reps: Iterable[str]) -> bool:
    return People.of(reps, ()).is_rep(claim["sender"])


def _is_official(claim, reps: Iterable[str], officials: Iterable[str]) -> bool:
    return claim["channel"] in set(officials) or _is_rep(claim, reps)


def _has_document(claim) -> bool:
    if "attachments" not in claim.keys() or not claim["attachments"]:
        return False
    return any(a.get("kind") in ("document", "image") for a in json.loads(claim["attachments"]))


def backing(claims: Sequence, reps: Iterable[str] = (), officials: Iterable[str] = ()) -> str:
    """Who stands behind a date, said plainly, so the student knows how far to trust it."""
    reps, officials = list(reps), list(officials)
    if any(_is_rep(c, reps) for c in claims):
        return FROM_REP
    if any(c["channel"] in officials for c in claims):
        return FROM_GROUP
    if any(_has_document(c) for c in claims):
        return WITH_DOCUMENT
    return UNCONFIRMED


def said_when(sent_at: str | datetime, tz: tzinfo, now: datetime) -> str:
    """'today at 4:57pm', 'yesterday at 9pm', 'on Mon 30 Nov at 9am'."""
    local = (parse(sent_at) if isinstance(sent_at, str) else sent_at).astimezone(tz)
    at = clock(local, noon_word=False)
    days = (now.astimezone(tz).date() - local.date()).days
    return {0: f"today at {at}", 1: f"yesterday at {at}"}.get(days, f"on {local:%a} {local.day} {local:%b} at {at}")


def posted(claim, tz: tzinfo, now: datetime, reps: Iterable[str] = (), trusted: Iterable[str] = (), *,
           what: str = "posted this") -> str:
    """The lead line: who posted it, where and when. A page of a file says which file."""
    channel = claim["channel"] or ""
    if channel.startswith("library · "):
        return f"Your file {esc(channel.removeprefix('library · '))} says:"
    return f"{esc(who(claim, reps, trusted))} {what} in {esc(channel)} {said_when(claim['sent_at'], tz, now)}:"


def _lead(claims: Sequence, reps: Iterable[str], officials: Iterable[str]):
    """The claim to show: the rep's or the official group's if there is one, else the strongest."""
    return _strongest([c for c in claims if _is_official(c, reps, officials)] or list(claims))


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
            lines.append(f"• <b>{esc(when(moment, tz))}</b>: {esc(who(best, reps, trusted))} in {esc(best['channel'])}, "
                         f"{_BASIS.get(best['basis'], 'no source given')}{extra}")
        lines += [
            "",
            f"👉 <b>Plan for {esc(due)}</b>, the earliest, until it's settled. Early costs you nothing; late costs marks.",
            "",
            "I'll tell you as soon as it's settled.",
        ]
        return "\n".join(lines)

    at_plan = [c for c in claims if c["due_at"] == deadline["planning_due_at"]] or list(claims)
    if reason == "cancelled":
        cancels = [c for c in claims if not c["due_at"]] or list(claims)
        best = _lead(cancels, reps, officials)
        return "\n".join([
            f"❌ <b>{name} is cancelled</b>",
            "",
            posted(best, tz, now, reps, trusted),
            quote(best["quote"]),
            "",
            backing(cancels, reps, officials),
        ])
    backed_by = backing(at_plan, reps, officials)
    sure = backed_by in (FROM_REP, FROM_GROUP)
    if reason == "confirmed":
        rep = max([c for c in at_plan if _is_official(c, reps, officials)] or list(at_plan), key=lambda c: c["sent_at"])
        return "\n".join([
            f"✅ <b>Confirmed: {name} is due {esc(due)}</b>",
            "",
            posted(rep, tz, now, reps, trusted, what="posted the same date"),
            quote(rep["quote"]),
            "",
            "Nothing changes, you already had this date.",
        ])
    best = _lead(at_plan, reps, officials)
    if reason == "settled":
        was = parse(before_planning) if before_planning and before_planning != deadline["planning_due_at"] else None
        due_text = esc(due) + (f", not {esc(when(was, tz))}" if was else "")  # what the student was planning for
        head = f"✅ <b>Settled: {name} is due {due_text}</b>" if sure else f"👉 <b>{name}: most now say {due_text}</b>"
        return "\n".join([head, "", posted(best, tz, now, reps, trusted), quote(best["quote"]), "", backed_by])
    if reason == "date changed":
        newest = max(at_plan, key=lambda c: c["sent_at"])
        was = parse(before_planning)
        return "\n".join([
            f"🔄 <b>{name} moved to {esc(due)}</b>" + (f" (it was {esc(when(was, tz))})" if was else ""),
            "",
            posted(newest, tz, now, reps, trusted),
            quote(newest["quote"]),
            "",
            backed_by,
        ])
    head = f"📌 <b>{name} is due {esc(due)}</b>" if planning else f"📌 <b>{name}: no date yet</b>"  # new, and due soon
    return "\n".join([head, "", posted(best, tz, now, reps, trusted), quote(best["quote"]), "", backed_by])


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


def _class_headline(update, tz: tzinfo, now: datetime) -> str:
    """'🏫 CSC 505 tomorrow may be in Hall E, not HSLT B': what changed, said as surely as the source allows."""
    from homing.agent.class_updates import what_changed

    course = esc(update.course)
    if update.lesson is None or update.starts is None:
        return f"🏫 <b>{course}: class update</b>"
    local = update.starts.astimezone(tz)
    day = {0: "today", 1: "tomorrow"}.get((local.date() - now.astimezone(tz).date()).days, f"on {local:%a}")
    kind, value = what_changed(f"{update.quote}\n{update.message.text}", update.lesson)
    venue, start = esc(update.lesson["venue"]), clock_text(update.lesson["start"])
    new_time = clock_text(value) if kind == "time" else ""
    sure, maybe = {
        "venue": (f"is in {esc(value)}, not {venue}", f"may be in {esc(value)}, not {venue}"),
        "time": (f"starts at {new_time}, not {start}", f"may start at {new_time}, not {start}"),
        "off": ("isn't holding", "may not hold"),
        "online": ("is online", "may be online"),
        "changed": ("has changed", "may have changed"),
    }[kind]
    return f"🏫 <b>{course} {day} {sure if update.official else maybe}</b>"


def class_update(update, tz: tzinfo, now: datetime, *, reps: Iterable[str] = (), trusted: Iterable[str] = ()) -> str:
    """What changed about a class, who posted it, where and when, the timetable, and whether it's confirmed."""
    message = update.message
    source = {"sender": message.sender, "channel": message.channel, "sent_at": message.sent_at}
    lines = [_class_headline(update, tz, now), "", posted(source, tz, now, reps, trusted), quote(update.quote)]
    if update.lesson is not None and update.starts is not None:
        lines.append(f"Your timetable: {esc(when(update.starts, tz, now))} · {esc(update.lesson['venue'])}")
    lines.append("")
    if update.official:
        lines.append(FROM_REP if _is_rep(source, reps) else FROM_GROUP)
    else:
        lines.append("⚠️ Not from the rep or official group yet. I'll tell you when they confirm it.")
    if update.earlier:
        lines += ["", "<b>Said before about this class:</b>"]
        for row in update.earlier[-2:]:
            lines.append(f"• “{esc(short(row['quote'], 110))}” ({esc(who(row, reps, trusted))})")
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
