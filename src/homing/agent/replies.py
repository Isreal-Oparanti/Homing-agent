"""What the student reads about kits, and the bot's own replies. Same style as messages.py."""

from __future__ import annotations

from datetime import datetime, tzinfo

from homing.agent.messages import esc, short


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
        lines.append(f"• <b>It covers:</b> {esc(short(summary['scope'], 90))}")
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
