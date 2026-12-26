"""The board of the page, as a reader sees and uses it: every project's epics and tickets by
the state they are in, who works on them, and only the projects the reader wants."""

from __future__ import annotations

import time
from typing import Any

import pytest
from browser import Site, Tab
from invented import (
    HARBOR,
    LEAVING,
    NOTES,
    SECOND,
    ago,
    answers,
    busy,
    epic,
    free,
    lesson,
    project,
    ticket,
    whole,
)


@pytest.fixture
def board(tab: Tab, site_of: Site) -> Tab:
    site_of.data = answers()
    return tab.go()


def at(tab: Tab, title: str) -> Any:
    """The row, the state and all that is said of a ticket on the board."""
    return tab.eval(
        f"""(() => {{
          const one = [...document.querySelectorAll("table.board a")].find((each) =>
            each.innerText.startsWith({title!r}));
          const cell = one.closest("td"), row = one.closest("tr");
          return [row.querySelector("th").innerText.split("\\n")[0], cell.dataset.state,
            one.innerText.replace(/\\s+/g, " ")];
        }})()"""
    )


def test_every_ticket_stands_in_its_epic_under_its_state(board: Tab) -> None:
    board.see("harbor-bookings", "field-notes")

    assert at(board, "#251") == ["Booking", "Approve", "#251 Second boat on one booking"]
    assert at(board, "#252") == ["Booking", "Code", "#252 Leaving before the last night juniper"]
    assert at(board, "#255") == ["Prices", "Proposed", "#255 Signs on the pier"]
    assert at(board, "#31") == ["Tides", "Verify", "#31 Tide tables offline heron"]


@pytest.mark.parametrize(
    ("more", "told"),
    [({}, False), ({"loose": [ticket(9, "Audit: tests", "audit")]}, True), ({"ended": 1}, True)],
    ids=["nothing", "one there", "one done"],
)
def test_what_is_in_no_epic_has_its_row_while_there_is_any(
    board: Tab, site_of: Site, more: dict[str, Any], told: bool
) -> None:
    harbor = project("1", "harbor-bookings", epic("Prices", SECOND), **more)
    site_of.data["projects"] = {"projects": [harbor]}

    board.look()
    board.see("Prices 0 of 1")

    assert ("In no epic" in board.text) is told
    assert "closed epic" not in board.text


def test_the_board_leaves_empty_what_it_has_nothing_to_say_of(board: Tab, site_of: Site) -> None:
    site_of.data["projects"]["projects"].append(project("3", "tide-tables", epic("Later")))
    board.look()
    board.see("Later no tickets")

    cells = "[...document.querySelectorAll('.board td')].map((one) => one.innerText.trim())"
    assert not [words for words in board.eval(cells) if words.startswith("0")]


def test_work_on_the_whole_project_stands_where_its_like_is_done(board: Tab) -> None:
    assert at(board, "#260") == ["In no epic", "Code", "#260 Audit: security juniper"]
    assert at(board, "#40") == [
        "In no epic",
        "Code",
        "#40 Lessons of Notes on paper heron",
    ]


def test_a_ticket_is_named_to_who_cannot_see_its_colour(board: Tab) -> None:
    links = "[...document.querySelectorAll('table.board a')]"
    said = board.eval(f"{links}.map((one) => one.getAttribute('aria-label'))")

    assert "#251 Second boat on one booking. Waits for your approval" in said
    assert "#252 Leaving before the last night. Being worked on, on juniper" in said


