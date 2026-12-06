"""A project kept by a server is worked by one computer at a time, the one that holds its
turn, and its code travels between computers through its Git remote."""

from __future__ import annotations

import os
import subprocess
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest
from conftest import GIT, Project, new_key

from dk import central, config, keeping

DONE = "pathlib.Path('hello.txt').write_text('hello')\nprint('RESULT: done')"
ASKS = "print('RESULT: question: which colour?')"


@pytest.fixture
def project(project: Project) -> Project:
    if not project.server:
        pytest.skip("about a project kept by a server")
    project.configure(coder=DONE)
    project.git("push", "-q", "origin", "main")
    return project


def coder(project: Project, body: str) -> None:
    """Have the stand-in for the coder do something else from now on, on every computer."""
    script = project.root.parent / "tools" / "coder.py"
    script.write_text(f"import sys, pathlib\nprompt = sys.stdin.read()\n{body}\n")


class Laptop:
    """Another computer with the same project: a clone from the remote and a key of its own."""

    def __init__(self, project: Project, served: tuple[str, str, str]) -> None:
        address, database, _ = served
        self.project = Project(project.root.parent / "laptop", project._capsys)
        project.git("clone", "-q", str(project.root.parent / "remote.git"), str(self.project.root))
        self._keys = project.root.parent / "laptop-keys.toml"
        with self.here():
            central.keep(address, new_key(database, "laptop"))

    @contextmanager
    def here(self) -> Iterator[Project]:
        """What is done meanwhile is done from the laptop."""
        desk = os.environ["DK_KEYS"]
        os.environ["DK_KEYS"] = str(self._keys)
        try:
            yield self.project
        finally:
            os.environ["DK_KEYS"] = desk

    def takes_the_turn(self, seconds: float = 60) -> str:
        """Ask for the turn as `dk` does. Returns the computer that has it instead, if any."""
        served = config.server(self.project.root)
        assert served
        with self.here():
            return str(central.Project(*served)("take_turn", seconds)[0][0])


@pytest.fixture
def laptop(project: Project, served: tuple[str, str, str]) -> Laptop:
    return Laptop(project, served)


def remote(project: Project, *args: str) -> str:
    there = project.root.parent / "remote.git"
    return subprocess.run([*GIT, *args], cwd=there, capture_output=True, text=True).stdout


def test_a_project_is_not_worked_while_another_computer_has_its_turn(
    project: Project, laptop: Laptop
) -> None:
    project.dk("add", "Greet", "--spec", "Say hello.")
    assert laptop.takes_the_turn() == ""

    said = project.refused("run")

    assert "laptop" in said and "#1 specify" not in said
    assert project.merged("hello.txt") is None


def test_the_turn_is_given_back_when_the_work_ends(project: Project, laptop: Laptop) -> None:
    project.dk("add", "Greet", "--spec", "Say hello.")
    project.dk("run")

    assert laptop.takes_the_turn() == ""


def test_a_turn_that_is_not_renewed_is_lost(project: Project, laptop: Laptop) -> None:
    project.dk("add", "Greet", "--spec", "Say hello.")
    laptop.takes_the_turn(seconds=0.3)
    time.sleep(0.4)

    project.dk("run")

    assert project.merged("hello.txt") == "hello"


def test_asking_again_keeps_the_turn_for_longer(project: Project, laptop: Laptop) -> None:
    laptop.takes_the_turn(seconds=0.3)
    assert laptop.takes_the_turn(seconds=60) == ""
    time.sleep(0.4)

    assert "laptop" in project.refused("run")


def test_the_turn_is_renewed_for_as_long_as_the_work_lasts(
    project: Project, laptop: Laptop
) -> None:
    project.dk("status")
    with keeping.working(project.root, project.root / ".devkit", lasts=0.6):
        time.sleep(1.5)
        assert laptop.takes_the_turn() == "tests"
    assert laptop.takes_the_turn() == ""


def test_the_night_shift_leaves_its_tickets_to_the_computer_that_has_the_turn(
    project: Project, laptop: Laptop
) -> None:
    project.configure(coder=DONE, auditor="print('RESULT: done')")
    laptop.takes_the_turn()

    said = project.dk("night")

    assert "laptop" in said and "it will carry these out" in said


def test_a_merged_ticket_is_sent_to_the_remote(project: Project) -> None:
    project.dk("add", "Greet", "--spec", "Say hello.")

    project.dk("run")

    assert remote(project, "show", "main:hello.txt") == "hello"


def test_a_remote_by_another_name_serves_when_it_is_the_only_one(project: Project) -> None:
    project.git("remote", "rename", "origin", "home")
    project.dk("add", "Greet", "--spec", "Say hello.")

    project.dk("run")

    assert remote(project, "show", "main:hello.txt") == "hello"


def test_what_another_computer_merged_is_brought_before_the_work_starts(
    project: Project, laptop: Laptop
) -> None:
    project.dk("add", "Greet", "--spec", "Say hello.")
    with laptop.here() as there:
        there.dk("run")
    builds_on = "pathlib.Path('thanks.txt').write_text(pathlib.Path('hello.txt').read_text() + '!')"
    coder(project, builds_on + "\nprint('RESULT: done')")
    project.dk("add", "Thank", "--spec", "Say thanks.")

    project.dk("run")

    assert project.merged("thanks.txt") == "hello!"


def test_a_project_without_a_remote_is_not_worked(project: Project) -> None:
    project.git("remote", "remove", "origin")
    project.dk("add", "Greet", "--spec", "Say hello.")

    said = project.refused("run")

    assert "remote" in said and project.merged("hello.txt") is None


def test_a_project_that_went_its_own_way_is_not_worked_and_keeps_no_turn(
    project: Project, laptop: Laptop
) -> None:
    for one in (laptop.project, project):
        (one.root / f"{one.root.name}.txt").write_text("notes\n")
        one.git("add", f"{one.root.name}.txt")
        one.git("commit", "-qm", "notes")
    laptop.project.git("push", "-q", "origin", "main")
    project.dk("add", "Greet", "--spec", "Say hello.")

    said = project.refused("run")

    assert "remote" in said and not (project.root / "laptop.txt").exists()
    assert laptop.takes_the_turn() == ""


def test_a_merge_that_cannot_be_sent_stops_the_ticket_until_it_can(project: Project) -> None:
    there = project.root.parent / "remote.git"
    away = "import shutil\nshutil.move({!r}, {!r})\n".format(str(there), str(there) + ".away")
    coder(project, away + DONE)
    project.dk("add", "Greet", "--spec", "Say hello.")

    project.dk("run")

    assert "#1 stopped at merge" in project.dk("status")
    assert "could not be sent" in project.dk("show", "1")
    Path(str(there) + ".away").rename(there)
    project.dk("retry", "1")
    project.dk("run")
    assert "#1 done" in project.dk("status")
    assert remote(project, "show", "main:hello.txt") == "hello"


def test_a_ticket_begun_on_one_computer_is_left_to_it(project: Project, laptop: Laptop) -> None:
    coder(project, ASKS)
    project.dk("add", "Greet", "--spec", "Say hello.")
    project.dk("run")
    with laptop.here() as there:
        there.dk("retry", "1", "--note", "blue")

        there.dk("run")

        assert "on tests" in there.dk("status")
        assert there.dk("show", "1").count("coder-1 started") == 1
    assert "on tests" not in project.dk("status")
    coder(project, DONE)
    project.dk("run")
    assert "#1 done" in project.dk("status")
    with laptop.here() as there:
        assert "on tests" not in there.dk("status")
