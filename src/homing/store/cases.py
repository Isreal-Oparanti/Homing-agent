"""Cases (one per test, exam or assignment) and their steps. Part of Store (store/repo.py); every SQL statement lives in store/."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from typing import Any

from homing.store.common import iso


class CasesStore:
    _conn: sqlite3.Connection

    def open_case(self, deadline_id: int, goal: str, at: datetime) -> int:
        """The case for this deadline, opened if there isn't one yet."""
        self._conn.execute(
            "INSERT OR IGNORE INTO cases (deadline_id, status, goal, opened_at, updated_at) VALUES (?, 'open', ?, ?, ?)",
            (deadline_id, goal, iso(at), iso(at)),
        )
        return self._conn.execute("SELECT id FROM cases WHERE deadline_id = ?", (deadline_id,)).fetchone()[0]

    def case(self, case_id: int) -> sqlite3.Row | None:
        return self._conn.execute("SELECT * FROM cases WHERE id = ?", (case_id,)).fetchone()

    def case_for_deadline(self, deadline_id: int) -> sqlite3.Row | None:
        return self._conn.execute("SELECT * FROM cases WHERE deadline_id = ?", (deadline_id,)).fetchone()

    def all_cases(self) -> list[sqlite3.Row]:
        return self._conn.execute(
            "SELECT c.*, d.course, d.item, d.status AS deadline_status, d.planning_due_at FROM cases c "
            "JOIN deadlines d ON d.id = c.deadline_id ORDER BY COALESCE(d.planning_due_at, '9999'), c.id"
        ).fetchall()

    def update_case(self, case_id: int, at: datetime, **fields: Any) -> None:
        allowed = {"status", "plan", "notebook", "kit_path", "reason", "runs", "tokens"}
        if not fields or set(fields) - allowed:
            raise ValueError(f"can't update case fields {sorted(set(fields) - allowed)}")
        values = [json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else v for v in fields.values()]
        sets = ", ".join(f"{name} = ?" for name in fields)
        self._conn.execute(f"UPDATE cases SET {sets}, updated_at = ? WHERE id = ?", (*values, iso(at), case_id))

    def add_case_step(
        self, case_id: int, *, run: int, n: int, thought: str, tool: str, args: dict, ok: bool, result: str, at: datetime
    ) -> None:
        self._conn.execute(
            "INSERT INTO case_steps (case_id, run, n, thought, tool, args, ok, result, at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (case_id, run, n, thought, tool, json.dumps(args, ensure_ascii=False), int(ok), result, iso(at)),
        )

    def case_steps(self, case_id: int) -> list[sqlite3.Row]:
        return self._conn.execute(
            "SELECT * FROM case_steps WHERE case_id = ? ORDER BY run, n", (case_id,)
        ).fetchall()
