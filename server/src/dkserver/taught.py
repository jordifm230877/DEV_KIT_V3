"""The lessons the projects keep, for the page to show and the user to change."""

from __future__ import annotations

from collections import Counter
from typing import Any

from dk import lessons
from dk.tickets import Ask, Tickets


def kept(ask: Ask) -> list[dict[str, Any]]:
    """Each lesson of a project, the newest first: its line, the parts it is made of, the day
    since when it is kept and how many tickets of the project's epics were given it."""
    tickets = Tickets(ask)
    ordinary = {ticket.id for ticket in tickets.all() if ticket.epic}
    given = Counter(lesson for number, lesson in tickets.given() if number in ordinary)
    return [
        {
            **{"lesson": line, "since": made, "given": given[line]},
            **dict(zip(("whose", "text", "prevents", "tickets"), lessons.parts(line), strict=True)),
        }
        for line, _, made in reversed(tickets.lessons())
    ]
