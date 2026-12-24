"""The page in a real browser with the real server behind it: what the user does there is done.
The other tests of the page invent what the server answers; here that is held to the truth."""

from __future__ import annotations

import json
from collections.abc import Iterator

import pytest
from browser import Chromium, Tab
from conftest import Project, Site, on_a_server
from invented import BOOKING, HARBOR, SECOND, feature, lesson, paper, whole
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

    page.click("Greet")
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
    page.gone("Trust it")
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


def test_the_invented_answers_are_made_as_the_real_ones(project: Project, site: Site) -> None:
    project.configure(coder=LOOKS, tester=TESTER)
    project.dk("add", "Greet", "--spec", "Say hello.", "--epic", "Manners")
    project.dk("run")
    project.dk("approve", "1")
    project.dk("run")
    project.tickets().learn("- [coder] Bow low.")

    # As it was while its agent was at work, which is when a line of the team is whole
    every = json.loads((project.root.parent / "tools" / "home.json").read_text())["projects"]
    (mine,) = [one for one in every if one["id"] == project.number]
    assert mine.keys() == HARBOR.keys()
    assert mine["agents"][0].keys() == HARBOR["agents"][0].keys()
    assert mine["epics"][0].keys() == BOOKING.keys()
    assert mine["epics"][0]["tickets"][0].keys() == SECOND.keys()
    ticket = site("/api/ticket/1")
    assert ticket.keys() - {"project"} == whole(SECOND).keys()
    assert ticket["tests"][0].keys() == feature("").keys()
    assert site("/api/epic/Manners").keys() - {"project"} == paper(BOOKING).keys()
    assert site("/api/lessons")["projects"][project.number][0].keys() == lesson("").keys()
