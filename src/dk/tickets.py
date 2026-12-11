"""The ticket list: what was asked, where each ticket is and what happened to it.

It stores and answers; it decides nothing. `Tickets` is what the other pieces use; where the
list is kept is whoever it is given to ask: `Folder`, one SQLite file in the project, or
anything else that answers the same questions by name, each with one statement.
"""

from __future__ import annotations

import json
import sqlite3
import threading
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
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
    "move": "UPDATE ticket SET step = ?, attempts = ?, note = ?, stopped = ? WHERE id = ?",
    "rewrite": "UPDATE ticket SET title = ?, spec = ? WHERE id = ?",
    "amend": "UPDATE ticket SET spec = spec || ? WHERE id = ?",
    "file": "UPDATE ticket SET epic = ? WHERE id = ?",
    "follow": "UPDATE ticket SET follows = ? WHERE id = ?",
    "protect": "UPDATE ticket SET protected = ? WHERE id = ?",
    "tests": "SELECT 1 WHERE ? IS NOT NULL AND ? IS NOT NULL",  # for a page; here there is none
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
    # A lesson is kept with the place the history had reached, to tell the tickets after it.
    "learn": "INSERT OR IGNORE INTO lesson (text, since) SELECT ?, coalesce(max(id), 0)"
    " FROM history",
    "unlearn": "DELETE FROM lesson WHERE text = ?",
    "lessons": "SELECT text, since, made FROM lesson ORDER BY id",
    "reached": "SELECT ticket, max(id) FROM history GROUP BY ticket",
    # Kept by a server; here all that an agent did stays in the file of its work.
    "did": f"SELECT 1 WHERE {' AND '.join(['? IS NOT NULL'] * 9)}",
}
# The characters of a job's work that are sent, its last: a request carries ten megabytes,
# and a character can take twelve bytes of it. The longest of 2 412 real jobs had 132 368.
MOST = 800_000
Ask = Callable[..., list[Any]]  # a question by its name and what it needs; the rows it gives


@dataclass(frozen=True)
class Asking:
    """The job an agent left to ask something, which its program can pick up again."""

    program: str
    session: str  # the program's own name for what it remembers of the job
    known: int  # how much of the ticket had been written when it asked


@dataclass(frozen=True)
class Ticket:
    id: int
    title: str
    spec: str
    step: str
    attempts: int
    note: str
    stopped: bool
    protected: dict[str, str]  # read-only files and the fingerprint of their content
    epic: str
    follows: list[int]  # tickets that must be finished before this one starts
    worker: str  # the agent doing a job on it right now, if any
    since: str  # when that job started, in the user's own time
    asking: Asking | None
    behaviour: bool  # whether behaviour tests are written for it before any code
    spent: tuple[int, int]  # tokens that job has sent its model so far, and tokens it wrote
    elsewhere: str  # the other computer whose work it is, when a server keeps the list


def _ticket(*row: Any) -> Ticket:
    *first, stop, files, epic, follows, worker, since, left, behaviour, spent, elsewhere = row
    number, title, spec, step, tries, note = first
    asking = Asking(*json.loads(left)) if json.loads(left) else None
    files, follows = json.loads(files), json.loads(follows)
    sent, written = json.loads(spent)
    return Ticket(
        *(number, title, spec, step, tries, note, bool(stop)),
        *(files, epic, follows, worker, since, asking, bool(behaviour)),
        spent=(sent, written),
        elsewhere=elsewhere,
    )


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


