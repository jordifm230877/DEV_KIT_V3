"""A computer may have a team of its own for a project, and its own time limits: a weaker
one works with fewer agents and needs longer. What proves the work stays the project's."""

from __future__ import annotations

import json
import sys

from conftest import Project

DONE = "pathlib.Path('hello.txt').write_text('hello')\nprint('RESULT: done')"
APPROVES = "print('RESULT: approved')"


def here(project: Project, text: str) -> None:
    """Write this computer's own settings for the project, where Git does not see them."""
    project.dk("status")
    (project.root / ".devkit" / "computer.toml").write_text(text)


def agent(project: Project, name: str, role: str) -> str:
    command = json.dumps([sys.executable, str(project.root.parent / "tools" / f"{role}.py")])
    return f'[[agents]]\nname = "{name}"\nrole = "{role}"\ncommand = {command}\n'


def test_the_team_of_this_computer_does_the_work(project: Project) -> None:
    project.configure(coder=DONE, coders=3)
    here(project, agent(project, "only-coder", "coder"))
    project.dk("add", "Greet", "--spec", "Say hello.")

    project.dk("run")

    shown = project.dk("show", "1")
    assert "only-coder started" in shown and "coder-1" not in shown
    assert project.merged("hello.txt") == "hello"
    assert project.git("status", "--porcelain") == ""


def test_part_of_the_projects_team_is_refused(project: Project) -> None:
    project.configure(coder=DONE, verifier=APPROVES)
    here(project, agent(project, "only-coder", "coder"))
    project.dk("add", "Greet", "--spec", "Say hello.")

    said = project.refused("run")

    assert "verifier" in said and "computer.toml" in said
    assert project.merged("hello.txt") is None


def test_a_team_with_a_role_the_project_has_not_is_refused(project: Project) -> None:
    project.configure(coder=DONE)
    here(project, agent(project, "c", "coder") + agent(project, "extra", "verifier"))

    said = project.refused("run")

    assert "verifier" in said and "computer.toml" in said


WAITS = "import time\ntime.sleep(1)\n"


def test_a_computer_with_the_principal_alone_carries_no_ticket_out(project: Project) -> None:
    project.configure(coder=DONE, tester=DONE, auditor=DONE, principal=WAITS)
    here(project, agent(project, "principal-1", "principal"))
    project.dk("add", "Greet", "--spec", "Say hello.")

    for command in ("run", "night"):
        said = project.refused(command)
        assert "Principal alone" in said and "another computer" in said
    project.dk("talk")

    assert "#1 specify" in project.dk("status")
    assert "started" not in project.dk("show", "1") and "skipped" not in project.dk("show", "1")


def test_a_computer_with_the_principal_alone_asks_for_what_the_projects_team_does(
    project: Project,
) -> None:
    project.configure(coder=DONE, auditor=DONE, principal=WAITS)
    here(project, agent(project, "principal-1", "principal"))

    project.dk("audit", "security")

    assert "#1 audit" in project.dk("status")


def test_a_computer_with_the_principal_alone_is_not_told_it_lacks_a_coder(
    project: Project,
) -> None:
    project.configure(coder=DONE, principal=WAITS)
    here(project, agent(project, "principal-1", "principal"))

    assert "coder" not in project.dk("check")


def test_this_computer_may_give_jobs_longer_or_shorter(project: Project) -> None:
    project.configure(coder="import time\ntime.sleep(5)\n" + DONE, max_attempts=1)
    here(project, "agent_minutes = 0.01\n")
    project.dk("add", "Greet", "--spec", "Say hello.")

    project.dk("run")

    assert "cut off after 0.01 minutes" in project.dk("show", "1")


def test_this_computer_may_give_checks_longer_or_shorter(project: Project) -> None:
    project.configure(coder=DONE, check="import time\ntime.sleep(5)", max_attempts=1)
    here(project, "check_minutes = 0.01\n")
    project.dk("add", "Greet", "--spec", "Say hello.")

    project.dk("run")

    assert "cut off after 0.01 minutes" in project.dk("show", "1")


def test_what_proves_the_work_cannot_be_set_for_one_computer(project: Project) -> None:
    project.configure(coder=DONE)
    here(project, 'max_attempts = 9\n[checks]\nunit = ["true"]\n')

    said = project.refused("run")

    assert "max_attempts" in said and "checks" in said and "computer.toml" in said


def test_without_settings_of_its_own_a_computer_has_the_projects(project: Project) -> None:
    project.configure(coder=DONE)
    here(project, "")
    project.dk("add", "Greet", "--spec", "Say hello.")

    project.dk("run")

    assert "coder-1 started" in project.dk("show", "1")
