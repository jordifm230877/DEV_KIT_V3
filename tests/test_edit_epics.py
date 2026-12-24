"""An epic is described and renamed by the user from the page, until it is closed."""

from __future__ import annotations

from conftest import Project, Site, on_a_server
from test_behaviour_tests import HELLO, TESTER
from test_close_suite import suite
from test_page import board
from test_page_orders import order

pytestmark = on_a_server
FAILS = "print('RESULT: blocked: no time')"


def greeted(project: Project, **others: str) -> None:
    project.configure(**{"coder": HELLO, **others})
    project.dk("epic", "Manners", "--spec", "Goal: be kind.")
    project.dk("add", "Greet", "--spec", "Say hello.", "--epic", "Manners")
    project.dk("add", "List", "--spec", "List it.", "--epic", "Vault", "--after", "1")


def renamed(project: Project, epic: str, name: str, spec: str = "Goal: be kinder.") -> str:
    status, answer = order(project, do="describe", epic=epic, name=name, spec=spec)
    return f"{status} {answer.get('said') or answer['error']}"


def test_the_user_says_what_an_epic_is_for(project: Project, site: Site) -> None:
    greeted(project)

    said = renamed(project, "Manners", "Manners")
    first = renamed(project, "Vault", "Vault", "Goal: keep things.")

    assert said.startswith("200") and first.startswith("200")
    assert site("/api/epic/Manners")["description"] == "Goal: be kinder."
    assert site("/api/epic/Vault")["description"] == "Goal: keep things."


def test_an_epic_is_renamed_with_all_that_is_in_it(project: Project, site: Site) -> None:
    greeted(project)
    project.dk("trust", "Manners")

    said = renamed(project, "Manners", " Good  manners ")

    epic = site("/api/epic/Good%20manners")
    assert said.startswith("200")
    assert (epic["name"], epic["description"]) == ("Good manners", "Goal: be kinder.")
    assert (epic["trusted"], [one["id"] for one in epic["tickets"]]) == (True, [1])
    vault = next(one for one in board(project, site)["epics"] if one["name"] == "Vault")
    assert vault["follows"] == ["Good manners"]
    assert project.dk("trust") == "Good manners\n"


def test_an_epic_does_not_take_the_name_of_another(project: Project, site: Site) -> None:
    greeted(project)
    project.dk("run")
    project.dk("close", "Manners")

    refusals = [
        renamed(project, "Vault", "Manners"),
        renamed(project, "Vault", " "),
        renamed(project, "Nobody", "Somebody"),
        renamed(project, "Manners", "Good manners"),
        renamed(project, "Manners", "Manners"),
    ]

    assert [refusal[:3] for refusal in refusals] == ["400"] * 5
    assert "already an epic" in refusals[0] and "needs a name" in refusals[1]
    assert "no epic 'Nobody'" in refusals[2] and "is closed" in refusals[3] + refusals[4]
    assert site("/api/epic/Manners")["description"] == "Goal: be kind."


def test_the_epic_trusted_is_the_one_that_was_named(project: Project, site: Site) -> None:
    project.configure(coder=HELLO)
    for epic in ("Port", "Port "):  # as an agent once wrote it
        project.dk("add", "Greet", "--spec", "Say hello.", "--epic", epic)

    assert order(project, do="trust", epic="Port ", given=True)[0] == 200

    epics = board(project, site)["epics"]
    assert {one["name"]: one["trusted"] for one in epics} == {"Port": False, "Port ": True}


def test_an_epic_with_no_ticket_goes_when_nothing_is_said_of_it(
    project: Project, site: Site
) -> None:
    greeted(project)
    project.dk("epic", "Winter", "--spec", "Goal: to skate.")

    said = renamed(project, "Winter", "Winter", "")
    kept = renamed(project, "Manners", "Manners", "")

    assert said.startswith("200") and kept.startswith("200")
    assert [epic["name"] for epic in board(project, site)["epics"]] == ["Manners", "Vault"]
    assert renamed(project, "Winter", "Winter").startswith("400 there is no epic")
    assert renamed(project, "Vault", "Winter").startswith("200"), "its name is free again"


def test_an_epic_that_goes_leaves_no_trust_for_another_of_its_name(
    project: Project, site: Site
) -> None:
    """The behaviour tests of the next one so named went on with nobody asked."""
    greeted(project)
    project.dk("epic", "Winter", "--spec", "Goal: to skate.")
    for epic in ("Winter", "Manners"):
        project.dk("trust", epic)

    renamed(project, "Winter", "Winter", "")
    renamed(project, "Manners", "Manners", "")

    assert renamed(project, "Vault", "Winter").startswith("200"), "its name is free again"
    epics = board(project, site)["epics"]
    assert {one["name"]: one["trusted"] for one in epics} == {"Manners": True, "Winter": False}


def test_an_epic_is_not_renamed_while_its_whole_suite_runs(project: Project, site: Site) -> None:
    """The run closes the epic it began with, by its name."""
    greeted(project, settings=suite(project, needs_cake=False))
    project.dk("run")
    project.dk("close", "Manners")

    refused = renamed(project, "Manners", "Good manners")
    described = renamed(project, "Manners", "Manners")

    assert refused.startswith("400") and "whole test suite" in refused
    assert described.startswith("200"), "what it is for can still be said"


def test_a_ticket_at_work_goes_by_the_trust_its_epic_has_under_its_new_name(
    project: Project, site: Site
) -> None:
    renames = f"""
import json
from urllib.request import Request, urlopen
tools = pathlib.Path(sys.argv[0]).parent
asked = {{"do": "describe", "epic": "Manners", "name": "Good manners", "spec": "x"}}
code = {{"X-Code": (tools / "code.txt").read_text(), "Content-Type": "application/json"}}
urlopen(Request((tools / "site.txt").read_text() + "order", json.dumps(asked).encode(), code))
{TESTER}"""
    greeted(project, tester=renames, verifier="print('RESULT: approved')")
    project.dk("cancel", "2")
    project.dk("trust", "Manners")

    project.dk("run")

    assert "#1 done" in project.dk("status")
