"""The ticket list: what was asked, where each ticket is and what happened to it.

It stores and answers; it decides nothing. `Tickets` is what the other pieces use; where the
list is kept is whoever it is given to ask: one SQLite file in the project's folder, or
anything else that answers the same questions by name, each with one statement.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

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
        self.wait(ticket, [*self.get(ticket).follows, earlier])

    def wait(self, ticket: int, follows: list[int]) -> None:
        """Have the ticket wait for these to be finished, and for no other."""
        self._ask("follow", json.dumps(follows), ticket)

    def delete(self, ticket: int) -> bool:
        """Leave nothing of a proposal; only a server can. Returns whether it is gone: not
        when it was accepted meanwhile, or another ticket has begun to wait for it."""
        return bool(self._ask("delete", ticket))

    def protect(self, ticket: int, files: dict[str, str], texts: dict[str, str]) -> None:
        """Keep the fingerprints of the files a ticket's coder may not change, and what
        each says, for whoever reads them where the ticket's copy is not."""
        self._ask("protect", json.dumps(files), ticket)
        self._ask("tests", ticket, json.dumps(texts))

    def tested(self, ticket: int) -> tuple[dict[str, str], dict[str, Any]]:
        """What each file of the ticket's behaviour tests said when it was last protected, and
        what the user made of them since. Neither, where no server keeps the list; an older
        server knows the first alone."""
        kept = [json.loads(part) for row in self._ask("tested", ticket) for part in row]
        texts, own = [*kept, {}, {}][:2]
        return texts, own

    def retest(self, ticket: int, own: dict[str, Any]) -> None:
        """Keep what the user made of the behaviour tests, until they are protected again."""
        self._ask("retest", json.dumps(own), ticket)

    def assign(self, ticket: int, worker: str) -> None:
        """Say which agent is doing a job on the ticket right now; nobody, with "". Either
        way, nothing has been spent on it yet."""
        since = f"{datetime.now():%Y-%m-%d %H:%M}" if worker else ""
        self._ask("assign", worker, since, ticket)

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

    def undescribe(self, epic: str) -> None:
        """Forget what an epic was said to be for."""
        self._ask("undescribe", epic)

    def rename(self, epic: str, name: str) -> None:
        """Call an epic something else, with all that is in it."""
        self._ask("rename", epic, name)

    def described(self) -> dict[str, str]:
        """What each epic that has a description is for."""
        return {name: description for name, description in self._ask("described")}

    def learn(self, lesson: str) -> None:
        """Keep a lesson, as of now; one already kept stays as it was."""
        self._ask("learn", lesson)

    def unlearn(self, lesson: str) -> None:
        self._ask("unlearn", lesson)

    def lessons(self) -> list[tuple[str, int, str]]:
        """Each lesson kept, where the project's history was when it was learnt, and when."""
        return [(text, int(since), str(made)) for text, since, made in self._ask("lessons")]

    def reached(self) -> dict[int, int]:
        """Where the project's history was when each ticket last had something happen."""
        return {int(ticket): int(place) for ticket, place in self._ask("reached")}

    def give(self, ticket: int, lesson: str) -> None:
        """Remember that somebody working on the ticket was told a lesson."""
        self._ask("give", ticket, lesson)

    def given(self) -> list[tuple[int, str]]:
        """Each ticket with a lesson somebody working on it was told, in that order."""
        return [(int(ticket), str(lesson)) for ticket, lesson in self._ask("given")]

    def record(self, ticket: int, what: str) -> None:
        self._ask("record", ticket, what)

    def said(self, beginning: str) -> list[str]:
        """What the histories of all tickets say that begins so, the oldest first."""
        return [str(what) for (what,) in self._ask("said", beginning)]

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
