"""`dk transfer` moves a project's own ticket list to a server, with its numbers, epics and
history, so that the project goes on from there and other computers can work it."""

from __future__ import annotations

import fcntl
import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.request import Request, urlopen

import pytest
from conftest import Project
from test_behaviour_tests import APPROVED_TEXT, HELLO, TESTER

from dk import central


@pytest.fixture
def address(served: tuple[str, str, str], monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> str:
    """A server this computer has a key for."""
    monkeypatch.setenv("DK_KEYS", str(tmp_path / "keys.toml"))
    central.keep(served[0], served[2])
    return served[0]


@pytest.fixture
def project(project: Project, tmp_path: Path) -> Project:
    """A project with a history, its list in its folder: an epic closed, one going on with a
    ticket whose behaviour tests wait for approval, a ticket that follows it, one given up
    and a proposal."""
    if project.server:
        pytest.skip("about a project that is not on a server yet")
    project.configure(coder=HELLO, tester=TESTER)
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", tmp_path / "remote.git"])
    project.git("remote", "add", "origin", str(tmp_path / "remote.git"))
    project.git("push", "-q", "origin", "main")
    project.dk("add", "Bow", "--spec", "Bow.", "--epic", "Old", "--no-behaviour-tests")
    project.dk("run")
    project.dk("close", "Old")
    project.dk("epic", "Manners", "--spec", "Goal: be polite.")
    project.dk("add", "Greet", "--spec", "Say hello.", "--epic", "Manners")
    wave = ("add", "Wave", "--spec", "Wave.", "--epic", "Manners", "--after", "2")
    project.dk(*wave, "--no-behaviour-tests")
    project.dk("add", "Never", "--spec", "Not this.", "--epic", "Manners")
    project.dk("cancel", "4")
    project.dk("propose", "Tidy", "--spec", "Tidy up.")
    project.dk("trust", "Old")
    project.dk("run")
    return project


def everything(project: Project) -> list[str]:
    """All that the user is shown of the list."""
    shown = [project.dk("show", str(number)) for number in range(1, 6)]
    return [project.dk("status"), project.dk("trust"), project.dk("epic", "Manners"), *shown]


def page(address: str, code: str, what: str) -> Any:
    with urlopen(Request(f"{address}/api/{what}", headers={"X-Code": code})) as answer:
        return json.loads(answer.read())


def number(project: Project) -> str:
    """What the server calls the project, as its settings say."""
    said = (project.root / "devkit.toml").read_text()
    return said.partition('project = "')[2].partition('"')[0]


def test_a_transferred_project_shows_all_it_showed(project: Project, address: str) -> None:
    before = everything(project)
    assert "#2 stopped at approve" in before[0] and "Old  closed" in before[0]

    told = project.dk("transfer", address)

    assert everything(project) == before
    assert "5 tickets" in told and address in told and "commit devkit.toml" in told
    assert f'address = "{address}"' in (project.root / "devkit.toml").read_text()
    assert not (project.root / ".devkit" / "transfer").exists(), "nothing is left to finish"


def test_a_transferred_project_keeps_its_lessons(project: Project, address: str) -> None:
    project.tickets().learn("- [coder] Bow before greeting. Prevents: a stiff greeting. (#1)")
    before = project.dk("lessons")

    project.dk("transfer", address)

    assert "1. [coder] Bow before greeting." in before and project.dk("lessons") == before


def test_a_transferred_project_goes_on_from_the_server(project: Project, address: str) -> None:
    project.dk("transfer", address)

    project.dk("approve", "2")
    project.dk("run")
    project.dk("add", "Thank", "--spec", "Say thanks.", "--epic", "Manners")

    status = project.dk("status")
    assert "#2 done" in status and "#6 specify  Thank" in status
    assert project.merged("greeting.txt") == "hello\n"


def test_the_page_has_a_transferred_project_with_its_behaviour_tests(
    project: Project, address: str, code: str
) -> None:
    project.dk("transfer", address)

    mine = number(project)
    (listed,) = [one for one in page(address, code, "projects")["projects"] if one["id"] == mine]
    greet = page(address, code, f"p/{mine}/ticket/2")
    assert (listed["name"], listed["done"], listed["total"]) == ("project", 1, 4)
    (test,) = greet["tests"]
    assert (test["name"], test["text"]) == ("features/greet.feature", APPROVED_TEXT)
    shown = project.dk("show", "2")
    assert greet["history"] and all(
        f"{datetime.fromisoformat(at).replace(tzinfo=UTC).astimezone():%F %T}  {what}" in shown
        for at, what in greet["history"]
    )


def test_the_page_has_a_transferred_project_with_its_documents(
    project: Project, address: str, code: str
) -> None:
    (project.root / "docs").mkdir(exist_ok=True)
    (project.root / "docs" / "guide.md").write_text("# Guide\n")

    project.dk("transfer", address)

    shown = page(address, code, f"p/{number(project)}/doc/docs/guide.md")
    assert "# Guide" in json.dumps(shown), "before any work goes on here"


def test_a_ticket_begun_here_stays_with_this_computer_and_the_rest_with_nobody(
    project: Project, address: str, code: str
) -> None:
    project.dk("transfer", address)

    mine = number(project)
    with_whom = [page(address, code, f"p/{mine}/ticket/{n}")["computer"] for n in (1, 2, 3)]
    assert with_whom == ["", "tests", ""]


def test_a_transfer_cut_off_is_finished_by_doing_it_again(
    project: Project, address: str, code: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    before = everything(project)
    known = {one["id"] for one in page(address, code, "projects")["projects"]}
    asked, calls = central.Project.__call__, [0]

    def cut(self: central.Project, what: str, *values: object) -> list[Any]:
        calls[0] += 1
        if calls[0] == 7:
            raise RuntimeError("the server at ... cannot be reached")
        return asked(self, what, *values)

    monkeypatch.setattr(central.Project, "__call__", cut)
    assert "cannot be reached" in project.refused("transfer", address)
    assert everything(project) == before, "still worked from its folder"
    project.dk("add", "Thank", "--spec", "Say thanks.", "--epic", "Manners")
    monkeypatch.setattr(central.Project, "__call__", asked)
    before = everything(project)

    project.dk("transfer", address)

    new = [one for one in page(address, code, "projects")["projects"] if one["id"] not in known]
    assert [one["id"] for one in new] == [number(project)], "one project, not two"
    assert "#6 specify  Thank" in project.dk("status") and everything(project) == before


def test_a_project_is_not_transferred_twice(project: Project, address: str) -> None:
    project.dk("transfer", address)

    assert "already says which server" in project.refused("transfer", address)


def test_a_project_without_a_remote_is_not_transferred(project: Project, address: str) -> None:
    project.git("remote", "remove", "origin")

    refused = project.refused("transfer", address)

    assert "git remote add origin" in refused
    assert "server" not in (project.root / "devkit.toml").read_text()


def test_a_project_being_worked_is_not_transferred(project: Project, address: str) -> None:
    with (project.root / ".devkit" / "running").open("w") as running:
        fcntl.flock(running, fcntl.LOCK_EX)

        refused = project.refused("transfer", address)

    assert "work is already going on" in refused
    assert "server" not in (project.root / "devkit.toml").read_text()


def test_without_a_key_nothing_is_transferred(
    project: Project, address: str, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("DK_KEYS", str(tmp_path / "none.toml"))

    assert f"`dk key {address}`" in project.refused("transfer", address)
    assert "server" not in (project.root / "devkit.toml").read_text()


def test_beginning_on_a_server_says_how_to_move_the_tickets_there(
    project: Project, address: str
) -> None:
    refused = project.refused("init", "--model", "some/model", "--server", address)

    assert f"dk transfer {address}" in refused
