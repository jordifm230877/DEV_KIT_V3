"""The projects as the page's board shows them: the open epics with their tickets, what is in
no epic, a line for each closed epic, and who is working on what.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Collection, Iterator
from typing import Any

from dk import documents, lessons, process
from dk.jobs import PRINCIPAL
from dk.tickets import Ask, Ticket, Tickets

OVER = (process.DONE, process.CANCELLED)
_WRITTEN = {"documentation": documents.epic, "lessons": lessons.epic}


def position(ticket: Ticket) -> process.Position:
    return process.Position(ticket.step, ticket.attempts, ticket.note, ticket.stopped)


def _kind(ticket: Ticket, held: list[int]) -> str:
    """What a ticket is to the reader: `proposed`; `yours`, when its behaviour tests wait for
    their word; `stopped`, when it needs an answer; `paused` by them; `working`, with somebody
    on it; `held` by other tickets; `queued` for somebody free; `done` or `cancelled`."""
    if ticket.step in (*OVER, process.PROPOSED):
        return ticket.step
    if ticket.stopped:
        if process.waiting(process.PROCESS, position(ticket)):
            return "yours"
        return "paused" if ticket.note.startswith(process.PAUSED) else "stopped"
    if ticket.worker:
        return "working"
    return "held" if held else "queued"


def facts(ticket: Ticket, steps: dict[int, str]) -> dict[str, Any]:
    """A ticket as a list shows it; `steps` says where every ticket of the project is."""
    held = process.held_by(ticket.follows, steps)
    kind = _kind(ticket, held)
    return {
        **{name: getattr(ticket, name) for name in ("id", "title", "worker")},
        "step": process.due(ticket.step, ticket.behaviour),
        "computer": ticket.elsewhere,
        "kind": kind,
        "waits": held if kind == "held" else [],
    }


def ahead(epic: str, tickets: list[Ticket]) -> set[str]:
    """The epics that this one follows: those of the tickets that its own follow."""
    home = {ticket.id: ticket.epic for ticket in tickets}
    followed = {home.get(n, "") for one in tickets if one.epic == epic for n in one.follows}
    return followed - {epic, ""}


def writing(tickets: list[Ticket], steps: dict[int, str]) -> dict[str, list[dict[str, Any]]]:
    """What is still being written of the epics that were closed, by epic: `what` it is, the
    documentation or the lessons, with the ticket that does it."""
    found: dict[str, list[dict[str, Any]]] = {}
    for ticket in tickets:
        if ticket.epic or ticket.step in OVER:
            continue
        for what, of in _WRITTEN.items():
            if epic := of(ticket.spec):
                found.setdefault(epic, []).append({"what": what, **facts(ticket, steps)})
    return found


def _epics(
    tickets: list[Ticket], steps: dict[int, str], listed: Tickets, closed: Collection[str]
) -> Iterator[dict[str, Any]]:
    """Each epic that is open, also one only described so far, or closed and still written of,
    with its tickets. One that follows a closed epic is held back by nothing, so only the open
    ones are named."""
    late, trusted = writing(tickets, steps), listed.trusted()
    for epic in sorted({one.epic for one in tickets if one.epic} | listed.described().keys()):
        if epic in closed and epic not in late:
            continue
        yield {
            "name": epic,
            "closed": epic in closed,
            "trusted": epic in trusted,
            "follows": sorted(ahead(epic, tickets) - set(closed)),
            "writing": late.get(epic, []),
            "tickets": [facts(ticket, steps) for ticket in tickets if ticket.epic == epic],
        }


def _team(teams: list[Any], tickets: list[Ticket]) -> Iterator[dict[str, Any]]:
    """Each agent of each computer working on the project, with the ticket it is on, and then
    the checks such a computer is itself running, one for each ticket they are run on."""
    for computer, agents in teams:
        roles = dict(json.loads(agents))
        on = [one for one in tickets if one.worker and one.elsewhere == computer]
        busy = [one.worker for one in on]
        idle = [name for name, role in roles.items() if role != PRINCIPAL and name not in busy]
        lines = [*((one.worker, _doing(one)) for one in on), *((name, {}) for name in idle)]
        place = [*roles, *busy]
        for name, doing in sorted(lines, key=lambda line: place.index(line[0])):
            yield {"computer": computer, "name": name, "role": roles.get(name, ""), **doing}


def _doing(on: Ticket) -> dict[str, Any]:
    """What is said of the ticket an agent is on."""
    where = {"ticket": on.id, "title": on.title, "step": on.step}
    return {**where, "since": on.since, "spent": on.spent}


def project(ask: Ask, number: str, name: str) -> dict[str, Any]:
    tickets = Tickets(ask)
    listed = tickets.all()
    steps = {ticket.id: ticket.step for ticket in listed}
    closed = tickets.closed()
    shown = [*_epics(listed, steps, tickets, closed)]
    done = Counter(ticket.epic for ticket in listed if ticket.step == process.DONE)
    folded = sorted(closed - {epic["name"] for epic in shown})
    loose = [ticket for ticket in listed if not ticket.epic and ticket.step not in OVER]
    return {
        **{"id": number, "name": name, "lessons": len(tickets.lessons())},
        "done": done.total(),
        "total": len(listed) - [*steps.values()].count(process.CANCELLED),
        "last": max(steps, default=0),  # the number of the last ticket, wherever it is
        "agents": [*_team(ask("teams"), listed)],
        "epics": shown,
        "loose": [facts(ticket, steps) for ticket in loose],
        "ended": done[""],  # the tickets in no epic that are done
        "closed": [{"name": epic, "done": done[epic]} for epic in folded],
    }
