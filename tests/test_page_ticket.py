"""A ticket on the page: its paper lies over the board, says all there is to know of it and takes
what the user decides. Every test presses and types as a reader does."""

from __future__ import annotations

import pytest
from browser import Site, Tab
from invented import (
    BOATS,
    LEAVING,
    PRICES,
    REFUND,
    SEARCH,
    SECOND,
    SIGNS,
    SPEC,
    answers,
    feature,
    whole,
)


@pytest.fixture
def paper(tab: Tab, site_of: Site) -> Tab:
    site_of.data = answers()
    site_of.data["p/1/ticket/251"] = whole(SECOND, "Booking", tests=[feature(BOATS)])
    site_of.data["p/1/ticket/252"] = whole(LEAVING, "Booking")
    site_of.data["p/1/ticket/253"] = whole(REFUND, "Booking", follows=[LEAVING])
    site_of.data["p/1/ticket/254"] = whole(
        PRICES, "Prices", note="question: Do prices change on Monday?"
    )
    site_of.data["p/1/ticket/255"] = whole(SIGNS, "Prices")
    site_of.data["p/1/ticket/248"] = whole(SEARCH, "Booking")
    return tab


# ---- Opening and closing.
def test_a_ticket_opens_over_the_board_and_closes_back_to_it(paper: Tab) -> None:
    paper.go().see("Booking")

    paper.click("Second boat on one booking")
    paper.see("What was asked", "A skipper books a second boat on the same booking.")
    assert paper.hash == "#/p/1/ticket/251"
    assert "Prices" not in paper.text

    paper.press("Escape")
    paper.shut()

    assert paper.hash == "#/"
    assert paper.eval("document.activeElement.innerText") == "Second boat on one booking"


def test_a_ticket_opens_over_whatever_page_it_was_pressed_on(paper: Tab) -> None:
    paper.go("#/p/1").see("Booking")
    paper.click("Leaving before the last night")
    paper.see("What was asked")

    paper.click("Close")
    paper.shut()
    assert paper.hash == "#/p/1"

    paper.go("#/p/1/ticket/252").see("What was asked")
    paper.click("Close")
    paper.shut()
    assert paper.hash == "#/p/1"


def test_the_browser_goes_back_from_a_ticket_to_the_one_before(paper: Tab) -> None:
    paper.go().see("Booking")
    paper.click("1 waits for others")
    paper.click("Give back the unused nights")
    paper.see("Waits for #252")
    paper.click("#252 Leaving before the last night")
    paper.see("coder-1 on juniper")

    paper.eval("history.back()")
    paper.see("Waits for #252")
    paper.eval("history.back()")
    paper.shut()

    assert paper.hash in ("", "#/")


def test_a_ticket_there_is_not_says_so(paper: Tab) -> None:
    paper.go("#/p/1/ticket/999")

    paper.see("There is no p/1/ticket/999.")
    paper.click("Close")
    paper.shut()


def test_the_keyboard_stays_inside_the_ticket(paper: Tab) -> None:
    paper.go("#/p/1/ticket/251").see("What was asked")
    assert paper.eval("document.activeElement.id") == "paper-title"

    for _ in range(40):
        paper.press("Tab")
        inside = "document.activeElement.closest('dialog') !== null"
        assert paper.eval(f"{inside} || document.activeElement === document.body")


# ---- What it says.
def test_a_ticket_says_where_it_is_and_what_it_was_asked(paper: Tab) -> None:
    paper.go("#/p/1/ticket/251").see("Waits for your approval")

    steps = "[...document.querySelectorAll('.route li')].map((one) => one.innerText)"
    names = ["Specify", "Vet", "Approve", "Code", "Check", "Verify", "Merge", "Done"]
    assert paper.eval(steps) == names
    here = "document.querySelector('.route [aria-current=step]').innerText"
    assert paper.eval(here) == "Approve"
    paper.see("harbor-bookings", "Booking", "#251", "Both boats are on one bill.")
    assert paper.has("#12")


