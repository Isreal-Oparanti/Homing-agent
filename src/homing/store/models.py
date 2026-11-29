"""Model calls and the answer cache. Part of Store (store/repo.py); every SQL statement lives in store/."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from typing import Any

from homing.store.common import iso


class ModelsStore:
    _conn: sqlite3.Connection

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

    def cache_entries(self) -> list[tuple[str, Any]]:
        """Every cached answer, oldest first (for recording the demo)."""
        rows = self._conn.execute("SELECT cache_key, response FROM model_cache ORDER BY created_at").fetchall()
        return [(row[0], json.loads(row[1])) for row in rows]
