"""What the ticket list answers to the pieces that use it, whoever keeps it."""

from __future__ import annotations

import pytest
from conftest import Project

from dk.tickets import Tickets


@pytest.fixture
def tickets(project: Project) -> Tickets:
    project.configure(coder="print('RESULT: done')")
    project.dk("add", "One", "--spec", "a")
    project.dk("add", "Two", "--spec", "b")
    return project.tickets()


def test_a_job_that_starts_has_spent_nothing_yet(tickets: Tickets) -> None:
    tickets.spend(1, (500, 40))

    tickets.assign(1, "coder-1")

    assert tickets.get(1).spent == (0, 0) and tickets.get(1).worker == "coder-1"


def test_what_is_added_to_a_ticket_stands_apart_from_what_it_said(tickets: Tickets) -> None:
    tickets.amend(1, "And in Catalan.")

    assert tickets.get(1).spec.endswith("a\n\nAnd in Catalan.") and tickets.get(2).spec == "b"


def test_a_ticket_that_is_not_there_is_not_another_one(project: Project, tickets: Tickets) -> None:
    assert "there is no ticket #0" in project.refused("show", "0")
    assert "there is no ticket #3" in project.refused("show", "3")
    assert tickets.get(2).title == "Two"


def test_saying_twice_that_an_epic_is_closed_or_trusted_changes_nothing(tickets: Tickets) -> None:
    for _ in range(2):
        tickets.close("Work")
        tickets.trust("Work", True)

    assert tickets.closed() == {"Work"} and tickets.trusted() == {"Work"}

    tickets.reopen("Work")
    tickets.trust("Work", False)

    assert tickets.closed() == set() and tickets.trusted() == set()


def test_an_epic_described_again_is_for_what_was_said_last(tickets: Tickets) -> None:
    tickets.describe("Work", "first")
    tickets.describe("Work", "second")

    assert tickets.described() == {"Work": "second"}
