"""Opening the database and bringing its schema up to date.

Each entry in MIGRATIONS runs once, in order, tracked by SQLite's user_version.
Never edit a migration that has shipped; add a new one.
"""

from __future__ import annotations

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

MIGRATIONS: list[str] = [_V1, _V2, _V3]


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
    return len(MIGRATIONS)
