"""Plug-and-play setup: work out the courses, the official group, the rep and the timetable.

Code counts and decides; the model only reads the timetable screenshot. Each guess is
marked sure or not, and the student is asked once about the unsure ones. After that,
setup is finished and the ask tool is switched off (verify/policy.py). See docs/03-agent-loop.md#setup.
"""

from __future__ import annotations

import base64
import mimetypes
import re
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

from homing.agent.sort import normalize_course

__all__ = ["Guess", "normalize_course", "read_timetable", "summary", "save", "finish", "setup_finished"]
from homing.llm.gateway import Gateway
from homing.llm.schemas import TIMETABLE_SCHEMA
from homing.privacy import Masker
from homing.records import Message
from homing.store.repo import Store

WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
_COURSE = re.compile(r"\b([A-Za-z]{3})\s?-?(\d{3})\b")
TIMETABLE_PROMPT = (
    "These screenshots show one student's weekly class timetable, possibly scrolled across several "
    "images that overlap. List every class once: day (Monday to Sunday), start and end in 24-hour "
    "HH:MM, the course code exactly as written, and the venue exactly as written. Don't list a class "
    "twice because it appears in two screenshots."
)


@dataclass
class Guess:
    key: str  # courses, official_channels, reps, timetable
    value: object
    sure: bool
    why: str


def _people(messages: list[Message]) -> list[Message]:
    return [m for m in messages if not m.is_system and not m.is_deleted and m.sender]


def guess_official_channels(store: Store, since: datetime) -> Guess:
    """A group one person mostly writes in is an announcements group.

    In Isreal's data, one person wrote 75% of the announcements group's posts over a
    year; in the chat groups even the top three together wrote 24-48%. Use a long
    window (a year): announcements are rare, and a quiet term can hide the pattern.
    """
    found, reasons = [], []
    for channel in store.channels():
        posts = [m for m in _people(store.messages(channel)) if m.sent_at >= since]
        if not posts:
            continue
        counts = Counter(m.sender for m in posts)
        top_share = counts.most_common(1)[0][1] / len(posts)
        named = bool(re.search(r"official|announcement|notice", channel, re.IGNORECASE))
        if named or (len(counts) <= 3 and len(posts) >= 3) or (top_share >= 0.6 and len(posts) >= 10):
            found.append(channel)
            reasons.append(
                f"one person wrote {top_share:.0%} of its {len(posts)} posts" + (" and its name says so" if named else "")
            )
    return Guess(
        "official_channels",
        found,
        sure=bool(found),
        why="; ".join(reasons) or "no group looks like an announcements group",
    )


MIN_REP_POSTS = 3  # posts in the announcements group that make someone a likely rep too
MIN_REP_SHARE = 0.05  # ...and their share of its posts. Low on purpose: the student confirms the list,
# so missing a rep costs more than suggesting one (Isreal's second most active official poster had 6%).


def guess_reps(
    store: Store, official: list[str], since: datetime, official_since: datetime | None = None
) -> Guess:
    """Every likely class rep, best first. A class usually has more than one.

    The first is whoever scores highest (posts in the official group count 3, useful
    messages anywhere 1). Anyone else who posts regularly in the official group (at least
    MIN_REP_POSTS posts and MIN_REP_SHARE of them) is a likely rep too. It's sure only
    when one person stands out by far and nobody else posts there regularly; otherwise
    the student is asked once to confirm the list.
    """
    scores: Counter[str] = Counter()
    official_posts: Counter[str] = Counter()
    for channel in official:
        for message in _people(store.messages(channel)):
            if message.sent_at >= (official_since or since):
                scores[message.sender] += 3
                official_posts[message.sender] += 1
    for row in store.verified_sortings(("deadline", "change", "class_update", "material")):
        message = store.message(row["message_id"])
        if message and message.sender and message.sent_at >= since:
            scores[message.sender] += 1
    if not scores:
        return Guess("reps", [], False, "nobody stands out yet")
    (top, top_score), *rest = scores.most_common()
    reps = [top]
    total = sum(official_posts.values())
    for name, posts in official_posts.most_common():
        if name != top and posts >= MIN_REP_POSTS and posts / total >= MIN_REP_SHARE:
            reps.append(name)
    runner_up = next((score for name, score in rest if name not in reps), 0)
    sure = bool(official) and len(reps) == 1 and top_score >= 2 * max(runner_up, 1)
    also = f"; {len(reps) - 1} more post regularly in the official group" if len(reps) > 1 else ""
    return Guess(
        "reps",
        reps,
        sure=sure,
        why=f"the top scores {top_score} for official posts and useful messages, next best {runner_up}{also}",
    )


def informants(store: Store, since: datetime, top: int = 6) -> list[tuple[str, int]]:
    """Who posts the most deadlines, changes and class updates: where the student spots
    a rep who never posts in the announcements group, or a classmate they trust."""
    counts: Counter[str] = Counter()
    for row in store.verified_sortings(("deadline", "change", "class_update")):
        message = store.message(row["message_id"])
        if message and message.sender and message.sent_at >= since:
            counts[message.sender] += 1
    return counts.most_common(top)


