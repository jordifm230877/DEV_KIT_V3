"""A ticket on the page: its paper lies over the board, says all there is to know of it and takes
what the user decides. Every test presses and types as a reader does."""

from __future__ import annotations

import json
import time
from typing import Any

import pytest
from browser import Site, Tab
from invented import (
    AUDIT,
    BOATS,
    HARBOR,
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

    paper.click("#251 Second boat on one booking")
    paper.see("What was asked", "A skipper books a second boat on the same booking.")
    assert paper.hash == "#/p/1/ticket/251"
    assert "Prices" not in paper.text

    paper.press("Escape")
    paper.shut()

    assert paper.hash == "#/"
    assert paper.eval("document.activeElement.innerText") == "#251 Second boat on one booking"


def test_the_window_is_named_after_what_is_read_in_it(paper: Tab, site_of: Site) -> None:
    site_of.data["p/1/doc/docs/berths.md"] = {"path": "docs/berths.md", "text": "# Berths"}
    site_of.data["lessons"] = {"projects": {}}

    paper.go().click("#251 Second boat on one booking")
    paper.see("What was asked")
    assert paper.title == "(2) Second boat on one booking – harbor-bookings"

    paper.press("Escape")
    paper.shut()
    assert paper.title == "(2) DevKit"
    paper.go("#/p/1/doc/docs/berths.md").see("docs/berths.md")
    assert paper.title == "(2) berths.md – harbor-bookings"
    paper.go("#/lessons").see("0 lessons")
    assert paper.title == "(2) Lessons – DevKit"


def test_a_ticket_opens_over_whatever_page_it_was_pressed_on(paper: Tab) -> None:
    paper.go("#/p/1").see("Booking")
    paper.click("#252 Leaving before the last night")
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
    paper.click("#253 Give back the unused nights")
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

    assert paper.focus == "DevKit", "the page from its beginning"


def test_a_ticket_opened_by_its_address_closes_to_where_the_board_has_it(paper: Tab) -> None:
    paper.go("#/p/1/ticket/251").see("What was asked")

    paper.press("Escape")
    paper.shut()

    assert paper.focus.startswith("#251 Second boat on one booking")


def test_escape_for_a_word_being_composed_does_not_close_the_ticket(paper: Tab) -> None:
    paper.go("#/p/1/ticket/251").write("Add a note", "Two boats: ")

    paper.compose("ふね", "Escape")

    paper.look()
    assert paper.value("Add a note") == "Two boats: ふね"


def test_a_ticket_opened_from_who_is_at_work_closes_back_there(paper: Tab, site_of: Site) -> None:
    paper.go().click("coder-1")
    paper.see("What was asked")
    note = {"by": "the user", "at": "", "text": "Two boats at most."}
    site_of.data["p/1/ticket/252"]["notes"] = [note]
    paper.look()
    paper.see("Two boats at most.")

    paper.press("Escape")
    paper.shut()

    assert paper.focus.startswith("coder-1") and "Leaving before the last night" in paper.focus


def test_a_ticket_the_board_does_not_show_closes_to_its_epic(paper: Tab) -> None:
    paper.go("#/p/1/ticket/248").see("Finished: nothing in it changes any more.")

    paper.press("Escape")
    paper.shut()

    assert paper.focus.startswith("Booking")


def test_a_ticket_opened_from_another_is_read_from_its_beginning(paper: Tab, site_of: Site) -> None:
    site_of.data["p/1/ticket/252"] |= {"follows": [SEARCH]}
    site_of.data["p/1/ticket/248"] |= {"follows": [SECOND]}
    paper.go("#/p/1/ticket/252").click("#248")

    paper.see("Finished: nothing in it changes any more.")

    start = "document.activeElement.matches('[data-key=reads], #paper-title')"
    assert paper.eval(start), paper.focus


def test_the_keyboard_stays_inside_the_ticket(paper: Tab) -> None:
    paper.go("#/p/1/ticket/251").see("What was asked")
    inside = "document.activeElement.closest('dialog[aria-labelledby=paper-title]') !== null"
    assert paper.eval(inside), "a reader who cannot see is told the title"

    for _ in range(40):
        paper.press("Tab")
        assert paper.eval(f"{inside} || document.activeElement === document.body")


# ---- What it says.
@pytest.mark.parametrize("width", [390, 1440])
def test_the_keyboard_reads_on_from_where_a_ticket_opens(
    paper: Tab, site_of: Site, width: int
) -> None:
    site_of.data["p/1/ticket/252"] |= {"spec": "A line.\n" * 90}
    paper.resize(width)
    paper.go().click("#252 Leaving before the last night")
    paper.see("What was asked")

    paper.press("PageDown")

    first = "document.querySelector('dialog .part h3')"
    paper.wait(f"{first}.getBoundingClientRect().top < 0", "what follows")


def test_a_ticket_says_where_it_is_and_what_it_was_asked(paper: Tab) -> None:
    paper.go("#/p/1/ticket/251").see("Waits for your approval")

    steps = "[...document.querySelectorAll('.route li')].map((one) => one.innerText)"
    names = ["Specify", "Vet", "Approve", "Code", "Check", "Verify", "Merge", "Done"]
    assert paper.eval(steps) == names
    here = "document.querySelector('.route [aria-current=step]').innerText"
    assert paper.eval(here) == "Approve"
    paper.see("harbor-bookings", "Booking", "#251", "Both boats are on one bill.")
    assert paper.has("#12")


def test_the_route_tells_apart_what_is_done_where_it_is_and_what_is_to_come(
    paper: Tab, site_of: Site
) -> None:
    looks = """[...document.querySelectorAll('.route li')].map((one) => {
      const look = getComputedStyle(one);
      return [look.backgroundColor, look.borderTopColor, look.color].join(' ');
    })"""
    paper.go("#/p/1/ticket/251").see("Waits for your approval")
    specify, vet, approve, *to_come = paper.eval(looks)
    assert specify == vet and len(set(to_come)) == 1
    assert len({specify, approve, to_come[0]}) == 3

    paper.go("#/p/1/ticket/252").see("coder-1 on juniper")
    *_, code, check, verify, merge, done = paper.eval(looks)
    assert {check, verify, merge, done} == {to_come[0]}
    assert code not in (specify, approve, to_come[0]), "at work, and nobody waits for the reader"


@pytest.mark.parametrize(
    ("ticket", "about", "steps"),
    [
        (LEAVING, {"behaviour": False}, ["Code", "Check", "Verify", "Merge", "Done"]),
        (AUDIT, {"steps": ["audit", "report"]}, ["Audit", "Report", "Done"]),
    ],
    ids=["without behaviour tests", "audit"],
)
def test_the_route_has_only_the_steps_of_its_ticket(
    paper: Tab, site_of: Site, ticket: dict[str, Any], about: dict[str, Any], steps: list[str]
) -> None:
    site_of.data[f"p/1/ticket/{ticket['id']}"] = whole(ticket, **about)

    paper.go(f"#/p/1/ticket/{ticket['id']}").see("What was asked")

    route = "[...document.querySelectorAll('.route li')].map((one) => one.innerText)"
    assert paper.eval(route) == steps
    here = "document.querySelector('.route [aria-current=step]')?.innerText"
    assert paper.eval(here) == steps[0], "it is at the first"


def test_a_description_is_drawn_with_its_headings_and_its_lists(paper: Tab, site_of: Site) -> None:
    text = "- Soon.\nWanted:\nTwo boats.\n- One bill.\n* One berth.\n\nOut of scope:\n1) Discounts."
    site_of.data["p/1/ticket/255"]["spec"] = text

    paper.go("#/p/1/ticket/255").see("Out of scope")

    drawn = """[...document.querySelector('.prose').children].map((one) =>
      [one.tagName, ...(one.tagName === 'UL' ? [...one.children] : [one])
        .map((each) => each.innerText.replace(/\\s+/g, ' '))])"""
    assert paper.eval(drawn) == [
        *(["UL", "– Soon."], ["H4", "Wanted"], ["P", "Two boats."]),
        ["UL", "– One bill.", "– One berth."],
        *(["H4", "Out of scope"], ["UL", "1) Discounts."]),
    ]


def test_a_ticket_names_only_the_facts_it_has(paper: Tab, site_of: Site) -> None:
    facts = "[...document.querySelectorAll('.known dt')].map((one) => one.innerText)"
    paper.go("#/p/1/ticket/252").see("What was asked")
    assert paper.eval(facts) == ["Computer"]

    site_of.data["p/1/ticket/252"] |= {"follows": [SEARCH], "attempts": 1}
    paper.look()
    paper.see("Follows #248 Search by length Computer juniper Attempts 1")
    assert paper.eval(facts) == ["Follows", "Computer", "Attempts"]

    site_of.data["p/1/ticket/252"] |= {"kind": "done", "step": "done", "worker": ""}
    paper.look()
    paper.gone("Attempts")


def test_the_index_counts_what_there_is_and_marks_what_is_not_saved(
    paper: Tab, site_of: Site
) -> None:
    note = {"by": "coder-1", "at": "2026-12-20 08:00:00", "text": "Berths were not sorted."}
    site_of.data["p/1/ticket/255"]["notes"] = [note, note]
    index = """[...document.querySelectorAll('.index button')].map((one) =>
      [one.innerText.replace(/\\s+/g, ' ').trim(), one.title])"""
    paper.go("#/p/1/ticket/255").click("Edit")

    paper.wait(paper.box("Title"), "the form")

    assert paper.eval(index) == [
        *(["What was asked", "Something here is not saved yet"], ["Behaviour tests", ""]),
        *(["Notes 2", ""], ["What happened 0", ""]),
    ]


def test_a_finished_ticket_says_when_nobody_noted_anything(paper: Tab, site_of: Site) -> None:
    paper.go("#/p/1/ticket/248").see("Notes None.")

    note = {"by": "coder-1", "at": "2026-12-20 08:00:00", "text": "Berths were not sorted."}
    site_of.data["p/1/ticket/248"]["notes"] = [note]
    paper.look()

    paper.see("Berths were not sorted.")
    assert "None." not in paper.text


@pytest.mark.parametrize(
    ("epic", "again"), [("Booking", True), ("Prices", False), ("", True)], ids=str
)
def test_what_was_accepted_says_when_it_can_be_changed_again(
    paper: Tab, site_of: Site, epic: str, again: bool
) -> None:
    """In an epic the reader trusts, as Prices, nothing waits for their approval."""
    writing = REFUND | {"step": "specify", "kind": "queued"}
    site_of.data["p/1/ticket/253"] = whole(writing, epic)

    paper.go("#/p/1/ticket/253").see("Accepted: what it asks for does not change while")

    assert ("It can again when they wait for your approval." in paper.text) == again


def test_a_number_leads_to_its_ticket_when_the_board_has_none_that_late(
    paper: Tab, site_of: Site
) -> None:
    """Between two phases of the work every epic is closed, and the board has no ticket."""
    site_of.data["projects"]["projects"][0] = HARBOR | {"epics": [], "loose": [], "last": 255}
    site_of.data["p/1/ticket/248"]["spec"] = "As in #1 and #255, not #0 nor #256."

    paper.go("#/p/1/ticket/248").see("nor #256")

    links = "[...document.querySelectorAll('.prose a')].map((one) => one.innerText)"
    assert paper.eval(links) == ["#1", "#255"]


def test_the_lists_and_the_code_of_a_description_are_drawn_as_such(
    paper: Tab, site_of: Site
) -> None:
    site_of.data["p/1/ticket/255"]["spec"] = (
        "Wanted:\n1. Read `core/#12.rs` first.\n2. See #12.\nThen paint `both sides."
    )

    paper.go("#/p/1/ticket/255").see("1. Read core/#12.rs first. 2. See #12.", "`both sides.")

    assert paper.eval("document.querySelectorAll('.prose li').length") == 2
    assert paper.eval("document.querySelector('.prose code').innerText") == "core/#12.rs"


def test_a_web_address_leads_where_it_says(paper: Tab, site_of: Site) -> None:
    text = """See "https://a.org/q?x=1&y=2", <https://a.org/z> or (https://a.org/w).
Also https://a.org/Berth_(moorings), https://a.org/end."""
    site_of.data["p/1/ticket/255"] = whole(SIGNS, "Prices", spec=text)

    paper.go("#/p/1/ticket/255").see("moorings")

    leads = "[...document.querySelectorAll('.prose a')].map((one) => one.getAttribute('href'))"
    ends = ["q?x=1&y=2", "z", "w", "Berth_(moorings)", "end"]
    assert paper.eval(leads) == [f"https://a.org/{end}" for end in ends]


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
    site_of.data["p/1/ticket/252"]["spent"] = [1_200_000, 34_000]
    site_of.data["p/1/work/juniper/coder-1"] = {
        **{"computer": "juniper", "agent": "coder-1", "lines": "Reading the berths…"},
    }

    paper.go("#/p/1/ticket/252")
    paper.see("coder-1 on juniper since 24 Dec 09:10, tokens 1.2M in, 34k out")
    paper.click("coder-1 on juniper")

    paper.shut()
    paper.see("Reading the berths…", "at work on #252 Leaving before the last night")


def test_a_check_of_the_program_leads_to_no_agents_work(paper: Tab, site_of: Site) -> None:
    checking = LEAVING | {"step": "check", "worker": "check unit"}
    site_of.data["p/1/ticket/252"] = whole(checking, "Booking")

    paper.go("#/p/1/ticket/252").see("What was asked")

    standing = paper.eval("document.querySelector('.standing').innerText")
    assert standing == "check unit on juniper since 09:10"
    assert not paper.has("check unit on juniper")


def test_a_ticket_leads_to_those_before_and_after_it(paper: Tab, site_of: Site) -> None:
    site_of.data["p/1/ticket/252"] |= {"follows": [SEARCH], "leads": [REFUND]}

    paper.go("#/p/1/ticket/252")

    paper.see("Follows #248 Search by length", "Followed by #253 Give back the unused nights")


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


def test_what_happened_is_told_in_the_order_it_did(paper: Tab, site_of: Site) -> None:
    job = {
        **{"id": 7, "step": "code", "agent": "coder-1", "computer": "juniper", "took": 60},
        **{"answer": "done", "said": "See #12.", "spent": [0, 0], "ended": "2026-12-20 08:21:00"},
    }
    vetted = {"id": 6, "step": "vet", "answer": "approved", "said": "", "spent": [10, 2_000]}
    site_of.data["p/1/ticket/252"] |= {
        "history": [
            ["2026-12-20 08:00:00", "added"],
            ["2026-12-20 08:21:00", "coder-1 noted: See #12."],
            ["2026-12-20 08:25:00", "paused by the user"],
        ],
        "jobs": [job, job | vetted | {"ended": "2026-12-20 08:10:00"}],
    }
    paper.go("#/p/1/ticket/252").see("Paused by the user")

    told = "[...document.querySelectorAll('.happened td:nth-child(2)')].map((one) => one.innerText)"
    assert paper.eval(told) == [
        *("Added", "coder-1 at vet: approved", "coder-1 at code: done"),
        *("Coder-1 noted: See #12.", "Paused by the user"),
    ]
    spent = "[...document.querySelectorAll('.happened td:last-child')].map((one) => one.innerText)"
    assert paper.eval(spent) == ["", "10 in, 2k out", "", "", ""]


def test_a_long_line_of_what_happened_is_cut_until_the_reader_asks(
    paper: Tab, site_of: Site
) -> None:
    long = f"edited by ann; it said: {'one more berth, ' * 60}and the last"
    site_of.data["p/1/ticket/252"]["history"] = [["2026-12-20 08:00:00", long]]

    paper.go("#/p/1/ticket/252").see("Edited by ann; it said: one more berth")
    assert "and the last" not in paper.text
    line = "document.querySelector('.happened td:nth-child(2)').innerText"
    assert paper.eval(line).endswith("one… Show all"), "never in the middle of a word"
    assert len(paper.eval(line)) < 280, "shorter than one that is shown whole"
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
            "follows": [],
        }
    ]


