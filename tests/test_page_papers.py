"""What the page is given of one ticket and of one epic, to be read whole."""

from __future__ import annotations

from typing import Any

from conftest import Project, Site, on_a_server
from test_behaviour_tests import HELLO, TESTER
from test_page import board, refused

pytestmark = on_a_server
ASKS = """
if 'use blue' in prompt:
    pathlib.Path('colour.txt').write_text('blue')
    print('RESULT: done: the red one is still in the shop')
else:
    print('RESULT: question: which colour?')
"""


def titles(some: list[dict[str, Any]]) -> list[tuple[int, str]]:
    return [(one["id"], one["title"]) for one in some]


def test_what_was_added_to_a_ticket_is_apart_from_what_it_asks(
    project: Project, site: Site
) -> None:
    project.configure(coder=ASKS)
    project.dk("add", "Paint", "--spec", "Paint it.\n\nAll of it.", "--no-behaviour-tests")
    project.dk("run")
    project.dk("retry", "1", "--note", "use blue\nor teal")

    asked = site("/api/ticket/1")
    project.dk("run")
    done = site("/api/ticket/1")

    assert asked["spec"] == "Paint it.\n\nAll of it."
    ((said),) = asked["notes"]
    assert (said["by"], said["text"]) == ("the user", "use blue\nor teal")
    assert said["at"][:2] == "20"
    assert [(note["by"], note["text"]) for note in done["notes"]] == [
        ("the user", "use blue\nor teal"),
        ("coder-1", "the red one is still in the shop"),
    ]


def test_a_note_whose_time_nobody_wrote_down_is_still_shown(project: Project, site: Site) -> None:
    project.configure(coder=HELLO)
    project.dk("add", "Greet", "--spec", "Say hello.")
    tickets = project.tickets()
    tickets.amend(1, "The Principal answered: in Catalan")

    ticket = site("/api/ticket/1")

    assert ticket["notes"] == [{"by": "the Principal", "at": "", "text": "in Catalan"}]
    assert ticket["spec"] == "Say hello."


def test_a_ticket_leads_to_those_before_and_after_it(project: Project, site: Site) -> None:
    project.configure(coder=HELLO)
    project.dk("add", "One", "--spec", "a")
    project.dk("add", "Two", "--spec", "b", "--after", "1")
    project.dk("add", "Three", "--spec", "c", "--after", "2")

    two = site("/api/ticket/2")

    assert (titles(two["follows"]), titles(two["leads"])) == ([(1, "One")], [(3, "Three")])
    assert (two["waits"], two["note"]) == ([1], "")


def test_a_ticket_says_the_steps_it_goes_through(project: Project, site: Site) -> None:
    auditor = "pathlib.Path('docs/audits').mkdir(parents=True)\nprint('RESULT: blocked: no')"
    project.configure(coder=HELLO, auditor=auditor)
    project.dk("add", "Greet", "--spec", "Say hello.")
    project.dk("audit", "security")
    project.dk("add", "Security audit", "--spec", "A page that shows them.", "--epic", "Safety")
    project.dk("cancel", "2")
    project.dk("cancel", "3")

    greet, audit, page = (site(f"/api/ticket/{number}") for number in (1, 2, 3))

    ordinary = ["specify", "vet", "approve", "code", "check", "verify", "merge"]
    assert (greet["steps"], audit["steps"]) == (ordinary, ["audit", "report"])
    assert page["steps"] == ordinary, "it is no audit, for all its title says"


def test_only_what_waits_for_the_reader_can_be_rewritten(project: Project, site: Site) -> None:
    project.configure(coder=HELLO, tester=TESTER)
    project.dk("propose", "Tidy", "--spec", "Tidy up.")
    project.dk("add", "Greet", "--spec", "Say hello.")

    assert site("/api/ticket/1")["editable"] is True
    assert site("/api/ticket/2")["editable"] is False, "accepted: a tester takes it at any time"
    project.dk("run")
    assert site("/api/ticket/2")["editable"] is True, "its behaviour tests wait"
    project.dk("approve", "2")
    assert site("/api/ticket/2")["editable"] is False


def test_an_epic_is_read_whole_also_once_it_is_closed(project: Project, site: Site) -> None:
    project.configure(coder=HELLO)
    project.dk("epic", "Access: one/two", "--spec", "Goal: people get in.")
    project.dk("add", "Greet", "--spec", "a", "--epic", "Access: one/two")
    project.dk("add", "List", "--spec", "b", "--epic", "Vault", "--after", "1")
    project.dk("run")
    project.dk("close", "Access: one/two")

    access = site("/api/epic/Access%3A%20one%2Ftwo")
    vault = site("/api/epic/Vault")

    assert (access["name"], access["closed"]) == ("Access: one/two", True)
    assert access["description"] == "Goal: people get in."
    assert (titles(access["tickets"]), access["tickets"][0]["kind"]) == ([(1, "Greet")], "done")
    assert (access["follows"], access["leads"]) == ([], ["Vault"])
    assert (vault["follows"], vault["closed"], vault["description"]) == (
        *(["Access: one/two"], False),
        "",
    )


def test_the_tickets_in_no_epic_are_read_together(project: Project, site: Site) -> None:
    project.configure(coder=HELLO)
    project.dk("propose", "Tidy", "--spec", "Tidy up.")

    loose = site("/api/epic/")

    assert (loose["name"], titles(loose["tickets"])) == ("", [(1, "Tidy")])


CLOSES = {
    "auditor": "print('RESULT: blocked: no time')",
    "documenter": "print('RESULT: blocked: no time')",
    "coder": "print('RESULT: question: which?') if 'use blue' not in prompt else ("
    "pathlib.Path('a.txt').write_text('a'), print('RESULT: done'))",
}


def test_a_closed_epic_says_what_is_still_written_of_it(project: Project, site: Site) -> None:
    project.configure(**CLOSES)
    project.dk(
        "add",
        "Paint",
        "--spec",
        "a",
        "--epic",
        "Walls, now closed. And, so",
        "--no-behaviour-tests",
    )
    project.dk("run")
    project.dk("retry", "1", "--note", "use blue")
    project.dk("run")
    project.dk("close", "Walls, now closed. And, so")

    (epic,) = board(project, site)["epics"]
    whole = site("/api/epic/Walls,%20now%20closed.%20And,%20so")

    assert (epic["name"], epic["closed"]) == ("Walls, now closed. And, so", True)
    assert [(one["what"], one["id"], one["kind"]) for one in epic["writing"]] == [
        ("documentation", 2, "queued"),
        ("lessons", 3, "queued"),
    ]
    assert whole["writing"] == epic["writing"]
    assert board(project, site)["closed"] == [], "it is shown with the open ones meanwhile"
    project.dk("cancel", "2")
    project.dk("cancel", "3")
    assert board(project, site)["epics"] == []
    assert refused(site, "/api/epic/Walls")[0] == 404