def guess_courses(store: Store, timetable: list[dict], since: datetime, minimum: int = 5) -> Guess:
    """Timetable courses are sure. Courses only mentioned in chat are a question."""
    from_timetable = sorted({c["course"] for c in timetable})
    mentioned: Counter[str] = Counter()
    for channel in store.channels():
        for message in _people(store.messages(channel)):
            if message.sent_at >= since:
                for letters, digits in _COURSE.findall(message.text):
                    mentioned[f"{letters.upper()} {digits}"] += 1
    extra = sorted(code for code, n in mentioned.items() if n >= minimum and code not in from_timetable)
    return Guess(
        "courses",
        {"sure": from_timetable, "maybe": extra},
        sure=not extra,
        why=f"{len(from_timetable)} from the timetable; {len(extra)} more mentioned at least {minimum} times recently",
    )


def normalize_timetable(classes: list[dict]) -> list[dict]:
    """Keep only well-formed classes, once each, in week order."""
    clean, seen = [], set()
    for item in classes:
        day = next((d for d in WEEKDAYS if d.lower().startswith(str(item.get("day", "")).strip().lower()[:3])), None)
        start, end = str(item.get("start", "")).strip(), str(item.get("end", "")).strip()
        course = normalize_course(str(item.get("course", "")))
        if not day or not course or not re.fullmatch(r"\d{2}:\d{2}", start) or not re.fullmatch(r"\d{2}:\d{2}", end):
            continue
        key = (day, start, course)
        if key in seen:
            continue
        seen.add(key)
        clean.append({"day": day, "start": start, "end": end, "course": course, "venue": str(item.get("venue", "")).strip()})
    return sorted(clean, key=lambda c: (WEEKDAYS.index(c["day"]), c["start"]))


async def read_timetable(gateway: Gateway, model: str, images: list[Path]) -> list[dict]:
    content: list[dict] = [{"type": "text", "text": TIMETABLE_PROMPT}]
    for image in images:
        mime = mimetypes.guess_type(image.name)[0] or "image/png"
        data = base64.b64encode(image.read_bytes()).decode()
        content.append({"type": "image_url", "image_url": {"url": f"data:{mime};base64,{data}"}})
    answer = await gateway.complete(
        purpose="setup_timetable",
        model=model,
        messages=[{"role": "user", "content": content}],
        schema=TIMETABLE_SCHEMA,
        schema_name="timetable",
    )
    return normalize_timetable(answer.data.get("classes", []))


def summary(guesses: list[Guess], masker: Masker | None = None) -> tuple[str, list[str]]:
    """The one message to the student: what Homing worked out, and its few questions."""
    name = masker.add_name if masker else (lambda n: n)
    by_key = {g.key: g for g in guesses}
    lines = ["Here's what I worked out from your class chats:"]
    questions: list[str] = []

    timetable = by_key.get("timetable")
    if timetable and timetable.value:
        lines.append("Timetable:")
        for c in timetable.value:
            lines.append(f"  {c['day']} {c['start']}-{c['end']}  {c['course']} at {c['venue']}")
    else:
        questions.append("Send me a screenshot of your timetable (Classboard is fine).")

    courses = by_key["courses"].value
    lines.append("Your courses: " + (", ".join(courses["sure"]) or "none found yet"))
    if courses["maybe"]:
        questions.append(
            "Are you taking any of these? They come up a lot in your groups: " + ", ".join(courses["maybe"]) + "."
        )

    official = by_key["official_channels"]
    lines.append(f"Official voice: {len(official.value)} announcements group(s) ({official.why}).")
    reps = by_key["reps"]
    if reps.value:
        names = [name(rep) for rep in reps.value]
        joined = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
        lines.append(f"Class rep{'s' if len(names) > 1 else ''}: {joined} ({reps.why}).")
        if not reps.sure:
            ask = f"Is {joined} your class rep?" if len(names) == 1 else f"Are {joined} your class reps?"
            questions.append(f"{ask} If not, who are they? (homing setup --set reps=NAME,NAME)")
    else:
        questions.append("Who are your class reps? (homing setup --set reps=NAME,NAME)")
    questions.append(
        "Optional: anyone in your class whose word on dates you usually trust? I'll give their messages a "
        "little extra weight, never more than a rep's. (homing setup --set trusted=NAME,NAME)"
    )

    if questions:
        lines.append("I need you to answer " + ("this:" if len(questions) == 1 else f"{len(questions)} things:"))
        lines += [f"{i}. {q}" for i, q in enumerate(questions, start=1)]
        lines.append("After this I won't ask again; I'll just keep things in order.")
    return "\n".join(lines), questions


def save(store: Store, guesses: list[Guess]) -> None:
    for guess in guesses:
        if guess.key == "courses":
            store.set_profile("courses", guess.value["sure"], sure=True)
            store.set_profile("courses_maybe", guess.value["maybe"], sure=False)
        else:
            store.set_profile(guess.key, guess.value, sure=guess.sure)


def setup_finished(store: Store) -> bool:
    return bool(store.get_profile("setup_finished", False))


def finish(store: Store, when: datetime) -> None:
    store.set_profile("setup_finished", True, sure=True)
    store.set_profile("setup_finished_at", when.isoformat(), sure=True)


def default_since(store: Store, days: int) -> datetime:
    latest = max((m.sent_at for m in store.messages()), default=None)
    return (latest or datetime.now().astimezone()) - timedelta(days=days)
