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
) -> str:
    """The message for a deadline that can't wait for the next brief."""
    reps, trusted = list(reps), list(trusted)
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
    if reason == "settled":
        best = _strongest(at_plan)
        return "\n".join([
            f"✅ <b>Settled: {name} is {esc(due)}</b>",
            "",
            quote(best["quote"]),
            f"— {esc(who(best, reps, trusted))}, {esc(best['channel'])}",
            "",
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
            lines.append(f"• “{esc(_short(row['quote'], 110))}” — {esc(who(row, reps, trusted))}")
    return "\n".join(lines)


def update_lines(rows: Sequence, reps: Iterable[str] = (), trusted: Iterable[str] = ()) -> list[str]:
    """Class updates as brief lines: the words, then who said them."""
    return [f"• “{esc(_short(row['quote'], 120))}” — {esc(who(row, reps, trusted))}, {esc(row['channel'])}"
            for row in rows]


# Cases


def kit_ready(name: str, due: str, settled: bool, summary: dict, *, updated: bool, attached: bool,
              case_id: int) -> str:
    """'📚 Your CSC 505 Test kit is ready', then what's in it, in five lines or fewer."""
    head = f"🔄 <b>{esc(name)}: kit updated</b>" if updated else f"📚 <b>Your {esc(name)} kit is ready</b>"
    lines = [head, f"<b>{esc(due)}</b>" + ("" if settled else " · ⚠️ <i>not settled yet</i>"), ""]
    if summary["scope"]:
        lines.append(f"• <b>On it:</b> {esc(_short(summary['scope'], 90))}")
    if summary["files"]:
        lines.append(f"• <b>Read:</b> {summary['files']} file{'s' if summary['files'] > 1 else ''}, "
                     f"{summary['pages']} page{'s' if summary['pages'] != 1 else ''} picked out")
    if summary["hints"]:
        lines.append(f"• <b>Lecturer's hints:</b> {summary['hints']}")
    if summary["past_questions"]:
        lines.append(f"• <b>Past questions:</b> {summary['past_questions']} that match")
    if summary["missing"]:
        lines.append(f"• ⚠️ <b>Still missing:</b> {esc(_short('; '.join(summary['missing'][:2]), 120))}")
    lines += ["", "Full kit attached 📎" if attached else f"Full kit: <code>homing case show {case_id}</code>"]
    return "\n".join(lines)


def _short(text: str, limit: int) -> str:
    """Cut at a word, with an ellipsis, never mid-word."""
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(" ", 1)[0].rstrip(",;:") + "…"


def case_stuck(name: str, reason: str) -> str:
    return "\n".join([
        f"🤔 <b>{esc(name)}: I couldn't put a kit together</b>",
        "",
        esc(reason[:200]),
        "",
        "If you have the notes or the course outline, send them to me and I'll try again.",
    ])


# Replies

GREETING = "\n".join([
    "👋 <b>Hi, I'm Homing.</b>",
    "",
    "I read your class groups so you don't have to, and keep each course in order: <b>notes, deadlines and what matters</b>.",
    "",
    "I'll only message you when something needs you, plus a short brief every morning and before each class.",
    "",
    "• /status: what I've been up to",
    "• /brief: today's brief, now",
    "• /stop: stop me at once",
])

STOPPED = "🛑 <b>Stopped.</b> Nothing else runs until <code>homing stop --clear</code>."

BUDGET_STOPPED = ("⛽ <b>I've stopped:</b> this run used its token budget. Start me again with "
                  "<code>homing run</code>, or raise <code>HOMING_TOKEN_BUDGET</code>.")


def status(started: datetime, tz: tzinfo, new_messages: int, sorted_count: int, changes: int, deadlines: int, files: int) -> str:
    return "\n".join([
        "📊 <b>Here's where I am</b>",
        "",
        f"• Running since <b>{started.astimezone(tz):%a %H:%M}</b>",
        f"• This run: <b>{new_messages}</b> new messages, <b>{sorted_count}</b> sorted, <b>{changes}</b> deadline updates",
        f"• Keeping <b>{deadlines}</b> deadlines and <b>{files}</b> files for you",
    ])
