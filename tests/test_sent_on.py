"""A ticket the user sends on is taken up at once by work already going on, so what the
user said has to be part of it before it is let go.

Sent on from the conversation with the list on a server, a ticket was let go first: the
coder started before the answer was written, did not find it and asked again."""

from __future__ import annotations

from typing import Any

import pytest
from conftest import Project

from dk import orders
from dk.tickets import Tickets


class Watched:
    """Whoever keeps the list, noting what each ticket asked for when it was moved."""

    def __init__(self, project: Project) -> None:
        self._ask, self.asked = project.tickets()._ask, [""]

    def __call__(self, what: str, *values: object) -> list[Any]:
        if what == "move":
            self.asked.append(self._ask("get", values[-1])[0][2])
        return self._ask(what, *values)


@pytest.mark.parametrize(
    ("step", "order"),
    [
        ("code", lambda tickets: orders.retry(tickets, 1, "in Catalan")),
        ("approve", lambda tickets: orders.decide(tickets, 1, False, "in Catalan")),
    ],
)
def test_what_the_user_says_is_in_the_ticket_before_it_goes_on(
    project: Project, step: str, order: Any
) -> None:
    project.dk("add", "Greet", "--spec", "Say hello.")
    watched = Watched(project)
    Tickets(watched).protect(1, {"tests/behaviour/greet.txt": "its fingerprint"}, {})
    Tickets(watched).move(1, step, 0, "which language?", True)

    order(Tickets(watched))

    assert "in Catalan" in watched.asked[-1]
