"""The project's whole test suite is run when an epic is closed, and only then: the epic
closes once it passes, and what fails becomes a ticket of that epic."""

from __future__ import annotations

import json
import sys

import pytest
from conftest import Project
from test_talk import PRINCIPAL

HELLO = "pathlib.Path('greeting.txt').write_text('hello\\n')\nprint('RESULT: done')"
# Its first ticket leaves the cake out; told that the suite fails, it bakes it.
FORGETS = (
    "fixing = 'the cake is missing' in prompt\n"
    "pathlib.Path('cake.txt' if fixing else 'greeting.txt').write_text('hello\\n')\n"
    "pathlib.Path(sys.argv[0]).with_name(f'told-{fixing}.txt').write_text(prompt)\n"
    "print('RESULT: done')"
)
SUITE = """\
import pathlib, sys
with pathlib.Path(__file__).with_name("suite-ran.txt").open("a") as ran:
    ran.write("ran\\n")
if not pathlib.Path("cake.txt").exists():
    sys.exit("the cake is missing")
"""


PASSES = SUITE.split("if not")[0]


def suite(project: Project, needs_cake: bool) -> str:
    """The settings of a project that says what its whole test suite is."""
    tools = project.root.parent / "tools"
    tools.mkdir(exist_ok=True)
    (tools / "suite.py").write_text(SUITE if needs_cake else PASSES)
    return f"[checks.epic]\nall = {json.dumps([sys.executable, str(tools / 'suite.py')])}\n"


def runs(project: Project) -> int:
    ran = project.root.parent / "tools" / "suite-ran.txt"
    return len(ran.read_text().splitlines()) if ran.exists() else 0


def test_an_epic_closes_once_the_whole_test_suite_has_passed(project: Project) -> None:
    project.configure(coder=HELLO, settings=suite(project, needs_cake=False))
    project.dk("add", "Greet", "--spec", "Say hello.", "--epic", "Manners")
    project.dk("run")
    assert runs(project) == 0, "no ticket has the whole suite run on its work"

    said = project.dk("close", "Manners")
    waiting = project.dk("status")
    project.dk("run")

    assert "#2 written" in said and "whole test suite" in said
    assert "closed" not in waiting and "#2 suite  Close Manners" in waiting
    assert runs(project) == 1
    assert "Manners  closed" in project.dk("status")
    assert "epic 'Manners' is closed" in project.refused(
        "add", "Bow", "--spec", "b", "--epic", "Manners"
    )


def test_what_fails_in_the_suite_becomes_a_ticket_of_the_epic(project: Project) -> None:
    project.configure(coder=FORGETS, tester="pass", settings=suite(project, needs_cake=True))
    project.dk("add", "Greet", "--spec", "Say hello.", "--epic", "Manners", "--no-behaviour-tests")
    project.dk("run")
    project.dk("close", "Manners")

    project.dk("run")

    fix = project.dk("show", "3")
    assert "Epic: Manners" in fix and "the cake is missing" in fix
    assert "no behaviour tests" in fix, "it goes straight to the coder"
    assert "the whole test suite failed: #3 written" in project.dk("show", "2")
    assert project.merged("cake.txt") == "hello\n"
    assert runs(project) == 2, "it is run again once the fix is merged"
    assert "Manners  closed" in project.dk("status")


def test_an_epic_being_closed_is_not_closed_twice(project: Project) -> None:
    project.configure(coder=HELLO, settings=suite(project, needs_cake=False))
    project.dk("add", "Greet", "--spec", "Say hello.", "--epic", "Manners")
    project.dk("run")
    project.dk("close", "Manners")

    assert "#2 is not finished" in project.refused("close", "Manners")


def test_closing_an_epic_after_its_suite_has_its_work_documented(project: Project) -> None:
    documenter = "print('RESULT: done')"
    settings = suite(project, needs_cake=False)
    project.configure(coder=HELLO, documenter=documenter, settings=settings)
    project.dk("add", "Greet", "--spec", "Say hello.", "--epic", "Manners")
    project.dk("run")
    project.dk("close", "Manners")

    project.dk("run")

    assert "#3 done  Documentation" in project.dk("status")


def test_an_epic_whose_closing_is_given_up_while_the_suite_runs_stays_open(
    project: Project,
) -> None:
    settings = suite(project, needs_cake=True)
    slow = project.root.parent / "tools" / "suite.py"
    slow.write_text("import time\ntime.sleep(1)\n" + slow.read_text())
    talk = PRINCIPAL + (
        "dk('close', 'Manners')\ntime.sleep(0.5)\ndk('cancel', '2')\ntime.sleep(1.5)\n"
    )
    project.configure(coder=HELLO, principal=talk, settings=settings)
    project.dk("add", "Greet", "--spec", "Say hello.", "--epic", "Manners")
    project.dk("run")

    project.dk("talk")

    status = project.dk("status")
    assert runs(project) == 1 and "#2 cancelled" in status
    assert "closed" not in status and "#3" not in status, "nothing is written for a suite given up"


