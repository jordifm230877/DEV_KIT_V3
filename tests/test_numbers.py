"""What each project merged and what it spent, by day: read from the histories of its tickets,
so that it goes back to the first one."""

from __future__ import annotations

import json
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from conftest import Project, Site, on_a_server
from test_behaviour_tests import HELLO
from test_page import refused

from dk import central, epics, lessons, triage
from dk.tickets import Tickets

pytestmark = on_a_server
MADRID = "Europe/Madrid"
BEFORE = "documenter-1 found the documentation up to date"


def happened(project: Project, ticket: int, *lines: tuple[str, str]) -> None:
    """Give a ticket this history, each line with its time in UTC, as a list moved here has."""
    address = project.server.split('"')[1]
    central.Project(address, project.number)("relate", ticket, json.dumps(lines))


def finished(project: Project, title: str, spec: str, *lines: tuple[str, str]) -> None:
    tickets: Tickets = project.tickets()
    happened(project, tickets.add(title, spec, "done", "Work", []), *lines)


def numbers(project: Project, site: Site, zone: str = MADRID) -> dict[str, list[int]]:
    """Each day of this project with what was merged, the tokens sent and those written."""
    days = site(f"/api/numbers/{zone}")["projects"][project.number]
    return {day: counted for day, *counted in days}


def test_a_ticket_is_counted_on_the_day_it_was_merged(project: Project, site: Site) -> None:
    project.configure(coder=HELLO)
    project.dk("add", "Greet", "--spec", "Say hello.", "--no-behaviour-tests")

    project.dk("run")

    today = f"{datetime.now(ZoneInfo(MADRID)):%Y-%m-%d}"
    assert numbers(project, site) == {today: [1, 0, 0]}
    assert project.dk("show", "1").splitlines()[-1].endswith("  merged")


def test_a_day_is_the_readers_own(project: Project, site: Site) -> None:
    project.configure(coder=HELLO)
    finished(project, "One", "a", ("2026-12-23 23:30:00", "merged"))

    assert numbers(project, site) == {"2026-12-24": [1, 0, 0]}
    assert numbers(project, site, "UTC") == {"2026-12-23": [1, 0, 0]}


def test_what_happens_to_a_ticket_after_its_merge_does_not_move_it(
    project: Project, site: Site
) -> None:
    project.configure(coder=HELLO)
    late = ("2026-12-20 08:00:00", "seen again by principal")
    left = ("2026-12-12 10:00:00", "merged; its copy could not be removed: busy")
    finished(project, "One", "a", ("2026-12-11 10:00:00", "merged"), late)
    finished(project, "Two", "b", left, late)

    assert numbers(project, site) == {"2026-12-11": [1, 0, 0], "2026-12-12": [1, 0, 0]}


def test_a_ticket_merged_before_that_was_written_counts_on_its_last_day(
    project: Project, site: Site
) -> None:
    project.configure(coder=HELLO)
    waits = "merge: waits for its pull request https://example.invalid/pull/7"
    finished(project, "One", "a", ("2026-11-20 10:00:00", "x"), ("2026-11-21 10:00:00", waits))

    assert numbers(project, site) == {"2026-11-21": [1, 0, 0]}


def test_work_that_merges_nothing_is_not_counted(project: Project, site: Site) -> None:
    project.configure(coder=HELLO)
    day = ("2026-12-10 10:00:00", "auditor-1 used 1.5k tokens in, 30 out")
    finished(project, "Close Work", epics.whole_suite("Work"), day)
    finished(project, "Lessons of Work", lessons.wanted("Work", [1, 2]), day)
    finished(project, "Report on abcdef0", triage.wanted("abcdef0", "2 failed"), day)
    # As `dk` has said it since 9 December, and as it did before
    for found in ("documenter-1 found the documentation up to date at abcdef0", BEFORE):
        nothing = (day[0], found)
        finished(project, "Documentation", "As it was.", day, nothing, (day[0], "merged"))
    project.dk("add", "Not yet", "--spec", "a")
    happened(project, 6, day)

    assert numbers(project, site) == {"2026-12-10": [0, 9000, 180]}


def test_tokens_are_added_up_from_what_each_job_said_it_used(project: Project, site: Site) -> None:
    project.configure(coder=HELLO)
    cut = "coder-1 interrupted (started 2026-12-10 10:00). Last reported usage was 1200 tokens in,"
    lines = [
        "coder-1 used 2.5M tokens in, 12.5k out",
        "my coder used 900 tokens in, 7 out",
        f"{cut} 30 out.",
        "coder-1 noted: it used 5.0M tokens in, 9 out",
        "verify: verifier-1 rejected the work: it says 3.0M tokens in, 9 out",
    ]
    finished(project, "One", "a", *(("2026-12-10 10:00:00", line) for line in lines))

    assert numbers(project, site) == {"2026-12-10": [1, 2_502_100, 12_537]}


def test_a_project_where_nothing_happened_has_no_days(project: Project, site: Site) -> None:
    project.configure(coder=HELLO)

    assert numbers(project, site) == {}


@pytest.mark.parametrize("zone", ["Mars/Olympus", ""])
def test_a_time_zone_nobody_knows_is_said(project: Project, site: Site, zone: str) -> None:
    project.configure(coder=HELLO)

    status, said = refused(site, f"/api/numbers/{zone}")

    assert status == 400 and "time zone" in said
