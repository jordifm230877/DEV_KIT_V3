"""An epic on the page: what it is for, which the user may write anew while it is open, its
tickets by their state, and whether the user trusts it."""

from __future__ import annotations

import pytest
from browser import Site, Tab
from invented import (
    AUDIT,
    BOOKING,
    GOAL,
    HARBOR,
    NOTES,
    PAPERS,
    PRICING,
    answers,
    epic,
    paper,
    ticket,
)


@pytest.fixture
def page(tab: Tab, site_of: Site) -> Tab:
    site_of.data = answers()
    site_of.data["p/1/epic/Booking"] = paper(BOOKING, leads=["Prices"])
    site_of.data["p/1/epic/Prices"] = paper(PRICING)
    site_of.data["p/2/epic/Notes on paper"] = paper(PAPERS)
    past = [ticket(9, "Audit: tests", "done"), ticket(11, "Audit: code", "done")]
    site_of.data["p/1/epic/"] = paper(epic("", *past, AUDIT, ticket(8, "Old idea", "cancelled")))
    return tab


def test_an_epic_opens_over_the_board_and_says_all_of_itself(page: Tab) -> None:
    page.go().see("Booking")

    page.click("Booking")

    page.see("Closed Its tickets are being built. Description Tickets 4 Followed by Prices")
    page.see("Skippers book without calling.", "1 of 4 done")
    assert page.hash == "#/p/1/epic/Booking"
    here = "document.querySelector('.route [aria-current=step]').innerText"
    assert page.eval(here) == "Building"
    page.see("Approve #251 Second boat on one booking")
    states = "[...document.querySelectorAll('.states dt')].map((one) => one.innerText)"
    assert page.eval(states) == ["Approve", "Code", "Done"]


def test_its_tickets_lead_to_their_papers_and_back(page: Tab, site_of: Site) -> None:
    from invented import SEARCH, whole

    site_of.data["p/1/ticket/248"] = whole(SEARCH, "Booking")
    page.go("#/p/1/epic/Booking").see("1 of 4 done")

    page.click("Search by length")
    page.see("Finished: nothing in it changes any more.")
    page.click("Booking")
    page.see("1 of 4 done")


@pytest.mark.parametrize("words", ["Goal: to book", ""])
def test_an_epic_is_described_anew(page: Tab, site_of: Site, words: str) -> None:
    page.go("#/p/1/epic/Booking").see("Skippers book")

    page.click("Edit")
    assert (page.value("Name"), page.value("Description")) == ("Booking", GOAL)
    page.write("Description", words)
    page.click("Save")

    assert site_of.asked() == [
        {
            **{"project": "1", "do": "describe", "epic": "Booking", "name": "Booking"},
            "spec": words,
        }
    ]
    page.gone("Save")
    assert page.hash == "#/p/1/epic/Booking"


def test_an_epic_with_another_name_is_found_under_it(page: Tab, site_of: Site) -> None:
    def renamed(order: dict[str, object]) -> None:
        del site_of.data["p/1/epic/Booking"]
        site_of.data["p/1/epic/Berths & boats"] = paper(BOOKING | {"name": "Berths & boats"})

    site_of.does = renamed
    page.go("#/p/1").see("Booking")
    page.click("Booking")
    page.click("Edit")
    page.write("Name", "  Berths  &  boats ")
    page.press("Enter")

    page.see("Berths & boats", "Its tickets are being built.")
    page.gone("Save")
    assert page.hash == "#/p/1/epic/Berths%20%26%20boats"
    page.press("Escape")
    page.shut()
    assert page.hash == "#/p/1"


def test_who_left_an_epic_while_it_was_being_saved_is_not_taken_back(
    page: Tab, site_of: Site
) -> None:
    def saved(order: dict[str, object]) -> None:
        site_of.data["projects"] = {"projects": [HARBOR | {"name": "harbor-berths"}, NOTES]}

    goes_on, site_of.does = site_of.hold(), saved
    page.go("#/p/1").click("Booking")
    page.click("Edit")
    page.write("Description", "Goal: to book")
    page.click("Save")
    site_of.asked()

    page.press("Escape")
    page.shut()
    goes_on.set()

    page.see("harbor-berths")
    assert page.hash == "#/p/1"


def test_an_epic_with_no_ticket_leaves_with_its_description(page: Tab, site_of: Site) -> None:
    def gone(order: dict[str, object]) -> None:
        del site_of.data["p/1/epic/Winter"]

    site_of.does = gone
    site_of.data["p/1/epic/Winter"] = paper(epic("Winter"))
    page.go("#/p/1/epic/Winter").see("It has no tickets yet.")

    page.click("Edit")
    page.see("Left empty, the epic goes")
    page.write("Description", "")
    page.click("Save")
    page.shut()

    assert page.hash == "#/p/1"


def test_trusting_an_epic_is_asked_first(page: Tab, site_of: Site) -> None:
    page.go("#/p/1/epic/Booking").see("Trust this epic")

    page.click("Trust this epic")
    page.see("From now on a verifier alone approves them, also those that wait for you now.")
    page.click("Cancel")
    page.gone("a verifier alone")
    assert site_of.orders == []
    assert page.eval("document.querySelector('dialog [type=checkbox]').checked") is False

    page.click("Trust this epic")
    page.click("Trust it")
    assert site_of.asked() == [{"project": "1", "do": "trust", "epic": "Booking", "given": True}]


def test_trust_is_withdrawn_at_once(page: Tab, site_of: Site) -> None:
    page.go("#/p/1/epic/Prices").see("Trust this epic")
    assert page.eval("document.querySelector('dialog [type=checkbox]').checked") is True

    page.click("Trust this epic")

    assert site_of.asked() == [{"project": "1", "do": "trust", "epic": "Prices", "given": False}]


def test_a_closed_epic_is_only_read_and_says_what_is_still_written(page: Tab) -> None:
    page.go("#/p/2/epic/Notes on paper".replace(" ", "%20"))

    page.see("Complete. It takes no more tickets. Lessons being drawn on heron.")
    page.see("Closed: nothing in it changes any more.", "Being written #40")
    assert not page.has("Edit") and not page.has("Trust this epic")


def test_the_tickets_in_no_epic_are_listed_together(page: Tab) -> None:
    page.go("#/p/1").see("In no epic")

    page.click("7 done in no epic")

    page.see("In no epic", "Open 1 Ended 3", "Code #260 Audit: security")
    page.see("Done #11 Audit: code #9 Audit: tests", "Given up #8 Old idea")  # the last ones first
    assert page.hash == "#/p/1/epic/" and not page.has("Edit")


def test_an_epic_there_is_not_says_so(page: Tab) -> None:
    page.go("#/p/1/epic/None").see("There is no p/1/epic/None.")
