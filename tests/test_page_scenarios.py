"""The behaviour tests of a ticket on the page: read scenario by scenario and, while they wait for
the user's approval, written, changed, removed and put back. The page sends each file whole."""

from __future__ import annotations

from typing import Any

import pytest
from browser import Site, Tab
from invented import BOATS, LEAVING, SECOND, answers, feature, whole

NAME = "features/boat.feature"
SCENARIOS = [
    "A tender shares the berth",
    "The price follows the berths",
    "Cancelling frees both berths",
]


@pytest.fixture
def paper(tab: Tab, site_of: Site) -> Tab:
    site_of.data = answers()
    site_of.data["p/1/ticket/251"] = whole(SECOND, "Booking", tests=[feature(BOATS)])
    site_of.data["p/1/ticket/252"] = whole(LEAVING, "Booking")
    return tab


def test_the_behaviour_tests_are_read_scenario_by_scenario(paper: Tab) -> None:
    paper.go("#/p/1/ticket/251").see("A second boat on the same booking", "3 scenarios")

    names = "[...document.querySelectorAll('.scenario h5')].map((one) => one.lastChild.data)"
    assert paper.eval(names) == SCENARIOS
    paper.see("Before each scenario Given berth A12 is free")
    paper.see("Rule Every boat has a place it fits")
    cells = "[...document.querySelectorAll('.examples :is(th, td)')].map((one) => one.innerText)"
    assert paper.eval(cells) == ["length", "price", "3", "96"]


def test_the_user_approves_them(paper: Tab, site_of: Site) -> None:
    paper.go("#/p/1/ticket/251").see("Approve the behaviour tests")

    paper.click("Approve the behaviour tests")
    paper.see("as you say")

    assert site_of.orders == [{"project": "1", "do": "approve", "ticket": 251, "note": ""}]


def test_the_user_writes_a_scenario(paper: Tab, site_of: Site) -> None:
    paper.go("#/p/1/ticket/251").see("3 scenarios")

    paper.click("Write a scenario under this rule", 1)
    mine = "Scenario: A refund for both\n  When she cancels\n  Then both are paid back"
    paper.write("Your scenario, in Gherkin", mine)
    paper.click("Add the scenario")

    (order,) = site_of.asked()
    added = "".join(f"    {line}\n" for line in mine.split("\n"))
    assert order == {
        **{"project": "1", "do": "scenario", "ticket": 251, "file": NAME, "did": "written"},
        **{"title": "A refund for both", "was": BOATS, "text": f"{BOATS}\n{added}"},
    }


@pytest.mark.parametrize(
    ("words", "why"),
    [
        ("When she cancels", "Begin with “Scenario:”"),
        ("Scenario:\n  Then it ends", "Give the scenario a name"),
        ("Scenario: It ends\n  When she cancels", "a line that begins with “Then”"),
        ("Scenario: It ends\n  Then it ends\n  Thus it ends", "“Thus it ends”"),
        ("Scenario: One\n  Then it ends\nScenario: Two\n  Then it ends", "one scenario at a time"),
        (f"Scenario: {SCENARIOS[0]}\n  Then it ends", "a scenario of that name"),
        ("Scenario Outline: It ends\n  Then it <ends>", "needs its “Examples:” table"),
        ('Scenario: It ends\n  Then it says\n    """\n    all', "A quoted text has no end"),
    ],
)
def test_what_is_no_scenario_is_not_sent(paper: Tab, site_of: Site, words: str, why: str) -> None:
    paper.go("#/p/1/ticket/251").see("3 scenarios")
    paper.click("Write a scenario")

    paper.write("Your scenario, in Gherkin", words)
    paper.click("Add the scenario")

    paper.see(why)
    assert site_of.orders == []