def test_an_epic_says_where_it_is(board: Tab, site_of: Site) -> None:
    done, new = ticket(1, "One", "done"), ticket(2, "Two", "proposed")
    states = [
        ("Proposed", epic("A", new)),
        ("Preparing", epic("B", ticket(3, "Three", "approve"), new)),
        ("Building", epic("C", ticket(7, "Seven", "code"), new)),
        ("Building", epic("D", done, ticket(4, "Four", "specify"))),
        ("Closing", epic("E", done, ticket(5, "Whole suite", "suite"))),
        ("Ready to close", epic("F", done, ticket(6, "Six", "cancelled"))),
    ]
    epics = [one for _, one in states]
    site_of.data["projects"] = {"projects": [project("1", "harbor-bookings", *epics)]}
    board.look()

    rows = (
        "[...document.querySelectorAll('.epic')].map((one) => one.innerText.replace(/\\s+/g, ' '))"
    )
    board.see("Ready to close")
    assert board.eval(rows) == [
        f"{one['name']} {sum(t['step'] == 'done' for t in one['tickets'])} of"
        f" {sum(t['step'] != 'cancelled' for t in one['tickets'])} {state}"
        for state, one in states
    ]
    # The line is thick up to where the state is told, and goes to the end of the row
    lines = """[...document.querySelectorAll('.epic .track')].map((line) => {
      const parts = [...line.children], ends = (one) => one.getBoundingClientRect().right;
      const thick = parts.filter((one) => parseInt(getComputedStyle(one).borderTopWidth) > 1);
      return [thick.length, parts.findIndex((one) => one.innerText) + 1,
        Math.abs(ends(parts.at(-1)) - ends(line)) < 1]; })"""
    assert board.eval(lines) == [[n, n, True] for n in (1, 2, 3, 3, 4, 4)]


def test_an_epic_that_has_no_ticket_yet_says_so(board: Tab, site_of: Site) -> None:
    site_of.data["projects"] = {"projects": [project("1", "harbor-bookings", epic("Winter"))]}

    board.look()
    board.see("Winter no tickets Proposed")

    assert "It has no tickets yet." in str(board.eval("document.querySelector('.epic').title"))


def test_an_epic_says_what_is_written_of_it_after_it_was_closed(board: Tab) -> None:
    row = "[...document.querySelectorAll('.epic')].find((one) => one.innerText.startsWith('Notes'))"

    said = board.eval(f"{row}.innerText.replace(/\\s+/g, ' ')")
    assert said == "Notes on paper 1 of 1 Closed lessons being drawn on heron"


@pytest.mark.parametrize(
    ("kind", "says"),
    [
        ("working", "documentation being written on heron"),
        ("stopped", "documentation stopped, needs your answer"),
        ("queued", "documentation to come"),
    ],
)
def test_an_epic_says_how_its_documentation_goes(
    board: Tab, site_of: Site, kind: str, says: str
) -> None:
    on = ("heron", "documenter-1") if kind == "working" else ("", "")
    job = ticket(41, "Documentation", "document", kind=kind, on=on)
    late = epic("Notes", closed=True, writing=[{"what": "documentation", **job}])
    site_of.data["projects"] = {"projects": [project("2", "field-notes", late, loose=[job])]}
    board.look()

    board.see(f"Closed {says}")


def test_an_epic_says_that_it_is_trusted_and_what_it_follows(board: Tab) -> None:
    board.see("Prices 0 of 3 Building trusted, after Booking")


def test_what_waits_for_other_tickets_is_folded_until_it_is_asked_for(board: Tab) -> None:
    assert "Give back the unused nights" not in board.text

    board.click("1 waits for others")
    board.see("Give back the unused nights")
    board.click("Show fewer")
    board.gone("Give back the unused nights")


def test_a_long_list_is_cut_after_those_that_matter_first(board: Tab, site_of: Site) -> None:
    many = [ticket(n, f"Work {n}", "code") for n in range(1, 7)]
    asks = ticket(7, "The one that asks", "code", kind="stopped")
    harbor = project("1", "harbor-bookings", epic("Ideas", *many, asks))
    site_of.data["projects"] = {"projects": [harbor]}
    board.look()
    board.see("#7 The one that asks #1 Work 1 #2 Work 2 4 more")
    assert "Work 3" not in board.text

    board.click("4 more")

    board.see("Work 6", "Show fewer")


