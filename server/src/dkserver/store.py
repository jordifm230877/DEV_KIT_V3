"""What the server keeps in PostgreSQL: computers, projects and each project's ticket list.

A question about a project is one statement, known by the name `dk` gives it, so it is
carried out whole or not at all. A few connections are kept open and shared: opening one
for every question took ten milliseconds each, and a ticket's step asks many.
"""

from __future__ import annotations

import hashlib
import secrets
import uuid
from typing import Any

import psycopg
from psycopg_pool import ConnectionPool

_SCHEMA = """
CREATE TABLE IF NOT EXISTS computer (name TEXT PRIMARY KEY, key TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS project (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(), name TEXT NOT NULL,
    tickets INTEGER NOT NULL DEFAULT 0, made TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS ticket (
    project UUID NOT NULL REFERENCES project, id INTEGER NOT NULL,
    title TEXT NOT NULL, spec TEXT NOT NULL, step TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0, note TEXT NOT NULL DEFAULT '',
    stopped BOOLEAN NOT NULL DEFAULT false, protected TEXT NOT NULL DEFAULT '{}',
    epic TEXT NOT NULL DEFAULT '', follows TEXT NOT NULL DEFAULT '[]',
    worker TEXT NOT NULL DEFAULT '', since TEXT NOT NULL DEFAULT '',
    asking TEXT NOT NULL DEFAULT 'null', behaviour BOOLEAN NOT NULL DEFAULT true,
    spent TEXT NOT NULL DEFAULT '[0, 0]', PRIMARY KEY (project, id)
);
ALTER TABLE ticket ADD COLUMN IF NOT EXISTS computer TEXT NOT NULL DEFAULT '';
CREATE TABLE IF NOT EXISTS turn (
    project UUID PRIMARY KEY REFERENCES project, computer TEXT NOT NULL,
    until TIMESTAMPTZ NOT NULL
);
CREATE TABLE IF NOT EXISTS history (
    id BIGSERIAL PRIMARY KEY, project UUID NOT NULL REFERENCES project,
    ticket INTEGER NOT NULL, at TIMESTAMPTZ NOT NULL DEFAULT now(), what TEXT NOT NULL,
    by TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS history_of ON history (project, ticket, id);
CREATE TABLE IF NOT EXISTS closed (
    project UUID NOT NULL REFERENCES project, epic TEXT NOT NULL, PRIMARY KEY (project, epic)
);
CREATE TABLE IF NOT EXISTS trusted (
    project UUID NOT NULL REFERENCES project, epic TEXT NOT NULL, PRIMARY KEY (project, epic)
);
CREATE TABLE IF NOT EXISTS epic (
    project UUID NOT NULL REFERENCES project, name TEXT NOT NULL,
    description TEXT NOT NULL, PRIMARY KEY (project, name)
);
"""