def test_the_user_changes_a_scenario(paper: Tab, site_of: Site) -> None:
    paper.go("#/p/1/ticket/251").see("3 scenarios")

    paper.click("Change “A tender shares the berth”")
    now = paper.value("The scenario, in Gherkin")
    assert now.startswith("Scenario: A tender shares the berth\n  Given Mara")
    paper.write("The scenario, in Gherkin", now.replace("A tender", "Her tender"))
    paper.click("Save the scenario")

    (order,) = site_of.asked()
    assert order == {
        **{"project": "1", "do": "scenario", "ticket": 251, "file": NAME, "did": "changed"},
        **{"title": SCENARIOS[0], "name": "Her tender shares the berth"},
        **{"was": BOATS, "text": BOATS.replace("A tender shares", "Her tender shares")},
    }


def test_a_scenario_saved_meanwhile_in_another_window_is_not_written_over(
    paper: Tab, site_of: Site
) -> None:
    paper.go("#/p/1/ticket/251").click("Change “A tender shares the berth”")
    words = paper.value("The scenario, in Gherkin")
    other = BOATS.replace("both are on berth A12", "both are on berth A14")
    marks = {SCENARIOS[0]: {"did": "changed", "was": SCENARIOS[0]}}
    site_of.data["p/1/ticket/251"]["tests"] = [feature(other, BOATS, **marks)]
    paper.look()
    paper.see("Changed by you")

    paper.write("The scenario, in Gherkin", f"{words}\n  And both are paid")
    paper.click("Save the scenario")

    paper.see("Somebody changed it since you began. Cancel to see what it says now.")
    assert site_of.orders == []
    paper.click("Cancel")
    paper.see("both are on berth A14")


def test_the_name_a_scenario_had_stays_its_own(paper: Tab, site_of: Site) -> None:
    """Given to another, the one named anew could not be told as removed: the agents were told
    nothing of it, and it came back."""
    marks: dict[str, Any] = {"Her tender shares the berth": {"did": "changed", "was": SCENARIOS[0]}}
    renamed = feature(BOATS.replace("A tender", "Her tender"), BOATS, **marks)
    site_of.data["p/1/ticket/251"] = whole(SECOND, "Booking", tests=[renamed])
    paper.go("#/p/1/ticket/251").see("3 scenarios")

    paper.click("Write a scenario")
    paper.write("Your scenario, in Gherkin", f"Scenario: {SCENARIOS[0]}\n  Then it ends")
    paper.click("Add the scenario")
    paper.see("Give this one another")
    assert site_of.orders == []

    paper.click("Change “Her tender shares the berth”")
    now = paper.value("The scenario, in Gherkin")
    paper.write("The scenario, in Gherkin", now.replace("Her tender", "A tender"))
    paper.click("Save the scenario")
    (order,) = site_of.asked()
    assert (order["name"], order["text"]) == (SCENARIOS[0], BOATS)


def test_the_reader_goes_on_from_the_scenario_that_changed(paper: Tab, site_of: Site) -> None:
    text = BOATS.replace("A tender", "Her tender")
    marks: dict[str, Any] = {"Her tender shares the berth": {"did": "changed", "was": SCENARIOS[0]}}
    shown = whole(SECOND, "Booking", tests=[feature(text, BOATS, **marks)])
    site_of.does = lambda order: site_of.data.update({"p/1/ticket/251": shown})
    paper.go("#/p/1/ticket/251").see("3 scenarios")

    paper.click("Change “A tender shares the berth”")
    now = paper.value("The scenario, in Gherkin")
    paper.write("The scenario, in Gherkin", now.replace("A tender", "Her tender"))
    paper.click("Save the scenario")
    paper.gone("Save the scenario")
    assert paper.focus == "Change “Her tender shares the berth”"

    text = "\n".join([*text.split("\n")[:-5], ""])  # all but that scenario, its last
    marks[SCENARIOS[2]] = {"did": "removed", "was": SCENARIOS[2], "why": "By hand."}
    shown = whole(SECOND, "Booking", tests=[feature(text, BOATS, **marks)])
    paper.click("Remove “Cancelling frees both berths”")
    paper.write("Why do you remove it?", "By hand.")
    paper.click("Remove the scenario")
    paper.see("Removed by you: By hand.")
    assert paper.focus == "Put back “Cancelling frees both berths”"

    shown = whole(SECOND, "Booking", tests=[feature(BOATS)])
    paper.click("Put back “Cancelling frees both berths”")
    paper.gone("Removed by you")
    assert paper.focus == "Remove “Cancelling frees both berths”"


