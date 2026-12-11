"""How long each check took is kept in the ticket's history, for whoever looks for where
the time of the tests goes."""

from __future__ import annotations

import re

from conftest import Project
from test_close_suite import suite

from dk import checks

HELLO = "pathlib.Path('greeting.txt').write_text('hello\\n')\nprint('RESULT: done')"
LEARNS = (
    "said = 'hello' if 'it must say hello' in prompt else 'hi'\n"
    "pathlib.Path('greeting.txt').write_text(said + '\\n')\nprint('RESULT: done')"
)
SLOW = "import time\ntime.sleep(1.1)"
HELLO_ONLY = (
    "if 'hello' not in pathlib.Path('greeting.txt').read_text():\n    sys.exit('it must say hello')"
)


def test_a_tickets_history_says_how_long_each_of_its_checks_took(project: Project) -> None:
    project.configure(coder=HELLO, check=SLOW)
    project.dk("add", "Greet", "--spec", "Say hello.", "--no-behaviour-tests")

    project.dk("run")

    (took,) = re.findall(r"checks took: (.*)", project.dk("show", "1"))
    name, seconds, unit = took.split()
    assert (name, unit) == ("unit", "s") and 1 <= int(seconds) < 30


def test_a_check_that_failed_is_not_timed(project: Project) -> None:
    project.configure(coder=LEARNS, check=HELLO_ONLY)
    project.dk("add", "Greet", "--spec", "Say hello.", "--no-behaviour-tests")

    project.dk("run")

    shown = project.dk("show", "1")
    assert "it must say hello" in shown, "the first attempt failed its check"
    assert len(re.findall(r"checks took: unit \d+ s", shown)) == shown.count("checks took") == 1


def test_the_close_of_an_epic_says_how_long_its_whole_suite_took(project: Project) -> None:
    project.configure(coder=HELLO, settings=suite(project, needs_cake=False))
    project.dk("add", "Greet", "--spec", "Say hello.", "--epic", "Manners", "--no-behaviour-tests")
    project.dk("run")
    project.dk("close", "Manners")

    project.dk("run")

    assert re.search(r"checks took: all \d+ s", project.dk("show", "2"))


def test_what_the_checks_took_is_told_check_by_check() -> None:
    said = [
        checks.took({"unit": 9.6, "behaviour run": 100.2}),
        checks.took({"unit": 60}),
        checks.took({"unit": 20}),
    ]

    assert said[0] == "checks took: unit 10 s, behaviour run 100 s"
    assert checks.times(said).splitlines() == [
        "unit: usually 20 s, at most 60 s, of 3 timed",
        "behaviour run: usually 100 s, at most 100 s, of 1 timed",
    ]
    assert checks.times([]) == ""
