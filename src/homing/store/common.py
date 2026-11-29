"""Helpers shared by the store's parts: the one time format, safe search queries, rows to records."""

from __future__ import annotations

import json
import re
import sqlite3
from datetime import UTC, datetime

from homing.records import Attachment, AttachmentKind, Message

_STOPWORDS = frozenset(
    "a an and are as at be by for from has have in is it its of on or that the this to was were will with "
    "what when where which who how do does did i you we".split()
)


def fts_query(text: str) -> str | None:
    """A search box query as a safe FTS5 query: each word quoted, any ending allowed, any word matching.

    Quoting every word means no input, from the student or a model, can be read as FTS
    syntax (AND, NEAR, column filters) or break the query.
    """
    words = [w for w in re.findall(r"\w+", text.lower()) if len(w) > 1 and w not in _STOPWORDS]
    words = list(dict.fromkeys(words))[:12]
    return " OR ".join(f'"{word}"*' for word in words) if words else None


def message_from_row(row: sqlite3.Row) -> Message:
    attachments = tuple(
        Attachment(
            filename=a.get("filename"),
            kind=AttachmentKind(a.get("kind", "other")),
            included=bool(a.get("included")),
            location=a.get("location"),
            display_name=a.get("display_name"),
        )
        for a in json.loads(row["attachments"])
    )
    return Message(
        id=row["id"],
        source=row["source"],
        channel=row["channel"],
        sender=row["sender"],
        sent_at=datetime.fromisoformat(row["sent_at"].replace("Z", "+00:00")),
        text=row["text"],
        attachments=attachments,
        is_system=bool(row["is_system"]),
        is_deleted=bool(row["is_deleted"]),
        is_edited=bool(row["is_edited"]),
    )


def iso(moment: datetime) -> str:
    """UTC, to the second, with a Z: the one time format in the database and traces."""
    if moment.tzinfo is None:
        raise ValueError("refusing to store a time without a time zone")
    return moment.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