@pytest.mark.parametrize(("ready", "last"), [(4, "#3 Work 3 #4 Work 4"), (5, "#3 Work 3 2 more")])
def test_a_list_is_never_cut_to_say_that_there_is_one_more(
    board: Tab, site_of: Site, ready: int, last: str
) -> None:
    many = [ticket(n, f"Work {n}", "merge") for n in range(1, ready + 1)]
    harbor = project("1", "harbor-bookings", epic("Ideas", *many), ended=1)
    site_of.data["projects"] = {"projects": [harbor]}

    board.look()

    board.see(f"#1 Work 1 #2 Work 2 {last} New epic")


def test_a_ticket_left_for_later_has_the_mark_of_a_pause(board: Tab, site_of: Site) -> None:
    later = ticket(1, "Left for later", "code", kind="paused")
    harbor = project("1", "harbor-bookings", epic("Ideas", later, SECOND, LEAVING))
    site_of.data["projects"] = {"projects": [harbor]}

    board.look()
    board.see("Left for later")

    marked = "[...document.querySelectorAll('.ticket:has(.mark)')].map((one) => one.innerText)"
    assert board.eval(marked) == ["#1 Left for later"]
    assert board.has("#1 Left for later. Paused by you")


def down(tab: Tab, group: str) -> Any:
    """Which keys of a group of the bar are down."""
    keys = f"[aria-label='{group}'] [aria-pressed=true]"
    return tab.eval(f"[...document.querySelectorAll({keys!r})].map((one) => one.innerText)")


def columns(tab: Tab) -> dict[str, float]:
    """How wide the column of each state is."""
    found: dict[str, float] = tab.eval(
        """Object.fromEntries([...document.querySelectorAll(".board thead th")].map((one) =>
          [one.innerText.split(/\\s/)[0], one.getBoundingClientRect().width]))"""
    )
    return found


def test_a_state_says_whose_it_is_and_how_many_tickets_it_has(board: Tab) -> None:
    board.see("Proposed 1 you Specify 1 tester Vet verifier Approve 1 you Code 4 coder Check 1")


def test_where_the_reader_decides_and_where_nothing_is_are_seen_at_once(board: Tab) -> None:
    heads = board.eval(
        """(() => {
          const ink = getComputedStyle(document.body).color;
          return [...document.querySelectorAll(".board thead th")].slice(1, -1).map((one) => {
            const { backgroundColor: ground, color } = getComputedStyle(one);
            const name = one.innerText.split(/\\s/)[0];
            return { name, tinted: ground !== "rgba(0, 0, 0, 0)", soft: color !== ink };
          });
        })()"""
    )

    assert [one["name"] for one in heads if one["tinted"]] == ["Proposed", "Approve"]
    assert [one["name"] for one in heads if one["soft"]] == ["Vet", "Merge"]


def test_a_state_is_narrower_while_nothing_is_there(board: Tab, site_of: Site) -> None:
    wide = columns(board)
    assert wide["Check"] == pytest.approx(wide["Verify"], abs=0.1)
    assert wide["Vet"] < 0.7 * wide["Check"]
    assert wide["Proposed"] > wide["Code"] > wide["Check"], "where long lists and titles are"

    moved = epic("Booking", SECOND | {"step": "code", "kind": "queued"}, trusted=False)
    site_of.data["projects"] = {"projects": [HARBOR | {"epics": [moved]}, NOTES]}
    board.look()
    board.gone("Signs on the pier")
    assert columns(board) == wide, "it holds still under the eyes of who reads it"

    board.click("field-notes")
    board.gone("Second boat on one booking")
    assert wide["Approve"] > wide["Verify"]
    assert columns(board)["Approve"] < columns(board)["Verify"]


def test_the_reader_keeps_only_the_projects_they_want(board: Tab) -> None:
    assert down(board, "Projects on the page") == ["All projects"]
    assert "Not shown" not in board.text

    board.click("field-notes. Nothing")
    board.gone("Second boat on one booking")
    board.see("Tide tables offline", "Not shown: harbor-bookings.")
    assert down(board, "Projects on the page") == ["field-notes"]

    board.again()
    board.see("Tide tables offline")
    assert "Second boat on one booking" not in board.text, "it is remembered"

    board.click("Show all projects")
    board.see("Second boat on one booking")


