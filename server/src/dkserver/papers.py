"""A ticket, an epic or a job as the page shows it whole."""

from __future__ import annotations

import json
import re
from typing import Any

from dk import behaviour, process, upkeep, writing
from dk.tickets import Ask, Ticket, Tickets
from dkserver import boards

_JOB = ("id", "step", "attempt", "agent", "computer", "ended", "took", "answer", "said", "spent")
# How a history tells what somebody wrote for the others: the user and the Principal to
# whoever works on the ticket next, an agent to the user.
_SAID = re.compile(r"(?:noted|sent on|approved|rejected) by (the user|\S+): (.+)", re.S)
_NOTED = re.compile(r"(\S+) noted: (.+)", re.S)


def _notes(added: list[tuple[str, str]], history: list[Any]) -> list[dict[str, str]]:
    """What was said of a ticket as it went: who said it, when and what. What was `added` to
    its text and no line of its history tells, as in an old list, has no time and goes first."""
    told = [
        {"by": found[1], "at": at, "text": found[2]}
        for at, what in history
        if (found := _SAID.fullmatch(what) or _NOTED.fullmatch(what))
    ]
    known = {note["text"] for note in told}
    return [{"by": by, "at": "", "text": text} for by, text in added if text not in known] + told


def _tests(tickets: Tickets, one: Ticket) -> list[dict[str, Any]]:
    """The behaviour tests of a ticket: what each file says, what it said when its test-writer
    left it, and what the user did to its scenarios since."""
    (written, _), own = tickets.tested(one.id), behaviour.own(tickets, one.id)
    return [
        {
            **{"name": name, "text": own.files.get(name, written.get(name, ""))},
            **{"was": written.get(name, ""), "marks": own.marks.get(name, {})},
        }
        for name in sorted(one.protected)
    ]


def _named(some: list[Ticket]) -> list[dict[str, Any]]:
    return [{"id": one.id, "title": one.title} for one in some]


def ticket(ask: Ask, number: int) -> dict[str, Any]:
    tickets = Tickets(ask)
    one, listed = tickets.get(number), tickets.all()
    position = boards.position(one)
    asked, added = writing.parted(one.spec)
    history = ask("history", number)
    said = one.stopped or one.note.startswith((process.PULL, process.CHANGED))
    return {
        **boards.facts(one, {other.id: other.step for other in listed}),
        **{name: getattr(one, name) for name in ("epic", "attempts", "behaviour", "since")},
        "spec": asked,
        "note": one.note if said else "",
        "spent": one.spent,
        "approval": process.waiting(process.PROCESS, position),
        "editable": process.undecided(position),
        "steps": [step.name for step in upkeep.work(one)],
        "follows": _named([other for other in listed if other.id in one.follows]),
        "leads": _named([other for other in listed if number in other.follows]),
        "notes": _notes(added, history),
        "tests": _tests(tickets, one),
        "history": history,
        "jobs": [
            dict(zip(_JOB, (*job[:-1], json.loads(job[-1])), strict=True))
            for job in ask("jobs", number)
        ],
    }


def epic(ask: Ask, name: str) -> dict[str, Any]:
    """An epic and all its tickets; with no name, the tickets in none."""
    tickets = Tickets(ask)
    listed = tickets.all()
    inside, said = [one for one in listed if one.epic == name], tickets.described().get(name, "")
    if name and not inside and not said:
        raise LookupError(f"there is no epic {name}")
    steps = {one.id: one.step for one in listed}
    others = sorted({one.epic for one in listed} - {name, ""})
    return {
        "name": name,
        "closed": name in tickets.closed(),
        "trusted": name in tickets.trusted(),
        "description": said,
        "follows": sorted(boards.ahead(name, listed)),
        "leads": [other for other in others if name in boards.ahead(other, listed)],
        "writing": boards.writing(listed, steps).get(name, []),
        "tickets": [boards.facts(one, steps) for one in inside],
    }


def job(ask: Ask, number: int) -> dict[str, Any]:
    """All that an agent wrote in one job, and whose job it was."""
    found = ask("job", number)
    if not found:
        raise LookupError(f"there is no job {number}")
    return dict(zip(("ticket", "step", "agent", "computer", "work"), found[0], strict=True))
