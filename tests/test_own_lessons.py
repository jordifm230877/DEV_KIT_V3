"""The user reads the lessons a project keeps on the page, and writes, changes and takes them
out there; a run that draws lessons meanwhile undoes none of it."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from conftest import Project, Site, on_a_server
from test_lessons import HELLO, LESSON, kept, rejected_once
from test_page_orders import order

pytestmark = on_a_server
OLD = "- [tester, coder] Say it twice. Prevents: a greeting nobody heard. (#1, #2)"
PLAIN = "- [coder] Bow low."
# Looks at the lessons it was handed, waits for the user to change them, and adds its own.
MEANWHILE = f"""
import json
from urllib.request import Request, urlopen
tools = pathlib.Path(sys.argv[0]).parent
code = {{"X-Code": (tools / "code.txt").read_text(), "Content-Type": "application/json"}}
for asked in json.loads((tools / "asked.json").read_text()):
    urlopen(Request((tools / "site.txt").read_text() + "order", json.dumps(asked).encode(), code))
file = pathlib.Path('docs/lessons.md')
file.write_text(file.read_text() + {LESSON!r})
print('RESULT: done')
"""


def lessons(project: Project, site: Site) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = site("/api/lessons")["projects"][project.number]
    return found


def learn(project: Project, text: str, **more: str) -> tuple[int, str]:
    asked = {"do": "learn", "whose": "coder", "text": text, "prevents": "", "lesson": "", **more}
    status, answer = order(project, **asked)
    return status, answer.get("said") or answer["error"]


def test_the_lessons_of_every_project_are_listed_with_what_was_made_of_them(
    project: Project, site: Site
) -> None:
    project.configure(coder=HELLO)
    tickets = project.tickets()
    tickets.learn(OLD)
    for title in ("One", "Two"):
        project.dk("add", title, "--spec", "Say it.", "--no-behaviour-tests")
    project.dk("run")
    tickets.learn(PLAIN)

    new, old = lessons(project, site)

    assert (new["lesson"], new["whose"], new["text"]) == (PLAIN, "coder", "Bow low.")
    assert (new["prevents"], new["tickets"], new["given"]) == ("", [], 0)
    assert (old["lesson"], old["whose"], old["text"]) == (OLD, "tester, coder", "Say it twice.")
    assert (old["prevents"], old["tickets"]) == ("a greeting nobody heard", [1, 2])
    assert old["given"] == 2
    kept = datetime.fromisoformat(f"{old['since']}+00:00")
    assert abs(datetime.now(UTC) - kept) < timedelta(minutes=5), "the day is the reader's to tell"
    assert f"{kept:%Y-%m-%d}" in project.dk("lessons")


def test_the_user_writes_a_lesson_of_their_own(project: Project, site: Site) -> None:
    keeps = f"pathlib.Path(sys.argv[0]).with_name('told.txt').write_text(prompt)\n{HELLO}"
    project.configure(coder=keeps)
    project.dk("add", "Greet", "--spec", "Say hello.", "--no-behaviour-tests")

    status, _ = learn(project, " Bow\nlow. ", prevents="a stiff greeting.")
    project.dk("run")

    assert (status, kept(project)) == (
        200,
        ["- [coder] Bow low. Prevents: a stiff greeting."],
    )
    assert "Bow low." in (project.root.parent / "tools" / "told.txt").read_text()


def test_a_lesson_written_without_its_full_stop_is_given_one(project: Project, site: Site) -> None:
    project.configure(coder=HELLO)
    project.tickets().learn("- [coder] Say it twice (#1)")

    learn(project, "Bow low", prevents="a stiff greeting")
    learn(project, "Say it twice", lesson="- [coder] Say it twice (#1)")

    assert kept(project) == [
        "- [coder] Say it twice (#1)",  # nobody changed it: it is not a new lesson
        "- [coder] Bow low. Prevents: a stiff greeting.",
    ]


def test_a_lesson_changed_keeps_the_tickets_it_came_from(project: Project, site: Site) -> None:
    project.configure(coder=HELLO)
    project.tickets().learn(OLD)

    status, _ = learn(project, "Say it once.", whose="tester", prevents="noise", lesson=OLD)

    assert (status, kept(project)) == (
        200,
        ["- [tester] Say it once. Prevents: noise. (#1, #2)"],
    )
    assert learn(project, "Again.", lesson=OLD)[0] == 400, "the one it was is no longer there"


def test_a_lesson_saved_as_it_was_stays_as_it_was(project: Project, site: Site) -> None:
    project.configure(coder=HELLO)
    project.tickets().learn(OLD)
    project.tickets().learn(PLAIN)

    status, _ = learn(project, "Bow low.", lesson=PLAIN)
    twice = learn(project, "Bow low.")

    assert (status, twice[0]) == (200, 400) and "already keeps" in twice[1]
    assert kept(project) == [OLD, PLAIN]


@pytest.mark.parametrize(
    ("asked", "why"),
    [
        ({"text": " "}, "say what to do"),
        ({"text": "Bow.", "whose": "verifier"}, "tester, the coder or both"),
        ({"text": "bow " * 39}, "41 words and may have 40"),
    ],
)
def test_a_lesson_that_cannot_be_kept_is_refused(
    project: Project, site: Site, asked: dict[str, str], why: str
) -> None:
    project.configure(coder=HELLO)

    status, said = learn(project, **asked)

    assert status == 400 and why in said
    assert lessons(project, site) == []


def test_the_user_takes_a_lesson_out_from_the_page(project: Project, site: Site) -> None:
    project.configure(coder=HELLO)
    project.tickets().learn(OLD)
    project.tickets().learn(PLAIN)

    status, _ = order(project, do="unlearn", lesson=OLD)
    again, _ = order(project, do="unlearn", lesson=OLD)

    assert (status, again, kept(project)) == (200, 400, [PLAIN])


def test_what_the_user_does_with_the_lessons_while_others_are_drawn_stays_done(
    project: Project, site: Site
) -> None:
    """A lesson the user took out while an auditor was at work came back with its file."""
    rejected_once(project, auditor=MEANWHILE)
    project.tickets().learn(OLD)
    asked = f"""[{{"do": "unlearn", "lesson": "{OLD}"}},
        {{"do": "learn", "whose": "coder", "text": "Bow low.", "prevents": "", "lesson": ""}}]"""
    (project.root.parent / "tools" / "asked.json").write_text(asked)
    project.dk("close", "Manners")

    project.dk("run")

    assert kept(project) == [PLAIN, LESSON.strip()]
    assert "kept 1 lessons, took out 0" in project.dk("show", "2")


def test_the_first_lesson_the_user_writes_is_kept_while_the_first_ones_are_drawn(
    project: Project, site: Site
) -> None:
    rejected_once(project, auditor=MEANWHILE)
    asked = (
        """[{"do": "learn", "whose": "coder", "text": "Bow low.", "prevents": "", "lesson": ""}]"""
    )
    (project.root.parent / "tools" / "asked.json").write_text(asked)
    project.dk("close", "Manners")

    project.dk("run")

    assert kept(project) == [PLAIN, LESSON.strip()]
    assert "Bow" not in project.dk("lessons", "--given", "2"), "it was handed none"