def test_an_approved_ticket_only_takes_notes(paper: Tab, site_of: Site) -> None:
    paper.go("#/p/1/ticket/252").see("Approved: what it asks for no longer changes.")
    assert not paper.has("Edit") and not paper.has("Approve")

    paper.write("Add a note", "Remember the tax.")
    paper.click("Add the note")
    paper.empty("Add a note")

    assert site_of.orders == [
        {"project": "1", "do": "note", "ticket": 252, "note": "Remember the tax."}
    ]


def test_the_words_of_a_ticket_are_changed_while_its_tests_wait(paper: Tab, site_of: Site) -> None:
    paper.go("#/p/1/ticket/251").see("What was asked")

    paper.click("Edit")
    paper.write("Title", "Two boats on one booking")
    paper.click("Save")

    (order,) = site_of.asked()
    assert (order["do"], order["title"]) == ("edit", "Two boats on one booking")
    assert order["spec"] == SPEC


def test_a_note_being_written_outlives_its_ticket(paper: Tab, site_of: Site) -> None:
    paper.go("#/p/1/ticket/252").write("Add a note", "Remember the tax.")

    over = {"step": "done", "kind": "done", "worker": "", "computer": ""}
    site_of.data["p/1/ticket/252"] = whole(LEAVING | over, "Booking")
    paper.look()
    paper.see("Finished: nothing in it changes any more.")
    assert paper.value("Add a note") == "Remember the tax."

    paper.write("Add a note", "")
    paper.look()
    paper.gone("Add a note")


