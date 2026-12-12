"""A ticket an agent writes waits for the user, who reads it and accepts it, alone or with
the rest of its epic, before anyone works on it."""

from __future__ import annotations

import pytest
from conftest import Project

HELLO = "pathlib.Path('greeting.txt').write_text('hello\\n')\nprint('RESULT: done')"
SPEC = "Wanted: a greeting. Acceptance criteria: - it says hello. Out of scope: goodbyes."
EPIC = "Goal: good manners. Includes: greetings. Excludes: farewells."


def written(project: Project, monkeypatch: pytest.MonkeyPatch, *titles: str, epic: str) -> str:
    """The Principal writes tickets in an epic; what it was told of the last."""
    monkeypatch.setenv("DK_AGENT", "principal-1")
    project.dk("epic", epic, "--spec", EPIC)
    said = ""
    for title in titles:
        said = project.dk("add", title, "--spec", SPEC, "--epic", epic, "--no-behaviour-tests")
    monkeypatch.delenv("DK_AGENT")
    return said


def test_a_ticket_an_agent_writes_waits_for_the_user(
    project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    project.configure(coder=HELLO)

    said = written(project, monkeypatch, "Greet", epic="Manners")
    project.dk("run")

    assert "#1 written" in said and "waits for the user" in said
    assert "#1 proposed  Greet" in project.dk("status")
    assert "written by principal-1" in project.dk("show", "1")
    assert project.merged("greeting.txt") is None


def test_once_accepted_it_is_worked_on_as_it_was_written(
    project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    project.configure(coder=HELLO, tester="print('RESULT: blocked: no tests were asked for')")
    written(project, monkeypatch, "Greet", epic="Manners")

    project.dk("approve", "1")
    project.dk("run")

    assert "#1 done" in project.dk("status")
    assert project.merged("greeting.txt") == "hello\n"


def test_a_ticket_the_user_writes_starts_without_being_accepted(project: Project) -> None:
    project.configure(coder=HELLO)

    said = project.dk("add", "Greet", "--spec", "Say hello.", "--epic", "Manners")
    project.dk("run")

    assert "waits" not in said
    assert project.merged("greeting.txt") == "hello\n"


def test_the_tickets_that_wait_in_an_epic_are_accepted_together(
    project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    project.configure(coder="print('RESULT: question: which?')")
    written(project, monkeypatch, "Greet", "Bow", epic="Manners")
    written(project, monkeypatch, "Log in", epic="Accounts")

    said = project.dk("approve", "--epic", "Manners")

    assert "#1 accepted" in said and "#2 accepted" in said and "#3" not in said
    assert "#3 proposed  Log in" in project.dk("status")
    assert "#1 proposed" not in project.dk("status")


def test_an_epic_where_nothing_waits_has_nothing_to_accept(
    project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    project.configure(coder=HELLO)
    written(project, monkeypatch, "Greet", epic="Manners")
    project.dk("approve", "1")

    assert "no ticket of epic 'Manners' waits" in project.refused("approve", "--epic", "Manners")


def test_an_agent_accepts_no_epic(project: Project, monkeypatch: pytest.MonkeyPatch) -> None:
    project.configure(coder=HELLO)
    written(project, monkeypatch, "Greet", epic="Manners")
    monkeypatch.setenv("DK_AGENT", "principal-1")

    assert "only the user" in project.refused("approve", "--epic", "Manners")


def test_the_principal_is_told_its_tickets_wait_for_the_user(project: Project) -> None:
    project.configure(coder=HELLO, principal="pathlib.Path('brief.txt').write_text(prompt)")

    project.dk("talk")

    brief = (project.root / "brief.txt").read_text()
    assert "waits until the user accepts it" in brief and 'approve --epic "NAME"' in brief
    assert len(brief.split()) < 600
