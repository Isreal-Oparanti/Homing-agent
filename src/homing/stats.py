"""Count what's in a set of chat exports.

These counts are what the README's problem statement quotes. They hold no
names and no message text, so they're safe to share.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime

from homing.records import AttachmentKind, Message

# CSC 505, CSC505, csc505. A spaced code must be in capitals, so ordinary
# words followed by a number ("for 200 level") aren't counted.
_COURSE = re.compile(r"\b([A-Za-z]{3}) ?(\d{3})\b")


def course_codes(text: str) -> set[str]:
    codes = set()
    for match in _COURSE.finditer(text):
        letters, digits = match[1], match[2]
        if " " in match[0] and not letters.isupper():
            continue
        codes.add(f"{letters.upper()} {digits}")
    return codes


@dataclass
class ChannelStats:
    channel: str
    messages: int = 0
    system_lines: int = 0
    deleted: int = 0
    people: int = 0
    first: datetime | None = None
    last: datetime | None = None
    active_days: int = 0
    attachments: Counter[str] = field(default_factory=Counter)
    media_left_out: int = 0
    documents_included: int = 0
    course_codes: Counter[str] = field(default_factory=Counter)

    @property
    def span_days(self) -> int:
        if self.first is None or self.last is None:
            return 0
        return (self.last.date() - self.first.date()).days + 1

    @property
    def per_day(self) -> float:
        return self.messages / self.span_days if self.span_days else 0.0


def summarize(channel: str, messages: Iterable[Message]) -> ChannelStats:
    stats = ChannelStats(channel=channel)
    senders: set[str] = set()
    days: set = set()
    for message in messages:
        if message.is_system:
            stats.system_lines += 1
            continue
        if message.is_deleted:
            stats.deleted += 1
            continue
        stats.messages += 1
        if message.sender:
            senders.add(message.sender)
        days.add(message.sent_at.date())
        stats.first = message.sent_at if stats.first is None else min(stats.first, message.sent_at)
        stats.last = message.sent_at if stats.last is None else max(stats.last, message.sent_at)

        codes = course_codes(message.text)
        for attachment in message.attachments:
            stats.attachments[attachment.kind] += 1
            if not attachment.included:
                stats.media_left_out += 1
            if attachment.kind is AttachmentKind.DOCUMENT and attachment.included:
                stats.documents_included += 1
            if attachment.display_name:
                codes |= course_codes(attachment.display_name)
        stats.course_codes.update(codes)
    stats.people = len(senders)
    stats.active_days = len(days)
    return stats


def format_stats(stats: ChannelStats, label: str | None = None) -> str:
    kinds = stats.attachments
    lines = [f"{label or stats.channel}"]
    if not stats.messages:
        lines.append("  no messages from people")
        return "\n".join(lines)
    lines.append(
        f"  messages from people: {stats.messages:,} over {stats.span_days} days "
        f"({stats.per_day:.1f} a day; {stats.active_days} days had messages)"
    )
    lines.append(f"  from {stats.first:%d %b %Y} to {stats.last:%d %b %Y}")
    lines.append(f"  people who posted: {stats.people}")
    lines.append(
        f"  documents shared: {kinds[AttachmentKind.DOCUMENT]} "
        f"({stats.documents_included} included in this export)"
    )
    lines.append(
        f"  images {kinds[AttachmentKind.IMAGE]}, voice notes and audio {kinds[AttachmentKind.AUDIO]}, "
        f"videos {kinds[AttachmentKind.VIDEO]}, stickers {kinds[AttachmentKind.STICKER]}, "
        f"media of unknown kind {kinds[AttachmentKind.OTHER]}"
    )
    lines.append(f"  media left out of the export: {stats.media_left_out}")
    lines.append(f"  deleted messages: {stats.deleted}")
    top = ", ".join(f"{code} {count}" for code, count in stats.course_codes.most_common(12))
    lines.append(f"  messages naming a course code: {top or 'none'}")
    return "\n".join(lines)