@pytest.mark.parametrize(
    ("then", "seen"),
    [
        ({"kind": "working", "worker": "coder-2", "computer": "basalt"}, "coder-2 on basalt"),
        ({"kind": "cancelled", "step": "cancelled"}, "Finished: nothing in it changes any more."),
    ],
    ids=["sent on", "given up"],
)
def test_an_answer_being_written_outlives_the_question(
    paper: Tab, site_of: Site, then: dict[str, str], seen: str
) -> None:
    """The Principal answered first, and it went from under the reader who was writing it."""
    paper.go("#/p/1/ticket/254").write("Your answer", "Only on Monday.")
    paper.look()
    assert "This was decided meanwhile" not in paper.text

    site_of.data["p/1/ticket/254"] = whole(PRICES | then, "Prices")
    paper.look()
    paper.see(seen, "This was decided meanwhile. What you wrote is still here:")
    assert paper.value("Your answer") == "Only on Monday."

    paper.write("Your answer", "")
    paper.look()
    paper.gone("This was decided meanwhile")
    assert "Your answer" not in paper.text


def test_an_answer_that_came_late_outlives_the_next_decision(paper: Tab, site_of: Site) -> None:
    paper.go("#/p/1/ticket/254").write("Your answer", "Only on Monday.")
    goes_on = {"kind": "working", "worker": "coder-2", "computer": "basalt"}
    site_of.data["p/1/ticket/254"] = whole(PRICES | goes_on, "Prices")
    paper.look()
    paper.see("This was decided meanwhile.")

    def paused(order: dict[str, object]) -> None:
        held = PRICES | {"kind": "paused"}
        site_of.data["p/1/ticket/254"] = whole(held, "Prices", note="paused by the user")

    site_of.does = paused
    paper.click("Pause")
    paper.see("Paused by you", "What you wrote is still here:")

    assert paper.value("Your answer") == "Only on Monday."