def test_the_box_that_asks_why_is_in_sight_in_a_low_window(paper: Tab, site_of: Site) -> None:
    """The scenario is taller than the window, and was brought in sight without it."""
    steps = "".join(f"      And the skipper of boat {n} is told\n" for n in range(15))
    text = BOATS.replace("      Then both berths are free\n", steps)
    site_of.data["p/1/ticket/251"] = whole(SECOND, "Booking", tests=[feature(text)])
    paper.resize(683, 325)  # a laptop's at twice the size
    paper.go("#/p/1/ticket/251").see("3 scenarios")

    paper.click("Remove “Cancelling frees both berths”")

    box = f"{paper.box('Why do you remove it?')}.getBoundingClientRect()"
    paper.wait(f"{box}.top >= 0 && {box}.bottom <= innerHeight", "the box in the window")


def test_the_user_removes_a_scenario_and_says_why(paper: Tab, site_of: Site) -> None:
    paper.go("#/p/1/ticket/251").see("3 scenarios")

    paper.click("Remove “Cancelling frees both berths”")
    paper.click("Remove the scenario")
    paper.see("Say why, so that no agent writes it again.")
    paper.write("Why do you remove it?", "The port frees them by hand.")
    paper.click("Remove the scenario")

    (order,) = site_of.asked()
    assert order["did"] == "removed" and order["title"] == SCENARIOS[2]
    assert order["why"] == "The port frees them by hand."
    assert order["text"] == BOATS[: BOATS.index("    Scenario: Cancelling")].rstrip() + "\n"


def without(title: str) -> dict[str, Any]:
    """The ticket after the user removed one of its scenarios."""
    start = BOATS.index("    Scenario: Cancelling")
    marks = {title: {"did": "removed", "was": title, "why": "The port frees them by hand."}}
    left = BOATS[:start].rstrip() + "\n"
    return whole(SECOND, "Booking", tests=[feature(left, BOATS, **marks)])


def test_a_removed_scenario_stays_in_sight_and_is_put_back(paper: Tab, site_of: Site) -> None:
    site_of.data["p/1/ticket/251"] = without(SCENARIOS[2])
    paper.go("#/p/1/ticket/251").see("2 scenarios", "Removed by you: The port frees them by hand.")
    paper.see("Cancelling frees both berths")

    paper.click("Put back “Cancelling frees both berths”")

    (order,) = site_of.asked()
    assert order == {
        **{"project": "1", "do": "scenario", "ticket": 251, "file": NAME, "did": "put back"},
        **{"title": SCENARIOS[2], "was": without(SCENARIOS[2])["tests"][0]["text"], "text": BOATS},
    }


def test_a_scenario_is_put_back_once_however_often_it_is_pressed(paper: Tab, site_of: Site) -> None:
    paper.slow(200)
    site_of.data["p/1/ticket/251"] = without(SCENARIOS[2])
    back = whole(SECOND, "Booking", tests=[feature(BOATS)])
    site_of.does = lambda order: site_of.data.update({"p/1/ticket/251": back})
    paper.go("#/p/1/ticket/251").see("2 scenarios")
    x, y = paper.middle("document.querySelector('.scenario.gone button')")

    for _ in range(5):
        paper.press_at(x, y)

    paper.see("3 scenarios")
    assert [order["did"] for order in site_of.orders] == ["put back"]
    assert "meanwhile" not in paper.text


FOUR = """Feature: A
  Scenario: One
    Then it is 1

  Scenario: Two
    Then it is 2

  Scenario: Three
    Then it is 3
  Scenario: Four
    Then it is 4
"""


