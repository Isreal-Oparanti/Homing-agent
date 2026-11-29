"""What the student reads about kits, and the bot's own replies. Same style as messages.py."""

from __future__ import annotations

from datetime import datetime, tzinfo

from homing.agent.messages import esc, short


# Cases

def kit_ready(name: str, due: str, settled: bool, summary: dict, *, updated: bool, attached: bool,
              case_id: int) -> str:
    """'📚 Your CSC 505 Test kit is ready', then what's in it, in five lines or fewer."""
    head = f"🔄 <b>{esc(name)}: kit updated</b>" if updated else f"📚 <b>Your {esc(name)} kit is ready</b>"
    lines = [head, f"<b>{esc(due)}</b>" + ("" if settled else " · ⚠️ <i>not settled yet</i>"), ""]
    if summary["scope"]:
        lines.append(f"• <b>On it:</b> {esc(short(summary['scope'], 90))}")
    if summary["files"]:
        lines.append(f"• <b>Read:</b> {summary['files']} file{'s' if summary['files'] > 1 else ''}, "
                     f"{summary['pages']} page{'s' if summary['pages'] != 1 else ''} picked out")
    if summary["hints"]:
        lines.append(f"• <b>Lecturer's hints:</b> {summary['hints']}")
    if summary["past_questions"]:
        lines.append(f"• <b>Past questions:</b> {summary['past_questions']} that match")
    if summary["missing"]:
        lines.append(f"• ⚠️ <b>Still missing:</b> {esc(short('; '.join(summary['missing'][:2]), 120))}")
    lines += ["", "Full kit attached 📎" if attached else f"Full kit: <code>homing case show {case_id}</code>"]
    return "\n".join(lines)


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