def test_the_lists_and_the_code_of_a_description_are_drawn_as_such(
    paper: Tab, site_of: Site
) -> None:
    site_of.data["p/1/ticket/255"]["spec"] = (
        "Wanted:\n1. Read `core/#12.rs` first.\n2. See #12.\nThen paint `both sides."
    )

    paper.go("#/p/1/ticket/255").see("1. Read core/#12.rs first. 2. See #12.", "`both sides.")

    assert paper.eval("document.querySelectorAll('.prose li').length") == 2
    assert paper.eval("document.querySelector('.prose code').innerText") == "core/#12.rs"


def test_what_somebody_wrote_is_never_read_as_markup(paper: Tab, site_of: Site) -> None:
    trick = "<img src=x onerror='window.tricked = 1'> <b>bold</b>"
    site_of.data["p/1/ticket/255"] = whole(
        SIGNS | {"title": trick},
        "Prices",
        spec=trick,
        notes=[{"by": "ann", "at": "", "text": trick}],
    )

    paper.go("#/p/1/ticket/255").see("<b>bold</b>")

    assert paper.eval("window.tricked") is None


def test_a_ticket_at_work_leads_to_what_its_agent_is_writing(paper: Tab, site_of: Site) -> None:
    site_of.data["p/1/ticket/252"]["since"] = "2026-12-24 09:10:00"
    site_of.data["p/1/ticket/252"]["spent"] = "tokens: 1.2M in, 34k out"
    site_of.data["p/1/work/juniper/coder-1"] = {
        **{"computer": "juniper", "agent": "coder-1", "lines": "Reading the berths…"},
    }

    paper.go("#/p/1/ticket/252").see("coder-1 on juniper since 24 Dec 09:10")
    paper.see("tokens: 1.2M in, 34k out")
    paper.click("coder-1 on juniper")

    paper.shut()
    paper.see("Reading the berths…", "at work on #252 Leaving before the last night")


def test_what_happened_is_told_once_with_the_way_to_each_job(paper: Tab, site_of: Site) -> None:
    site_of.data["p/1/ticket/252"] |= {
        "history": [
            ["2026-12-20 08:00:00", "added"],
            ["2026-12-20 08:01:00", "coder-1 started"],
            ["2026-12-20 08:21:00", "coder-1 used 1.2M in, 34k out"],
            ["2026-12-20 08:21:00", "check: 1 test fails"],
            ["2026-12-20 08:21:00", "code: blocked: see #12"],
            ["2026-12-20 08:25:00", "sent on by the user: go on"],
            ["2026-12-20 08:30:00", "coder-2 started"],
        ],
        "jobs": [
            {
                **{"id": 7, "step": "code", "attempt": 0, "agent": "coder-1"},
                **{"computer": "juniper", "ended": "2026-12-20 08:21:00", "took": 1200},
                **{"answer": "blocked", "said": "see #12", "spent": [1_200_000, 34_000]},
            }
        ],
    }
    site_of.data["p/1/job/7"] = {
        **{"ticket": 252, "step": "code", "agent": "coder-1", "computer": "juniper"},
        "work": "I read the berths and stopped.",
    }

    paper.go("#/p/1/ticket/252").see("coder-1 at code: blocked: see #12", "20 min")
    paper.see("1.2M in, 34k out", "Check: 1 test fails", "Coder-2 started")
    assert "Coder-1 started" not in paper.text and "Coder-1 used" not in paper.text
    assert "Code: blocked" not in paper.text and "Sent on by the user: go on" in paper.text

    paper.click("coder-1 at code")
    paper.shut()
    paper.see("I read the berths and stopped.", "coder-1 at code on juniper, a job of #252")
    paper.click("#252")
    paper.see("What happened")


def test_a_long_line_of_what_happened_is_cut_until_the_reader_asks(
    paper: Tab, site_of: Site
) -> None:
    long = f"edited by ann; it said: {'one more berth, ' * 60}and the last"
    site_of.data["p/1/ticket/252"]["history"] = [["2026-12-20 08:00:00", long]]

    paper.go("#/p/1/ticket/252").see("Edited by ann; it said: one more berth")
    assert "and the last" not in paper.text
    paper.click("Show all")
    paper.see("and the last")
    paper.click("Show less")

    paper.gone("and the last")


