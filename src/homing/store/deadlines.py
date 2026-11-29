"""Deadlines, claims, details (class updates) and deliveries. Part of Store (store/repo.py); every SQL statement lives in store/."""

from __future__ import annotations

import sqlite3
from datetime import datetime

from homing.store.common import iso


class DeadlinesStore:
    _conn: sqlite3.Connection

    def find_deadline(self, course: str, item: str) -> sqlite3.Row | None:
        return self._conn.execute(
            "SELECT * FROM deadlines WHERE course = ? AND item = ?", (course, item)
        ).fetchone()

    def create_deadline(self, course: str, item: str, updated_at: datetime) -> int:
        cursor = self._conn.execute(
            "INSERT INTO deadlines (course, item, status, updated_at) VALUES (?, ?, 'undated', ?)",
            (course, item, iso(updated_at)),
        )
        return int(cursor.lastrowid)

    def update_deadline(
        self,
        deadline_id: int,
        *,
        status: str,
        planning_due_at: datetime | None,
        settled_due_at: datetime | None,
        updated_at: datetime,
    ) -> None:
        self._conn.execute(
            "UPDATE deadlines SET status = ?, planning_due_at = ?, settled_due_at = ?, updated_at = ? "
            "WHERE id = ?",
            (
                status,
                iso(planning_due_at) if planning_due_at else None,
                iso(settled_due_at) if settled_due_at else None,
                iso(updated_at),
                deadline_id,
            ),
        )

    def deadlines_for(self, course: str, item: str, channel: str | None = None) -> list[sqlite3.Row]:
        """Deadlines for this course and kind of work, newest discussion first, with when that was.

        With a channel, only deadlines discussed in that group count (for replies with no course).
        """
        where = "d.item = ?" + (" AND m.channel = ?" if channel else " AND d.course = ?")
        params = (item, channel) if channel else (item, course)
        return self._conn.execute(
            "SELECT d.*, MAX(m.sent_at) AS last_claim_at FROM deadlines d "
            "JOIN claims c ON c.deadline_id = d.id JOIN messages m ON m.id = c.message_id "
            f"WHERE {where} GROUP BY d.id ORDER BY last_claim_at DESC",
            params,
        ).fetchall()

    def deadlines_in_channel(self, channel: str) -> list[sqlite3.Row]:
        """Every deadline discussed in a group, newest discussion first."""
        return self._conn.execute(
            "SELECT d.*, MAX(m.sent_at) AS last_claim_at FROM deadlines d "
            "JOIN claims c ON c.deadline_id = d.id JOIN messages m ON m.id = c.message_id "
            "WHERE m.channel = ? GROUP BY d.id ORDER BY last_claim_at DESC",
            (channel,),
        ).fetchall()

    def recent_deadline_in_channel(self, item: str, channel: str, since: datetime) -> sqlite3.Row | None:
        """The deadline for this kind of work most recently discussed in this group since a time."""
        return self._conn.execute(
            "SELECT d.* FROM deadlines d JOIN claims c ON c.deadline_id = d.id "
            "JOIN messages m ON m.id = c.message_id "
            "WHERE d.item = ? AND m.channel = ? AND m.sent_at >= ? "
            "ORDER BY m.sent_at DESC LIMIT 1",
            (item, channel, iso(since)),
        ).fetchone()

    def deadline(self, deadline_id: int) -> sqlite3.Row:
        return self._conn.execute("SELECT * FROM deadlines WHERE id = ?", (deadline_id,)).fetchone()

    def all_deadlines(self) -> list[sqlite3.Row]:
        return self._conn.execute(
            "SELECT d.*, (SELECT COUNT(*) FROM claims c WHERE c.deadline_id = d.id) AS claim_count "
            "FROM deadlines d ORDER BY COALESCE(d.planning_due_at, '9999'), d.course, d.item"
        ).fetchall()

    def add_claim(
        self,
        *,
        deadline_id: int,
        message_id: str,
        due_text: str,
        due_at: datetime | None,
        basis: str,
        direction: str,
        quote: str,
    ) -> int | None:
        """None if this message already backs this deadline."""
        exists = self._conn.execute(
            "SELECT 1 FROM claims WHERE deadline_id = ? AND message_id = ?", (deadline_id, message_id)
        ).fetchone()
        if exists:
            return None
        cursor = self._conn.execute(
            "INSERT INTO claims (deadline_id, message_id, due_text, due_at, basis, direction, quote) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (deadline_id, message_id, due_text, iso(due_at) if due_at else None, basis, direction, quote),
        )
        return int(cursor.lastrowid)

    def set_claim_weight(self, claim_id: int, weight: int) -> None:
        self._conn.execute("UPDATE claims SET weight = ? WHERE id = ?", (weight, claim_id))

    def claims_for(self, deadline_id: int) -> list[sqlite3.Row]:
        return self._conn.execute(
            "SELECT c.*, m.sender, m.sent_at, m.channel, m.text, m.attachments, s.kind "
            "FROM claims c JOIN messages m ON m.id = c.message_id "
            "LEFT JOIN sortings s ON s.message_id = c.message_id "
            "WHERE c.deadline_id = ? ORDER BY m.sent_at",
            (deadline_id,),
        ).fetchall()

    def clear_deadlines(self) -> None:
        """Only for rebuilding. Cases keep pointing at old ids until relink_case() moves them."""
        self._conn.execute("PRAGMA foreign_keys = OFF")
        try:
            self._conn.execute("DELETE FROM claims")
            self._conn.execute("DELETE FROM deadlines")
        finally:
            self._conn.execute("PRAGMA foreign_keys = ON")

    def case_links(self) -> list[sqlite3.Row]:
        """Each case with the course and kind of work of its deadline, so a rebuild can find it again."""
        return self._conn.execute(
            "SELECT c.id, d.course, d.item FROM cases c JOIN deadlines d ON d.id = c.deadline_id"
        ).fetchall()

    def extra_claims(self) -> list[sqlite3.Row]:
        """Claims that didn't come from a checked label (a case added them), which a rebuild must keep."""
        return self._conn.execute(
            "SELECT c.*, d.course, d.item FROM claims c JOIN deadlines d ON d.id = c.deadline_id "
            "WHERE NOT EXISTS (SELECT 1 FROM sortings s WHERE s.message_id = c.message_id AND s.verified = 1 "
            "AND s.kind IN ('deadline', 'change')) ORDER BY c.id"
        ).fetchall()

    def relink_case(self, case_id: int, deadline_id: int | None) -> bool:
        """Point a case at its rebuilt deadline. With no deadline (or one already taken), the case goes."""
        taken = deadline_id is not None and self._conn.execute(
            "SELECT 1 FROM cases WHERE deadline_id = ? AND id != ?", (deadline_id, case_id)
        ).fetchone()
        if deadline_id is None or taken:
            self._conn.execute("DELETE FROM case_steps WHERE case_id = ?", (case_id,))
            self._conn.execute("DELETE FROM cases WHERE id = ?", (case_id,))
            return False
        self._conn.execute("UPDATE cases SET deadline_id = ? WHERE id = ?", (deadline_id, case_id))
        return True

    def deadlines_due_between(self, start: datetime, end: datetime) -> list[sqlite3.Row]:
        """Deadlines to plan for in a window, including disputed and cancelled ones."""
        return self._conn.execute(
            "SELECT * FROM deadlines WHERE planning_due_at >= ? AND planning_due_at < ? "
            "ORDER BY planning_due_at",
            (iso(start), iso(end)),
        ).fetchall()

    def add_detail(self, *, course: str, message_id: str, quote: str, summary: str) -> None:
        exists = self._conn.execute(
            "SELECT 1 FROM details WHERE message_id = ? AND summary = ?", (message_id, summary)
        ).fetchone()
        if not exists:
            self._conn.execute(
                "INSERT INTO details (course, message_id, quote, summary) VALUES (?, ?, ?, ?)",
                (course, message_id, quote, summary),
            )

    def class_updates_for(self, course: str, since: datetime, *, before: datetime | None = None) -> list[sqlite3.Row]:
        """Class updates about a course posted in a window, oldest first, with who said them, where,
        and whether the student was already alerted to it."""
        sql = ("SELECT d.*, m.sender, m.channel, m.sent_at, m.text, EXISTS (SELECT 1 FROM details a WHERE "
               "a.message_id = d.message_id AND a.summary = 'class_alerted') AS alerted "
               "FROM details d JOIN messages m ON m.id = d.message_id "
               "WHERE d.summary = 'class_update' AND d.course = ? AND m.sent_at >= ?")
        params: list = [course, iso(since)]
        if before is not None:
            sql += " AND m.sent_at < ?"
            params.append(iso(before))
        return self._conn.execute(sql + " ORDER BY m.sent_at", params).fetchall()

    def add_delivery(
        self, *, kind: str, sent_at: datetime, text: str, telegram_message_id: str, run_id: str | None
    ) -> None:
        self._conn.execute(
            "INSERT INTO deliveries (kind, sent_at, text, telegram_message_id, run_id) VALUES (?, ?, ?, ?, ?)",
            (kind, iso(sent_at), text, telegram_message_id, run_id),
        )

    def deadlines_claimed_by(self, message_id: str) -> list[int]:
        """The deadlines this message is a claim for (its due date, a change…)."""
        return [row[0] for row in self._conn.execute(
            "SELECT DISTINCT deadline_id FROM claims WHERE message_id = ?", (message_id,))]

    def deadlines_discussed_in(self, channel: str, since: datetime, before: datetime) -> list[int]:
        """Deadlines that had a claim posted in this group in the window, most recently discussed first."""
        return [row[0] for row in self._conn.execute(
            "SELECT c.deadline_id, MAX(m.sent_at) AS last FROM claims c JOIN messages m ON m.id = c.message_id "
            "WHERE m.channel = ? AND m.sent_at >= ? AND m.sent_at < ? GROUP BY c.deadline_id ORDER BY last DESC",
            (channel, iso(since), iso(before)))]

    def details_with(self, summary: str) -> list[sqlite3.Row]:
        return self._conn.execute("SELECT * FROM details WHERE summary = ? ORDER BY id", (summary,)).fetchall()

    def deliveries_since(self, kind: str, since: datetime) -> int:
        return self._conn.execute(
            "SELECT COUNT(*) FROM deliveries WHERE kind = ? AND sent_at >= ?", (kind, iso(since))
        ).fetchone()[0]
