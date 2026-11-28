"""Setup: guesses from stored chats, the timetable clean-up, and the one message to the student."""

from datetime import UTC, datetime, timedelta

from homing.agent.setup import (
    finish,
    guess_courses,
    guess_official_channels,
    guess_reps,
    normalize_timetable,
    setup_finished,
    summary,
)
from homing.privacy import Masker
from homing.records import Message
from homing.store.repo import Store

NOW = datetime(2026, 11, 28, 10, 0, tzinfo=UTC)


def store_with_groups(tmp_path):
    store = Store.open(tmp_path / "homing.db")
    n = 0

    def say(channel, sender, text, days_ago):
        nonlocal n
        n += 1
        store.add_message(Message(f"m{n}", "test", channel, sender, NOW - timedelta(days=days_ago, minutes=n), text), NOW)

    for i in range(6):
        say("Weirdos Announcements", "Ada Rep", f"Notice {i}: CSC 505 test holds Monday", i)
    for i in range(40):
        say("Class of Weirdos", ["Tolu", "Kemi", "Bayo", "Femi", "Ada Rep"][i % 5], f"lol {i} MTH 302 wahala", i % 20)
    return store


def test_finds_the_announcements_group_the_rep_and_courses(tmp_path):
    store = store_with_groups(tmp_path)
    since = NOW - timedelta(days=120)
    official = guess_official_channels(store, since)
    assert official.value == ["Weirdos Announcements"] and official.sure
    reps = guess_reps(store, official.value, since)
    assert reps.value == ["Ada Rep"] and reps.sure
    courses = guess_courses(store, [{"course": "CSC 505"}], since)
    assert courses.value["sure"] == ["CSC 505"]
    assert courses.value["maybe"] == ["MTH 302"] and not courses.sure


def test_timetable_is_cleaned_and_deduplicated():
    raw = [
        {"day": "monday", "start": "10:00", "end": "12:00", "course": "CSC505", "venue": "HSLT B"},
        {"day": "Mon", "start": "10:00", "end": "12:00", "course": "CSC 505", "venue": "HSLT B"},
        {"day": "Thursday", "start": "08:00", "end": "10:00", "course": "CPE517", "venue": "Step B"},
        {"day": "Someday", "start": "8am", "end": "?", "course": "", "venue": ""},
    ]
    clean = normalize_timetable(raw)
    assert clean == [
        {"day": "Monday", "start": "10:00", "end": "12:00", "course": "CSC 505", "venue": "HSLT B"},
        {"day": "Thursday", "start": "08:00", "end": "10:00", "course": "CPE 517", "venue": "Step B"},
    ]


def test_summary_asks_only_about_unsure_things_and_masks_names(tmp_path):
    store = store_with_groups(tmp_path)
    since = NOW - timedelta(days=120)
    official = guess_official_channels(store, since)
    guesses = [
        __import__("homing.agent.setup", fromlist=["Guess"]).Guess(
            "timetable", [{"day": "Monday", "start": "10:00", "end": "12:00", "course": "CSC 505", "venue": "HSLT B"}], True, ""
        ),
        guess_courses(store, [{"course": "CSC 505"}], since),
        official,
        guess_reps(store, official.value, since),
    ]
    text, questions = summary(guesses, Masker())
    assert "Ada Rep" not in text and "Person 01" in text
    assert len(questions) == 2 and "MTH 302" in questions[0]
    assert questions[1].startswith("Optional: anyone in your class whose word on dates you usually trust?")
    assert "won't ask again" in text


def test_setup_finishes_once(tmp_path):
    store = Store.open(tmp_path / "homing.db")
    assert not setup_finished(store)
    finish(store, NOW)
    assert setup_finished(store)
