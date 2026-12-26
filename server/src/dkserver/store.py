"""What the server keeps in PostgreSQL: computers, people, projects, each project's ticket
list and what its computers send for the page.

A question about a project is one statement, known by the name `dk` gives it, so it is
carried out whole or not at all. A few connections are kept open and shared: opening one
for every question took ten milliseconds each, and a ticket's step asks many.
"""

from __future__ import annotations

import hashlib
import secrets
import uuid
from typing import Any, Literal

import psycopg
from psycopg_pool import ConnectionPool

_SCHEMA = """
CREATE TABLE IF NOT EXISTS computer (name TEXT PRIMARY KEY, key TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS person (name TEXT PRIMARY KEY, key TEXT NOT NULL);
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
DROP TABLE IF EXISTS turn;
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
CREATE TABLE IF NOT EXISTS lesson (
    id BIGSERIAL, project UUID NOT NULL REFERENCES project, text TEXT NOT NULL,
    since BIGINT NOT NULL, made TIMESTAMPTZ NOT NULL DEFAULT now(), PRIMARY KEY (project, text)
);
CREATE TABLE IF NOT EXISTS given (
    id BIGSERIAL, project UUID NOT NULL REFERENCES project, ticket INTEGER NOT NULL,
    text TEXT NOT NULL, PRIMARY KEY (project, ticket, text)
);
CREATE TABLE IF NOT EXISTS document (
    project UUID NOT NULL REFERENCES project, path TEXT NOT NULL, text TEXT NOT NULL,
    PRIMARY KEY (project, path)
);
CREATE TABLE IF NOT EXISTS tests (
    project UUID NOT NULL REFERENCES project, ticket INTEGER NOT NULL, files TEXT NOT NULL,
    PRIMARY KEY (project, ticket)
);
ALTER TABLE tests ADD COLUMN IF NOT EXISTS own TEXT NOT NULL DEFAULT '{}';
CREATE TABLE IF NOT EXISTS team (
    project UUID NOT NULL REFERENCES project, computer TEXT NOT NULL, agents TEXT NOT NULL,
    PRIMARY KEY (project, computer)
);
CREATE TABLE IF NOT EXISTS work (
    project UUID NOT NULL REFERENCES project, computer TEXT NOT NULL, agent TEXT NOT NULL,
    lines TEXT NOT NULL, PRIMARY KEY (project, computer, agent)
);
CREATE TABLE IF NOT EXISTS job (
    id BIGSERIAL PRIMARY KEY, project UUID NOT NULL REFERENCES project,
    ticket INTEGER NOT NULL, step TEXT NOT NULL, attempt INTEGER NOT NULL, agent TEXT NOT NULL,
    computer TEXT NOT NULL, ended TIMESTAMPTZ NOT NULL DEFAULT now(), took INTEGER NOT NULL,
    answer TEXT NOT NULL, said TEXT NOT NULL, spent TEXT NOT NULL, work TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS job_of ON job (project, ticket, id);
"""

