"""The lessons on the page: those of every project with how many there are, and the user
writing them, changing them and taking them out."""

from __future__ import annotations

from typing import Any

import pytest
from browser import Site, Tab
from invented import answers, lesson

SORT = lesson(
    "Sort the berths before you compare them.",
    **{"prevents": "tests that fail now and then", "tickets": [12, 31], "given": 14},
)
CLOCK = lesson("Ask the port's clock for the time.", whose="tester, coder")
SCAN = lesson("Keep the first scan of a page.", tickets=[3], given=1)


@pytest.fixture
def page(tab: Tab, site_of: Site) -> Tab:
    site_of.data = answers()
    site_of.data["lessons"] = {"projects": {"1": [SORT, CLOCK], "2": [SCAN]}}
    return tab


def rows(tab: Tab) -> Any:
    lines = "[...document.querySelectorAll('.lessons tbody tr')]"
    return tab.eval(f"{lines}.map((one) => one.innerText.replace(/\\s+/g, ' ').trim())")


def test_every_project_tells_its_lessons_and_how_many_there_are(page: Tab) -> None:
    page.go().see("Lessons 3")
    page.click("Lessons 3")

    page.see("Lock 3 lessons in 2 projects")
    page.see("harbor-bookings 2 lessons", "field-notes 1 lesson")
    assert rows(page) == [
        "Coder Sort the berths before you compare them. Prevents: tests that fail now and then"
        " #12, #31 1 Dec 14 tickets Change Remove",
        "Tester and coder Ask the port's clock for the time. Written by hand 1 Dec 0 tickets"
        " Change Remove",
        "Coder Keep the first scan of a page. #3 1 Dec 1 ticket Change Remove",
    ]
    sides = """[...document.querySelector('.lessons').rows].slice(0, 2).map((row) =>
      [...row.cells].map((one) => getComputedStyle(one).textAlign === 'right'))"""
    heads, cells = page.eval(sides)
    assert heads == cells, "each heading stands over what it names"


def test_the_lessons_of_the_projects_picked_and_of_one(page: Tab) -> None:
    page.go("#/lessons").see("Lessons 3", "3 lessons in 2 projects")

    page.click("field-notes")
    page.gone("harbor-bookings 2 lessons")
    page.see("Lessons 1", "Lock 1 lesson")
    assert "in 1 project" not in page.text
    page.click("field-notes", 1)
    page.see("Documentation")

    assert page.hash == "#/p/2/lessons" and len(rows(page)) == 1
    page.see("1 lesson Write a lesson")
    assert "Lessons 1 lesson" not in page.text


def test_a_lesson_leads_to_the_tickets_it_came_from(page: Tab) -> None:
    page.go("#/p/1/lessons").see("Sort the berths")

    page.click("#12")
    page.see("There is no p/1/ticket/12.")
    page.again()

    page.see("There is no p/1/ticket/12.")
    page.press("Escape")
    page.shut()
    assert page.hash == "#/p/1/lessons"


def test_the_user_writes_a_lesson(page: Tab, site_of: Site) -> None:
    page.go("#/p/1/lessons").see("Sort the berths")

    page.click("Write a lesson")
    page.see("one line of 40 words at most", "the tickets it came from.")
    page.choose("Who is given it", "The tester")
    page.write("What to do, or not to do", "Name the port in every scenario.")
    page.write("The kind of mistake it prevents", "vague tests")
    page.click("Add the lesson")

    assert site_of.asked() == [
        {
            **{"project": "1", "do": "learn", "lesson": "", "whose": "tester"},
            **{"text": "Name the port in every scenario.", "prevents": "vague tests"},
        }
    ]
    page.gone("Add the lesson")


def test_the_user_changes_a_lesson(page: Tab, site_of: Site) -> None:
    page.go("#/lessons").see("Sort the berths")

    page.click("Change “Sort the berths before you compare them.”")
    page.see("One that changes is a new lesson")
    assert page.value("Who is given it") == "coder"
    assert page.value("The kind of mistake it prevents") == "tests that fail now and then"
    page.write("What to do, or not to do", "Sort the berths by name first.")
    page.click("Save the lesson")

    assert site_of.asked() == [
        {
            **{"project": "1", "do": "learn", "lesson": SORT["lesson"], "whose": "coder"},
            "text": "Sort the berths by name first.",
            "prevents": "tests that fail now and then",
        }
    ]


def test_a_lesson_that_changed_is_shown_where_it_now_stands(page: Tab, site_of: Site) -> None:
    kept = [lesson(f"Lesson number {n}.") for n in range(40)]
    site_of.data["lessons"] = {"projects": {"1": kept}}
    anew = {"lessons": {"projects": {"1": [lesson("Another."), *kept[:38], kept[39]]}}}
    site_of.does = lambda order: site_of.data.update(anew)  # the one just written comes first
    page.go("#/p/1/lessons").see("Lesson number 38.")

    page.click("Change “Lesson number 38.”")
    page.write("What to do, or not to do", "Another.")
    page.click("Save the lesson")
    page.gone("Save the lesson")

    assert page.focus == "Change “Another.”"
    assert page.eval("document.activeElement.getBoundingClientRect().top") > 0


def test_the_whole_form_of_a_lesson_is_in_sight_on_a_laptop(page: Tab, site_of: Site) -> None:
    many = [lesson(f"Lesson number {n}.") for n in range(14)]
    site_of.data["lessons"] = {"projects": {"1": many, "2": []}}
    page.resize(1366, 650)

    page.go("#/p/1/lessons").click("Change “Lesson number 9.”")
    page.see("Save the lesson")

    form = "document.activeElement.closest('form').getBoundingClientRect()"
    bar = "document.getElementById('bar').getBoundingClientRect().bottom"
    page.wait(f"{form}.bottom <= innerHeight && {form}.top >= {bar}", "the whole of it")


def test_a_lesson_is_taken_out_once_the_user_is_sure(page: Tab, site_of: Site) -> None:
    page.go("#/p/1/lessons").see("Sort the berths")

    page.click("Remove “Sort the berths before you compare them.”")
    page.see("No agent is given it from now on.")
    page.click("Keep it")
    page.gone("No agent is given it from now on.")
    assert site_of.orders == []

    page.click("Remove “Sort the berths before you compare them.”")
    page.click("Remove the lesson")
    assert site_of.asked() == [{"project": "1", "do": "unlearn", "lesson": SORT["lesson"]}]


def test_enter_pressed_twice_takes_no_lesson_out(page: Tab, site_of: Site) -> None:
    page.go("#/p/1/lessons").see("Sort the berths")
    page.eval(f"{page.pressable('Remove “Sort the berths before you compare them.”')}.focus()")

    page.press("Enter")
    page.see("No agent is given it from now on.")
    page.press("Enter")

    page.gone("No agent is given it from now on.")
    assert site_of.orders == []


def test_a_project_with_no_lesson_says_so(page: Tab, site_of: Site) -> None:
    site_of.data["lessons"] = {"projects": {"1": [SORT], "2": []}}

    page.go("#/p/2/lessons").see("This project keeps no lesson yet.")

    assert page.has("Write a lesson")


@pytest.mark.parametrize("width", [390, 720, 1440])
def test_the_lessons_fit_the_window(page: Tab, width: int) -> None:
    page.resize(width)
    page.go("#/lessons").see("Sort the berths")
    page.click("Write a lesson for field-notes")
    page.see("Add the lesson")

    wide = "document.documentElement.scrollWidth - document.documentElement.clientWidth"
    assert page.eval(wide) <= 0
