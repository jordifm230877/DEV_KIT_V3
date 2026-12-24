"""What was merged and spent, on the page: each period beside those before it, only of the
projects that are shown."""

from __future__ import annotations

from datetime import date, timedelta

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


def bars(tab: Tab, says: str, row: int = 0) -> list[object]:
    """Something of each period that a row of bars of the days has, None where it has no bar."""
    slots = f"document.querySelectorAll('.numbers tbody tr:first-child .strip')[{row}].children"
    return list(tab.eval(f"[...{slots}].map((slot) => slot.firstChild && {says})"))


HEIGHT = "Math.round(100 * slot.firstChild.getClientRects()[0].height / slot.clientHeight)"
COLOUR = "getComputedStyle(slot.firstChild).backgroundColor"


def test_the_numbers_of_all_projects_are_added_up(page: Tab) -> None:
    page.go().see("Merged and spent", "PRs merged", "Tokens in", "Tokens out")

    assert line(page) == "Today 4 2M 7k"


def test_the_numbers_leave_room_for_who_is_at_work(page: Tab, site_of: Site) -> None:
    """In the narrowest window that has the two side by side, with figures of a real month."""
    site_of.data["numbers"] = {
        "projects": {"1": [[ago(n), 1226, 136_000_000, 106_000_000] for n in range(40)]}
    }
    page.resize(1200)
    page.go().see("Merged and spent")

    left = "document.querySelector('.now').getBoundingClientRect().left"
    right = "document.querySelector('.numbers table').getBoundingClientRect().right"
    assert page.eval(f"{left} - {right}") >= 20


def test_a_week_a_month_and_a_year_count_from_their_first_day(page: Tab, site_of: Site) -> None:
    today = date.today()
    begins = [
        today - timedelta(today.weekday()),
        today.replace(day=1),
        today.replace(month=1, day=1),
    ]
    merged = {today: 1}
    for first, some in zip(begins, (10, 100, 1000), strict=True):
        for day, more in ((first, some), (first - timedelta(1), 4 * some)):
            merged[day] = merged.get(day, 0) + more
    days = [[f"{day}", some, 0, 0] for day, some in merged.items()]
    site_of.data["numbers"] = {"projects": {"1": days}}

    page.go("#/p/1").see("Merged and spent")

    sums = [sum(n for day, n in merged.items() if day >= first) for first in begins]
    names = ("This week", "This month", "This year")
    said = [line(page, n).split(" 0 ")[0] for n in (1, 2, 3)]
    assert said == [f"{name} {n}" for name, n in zip(names, sums, strict=True)]


def test_they_follow_the_projects_that_are_shown(page: Tab) -> None:
    page.go().see("Merged and spent")

    page.click("field-notes")
    page.see("Today 1 500k 1k")
    page.click("field-notes", 1)

    page.see("Documentation", "Today 1 500k 1k")


def test_each_row_of_bars_draws_its_own_figures_to_its_own_scale(page: Tab, site_of: Site) -> None:
    days = [[ago(5), 4, 1_000, 10], [ago(3), 1, 0, 0], [ago(0), 2, 1_500_000, 6_000]]
    site_of.data["numbers"] = {"projects": {"1": days}}

    page.go("#/p/1").see("Today 2 1.5M 6k")

    assert bars(page, HEIGHT) == [100, None, 25, None, None, 50]
    least, *_, most = bars(page, HEIGHT, row=1)
    assert most == 100 and least, "a little is seen beside a lot"


def test_as_many_periods_are_drawn_as_the_window_has_room_for(page: Tab, site_of: Site) -> None:
    site_of.data["numbers"] = {"projects": {"1": [[ago(40), 1, 1, 1]]}}
    page.go("#/p/1").see("Merged and spent")
    wide = len(bars(page, HEIGHT))

    page.resize(390, 844)
    page.again()

    assert (wide, len(bars(page, HEIGHT))) == (14, 9)


def test_a_period_before_is_read_by_pointing_at_it(page: Tab) -> None:
    page.go("#/p/1").see("Today 3 1.5M 6k")
    slots = "document.querySelectorAll('.numbers tbody tr')[0].querySelectorAll('.strip')[0]"
    assert page.eval(f"{slots}.children.length") == LAST + 1

    page.mouse("mouseMoved", *page.middle(f"{slots}.children[{LAST - 1}]"))
    page.see("Yesterday 2 500 5")
    ink = page.eval("getComputedStyle(document.querySelector('.numbers h2')).color")
    for row in (0, 1):
        first, *_, yesterday, today = bars(page, COLOUR, row)
        assert first == today != yesterday == ink, "the bar that is read stands out"
    page.mouse("mouseMoved", *page.middle(f"{slots}.children[0]"))
    page.see("4 1k 10")
    page.mouse("mouseMoved", 5, 5)

    page.see("Today 3 1.5M 6k")


def test_a_period_before_is_read_with_a_finger(page: Tab) -> None:
    page.go("#/p/1").see("Today 3 1.5M 6k")
    x, y = page.middle("document.querySelector('.numbers .strip')")

    page.touch("touchStart", x, y)
    page.touch("touchMove", x - 200, y)
    page.see("4 1k 10")
    page.touch("touchMove", x + 200, y)
    page.see("Today 3 1.5M 6k")
    page.touch("touchMove", x - 200, y)
    page.touch("touchEnd")

    page.see("4 1k 10")


def test_a_period_before_is_read_with_the_keyboard(page: Tab) -> None:
    page.go("#/p/1").see("Today 3 1.5M 6k")
    slider = "document.querySelector('.numbers [role=slider]')"
    page.eval(f"{slider}.focus()")
    week = line(page, 1)

    def said(*parts: str) -> list[str]:
        return [page.eval(f"{slider}.getAttribute('aria-value{part}')") for part in parts]

    page.press("ArrowLeft")
    page.see("Yesterday 2 500 5")
    assert said("text") == ["Yesterday: 2 merged, 500 tokens in, 5 out"]
    assert said("min", "now", "max") == [f"-{LAST}", "-1", "0"]
    assert line(page, 1) == week, "only the line one is in moves"
    page.press("Home")
    page.see("4 1k 10")
    page.press("ArrowLeft")
    page.see("4 1k 10")
    page.press("ArrowRight")
    page.wait(f"{slider}.ariaValueNow === '-{LAST - 1}'", "the day after")
    page.press("End")
    page.see("Today 3 1.5M 6k")

    page.press("ArrowLeft")
    page.see("Yesterday 2 500 5")
    page.eval(f"{slider}.blur()")

    page.see("Today 3 1.5M 6k")


def test_a_zone_the_server_does_not_know_is_said(page: Tab, site_of: Site) -> None:
    del site_of.data["numbers"]

    page.go().see("There is no numbers.", "Second boat on one booking")