def test_an_epic_is_not_closed_over_a_ticket_that_came_while_its_suite_ran(
    project: Project,
) -> None:
    """Closed, it left the board with a proposal in it that the user had not been shown."""
    settings = suite(project, needs_cake=False)
    tool = project.root.parent / "tools" / "suite.py"
    spec = "Wanted: a bow. Acceptance criteria: - it is so. Out of scope: the rest."
    dk = [sys.executable, "-m", "dk", "--project", str(project.root)]
    proposes = [*dk, "propose", "Bow", "--spec", spec, "--epic", "Manners"]
    tool.write_text(f"import subprocess\nsubprocess.run({proposes!r}, check=True)\n{PASSES}")
    project.configure(coder=HELLO, settings=settings)
    project.dk("add", "Greet", "--spec", "Say hello.", "--epic", "Manners")
    project.dk("run")
    project.dk("close", "Manners")

    project.dk("run")

    status = project.dk("status")
    assert "#3 proposed  Bow" in status and "closed" not in status
    assert "#2 suite  Close Manners  waits for #3" in status

    tool.write_text(PASSES)
    project.dk("reject", "3", "--note", "no need")
    project.dk("run")

    assert "Manners  closed" in project.dk("status")


def test_what_a_failing_suite_left_in_its_copy_is_kept_for_whoever_fixes_it(
    project: Project,
) -> None:
    """A real suite named only the log of the group that failed, a file in the copy the
    program had thrown away: the coder ran the group again to learn which test it was."""
    settings = suite(project, needs_cake=True)
    tools = project.root.parent / "tools"
    leaves = "pathlib.Path('details.log').write_text('the oven was cold')\n"
    (tools / "suite.py").write_text(SUITE.replace("if not", leaves + "if not"))
    reads = (
        "import re\n"
        "copy = re.search(r'still in (\\S+) until', prompt)\n"
        "if copy:\n"
        "    found = (pathlib.Path(copy[1]) / 'details.log').read_text()\n"
        "    pathlib.Path(sys.argv[0]).with_name('found.txt').write_text(found)\n" + FORGETS
    )
    project.configure(coder=reads, settings=settings)
    project.dk("add", "Greet", "--spec", "Say hello.", "--epic", "Manners", "--no-behaviour-tests")
    project.dk("run")
    project.dk("close", "Manners")

    project.dk("run")

    assert (tools / "found.txt").read_text() == "the oven was cold"
    assert "Manners  closed" in project.dk("status")
    copies = project.root / ".devkit" / "work"
    assert not list(copies.glob("ticket-*")), "no copy is left once the suite has passed"


def test_the_copy_of_a_failing_suite_goes_when_closing_the_epic_is_given_up(
    project: Project,
) -> None:
    stuck = (
        "if 'the cake is missing' in prompt:\n"
        "    print('RESULT: blocked: no oven')\n"
        "    sys.exit()\n" + HELLO
    )
    project.configure(coder=stuck, settings=suite(project, needs_cake=True))
    project.dk("add", "Greet", "--spec", "Say hello.", "--epic", "Manners", "--no-behaviour-tests")
    project.dk("run")
    project.dk("close", "Manners")
    project.dk("run")
    copy = project.root / ".devkit" / "work" / "ticket-2"
    kept = copy.exists()

    project.dk("cancel", "2")
    project.dk("run")

    assert kept, "it is there while the fix is not made"
    assert not copy.exists()
    assert "ticket/2" not in project.git("branch", "--list")


def closed_as_settings_change(project: Project, change: str) -> str:
    """Close an epic whose suite fails; as its coder works, the project's settings, in `text`,
    are changed and committed. Returns what the closing's ticket says in the end."""
    toml = project.root / "devkit.toml"
    does = f"""
fixing = 'the cake is missing' in prompt
pathlib.Path('mended.txt' if fixing else 'greeting.txt').write_text('x')
if fixing:
    import subprocess
    root = pathlib.Path({str(project.root)!r})
    text = (root / 'devkit.toml').read_text()
    (root / 'devkit.toml').write_text({change})
    subprocess.run(['git', 'commit', '-qam', 'other settings'], cwd=root, check=True)
print('RESULT: done')
"""
    project.configure(coder=does, settings=suite(project, needs_cake=True))
    settings = toml.read_text()
    project.dk("add", "Greet", "--spec", "Say hello.", "--epic", "Manners")
    project.dk("run")
    project.dk("close", "Manners")
    project.dk("run")
    toml.write_text(settings)
    return project.dk("show", "2") + project.dk("status")


def test_the_suite_run_is_the_one_that_the_project_has_by_then(project: Project) -> None:
    """A real `dk` ran the one it had read as it started, whose file was gone by then, and a
    coder was asked to make it pass."""
    (project.root.parent / "tools").mkdir(exist_ok=True)
    (project.root.parent / "tools" / "other.py").write_text(PASSES)

    said = closed_as_settings_change(project, "text.replace('suite.py', 'other.py')")

    assert "Manners  closed" in said and runs(project) == 2


@pytest.mark.parametrize(
    ("change", "why"),
    [
        ("'max_attempts = ' + text", "cannot be read"),
        ("text.replace('[checks.epic]', '[checks.behaviour]')", "no [checks.epic]"),
    ],
)
def test_an_epic_is_not_closed_when_its_suite_cannot_be_told(
    project: Project, change: str, why: str
) -> None:
    said = closed_as_settings_change(project, change)

    assert "#2 stopped at suite" in said and why in said and "Manners  closed" not in said
    assert runs(project) == 1 and "#4" not in said, "there is nothing for a coder to mend"