def test_a_project_has_a_board_of_its_own(board: Tab) -> None:
    board.click("harbor-bookings")

    board.gone("Tide tables offline")
    board.see("Second boat on one booking", "Lessons 2", "Documentation", "Audits")
    assert (board.hash, board.title) == ("#/p/1", "(2) harbor-bookings")
    board.click("All projects")
    board.see("Tide tables offline")


def test_the_projects_say_how_many_tickets_wait_for_the_reader(board: Tab) -> None:
    board.see("harbor-bookings 2 wait for you 1 proposal 3 at work on juniper and basalt")
    board.see("field-notes 2 at work on heron 1 of 3 done")

    assert board.title == "(2) DevKit"
    assert board.has("harbor-bookings. 2 tickets wait for you. 69 of 76 done")
    assert board.has("field-notes. Nothing waits for you. 1 of 3 done")


def test_the_bar_tells_one_as_it_tells_many_and_never_a_zero(board: Tab, site_of: Site) -> None:
    waits = epic("Tides", ticket(31, "Tide tables offline", "approve"))
    site_of.data["projects"] = {"projects": [HARBOR, project("2", "field-notes", waits)]}

    board.look()

    board.see("harbor-bookings 2 field-notes 1", "1 waits for you No computer works on it")
    assert board.has("field-notes. 1 ticket waits for you. 0 of 1 done")
    board.go("#/p/2").see("All projects 3 / field-notes")
    site_of.data["projects"] = {"projects": [project("2", "field-notes", waits)]}
    board.look()
    board.see("All projects 1 / field-notes", "Lessons Documentation")
    site_of.data["projects"] = {"projects": [NOTES]}
    board.look()
    board.see("All projects / field-notes", "Lessons 1 Documentation")


def test_there_is_nothing_to_choose_with_a_single_project(tab: Tab, site_of: Site) -> None:
    site_of.data = answers() | {"projects": {"projects": [HARBOR]}}

    tab.go().see("Second boat on one booking")

    assert not tab.has("All projects")


@pytest.mark.parametrize(("done", "total", "filled"), [(3, 8, 0.375), (0, 0, 0)])
def test_a_project_shows_how_far_it_is(
    board: Tab, site_of: Site, done: int, total: int, filled: float
) -> None:
    site_of.data["projects"] = {"projects": [HARBOR | {"done": done, "total": total}]}

    board.look()
    board.see(f"{done} of {total} done")

    bar = board.eval(
        """(() => {
          const wide = (one) => one.getBoundingClientRect().width;
          const inside = document.querySelector(".chapter .gauge i");
          return wide(inside) / wide(inside.parentElement);
        })()"""
    )
    assert bar == pytest.approx(filled, abs=0.005)


def test_who_is_at_work_is_told_by_computer(board: Tab) -> None:
    board.see("5 at work")
    board.see(
        "juniper coder-1 harbor-bookings Code #252 Leaving before the last night 09:10 1.2M 34k"
    )
    board.see("auditor-1 field-notes Learn #40 Lessons of Notes on paper")
    pointed = board.eval("document.querySelector('.agent').title")
    assert pointed.startswith("harbor-bookings\nLeaving before the last night\n")
    assert "verifier-1 Free" not in board.text, "only a project tells who has nothing to do"

    board.go("#/p/1")

    board.see("3 at work", "juniper coder-1 Code #252 Leaving", "verifier-1 Free")


def test_an_agent_takes_three_lines_on_a_phone(board: Tab) -> None:
    board.resize(390)
    board.go().click("juniper 2 at work")
    board.see("Leaving before the last night 09:10")

    tops = "[...document.querySelector('.agent').children].map((one) => one.offsetTop)"
    name, project, step, title, since, sent, written = board.eval(tops)
    assert name == project == step == since < title < sent == written


LEAVES = busy(LEAVING, f"{ago(0)} 09:10:00")


