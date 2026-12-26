"""What is written on the page, wherever it is: no word of it is lost until it is saved, and a
decision that needs words is not sent without them."""

from __future__ import annotations

from typing import Any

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


def test_who_writes_in_a_form_goes_on_when_it_moves(page: Tab, site_of: Site) -> None:
    page.go("#/p/1/lessons").click("Change “Sort the berths.”")
    page.write("What to do, or not to do", "Sort the berths by")

    newer = [lesson("Bow low."), lesson("Sort the berths.")]
    site_of.data["lessons"] = {"projects": {"1": newer}}  # the newest goes first
    page.look()
    page.see("Bow low.")
    page.type(" name")

    assert page.value("What to do, or not to do") == "Sort the berths by name"


@pytest.mark.parametrize(
    ("form", "what", "anew", "seen"),
    [
        (TICKET, "p/1/ticket/255", {"spec": "Anew.", "follows": [SECOND]}, "Follows #251"),
        (EPIC, "p/1/epic/Booking", {"description": "Anew.", "leads": ["Tides"]}, "Tides"),
    ],
    ids=["ticket", "epic"],
)
def test_what_somebody_wrote_since_a_form_was_opened_is_not_written_over(
    page: Tab, site_of: Site, form: Form, what: str, anew: dict[str, Any], seen: str
) -> None:
    """An agent wrote a proposal anew while its title was being changed: saved, the title took
    the old description along."""
    where, opens, box, saves = form
    page.go(where).click(opens)
    page.write(box, "Some words")

    site_of.data[what] |= anew
    page.look()
    page.see(seen)
    page.click(saves)

    page.see("Somebody changed it since you began. Cancel to see what it says now.")
    assert page.eval(f"document.activeElement === {page.box(box)}"), "to go on from there"
    assert (site_of.orders, page.value(box)) == ([], "Some words")
    page.click("Cancel")
    page.see("Anew.")


def test_what_has_no_action_any_more_does_nothing_when_it_is_pressed(page: Tab) -> None:
    """The page is drawn again under the reader's hand: what a button did goes with it."""
    page.go().see("Booking")

    said = page.eval(
        """import('./draw.js').then(({ h, settle }) => {
          let pressed = 0;
          const old = h('button', { onclick: () => { pressed += 1; } }, 'Go on');
          document.body.append(old);
          old.click();
          settle(old, h('button', null, 'Gone'));
          old.click();
          return [pressed, old.innerText];
        })"""
    )

    assert said == [1, "Gone"]


def test_what_is_being_sent_takes_no_more_words(page: Tab, site_of: Site) -> None:
    """They were thrown away with the form when the answer came."""
    goes_on = site_of.hold()
    page.go("#/p/1/ticket/255").write("Add a note", "Remember the tax.")
    page.click("Add the note")
    site_of.asked()

    page.write("Add a note", "And the tips.")

    assert page.value("Add a note") == "Remember the tax."
    goes_on.set()
    page.empty("Add a note")
    page.write("Add a note", "And the tips.")
    assert page.value("Add a note") == "And the tips."


@pytest.mark.parametrize("refused", ["", "somebody was faster"])
@pytest.mark.parametrize("ends", ["a form", "a decision", "a scenario put back"])
def test_an_order_that_ends_leaves_the_reader_where_they_write(
    page: Tab, site_of: Site, ends: str, refused: str
) -> None:
    goes_on, site_of.refuses = site_of.hold(), refused
    gone = {"Cancelling frees both berths": {"did": "removed", "was": "", "why": "By hand."}}
    if ends == "a scenario put back":
        left = BOATS[: BOATS.index("    Scenario: Cancelling")]
        site_of.data["p/1/ticket/251"]["tests"] = [feature(left, BOATS, **gone)]
        back = whole(SECOND, "Booking", tests=[feature(BOATS)])
        site_of.does = lambda order: site_of.data.update({"p/1/ticket/251": back})
    page.go("#/p/1/ticket/251").see("Approve the behaviour tests")
    if ends == "a form":
        page.click("Change “A tender shares the berth”")
        words = page.value("The scenario, in Gherkin")
        page.write("The scenario, in Gherkin", words.replace("her tender", "a tender"))
        page.click("Save the scenario")
    elif ends == "a scenario put back":
        page.click("Put back “Cancelling frees both berths”")
    else:
        page.click("Approve the behaviour tests")
    site_of.asked()

    page.write("Add a note", "Two boats")
    goes_on.set()
    page.wait("!document.querySelector('[aria-busy]')", "the end of it")
    page.look()
    page.type(" at most")

    assert page.value("Add a note") == "Two boats at most"