_ALL = (
    "SELECT id, title, spec, step, attempts, note, stopped, protected, epic, follows,"
    " worker, since, asking, behaviour, spent,"
    " CASE WHEN computer = %(by)s THEN '' ELSE computer END"  # the other computer it is on
    " FROM ticket WHERE project = %(p)s"
)
_ONE = "WHERE project = %(p)s AND id ="
# An amount as `dk` writes it, 900, 1.5k or 2.3M: part {0} of what was found, its unit {1}.
_ADDED = (
    "sum(m[{0}]::numeric * CASE m[{1}] WHEN 'k' THEN 1000 WHEN 'M' THEN 1000000 ELSE 1 END)::bigint"
)
# %(p)s is the project, %(by)s the computer asking, %(1)s onwards what `dk` sent, in its order.
ASKED = {
    "add": "WITH next AS (UPDATE project SET tickets = tickets + 1 WHERE id = %(p)s"
    " RETURNING tickets) INSERT INTO ticket (project, id, title, spec, step, epic, follows,"
    " behaviour) SELECT %(p)s::uuid, tickets, %(1)s::text, %(2)s::text, %(3)s::text,"
    " %(4)s::text, %(5)s::text, %(6)s::boolean FROM next RETURNING id",
    "all": f"{_ALL} ORDER BY id",
    "get": f"{_ALL} AND id = %(1)s",
    # A job left to ask something is of its step, as in `dk`'s own `folder`.
    "move": "UPDATE ticket SET asking = CASE step WHEN %(1)s THEN asking ELSE 'null' END,"
    f" step = %(1)s, attempts = %(2)s, note = %(3)s, stopped = %(4)s {_ONE} %(5)s",
    "rewrite": f"UPDATE ticket SET title = %(1)s, spec = %(2)s {_ONE} %(3)s",
    "amend": f"UPDATE ticket SET spec = spec || %(1)s::text {_ONE} %(2)s",
    "file": f"UPDATE ticket SET epic = %(1)s {_ONE} %(2)s",
    "follow": f"UPDATE ticket SET follows = %(1)s {_ONE} %(2)s",
    # A proposal and what is kept of it, unless a ticket that is not over waits for it.
    "delete": "WITH gone AS (DELETE FROM ticket WHERE project = %(p)s AND id = %(1)s"
    " AND step = 'proposed' AND NOT EXISTS (SELECT FROM ticket AS other"
    " WHERE other.project = %(p)s AND other.step NOT IN ('done', 'cancelled')"
    " AND other.follows::jsonb @> to_jsonb(%(1)s::integer)) RETURNING id),"
    " untold AS (DELETE FROM history WHERE project = %(p)s AND ticket IN (SELECT id FROM gone)),"
    " untested AS (DELETE FROM tests WHERE project = %(p)s AND ticket IN (SELECT id FROM gone))"
    " SELECT id FROM gone",
    "protect": f"UPDATE ticket SET protected = %(1)s {_ONE} %(2)s",
    "assign": f"UPDATE ticket SET worker = %(1)s, since = %(2)s, spent = '[0, 0]' {_ONE} %(3)s",
    # A ticket is given to the first computer that asks for it, and stays with it.
    "claim": f"UPDATE ticket SET computer = %(by)s {_ONE} %(1)s"
    " AND computer IN ('', %(by)s) RETURNING 1",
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
    "undescribe": "DELETE FROM epic WHERE project = %(p)s AND name = %(1)s",
    "described": "SELECT name, description FROM epic WHERE project = %(p)s",
    "rename": "WITH inside AS (UPDATE ticket SET epic = %(2)s WHERE project = %(p)s"
    " AND epic = %(1)s), said AS (UPDATE epic SET name = %(2)s WHERE project = %(p)s"
    " AND name = %(1)s) UPDATE trusted SET epic = %(2)s WHERE project = %(p)s AND epic = %(1)s",
    "record": "INSERT INTO history (project, ticket, what, by)"
    " VALUES (%(p)s, %(1)s, %(2)s, %(by)s)",
    "history": "SELECT to_char(at AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI:SS'), what"
    " FROM history WHERE project = %(p)s AND ticket = %(1)s ORDER BY id",
    "said": "SELECT what FROM history WHERE project = %(p)s AND strpos(what, %(1)s) = 1"
    " ORDER BY id",
    # The tickets merged on each day of the time zone %(1)s: when their history says so, or,
    # before it did, when it ends. Those whose text begins as one of %(2)s merge nothing, nor
    # those whose history says %(3)s.
    "merged": "SELECT to_char(at AT TIME ZONE %(1)s, 'YYYY-MM-DD'), count(*) FROM ticket,"
    " LATERAL (SELECT coalesce(max(at) FILTER (WHERE what ~ '^merged(;|$)'), max(at)) AS at,"
    " bool_or(strpos(what, %(3)s) > 0) AS nothing"
    " FROM history WHERE history.project = ticket.project AND ticket = ticket.id) AS ended"
    " WHERE project = %(p)s AND step = 'done' AND NOT nothing"
    " AND NOT spec ^@ ANY(%(2)s::text[]) GROUP BY 1",
    # The tokens sent and written on each of those days, as each job's line says them.
    "spent": "SELECT to_char(at AT TIME ZONE %(1)s, 'YYYY-MM-DD'),"
    f" {_ADDED.format(1, 2)}, {_ADDED.format(3, 4)} FROM history, regexp_match(what,"
    " '^[^:]*(?: used| interrupted [(]started [^)]*[)][.] Last reported usage was)"
    " ([0-9.]+)([kM]?) tokens in, ([0-9.]*[0-9])([kM]?) out[.]?$') AS m"
    " WHERE project = %(p)s AND strpos(what, ' tokens in, ') > 0 AND m IS NOT NULL"
    " GROUP BY 1",
    # A lesson is kept with the place the history had reached, to tell the tickets after it.
    "learn": "INSERT INTO lesson (project, text, since) SELECT %(p)s, %(1)s,"
    " coalesce(max(id), 0) FROM history WHERE project = %(p)s ON CONFLICT DO NOTHING",
    "unlearn": "DELETE FROM lesson WHERE project = %(p)s AND text = %(1)s",
    "lessons": "SELECT text, since, to_char(made AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI:SS')"
    " FROM lesson WHERE project = %(p)s ORDER BY id",
    "reached": "SELECT ticket, max(id) FROM history WHERE project = %(p)s GROUP BY ticket",
    "give": "INSERT INTO given (project, ticket, text) VALUES (%(p)s, %(1)s, %(2)s)"
    " ON CONFLICT DO NOTHING",
    "given": "SELECT ticket, text FROM given WHERE project = %(p)s ORDER BY id",
    # A list moved here from a project's folder: each ticket under the number it had, and its
    # history with the times it had. Sent again, they take the place of what was sent before.
    "import": "WITH counted AS (UPDATE project SET tickets = GREATEST(tickets, %(1)s)"
    " WHERE id = %(p)s) INSERT INTO ticket (project, id, title, spec, step, attempts, note,"
    " stopped, protected, epic, follows, asking, behaviour, computer) VALUES (%(p)s, %(1)s,"
    " %(2)s, %(3)s, %(4)s, %(5)s, %(6)s, %(7)s, %(8)s, %(9)s, %(10)s, %(11)s, %(12)s,"
    " CASE WHEN %(13)s::boolean THEN %(by)s ELSE '' END) ON CONFLICT (project, id) DO UPDATE"
    " SET (title, spec, step, attempts, note, stopped, protected, epic, follows, asking,"
    " behaviour, computer) = (EXCLUDED.title, EXCLUDED.spec, EXCLUDED.step,"
    " EXCLUDED.attempts, EXCLUDED.note, EXCLUDED.stopped, EXCLUDED.protected, EXCLUDED.epic,"
    " EXCLUDED.follows, EXCLUDED.asking, EXCLUDED.behaviour, EXCLUDED.computer)",
    "relate": "WITH gone AS (DELETE FROM history WHERE project = %(p)s AND ticket = %(1)s)"
    " INSERT INTO history (project, ticket, at, what, by) SELECT %(p)s, %(1)s,"
    " (line->>0)::timestamp AT TIME ZONE 'UTC', line->>1, %(by)s"
    " FROM json_array_elements(%(2)s::json) WITH ORDINALITY AS said (line, place)"
    " ORDER BY place",
    # What a computer sends for the page, and what the page is shown of it.
    "tests": "INSERT INTO tests (project, ticket, files) VALUES (%(p)s, %(1)s, %(2)s)"
    " ON CONFLICT (project, ticket) DO UPDATE SET files = EXCLUDED.files, own = '{}'",
    "tested": "SELECT files, own FROM tests WHERE project = %(p)s AND ticket = %(1)s",
    "retest": "UPDATE tests SET own = %(1)s WHERE project = %(p)s AND ticket = %(2)s",
    "document": "INSERT INTO document (project, path, text) VALUES (%(p)s, %(1)s, %(2)s)"
    " ON CONFLICT (project, path) DO UPDATE SET text = EXCLUDED.text",
    "undocument": "DELETE FROM document WHERE project = %(p)s AND path = %(1)s",
    "documents": "SELECT path, md5(text) FROM document WHERE project = %(p)s ORDER BY path",
    "read": "SELECT text FROM document WHERE project = %(p)s AND path = %(1)s",
    "here": "INSERT INTO team (project, computer, agents) VALUES (%(p)s, %(by)s, %(1)s)"
    " ON CONFLICT (project, computer) DO UPDATE SET agents = EXCLUDED.agents",
    "gone": "DELETE FROM team WHERE project = %(p)s AND computer = %(by)s",
    "teams": "SELECT computer, agents FROM team WHERE project = %(p)s ORDER BY computer",
    "work": "INSERT INTO work (project, computer, agent, lines)"
    " VALUES (%(p)s, %(by)s, %(1)s, %(2)s)"
    " ON CONFLICT (project, computer, agent) DO UPDATE SET lines = EXCLUDED.lines",
    # What an agent did in one job, kept whole and never thrown away; and what is read of it.
    "did": "INSERT INTO job (project, ticket, step, attempt, agent, computer, took, answer,"
    " said, spent, work) VALUES (%(p)s, %(1)s, %(2)s, %(3)s, %(4)s, %(by)s, %(5)s, %(6)s,"
    " %(7)s, %(8)s, %(9)s)",
    "jobs": "SELECT id, step, attempt, agent, computer,"
    " to_char(ended AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI:SS'), took, answer, said, spent"
    f" FROM job {_ONE.replace('id =', 'ticket =')} %(1)s ORDER BY id",
    "job": f"SELECT ticket, step, agent, computer, work FROM job {_ONE} %(1)s",
    "worked": "SELECT lines FROM work WHERE project = %(p)s AND computer = %(1)s AND agent = %(2)s",
}