_ALL = (
    "SELECT id, title, spec, step, attempts, note, stopped, protected, epic, follows,"
    " worker, since, asking, behaviour, spent,"
    " CASE WHEN computer = %(by)s THEN '' ELSE computer END"  # the other computer it is on
    " FROM ticket WHERE project = %(p)s"
)
# The turn goes to whoever asks when nobody has it, when they have it already, or when
# whoever had it did not ask again in time. The answer is who has it instead, "" for nobody.
_TAKE = (
    "WITH taken AS (INSERT INTO turn (project, computer, until)"
    " VALUES (%(p)s, %(by)s, now() + make_interval(secs => %(1)s::float8))"
    " ON CONFLICT (project) DO UPDATE SET computer = EXCLUDED.computer, until = EXCLUDED.until"
    " WHERE turn.computer = EXCLUDED.computer OR turn.until < now() RETURNING 1)"
    " SELECT '' FROM taken UNION ALL SELECT computer FROM turn"
    " WHERE project = %(p)s AND NOT EXISTS (SELECT 1 FROM taken)"
)
_ONE = "WHERE project = %(p)s AND id ="
# %(p)s is the project, %(by)s the computer asking, %(1)s onwards what `dk` sent, in its order.
ASKED = {
    "add": "WITH next AS (UPDATE project SET tickets = tickets + 1 WHERE id = %(p)s"
    " RETURNING tickets) INSERT INTO ticket (project, id, title, spec, step, epic, follows,"
    " behaviour) SELECT %(p)s::uuid, tickets, %(1)s::text, %(2)s::text, %(3)s::text,"
    " %(4)s::text, %(5)s::text, %(6)s::boolean FROM next RETURNING id",
    "all": f"{_ALL} ORDER BY id",
    "get": f"{_ALL} AND id = %(1)s",
    "move": "UPDATE ticket SET step = %(1)s, attempts = %(2)s, note = %(3)s, stopped = %(4)s"
    f" {_ONE} %(5)s",
    "rewrite": f"UPDATE ticket SET title = %(1)s, spec = %(2)s {_ONE} %(3)s",
    "amend": f"UPDATE ticket SET spec = spec || %(1)s::text {_ONE} %(2)s",
    "file": f"UPDATE ticket SET epic = %(1)s {_ONE} %(2)s",
    "follow": f"UPDATE ticket SET follows = %(1)s {_ONE} %(2)s",
    "protect": f"UPDATE ticket SET protected = %(1)s {_ONE} %(2)s",
    "assign": "UPDATE ticket SET worker = %(1)s, since = %(2)s, spent = '[0, 0]',"
    f" computer = %(by)s {_ONE} %(3)s",
    "spend": f"UPDATE ticket SET spent = %(1)s {_ONE} %(2)s",
    "untested": f"UPDATE ticket SET behaviour = false {_ONE} %(1)s",
    "leave": f"UPDATE ticket SET asking = %(1)s {_ONE} %(2)s",
    "close": "INSERT INTO closed (project, epic) VALUES (%(p)s, %(1)s) ON CONFLICT DO NOTHING",
    "reopen": "DELETE FROM closed WHERE project = %(p)s AND epic = %(1)s",
    "closed": "SELECT epic FROM closed WHERE project = %(p)s",
    "trust": "INSERT INTO trusted (project, epic) VALUES (%(p)s, %(1)s) ON CONFLICT DO NOTHING",
    "distrust": "DELETE FROM trusted WHERE project = %(p)s AND epic = %(1)s",
    "trusted": "SELECT epic FROM trusted WHERE project = %(p)s",
    "describe": "INSERT INTO epic (project, name, description) VALUES (%(p)s, %(1)s, %(2)s)"
    " ON CONFLICT (project, name) DO UPDATE SET description = EXCLUDED.description",
    "described": "SELECT name, description FROM epic WHERE project = %(p)s",
    "record": "INSERT INTO history (project, ticket, what, by)"
    " VALUES (%(p)s, %(1)s, %(2)s, %(by)s)",
    "take_turn": _TAKE,
    "give_turn": "DELETE FROM turn WHERE project = %(p)s AND computer = %(by)s",
    "history": "SELECT to_char(at AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI:SS'), what"
    " FROM history WHERE project = %(p)s AND ticket = %(1)s ORDER BY id",
}


def _fingerprint(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


class Store:
    def __init__(self, database: str) -> None:
        """`database` is how PostgreSQL is reached, in its own words."""
        self._open = ConnectionPool(
            database, min_size=1, max_size=8, kwargs={"autocommit": True}, open=True
        )
        self._run(_SCHEMA)

    def _run(self, statement: str, values: dict[str, object] | None = None) -> list[Any]:
        with self._open.connection() as db:
            done = db.execute(statement, values)
            return [list(row) for row in done.fetchall()] if done.description else []

    def new_key(self, computer: str) -> str:
        """A key for a computer, in place of the one it had. Only its fingerprint is kept."""
        key = secrets.token_urlsafe(32)
        self._run(
            "INSERT INTO computer (name, key) VALUES (%(n)s, %(k)s)"
            " ON CONFLICT (name) DO UPDATE SET key = EXCLUDED.key",
            {"n": computer, "k": _fingerprint(key)},
        )
        return key

    def computer(self, key: str) -> str:
        """The computer a key belongs to; "" when it is nobody's."""
        found = self._run("SELECT name FROM computer WHERE key = %(k)s", {"k": _fingerprint(key)})
        return str(found[0][0]) if found else ""

    def register(self, name: str) -> str:
        """Begin a project's list. Returns what the project is called from now on."""
        return str(
            self._run("INSERT INTO project (name) VALUES (%(n)s) RETURNING id", {"n": name})[0][0]
        )

    def ask(self, project: str, by: str, what: str, values: list[object]) -> list[Any]:
        """Carry out one question about a project. LookupError for a project or a question
        there is not; ValueError for one that cannot be carried out as it was sent."""
        try:
            known = str(uuid.UUID(project))
        except ValueError:
            known = ""
        if not known or not self._run("SELECT 1 FROM project WHERE id = %(p)s", {"p": known}):
            raise LookupError(f"this server keeps no project {project}")
        if what not in ASKED:
            raise LookupError(f"this server does not know what `{what}` is: it is older than dk")
        sent = {str(place): value for place, value in enumerate(values, 1)}
        try:
            return self._run(ASKED[what], {"p": known, "by": by, **sent})
        except psycopg.Error as error:
            raise ValueError(f"`{what}` could not be carried out: {error}") from error
