"""SQLite store: the message log and the tables derived from it."""
from __future__ import annotations

import json
import os
import sqlite3
import threading

TABLES = ("fact_sources", "facts", "entities", "summaries", "audit", "messages")

SCHEMA = """
CREATE TABLE messages (
    id           TEXT PRIMARY KEY,
    ts           TEXT NOT NULL,        -- stream time, as received
    type         TEXT NOT NULL,        -- chat | event
    app          TEXT NOT NULL,        -- chat | slack | email | calendar | docs | tasks | reminders | contacts
    op           TEXT,                 -- event type, NULL for chats
    event_source TEXT,                 -- inbound | user | assistant, NULL for chats
    sender       TEXT,
    source_type  TEXT,                 -- trust label, set by the write path
    content      TEXT NOT NULL,
    raw          TEXT NOT NULL,
    deleted      INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE entities (
    id      INTEGER PRIMARY KEY,
    name    TEXT NOT NULL,
    aliases TEXT NOT NULL DEFAULT '[]',
    type    TEXT                       -- person | place | org | item
);
CREATE TABLE facts (
    id            INTEGER PRIMARY KEY,
    subject_id    INTEGER NOT NULL REFERENCES entities(id),
    predicate     TEXT NOT NULL,
    object        TEXT NOT NULL,
    kind          TEXT NOT NULL,       -- stated | inferred | quoted
    confidence    REAL,
    topics        TEXT NOT NULL DEFAULT '[]',
    valid_from    TEXT NOT NULL,
    valid_to      TEXT,
    superseded_by INTEGER REFERENCES facts(id)
);
CREATE TABLE fact_sources (
    fact_id    INTEGER NOT NULL REFERENCES facts(id),
    message_id TEXT NOT NULL REFERENCES messages(id),
    PRIMARY KEY (fact_id, message_id)
);
CREATE TABLE summaries (
    id         INTEGER PRIMARY KEY,
    scope      TEXT NOT NULL,
    text       TEXT NOT NULL,
    built_from TEXT NOT NULL           -- JSON list of message ids
);
CREATE TABLE audit (
    id     INTEGER PRIMARY KEY,
    ts     TEXT,
    event  TEXT NOT NULL,
    detail TEXT NOT NULL
);
"""


class Store:
    def __init__(self, path: str | None = None) -> None:
        self.path = path or os.environ.get("LEDGER_DB", "ledger.db")
        # server.py handles each request on its own thread.
        self.lock = threading.RLock()
        self.db = sqlite3.connect(self.path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.reset()

    def reset(self) -> None:
        with self.lock:
            for table in TABLES:
                self.db.execute(f"DROP TABLE IF EXISTS {table}")
            self.db.executescript(SCHEMA)
            self.db.commit()

    def log_message(self, row: dict) -> None:
        columns = ", ".join(row)
        marks = ", ".join("?" for _ in row)
        with self.lock, self.db:
            self.db.execute(f"INSERT OR REPLACE INTO messages ({columns}) VALUES ({marks})",
                            list(row.values()))

    def audit(self, ts: str | None, event: str, detail: dict) -> None:
        with self.lock, self.db:
            self.db.execute("INSERT INTO audit (ts, event, detail) VALUES (?, ?, ?)",
                            (ts, event, json.dumps(detail, ensure_ascii=False)))

    def now(self) -> str | None:
        """Stream time: the timestamp of the latest message received."""
        with self.lock:
            row = self.db.execute("SELECT ts FROM messages ORDER BY rowid DESC LIMIT 1").fetchone()
        return row["ts"] if row else None