@pytest.mark.parametrize(
    ("team", "says"),
    [
        ([LEAVES, free("juniper", "verifier-1")], "1 at work on juniper"),
        ([LEAVES, free("basalt", "coder-1")], "1 at work on juniper, basalt free"),
        ([free("juniper", "coder-1"), free("basalt", "coder-1")], "Nobody at work on juniper and"),
        ([], "No computer works on it"),
    ],
)
def test_a_project_says_which_computers_are_on_it(
    board: Tab, site_of: Site, team: list[Any], says: str
) -> None:
    site_of.data["projects"] = {"projects": [HARBOR | {"agents": team}, NOTES]}

    board.look()

    board.see(f"2 wait for you 1 proposal {says}")


def test_a_project_no_computer_works_on_says_so(board: Tab, site_of: Site) -> None:
    site_of.data["projects"] = {"projects": [project("1", "harbor-bookings", epic("Ideas"))]}

    board.go("#/p/1")

    board.see("No computer works on it")


def test_who_has_nothing_to_do_is_told_in_a_project(board: Tab, site_of: Site) -> None:
    quiet = project("1", "harbor-bookings", epic("Ideas"), agents=[free("juniper", "verifier-1")])
    site_of.data["projects"] = {"projects": [quiet]}

    board.go().see("Nobody is at work Epic")

    board.go("#/p/1").see("Nobody is at work juniper verifier-1 Free")


@pytest.mark.parametrize(
    ("spent", "says"),
    [
        ((0, 0), ""),
        ((5_000, 0), "\nTokens: 5k in, 0 out"),
        ((5_000, 70), "\nTokens: 5k in, 70 out"),
    ],
)
def test_what_an_agent_is_on_is_told_whole_to_who_points_at_it(
    board: Tab, site_of: Site, spent: tuple[int, int], says: str
) -> None:
    team = [busy(LEAVING, f"{ago(0)} 09:10:00", spent)]
    site_of.data["projects"] = {"projects": [HARBOR | {"agents": team}]}

    board.go().see("1 at work since tokens in out")

    said = board.eval("document.querySelector('.agent').title")
    assert said == f"Leaving before the last night\nSince 09:10{says}"


def test_an_agent_leads_to_the_ticket_it_is_on(board: Tab, site_of: Site) -> None:
    board.click("coder-1 harbor-bookings Code #252 Leaving")

    assert board.hash == "#/p/1/ticket/252"


def test_a_single_closed_epic_is_told_as_one(board: Tab, site_of: Site) -> None:
    past = {"closed": [{"name": "First berths", "done": 1}]}
    site_of.data["projects"] = {"projects": [project("1", "harbor-bookings", **past)]}

    board.look()

    board.see("1 closed epic")
    figure = "document.querySelector('.closed .done button').getAttribute('aria-label')"
    assert board.eval(figure) == "1 closed epic, 1 ticket"


def test_what_was_given_up_is_told_apart_from_what_is_done(board: Tab, site_of: Site) -> None:
    done, left = ticket(1, "One", "done"), ticket(2, "Two", "cancelled")
    more = ticket(3, "Three", "done")
    epics = [epic("Both", done, more, left), epic("Finished", done), epic("Left", left, SECOND)]
    site_of.data["projects"] = {"projects": [project("1", "harbor-bookings", *epics)]}

    board.look()
    board.see("Both 2 of 2")

    figures = "[...document.querySelectorAll('.row .done')].map((one) =>"
    told = " [one.innerText, one.querySelector('button')?.getAttribute('aria-label') || ''])"
    assert board.eval(figures + told) == [["2", "2 done, 1 given up"], ["1", "1 done"], ["", ""]]


def test_finished_tickets_and_closed_epics_are_unfolded(board: Tab) -> None:
    assert "Search by length" not in board.text and "First berths" not in board.text

    board.click("1 done")
    board.see("Search by length")
    board.see("2 closed epics 61")
    board.click("2 closed epics")
    board.see("40 First berths", "21 Sign in")
    wide = """[...document.querySelectorAll(".board tr")].map((row) =>
      [...row.cells].reduce((sum, one) => sum + one.colSpan, 0))"""
    assert len(set(board.eval(wide))) == 1, "as a table is read to who does not see it"
    board.click("First berths")

    assert board.hash == "#/p/1/epic/First%20berths"


