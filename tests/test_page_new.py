"""On the page the user begins an epic and writes tickets in it that wait for others, and
deletes a proposal or an epic with no ticket."""

from __future__ import annotations

import pytest
from browser import Site, Tab
from invented import (
    BOOKING,
    HARBOR,
    LEAVING,
    NOTES,
    PRICING,
    SEARCH,
    SIGNS,
    answers,
    epic,
    paper,
    project,
    whole,
)

from dk import forms

WINTER = "#/p/1/epic/Winter"


@pytest.fixture
def page(tab: Tab, site_of: Site) -> Tab:
    site_of.data = answers()
    site_of.data["p/1/epic/Booking"] = paper(BOOKING)
    site_of.data["p/1/epic/Winter"] = paper(epic("Winter"))
    site_of.data["p/1/ticket/255"] = whole(SIGNS, "Prices", follows=[SEARCH, LEAVING])
    return tab


def with_winter(site: Site) -> None:
    here = project("1", "harbor-bookings", BOOKING, PRICING, epic("Winter"))
    site.data["projects"] = {"projects": [here, NOTES]}


def ticks(page: Tab) -> list[str]:
    """The tickets that are chosen to wait for."""
    found = (
        "[...document.querySelectorAll('.many :checked')].map((one) => one.parentNode.innerText)"
    )
    return list(page.eval(found))


def test_a_ticket_on_the_board_begins_with_its_number(page: Tab) -> None:
    page.go().see("#251 Second boat on one booking", "#255 Signs on the pier")

    page.click("1 done")
    page.see("#248 Search by length")
    page.see("Code #252 Leaving before the last night")  # who works now says it too


def test_an_epic_is_begun_from_the_board(page: Tab, site_of: Site) -> None:
    site_of.does = lambda order: with_winter(site_of)
    page.go("#/").see("Booking")

    page.click("New epic in harbor-bookings")
    page.see("New epic")
    page.wait(f"document.activeElement === {page.box('Name')}", "the name to write")
    page.type("Winter")
    said = page.value("Description")
    page.write("Description", said.replace("Goal:\n", "Goal:\nBoats sleep ashore."))
    page.click("Begin the epic")

    assert tuple(line for line in said.split("\n") if line) == forms.EPIC
    assert site_of.asked() == [
        {
            **{"project": "1", "do": "begin", "name": "Winter"},
            "spec": "Goal:\nBoats sleep ashore.",
        }
    ]
    page.see("It has no tickets yet.")
    assert page.hash == WINTER
    page.press("Escape")
    page.shut()
    page.see("Winter no tickets")
    assert page.hash == "#/"


def test_an_epic_that_is_refused_loses_no_word(page: Tab, site_of: Site) -> None:
    site_of.refuses = "there is already an epic 'Booking'"
    page.go("#/p/1").click("New epic")
    page.write("Name", "Booking")
    page.click("Begin the epic")
    page.see("There is already an epic")

    page.press("Escape")
    page.shut()
    page.click("New epic")

    assert page.value("Name") == "Booking"


def test_a_ticket_is_written_in_its_epic(page: Tab, site_of: Site) -> None:
    page.go("#/p/1/epic/Booking").see("Second boat")

    page.click("New ticket")
    said = page.value("Description")
    page.write("Title", "Pay in cash")
    page.write("Description", "Wanted:\nCoins.\n\nAcceptance criteria:\n\nOut of scope:\nCards.")
    page.click("#252 Leaving before the last night")
    page.click("#260 Audit: security")
    page.click("#255 Signs on the pier")
    page.click("#255 Signs on the pier")
    page.click("Propose the ticket")

    assert tuple(line for line in said.split("\n") if line) == forms.TICKET
    assert site_of.asked() == [
        {
            **{"project": "1", "do": "add", "title": "Pay in cash", "epic": "Booking"},
            **{"spec": "Wanted:\nCoins.\n\nOut of scope:\nCards.", "follows": [252, 260]},
        }
    ]
    page.gone("Propose the ticket")
    page.wait("document.activeElement.innerText === 'New ticket'", "the way to write one more")


