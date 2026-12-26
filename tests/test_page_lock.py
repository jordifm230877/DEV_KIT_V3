"""The page shows nothing and does nothing without the code of somebody the server knows."""

from __future__ import annotations

import pytest
from browser import Site, Tab
from invented import LEAVING, answers, whole

KEPT = "localStorage.getItem('code')"


@pytest.fixture
def page(tab: Tab, site_of: Site) -> Tab:
    site_of.data = answers()
    return tab


def test_without_a_code_the_page_is_locked_and_says_how_to_get_one(page: Tab) -> None:
    page.code = ""
    page.go()

    page.see("This page is locked", "python -m dkserver code NAME")
    assert "harbor-bookings" not in page.text


def test_the_page_is_not_opened_with_nothing(page: Tab) -> None:
    page.code = ""
    page.go().see("This page is locked")
    assert "That code is not known" not in page.text

    page.click("Open the page")

    page.see("That code is not known")


def test_the_code_the_reader_types_opens_the_page_and_is_kept(page: Tab) -> None:
    page.code = ""
    page.go("#/p/1")

    page.write("Your code", "  the-code ")
    page.press("Enter")

    page.see("Second boat on one booking")
    assert page.eval(KEPT) == "the-code"


def test_the_key_that_typed_the_code_held_too_long_does_not_lock_the_page(page: Tab) -> None:
    page.code = ""
    page.go()
    page.write("Your code", "the-code")
    page.press("Enter")
    page.see("Second boat on one booking")

    page.press("Enter")

    assert page.eval(KEPT) == "the-code"


# The last one cannot even be sent: the page said that the server was not answering, for good.
@pytest.mark.parametrize("typed", ["another", "l’altre codi"])
def test_a_code_the_server_does_not_know_is_said_and_forgotten(page: Tab, typed: str) -> None:
    page.code = typed
    page.go().see("That code is not known")
    assert page.eval(KEPT) is None

    page.write("Your code", typed)
    page.click("Open the page")
    page.empty("Your code")
    page.write("Your code", "the-code")
    page.click("Open the page")

    page.see("Second boat on one booking")


def test_locking_the_page_forgets_the_code_and_what_was_shown(page: Tab) -> None:
    page.go().see("Second boat on one booking")

    page.click("Lock")

    page.see("This page is locked")
    assert "Second boat" not in page.text and page.eval(KEPT) is None
    assert page.title == "DevKit" and "not known" not in page.text


def test_locking_the_page_forgets_what_was_being_written(page: Tab, site_of: Site) -> None:
    site_of.data["p/1/ticket/252"] = whole(LEAVING, "Booking")
    page.go("#/p/1/ticket/252").write("Add a note", "Between us.")
    page.click("Close")
    page.shut()

    page.click("Lock")
    page.write("Your code", "the-code")
    page.press("Enter")
    page.click("#252 Leaving before the last night")

    assert page.value("Add a note") == ""


def test_an_order_with_a_code_taken_back_meanwhile_locks_the_page(page: Tab, site_of: Site) -> None:
    site_of.data["p/1/ticket/252"] = whole(LEAVING, "Booking")
    page.go("#/p/1/ticket/252").write("Add a note", "Between us.")

    site_of.knows = False
    page.click("Add the note")

    page.see("This page is locked", "That code is not known.")
    assert site_of.orders == []


def test_locking_one_tab_locks_the_others(page: Tab) -> None:
    page.go().see("Second boat on one booking")

    # As the browser does in every other tab of the page
    page.eval("""localStorage.removeItem('code');
      dispatchEvent(new StorageEvent('storage', { key: 'code', newValue: null })) && undefined""")
    page.see("This page is locked")
    page.eval("""localStorage.setItem('code', 'the-code');
      dispatchEvent(new StorageEvent('storage', { key: 'code', newValue: 'the-code' }))""")

    page.see("Second boat on one booking")


def test_a_browser_that_keeps_nothing_holds_the_code_while_the_page_is_open(page: Tab) -> None:
    refuses = "Object.defineProperty(window, 'localStorage', { get() { throw new Error('no'); } })"
    page.first(refuses)
    page.code = ""
    page.go().see("This page is locked")

    page.write("Your code", "the-code")
    page.press("Enter")

    page.see("Second boat on one booking")
    page.click("Dark")
    assert page.eval("document.documentElement.dataset.theme") == "dark"
