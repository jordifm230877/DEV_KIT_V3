"""A lesson that few tickets are given is taken out when lessons are next kept. On a real
project 24 of the 40 lessons a week old or more had not been given to the 10 tickets a lesson
is weighed on, 5 of its 56 to none, and one to 97 tickets of 186: such a lesson is never found
to help or not, and each one more makes the five of a ticket harder to choose."""

from __future__ import annotations

import pytest
from conftest import Project
from test_lessons import WRITES, kept, rejected_once

from dk import lessons

GIVEN = "- [coder] Bow before greeting. Prevents: a greeting without a bow. (#8, #9)"
SELDOM = "- [tester] Curtsy first. Prevents: a greeting without a curtsy. (#8, #9)"
QUIET = "print('RESULT: done')"  # an auditor that leaves the lessons as they are


@pytest.fixture(autouse=True)
def two_tickets_are_many(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(lessons, "SINCE", 2)
    monkeypatch.setattr(lessons, "FEW", 2)


def closed(project: Project, later: int, given_up: int = 0) -> str:
    """An epic that went wrong once, two lessons kept then and tickets finished after them;
    nobody tests here, so no ticket is given the tester's. What its lessons ticket tells."""
    rejected_once(project, auditor=QUIET, coder=WRITES)
    for lesson in (GIVEN, SELDOM):
        project.tickets().learn(lesson)
    for number in range(later):
        project.dk("add", f"Greet {number}", "--spec", "Say hello.", "--epic", "Manners")
    project.dk("run")
    for number in range(given_up):
        project.dk("add", f"Wave {number}", "--spec", "Wave.", "--epic", "Manners")
        project.dk("cancel", str(later + number + 2))
    project.dk("close", "Manners")
    project.dk("run")
    return project.dk("show", str(later + given_up + 2))


def test_a_lesson_few_of_the_tickets_since_were_given_is_taken_out(project: Project) -> None:
    shown = closed(project, later=2)

    assert kept(project) == [GIVEN], "given to both, as many as it takes to stay"
    assert f"took out, given to 0 of the 2 tickets finished since: {SELDOM}" in shown


def test_a_lesson_is_left_until_enough_tickets_finished_since(project: Project) -> None:
    shown = closed(project, later=1)

    assert kept(project) == [GIVEN, SELDOM]
    assert "took out" not in shown


def test_a_ticket_given_up_is_not_one_finished_since(project: Project) -> None:
    shown = closed(project, later=1, given_up=1)

    assert kept(project) == [GIVEN, SELDOM]
    assert "took out" not in shown
