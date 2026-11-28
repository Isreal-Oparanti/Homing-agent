"""Opening the database and bringing its schema up to date.

Each entry in MIGRATIONS runs once, in order, tracked by SQLite's user_version.
Never edit a migration that has shipped; add a new one.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

_V1 = """
CREATE TABLE messages (
    id          TEXT PRIMARY KEY,
    source      TEXT NOT NULL,
    channel     TEXT NOT NULL,
    sender      TEXT,
    sent_at     TEXT NOT NULL,
    text        TEXT NOT NULL,
    attachments TEXT NOT NULL DEFAULT '[]',
    is_system   INTEGER NOT NULL DEFAULT 0,
    is_deleted  INTEGER NOT NULL DEFAULT 0,
    is_edited   INTEGER NOT NULL DEFAULT 0,
    flags       TEXT NOT NULL DEFAULT '[]',
    seen_at     TEXT NOT NULL
);
CREATE INDEX messages_by_time ON messages (sent_at);
CREATE INDEX messages_by_channel ON messages (channel, sent_at);

CREATE TABLE sortings (
    message_id     TEXT PRIMARY KEY REFERENCES messages (id),
    kind           TEXT NOT NULL,
    course         TEXT,
    quote          TEXT,
    fields         TEXT NOT NULL DEFAULT '{}',
    model          TEXT,
    verified       INTEGER NOT NULL DEFAULT 0,
    dropped_reason TEXT
);

CREATE TABLE profile (
    key         TEXT PRIMARY KEY,
    value       TEXT NOT NULL,
    sure        INTEGER NOT NULL DEFAULT 0,
    asked_at    TEXT,
    answered_at TEXT
);