# ---- What is asked for can be written anew until it is approved.
def test_the_words_of_a_proposal_are_changed(paper: Tab, site_of: Site) -> None:
    paper.go("#/p/1/ticket/255").see("What was asked")

    paper.click("Edit")
    assert paper.value("Title") == "Signs on the pier"
    assert paper.value("Description") == SPEC
    paper.write("Description", "Wanted: signs in two languages")
    paper.click("Save")

    paper.gone("Save")
    assert site_of.orders == [
        {
            **{"project": "1", "do": "edit", "ticket": 255, "title": "Signs on the pier"},
            "spec": "Wanted: signs in two languages",
        }
    ]


def test_a_refused_change_says_why_and_loses_no_word(paper: Tab, site_of: Site) -> None:
    site_of.refuses = "#255 is at work by now"
    paper.go("#/p/1/ticket/255").see("What was asked")

    paper.click("Edit")
    paper.write("Title", "Signs")
    paper.click("Save")

    paper.see("#255 is at work by now")
    assert paper.value("Title") == "Signs"


def test_a_draft_stays_while_the_page_is_drawn_again(paper: Tab, site_of: Site) -> None:
    paper.go("#/p/1/ticket/255").see("What was asked")
    paper.click("Edit")
    paper.write("Title", "Signs in two languages")

    site_of.data["p/1/ticket/255"] = whole(SIGNS, "Prices", attempts=3)
    paper.look()
    paper.see("Attempts 3")

    assert paper.value("Title") == "Signs in two languages"
    assert paper.eval("document.activeElement === " + paper.box("Title"))


def test_a_draft_is_there_when_the_ticket_is_opened_again(paper: Tab) -> None:
    paper.go().see("Booking")
    paper.click("Signs on the pier")
    paper.click("Edit")
    paper.write("Title", "Signs in two languages")
    paper.click("Close")
    paper.shut()

    paper.click("Signs on the pier")

    paper.see("What was asked")
    assert paper.value("Title") == "Signs in two languages"


def test_an_approved_ticket_only_takes_notes(paper: Tab, site_of: Site) -> None:
    paper.go("#/p/1/ticket/252").see("Approved: what it asks for no longer changes.")
    assert not paper.has("Edit") and not paper.has("Approve")

    paper.write("Add a note", "Remember the tax.")
    paper.click("Add the note")
    paper.empty("Add a note")

    assert site_of.orders == [
        {"project": "1", "do": "note", "ticket": 252, "note": "Remember the tax."}
    ]


def test_the_notes_say_whose_they_are(paper: Tab, site_of: Site) -> None:
    site_of.data["p/1/ticket/252"]["notes"] = [
        {"by": "the user", "at": "", "text": "Two boats at most."},
        {"by": "coder-1", "at": "2026-12-20 08:00:00", "text": "Berths were not sorted, see #12."},
    ]

    paper.go("#/p/1/ticket/252").see("You Two boats at most.", "Coder-1, 20 Dec")

    paper.see("Berths were not sorted")


def test_a_finished_ticket_takes_nothing_more(paper: Tab) -> None:
    paper.go("#/p/1/ticket/248").see("Finished: nothing in it changes any more.")

    assert not any(paper.has(words) for words in ("Edit", "Add the note", "Give up", "Pause"))


# ---- Proposals.
def test_a_proposal_is_accepted(paper: Tab, site_of: Site) -> None:
    paper.go("#/p/1/ticket/255").see("Accept")
    assert paper.value("Epic") == "=Prices"

    paper.click("Accept")
    paper.see("as you say")

    assert site_of.orders == [{"project": "1", "do": "approve", "ticket": 255, "note": ""}]


def test_a_proposal_is_put_in_an_epic_as_it_is_accepted(paper: Tab, site_of: Site) -> None:
    site_of.data["p/1/ticket/255"]["epic"] = ""
    paper.go("#/p/1/ticket/255").see("Accept")

    paper.click("Accept")
    paper.see("Put it in an epic first.")
    assert site_of.orders == []

    paper.choose("Epic", "Booking")
    paper.click("Accept without behaviour tests")
    paper.see("as you say")

    assert site_of.orders == [
        {"project": "1", "do": "move", "ticket": 255, "epic": "Booking"},
        {"project": "1", "do": "approve", "tests": False, "ticket": 255, "note": ""},
    ]


