"""What the page is shown and what is asked from it: every project's tickets, read and changed
by `dk`'s own pieces, and what the computers working them sent.
"""

from __future__ import annotations

import json
import re
import threading
from collections.abc import Collection, Iterator
from typing import Any

from dk import orders, process, spent
from dk.audits import report
from dk.jobs import PRINCIPAL
from dk.tickets import Ask, Ticket, Tickets
from dk.views import kind
from dkserver import numbers
from dkserver.store import Store

_REPORT = re.compile(report("(.+)", r"(\d{4}-\d\d-\d\d)"))  # an audit's report: its day, its kind
_ONE_AT_A_TIME = threading.Lock()  # what an order says is caught as it is printed
_JOB = ("id", "step", "attempt", "agent", "computer", "ended", "took", "answer", "said", "spent")
_OVER = (process.DONE, process.CANCELLED)


def _facts(ticket: Ticket, steps: dict[int, str]) -> dict[str, object]:
    """A ticket as the page shows it in a list."""
    what = ticket.step if ticket.step in _OVER else kind(ticket, steps)
    return {
        **{name: getattr(ticket, name) for name in ("id", "title", "step", "attempts", "epic")},
        **{name: getattr(ticket, name) for name in ("follows", "worker", "since")},
        "kind": what,
        "behaviour": ticket.behaviour,
        "note": ticket.note if ticket.stopped else "",
        "waits": process.held_by(ticket.follows, steps) if what == "held" else [],
    }


def _epics(
    tickets: list[Ticket], closed: Collection[str], described: dict[str, str], trusted: set[str]
) -> Iterator[dict[str, object]]:
    """Each epic with its tickets; it follows the epics that tickets of its own follow."""
    steps = {ticket.id: ticket.step for ticket in tickets}
    home = {ticket.id: ticket.epic for ticket in tickets}
    for epic in sorted({ticket.epic for ticket in tickets}):
        inside = [ticket for ticket in tickets if ticket.epic == epic]
        ahead = {home[number] for ticket in inside for number in ticket.follows}
        yield {
            "name": epic,
            "closed": epic in closed,
            "trusted": epic in trusted,
            "description": described.get(epic, ""),
            "done": [ticket.step for ticket in inside].count(process.DONE),
            "follows": sorted(ahead - {epic, ""}),
            "tickets": [_facts(ticket, steps) for ticket in inside],
        }


def _team(teams: list[Any], tickets: list[Ticket]) -> Iterator[dict[str, object]]:
    """Each agent of each computer working on the project and the ticket it is on, and each
    check such a computer is itself running."""
    for computer, agents in teams:
        mine = [ticket for ticket in tickets if ticket.elsewhere == computer]
        busy = {ticket.worker: ticket for ticket in mine if ticket.worker}
        roles = dict(json.loads(agents))
        idle = [name for name, role in roles.items() if role != PRINCIPAL and name not in busy]
        for name in sorted([*busy, *idle], key=[*roles, *busy].index):
            who = {"computer": computer, "name": name, "role": roles.get(name, "")}
            yield who | _doing(busy.get(name))


def _doing(on: Ticket | None) -> dict[str, object]:
    """What the line of an agent says of the ticket it is on, if it is on one."""
    if not on:
        return {"ticket": None, "since": "", "spent": ""}
    return {"ticket": on.id, "since": on.since, "spent": spent.said(on.spent)}


def _audits(documents: list[str]) -> list[dict[str, object]]:
    """The reports the audits left, by the day each was made, the latest day first."""
    days: dict[str, list[dict[str, str]]] = {}
    for path in documents:
        if found := _REPORT.fullmatch(path):
            name = found[2].replace("-", " ")
            days.setdefault(found[1], []).append({"path": path, "name": name})
    return [{"day": day, "reports": days[day]} for day in sorted(days, reverse=True)]


def _written(ask: Ask, what: str) -> dict[str, object]:
    """What the computers sent of a project: `docs`, `audits`, `doc/PATH` for one of either,
    or `work/COMPUTER/AGENT` for the last lines of an agent's work."""
    about, _, name = what.partition("/")
    if about == "doc":
        found = ask("read", name)
        if not found:
            raise LookupError(f"there is no document {name}")
        return {"path": name, "text": found[0][0]}
    if about == "work":
        computer, _, agent = name.partition("/")
        found = ask("worked", computer, agent)
        if not found:
            raise LookupError(f"{agent} of {computer} has sent no work")
        return {"computer": computer, "agent": agent, "lines": found[0][0]}
    documents = [path for path, _ in ask("documents")]
    if what == "audits":
        return {"days": _audits(documents)}
    if what == "docs":  # the reports of the audits have their own page
        return {"files": [path for path in documents if not _REPORT.fullmatch(path)]}
    raise LookupError(f"there is nothing called {what}")


