"""Invented projects, in the shape in which the server hands them to its page.
`tests/test_page_whole.py` holds that shape to what the real server answers."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

Facts = dict[str, Any]
KINDS = {"proposed": "proposed", "approve": "yours", "done": "done", "cancelled": "cancelled"}


def ticket(number: int, title: str, step: str = "specify", **more: Any) -> Facts:
    """A ticket as a list has it; who works on it is given as `on=("juniper", "coder-1")`."""
    computer, worker = more.pop("on", ("", ""))
    kind = "working" if worker else KINDS.get(step, "queued")
    about = {"id": number, "title": title, "step": step, "worker": worker, "computer": computer}
    return {**about, "kind": kind, "waits": [], **more}


def epic(name: str, *tickets: Facts, **more: Any) -> Facts:
    about = {"name": name, "closed": False, "trusted": False, "follows": [], "writing": []}
    return {**about, "tickets": [*tickets], **more}


def busy(on: Facts, since: str, spent: tuple[int, int] = (0, 0)) -> Facts:
    """The line of the agent that is on a ticket."""
    where = {"ticket": on["id"], "title": on["title"], "step": on["step"]}
    return {**free(on["computer"], on["worker"]), **where, "since": since, "spent": [*spent]}


def free(computer: str, name: str) -> Facts:
    return {"computer": computer, "name": name, "role": name.partition("-")[0]}


def project(number: str, name: str, *epics: Facts, **more: Any) -> Facts:
    loose = more.get("loose", [])
    inside = [one for some in epics for one in some["tickets"]]
    done = sum(one["step"] == "done" for one in inside)
    past = more.get("ended", 0) + sum(one["done"] for one in more.get("closed", []))
    last = max((one["id"] for one in [*inside, *loose]), default=0)
    return {
        **{"id": number, "name": name, "lessons": 0, "agents": [], "closed": [], "ended": 0},
        "last": last,
        **{"done": done + past, "total": len(inside) + len(loose) + past},
        **{"epics": [*epics], "loose": [], **more},
    }


def whole(one: Facts, of: str = "", **more: Any) -> Facts:
    """A ticket as its own page has it, of the epic `of`."""
    waits = one["kind"] == "yours"
    steps = ["specify", "vet", "approve", "code", "check", "verify", "merge"]
    since = f"{ago(0)} 09:10:00" if one["worker"] else ""
    about = {"epic": of, "attempts": 0, "behaviour": True, "note": "", "since": since}
    lists: Facts = {name: [] for name in ("follows", "leads", "notes", "tests", "history", "jobs")}
    lists["spent"] = [0, 0]
    said = {"spec": SPEC, "approval": waits, "editable": waits or one["kind"] == "proposed"}
    return {**one, **about, **lists, **said, "steps": steps, **more}


def paper(one: Facts, **more: Any) -> Facts:
    """An epic as its own page has it."""
    about = {name: one[name] for name in ("name", "closed", "trusted", "follows", "writing")}
    return {**about, "description": GOAL, "leads": [], "tickets": one["tickets"], **more}


def feature(
    text: str, was: str | None = None, name: str = "features/boat.feature", **marks: Any
) -> Facts:
    return {"name": name, "text": text, "was": text if was is None else was, "marks": marks}


def lesson(text: str, **more: Any) -> Facts:
    whose, prevents = more.get("whose", "coder"), more.get("prevents", "")
    came = more.get("tickets", [])
    line = f"- [{whose}] {text}{f' Prevents: {prevents}.' if prevents else ''}"
    line += f" ({', '.join(f'#{one}' for one in came)})" if came else ""
    about = {"whose": whose, "text": text, "prevents": prevents, "tickets": came}
    return {"lesson": line, **about, "since": "2026-12-01 10:00:00", "given": 0, **more}


def ago(days: int) -> str:
    return (date.today() - timedelta(days)).isoformat()


SPEC = """Wanted:
A skipper books a second boat on the same booking. See #12.

Acceptance criteria:
- Both boats are on one bill.
- Each boat has a berth it fits.

Out of scope:
Discounts."""
GOAL = "Goal:\nSkippers book without calling.\n\nIncludes:\nBerths.\n\nExcludes:\nPayments."
BOATS = """Feature: A second boat on the same booking
  Friends who sail together book at once.

  Background:
    Given berth A12 is free

  Rule: Every boat has a place it fits

    Scenario: A tender shares the berth
      Given Mara has chosen berth A12
      When she adds her tender
      Then both are on berth A12

    @slow
    Scenario Outline: The price follows the berths
      When she adds a boat of <length> metres
      Then it costs <price> euros

      Examples:
        | length | price |
        | 3      | 96    |

  Rule: One booking is cancelled as one

    Scenario: Cancelling frees both berths
      When she cancels the booking
      Then both berths are free
"""

SECOND = ticket(251, "Second boat on one booking", "approve")
LEAVING = ticket(252, "Leaving before the last night", "code", on=("juniper", "coder-1"))
REFUND = ticket(253, "Give back the unused nights", "code", kind="held", waits=[252])
PRICES = ticket(254, "Which day do prices change", "specify", kind="stopped")
SIGNS = ticket(255, "Signs on the pier", "proposed")
SEARCH = ticket(248, "Search by length", "done")
CARDS = ticket(256, "Cards with a chip", "check", on=("basalt", "checks"))
AUDIT = ticket(260, "Audit: security", "audit", on=("juniper", "auditor-1"))
BOOKING = epic("Booking", SEARCH, SECOND, LEAVING, REFUND, trusted=False)
PRICING = epic("Prices", PRICES, SIGNS, CARDS, follows=["Booking"], trusted=True)
HARBOR = project(
    *("1", "harbor-bookings", BOOKING, PRICING),
    loose=[AUDIT],
    agents=[
        busy(LEAVING, f"{ago(0)} 09:10:00", (1_200_000, 34_000)),
        busy(AUDIT, f"{ago(0)} 08:00:00"),
        free("juniper", "verifier-1"),
        busy(CARDS, f"{ago(0)} 09:30:00"),
    ],
    closed=[{"name": "First berths", "done": 40}, {"name": "Sign in", "done": 21}],
    **{"ended": 7, "lessons": 2},
)
TIDES = ticket(31, "Tide tables offline", "verify", on=("heron", "verifier-1"))
DRAWING = ticket(40, "Lessons of Notes on paper", "learn", on=("heron", "auditor-1"))
PAPERS = epic(
    "Notes on paper",
    ticket(12, "Scan a page", "done"),
    closed=True,
    writing=[{"what": "lessons", **DRAWING}],
)
NOTES = project(
    *("2", "field-notes", PAPERS, epic("Tides", TIDES)),
    loose=[DRAWING],
    agents=[busy(TIDES, f"{ago(0)} 07:45:00"), busy(DRAWING, f"{ago(0)} 09:00:00")],
    lessons=1,
)
NUMBERS = {
    "projects": {
        "1": [
            [ago(400), 9, 5_000, 70],
            [ago(1), 2, 40_000_000, 90_000],
            [ago(0), 3, 1_500_000, 6_000],
        ],
        "2": [[ago(1), 1, 10_000_000, 10_000], [ago(0), 1, 500_000, 1_000]],
    }
}


def answers() -> Facts:
    """What the page finds when it is opened on these two projects."""
    return {"projects": {"projects": [HARBOR, NOTES]}, "numbers": NUMBERS}