def out_of_four(*removed: str, named: str = "") -> dict[str, Any]:
    """The ticket after the user removed some of those scenarios, and named the first anew."""
    marks = {title: {"did": "removed", "was": title, "why": "No."} for title in removed}
    text = FOUR
    for number, title in enumerate(["One", "Two", "Three", "Four"], 1):
        if title in removed:
            text = text.replace(f"  Scenario: {title}\n    Then it is {number}\n", "")
    text = text.replace("\n\n\n", "\n\n").replace("Feature: A\n\n", "Feature: A\n")
    if named:
        marks = {named: {"did": "changed", "was": "One", "why": ""}} | marks
        text = text.replace("Scenario: One", f"Scenario: {named}")
    return whole(SECOND, "Booking", tests=[feature(text, FOUR, **marks)])


TITLES = """[...document.querySelectorAll('.scenario h5')].map((one) =>
  one.innerText.replace(/\\s+/g, ' '))"""


def test_removed_scenarios_are_shown_where_they_were(paper: Tab, site_of: Site) -> None:
    site_of.data["p/1/ticket/251"] = out_of_four("Two", "Three", named="First")
    paper.go("#/p/1/ticket/251").see("2 scenarios")
    assert paper.eval(TITLES) == ["1 First", "– Two", "– Three", "2 Four"]

    site_of.data["p/1/ticket/251"] = out_of_four("One", "Four")
    paper.look()
    paper.see("Removed by you: No. Then it is 4")
    assert paper.eval(TITLES) == ["– One", "1 Two", "2 Three", "– Four"]


@pytest.mark.parametrize("title", ["One", "Two", "Three", "Four"])
def test_a_scenario_goes_back_to_where_it_was(paper: Tab, site_of: Site, title: str) -> None:
    site_of.data["p/1/ticket/251"] = out_of_four("Two", title)
    paper.go("#/p/1/ticket/251").click(f"Put back “{title}”")

    (order,) = site_of.asked()

    said = FOUR if title == "Two" else out_of_four("Two")["tests"][0]["text"]
    assert order["text"].replace("\n\n", "\n") == said.replace("\n\n", "\n")


def test_a_scenario_that_cannot_be_put_back_says_why(paper: Tab, site_of: Site) -> None:
    site_of.data["p/1/ticket/251"] = without(SCENARIOS[2])
    site_of.refuses = "these tests changed meanwhile"
    paper.go("#/p/1/ticket/251").click("Put back “Cancelling frees both berths”")

    paper.see("These tests changed meanwhile")


def test_with_one_scenario_left_there_are_behaviour_tests(paper: Tab, site_of: Site) -> None:
    site_of.data["p/1/ticket/251"] = out_of_four("One", "Two", "Four")
    paper.go("#/p/1/ticket/251").see("1 scenario ")

    paper.click("Approve the behaviour tests")

    paper.see("as you say")
    assert "No scenario is left" not in paper.text


def test_a_scenario_is_written_after_the_others_of_its_rule(paper: Tab, site_of: Site) -> None:
    paper.go("#/p/1/ticket/251").see("3 scenarios")
    assert not paper.has("Write a scenario") or paper.eval(
        f"{paper.pressable('Write a scenario')}.innerText"
    ).endswith("under this rule"), "nothing in this file is under no rule"

    paper.click("Write a scenario under this rule")
    paper.write("Your scenario, in Gherkin", "Scenario: Mine\n  Then it is mine")
    paper.click("Add the scenario")

    (order,) = site_of.asked()
    mine = "    Scenario: Mine\n      Then it is mine\n"
    second = "  Rule: One booking is cancelled as one"
    assert order["text"] == BOATS.replace(second, f"{mine}\n{second}")


