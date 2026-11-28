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
    superseded_by INTEGER REFERENCES facts(id),
    attrs          TEXT NOT NULL DEFAULT '{}',  -- events: name, when, location, remark
    status         TEXT NOT NULL,      -- current | history | pending_approval | pending_clarification | cancelled
    record_id      INTEGER,            -- shared by all versions of one record
    initial_sender TEXT NOT NULL,      -- whose changes apply without approval
    changed_by     TEXT NOT NULL,
    app_id         TEXT,               -- calendar / ticket / doc id
    expires_at     TEXT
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

    # -- entities and facts ------------------------------------------------------
    def entity(self, name: str) -> int:
        with self.lock, self.db:
            row = self.db.execute("SELECT id FROM entities WHERE lower(name) = lower(?)", (name,)).fetchone()
            if row:
                return row["id"]
            return self.db.execute("INSERT INTO entities (name) VALUES (?)", (name,)).lastrowid

    def known_names(self) -> set[str]:
        """Lower-case name parts of everyone seen so far."""
        with self.lock:
            rows = self.db.execute("SELECT name AS n FROM entities WHERE name != 'user' UNION "
                                   "SELECT sender FROM messages WHERE sender LIKE '@%'").fetchall()
        return {part for r in rows for part in r["n"].lower().lstrip("@").replace(".", " ").split()
                if len(part) > 2}

    def add_fact(self, fact: dict, message_id: str) -> int:
        columns = ", ".join(fact)
        marks = ", ".join("?" for _ in fact)
        with self.lock, self.db:
            fact_id = self.db.execute(f"INSERT INTO facts ({columns}) VALUES ({marks})",
                                      list(fact.values())).lastrowid
            if fact["record_id"] is None:
                self.db.execute("UPDATE facts SET record_id = id WHERE id = ?", (fact_id,))
        self.add_source(fact_id, message_id)
        return fact_id

    def add_source(self, fact_id: int, message_id: str) -> None:
        with self.lock, self.db:
            self.db.execute("INSERT OR IGNORE INTO fact_sources VALUES (?, ?)", (fact_id, message_id))

    def close(self, fact_id: int, ts: str, superseded_by: int) -> None:
        """Keep the old value as history. It stops being current."""
        with self.lock, self.db:
            self.db.execute("UPDATE facts SET status = 'history', valid_to = ?, superseded_by = ? WHERE id = ?",
                            (ts, superseded_by, fact_id))

    def set_status(self, fact_id: int, status: str) -> None:
        with self.lock, self.db:
            self.db.execute("UPDATE facts SET status = ? WHERE id = ?", (status, fact_id))

    def with_status(self, status: str) -> list[sqlite3.Row]:
        with self.lock:
            return self.db.execute("SELECT * FROM facts WHERE status = ? ORDER BY id", (status,)).fetchall()

    def current(self, predicate: str, subject_id: int | None = None) -> list[sqlite3.Row]:
        rows = [r for r in self.with_status("current") if r["predicate"] == predicate]
        return [r for r in rows if subject_id is None or r["subject_id"] == subject_id]

    def now(self) -> str | None:
        """Stream time: the timestamp of the latest message received."""
        with self.lock:
            row = self.db.execute("SELECT ts FROM messages ORDER BY rowid DESC LIMIT 1").fetchone()
        return row["ts"] if row else None
