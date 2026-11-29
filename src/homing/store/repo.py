"""Reading and writing the database. Every SQL statement in the app lives in store/.

Store is one class made of topic parts: messages and the profile here; deadlines, the library,
cases and model calls in their own modules.
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Any

from homing.records import Message
from homing.store.cases import CasesStore
from homing.store.common import fts_query, iso, message_from_row
from homing.store.db import connect, message_index_text
from homing.store.deadlines import DeadlinesStore
from homing.store.library import LibraryStore
from homing.store.models import ModelsStore

__all__ = ["Store", "fts_query", "iso"]


class Store(DeadlinesStore, LibraryStore, CasesStore, ModelsStore):
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    @classmethod
    def open(cls, path: Path) -> Store:
        return cls(connect(path))

    def close(self) -> None:
        self._conn.close()

    def add_message(self, message: Message, seen_at: datetime, *, index: bool = True) -> bool:
        """Store a message once. Returns False if it was already stored.

        index=False keeps it out of message search: used for a library page stored as a
        message so it can back a deadline claim, whose text is already in page search.
        """
        attachments = [
            {**asdict(a), "kind": str(a.kind)} for a in message.attachments
        ]
        cursor = self._conn.execute(
            "INSERT OR IGNORE INTO messages (id, source, channel, sender, sent_at, text, "
            "attachments, is_system, is_deleted, is_edited, seen_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                message.id,
                message.source,
                message.channel,
                message.sender,
                iso(message.sent_at),
                message.text,
                json.dumps(attachments, ensure_ascii=False),
                int(message.is_system),
                int(message.is_deleted),
                int(message.is_edited),
                iso(seen_at),
            ),
        )
        is_new = cursor.rowcount == 1
        if is_new and index and not message.is_system and not message.is_deleted:
            self._conn.execute(
                "INSERT INTO message_index (text, message_id) VALUES (?, ?)",
                (message_index_text(message.text, json.dumps(attachments)), message.id),
            )
        return is_new

    def message_count(self) -> int:
        return self._conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0]

    def messages(self, channel: str | None = None) -> list[Message]:
        """Stored messages in time order, optionally for one channel."""
        sql = "SELECT * FROM messages"
        params: tuple = ()
        if channel is not None:
            sql += " WHERE channel = ?"
            params = (channel,)
        rows = self._conn.execute(sql + " ORDER BY sent_at, channel", params).fetchall()
        return [message_from_row(row) for row in rows]

    def senders(self) -> list[str]:
        """Everyone who has written a message Homing holds (for masking a case file)."""
        return [row[0] for row in self._conn.execute(
            "SELECT DISTINCT sender FROM messages WHERE sender IS NOT NULL AND source != 'library'"
        )]

    def channels(self) -> list[str]:
        return [row[0] for row in self._conn.execute("SELECT DISTINCT channel FROM messages ORDER BY channel")]

    def set_flags(self, message_id: str, flags: list[str]) -> None:
        self._conn.execute(
            "UPDATE messages SET flags = ? WHERE id = ?", (json.dumps(flags), message_id)
        )

    def save_sorting(
        self,
        *,
        message_id: str,
        kind: str,
        course: str,
        quote: str,
        fields: dict[str, Any],
        model: str,
        verified: bool,
        dropped_reason: str,
    ) -> None:
        self._conn.execute(
            "INSERT OR REPLACE INTO sortings (message_id, kind, course, quote, fields, model, "
            "verified, dropped_reason) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                message_id,
                kind,
                course,
                quote,
                json.dumps(fields, ensure_ascii=False, default=str),
                model,
                int(verified),
                dropped_reason or None,
            ),
        )

    def message_outcome(self, message_id: str) -> sqlite3.Row | None:
        """What happened to one message: its label, whether code accepted it, and its flags."""
        return self._conn.execute(
            "SELECT s.kind, s.verified, s.dropped_reason, m.flags FROM messages m "
            "LEFT JOIN sortings s ON s.message_id = m.id WHERE m.id = ?",
            (message_id,),
        ).fetchone()

    def delivery_texts(self) -> list[str]:
        return [row[0] for row in self._conn.execute("SELECT text FROM deliveries")]

    def latest_message_at(self) -> datetime | None:
        """When the newest message from a group was sent (a library page doesn't count)."""
        row = self._conn.execute("SELECT MAX(sent_at) FROM messages WHERE source != 'library'").fetchone()
        return datetime.fromisoformat(row[0].replace("Z", "+00:00")) if row and row[0] else None

    def is_sorted(self, message_id: str) -> bool:
        return (
            self._conn.execute("SELECT 1 FROM sortings WHERE message_id = ?", (message_id,)).fetchone()
            is not None
        )

    def verified_sortings(self, kinds: tuple[str, ...]) -> list[sqlite3.Row]:
        """Checked sortings of these kinds, with their messages, in message time order."""
        marks = ",".join("?" for _ in kinds)
        return self._conn.execute(
            f"SELECT s.*, m.sent_at FROM sortings s JOIN messages m ON m.id = s.message_id "
            f"WHERE s.verified = 1 AND s.kind IN ({marks}) ORDER BY m.sent_at, m.channel",
            kinds,
        ).fetchall()

    def message(self, message_id: str) -> Message | None:
        row = self._conn.execute("SELECT * FROM messages WHERE id = ?", (message_id,)).fetchone()
        return message_from_row(row) if row else None

    def get_profile(self, key: str, default: Any = None) -> Any:
        row = self._conn.execute("SELECT value FROM profile WHERE key = ?", (key,)).fetchone()
        return json.loads(row[0]) if row else default

    def set_profile(self, key: str, value: Any, *, sure: bool) -> None:
        self._conn.execute(
            "INSERT OR REPLACE INTO profile (key, value, sure) VALUES (?, ?, ?)",
            (key, json.dumps(value, ensure_ascii=False), int(sure)),
        )

    def count(self, table: str) -> int:
        if table not in ("messages", "sortings", "deadlines", "claims", "materials", "deliveries"):
            raise ValueError(table)
        return self._conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]

    def start_run(self, run_id: str, started_at: datetime, trace_path: Path) -> None:
        self._conn.execute(
            "INSERT INTO runs (id, started_at, status, trace_path) VALUES (?, ?, 'running', ?)",
            (run_id, iso(started_at), str(trace_path)),
        )

    def end_run(self, run_id: str, ended_at: datetime, status: str, reason: str) -> None:
        self._conn.execute(
            "UPDATE runs SET ended_at = ?, status = ?, reason = ? WHERE id = ?",
            (iso(ended_at), status, reason, run_id),
        )
