"""The ticket list kept in the project's folder: one SQLite file, and the statement that
answers each question the ticket list asks by name."""

from __future__ import annotations

import sqlite3
import threading
from pathlib import Path
from typing import Any

_SCHEMA = """
CREATE TABLE IF NOT EXISTS ticket (
    id INTEGER PRIMARY KEY, title TEXT NOT NULL, spec TEXT NOT NULL,
    step TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0, note TEXT NOT NULL DEFAULT '',
    stopped INTEGER NOT NULL DEFAULT 0, protected TEXT NOT NULL DEFAULT '{}',
    epic TEXT NOT NULL DEFAULT '', follows TEXT NOT NULL DEFAULT '[]',
    worker TEXT NOT NULL DEFAULT '', since TEXT NOT NULL DEFAULT '',
    asking TEXT NOT NULL DEFAULT 'null', behaviour INTEGER NOT NULL DEFAULT 1,
    spent TEXT NOT NULL DEFAULT '[0, 0]'
);
CREATE TABLE IF NOT EXISTS history (
    id INTEGER PRIMARY KEY, ticket INTEGER NOT NULL REFERENCES ticket(id),
    at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, what TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS closed (epic TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS trusted (epic TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS epic (name TEXT PRIMARY KEY, description TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS lesson (
    id INTEGER PRIMARY KEY, text TEXT NOT NULL UNIQUE, since INTEGER NOT NULL,
    made TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS given (
    ticket INTEGER NOT NULL, text TEXT NOT NULL, PRIMARY KEY (ticket, text)
);
"""
_LATER = (
    "worker TEXT NOT NULL DEFAULT ''",
    "since TEXT NOT NULL DEFAULT ''",
    "asking TEXT NOT NULL DEFAULT 'null'",
    "behaviour INTEGER NOT NULL DEFAULT 1",
    "spent TEXT NOT NULL DEFAULT '[0, 0]'",
)


_ALL = (
    "SELECT id, title, spec, step, attempts, note, stopped, protected, epic, follows,"
    " worker, since, asking, behaviour, spent, '' FROM ticket"
)
_ASKED = {
    "add": "INSERT INTO ticket (title, spec, step, epic, follows, behaviour)"
    " VALUES (?, ?, ?, ?, ?, ?) RETURNING id",
    "all": f"{_ALL} ORDER BY id",
    "get": f"{_ALL} WHERE id = ?",
    # The job an agent left to ask something is of its step: the next one's is not to go on
    # in that conversation, where nothing told it what is its own to do.
    "move": "UPDATE ticket SET asking = CASE step WHEN ?1 THEN asking ELSE 'null' END,"
    " step = ?1, attempts = ?2, note = ?3, stopped = ?4 WHERE id = ?5",
    "rewrite": "UPDATE ticket SET title = ?, spec = ? WHERE id = ?",
    "amend": "UPDATE ticket SET spec = spec || ? WHERE id = ?",
    "file": "UPDATE ticket SET epic = ? WHERE id = ?",
    "follow": "UPDATE ticket SET follows = ? WHERE id = ?",
    "protect": "UPDATE ticket SET protected = ? WHERE id = ?",
    # For a page, and what the user makes of them on it; here there is none.
    "tests": "SELECT 1 WHERE ? IS NOT NULL AND ? IS NOT NULL",
    "tested": "SELECT 1 WHERE ? IS NULL",
    "assign": "UPDATE ticket SET worker = ?, since = ?, spent = '[0, 0]' WHERE id = ?",
    "claim": "SELECT 1 WHERE ? IS NOT NULL",  # a list in its folder is one computer's
    "spend": "UPDATE ticket SET spent = ? WHERE id = ?",
    "untested": "UPDATE ticket SET behaviour = 0 WHERE id = ?",
    "leave": "UPDATE ticket SET asking = ? WHERE id = ?",
    "close": "INSERT OR IGNORE INTO closed (epic) VALUES (?)",
    "reopen": "DELETE FROM closed WHERE epic = ?",
    "closed": "SELECT epic FROM closed",
    "trust": "INSERT OR IGNORE INTO trusted (epic) VALUES (?)",
    "distrust": "DELETE FROM trusted WHERE epic = ?",
    "trusted": "SELECT epic FROM trusted",
    "describe": "INSERT OR REPLACE INTO epic (name, description) VALUES (?, ?)",
    "described": "SELECT name, description FROM epic",
    "record": "INSERT INTO history (ticket, what) VALUES (?, ?)",
    "history": "SELECT at, what FROM history WHERE ticket = ? ORDER BY id",
    "said": "SELECT what FROM history WHERE instr(what, ?) = 1 ORDER BY id",
    # A lesson is kept with the place the history had reached, to tell the tickets after it.
    "learn": "INSERT OR IGNORE INTO lesson (text, since) SELECT ?, coalesce(max(id), 0)"
    " FROM history",
    "unlearn": "DELETE FROM lesson WHERE text = ?",
    "lessons": "SELECT text, since, made FROM lesson ORDER BY id",
    "reached": "SELECT ticket, max(id) FROM history GROUP BY ticket",
    "give": "INSERT OR IGNORE INTO given (ticket, text) VALUES (?, ?)",
    "given": "SELECT ticket, text FROM given ORDER BY rowid",
    # Kept by a server; here all that an agent did stays in the file of its work.
    "did": f"SELECT 1 WHERE {' AND '.join(['? IS NOT NULL'] * 9)}",
}


class Folder:
    """Keeps the list in one SQLite file, written from several threads one statement at a
    time."""

    def __init__(self, path: Path) -> None:
        self._db = sqlite3.connect(path, autocommit=True, check_same_thread=False)
        # The board, the page and every command read the list while jobs write to it; kept
        # this way no reader waits for a writer. Waiting, they gave up: database is locked.
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.executescript(_SCHEMA)
        columns = [row[1] for row in self._db.execute("PRAGMA table_info(ticket)")]
        for added in ("follows TEXT NOT NULL DEFAULT '[]'", *_LATER):
            if added.split()[0] not in columns:  # a list written before tickets had this
                self._db.execute(f"ALTER TABLE ticket ADD COLUMN {added}")
        self._one_at_a_time = threading.Lock()

    def __call__(self, what: str, *values: object) -> list[Any]:
        """Tickets advance on several threads; the one connection serves them in turn."""
        with self._one_at_a_time:
            return self._db.execute(_ASKED[what], values).fetchall()