class Tickets:
    def __init__(self, ask: Ask) -> None:
        self._ask = ask

    def add(
        self, title: str, spec: str, step: str, epic: str, follows: list[int], tests: bool = True
    ) -> int:
        """`tests` says whether behaviour tests are written for it before any code."""
        for earlier in follows:
            self.get(earlier)
        ((number,),) = self._ask("add", title, spec, step, epic, json.dumps(follows), tests)
        return int(number)

    def all(self) -> list[Ticket]:
        return [_ticket(*row) for row in self._ask("all")]

    def get(self, ticket: int) -> Ticket:
        found = self._ask("get", ticket)
        if not found:
            raise LookupError(f"there is no ticket #{ticket}")
        return _ticket(*found[0])

    def move(self, ticket: int, step: str, attempts: int, note: str, stopped: bool) -> None:
        self._ask("move", step, attempts, note, stopped, ticket)

    def rewrite(self, ticket: int, title: str, spec: str) -> None:
        self._ask("rewrite", title, spec, ticket)

    def amend(self, ticket: int, text: str) -> None:
        """Add to what the ticket asks for; every agent that works on it from now on sees it."""
        self._ask("amend", f"\n\n{text}", ticket)

    def file(self, ticket: int, epic: str) -> None:
        """Put the ticket in an epic; in none, with ""."""
        self._ask("file", epic, ticket)

    def follow(self, ticket: int, earlier: int) -> None:
        """Have the ticket wait for one more ticket to be finished."""
        self._ask("follow", json.dumps([*self.get(ticket).follows, earlier]), ticket)

    def protect(self, ticket: int, files: dict[str, str], texts: dict[str, str]) -> None:
        """Keep the fingerprints of the files a ticket's coder may not change, and what
        each says, for whoever reads them where the ticket's copy is not."""
        self._ask("protect", json.dumps(files), ticket)
        self._ask("tests", ticket, json.dumps(texts))

    def assign(self, ticket: int, worker: str) -> None:
        """Say which agent is doing a job on the ticket right now; nobody, with "". Either
        way, nothing has been spent on it yet."""
        self._ask("assign", worker, f"{datetime.now():%Y-%m-%d %H:%M}", ticket)

    def claim(self, ticket: int) -> bool:
        """Take the ticket for this computer before working on it. Returns whether it is
        this computer's: false when another, working the same project, took it first."""
        return bool(self._ask("claim", ticket))

    def spend(self, ticket: int, spent: tuple[int, int]) -> None:
        """Say what the job now on the ticket has spent of its model so far."""
        self._ask("spend", json.dumps(spent), ticket)

    def untested(self, ticket: int) -> None:
        """Have no behaviour tests written for the ticket."""
        self._ask("untested", ticket)

    def leave(self, ticket: int, asking: Asking | None) -> None:
        """Remember the job an agent left to ask; with None, that there is none."""
        self._ask("leave", json.dumps(asking and [*vars(asking).values()]), ticket)

    def close(self, epic: str) -> None:
        """Mark an epic as complete."""
        self._ask("close", epic)

    def reopen(self, epic: str) -> None:
        self._ask("reopen", epic)

    def closed(self) -> set[str]:
        return {epic for (epic,) in self._ask("closed")}

    def trust(self, epic: str, given: bool) -> None:
        """Remember that the user trusts an epic, or no longer does."""
        self._ask("trust" if given else "distrust", epic)

    def trusted(self) -> set[str]:
        return {epic for (epic,) in self._ask("trusted")}

    def describe(self, epic: str, description: str) -> None:
        """Say what an epic is for, in place of what was said before."""
        self._ask("describe", epic, description)

    def described(self) -> dict[str, str]:
        """What each epic that has a description is for."""
        return {name: description for name, description in self._ask("described")}

    def learn(self, lesson: str) -> None:
        """Keep a lesson, as of now; one already kept stays as it was."""
        self._ask("learn", lesson)

    def unlearn(self, lesson: str) -> None:
        self._ask("unlearn", lesson)

    def lessons(self) -> list[tuple[str, int, str]]:
        """Each lesson kept, where the project's history was when it was learnt, and the day."""
        return [(text, int(since), str(made)[:10]) for text, since, made in self._ask("lessons")]

    def reached(self) -> dict[int, int]:
        """Where the project's history was when each ticket last had something happen."""
        return {int(ticket): int(place) for ticket, place in self._ask("reached")}

    def record(self, ticket: int, what: str) -> None:
        self._ask("record", ticket, what)

    def did(
        self,
        ticket: Ticket,
        agent: str,
        took: float,
        answer: str,
        said: str,
        spent: object,
        work: str,
    ) -> None:
        """Keep what an agent did in a job on the ticket: how long it took, how it ended,
        what the job spent and all it wrote. PostgreSQL refuses a zero byte."""
        left = len(work) - MOST
        cut = f"[the first {left} characters of this work were left out]\n" if left > 0 else ""
        facts = (ticket.id, ticket.step, ticket.attempts, agent, round(took), answer, said)
        self._ask("did", *facts, json.dumps(spent), f"{cut}{work[-MOST:]}".replace("\0", ""))

    def history(self, ticket: int) -> list[str]:
        """What happened to the ticket, each line with its time on this computer's clock."""
        return [
            f"{datetime.fromisoformat(at).replace(tzinfo=UTC).astimezone():%Y-%m-%d %H:%M:%S}"
            f"  {what}"
            for at, what in self._ask("history", ticket)
        ]