ASKS, FAILED = "question: Do prices change on Monday?", "the check failed three times"


@pytest.mark.parametrize(
    ("first", "then", "box"),
    [
        (ASKS, {"note": FAILED}, "What whoever goes on should know, if anything"),
        (FAILED, {"note": ASKS}, "Your answer"),
        (ASKS, {"note": "paused by the user", "kind": "paused"}, ""),
    ],
    ids=["failed", "asks", "paused"],
)
def test_a_ticket_that_stops_again_is_asked_about_what_stops_it_now(
    paper: Tab, site_of: Site, first: str, then: dict[str, str], box: str
) -> None:
    """Left open meanwhile, its paper kept the box of what had stopped it before."""
    site_of.data["p/1/ticket/254"]["note"] = first
    paper.go("#/p/1/ticket/254").see("Send it on")

    site_of.data["p/1/ticket/254"] |= then
    paper.look()

    boxes = "[...document.querySelectorAll('.foot label')].map((one) => one.innerText)"
    paper.wait(f"{boxes}.join() === {box!r}", box or "no box")


def test_what_was_to_go_back_with_the_tests_is_there_beside_a_later_question(
    paper: Tab, site_of: Site
) -> None:
    paper.go("#/p/1/ticket/251").click("Send them back")
    paper.write("What must the tester change?", "One bill for both.")

    asks = SECOND | {"step": "code", "kind": "stopped"}
    site_of.data["p/1/ticket/251"] = whole(asks, "Booking", note="question: One bill or two?")
    paper.look()

    paper.see("One bill or two?", "This was decided meanwhile. What you wrote is still here:")
    assert paper.value("What must the tester change?") == "One bill for both."
    assert paper.value("Your answer") == ""