def test_what_is_under_no_rule_is_shown_beside_the_rules(paper: Tab, site_of: Site) -> None:
    alone = "  Scenario: Alone\n    Then it is alone\n\n"
    text = BOATS.replace("  Rule: Every", f"{alone}  Rule: Every")
    site_of.data["p/1/ticket/251"] = whole(SECOND, "Booking", tests=[feature(text)])

    paper.go("#/p/1/ticket/251").see("4 scenarios")

    offers = "[...document.querySelectorAll('.write')].map((one) => one.innerText)"
    under = "Write a scenario under this rule"
    assert paper.eval(offers) == ["Write a scenario", under, under]
    assert paper.eval(TITLES)[0] == "1 Alone"


def test_a_rule_with_nothing_in_it_is_the_one_place_to_write(paper: Tab, site_of: Site) -> None:
    text = "Feature: A\n\n  Rule: Every boat fits\n"
    site_of.data["p/1/ticket/251"] = whole(SECOND, "Booking", tests=[feature(text)])

    paper.go("#/p/1/ticket/251").see("Every boat fits")

    offers = "[...document.querySelectorAll('.write')].map((one) => one.innerText)"
    assert paper.eval(offers) == ["Write a scenario under this rule"]


def test_the_tables_of_a_scenario_are_told_apart(paper: Tab, site_of: Site) -> None:
    rows = "      | a | b |\n      | 1 | 2 |\n"
    text = f"Feature: A\n  Scenario: One\n    Given\n{rows}    Then\n{rows}"
    odd = f"  Scenario: Two\n{rows}"  # an agent writes what it likes
    site_of.data["p/1/ticket/251"] = whole(SECOND, "Booking", tests=[feature(text + odd)])

    paper.go("#/p/1/ticket/251").see("2 scenarios")

    cells = """[...document.querySelectorAll('.examples')].map((one) =>
      [...one.querySelectorAll('tr')].map((row) => [...row.cells].map((cell) =>
        [cell.tagName, cell.innerText])))"""
    table = [[["TH", "a"], ["TH", "b"]], [["TD", "1"], ["TD", "2"]]]
    assert paper.eval(cells) == [table, table, table]


@pytest.mark.parametrize(
    ("about", "says"),
    [
        ({"behaviour": False}, "This ticket has none."),
        ({"steps": ["audit", "done"]}, "This ticket has none."),
        ({"step": "specify", "kind": "queued"}, "Not written yet."),
        ({"step": "proposed", "kind": "proposed"}, "Not written yet."),
        ({"step": "done", "kind": "done"}, "None were kept with this ticket."),
    ],
)
def test_a_ticket_without_behaviour_tests_says_why(
    paper: Tab, site_of: Site, about: dict[str, Any], says: str
) -> None:
    site_of.data["p/1/ticket/252"] |= about

    paper.go("#/p/1/ticket/252").see(says)


def test_ones_own_scenario_is_marked_and_goes_without_a_reason(paper: Tab, site_of: Site) -> None:
    mine = "    Scenario: Mine\n      Then it is mine\n"
    marks = {"Mine": {"did": "written", "was": "", "why": ""}}
    site_of.data["p/1/ticket/251"] = whole(
        SECOND, "Booking", tests=[feature(f"{BOATS}\n{mine}", BOATS, **marks)]
    )
    paper.go("#/p/1/ticket/251").see("4 scenarios", "Written by you")

    paper.click("Remove “Mine”")
    paper.see("nobody is told that it was here")
    paper.click("Remove the scenario")

    (order,) = site_of.asked()
    assert order["did"] == "removed" and order["text"] == BOATS and order["why"] == ""


def test_with_no_scenario_left_the_approval_asks_twice(paper: Tab, site_of: Site) -> None:
    one = "Feature: A\n  Scenario: Only\n    Then it is\n"
    marks = {"Only": {"did": "removed", "was": "Only", "why": "no"}}
    site_of.data["p/1/ticket/251"] = whole(SECOND, "Booking", tests=[feature("", one, **marks)])
    paper.go("#/p/1/ticket/251").see("No scenario is left")

    paper.click("Approve without behaviour tests")
    paper.see("it would be coded without behaviour tests")
    assert site_of.orders == []
    paper.click("Approve without behaviour tests")
    paper.see("as you say")

    assert [order["do"] for order in site_of.asked()] == ["approve"]