def test_a_projects_rows_are_folded_and_stay_so(board: Tab) -> None:
    opened = "document.querySelector('[aria-label=\"Rows of field-notes\"]').ariaExpanded"
    assert board.eval(opened) == "true"
    board.click("Rows of field-notes")
    board.gone("Notes on paper 1 of 1")

    board.again()

    board.see("Second boat on one booking")
    assert "Notes on paper 1 of 1" not in board.text
    assert board.eval(opened) == "false"


@pytest.mark.parametrize("part", ["/words.js", "/board.css"])
def test_a_part_of_the_page_that_is_lost_on_the_way_is_asked_for_again(
    tab: Tab, site_of: Site, part: str
) -> None:
    site_of.data, site_of.drops = answers(), [part]

    tab.go().see("Second boat on one booking")

    row = "document.querySelector('.board tr')"
    tab.wait(f"{row} && getComputedStyle({row}).display === 'grid'", "the board with its styles")


def test_a_browser_that_takes_no_letters_from_a_page_shows_it_in_its_own(
    tab: Tab, site_of: Site
) -> None:
    site_of.data = answers()
    tab.without("*.woff2")
    tab.go().see("Second boat on one booking")
    tab.eval("window.mine = 1")

    time.sleep(1.5)  # after one, the page used to load again

    assert tab.eval("window.mine") == 1


def test_what_changes_is_drawn_without_a_reload(board: Tab, site_of: Site) -> None:
    board.eval("document.querySelector('table.board').mine = 1")
    moved = epic("Tides", ticket(31, "Tide tables offline", "done"))
    site_of.data["projects"] = {"projects": [HARBOR, NOTES | {"epics": [moved]}]}

    board.see("Ready to close")

    assert board.eval("document.querySelector('table.board').mine") == 1


def test_the_numbers_are_asked_once_a_minute_and_the_rest_each_time(
    board: Tab, site_of: Site
) -> None:
    """The server reads every ticket there ever was to count them."""
    for many in range(2, 5):
        board.look()
        while site_of.asked_for.count("projects") < many:
            board.see("Up to date")

    assert len([one for one in site_of.asked_for if one.startswith("numbers/")]) == 1


def test_an_answer_that_a_later_one_overtook_is_not_drawn(tab: Tab, site_of: Site) -> None:
    """It says how things were before what the reader sees now."""
    site_of.data = answers()
    tab.first("""{ const ask = fetch; window.fetch = async (...what) => {
      const late = window.late, answer = await ask(...what);
      if (late) await late;
      return answer; }; }""")
    tab.go().see("Second boat on one booking")
    tab.eval("window.late = new Promise((go) => { window.comes = go; }); undefined")
    asked = len(site_of.asked_for)
    tab.look()  # this one is held on its way back
    while len(site_of.asked_for) == asked:
        time.sleep(0.02)

    site_of.data["projects"] = {"projects": [HARBOR | {"name": "harbor-berths"}, NOTES]}
    tab.eval("window.late = null")
    tab.look()
    tab.see("harbor-berths")
    tab.eval("window.comes()")
    tab.eval("new Promise((go) => setTimeout(go, 100))")

    assert "harbor-berths" in tab.text


@pytest.fixture
def tall(board: Tab, site_of: Site) -> Tab:
    """The board of seven projects, and forty lessons: two pages longer than the window."""
    many = [HARBOR | {"id": str(n), "name": f"harbor-{n}"} for n in range(6)]
    site_of.data["projects"] = {"projects": [*many, NOTES]}
    site_of.data["lessons"] = {"projects": {"1": [lesson(f"Lesson {n}.") for n in range(40)]}}
    board.resize(1440, 600)
    board.go().see("harbor-5")
    return board


def further_down(board: Tab) -> None:
    board.eval("scrollTo(0, 1200)")
    board.wait("scrollY === 1200", "the board further down")