def test_the_notes_say_whose_they_are(paper: Tab, site_of: Site) -> None:
    site_of.data["p/1/ticket/252"]["notes"] = [
        {"by": "the user", "at": "", "text": "Two boats at most."},
        {"by": "coder-1", "at": "2026-12-20 08:00:00", "text": "Berths were not sorted, see #12."},
    ]

    paper.go("#/p/1/ticket/252").see("You Two boats at most.", "Coder-1, 20 Dec")

    paper.see("Berths were not sorted")


def test_the_part_the_index_leads_to_keeps_its_mark(paper: Tab) -> None:
    """At the next look the focus fell from it, and the keys moved nothing any more."""
    paper.go("#/p/1/ticket/251").click("Behaviour tests 3")
    paper.wait("document.activeElement.innerText === 'Behaviour tests'", "the part in sight")

    paper.eval("document.activeElement.old = 1")
    paper.eval("document.querySelector('.standing').innerText = 'before the look'")
    paper.look()
    paper.gone("before the look")

    assert paper.focus == "Behaviour tests"


def test_a_finished_ticket_takes_nothing_more(paper: Tab) -> None:
    paper.go("#/p/1/ticket/248").see("Finished: nothing in it changes any more.")

    assert not paper.eval("document.querySelectorAll('.foot').length")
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


def test_the_epic_of_a_proposal_is_the_one_picked_or_the_one_it_is_in(
    paper: Tab, site_of: Site
) -> None:
    paper.go("#/p/1/ticket/255").see("Accept")
    epic = f"{paper.box('Epic')}.value"
    site_of.data["p/1/ticket/255"] |= {"epic": "Booking", "title": "Moved in another window"}
    paper.look()
    paper.see("Moved in another window")
    assert paper.eval(epic) == "=Booking"

    paper.choose("Epic", "Prices")
    epics = HARBOR["epics"]
    site_of.data["projects"]["projects"][0] = HARBOR | {
        "epics": [epics[0] | {"name": "Anchors"}, *epics]
    }
    site_of.data["p/1/ticket/255"]["title"] = "Named again"
    paper.look()

    paper.see("Named again")
    assert paper.eval(epic) == "=Prices"


def test_the_epic_picked_is_asked_for_again_when_there_is_none_of_that_name(
    paper: Tab, site_of: Site
) -> None:
    """Named anew meanwhile, it was begun again under the name it had."""
    site_of.data["p/1/ticket/255"]["epic"] = ""
    paper.go("#/p/1/ticket/255").choose("Epic", "Booking")
    assert paper.eval(f"{paper.box('Epic')}.value") == "=Booking"

    booking, prices = HARBOR["epics"]
    named = HARBOR | {"epics": [booking | {"name": "Berths"}, prices]}
    site_of.data["projects"]["projects"][0] = named
    paper.look()
    paper.see("Choose an epic Berths Prices A new epic")
    assert paper.eval(f"{paper.box('Epic')}.value") == "="
    paper.click("Accept")

    paper.see("Put it in an epic first.")
    assert site_of.orders == []


def test_a_proposal_begins_an_epic(paper: Tab, site_of: Site) -> None:
    paper.go("#/p/1/ticket/255").see("Accept")

    assert "Choose an epic" not in paper.text, "it is in one"
    paper.choose("Epic", "A new epic")
    paper.wait(f"document.activeElement === {paper.box('Its name')}", "the reader in its name")
    paper.write("Its name", "Signposting")
    paper.click("Accept")
    paper.see("as you say")

    assert site_of.orders[0] == {
        **{"project": "1", "do": "move", "ticket": 255, "epic": "Signposting"}
    }


def test_a_proposal_stays_in_its_epic_whatever_its_name(paper: Tab, site_of: Site) -> None:
    site_of.data["p/1/ticket/255"]["epic"] = " Prices "
    paper.go("#/p/1/ticket/255").click("Accept")

    paper.see("as you say")

    assert [order["do"] for order in site_of.orders] == ["approve"]


def test_a_proposal_in_no_epic_is_turned_down_as_it_is(paper: Tab, site_of: Site) -> None:
    site_of.data["p/1/ticket/255"]["epic"] = ""
    paper.go("#/p/1/ticket/255").click("Turn down")

    paper.write("Why not?", "The pier has signs.")
    paper.click("Turn down")
    paper.see("as you say")

    assert [order["do"] for order in site_of.orders] == ["reject"]


@pytest.mark.parametrize(
    ("number", "kind", "main", "apart"),
    [
        (251, "yours", ["Approve the behaviour tests"], ["Give up"]),
        (252, "working", [], ["Pause", "Give up"]),
        (252, "paused", ["Send it on"], ["Give up"]),
        (254, "stopped", ["Send it on with this answer"], ["Give up"]),
        (255, "proposed", ["Accept"], ["Delete"]),
    ],
)
def test_one_decision_stands_out_and_what_stops_the_work_is_away_from_it(
    paper: Tab, site_of: Site, number: int, kind: str, main: list[str], apart: list[str]
) -> None:
    site_of.data[f"p/1/ticket/{number}"]["kind"] = kind
    paper.go(f"#/p/1/ticket/{number}").see("What was asked")

    words = "[...document.querySelectorAll('.foot %s')].map((one) => one.innerText)"
    assert paper.eval(words % "button.main") == main
    assert paper.eval(words % ".quits button") == apart