CREATE TABLE materials (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    course           TEXT,
    sha256           TEXT NOT NULL UNIQUE,
    display_name     TEXT NOT NULL,
    path             TEXT NOT NULL,
    first_message_id TEXT REFERENCES messages (id),
    replaces_id      INTEGER REFERENCES materials (id),
    times_posted     INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE deadlines (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    course          TEXT NOT NULL,
    item            TEXT NOT NULL,
    status          TEXT NOT NULL,
    planning_due_at TEXT,
    settled_due_at  TEXT,
    updated_at      TEXT NOT NULL
);

CREATE TABLE claims (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    deadline_id INTEGER NOT NULL REFERENCES deadlines (id),
    message_id  TEXT NOT NULL REFERENCES messages (id),
    due_text    TEXT,
    due_at      TEXT,
    basis       TEXT NOT NULL,
    direction   TEXT NOT NULL,
    quote       TEXT NOT NULL,
    weight      REAL NOT NULL DEFAULT 0
);

CREATE TABLE details (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    course     TEXT,
    message_id TEXT NOT NULL REFERENCES messages (id),
    quote      TEXT NOT NULL,
    summary    TEXT NOT NULL
);

CREATE TABLE deliveries (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    kind                TEXT NOT NULL,
    sent_at             TEXT NOT NULL,
    text                TEXT NOT NULL,
    telegram_message_id TEXT,
    run_id              TEXT
);

CREATE TABLE runs (
    id         TEXT PRIMARY KEY,
    started_at TEXT NOT NULL,
    ended_at   TEXT,
    status     TEXT NOT NULL,
    reason     TEXT,
    trace_path TEXT NOT NULL
);

CREATE TABLE model_calls (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id            TEXT,
    at                TEXT NOT NULL,
    purpose           TEXT NOT NULL,
    model             TEXT NOT NULL,
    prompt_tokens     INTEGER NOT NULL DEFAULT 0,
    completion_tokens INTEGER NOT NULL DEFAULT 0,
    reasoning_tokens  INTEGER NOT NULL DEFAULT 0,
    ms                INTEGER NOT NULL DEFAULT 0,
    attempts          INTEGER NOT NULL DEFAULT 1,
    cache_hit         INTEGER NOT NULL DEFAULT 0,
    cache_key         TEXT NOT NULL
);
CREATE INDEX model_calls_by_run ON model_calls (run_id);

CREATE TABLE model_cache (
    cache_key  TEXT PRIMARY KEY,
    response   TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""

_V2 = """
ALTER TABLE materials ADD COLUMN added_at TEXT;
"""

_V3 = """
CREATE INDEX IF NOT EXISTS claims_by_deadline ON claims (deadline_id);
CREATE INDEX IF NOT EXISTS claims_by_message ON claims (message_id);
CREATE INDEX IF NOT EXISTS deadlines_by_work ON deadlines (course, item);
CREATE INDEX IF NOT EXISTS deliveries_by_kind ON deliveries (kind, sent_at);
CREATE INDEX IF NOT EXISTS materials_by_course ON materials (course);
"""

# Layer 1, reading: each file's text by page, its notes, and full-text indexes over pages
# and messages (SQLite FTS5), so the agent can search everything it holds.
_V4 = """
ALTER TABLE materials ADD COLUMN read_status TEXT;
ALTER TABLE materials ADD COLUMN read_reason TEXT;
ALTER TABLE materials ADD COLUMN page_unit TEXT;
ALTER TABLE materials ADD COLUMN page_count INTEGER;
ALTER TABLE materials ADD COLUMN text_sha TEXT;
ALTER TABLE materials ADD COLUMN read_flags TEXT NOT NULL DEFAULT '[]';
ALTER TABLE materials ADD COLUMN flagged_pages TEXT NOT NULL DEFAULT '[]';
ALTER TABLE materials ADD COLUMN changes TEXT;
CREATE INDEX IF NOT EXISTS materials_by_text ON materials (text_sha);

CREATE TABLE pages (
    material_id INTEGER NOT NULL REFERENCES materials (id),
    number      INTEGER NOT NULL,
    text        TEXT NOT NULL,
    PRIMARY KEY (material_id, number)
);

CREATE TABLE notes (
    material_id INTEGER PRIMARY KEY REFERENCES materials (id),
    model       TEXT NOT NULL,
    notes       TEXT NOT NULL,
    dropped     TEXT NOT NULL DEFAULT '[]',
    pages_read  TEXT NOT NULL DEFAULT '[]',
    written_at  TEXT NOT NULL
);

CREATE VIRTUAL TABLE page_index USING fts5(
    text, material_id UNINDEXED, number UNINDEXED, tokenize = 'unicode61 remove_diacritics 2'
);
CREATE VIRTUAL TABLE message_index USING fts5(
    text, message_id UNINDEXED, tokenize = 'unicode61 remove_diacritics 2'
);
"""

# Layer 2, cases: one per test, exam or assignment, planned by the model step by step.
# notebook holds the facts the case has established, each with a checked quote.
_V5 = """
CREATE TABLE cases (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    deadline_id INTEGER NOT NULL UNIQUE REFERENCES deadlines (id),
    status      TEXT NOT NULL,
    goal        TEXT NOT NULL,
    plan        TEXT NOT NULL DEFAULT '[]',
    notebook    TEXT NOT NULL DEFAULT '[]',
    kit_path    TEXT,
    reason      TEXT,
    runs        INTEGER NOT NULL DEFAULT 0,
    tokens      INTEGER NOT NULL DEFAULT 0,
    opened_at   TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);

CREATE TABLE case_steps (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    case_id INTEGER NOT NULL REFERENCES cases (id),
    run     INTEGER NOT NULL,
    n       INTEGER NOT NULL,
    thought TEXT NOT NULL,
    tool    TEXT NOT NULL,
    args    TEXT NOT NULL,
    ok      INTEGER NOT NULL,
    result  TEXT NOT NULL,
    at      TEXT NOT NULL
);
CREATE INDEX case_steps_by_case ON case_steps (case_id, run, n);
"""

MIGRATIONS: list[str] = [_V1, _V2, _V3, _V4, _V5]


def message_index_text(text: str, attachments_json: str) -> str:
    """What search sees for a message: its words, then the names of any files attached."""
    try:
        names = [a.get("display_name") or a.get("filename") or "" for a in json.loads(attachments_json or "[]")]
    except (json.JSONDecodeError, AttributeError):
        names = []
    return "\n".join([text, *[n for n in names if n]]).strip()


def _index_existing_messages(conn: sqlite3.Connection) -> None:
    rows = conn.execute(
        "SELECT id, text, attachments FROM messages WHERE is_system = 0 AND is_deleted = 0"
    ).fetchall()
    conn.execute("BEGIN")
    conn.executemany(
        "INSERT INTO message_index (text, message_id) VALUES (?, ?)",
        ((message_index_text(row["text"], row["attachments"]), row["id"]) for row in rows),
    )
    conn.execute("COMMIT")


# Data a migration needs filled in by code, run once right after that migration.
BACKFILLS = {4: _index_existing_messages}


def connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL")
    # With WAL, NORMAL stays safe against corruption and stops a disk sync on every insert
    # (a 10k-message replay went from 75 s to a few seconds).
    conn.execute("PRAGMA synchronous = NORMAL")
    conn.execute("PRAGMA foreign_keys = ON")
    migrate(conn)
    return conn


def migrate(conn: sqlite3.Connection) -> int:
    version = conn.execute("PRAGMA user_version").fetchone()[0]
    for number, script in enumerate(MIGRATIONS[version:], start=version + 1):
        conn.executescript(f"BEGIN;\n{script}\nPRAGMA user_version = {number};\nCOMMIT;")
        if number in BACKFILLS:
            BACKFILLS[number](conn)
    return len(MIGRATIONS)
