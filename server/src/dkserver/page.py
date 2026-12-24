"""What the page is shown and what is asked from it: every project's tickets, read and changed
by `dk`'s own pieces, and what the computers working them sent.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from typing import Any

from dk import asked
from dk.tickets import Ask, Tickets
from dkserver import boards, numbers, papers, taught, written
from dkserver.store import Store

_ONE_AT_A_TIME = threading.Lock()  # what an order says is caught as it is printed

# What the page asks for of one project, by the word it begins with; the rest names which.
_OF_ONE: dict[str, Callable[[Ask, str], dict[str, Any]]] = {
    "ticket": lambda ask, number: papers.ticket(ask, _number(number)),
    "epic": papers.epic,
    "job": lambda ask, number: papers.job(ask, _number(number)),
    "docs": lambda ask, _: written.documents(ask),
    "audits": lambda ask, _: written.audits(ask),
    "doc": written.document,
    "work": written.work,
}


def _number(said: str) -> int:
    if not said.isdigit():
        raise LookupError(f"there is nothing numbered {said}")
    return int(said)


def _asking(store: Store, project: str, by: str) -> Ask:
    return lambda what, *values: store.ask(project, by, what, list(values))


def data(store: Store, what: str) -> object:
    """What the page asks for: `projects`, each with its board; `lessons`, those each
    keeps; `numbers/ZONE`, what each merged and spent by the days of a time zone; or
    `p/PROJECT/...`, something of one project. LookupError for what there is not; ValueError
    for what cannot be asked so."""
    projects = [(number, name, _asking(store, number, "")) for number, name in store.projects()]
    about, _, rest = what.partition("/")
    if what == "projects":  # `home` once: a page left open then would take this for the old one
        return {"projects": [boards.project(ask, number, name) for number, name, ask in projects]}
    if about == "numbers":
        return {"projects": {number: numbers.by_day(ask, rest) for number, _, ask in projects}}
    if what == "lessons":
        return {"projects": {number: taught.kept(ask) for number, _, ask in projects}}
    wanted, _, more = rest.partition("/")
    part, _, which = more.partition("/")
    for number, name, ask in projects:
        if about == "p" and number == wanted and part in _OF_ONE:
            return {"project": name, **_OF_ONE[part](ask, which)}
    raise LookupError(f"there is nothing called {what}")


def order(store: Store, by: str, project: str, what: object) -> str:
    """Carry out what a person asked for from the page, as the command of that name would.
    Returns what the command says; ValueError for what cannot be done."""
    with _ONE_AT_A_TIME:
        try:
            return asked.carried_out(Tickets(_asking(store, project, by)), what)
        except LookupError as error:
            raise ValueError(str(error)) from None