@pytest.mark.parametrize("does", ["puts it back", "writes one"])
def test_with_no_scenario_left_the_file_is_still_one(paper: Tab, site_of: Site, does: str) -> None:
    one = "Feature: A\n  Scenario: Only\n    Then it is\n"
    marks = {"Only": {"did": "removed", "was": "Only", "why": "no"}}
    site_of.data["p/1/ticket/251"] = whole(SECOND, "Booking", tests=[feature("", one, **marks)])
    paper.go("#/p/1/ticket/251").see("No scenario is left")

    if does == "puts it back":
        paper.click("Put back “Only”")
    else:
        paper.click("Write a scenario")
        paper.write("Your scenario, in Gherkin", "Scenario: Other\n  Then it is not")
        paper.click("Add the scenario")

    (order,) = site_of.asked()
    other = "Feature: A\n\n  Scenario: Other\n    Then it is not\n"
    assert order["text"] == (one if does == "puts it back" else other)


def test_a_half_written_scenario_stops_the_approval(paper: Tab, site_of: Site) -> None:
    paper.go("#/p/1/ticket/251").see("3 scenarios")
    paper.click("Change “A tender shares the berth”")
    paper.write("The scenario, in Gherkin", "Scenario: Half")

    paper.click("Approve the behaviour tests")

    paper.see("The scenario “A tender shares the berth” has changes you have not saved.")
    assert site_of.orders == []
    assert paper.eval("document.activeElement === " + paper.box("The scenario, in Gherkin"))


def test_a_scenario_being_written_outlives_the_approval(paper: Tab, site_of: Site) -> None:
    """Approved in another window, the words went from under the reader who was writing them."""
    paper.go("#/p/1/ticket/251").click("Write a scenario")
    paper.write("Your scenario, in Gherkin", "Scenario: It ends\n  Then it ends")

    over = {"step": "code", "kind": "queued"}
    site_of.data["p/1/ticket/251"] = whole(SECOND | over, "Booking", tests=[feature(BOATS)])
    paper.look()
    paper.see("Approved: what it asks for no longer changes")

    assert paper.value("Your scenario, in Gherkin").startswith("Scenario: It ends")
    assert not paper.has("Write a scenario under this rule")


def test_what_was_written_of_a_scenario_that_is_gone_stops_nothing(
    paper: Tab, site_of: Site
) -> None:
    paper.go("#/p/1/ticket/251").see("3 scenarios")
    paper.click("Change “A tender shares the berth”")
    paper.write("The scenario, in Gherkin", "Scenario: Half")

    text = BOATS.replace("A tender", "Her tender")  # renamed in another window meanwhile
    marks = {"Her tender shares the berth": {"did": "changed", "was": SCENARIOS[0], "why": ""}}
    ticket = whole(SECOND, "Booking", tests=[feature(text, BOATS, **marks)])
    site_of.data["p/1/ticket/251"] = ticket
    paper.look()
    paper.see("Her tender shares the berth", "Changed by you")
    assert paper.eval("document.querySelector('.index [title]')") is None  # nothing is unsaved
    paper.click("Approve the behaviour tests")
    paper.see("as you say")

    assert [order["do"] for order in site_of.asked()] == ["approve"]


def test_scenarios_that_share_a_name_are_only_read(paper: Tab, site_of: Site) -> None:
    text = BOATS.replace("Cancelling frees both berths", SCENARIOS[0])
    site_of.data["p/1/ticket/251"]["tests"] = [feature(text)]

    paper.go("#/p/1/ticket/251").see("3 scenarios")
    paper.see("Another has this name too: send them back to have them told apart.")

    assert paper.has(f"Change “{SCENARIOS[1]}”")
    assert not paper.has(f"Change “{SCENARIOS[0]}”") and not paper.has(f"Remove “{SCENARIOS[0]}”")

    over = {"step": "code", "kind": "queued"}
    site_of.data["p/1/ticket/251"] = whole(SECOND | over, "Booking", tests=[feature(text)])
    paper.look()
    paper.see("Approved: what it asks for no longer changes")
    assert "Another has this name too" not in paper.text, "nobody can change them any more"


