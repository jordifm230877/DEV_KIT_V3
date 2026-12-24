"""What is written on the page, wherever it is: no word of it is lost until it is saved, and a
decision that needs words is not sent without them."""

from __future__ import annotations

import pytest
from browser import Site, Tab
from invented import (
    BOATS,
    BOOKING,
    HARBOR,
    NOTES,
    PRICES,
    SECOND,
    SIGNS,
    answers,
    feature,
    lesson,
    paper,
    whole,
)

# Where it is written, what opens the form, its box and what saves it
LESSON = ("#/p/1/lessons", "Write a lesson", "What to do, or not to do", "Add the lesson")
TICKET = ("#/p/1/ticket/255", "Edit", "Title", "Save")
EPIC = ("#/p/1/epic/Booking", "Edit", "Name", "Save")
FORMS = pytest.mark.parametrize("form", [LESSON, TICKET, EPIC], ids=["lesson", "ticket", "epic"])
Form = tuple[str, str, str, str]


@pytest.fixture
def page(tab: Tab, site_of: Site) -> Tab:
    site_of.data = answers()
    site_of.data["lessons"] = {"projects": {"1": [lesson("Sort the berths.")]}}
    site_of.data["p/1/epic/Booking"] = paper(BOOKING)
    site_of.data["p/1/ticket/251"] = whole(SECOND, "Booking", tests=[feature(BOATS)])
    site_of.data["p/1/ticket/254"] = whole(PRICES, "Prices", note="question: On Monday?")
    site_of.data["p/1/ticket/255"] = whole(SIGNS, "Prices")
    return tab


@FORMS
def test_what_is_refused_says_why_and_loses_no_word(page: Tab, site_of: Site, form: Form) -> None:
    site_of.refuses = "somebody was faster"
    where, opens, box, saves = form
    page.go(where).click(opens)
    page.write(box, "Some words")

    page.click(saves)

    page.see("Somebody was faster")
    assert (page.value(box), page.hash) == ("Some words", where)


@FORMS
@pytest.mark.parametrize("words", ["", "Some words"])
def test_a_form_stays_while_the_page_is_drawn_again(
    page: Tab, site_of: Site, form: Form, words: str
) -> None:
    where, opens, box, _ = form
    page.go(where).click(opens)
    page.write(box, words)

    site_of.data["projects"] = {"projects": [HARBOR | {"name": "harbor-berths"}, NOTES]}
    page.look()
    page.see("harbor-berths")

    assert page.value(box) == words
    assert page.eval(f"document.activeElement === {page.box(box)}")


def test_a_draft_is_there_when_its_ticket_is_opened_again(page: Tab) -> None:
    page.go().click("Signs on the pier")
    page.click("Edit")
    page.write("Title", "Signs in two languages")
    page.click("Close")
    page.shut()

    page.click("Signs on the pier")

    page.see("What was asked")
    assert page.value("Title") == "Signs in two languages"


@pytest.mark.parametrize(
    ("number", "opens", "asks", "sends", "does"),
    [
        (251, "Send them back", "What must the tester change?", "Send them back", "reject"),
        (254, "", "Your answer", "Send it on with this answer", "retry"),
        (255, "Turn down", "Why not?", "Turn down", "reject"),
    ],
)
def test_a_decision_that_needs_words_is_sent_with_them(
    page: Tab, site_of: Site, number: int, opens: str, asks: str, sends: str, does: str
) -> None:
    page.go(f"#/p/1/ticket/{number}")
    if opens:
        page.click(opens)

    page.click(sends)
    page.see("Write a few words first.")
    page.write(asks, "On Sunday night.")
    page.click(sends)
    page.see("as you say")

    assert site_of.orders == [
        {"project": "1", "do": does, "ticket": number, "note": "On Sunday night."}
    ]