def test_a_decision_pressed_again_before_the_page_has_its_news_is_sent_once(
    paper: Tab, site_of: Site
) -> None:
    """The order was over, but the page still showed the ticket as it was before."""
    paper.slow(300)
    approved = SECOND | {"step": "code", "kind": "queued"}
    site_of.does = lambda order: site_of.data.update({"p/1/ticket/251": whole(approved, "Booking")})
    approve = paper.pressable("Approve the behaviour tests")
    paper.go("#/p/1/ticket/251").wait(approve, "the approval")
    x, y = paper.middle(approve)

    paper.press_at(x, y)
    site_of.asked()
    for _ in range(5):
        paper.press_at(x, y)

    paper.see("as you say")
    time.sleep(0.5)  # another would have reached the server by then
    assert [order["do"] for order in site_of.orders] == ["approve"]


@pytest.mark.parametrize(("number", "does"), [(252, "Give up"), (255, "Turn down")])
def test_a_note_half_written_stops_what_would_end_the_ticket(
    paper: Tab, site_of: Site, number: int, does: str
) -> None:
    paper.go(f"#/p/1/ticket/{number}").write("Add a note", "Remember the tax.")

    paper.click(does)

    paper.see("Your note is not added yet.")
    assert paper.eval(f"document.activeElement === {paper.box('Add a note')}")
    assert site_of.orders == [] and "This was decided meanwhile" not in paper.text


# ---- Work that stopped, and leaving it.
def test_a_ticket_that_asks_says_what(paper: Tab) -> None:
    paper.go("#/p/1/ticket/254").see("Question Do prices change on Monday?", "Your answer")


def test_a_ticket_out_of_attempts_goes_on_with_no_word(paper: Tab, site_of: Site) -> None:
    site_of.data["p/1/ticket/254"] |= {"attempts": 5, "note": "check: 2 tests fail"}
    paper.go("#/p/1/ticket/254").see("Out of attempts", "check: 2 tests fail", "Attempts 5")

    paper.click("Send it on")
    paper.see("as you say")

    assert site_of.orders == [{"project": "1", "do": "retry", "ticket": 254, "note": ""}]


@pytest.mark.parametrize(
    ("step", "note", "title"),
    [
        ("code", "question: Which day?", "Question"),
        ("specify", "blocked: No port.", "Blocked"),
        ("merge", "its pull request was closed without being merged: x", "Not merged"),
        ("report", "the merge could not be done: y", "Not merged"),
        ("code", "the check unit failed", "Out of attempts"),
    ],
)
def test_a_ticket_that_stopped_says_what_stopped_it(
    paper: Tab, site_of: Site, step: str, note: str, title: str
) -> None:
    about = {"step": step, "note": note, "attempts": 2}
    site_of.data["p/1/ticket/254"] = whole(PRICES | about, "Prices", **about)

    paper.go("#/p/1/ticket/254").see("Attempts 2")

    said = "['.standing', '.foot .call'].map((one) => document.querySelector(one).innerText)"
    assert paper.eval(said) == [title, title]


@pytest.mark.parametrize(("kind", "says"), [("stopped", "Question"), ("paused", "Paused by you")])
def test_a_ticket_that_waits_says_who_is_still_on_it(
    paper: Tab, site_of: Site, kind: str, says: str
) -> None:
    """The Principal reads why it stopped, or the job that was going on when it was paused ends."""
    on = {"kind": kind, "worker": "verifier-1", "computer": "juniper"}
    asks = "question: Do prices change on Monday?"
    site_of.data["p/1/ticket/254"] = whole(PRICES | on, "Prices", note=asks)

    paper.go("#/p/1/ticket/254").see(f"{says}, verifier-1 on juniper since 09:10")

    assert ("Your answer" in paper.text) == (kind == "stopped")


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


def test_escape_closes_the_ticket_from_an_empty_answer(paper: Tab) -> None:
    paper.go("#/p/1/ticket/254").click_at(paper.box("Your answer"))

    paper.press("Escape")

    paper.shut()


def test_escape_closes_the_ticket_when_what_was_asked_is_no_longer_there(
    paper: Tab, site_of: Site
) -> None:
    paper.go("#/p/1/ticket/252").click("Give up")
    paper.see("Its unmerged work is thrown away.")
    over = {"step": "done", "kind": "done", "worker": "", "computer": ""}
    site_of.data["p/1/ticket/252"] = whole(LEAVING | over, "Booking")
    paper.look()
    paper.see("Finished: nothing in it changes any more.")

    paper.press("Escape")

    paper.shut()


@pytest.mark.parametrize("refused", ["", "somebody was faster"])
def test_what_came_of_a_decision_is_told_in_no_other_ticket(
    paper: Tab, site_of: Site, refused: str
) -> None:
    goes_on, site_of.refuses = site_of.hold(), refused
    paper.go().click("#251 Second boat on one booking")
    paper.click("Approve the behaviour tests")
    site_of.asked()
    paper.press("Escape")
    paper.shut()

    paper.click("#252 Leaving before the last night")
    paper.see("What was asked")
    goes_on.set()
    paper.wait("!document.querySelector('[aria-busy]')", "the end of it")

    assert "as you say" not in paper.text and "Somebody was faster" not in paper.text