def test_back_finds_the_board_where_it_was_left(tall: Tab) -> None:
    """Drawn a moment late, the board was put where the page in between, a short one, let it."""
    for _ in range(6):  # it was so about half of the times
        further_down(tall)
        tall.eval("location.hash = '#/p/2/docs'")
        tall.see("There")

        tall.eval("history.back()")

        tall.see("harbor-5")
        tall.wait("scrollY === 1200", "the board where it was")


def test_back_finds_the_board_where_it_was_left_when_its_answer_comes_late(tall: Tab) -> None:
    """Locked and opened again, the page has to ask anew for what the board shows."""
    further_down(tall)
    tall.eval("location.hash = '#/lessons'")
    tall.see("Lesson 0.")
    tall.click("Lock")
    tall.write("Your code", "the-code")
    tall.click("Open the page")
    tall.see("Lesson 0.")

    tall.eval("history.back()")

    tall.see("Merged and spent")
    assert tall.eval("scrollY") == 1200


def test_a_change_far_above_does_not_take_the_reader_there(tall: Tab, site_of: Site) -> None:
    """The ticket they looked at last keeps the focus, but is not brought in sight for it."""
    site_of.data["p/0/ticket/251"] = whole(SECOND, "Booking")
    tall.click("#251 Second boat")
    tall.see("What was asked")
    tall.press("Escape")
    tall.shut()
    further_down(tall)

    booking, *others = HARBOR["epics"]
    more = epic("Booking", ticket(250, "A longer boat", "approve"), *booking["tickets"])
    site_of.data["projects"]["projects"][0] |= {"epics": [more, *others]}
    tall.look()
    tall.see("A longer boat")

    assert tall.focus.startswith("#251 Second boat")
    assert tall.eval("scrollY") >= 1200, "or more, as what is above has grown"


def test_a_page_begins_at_its_top_and_a_ticket_leaves_the_board_where_it_is(
    tall: Tab, site_of: Site
) -> None:
    site_of.data["p/1/ticket/251"] = whole(SECOND, "Booking")
    further_down(tall)

    tall.eval("location.hash = '#/p/1/ticket/251'")
    tall.see("What was asked")
    assert tall.eval("scrollY") == 1200
    tall.eval("location.hash = '#/lessons'")
    tall.see("Lesson 0.")

    assert tall.eval("scrollY") == 0


def test_a_server_that_does_not_answer_is_said_and_what_was_known_stays(
    board: Tab, site_of: Site
) -> None:
    board.see("Up to date")

    site_of.down = True
    board.look()
    board.see("Not answering since", "Second boat on one booking")
    site_of.down = False
    board.look()

    board.see("Up to date")


def test_a_server_that_does_not_answer_is_said_wherever_the_reader_is(
    board: Tab, site_of: Site
) -> None:
    site_of.data["p/1/ticket/251"] = whole(SECOND, "Booking")
    board.go("#/p/1/ticket/251").see("What was asked")
    site_of.down = True
    board.look()
    board.see("Not answering since")

    board.press("Escape")
    board.resize(390)
    board.eval("scrollTo(0, 900)")

    sign = "document.querySelector('.lost').getBoundingClientRect()"
    board.wait(f"{sign}.top > 0 && {sign}.bottom <= innerHeight", "the sign in the window")


def test_a_server_without_projects_says_so(tab: Tab, site_of: Site) -> None:
    site_of.data = {"projects": {"projects": []}, "numbers": {"projects": {}}}

    tab.go().see("No projects yet")


def test_an_address_that_leads_nowhere_says_so(tab: Tab, site_of: Site) -> None:
    site_of.data = answers()

    tab.go("#/p/9").see("There is no such project")
    tab.go("#/p/%E0%A4%A/ticket").see("There is no such project")
    for nothing in ("#/nowhere", "#/p", "#/p/"):
        tab.go(nothing).see("Second boat on one booking", "field-notes")


@pytest.mark.parametrize("width", [390, 720, 1024, 1440, 3072])
def test_nothing_is_wider_than_the_window(tab: Tab, site_of: Site, width: int) -> None:
    site_of.data = answers()
    # As two real projects had it after a month: the longest a figure gets
    site_of.data["numbers"] = {
        "projects": {"1": [[ago(n), 1226, 136_000_000, 106_000_000] for n in range(40)]}
    }
    tab.resize(width)

    for where in ("", "#/p/1", "#/p/1/epic/Booking"):
        tab.go(where).see("Booking")
        over = "document.documentElement.scrollWidth - document.documentElement.clientWidth"
        assert tab.eval(over) <= 0, where