def _ticket(ask: Ask, tickets: Tickets, number: int) -> dict[str, object]:
    ticket = tickets.get(number)
    position = process.Position(ticket.step, ticket.attempts, ticket.note, ticket.stopped)
    texts = json.loads(next(iter(ask("tested", number)), ["{}"])[0])
    return {
        **_facts(ticket, {other.id: other.step for other in tickets.all()}),
        "spec": ticket.spec,
        "computer": ticket.elsewhere,
        "editable": process.untouched(position, ticket.worker),
        "history": tickets.history(ticket.id),
        "approval": process.waiting(process.PROCESS, position),
        "tests": [{"name": name, "text": texts.get(name, "")} for name in sorted(ticket.protected)],
        "jobs": [
            dict(zip(_JOB, (*job[:-1], json.loads(job[-1])), strict=True))
            for job in ask("jobs", number)
        ],
    }


def _job(ask: Ask, number: int) -> dict[str, object]:
    """All that an agent wrote in one job, and whose job it was."""
    found = ask("job", number)
    if not found:
        raise LookupError(f"there is no job {number}")
    return dict(zip(("ticket", "step", "agent", "computer", "work"), found[0], strict=True))


def _shown(ask: Ask, what: str) -> dict[str, object]:
    """What the page asks for of one project: `board`, `ticket/N`, `job/N` for all an agent
    wrote in one, or what was written."""
    tickets = Tickets(ask)
    about, _, number = what.partition("/")
    if what == "board":
        listed = tickets.all()
        epics = _epics(listed, tickets.closed(), tickets.described(), tickets.trusted())
        return {"agents": [*_team(ask("teams"), listed)], "epics": [*epics]}
    if about == "ticket" and number.isdigit():
        return _ticket(ask, tickets, int(number))
    if about == "job" and number.isdigit():
        return _job(ask, int(number))
    return _written(ask, what)


def _home(ask: Ask, number: str, name: str) -> dict[str, object]:
    """A project on the front page: what waits for the user there, and who is working."""
    listed = Tickets(ask).all()
    steps = {ticket.id: ticket.step for ticket in listed}
    known = {ticket.id: ticket for ticket in listed}
    teams = ask("teams")
    facts = [_facts(ticket, steps) for ticket in listed]
    return {
        **{"id": number, "name": name, "computers": [computer for computer, _ in teams]},
        "done": [*steps.values()].count(process.DONE),
        "total": len(listed) - [*steps.values()].count(process.CANCELLED),
        "needs": [ticket for ticket in facts if ticket["kind"] in ("stopped", "proposed")],
        "working": [
            {**agent, "title": known[on].title, "step": known[on].step}
            for agent in _team(teams, listed)
            if isinstance(on := agent["ticket"], int)
        ],
    }


def _asking(store: Store, project: str, by: str) -> Ask:
    return lambda what, *values: store.ask(project, by, what, list(values))


def data(store: Store, what: str) -> object:
    """What the page asks for: `home`, `numbers/ZONE` for what each project merged and spent
    by the days of a time zone, or `p/PROJECT/...` for something of one project. LookupError
    for what there is not; ValueError for what cannot be asked so."""
    projects = store.projects()
    if what == "home":
        found = [_home(_asking(store, number, ""), number, name) for number, name in projects]
        return {"projects": found}
    if what.startswith("numbers/"):
        zone = what.partition("/")[2]
        return {"projects": {n: numbers.by_day(_asking(store, n, ""), zone) for n, _ in projects}}
    match what.split("/", 2):
        case ["p", project, about] if project in dict(projects):
            name = dict(projects)[project]
            return {"project": name, **_shown(_asking(store, project, ""), about)}
    raise LookupError(f"there is nothing called {what}")


def order(store: Store, by: str, project: str, asked: object) -> str:
    """Carry out what a person asked for from the page, as the command of that name would.
    Returns what the command says; ValueError for what cannot be done."""
    with _ONE_AT_A_TIME:
        try:
            return orders.asked(Tickets(_asking(store, project, by)), asked)
        except LookupError as error:
            raise ValueError(str(error)) from None