def test_tests_the_page_cannot_tell_apart_are_shown_as_they_were_written(
    paper: Tab, site_of: Site
) -> None:
    text = "# language: ca\nCaracterística: Barques\n  Escenari: Dues\n    Aleshores hi caben\n"
    site_of.data["p/1/ticket/251"]["tests"] = [feature(text)]

    paper.go("#/p/1/ticket/251").see("Característica: Barques Escenari: Dues Aleshores hi caben")

    assert "No scenario is left" not in paper.text and not paper.has("Write a scenario")
    paper.click("Approve the behaviour tests")
    paper.see("as you say")
    assert [order["do"] for order in site_of.orders] == ["approve"]


def test_a_file_that_says_nothing_is_no_behaviour_test(paper: Tab, site_of: Site) -> None:
    site_of.data["p/1/ticket/251"]["tests"] = [feature("\n")]

    paper.go("#/p/1/ticket/251").see("No scenario is left")

    assert paper.has("Approve without behaviour tests")


def test_what_is_marked_for_all_the_scenarios_is_shown(paper: Tab, site_of: Site) -> None:
    text = "# For the port\n@skip @manual\n" + BOATS.replace("  Rule: Ev", "  @wip\n  Rule: Ev")
    text = text.replace("  Background:", "  # Always so\n  Background:")
    site_of.data["p/1/ticket/251"]["tests"] = [feature(text)]

    paper.go("#/p/1/ticket/251")

    paper.see("# For the port", "@skip @manual", "@wip", "# Always so")


def test_a_text_in_quotes_keeps_its_blank_lines(paper: Tab, site_of: Site) -> None:
    letter = ['"""', "Dear skipper,", "", "your berth is free.", '"""']
    quoted = "".join(f"      {line}".rstrip() + "\n" for line in letter)
    text = BOATS.replace("berth A12 is free\n", f"the letter\n{quoted}")
    text = text.replace("her tender\n", f"her tender\n{quoted}")
    site_of.data["p/1/ticket/251"] = whole(SECOND, "Booking", tests=[feature(text)])

    paper.go("#/p/1/ticket/251").see("3 scenarios")

    lines = """[...document.querySelectorAll('.feature pre')].map((one) =>
      [one.innerText, one.offsetHeight, one.nextSibling?.offsetTop - one.offsetTop])"""
    drawn = paper.eval(lines)
    assert [words.strip() for words, _, _ in drawn] == [*letter, *letter]
    apart = {tall for _, tall, _ in drawn} | {to_next for _, _, to_next in drawn if to_next}
    assert len(apart) == 1, "each line as tall as the others, and right under the one before"


def test_the_name_of_some_examples_stands_beside_the_word(paper: Tab, site_of: Site) -> None:
    text = BOATS.replace("Examples:", "Examples: small boats")
    site_of.data["p/1/ticket/251"] = whole(SECOND, "Booking", tests=[feature(text)])
    paper.go("#/p/1/ticket/251").see("small boats")

    word, name = paper.eval("""(() => {
      const line = [...document.querySelectorAll('.step')].find((one) =>
        one.innerText.startsWith('Examples'));
      const edges = [...line.children].map((one) => {
        const range = document.createRange();
        range.selectNodeContents(one);
        return range.getBoundingClientRect();
      });
      return [edges[0].right, edges[1].left];
    })()""")

    assert name - word > 4


def test_once_approved_the_tests_are_only_read(paper: Tab, site_of: Site) -> None:
    site_of.data["p/1/ticket/252"]["tests"] = [feature(BOATS)]

    paper.go("#/p/1/ticket/252").see("3 scenarios")

    assert not any(paper.has(words) for words in ("Change", "Remove", "Write a scenario"))
