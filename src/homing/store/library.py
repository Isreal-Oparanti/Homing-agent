"""The library: materials, their pages and notes, and full-text search. Part of Store (store/repo.py); every SQL statement lives in store/."""

from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime

from homing.records import Page
from homing.store.common import fts_query, iso


class LibraryStore:
    _conn: sqlite3.Connection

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
