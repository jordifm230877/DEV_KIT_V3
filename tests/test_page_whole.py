"""The page in a real browser with the real server behind it: what the user does there is done.
The other tests of the page invent what the server answers; here that is held to the truth."""

from __future__ import annotations

import json
from collections.abc import Iterator
from typing import Any

import pytest
from browser import Chromium, Tab
from conftest import Project, Site, on_a_server
from invented import BOATS, BOOKING, HARBOR, SECOND, feature, lesson, paper, whole
from test_behaviour_tests import APPROVED_TEXT, HELLO, TESTER
from test_page import LOOKS

pytestmark = on_a_server
FILE = "features/greet.feature"


@pytest.fixture
def page(
    chromium: Chromium, served: tuple[str, str, str], project: Project, code: str
) -> Iterator[Tab]:
    """The page as somebody opens it who typed their code there before."""
    tab = Tab(chromium, served[0])
    tab.code = code
    yield tab
    tab.close()
    assert not tab.errors


def test_a_proposal_is_written_anew_and_accepted_in_a_new_epic(project: Project, page: Tab) -> None:
    project.configure(coder=HELLO, tester=TESTER)
    project.dk("propose", "Greet", "--spec", "Say hello.")
    page.go(f"#/p/{project.number}").see("Greet")

    page.click("#1 Greet")
    page.click("Edit")
    page.write("Title", "Greet the guest")
    page.click("Save")
    page.see("Edited by the user")
    page.choose("Epic", "A new epic")
    page.write("Its name", "Manners")
    page.click("Accept")
    page.see("In the queue")
    page.write("Add a note", "Smile.")
    page.click("Add the note")
    page.see("You, ", "Smile.")
    page.press("Escape")
    page.shut()

    page.see("Manners 0 of 1")
    assert "Greet the guest" in project.dk("status")
    assert "Smile." in project.dk("show", "1")


def test_an_epic_is_begun_filled_and_emptied(project: Project, page: Tab) -> None:
    project.configure(coder=HELLO)
    page.go(f"#/p/{project.number}").click("New epic")
    page.write("Name", "Manners")
    page.write("Description", "Goal:\nGuests feel welcome.")
    page.click("Begin the epic")
    page.see("It has no tickets yet.", "Guests feel welcome.")
    for title in ("Greet", "Wave"):
        page.click("New ticket")
        page.write("Title", title)
        page.write("Description", f"{title}.")
        if title == "Wave":
            page.click("#1 Greet")
        page.click("Propose the ticket")
        page.see(title)
        page.gone("Propose the ticket")
    assert [one.follows for one in project.tickets().all()] == [[], [1]]

    for title in ("#2 Wave", "#1 Greet"):
        page.click(title)
        page.click("Delete")
        page.see("nothing brings it back")
        page.click("Delete")
        page.shut()
        page.click("Manners")
    page.click("Delete the epic")
    page.click("Delete it")
    page.shut()

    page.gone("Manners")
    assert (project.tickets().all(), project.tickets().described()) == ([], {})


def test_what_the_user_writes_in_the_behaviour_tests_is_built(project: Project, page: Tab) -> None:
    project.configure(coder=HELLO, tester=TESTER)
    project.dk("add", "Greet", "--spec", "Say hello.", "--epic", "Manners")
    project.dk("run")
    page.go(f"#/p/{project.number}/ticket/1").see("1 scenario")

    page.click("Write a scenario")
    page.write("Your scenario, in Gherkin", "Scenario: Rude\n  Then it says nothing")
    page.click("Add the scenario")
    page.see("2 scenarios", "Written by you")
    page.click("Change “Polite”")
    words = page.value("The scenario, in Gherkin")
    page.write("The scenario, in Gherkin", words.replace("Polite", "Kind"))
    page.click("Save the scenario")
    page.see("Kind", "Changed by you")
    page.click("Remove “Kind”")
    page.write("Why do you remove it?", "Nobody greets so.")
    page.click("Remove the scenario")
    page.see("1 scenario", "Removed by you: Nobody greets so.")
    page.click("Put back “Polite”")
    page.see("2 scenarios")
    page.click("Approve the behaviour tests")
    page.see("Approved with your own changes")
    project.dk("run")

    rude = "  Scenario: Rude\n    Then it says nothing\n"
    assert project.merged(FILE) == APPROVED_TEXT + rude
    page.look()
    page.see("Finished: nothing in it changes any more.")


