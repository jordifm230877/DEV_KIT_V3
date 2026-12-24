"""A project kept by a server is worked from several computers at once, each on the tickets
it took, and its code travels between them through its Git remote."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest
from conftest import GIT, Project, Site, new_key
from test_board import watch
from test_page import LOOKS, board

from dk import central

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
        self.keys = project.root.parent / "laptop-keys.toml"
        with self.here():
            central.keep(address, new_key(database, "laptop"))

    @contextmanager
    def here(self) -> Iterator[Project]:
        """What is done meanwhile is done from the laptop."""
        desk = os.environ["DK_KEYS"]
        os.environ["DK_KEYS"] = str(self.keys)
        try:
            yield self.project
        finally:
            os.environ["DK_KEYS"] = desk

    def takes(self, ticket: int) -> bool:
        """Ask for a ticket as `dk` does before working on it. Returns whether it was given."""
        with self.here() as there:
            return there.tickets().claim(ticket)


@pytest.fixture
def laptop(project: Project, served: tuple[str, str, str]) -> Laptop:
    return Laptop(project, served)


def remote(project: Project, *args: str) -> str:
    there = project.root.parent / "remote.git"
    return subprocess.run([*GIT, *args], cwd=there, capture_output=True, text=True).stdout


def test_two_computers_work_a_project_at_once_each_on_its_own_ticket(
    project: Project, laptop: Laptop
) -> None:
    """While this computer's coder is on the first ticket, the laptop is started: it takes
    the second, merges it and sends it, and this computer merges the first on top of that."""
    there = [sys.executable, "-m", "dk", "--project", str(laptop.project.root), "run"]
    env = os.environ | {"DK_KEYS": str(laptop.keys)}
    coder(
        project,
        "import subprocess\n"
        "if 'Say hello.' in prompt:\n"
        f"    done = subprocess.run({there!r}, env={env!r}, capture_output=True, text=True)\n"
        "    pathlib.Path(sys.argv[0]).with_name('laptop.txt').write_text(done.stdout)\n"
        "    pathlib.Path('hello.txt').write_text('hello')\n"
        "else:\n"
        "    pathlib.Path('thanks.txt').write_text('thanks')\n"
        "print('RESULT: done')",
    )
    project.dk("add", "Greet", "--spec", "Say hello.")
    project.dk("add", "Thank", "--spec", "Say thanks.")

    project.dk("run")

    said = (project.root.parent / "tools" / "laptop.txt").read_text()
    assert "#2 merge passed" in said and "#1" not in said
    assert "#1 done" in project.dk("status") and "#2 done" in project.dk("status")
    assert project.dk("show", "2").count("coder-1 started") == 1
    assert remote(project, "show", "main:hello.txt") == "hello"
    assert remote(project, "show", "main:thanks.txt") == "thanks"


def test_a_ticket_starts_from_what_another_computer_merged_meanwhile(
    project: Project, laptop: Laptop
) -> None:
    """The third ticket follows the second, which the laptop merges while this computer
    is still on the first: its copy is made from a main branch brought for it."""
    there = [sys.executable, "-m", "dk", "--project", str(laptop.project.root), "run"]
    env = os.environ | {"DK_KEYS": str(laptop.keys)}
    project.configure(coder=DONE, coders=2)
    project.git("push", "-q", "origin", "main")
    coder(
        project,
        "import subprocess, time\n"
        "third = pathlib.Path(sys.argv[0]).with_name('third.txt')\n"
        "if 'Say hello.' in prompt:\n"
        f"    subprocess.run({there!r}, env={env!r}, capture_output=True)\n"
        "    deadline = time.monotonic() + 20\n"
        "    while not third.exists() and time.monotonic() < deadline:\n"
        "        time.sleep(0.05)\n"
        "    pathlib.Path('hello.txt').write_text('hello')\n"
        "elif 'Say thanks.' in prompt:\n"
        "    pathlib.Path('thanks.txt').write_text('thanks')\n"
        "else:\n"
        "    third.touch()\n"
        "    pathlib.Path('more.txt').write_text(pathlib.Path('thanks.txt').read_text() + '!')\n"
        "print('RESULT: done')",
    )
    project.dk("add", "Greet", "--spec", "Say hello.")
    project.dk("add", "Thank", "--spec", "Say thanks.")
    project.dk("add", "More", "--spec", "Say more.", "--after", "2")
    assert project.tickets().claim(1) and project.tickets().claim(3)

    project.dk("run")

    assert project.merged("more.txt") == "thanks!"
    assert project.dk("show", "3").count("started") == 1


def test_a_ticket_is_given_to_the_first_computer_that_asks(
    project: Project, laptop: Laptop
) -> None:
    project.dk("add", "Greet", "--spec", "Say hello.")

    assert laptop.takes(1) and laptop.takes(1)

    assert not project.tickets().claim(1)
    project.dk("run")
    assert "on laptop" in project.dk("status")
    assert project.merged("hello.txt") is None


def test_work_on_the_whole_project_is_done_by_one_computer_at_a_time(
    project: Project, laptop: Laptop
) -> None:
    wrote = "pathlib.Path('docs').mkdir(exist_ok=True)\npathlib.Path('docs/it.md').write_text('it')"
    project.configure(coder=DONE, auditor=DONE, documenter=wrote + "\nprint('RESULT: done')")
    project.dk("audit", "security")
    project.dk("document")
    project.dk("add", "Greet", "--spec", "Say hello.")
    assert laptop.takes(1)

    project.dk("run")

    assert "documenter-1 started" not in project.dk("show", "2")
    assert "#3 done" in project.dk("status"), "a ticket is no work on the whole project"
    with laptop.here() as there:
        there.dk("pause", "1")
    project.dk("run")
    assert "documenter-1 started" in project.dk("show", "2")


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


def test_a_project_that_went_its_own_way_is_not_worked(project: Project, laptop: Laptop) -> None:
    for one in (laptop.project, project):
        (one.root / f"{one.root.name}.txt").write_text("notes\n")
        one.git("add", f"{one.root.name}.txt")
        one.git("commit", "-qm", "notes")
    laptop.project.git("push", "-q", "origin", "main")
    project.dk("add", "Greet", "--spec", "Say hello.")

    said = project.refused("run")

    assert "remote" in said and not (project.root / "laptop.txt").exists()


def test_a_ticket_stops_at_its_merge_while_the_remote_cannot_be_reached(project: Project) -> None:
    there = project.root.parent / "remote.git"
    away = "import shutil\nshutil.move({!r}, {!r})\n".format(str(there), str(there) + ".away")
    coder(project, away + DONE)
    project.dk("add", "Greet", "--spec", "Say hello.")

    project.dk("run")

    assert "#1 stopped at merge" in project.dk("status")
    assert "could not be brought" in project.dk("show", "1")
    Path(str(there) + ".away").rename(there)
    project.dk("retry", "1")
    project.dk("run")
    assert remote(project, "show", "main:hello.txt") == "hello"


def test_a_merge_that_cannot_be_sent_is_taken_back_and_done_again_on_what_came_since(
    project: Project, laptop: Laptop
) -> None:
    refuses = project.root.parent / "remote.git" / "hooks" / "pre-receive"
    refuses.write_text("#!/bin/sh\nexit 1\n")
    refuses.chmod(0o755)
    project.dk("add", "Greet", "--spec", "Say hello.")

    project.dk("run")

    assert "#1 stopped at merge" in project.dk("status")
    assert "could not be sent" in project.dk("show", "1")
    assert project.merged("hello.txt") is None
    refuses.unlink()
    (laptop.project.root / "notes.txt").write_text("notes\n")
    laptop.project.git("add", "notes.txt")
    laptop.project.git("commit", "-qm", "notes")
    laptop.project.git("push", "-q", "origin", "main")
    project.dk("retry", "1")
    project.dk("run")
    assert "#1 done" in project.dk("status")
    assert remote(project, "show", "main:hello.txt") == "hello"
    assert remote(project, "show", "main:notes.txt") == "notes\n"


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


def test_a_ticket_goes_on_without_behaviour_tests_from_the_computer_that_has_it(
    project: Project, laptop: Laptop
) -> None:
    """What its test-writer drafted is in the copy there, and would have gone on with it."""
    project.configure(coder=DONE, tester=ASKS)
    project.git("push", "-q", "origin", "main")
    laptop.project.git("pull", "-q")
    without = ("retry", "1", "--no-behaviour-tests")
    project.dk("add", "Greet", "--spec", "Say hello.")
    project.dk("run")

    with laptop.here() as there:
        assert "#1 is on tests" in there.refused(*without)
    project.dk(*without)
    project.dk("run")

    assert "#1 done" in project.dk("status")


def test_the_page_lists_an_agent_on_the_ticket_its_own_computer_has(
    project: Project, laptop: Laptop, site: Site
) -> None:
    """Two computers call their coder the same; one cut off left its name on a ticket."""
    project.dk("add", "First", "--spec", "Write the first.", "--no-behaviour-tests")
    project.dk("add", "Second", "--spec", "Write the second.", "--no-behaviour-tests")
    with laptop.here() as there:
        there.tickets().claim(2)
        there.tickets().assign(2, "coder-1")
    coder(project, LOOKS)

    project.dk("run")

    seen = json.loads((project.root.parent / "tools" / "home.json").read_text())
    agents = board(project, site, seen)["agents"]
    assert [(one["computer"], one["ticket"]) for one in agents] == [("tests", 1)]


def test_same_named_coders_have_separate_rows_and_only_local_jobs_are_cleared(
    project: Project, laptop: Laptop
) -> None:
    project.dk("add", "First", "--spec", "Write the first.")
    project.dk("add", "Second", "--spec", "Write the second.")
    desk = project.tickets()
    assert desk.claim(1)
    desk.assign(1, "coder-1")
    project.dk("pause", "1")
    with laptop.here() as there:
        remote_tickets = there.tickets()
        assert remote_tickets.claim(2)
        remote_tickets.assign(2, "coder-1")
        remote_tickets.spend(2, (500, 40))
    second = desk.get(2)
    agents = watch(project).split("Tickets")[0].splitlines()
    assert any("coder-1" in row and "#1 First" in row and "laptop" not in row for row in agents)
    assert any("coder-1 on laptop" in row and "#2 Second" in row for row in agents)

    project.dk("run")

    agents = watch(project).split("Tickets")[0].splitlines()
    assert any("coder-1" in row and "free" in row for row in agents)
    assert any("coder-1 on laptop" in row and "#2 Second" in row for row in agents)
    assert desk.get(2) == second
    with laptop.here() as there:
        assert there.tickets().get(1).elsewhere == "tests"


def test_the_main_branch_is_brought_whatever_the_users_git_does_on_a_pull(
    project: Project, laptop: Laptop
) -> None:
    """With `pull.rebase` set, as the user has it, Git refused to bring anything into a
    folder with a change not committed: every ticket stopped at its merge."""
    project.dk("add", "Greet", "--spec", "Say hello.", "--no-behaviour-tests")
    project.dk("run")
    with laptop.here() as there:
        there.git("config", "pull.rebase", "true")
        (there.root / "README.md").write_text("a note not committed\n")
        coder(project, "pathlib.Path('more.txt').write_text('more')\nprint('RESULT: done')")
        there.dk("add", "More", "--spec", "Write more.", "--no-behaviour-tests")

        there.dk("run")

        assert "#2 done" in there.dk("status") and there.merged("hello.txt") == "hello"
