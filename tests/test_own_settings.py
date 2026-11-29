"""A ticket's work is checked as its own `devkit.toml` says: a ticket that adds a check, or
says which component a file belongs to, is checked with what it brings."""

from __future__ import annotations

import json
import sys

from conftest import Project
from test_settings_files import included

NOTE = "settings: this work changes devkit.toml"


def _adds_a_check(project: Project) -> str:
    """A coder that writes a file and, where it is not there yet, a check that notes it ran."""
    tools = project.root.parent / "tools"
    tools.mkdir(exist_ok=True)
    (tools / "added.py").write_text(
        "import pathlib\n"
        "with pathlib.Path(__file__).with_name('ran.txt').open('a') as ran:\n"
        "    ran.write('ran\\n')\n"
    )
    line = f"added = {json.dumps([sys.executable, str(tools / 'added.py')])}\n"
    return (
        "number = prompt.split('Ticket #')[1].split(':')[0]\n"
        "pathlib.Path(f'{number}.txt').write_text('new\\n')\n"
        "settings = pathlib.Path('devkit.toml')\n"
        "if 'added' not in settings.read_text():\n"
        f"    settings.write_text(settings.read_text() + {line!r})\n"
        "print('RESULT: done')"
    )


def test_a_check_that_a_ticket_adds_is_run_on_it_and_on_those_after_it(project: Project) -> None:
    """A real ticket added the rule that said whose its behaviour test was; it was checked
    by the rules read when the work started, which sent the test to every component."""
    project.configure(coder=_adds_a_check(project))
    project.dk("add", "One", "--spec", "a")
    project.dk("add", "Two", "--spec", "b", "--after", "1")

    project.dk("run")

    assert (project.root.parent / "tools" / "ran.txt").read_text().count("ran") >= 2
    assert "#1 done" in project.dk("status") and "#2 done" in project.dk("status")
    assert NOTE in project.dk("show", "1") and NOTE not in project.dk("show", "2")


def test_a_ticket_that_leaves_the_checks_alone_says_nothing_of_them(project: Project) -> None:
    project.configure(coder="pathlib.Path('a.txt').write_text('a')\nprint('RESULT: done')")
    project.dk("add", "One", "--spec", "a")

    project.dk("run")

    assert "#1 done" in project.dk("status") and NOTE not in project.dk("show", "1")


def test_settings_that_a_ticket_broke_fail_its_checks(project: Project) -> None:
    breaks = "pathlib.Path('devkit.toml').write_text('[checks\\n')\nprint('RESULT: done')"
    project.configure(coder=breaks, max_attempts=1)
    project.dk("add", "One", "--spec", "a")

    project.dk("run")

    shown = project.dk("show", "1")
    assert "the settings in this work cannot be read" in shown and "devkit.toml: " in shown
    assert project.merged("devkit.toml") != "[checks\n"


def test_a_ticket_that_changes_a_file_the_settings_name_has_it_said(project: Project) -> None:
    """Said of what the ticket itself changed: one that only lacks what the project gained
    meanwhile changed nothing."""
    adds = (
        "pathlib.Path('conf/more.toml').write_text('check_minutes = 5\\n')\nprint('RESULT: done')"
    )
    project.configure(coder=adds, settings='include = ["conf/more.toml"]')
    included(project, "conf/more.toml", "check_minutes = 7\n")
    project.dk("add", "One", "--spec", "a")

    project.dk("run")

    assert "settings: this work changes conf/more.toml" in project.dk("show", "1")
    assert "#1 done" in project.dk("status")
