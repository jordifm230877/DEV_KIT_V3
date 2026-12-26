"""From the page the user begins an epic, writes tickets in it that wait for others, and deletes
a proposal, or an epic with no ticket."""

from __future__ import annotations

from typing import Any

import pytest
from conftest import Project, Site, on_a_server
from test_behaviour_tests import HELLO
from test_page_orders import order

pytestmark = on_a_server


@pytest.fixture(autouse=True)
def manners(project: Project, site: Site) -> None:
    """The project, with an epic that has no ticket."""
    project.configure(coder=HELLO)
    begun = order(project, do="begin", name=" Good  manners ", spec="Goal:\nGuests feel welcome.")
    assert begun == (200, {"said": "Good manners described"})


def add(project: Project, named: str, *follows: int, **more: Any) -> tuple[int, dict[str, str]]:
    about = {"title": named, "spec": f"{named}.", "epic": "Good manners", "follows": [*follows]}
    return order(project, do="add", **{**about, **more})


def deleted(project: Project, number: int) -> tuple[int, str]:
    status, answer = order(project, do="delete", ticket=number)
    return status, answer.get("said") or answer["error"]


def waits(project: Project) -> dict[int, list[int]]:
    return {one.id: one.follows for one in project.tickets().all()}


def test_an_epic_is_begun_and_found_with_no_ticket(project: Project, site: Site) -> None:
    epic = site("/api/epic/Good%20manners")

    assert (epic["description"], epic["tickets"]) == ("Goal:\nGuests feel welcome.", [])


def test_an_epic_needs_a_name_nobody_uses_and_to_say_what_it_is_for(
    project: Project, site: Site
) -> None:
    project.tickets().close("Old manners")

    refused = [
        order(project, do="begin", name=name, spec=spec)
        for name, spec in (("Good manners", "x"), ("Old manners", "x"), (" ", "x"), ("New", " "))
    ]

    assert [status for status, _ in refused] == [400] * 4
    assert "already an epic 'Good manners'" in refused[0][1]["error"]
    assert "needs a name" in refused[2][1]["error"] and "what it is for" in refused[3][1]["error"]
    assert site("/api/epic/Good%20manners")["description"] == "Goal:\nGuests feel welcome."


def test_a_ticket_waits_as_a_proposal_until_it_is_accepted(project: Project, site: Site) -> None:
    said = add(project, "Greet")
    project.dk("run")
    before = site("/api/ticket/1")
    order(project, do="approve", ticket=1, tests=False)
    project.dk("run")

    assert said == (
        200,
        {"said": "#1 proposed; it waits for the user to accept it or turn it down"},
    )
    assert (before["kind"], before["epic"], before["spec"]) == (
        "proposed",
        "Good manners",
        "Greet.",
    )
    assert before["behaviour"] and "proposed by the user" in before["history"][0][1]
    assert project.merged("greeting.txt") == "hello\n"


def test_a_ticket_waits_for_all_those_it_is_said_to(project: Project, site: Site) -> None:
    for title, follows in (("Greet", ()), ("Wave", ()), ("Bow", (1, 2))):
        add(project, title, *follows)
        order(project, do="approve", ticket=len(waits(project)), tests=False)

    order(project, do="cancel", ticket=1)

    three = site("/api/ticket/3")
    assert (three["kind"], three["waits"]) == ("held", [2])
    assert [one["id"] for one in three["follows"]] == [1, 2]


@pytest.mark.parametrize(
    ("wrong", "why"),
    [
        ({"title": " "}, "a title and a description"),
        ({"spec": " "}, "a title and a description"),
        ({"epic": ""}, "say which epic"),
        ({"epic": "None"}, "there is no epic 'None'"),
        ({"epic": "Old manners"}, "closed"),
        ({"follows": [9]}, "no ticket #9"),
        ({"follows": ["1"]}, "by their numbers"),
        ({"follows": 1}, "by their numbers"),
    ],
)
def test_a_ticket_that_cannot_be_is_not_written(
    project: Project, site: Site, wrong: dict[str, Any], why: str
) -> None:
    project.tickets().describe("Old manners", "x")
    project.tickets().close("Old manners")

    status, answer = add(project, "Greet", **wrong)

    assert status == 400 and why in answer["error"]
    assert waits(project) == {}


