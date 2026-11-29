"""Reading and writing the database. Every SQL statement in the app lives here."""

from __future__ import annotations

import json
import re
import sqlite3
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from homing.records import Attachment, AttachmentKind, Message, Page
from homing.store.db import connect, message_index_text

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


def _message_from_row(row: sqlite3.Row) -> Message:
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


class Store:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    @classmethod
    def open(cls, path: Path) -> Store:
        return cls(connect(path))

    def close(self) -> None:
        self._conn.close()

    # Messages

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
        return [_message_from_row(row) for row in rows]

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

    # Sortings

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
        return _message_from_row(row) if row else None

    # Profile (what setup worked out)

    def get_profile(self, key: str, default: Any = None) -> Any:
        row = self._conn.execute("SELECT value FROM profile WHERE key = ?", (key,)).fetchone()
        return json.loads(row[0]) if row else default

    def set_profile(self, key: str, value: Any, *, sure: bool) -> None:
        self._conn.execute(
            "INSERT OR REPLACE INTO profile (key, value, sure) VALUES (?, ?, ?)",
            (key, json.dumps(value, ensure_ascii=False), int(sure)),
        )

    # Deadlines and claims. Deadlines are never deleted by a claim; clear_deadlines() is
    # only for rebuilding this derived data from the checked sortings.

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

    # Details: things said that matter, such as class updates (venue, time, cancelled)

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
        """Class updates about a course posted in a window, oldest first, with who said them and where."""
        sql = ("SELECT d.*, m.sender, m.channel, m.sent_at FROM details d JOIN messages m ON m.id = d.message_id "
               "WHERE d.summary = 'class_update' AND d.course = ? AND m.sent_at >= ?")
        params: list = [course, iso(since)]
        if before is not None:
            sql += " AND m.sent_at < ?"
            params.append(iso(before))
        return self._conn.execute(sql + " ORDER BY m.sent_at", params).fetchall()

    # Deliveries (everything sent to the student)

    def add_delivery(
        self, *, kind: str, sent_at: datetime, text: str, telegram_message_id: str, run_id: str | None
    ) -> None:
        self._conn.execute(
            "INSERT INTO deliveries (kind, sent_at, text, telegram_message_id, run_id) VALUES (?, ?, ?, ?, ?)",
            (kind, iso(sent_at), text, telegram_message_id, run_id),
        )

    def deliveries_since(self, kind: str, since: datetime) -> int:
        return self._conn.execute(
            "SELECT COUNT(*) FROM deliveries WHERE kind = ? AND sent_at >= ?", (kind, iso(since))
        ).fetchone()[0]

    def count(self, table: str) -> int:
        if table not in ("messages", "sortings", "deadlines", "claims", "materials", "deliveries"):
            raise ValueError(table)
        return self._conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]

    # Materials (the library)

    def material_by_sha(self, sha256: str) -> sqlite3.Row | None:
        return self._conn.execute("SELECT * FROM materials WHERE sha256 = ?", (sha256,)).fetchone()

    def material_posted_again(self, material_id: int) -> int:
        self._conn.execute(
            "UPDATE materials SET times_posted = times_posted + 1 WHERE id = ?", (material_id,)
        )
        return self._conn.execute(
            "SELECT times_posted FROM materials WHERE id = ?", (material_id,)
        ).fetchone()[0]

    def materials_in_course(self, course: str) -> list[sqlite3.Row]:
        """Each material, with replaced_by set when a newer version has replaced it."""
        return self._conn.execute(
            "SELECT m.*, (SELECT n.id FROM materials n WHERE n.replaces_id = m.id) AS replaced_by "
            "FROM materials m WHERE m.course = ? ORDER BY m.id",
            (course,),
        ).fetchall()

    def add_material(
        self,
        *,
        course: str,
        sha256: str,
        display_name: str,
        path: str,
        first_message_id: str | None,
        replaces_id: int | None,
        added_at: datetime | None = None,
    ) -> int:
        cursor = self._conn.execute(
            "INSERT INTO materials (course, sha256, display_name, path, first_message_id, replaces_id, added_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (course, sha256, display_name, path, first_message_id, replaces_id, iso(added_at or datetime.now(UTC))),
        )
        return int(cursor.lastrowid)

    def materials_added_since(self, since: datetime) -> list[sqlite3.Row]:
        return self._conn.execute(
            "SELECT * FROM materials WHERE added_at >= ? ORDER BY course, added_at", (iso(since),)
        ).fetchall()

    def latest_materials(self, course: str, limit: int = 3) -> list[sqlite3.Row]:
        return self._conn.execute(
            "SELECT m.* FROM materials m WHERE m.course = ? "
            "AND NOT EXISTS (SELECT 1 FROM materials n WHERE n.replaces_id = m.id) "
            "ORDER BY m.id DESC LIMIT ?",
            (course, limit),
        ).fetchall()

    def deadlines_due_between(self, start: datetime, end: datetime) -> list[sqlite3.Row]:
        """Deadlines to plan for in a window, including disputed and cancelled ones."""
        return self._conn.execute(
            "SELECT * FROM deadlines WHERE planning_due_at >= ? AND planning_due_at < ? "
            "ORDER BY planning_due_at",
            (iso(start), iso(end)),
        ).fetchall()

    def all_materials(self) -> list[sqlite3.Row]:
        return self._conn.execute(
            "SELECT m.*, (SELECT n.id FROM materials n WHERE n.replaces_id = m.id) AS replaced_by, "
            "(SELECT 1 FROM notes t WHERE t.material_id = m.id) AS has_notes "
            "FROM materials m ORDER BY m.course, m.id"
        ).fetchall()

    def material(self, material_id: int) -> sqlite3.Row | None:
        return self._conn.execute(
            "SELECT m.*, (SELECT n.id FROM materials n WHERE n.replaces_id = m.id) AS replaced_by "
            "FROM materials m WHERE m.id = ?",
            (material_id,),
        ).fetchone()

    def material_by_text_sha(self, text_sha: str) -> sqlite3.Row | None:
        return self._conn.execute(
            "SELECT * FROM materials WHERE text_sha = ? ORDER BY id LIMIT 1", (text_sha,)
        ).fetchone()

    def materials_to_read(self) -> list[sqlite3.Row]:
        """Files filed before reading existed, oldest first so older versions are read first."""
        return self._conn.execute("SELECT * FROM materials WHERE read_status IS NULL ORDER BY id").fetchall()

    def materials_without_notes(self) -> list[sqlite3.Row]:
        return self._conn.execute(
            "SELECT m.* FROM materials m WHERE m.read_status = 'read' "
            "AND NOT EXISTS (SELECT 1 FROM notes t WHERE t.material_id = m.id) ORDER BY m.id"
        ).fetchall()

    # Pages (what's inside each file) and notes

    def save_reading(
        self,
        material_id: int,
        *,
        status: str,
        reason: str,
        unit: str,
        pages: list[Page] | tuple[Page, ...],
        text_sha: str | None,
        flags: list[str] | tuple[str, ...],
        flagged: list[int] | tuple[int, ...],
    ) -> None:
        """Store a file's reading, replacing any earlier one, and index its pages for search."""
        self._conn.execute("BEGIN")
        try:
            self._conn.execute("DELETE FROM pages WHERE material_id = ?", (material_id,))
            self._conn.execute("DELETE FROM page_index WHERE material_id = ?", (material_id,))
            self._conn.executemany(
                "INSERT INTO pages (material_id, number, text) VALUES (?, ?, ?)",
                [(material_id, page.number, page.text) for page in pages],
            )
            self._conn.executemany(
                "INSERT INTO page_index (text, material_id, number) VALUES (?, ?, ?)",
                [(page.text, material_id, page.number) for page in pages],
            )
            self._conn.execute(
                "UPDATE materials SET read_status = ?, read_reason = ?, page_unit = ?, page_count = ?, "
                "text_sha = ?, read_flags = ?, flagged_pages = ? WHERE id = ?",
                (status, reason or None, unit, len(pages), text_sha, json.dumps(list(flags), ensure_ascii=False),
                 json.dumps(list(flagged)), material_id),
            )
            self._conn.execute("COMMIT")
        except BaseException:
            self._conn.execute("ROLLBACK")
            raise

    def pages_of(self, material_id: int) -> list[Page]:
        rows = self._conn.execute(
            "SELECT number, text FROM pages WHERE material_id = ? ORDER BY number", (material_id,)
        ).fetchall()
        return [Page(row["number"], row["text"]) for row in rows]

    def set_changes(self, material_id: int, changes: dict) -> None:
        self._conn.execute("UPDATE materials SET changes = ? WHERE id = ?", (json.dumps(changes), material_id))

    def save_notes(
        self, material_id: int, *, model: str, notes: dict, dropped: list[dict], pages_read: list[int],
        written_at: datetime,
    ) -> None:
        self._conn.execute(
            "INSERT OR REPLACE INTO notes (material_id, model, notes, dropped, pages_read, written_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (material_id, model, json.dumps(notes, ensure_ascii=False), json.dumps(dropped, ensure_ascii=False),
             json.dumps(pages_read), iso(written_at)),
        )

    def notes_for(self, material_id: int) -> dict | None:
        row = self._conn.execute("SELECT * FROM notes WHERE material_id = ?", (material_id,)).fetchone()
        if row is None:
            return None
        return {
            "model": row["model"],
            "written_at": row["written_at"],
            "pages_read": json.loads(row["pages_read"]),
            "dropped": json.loads(row["dropped"]),
            **json.loads(row["notes"]),
        }

    # Search, over what's inside files and over every message

    def search_pages(self, query: str, *, limit: int = 8, course: str | None = None) -> list[sqlite3.Row]:
        match = fts_query(query)
        if match is None:
            return []
        where = " AND m.course = ?" if course else ""
        params: tuple = (match, course, limit) if course else (match, limit)
        return self._conn.execute(
            "SELECT page_index.material_id AS material_id, page_index.number AS number, "
            "snippet(page_index, 0, '«', '»', '…', 14) AS snippet, bm25(page_index) AS rank, "
            "m.display_name, m.course, m.page_unit, "
            "(SELECT n.id FROM materials n WHERE n.replaces_id = m.id) AS replaced_by "
            "FROM page_index JOIN materials m ON m.id = page_index.material_id "
            f"WHERE page_index MATCH ?{where} ORDER BY replaced_by IS NOT NULL, rank LIMIT ?",  # current versions first
            params,
        ).fetchall()

    def search_messages(self, query: str, *, limit: int = 8, channel: str | None = None) -> list[sqlite3.Row]:
        match = fts_query(query)
        if match is None:
            return []
        where = " AND m.channel = ?" if channel else ""
        params: tuple = (match, channel, limit) if channel else (match, limit)
        return self._conn.execute(
            "SELECT message_index.message_id AS message_id, "
            "snippet(message_index, 0, '«', '»', '…', 14) AS snippet, bm25(message_index) AS rank, "
            "m.sender, m.channel, m.sent_at, m.text "
            "FROM message_index JOIN messages m ON m.id = message_index.message_id "
            f"WHERE message_index MATCH ?{where} ORDER BY rank LIMIT ?",
            params,
        ).fetchall()

    def indexed_messages(self) -> int:
        return self._conn.execute("SELECT COUNT(*) FROM message_index").fetchone()[0]

    # Cases (one per test, exam or assignment) and their steps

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
