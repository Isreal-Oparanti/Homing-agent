"""Dates come from the words, read by code. See docs/05-verification.md#dates-verifydatespy.

Everything is relative to when the message was sent, in the student's time zone.
Words the parser can't place return None: the claim keeps its words, but it can't
move the calendar.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, tzinfo

_WEEKDAYS = {
    "monday": 0, "mon": 0,
    "tuesday": 1, "tue": 1, "tues": 1,
    "wednesday": 2, "wed": 2,
    "thursday": 3, "thu": 3, "thur": 3, "thurs": 3,
    "friday": 4, "fri": 4,
    "saturday": 5, "sat": 5,
    "sunday": 6, "sun": 6,
}
_MONTHS = {
    "january": 1, "jan": 1, "february": 2, "feb": 2, "march": 3, "mar": 3, "april": 4, "apr": 4,
    "may": 5, "june": 6, "jun": 6, "july": 7, "jul": 7, "august": 8, "aug": 8,
    "september": 9, "sep": 9, "sept": 9, "october": 10, "oct": 10, "november": 11, "nov": 11,
    "december": 12, "dec": 12,
}
_MONTH = "|".join(sorted(_MONTHS, key=len, reverse=True))
_WEEKDAY = "|".join(sorted(_WEEKDAYS, key=len, reverse=True))

_DAY_MONTH = re.compile(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?(?:\s+of)?\s+({_MONTH})\b\.?,?(?:\s+(\d{{4}}))?")
_MONTH_DAY = re.compile(rf"\b({_MONTH})\b\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?\b,?(?:\s+(\d{{4}}))?")
_NUMERIC = re.compile(r"(?<![\d/])(\d{1,2})/(\d{1,2})(?:/(\d{2}|\d{4}))?(?![\d/])")
_WEEKDAY_WORD = re.compile(rf"\b(next week\s+|this\s+|next\s+)?({_WEEKDAY})\b(\s+next week)?")
_CLOCK_12 = re.compile(r"\b(\d{1,2})(?:[:.](\d{2}))?\s*(a\.?m\.?|p\.?m\.?)(?![a-z])")
_CLOCK_24 = re.compile(r"\b([01]?\d|2[0-3]):([0-5]\d)\b")
_NOON = re.compile(r"\b(12\s*noon|noon|midday)\b")
_MIDNIGHT = re.compile(r"\bmidnight\b")


@dataclass(frozen=True)
class ParsedDate:
    when: datetime
    has_time: bool


def _year_for(day: int, month: int, base: date) -> int:
    """No year given: this year, unless that's more than two months ago."""
    candidate = date(base.year, month, day)
    return base.year + 1 if candidate < base - timedelta(days=60) else base.year


def _explicit_day(text: str, base: date) -> date | None:
    for pattern, order in ((_DAY_MONTH, "dm"), (_MONTH_DAY, "md")):
        match = pattern.search(text)
        if match:
            if order == "dm":
                day, month = int(match[1]), _MONTHS[match[2]]
            else:
                day, month = int(match[2]), _MONTHS[match[1]]
            try:
                year = int(match[3]) if match[3] else _year_for(day, month, base)
                return date(year, month, day)
            except ValueError:
                return None
    match = _NUMERIC.search(text)
    if match:
        day, month = int(match[1]), int(match[2])  # day-first, as Nigerian phones write it
        try:
            if match[3]:
                year = int(match[3])
                year += 2000 if year < 100 else 0
            else:
                year = _year_for(day, month, base)
            return date(year, month, day)
        except ValueError:
            return None
    return None


def _relative_day(text: str, base: date) -> date | None:
    if re.search(r"\bnext\s+tomor+ow\b", text):  # Nigerian English: the day after tomorrow
        return base + timedelta(days=2)
    if re.search(r"\b(tomor+ow|tmrw|tmr|tomoro)\b", text):
        return base + timedelta(days=1)
    if re.search(r"\b(today|tonight|this (morning|afternoon|evening)|now)\b", text):
        return base
    if re.search(r"\bend of (the|this) week\b", text):
        friday = base + timedelta(days=(4 - base.weekday()) % 7)
        return friday
    match = _WEEKDAY_WORD.search(text)
    if match:
        weekday = _WEEKDAYS[match[2]]
        before = (match[1] or "").strip()
        if before == "next week" or match[3] or before == "next":
            next_monday = base + timedelta(days=7 - base.weekday())
            return next_monday + timedelta(days=weekday)
        ahead = (weekday - base.weekday()) % 7
        if before == "this":
            return base + timedelta(days=ahead)
        # A plain weekday means the next one; the same weekday means a week on. (confirm)
        return base + timedelta(days=ahead or 7)
    return None


def _clock(text: str) -> time | None:
    match = _CLOCK_12.search(text)
    if match:
        hour, minute = int(match[1]), int(match[2] or 0)
        if not 1 <= hour <= 12 or minute > 59:
            return None
        if match[3].startswith("p") and hour != 12:
            hour += 12
        if match[3].startswith("a") and hour == 12:
            hour = 0
        return time(hour, minute)
    if _NOON.search(text):
        return time(12, 0)
    if _MIDNIGHT.search(text):
        return time(23, 59)
    match = _CLOCK_24.search(text)
    if match:
        return time(int(match[1]), int(match[2]))
    return None


_ORDINALS = {
    "first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7,
    "eighth": 8, "ninth": 9, "tenth": 10, "eleventh": 11, "twelfth": 12, "thirteenth": 13,
    "fourteenth": 14, "fifteenth": 15, "sixteenth": 16, "seventeenth": 17, "eighteenth": 18,
    "nineteenth": 19, "twentieth": 20, "thirtieth": 30,
}
_ORDINAL_WORDS = re.compile(
    r"\b(?:(twenty|thirty)[\s-])?(" + "|".join(sorted(_ORDINALS, key=len, reverse=True)) + r")\b"
)


def _ordinals_to_digits(text: str) -> str:
    """'the fourth of december' -> 'the 4th of december'; 'twenty-first' -> '21st'."""

    def replace(match: re.Match[str]) -> str:
        tens = {"twenty": 20, "thirty": 30}.get(match.group(1) or "", 0)
        return f"{tens + _ORDINALS[match.group(2)]}th"

    return _ORDINAL_WORDS.sub(replace, text)


def parse_due(words: str, sent_at: datetime, tz: tzinfo) -> ParsedDate | None:
    """Turn due words into a moment, relative to when the message was sent.

    An explicit date ("12th December, 2025", "the seventh of December") beats a weekday
    next to it. With no time given, the deadline is the end of that day (23:59).
    """
    text = _ordinals_to_digits(words.lower())
    base = sent_at.astimezone(tz).date()
    day = _explicit_day(text, base) or _relative_day(text, base)
    if day is None:
        return None
    clock = _clock(text)
    when = datetime.combine(day, clock or time(23, 59), tzinfo=tz)
    return ParsedDate(when=when, has_time=clock is not None)