def test_a_proposal_begins_an_epic(paper: Tab, site_of: Site) -> None:
    paper.go("#/p/1/ticket/255").see("Accept")

    paper.choose("Epic", "A new epic")
    paper.write("Its name", "Signposting")
    paper.click("Accept")
    paper.see("as you say")

    assert site_of.orders[0] == {
        **{"project": "1", "do": "move", "ticket": 255, "epic": "Signposting"}
    }


def test_a_proposal_is_turned_down_with_a_reason(paper: Tab, site_of: Site) -> None:
    paper.go("#/p/1/ticket/255").see("Accept")

    paper.click("Turn down")
    paper.click("Turn down")
    paper.see("Write a few words first.")
    paper.write("Why not?", "The port puts them up.")
    paper.click("Turn down")
    paper.see("as you say")

    assert site_of.orders == [
        {"project": "1", "do": "reject", "ticket": 255, "note": "The port puts them up."}
    ]


# ---- Work that stopped, and leaving it.
def test_a_question_is_answered(paper: Tab, site_of: Site) -> None:
    paper.go("#/p/1/ticket/254").see("Question", "Do prices change on Monday?")

    paper.click("Send it on with this answer")
    paper.see("Write a few words first.")
    paper.write("Your answer", "On Sunday night.")
    paper.click("Send it on with this answer")
    paper.see("as you say")

    assert site_of.orders == [
        {"project": "1", "do": "retry", "ticket": 254, "note": "On Sunday night."}
    ]


def test_a_ticket_out_of_attempts_goes_on_with_no_word(paper: Tab, site_of: Site) -> None:
    site_of.data["p/1/ticket/254"] |= {"attempts": 5, "note": "check: 2 tests fail"}
    paper.go("#/p/1/ticket/254").see("Out of attempts, 5 made", "check: 2 tests fail")

    paper.click("Send it on")
    paper.see("as you say")

    assert site_of.orders == [{"project": "1", "do": "retry", "ticket": 254, "note": ""}]


def test_a_ticket_is_paused_and_sent_on(paper: Tab, site_of: Site) -> None:
    paper.go("#/p/1/ticket/252").see("Pause")
    paper.click("Pause")
    paper.see("as you say")

    paused = whole(LEAVING | {"kind": "paused", "worker": "", "computer": ""}, "Booking")
    site_of.data["p/1/ticket/252"] = paused
    paper.look()
    paper.click("Send it on")

    assert [order["do"] for order in site_of.asked(2)] == ["pause", "retry"]


def test_giving_up_asks_first(paper: Tab, site_of: Site) -> None:
    paper.go("#/p/1/ticket/252").see("Give up")

    paper.click("Give up")
    paper.see("Its unmerged work is thrown away.")
    paper.press("Escape")
    paper.gone("Its unmerged work is thrown away.")
    assert site_of.orders == [] and paper.hash == "#/p/1/ticket/252"

    paper.click("Give up")
    paper.see("Its unmerged work is thrown away.")
    paper.click("Give up")
    paper.see("as you say")
    assert site_of.orders == [{"project": "1", "do": "cancel", "ticket": 252, "note": ""}]


def test_an_answer_that_does_not_come_says_so(paper: Tab, site_of: Site) -> None:
    paper.go("#/p/1/ticket/252").see("Pause")
    site_of.down = True

    paper.click("Pause")

    paper.see("The server did not answer. See whether it was done before you try again.")


def test_a_question_on_a_phone_leaves_room_to_read_the_ticket(paper: Tab, site_of: Site) -> None:
    site_of.data["p/1/ticket/254"]["note"] = f"question: {'Do prices change on Monday? ' * 12}"
    paper.resize(390, 844)

    paper.go("#/p/1/ticket/254").see("Question", "Your answer", "What was asked")

    assert paper.eval("document.querySelector('.sheet').clientHeight / innerHeight") > 0.6


def test_a_ticket_fits_a_phone(paper: Tab) -> None:
    paper.resize(390, 800)
    paper.go("#/p/1/ticket/251").see("What was asked", "3 scenarios")

    wide = "[...document.querySelectorAll('dialog, dialog .sheet, dialog .foot')]"
    assert paper.eval(f"{wide}.every((one) => one.scrollWidth <= one.clientWidth)")
    paper.click("Behaviour tests 3")
    paper.wait("document.activeElement.innerText === 'Behaviour tests'", "the part in sight")