@pytest.mark.parametrize("width", [1024, 1440])
def test_the_names_of_many_projects_can_all_be_read(tab: Tab, site_of: Site, width: int) -> None:
    names = ["tide-tables", "customer-portal", "price-engine", "website", "signs", "archive"]
    others = [project(str(n), name) for n, name in enumerate(names, 3)]
    site_of.data = answers() | {"projects": {"projects": [HARBOR, NOTES, *others]}}
    tab.resize(width)
    tab.go().see("archive")

    names = "[...document.querySelectorAll('.projects .cut')]"
    assert not tab.eval(f"{names}.some((one) => one.scrollWidth > one.clientWidth)")
    tab.eval("scrollTo(0, 500)")
    under = "document.getElementById('bar').getBoundingClientRect().bottom"
    head = "document.querySelector('.board thead').getBoundingClientRect().top"
    tab.wait(f"{head} === {under}", "the head of the board right under the bar")


@pytest.mark.parametrize("width", [1000, 1200])
def test_each_column_has_room_for_its_name(board: Tab, width: int) -> None:
    """“verifier” was cut where the shade of the next column begins."""
    board.resize(width)
    board.go().see("Second boat on one booking")

    over = """[...document.querySelectorAll('.board thead small')].filter((words) => {
      const all = document.createRange();
      all.selectNodeContents(words);
      const [ends, cell] = [all, words.closest('th')].map((one) => one.getBoundingClientRect());
      return ends.right > cell.right; }).map((words) => words.closest('th').innerText)"""
    assert board.eval(over) == []


def test_what_a_ticket_says_stays_in_its_column(tab: Tab, site_of: Site) -> None:
    long = ("build-server-with-a-long-name", "verifier-1")
    busy = [ticket(n, "Berths", step, on=long) for n, step in enumerate(("vet", "check", "verify"))]
    one = epic("Booking", *busy, ticket(8, "Signs", "specify", kind="stopped"), SECOND)
    site_of.data = answers() | {"projects": {"projects": [project("1", "harbor-bookings", one)]}}
    tab.resize(1024)
    tab.go().see("Berths build-server-with-a-long-name")

    filled = ".board :is(.on, .yours, .stopped)"  # over which no line of the table is seen
    inside = f"""[...document.querySelectorAll('{filled}')].every((one) => {{
      const [own, cell] = [one, one.closest('td')].map((each) => each.getBoundingClientRect());
      return own.left >= cell.left + 1 && own.right <= cell.right; }})"""
    assert tab.eval(inside), "a line of the table is left between any two"


def test_the_reader_chooses_light_or_dark(tab: Tab, site_of: Site) -> None:
    site_of.data = answers()
    paper = "getComputedStyle(document.documentElement).backgroundColor"
    tab.theme("dark")
    tab.go().see("Second boat")
    dark = tab.eval(paper)
    assert down(tab, "Theme") == ["Dark"]

    tab.click("Light")
    light = tab.eval(paper)
    tab.again()

    assert dark != light == tab.eval(paper) == "rgb(255, 255, 255)", "the choice is remembered"
    assert down(tab, "Theme") == ["Light"]
    tab.click("Dark")
    assert tab.eval(paper) == dark


def test_the_page_brings_its_own_letters(tab: Tab, site_of: Site) -> None:
    """Asked of another site, every opening of the page would be told to it."""
    site_of.data = answers()

    tab.go("#/p/1").see("Booking")

    fonts = "document.fonts.ready.then((all) => [...all].map((one) => one.status))"
    assert tab.eval(fonts).count("loaded") >= 3
    asked = tab.eval("performance.getEntriesByType('resource').map((one) => one.name)")
    assert asked and all(name.startswith(tab.address) for name in asked)
