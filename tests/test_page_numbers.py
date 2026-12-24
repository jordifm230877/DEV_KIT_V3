"""What was merged and spent, on the page: each period beside those before it, only of the
projects that are shown."""

from __future__ import annotations

import pytest
from browser import Site, Tab
from invented import ago, answers

LAST = 5  # the days before today that the invented numbers reach


@pytest.fixture
def page(tab: Tab, site_of: Site) -> Tab:
    site_of.data = answers()
    site_of.data["numbers"] = {
        "projects": {
            "1": [[ago(LAST), 4, 1_000, 10], [ago(1), 2, 500, 5], [ago(0), 3, 1_500_000, 6_000]],
            "2": [[ago(0), 1, 500_000, 1_000]],
        }
    }
    return tab


def line(tab: Tab, n: int = 0) -> str:
    """What the line of a period says: 0 is the day's, 3 the year's."""
    lines = "document.querySelectorAll('.numbers tbody tr')"
    return str(tab.eval(f"{lines}[{n}].innerText.replace(/\\s+/g, ' ').trim()"))


def test_the_numbers_of_all_projects_are_added_up(page: Tab) -> None:
    page.go().see("Merged and spent", "PRs merged", "Tokens in", "Tokens out")

    assert line(page) == "Today 4 2M 7k"


def test_they_follow_the_projects_that_are_shown(page: Tab) -> None:
    page.go().see("Merged and spent")

    page.click("field-notes")
    page.see("Today 1 500k 1k")
    page.click("field-notes", 1)

    page.see("Documentation", "Today 1 500k 1k")


def test_a_period_before_is_read_by_pointing_at_it(page: Tab) -> None:
    page.go("#/p/1").see("Today 3 1.5M 6k")
    slots = "document.querySelectorAll('.numbers tbody tr')[0].querySelectorAll('.strip')[0]"
    assert page.eval(f"{slots}.children.length") == LAST + 1

    page.mouse("mouseMoved", *page.middle(f"{slots}.children[{LAST - 1}]"))
    page.see("Yesterday 2 500 5")
    page.mouse("mouseMoved", *page.middle(f"{slots}.children[0]"))
    page.see("4 1k 10")
    page.mouse("mouseMoved", 5, 5)

    page.see("Today 3 1.5M 6k")


def test_a_period_before_is_read_with_the_keyboard(page: Tab) -> None:
    page.go("#/p/1").see("Today 3 1.5M 6k")
    slider = "document.querySelector('.numbers [role=slider]')"
    page.eval(f"{slider}.focus()")

    page.press("ArrowLeft")
    page.see("Yesterday 2 500 5")
    assert page.eval(f"{slider}.getAttribute('aria-valuetext')") == (
        "Yesterday: 2 merged, 500 tokens in, 5 out"
    )
    page.press("Home")
    page.see("4 1k 10")
    page.press("ArrowLeft")
    page.see("4 1k 10")
    page.press("End")

    page.see("Today 3 1.5M 6k")


def test_a_zone_the_server_does_not_know_is_said(page: Tab, site_of: Site) -> None:
    del site_of.data["numbers"]

    page.go().see("There is no numbers.", "Second boat on one booking")