def test_after_a_refusal_one_goes_on_in_the_box_left_empty(page: Tab, site_of: Site) -> None:
    site_of.refuses = "say what to do"
    page.go("#/p/1/lessons").click("Write a lesson")
    page.write("The kind of mistake it prevents", "wrong order")

    page.click("Add the lesson")

    page.see("Say what to do")
    assert page.eval(f"document.activeElement === {page.box('What to do, or not to do')}")


def test_a_yes_that_is_refused_says_why(page: Tab, site_of: Site) -> None:
    site_of.refuses = "it was taken out already"
    page.go("#/p/1/lessons").click("Remove “Sort the berths.”")

    page.click("Remove the lesson")

    page.see("It was taken out already", "Keep it")


@pytest.mark.parametrize("held", ["Control", "Meta"])
def test_a_text_of_some_lines_is_sent_from_the_keyboard(
    page: Tab, site_of: Site, held: str
) -> None:
    page.go("#/p/1/ticket/255").write("Add a note", "Remember the tax.")
    page.press("Enter")
    page.type("And the tips.")
    words = "Remember the tax.\nAnd the tips."
    assert (page.value("Add a note"), site_of.orders) == (words, []), "Enter begins a line"

    page.press("Enter", held)

    (order,) = site_of.asked()
    assert (order["do"], order["note"]) == ("note", words)


def test_what_has_one_line_is_sent_with_enter(page: Tab, site_of: Site) -> None:
    page.go("#/p/1/ticket/255").click("Edit")
    page.wait(page.box("Title"), "the title")
    assert page.eval("document.activeElement.selectionStart") == 0, "one reads it from its start"
    page.write("Title", "Signs in Japanese")
    choosing = "new KeyboardEvent('keydown', { key: 'Enter', isComposing: true, cancelable: true })"
    assert page.eval(f"document.activeElement.dispatchEvent({choosing})"), "a word is being chosen"
    assert site_of.orders == []

    page.press("Enter")

    (order,) = site_of.asked()
    assert (order["do"], order["title"]) == ("edit", "Signs in Japanese")


def test_gherkin_is_written_in_letters_of_one_width(page: Tab) -> None:
    page.go("#/p/1/ticket/251").click("Write a scenario")
    page.wait(page.box("Your scenario, in Gherkin"), "the form")

    def look(label: str) -> list[object]:
        box = page.box(label)
        one = f"[getComputedStyle({box}).fontFamily.includes('Mono'), {box}.spellcheck]"
        said: list[object] = page.eval(one)
        return said

    assert look("Your scenario, in Gherkin") == [True, False]
    assert look("Add a note") == [False, True]
    page.click("Change")
    page.wait(page.box("The scenario, in Gherkin"), "the form of a change")
    assert look("The scenario, in Gherkin") == [True, False]


def test_escape_takes_back_only_a_form_with_nothing_written_in_it(page: Tab) -> None:
    page.go("#/p/1").click("#255 Signs on the pier")
    page.click("Edit")
    page.wait(page.box("Title"), "the title")
    page.press("Escape")
    page.gone("Save")
    assert page.hash == "#/p/1/ticket/255"

    page.click("Edit")
    page.write("Title", "Signs in two languages")
    page.press("Escape")
    page.shut()

    page.click("#255 Signs on the pier")
    assert page.value("Title") == "Signs in two languages"


def test_a_form_is_kept_when_only_its_list_was_changed(page: Tab) -> None:
    def there_and_back() -> None:
        page.click("Board")
        page.see("Booking")
        page.click("Lessons 2")
        page.see("Sort the berths.")

    page.go("#/p/1/lessons").click("Write a lesson")
    page.wait(page.box("Who is given it"), "the form")
    there_and_back()
    assert page.has("Write a lesson"), "one that nobody wrote in goes"

    page.click("Write a lesson")
    page.choose("Who is given it", "The tester")
    there_and_back()

    assert page.value("Who is given it") == "tester"


def test_a_draft_is_there_when_its_ticket_is_opened_again(page: Tab) -> None:
    page.go().click("#255 Signs on the pier")
    page.click("Edit")
    page.write("Title", "Signs in two languages")
    page.click("Close")
    page.shut()

    page.click("#255 Signs on the pier")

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