def test_only_tickets_that_are_not_over_can_be_waited_for(page: Tab) -> None:
    page.go("#/p/1/epic/Winter").click("New ticket")

    page.see("Waits for", "Booking #251 Second boat on one booking #252", "Prices #254")
    listed = page.eval("document.querySelector('.many').innerText")
    assert "#248" not in listed and "#31" not in listed, "it is over, or of another project"


def test_a_choice_alone_is_not_lost_when_the_paper_is_left(page: Tab, site_of: Site) -> None:
    with_winter(site_of)
    page.go("#/p/1").click("Winter")
    page.click("New ticket")
    page.click("#252 Leaving before the last night")

    page.press("Escape")
    page.shut()
    page.click("Winter")
    page.see("Propose the ticket")
    assert ticks(page) == ["#252 Leaving before the last night"]


def test_enter_on_a_choice_does_not_send_the_ticket(page: Tab, site_of: Site) -> None:
    page.go("#/p/1/epic/Winter").click("New ticket")
    page.write("Title", "Haul out")
    page.click("#252 Leaving before the last night")

    page.press("Enter")
    page.press("Enter")

    assert ticks(page) == ["#252 Leaving before the last night"] and site_of.orders == []


def test_what_a_proposal_waits_for_is_changed(page: Tab, site_of: Site) -> None:
    page.go("#/p/1/ticket/255").click("Edit")
    page.see("Finished #248 Search by length")
    before = ticks(page)

    page.click("#252 Leaving before the last night", 1)  # the first is the way to its paper
    page.click("#254 Which day do prices change")
    page.click("Save")

    assert before == ["#252 Leaving before the last night", "#248 Search by length"]
    assert site_of.asked()[0]["follows"] == [254, 248]
    assert not page.eval("document.querySelector('.many')?.innerText.includes('#255') || false")


def test_a_closed_epic_takes_no_new_ticket(page: Tab, site_of: Site) -> None:
    site_of.data["p/1/epic/Winter"] = paper(epic("Winter", SEARCH, closed=True))

    page.go(WINTER).see("Complete.")

    assert not page.has("New ticket") and not page.has("Delete the epic")


def test_a_proposal_is_deleted_after_a_yes(page: Tab, site_of: Site) -> None:
    def gone(order: dict[str, object]) -> None:
        del site_of.data["p/1/ticket/255"]
        site_of.data["projects"] = {"projects": [HARBOR | {"epics": [BOOKING]}, NOTES]}

    site_of.does = gone
    page.go("#/p/1").click("#255 Signs on the pier")
    page.click("Delete")
    page.see("nothing brings it back")
    page.click("Cancel")
    assert site_of.orders == []

    page.click("Delete")
    page.wait(f"{page.pressable('Delete')}?.classList.contains('button')", "the yes")
    page.click("Delete")

    page.shut()
    assert site_of.asked() == [{"project": "1", "do": "delete", "ticket": 255, "note": ""}]
    assert page.hash == "#/p/1"
    page.gone("Signs on the pier")


def test_why_a_proposal_is_not_deleted_is_said(page: Tab, site_of: Site) -> None:
    site_of.refuses = "#251 waits for #255"
    page.go("#/p/1/ticket/255").click("Delete")
    page.wait(f"{page.pressable('Delete')}?.classList.contains('button')", "the yes")
    page.click("Delete")

    page.see("#251 waits for #255")
    assert page.hash == "#/p/1/ticket/255"


def test_an_epic_with_no_ticket_is_deleted_after_a_yes(page: Tab, site_of: Site) -> None:
    def gone(order: dict[str, object]) -> None:
        del site_of.data["p/1/epic/Winter"]
        site_of.data["projects"] = answers()["projects"]

    with_winter(site_of)
    site_of.does = gone
    page.go("#/p/1").click("Winter")
    page.click("Delete the epic")
    page.see("nothing brings them back")
    page.click("Cancel")
    page.click("Delete the epic")
    page.click("Delete it")

    page.shut()
    assert site_of.asked() == [{"project": "1", "do": "forget", "epic": "Winter"}]
    assert page.hash == "#/p/1"


def test_an_epic_with_tickets_cannot_be_deleted(page: Tab) -> None:
    page.go("#/p/1/epic/Booking").see("Trust this epic")

    assert not page.has("Delete the epic")