def test_an_answer_goes_with_the_ticket_its_writer_gives_up(paper: Tab, site_of: Site) -> None:
    ended = whole(PRICES | {"step": "cancelled", "kind": "cancelled"}, "Prices")
    site_of.does = lambda order: site_of.data.update({"p/1/ticket/254": ended})
    paper.go("#/p/1/ticket/254").write("Your answer", "Only on Monday.")

    paper.click("Give up")
    paper.see("Its unmerged work is thrown away.")
    paper.click("Give up")

    paper.see("Finished: nothing in it changes any more.")
    assert "What you wrote is still here" not in paper.text


def test_what_a_decision_did_is_told_when_the_ticket_ends_with_it(
    paper: Tab, site_of: Site
) -> None:
    over = {"step": "cancelled", "kind": "cancelled", "worker": "", "computer": ""}
    ended = whole(LEAVING | over, "Booking")
    site_of.does = lambda order: site_of.data.update({"p/1/ticket/252": ended})
    paper.go("#/p/1/ticket/252").click("Give up")
    paper.see("Its unmerged work is thrown away.")

    paper.click("Give up")

    paper.see("Finished: nothing in it changes any more.", "as you say")


def test_what_a_decision_did_is_told_until_something_else_happens(
    paper: Tab, site_of: Site
) -> None:
    """“It will continue at code” stood beside the question that had stopped it again."""
    ticket = site_of.data["p/1/ticket/254"]
    ticket["history"] = [["2026-12-24 09:00:00", "sent on by the user: On Monday."]]
    paper.go("#/p/1/ticket/254").write("Your answer", "On Monday.")
    paper.click("Send it on with this answer")
    paper.see("as you say")
    ticket["title"] = "Which days do prices change"
    paper.look()
    paper.see("Which days do prices change", "as you say")

    ticket["history"] = [*ticket["history"], ["2026-12-24 09:05:00", "coder-1 started"]]
    paper.look()

    paper.gone("as you say")
    paper.see("Your answer")
    assert paper.eval("document.activeElement.id") == "paper-title", "the focus was on what went"


def test_an_answer_that_does_not_come_says_so(paper: Tab, site_of: Site) -> None:
    paper.go("#/p/1/ticket/252").see("Pause")
    site_of.down = True

    paper.click("Pause")

    paper.see("The server did not answer. See whether it was done before you try again.")


def test_a_decision_on_its_way_is_seen_to_be_and_is_not_sent_twice(
    paper: Tab, site_of: Site
) -> None:
    goes_on = site_of.hold()
    paper.go("#/p/1/ticket/251").see("Approve the behaviour tests")

    paper.click("Approve the behaviour tests")
    paper.wait("document.querySelector('.foot[aria-busy=true]')", "a decision on its way")
    paper.click("Approve the behaviour tests")
    goes_on.set()
    paper.see("as you say")

    assert len(site_of.orders) == 1
    assert not paper.eval("document.querySelector('.foot[aria-busy]')")


# ---- Two quick presses, the second of which lands on what the first one put there.
RESTS = "* { animation-duration: 1h !important; }"  # that half second, for as long as it takes


def styled(paper: Tab, rules: str) -> None:
    """Have the page follow these rules beside its own."""
    paper.eval(
        "(() => { const more = new CSSStyleSheet(); document.adoptedStyleSheets = [more];"
        f" more.replaceSync({json.dumps(rules)}); }})()"
    )


def test_the_second_press_on_a_ticket_decides_nothing_in_its_paper(
    paper: Tab, site_of: Site
) -> None:
    accept = paper.pressable("Accept without behaviour tests")
    paper.go("#/p/1/ticket/255").wait(accept, "the decision")
    x, y = paper.middle(accept)
    paper.press("Escape")
    paper.shut()
    there = f".ticket.proposed {{ position: fixed; left: {x - 9}px; top: {y - 9}px; }}"
    styled(paper, RESTS + there)

    paper.press_at(x, y)
    paper.see("Accept without behaviour tests")
    paper.press_at(x, y)

    assert site_of.orders == [] and paper.hash == "#/p/1/ticket/255"
    styled(paper, "")
    paper.click("Accept without behaviour tests")
    assert site_of.asked()[0]["do"] == "approve", "it can be pressed after that"


def test_what_can_be_pressed_stays_so_when_the_paper_is_drawn_anew(
    paper: Tab, site_of: Site
) -> None:
    accept = paper.pressable("Accept without behaviour tests")
    paper.go("#/p/1/ticket/255").wait(accept, "the decision")

    note = {"by": "the user", "at": "", "text": "Two boats at most."}
    site_of.data["p/1/ticket/255"]["notes"] = [note]
    paper.look()
    paper.see("Two boats at most.")

    assert paper.eval(f"Boolean({accept})")


