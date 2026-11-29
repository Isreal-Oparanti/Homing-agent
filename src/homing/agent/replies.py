"""What the student reads about kits, and the bot's own replies. Same style as messages.py."""

from __future__ import annotations

from datetime import datetime, tzinfo

from homing.agent.messages import esc, parse, posted, quote, short, title, when


# Cases

def _plural(count: int, word: str) -> str:
    return f"{count} {word}{'' if count == 1 else 's'}"


def kit_ready(name: str, due: str, settled: bool, summary: dict, *, updated: bool, attached: bool,
              case_id: int) -> str:
    """'📚 Your TPD 501 Test kit is ready · Wed 2 Dec, 11am', then only what's useful in it."""
    when = esc(due) + ("" if settled else " · ⚠️ <i>date not settled yet</i>")
    head = f"🔄 <b>Your {esc(name)} kit is updated</b>" if updated else f"📚 <b>Your {esc(name)} kit is ready</b>"
    lines = [f"{head} · {when}"]
    if summary["scope"]:
        # A test "covers" something; an assignment or project has a task.
        what = "It covers" if any(word in name.lower() for word in ("test", "exam", "quiz")) else "The task"
        lines.append(f"• <b>{what}:</b> {esc(short(summary['scope'], 90))}")
    if summary["pages"]:
        lines.append(f"• <b>To read:</b> {_plural(summary['pages'], 'page')} from your notes, listed in the kit")
    if summary["hints"]:
        lines.append(f"• <b>The lecturer stressed:</b> {_plural(summary['hints'], 'thing')}, in the kit")
    if summary["past_questions"]:
        lines.append(f"• <b>Past questions:</b> {summary['past_questions']} that match, in the kit")
    if summary["missing"]:
        lines.append(f"• ⚠️ <b>Still missing:</b> {esc(short('; '.join(summary['missing'][:2]), 120))}")
    lines += ["", "Kit attached 📎" if attached else f"The kit: <code>homing case show {case_id}</code>"]
    return "\n".join(lines)


_COVERS = {"test", "exam", "quiz"}  # for these, the useful thing is what it covers
_QUESTION = {"assignment", "essay", "tutorial", "term paper", "past question"}  # the rest have a brief


def case_stuck(name: str, due: str, item: str, course: str, has_notes: bool) -> str:
    """Nothing usable was found for a kit: say what's missing in a student's words, and what to do."""
    work = item.rstrip("0123456789 ").strip() or "work"
    if work in _COVERS:
        missing, ask = f"what the {work} covers", f"👉 Ask someone in class what the {work} covers."
    elif work in _QUESTION:
        missing, ask = f"the {work} question", "👉 Ask someone in class who has the question."
    else:
        missing, ask = f"the {work} brief", "👉 Ask someone in class who has the brief."
    found = f"I couldn't find {missing} in any of your groups"
    found += "." if has_notes else f", and I don't have any {esc(course)} notes yet."
    return "\n".join([f"📝 <b>{esc(name)}</b> · {esc(due)}", "", found, "", ask])


def _thing(item: str) -> str:
    work = item.rstrip("0123456789 ").strip()
    return "details" if work in _COVERS else ("question" if work in _QUESTION else "brief")


def work_out(work, tz, now: datetime, *, added: bool, reps=(), trusted=()) -> str:
    """'📝 The CSC 515 Assignment 3 question is out', who posted it, where and when, the words (or the
    file, sent right after), and what Homing does with it."""
    deadline = work.deadline
    name = esc(title(deadline["course"], deadline["item"]))
    thing = _thing(deadline["item"])
    head = f"📝 <b>New details on the {name}</b>" if thing == "details" else f"📝 <b>The {name} {thing} is out</b>"
    due = when(parse(deadline["planning_due_at"]), tz, now) if deadline["planning_due_at"] else "no date yet"
    source = {"sender": work.message.sender, "channel": work.message.channel, "sent_at": work.message.sent_at}
    lines = [f"{head} · due {esc(due)}", ""]
    if work.path is None:
        lines += [posted(source, tz, now, reps, trusted, what="posted it"), quote(work.words)]
    else:
        photo = work.path.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp")
        lines.append(posted(source, tz, now, reps, trusted, what=f"posted it as {'a photo' if photo else 'a file'}")
                     .rstrip(":") + ". Here it is 👇")
        if work.readable and work.words:
            if photo:  # code can't check a photo's words against the photo: say whose reading it is
                lines.append("What I read from the photo:")
            lines.append(quote(work.words))
    if not work.readable:
        lines += ["", f"I can't read photos yet, so open it to see the {thing}."]
    elif added:
        lines += ["", f"I'm adding it to your {name} kit."]
    return "\n".join(lines)


def maybe_work(work, tz, now: datetime, *, reps=(), trusted=()) -> str:
    """A file or photo that might be the work: said as a maybe, with why, and the file itself. Not added
    to the kit: it isn't known yet."""
    deadline = work.deadline
    name = esc(title(deadline["course"], deadline["item"]))
    thing = _thing(deadline["item"])
    kind = "a photo" if work.path and work.path.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp") else "a file"
    source = {"sender": work.message.sender, "channel": work.message.channel, "sent_at": work.message.sent_at}
    said = posted(source, tz, now, reps, trusted, what=f"posted {kind}").rstrip(":")
    lines = [f"📝 <b>Might be the {name} {thing}</b>", "",
             f"{said}, right after {name} came up there. Here it is 👇"]
    if work.readable and work.words:
        lines.append(quote(work.words))
    lines += ["", ("I can't read photos yet, so open it to check. " if not work.readable else "")
              + "I haven't added it to your kit, since I can't tell yet."]
    return "\n".join(lines)


def cancel_rumour(deadline, claims, tz, now: datetime, *, reps=(), trusted=()) -> str:
    """Someone unbacked says it's cancelled. The date stands, and the student hears it here, checked,
    rather than only in the group."""
    said = max([c for c in claims if not c["due_at"]] or list(claims), key=lambda c: c["sent_at"])
    due = when(parse(deadline["planning_due_at"]), tz, now)
    return "\n".join([
        f"⚠️ <b>{esc(title(deadline['course'], deadline['item']))}: someone says it's cancelled</b>",
        "",
        posted(said, tz, now, reps, trusted),
        quote(said["quote"]),
        "",
        f"It's not from the rep or official group, so keep preparing for {esc(due)}. "
        "I'll tell you if they confirm it.",
    ])


def cap_notice(cap: int) -> str:
    return (f"📵 <b>That's {cap} alerts today</b>, so I'm holding the rest so I don't flood you. "
            "Deadlines and class changes still show in your briefs.")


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