def test_what_a_proposal_waits_for_is_changed(project: Project, site: Site) -> None:
    for title in ("Greet", "Wave", "Bow"):
        add(project, title)
    same = {"do": "edit", "title": "Bow", "spec": "Bow."}

    order(project, ticket=3, **same, follows=[2, 1, 2])
    after = waits(project)[3]
    order(project, ticket=3, **same)  # a page from before sends none
    kept = waits(project)[3]
    order(project, ticket=3, **same, follows=[])

    assert (after, kept, waits(project)[3]) == ([1, 2], [1, 2], [])
    told = [what for _, what in site("/api/ticket/3")["history"]]
    assert told[1:] == [
        "the user has it wait for #1, #2",
        "the user has it wait for nothing",
    ]


def test_tickets_do_not_wait_for_each_other(project: Project, site: Site) -> None:
    add(project, "Greet")
    add(project, "Wave", 1)
    add(project, "Bow", 2)
    about = {"do": "edit", "ticket": 1, "title": "Changed", "spec": "Changed."}

    round_about = order(project, **about, follows=[3])
    itself = order(project, **about, follows=[1])

    assert "#3 waits for #1 already" in round_about[1]["error"]
    assert "#1 cannot wait for itself" in itself[1]["error"]
    assert waits(project)[1] == [] and site("/api/ticket/1")["title"] == "Greet"


def test_an_accepted_ticket_waits_for_what_it_did(project: Project, site: Site) -> None:
    project.configure(coder=HELLO, tester="print('RESULT: blocked: no')")
    add(project, "Greet")
    add(project, "Wave")
    order(project, do="approve", ticket=2)
    tickets = project.tickets()
    tickets.move(2, "approve", 0, "", True)  # its text can still change, not when it starts

    status, answer = order(project, do="edit", ticket=2, title="Wave", spec="Wave.", follows=[1])

    assert status == 400 and "#2 was accepted" in answer["error"]
    assert waits(project)[2] == []


def test_a_proposal_is_deleted_with_all_that_was_kept_of_it(project: Project, site: Site) -> None:
    add(project, "Greet")
    add(project, "Wave")
    project.tickets().protect(2, {"a.feature": "f"}, {"a.feature": "x"})

    said = deleted(project, 2)
    add(project, "Bow")

    assert said == (200, "#2 deleted")
    assert waits(project) == {1: [], 3: []}, "its number is not given again"
    tickets = project.tickets()
    assert tickets.tested(2) == ({}, {}) and 2 not in tickets.reached()
    assert "no ticket #2" in deleted(project, 2)[1]


def test_only_a_proposal_that_no_ticket_waits_for_is_deleted(project: Project, site: Site) -> None:
    add(project, "Greet")
    add(project, "Wave", 1)

    waited = deleted(project, 1)
    order(project, do="approve", ticket=2)
    accepted = deleted(project, 2)
    order(project, do="cancel", ticket=2)
    free = deleted(project, 1)

    assert waited[0] == 400 and "#2 waits for #1" in waited[1]
    assert accepted[0] == 400 and "#2 was accepted" in accepted[1]
    assert free == (200, "#1 deleted")


def test_a_ticket_that_is_accepted_or_waited_for_meanwhile_is_not_deleted(
    project: Project, site: Site
) -> None:
    """What was looked at before may no longer be so when it is deleted: another computer
    works the list at the same time."""
    add(project, "Greet")
    add(project, "Wave", 1)
    tickets = project.tickets()

    waited = tickets.delete(1)
    tickets.move(2, "specify", 0, "", False)

    assert (waited, tickets.delete(2)) == (False, False)
    assert waits(project) == {1: [], 2: [1]}


def test_an_epic_with_no_ticket_is_deleted(project: Project, site: Site) -> None:
    order(project, do="trust", epic="Good manners", given=True)

    status, answer = order(project, do="forget", epic="Good manners")

    assert (status, answer) == (200, {"said": "Good manners deleted"})
    tickets = project.tickets()
    assert (tickets.described(), tickets.trusted()) == ({}, set())
    assert order(project, do="forget", epic="Good manners")[0] == 400


def test_an_epic_with_tickets_is_not_deleted_even_when_they_are_over(
    project: Project, site: Site
) -> None:
    add(project, "Greet")
    order(project, do="reject", ticket=1, note="no")

    status, answer = order(project, do="forget", epic="Good manners")

    assert status == 400 and "has tickets" in answer["error"]
    assert "Good manners" in project.tickets().described()


def test_new_words_alone_say_nothing_of_what_a_proposal_waits_for(
    project: Project, site: Site
) -> None:
    for title in ("Greet", "Wave", "Bow"):
        add(project, title)
    project.tickets().wait(3, [2, 1])  # in the order the command was given them

    order(project, do="edit", ticket=3, title="Bow", spec="Bow low.", follows=[1, 2])

    (_, *told) = [what for _, what in site("/api/ticket/3")["history"]]
    assert told == ["edited by the user; it said: Bow: Bow."]