@pytest.mark.parametrize("width", [390, 950])
def test_the_second_press_on_the_cross_does_not_lock_the_page(paper: Tab, width: int) -> None:
    """In a window that the paper fills, Lock is right under its cross."""
    paper.resize(width, 844)
    paper.go("#/p/1/ticket/251").see("What was asked")
    styled(paper, RESTS)
    x, y = paper.middle("document.querySelector('dialog .close')")

    paper.press_at(x, y)
    paper.shut()
    where = "document.querySelector('[data-key=lock]').getBoundingClientRect()"
    left, top, right, bottom = paper.eval(
        f"(({{ left, top, right, bottom }}) => [left, top, right, bottom])({where})"
    )
    assert left < x < right and top < y < bottom, "Lock is there"
    paper.press_at(x, y)

    paper.see("Second boat on one booking")
    assert paper.eval("localStorage.getItem('code')"), "the browser still knows the code"


def test_a_question_on_a_phone_leaves_room_to_read_the_ticket(paper: Tab, site_of: Site) -> None:
    site_of.data["p/1/ticket/254"]["note"] = f"question: {'Do prices change on Monday? ' * 12}"
    paper.resize(390, 844)

    paper.go("#/p/1/ticket/254").see("Question", "Your answer", "What was asked")

    assert paper.eval("document.querySelector('.sheet').clientHeight / innerHeight") > 0.6


def test_a_ticket_that_fills_the_window_leaves_no_scrollbar_beside_it(paper: Tab) -> None:
    paper.scrollbars(True)
    paper.resize(950, 500)
    paper.go("#/p/1").see("Second boat on one booking")
    paper.eval("scrollTo(0, 200)")
    assert paper.eval("document.documentElement.clientWidth < innerWidth"), "the page has its own"

    paper.eval("location.hash = '#/p/1/ticket/251'")
    paper.see("What was asked")

    assert paper.eval("document.querySelector('dialog').offsetWidth === innerWidth")
    paper.press("Escape")
    paper.shut()
    assert paper.eval("[scrollY, document.documentElement.clientWidth < innerWidth]") == [200, True]


def test_the_scrollbar_of_a_low_window_moves_the_ticket_and_does_not_close_it(paper: Tab) -> None:
    paper.scrollbars(True)
    paper.resize(950, 430)
    paper.go("#/p/1/ticket/251").see("What was asked")
    dialog = "document.querySelector('dialog')"
    x, y = paper.eval(f"[{dialog}.offsetWidth - 7, 400]")
    seen = f"document.elementFromPoint({x}, {y}) === {dialog} && {dialog}.clientWidth < {x}"
    assert paper.eval(seen), "it is the paper's own"

    paper.press_at(x, y)

    paper.wait("document.querySelector('dialog').scrollTop > 0", "the ticket further down")
    assert paper.hash == "#/p/1/ticket/251"


@pytest.mark.parametrize("side", ["left", "top", "right", "bottom"])
def test_a_press_beside_the_paper_closes_it(paper: Tab, side: str) -> None:
    paper.go("#/p/1/ticket/251").see("What was asked")
    left, top, right, bottom = paper.eval("""(({ left, top, right, bottom }) =>
      [left, top, right, bottom])(document.querySelector('dialog').getBoundingClientRect())""")
    beside = {"left": (left - 9, 400), "top": (500, top - 9)}
    beside |= {"right": (right + 9, 400), "bottom": (500, bottom + 9)}

    paper.press_at(*beside[side])

    paper.shut()
    assert paper.hash == "#/p/1"


def test_the_scrollbar_a_long_answer_brings_does_not_close_the_paper(paper: Tab) -> None:
    paper.scrollbars(True)
    paper.resize(1366, 650)
    paper.go("#/p/1/ticket/254").write("Your answer", "Only on Monday.\n" * 40)
    dialog = "document.querySelector('dialog')"
    edge = f"(({{ right, top }}) => [right - 8, top + 200])({dialog}.getBoundingClientRect())"
    paper.wait(f"{dialog}.scrollHeight > {dialog}.clientHeight", "its scrollbar")
    x, y = paper.eval(edge)
    assert paper.eval(f"document.elementFromPoint({x}, {y}) === {dialog}"), "it is the paper's own"

    paper.press_at(x, y)

    assert paper.hash == "#/p/1/ticket/254" and "Your answer" in paper.text


def test_a_low_window_scrolls_the_ticket_whole(paper: Tab) -> None:
    paper.resize(683, 325)  # a laptop's at twice the size; a phone lying down has little more
    paper.go("#/p/1/ticket/251").see("What was asked")
    title = "document.getElementById('paper-title').getBoundingClientRect().top"
    assert 0 < paper.eval(title) < 100, "it opens at its beginning"
    paper.click("Send them back")
    paper.see("What must the tester change?")

    paper.eval("document.querySelector('.part').scrollIntoView()")

    top, bottom = paper.eval("""(({ top, bottom }) => [top, bottom])(
      document.querySelector('.part').getBoundingClientRect())""")
    seen = "document.elementFromPoint(300, 320).closest('.part') !== null"
    assert top == 0 and bottom > 200 and paper.eval(seen), "nothing else is in the way"


def test_a_ticket_fits_a_phone(paper: Tab) -> None:
    paper.resize(390, 800)
    paper.go("#/p/1/ticket/251").see("What was asked", "3 scenarios")

    wide = "[...document.querySelectorAll('dialog, dialog .sheet, dialog .foot')]"
    assert paper.eval(f"{wide}.every((one) => one.scrollWidth <= one.clientWidth)")
    paper.click("Behaviour tests 3")
    paper.wait("document.activeElement.innerText === 'Behaviour tests'", "the part in sight")