Whose = Literal["computer", "person"]  # whose key it is, and the table it is kept in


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

    def new_key(self, name: str, of: Whose = "computer") -> str:
        """A key for a computer, or the code of a `person`, in place of the one it had. Only
        its fingerprint is kept."""
        key = secrets.token_urlsafe(32)
        self._run(
            f"INSERT INTO {of} (name, key) VALUES (%(n)s, %(k)s)"
            " ON CONFLICT (name) DO UPDATE SET key = EXCLUDED.key",
            {"n": name, "k": _fingerprint(key)},
        )
        return key

    def known(self, key: str, of: Whose = "computer") -> str:
        """The computer a key belongs to, or the `person` a code does; "" when nobody's."""
        asked = f"SELECT name FROM {of} WHERE key = %(k)s"
        found = self._run(asked, {"k": _fingerprint(key)})
        return str(found[0][0]) if found else ""

    def projects(self) -> list[tuple[str, str]]:
        """What each project is called by the server, and its name, in the order of the names."""
        found = self._run("SELECT id, name FROM project ORDER BY lower(name), made")
        return [(str(number), str(name)) for number, name in found]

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
        except psycopg.OperationalError:
            raise  # the database is away: nothing is wrong with the question
        except psycopg.Error as error:
            raise ValueError(f"`{what}` could not be carried out: {error}") from error
