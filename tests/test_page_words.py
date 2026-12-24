"""How the page puts numbers, days and spans of time into words, and which days make a week, a
month or a year. Its own modules, run with Node on days that do not depend on today."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

PAGES = Path(__file__).parent.parent / "server" / "src" / "dkserver" / "pages"
pytestmark = pytest.mark.skipif(
    not shutil.which("node"), reason="needs Node to run the page's code"
)


def calls(name: str, *asked: list[Any]) -> list[Any]:
    """What a function of the page says to each list of arguments; its module goes first."""
    module, function = name.split(".")
    script = (
        f"import {{ {function} }} from {json.dumps((PAGES / f'{module}.js').as_uri())};"
        f"console.log(JSON.stringify({json.dumps(asked)}.map((one) => {function}(...one))));"
    )
    done = subprocess.run(
        ["node", "--input-type=module", "-e", script], capture_output=True, text=True, check=True
    )
    said: list[Any] = json.loads(done.stdout)
    return said


def begins(unit: str, last: str, most: int) -> list[str]:
    """The first day of each of the last periods, with something known of long before."""
    ((*found,),) = calls("periods.periods", [[["2020-01-01", 0, 0, 0]], unit, last, most])
    return [one["day"] for one in found]


def test_a_week_begins_on_monday() -> None:
    week = [f"2026-12-{day}" for day in range(21, 28)]  # a Monday, and the Sunday after

    asked = [[[["2020-01-01", 0, 0, 0]], "week", day, 1] for day in ["2026-12-20", *week]]
    first, *found = [one["day"] for (one,) in calls("periods.periods", *asked)]

    assert first == "2026-12-14" and found == ["2026-12-21"] * 7


def test_the_periods_before_go_past_the_turn_of_a_month_and_a_year() -> None:
    assert begins("day", "2027-01-01", 3) == ["2026-12-30", "2026-12-31", "2027-01-01"]
    assert begins("week", "2027-01-05", 3) == ["2026-12-21", "2026-12-28", "2027-01-04"]
    assert begins("month", "2027-01-31", 3) == ["2026-11-01", "2026-12-01", "2027-01-01"]
    assert begins("month", "2026-03-31", 2) == ["2026-02-01", "2026-03-01"]
    assert begins("year", "2027-01-01", 3) == ["2025-01-01", "2026-01-01", "2027-01-01"]


def test_each_day_counts_in_its_period_alone() -> None:
    days = [
        ["2026-11-30", 1, 100, 10],
        ["2026-12-01", 2, 200, 20],
        ["2026-12-31", 4, 400, 40],
        ["2027-01-01", 8, 800, 80],
    ]

    (months,) = calls("periods.periods", [days, "month", "2027-01-01", 9])
    (years,) = calls("periods.periods", [days, "year", "2027-01-01", 9])

    assert [one["sums"] for one in months] == [[1, 100, 10], [6, 600, 60], [8, 800, 80]]
    assert [one["sums"] for one in years] == [[7, 700, 70], [8, 800, 80]]
    assert [one["back"] for one in months] == [2, 1, 0]


def test_periods_go_back_to_the_first_known_day() -> None:
    known, nothing = calls(
        "periods.periods",
        [[["2026-12-20", 1, 0, 0], ["2026-12-14", 1, 0, 0]], "week", "2026-12-25", 9],
        [[], "day", "2026-12-25", 9],
    )

    assert [one["day"] for one in known] == ["2026-12-14", "2026-12-21"]
    assert nothing == [{"back": 0, "day": "2026-12-25", "sums": [0, 0, 0]}]


def test_a_period_is_called_as_a_person_would() -> None:
    called = [["day", 0], ["day", 1], ["day", 2], ["week", 0], ["week", 1], ["week", 2]]
    called += [["month", 0], ["month", 1], ["month", 2], ["year", 0], ["year", 1], ["year", 2]]

    said = calls("periods.called", *([u, {"back": n, "day": "2026-12-07"}] for u, n in called))

    assert said[:3] == ["Today", "Yesterday", "Mon 7 Dec"]
    assert said[3:6] == ["This week", "Last week", "Week of 7 Dec"]
    assert said[6:9] == ["This month", "Last month", "December 2026"]
    assert said[9:] == ["This year", "Last year", "2026"]


def test_tokens_are_told_in_three_figures_at_most() -> None:
    told = {0: "0", 950: "950", 1_000: "1k", 1_249: "1.2k", 9_949: "9.9k", 9_950: "10k"}
    told |= {34_400: "34k", 999_499: "999k", 999_500: "1M", 1_200_000: "1.2M"}
    told |= {999_600_000: "1B", 13_100_000_000: "13B"}

    assert calls("words.short", *([n] for n in told)) == list(told.values())


def test_a_span_of_time_is_told_in_its_own_size() -> None:
    told = {0: "0 s", 29: "29 s", 30: "1 min", 3_569: "59 min", 3_570: "1 h 0 min"}
    told |= {7_500: "2 h 5 min", 90_000: "25 h 0 min"}

    assert calls("words.lasted", *([n] for n in told)) == list(told.values())


def test_one_is_told_as_one_and_a_sentence_begins_with_a_capital() -> None:
    assert calls("words.count", [0, "ticket"], [1, "ticket"], [2, "ticket"]) == [
        "0 tickets",
        "1 ticket",
        "2 tickets",
    ]
    said = calls("words.capital", ["there is no epic Prices"], ["élan"], [""])
    assert said == ["There is no epic Prices", "Élan", ""]


def test_names_are_listed_as_in_a_sentence() -> None:
    names = ["juniper", "basalt", "heron"]

    said = calls("words.listed", *([names[:n]] for n in range(4)))

    assert said == ["", "juniper", "juniper and basalt", "juniper, basalt and heron"]