def test_an_epic_is_renamed_and_trusted(project: Project, page: Tab) -> None:
    project.configure(coder=HELLO, tester=TESTER, verifier="print('RESULT: approved')")
    project.dk("add", "Greet", "--spec", "Say hello.", "--epic", "Manners")
    project.dk("run")
    page.go(f"#/p/{project.number}/epic/Manners").see("Nobody has said what it is for.")

    page.click("Edit")
    page.write("Name", "Good manners")
    page.write("Description", "Goal:\nGuests feel welcome.")
    page.click("Save")
    page.see("Good manners", "Guests feel welcome.")
    page.click("Trust this epic")
    page.click("Trust it")
    page.wait(f"{page.box('Trust this epic')}.checked", "the epic trusted")
    project.dk("run")

    assert "Good manners" in project.dk("status")
    assert project.merged("greeting.txt") == "hello\n", "nobody had to approve it"


def test_a_lesson_is_written_changed_and_taken_out(project: Project, page: Tab) -> None:
    project.configure(coder=HELLO)
    page.go(f"#/p/{project.number}/lessons").see("This project keeps no lesson yet.")

    page.click("Write a lesson")
    page.write("What to do, or not to do", "Bow low")
    page.click("Add the lesson")
    page.see("1 lesson", "Bow low", "Written by hand")
    page.see("Lessons 1 Documentation")
    page.click("Change “Bow low.”")
    page.write("The kind of mistake it prevents", "a cold welcome")
    page.click("Save the lesson")
    page.see("Prevents: a cold welcome")
    assert [text for text, *_ in project.tickets().lessons()] == [
        "- [coder] Bow low. Prevents: a cold welcome."
    ]

    page.click("Remove “Bow low.”")
    page.click("Remove the lesson")
    page.see("This project keeps no lesson yet.")


def unlike(real: Any, made: Any, where: str = "") -> list[str]:
    """Where an invented answer is not made as a real one: the parts of each thing, and the
    kind of each value. A list that is empty in one of the two says nothing of what it holds."""
    if type(real) is not type(made):
        return [f"{where}: {real!r} is no {made!r}"]
    if isinstance(real, dict) and (missing := real.keys() ^ made.keys()):
        return [f"{where}: {missing}"]
    pairs = (
        real
        if isinstance(real, dict)
        else range(min(len(real), len(made), 1) if isinstance(real, list) else 0)
    )
    return [said for one in pairs for said in unlike(real[one], made[one], f"{where}/{one}")]


def test_the_invented_answers_are_made_as_the_real_ones(project: Project, site: Site) -> None:
    project.configure(coder=LOOKS, tester=TESTER)
    project.dk("add", "Greet", "--spec", "Say hello.", "--epic", "Manners")
    project.dk("run")
    project.dk("approve", "1")
    project.dk("run")
    project.tickets().learn("- [coder] Bow low.")

    # As it was while its agent was at work, which is when a line of the team is whole
    seen = project.root.parent / "tools"
    every = json.loads((seen / "home.json").read_text())["projects"]
    (mine,) = [one for one in every if one["id"] == project.number]
    assert not unlike(mine, HARBOR)
    job = {"id": 7, "step": "code", "attempt": 0, "agent": "coder-1", "computer": "juniper"}
    job |= {
        "ended": "2026-12-24 09:10:00",
        "took": 60,
        "answer": "done",
        "said": "",
        "spent": [1, 2],
    }
    invented = whole(SECOND, "Booking", tests=[feature(BOATS)], history=[["", ""]], jobs=[job])
    for ticket in (json.loads((seen / "ticket.json").read_text()), site("/api/ticket/1")):
        assert not unlike(ticket, invented | {"project": ""})
    assert not unlike(site("/api/epic/Manners"), paper(BOOKING) | {"project": ""})
    kept = site("/api/lessons")["projects"][project.number]
    assert not unlike(kept, [lesson("", tickets=[1])])
