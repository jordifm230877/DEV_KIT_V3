"""An agent that has given its answer and then says nothing more has finished, even while
its program goes on running.

`claude -p` does not end while a command it started in the background runs. A verifier left
a web server running after its `RESULT:` line: the ticket waited five minutes, until the
server was ended by hand, and would have waited the 90 of the time limit, after which the
answer was thrown away (terastation ticket #369, 2026-12-08)."""

from __future__ import annotations

import time

import pytest
from conftest import Project

from dk import child

# Answers, and then waits for something it started that never ends.
LINGERS = (
    "import subprocess, time\n"
    "pathlib.Path('greeting.txt').write_text('hello\\n')\n"
    "subprocess.Popen(['sleep', '60'])\n"
    "print('RESULT: done', flush=True)\n"
    "time.sleep(60)"
)

# Answers and ends, leaving behind something it started that still holds its output.
LEAVES = (
    "import subprocess\n"
    "pathlib.Path('greeting.txt').write_text('hello\\n')\n"
    "subprocess.Popen(['sleep', '60'])\n"
    "print('RESULT: done')"
)

# Quotes an answer in the middle of its work, as one that repeats its instructions does.
QUOTES = (
    "import time\n"
    "print('I must end with this line:\\nRESULT: done\\nNow the work.', flush=True)\n"
    "time.sleep(1.5)\n"
    "pathlib.Path('greeting.txt').write_text('hello\\n')\n"
    "print('RESULT: done')"
)


def test_an_agent_that_lingers_after_its_answer_is_taken_as_finished(
    project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(child, "_QUIET", 0.3)
    project.configure(coder=LINGERS)
    project.dk("add", "Greet", "--spec", "Create greeting.txt.")
    began = time.monotonic()

    project.dk("run")

    assert project.merged("greeting.txt") == "hello\n"
    assert time.monotonic() - began < 30


def test_an_answer_quoted_in_the_middle_of_the_work_does_not_end_it(
    project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(child, "_QUIET", 0.3)
    project.configure(coder=QUOTES)
    project.dk("add", "Greet", "--spec", "Create greeting.txt.")

    project.dk("run")

    assert project.merged("greeting.txt") == "hello\n"


def test_an_agent_that_ends_leaving_something_running_is_not_waited_for(
    project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Not seen in a real project: found while reading the code for the case above, and
    shown by trying it. Nothing looked at the clock once the agent itself had ended."""
    monkeypatch.setattr(child, "_QUIET", 0.3)
    project.configure(coder=LEAVES)
    project.dk("add", "Greet", "--spec", "Create greeting.txt.")
    began = time.monotonic()

    project.dk("run")

    assert project.merged("greeting.txt") == "hello\n"
    assert time.monotonic() - began < 30
