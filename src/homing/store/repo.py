"""Reading and writing the database. Every SQL statement in the app lives here."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from homing.records import Message
from homing.store.db import connect


def iso(moment: datetime) -> str:
    """UTC, to the second, with a Z: the one time format in the database and traces."""
    if moment.tzinfo is None:
        raise ValueError("refusing to store a time without a time zone")
    return moment.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


class Store:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    @classmethod
    def open(cls, path: Path) -> Store:
        return cls(connect(path))

    def close(self) -> None:
        self._conn.close()

    # Messages

    def add_message(self, message: Message, seen_at: datetime) -> bool:
        """Store a message once. Returns False if it was already stored."""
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
        return cursor.rowcount == 1

    def message_count(self) -> int:
        return self._conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0]

    # Runs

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

    # Model calls and the cache

    def record_model_call(
        self,
        *,
        run_id: str | None,
        at: datetime,
        purpose: str,
        model: str,
        prompt_tokens: int,
        completion_tokens: int,
        reasoning_tokens: int,
        ms: int,
        attempts: int,
        cache_hit: bool,
        cache_key: str,
    ) -> None:
        self._conn.execute(
            "INSERT INTO model_calls (run_id, at, purpose, model, prompt_tokens, completion_tokens, "
            "reasoning_tokens, ms, attempts, cache_hit, cache_key) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                run_id,
                iso(at),
                purpose,
                model,
                prompt_tokens,
                completion_tokens,
                reasoning_tokens,
                ms,
                attempts,
                int(cache_hit),
                cache_key,
            ),
        )

    def tokens_used(self, run_id: str | None) -> int:
        row = self._conn.execute(
            "SELECT COALESCE(SUM(prompt_tokens + completion_tokens), 0) FROM model_calls "
            "WHERE run_id IS ?",
            (run_id,),
        ).fetchone()
        return int(row[0])

    def cache_get(self, key: str) -> Any | None:
        row = self._conn.execute(
            "SELECT response FROM model_cache WHERE cache_key = ?", (key,)
        ).fetchone()
        return json.loads(row[0]) if row else None

    def cache_put(self, key: str, value: Any, created_at: datetime) -> None:
        self._conn.execute(
            "INSERT OR REPLACE INTO model_cache (cache_key, response, created_at) VALUES (?, ?, ?)",
            (key, json.dumps(value, ensure_ascii=False), iso(created_at)),
        )
