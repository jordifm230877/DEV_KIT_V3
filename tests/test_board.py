"""A view that keeps itself up to date: what each agent is doing and the tickets not finished."""

from __future__ import annotations

import fcntl
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import pytest
from conftest import Herdr, Project

HELLO = "pathlib.Path('greeting.txt').write_text('hello\\n')\nprint('RESULT: done')"
# A coder that, in the middle of its job, looks at the view the way the user's tab does.
LOOKS = """
import subprocess, time
out = pathlib.Path(sys.argv[0]).with_name("board.txt")
with out.open("w") as screen:
    view = subprocess.Popen(
        [sys.executable, "-m", "dk", "--project", {root!r}, "status", "--watch"], stdout=screen
    )
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline and "Tickets" not in out.read_text():
        time.sleep(0.05)
    view.terminate()
    view.wait()
pathlib.Path('greeting.txt').write_text('hello\\n')
print('RESULT: done')
"""


def board(project: Project) -> str:
    return (project.root.parent / "tools" / "board.txt").read_text()


def watch(project: Project) -> str:
    """The first screen of the view, as the user would see it."""
    command = [sys.executable, "-m", "dk", "--project", str(project.root), "status", "--watch"]
    view = subprocess.Popen(command, stdout=subprocess.PIPE, text=True)
    assert view.stdout is not None
    lines: list[str] = []
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline and not any("finished" in line for line in lines):
        lines.append(view.stdout.readline())
    view.terminate()
    view.wait()
    return "".join(lines)


def test_the_view_says_which_agent_is_on_which_ticket(project: Project) -> None:
    project.configure(
        coder=LOOKS.format(root=str(project.root)), verifier="print('RESULT: approved')"
    )
    project.dk("add", "Greet", "--spec", "Say hello.")

    project.dk("run")

    seen = board(project)
    assert seen.index("Agents") < seen.index("coder-1") < seen.index("Tickets")
    working = next(line for line in seen.splitlines() if "coder-1" in line)
    assert "#1 Greet" in working and "code" in working
    idle = next(line for line in seen.splitlines() if "verifier-1" in line)
    assert "free" in idle and "#1" not in idle


def test_nobody_is_shown_working_once_the_work_has_ended(project: Project) -> None:
    project.configure(coder=HELLO)
    project.dk("add", "Greet", "--spec", "Say hello.")
    project.dk("run")

    seen = watch(project)

    assert "free" in next(line for line in seen.splitlines() if "coder-1" in line)


@pytest.mark.parametrize("start", [("run",), ("talk",), ("night", "tickets")])
def test_starting_work_clears_an_interrupted_job_without_resuming_it(
    project: Project, start: tuple[str, ...]
) -> None:
    project.configure(coder=HELLO, principal="pass", auditor="pass")
    project.dk("audit", "suite")
    tickets = project.tickets()
    assert tickets.claim(1)
    tickets.assign(1, "auditor-1")
    tickets.spend(1, (12345, 67))
    project.dk("pause", "1")
    before = tickets.get(1)

    project.dk(*start)
    project.dk(*start)

    after = tickets.get(1)
    assert after.stopped and after.step == "audit" and after.note == before.note
    assert after.attempts == before.attempts
    assert not after.worker and not after.since and after.spent == (0, 0)
    assert "free" in next(line for line in watch(project).splitlines() if "auditor-1" in line)
    history = project.dk("show", "1")
    assert history.count("auditor-1 interrupted") == 1
    assert before.since and before.since in history and "12345 tokens in, 67 out" in history
    assert "auditor-1 started" not in history


def test_a_second_program_cannot_clear_a_live_job(project: Project) -> None:
    project.configure(coder=HELLO)
    project.dk("add", "Greet", "--spec", "Say hello.")
    tickets = project.tickets()
    assert tickets.claim(1)
    tickets.assign(1, "coder-1")
    with (project.root / ".devkit" / "running").open("a") as active:
        fcntl.flock(active, fcntl.LOCK_EX)
        project.dk("pause", "1")
        assert "already going on" in project.refused("run")
        assert "already going on" in project.dk("night", "tickets")
        assert "#1 Greet" in watch(project).split("Tickets")[0]
    assert tickets.get(1).worker == "coder-1"


def test_a_restart_finishes_recovery_if_only_the_history_was_written(project: Project) -> None:
    project.configure(coder=HELLO)
    project.dk("add", "Greet", "--spec", "Say hello.")
    tickets = project.tickets()
    assert tickets.claim(1)
    tickets.move(1, "check", 2, "", False)
    tickets.assign(1, "check unit")
    project.dk("pause", "1")
    tickets.record(1, f"check unit interrupted (started {tickets.get(1).since})")
    history = project.dk("show", "1")

    project.dk("run")

    assert not tickets.get(1).worker and tickets.get(1).attempts == 2
    assert project.dk("show", "1") == history


def test_the_view_lists_unfinished_tickets_and_only_counts_the_rest(project: Project) -> None:
    project.configure(coder=HELLO)
    project.dk("add", "Greet", "--spec", "Say hello.")
    project.dk("run")
    project.dk("add", "Old idea", "--spec", "x")
    project.dk("cancel", "2")
    project.dk("add", "Wave", "--spec", "Wave.", "--after", "1")

    seen = watch(project)

    assert "#3 specify  Wave" in seen
    assert "Greet" not in seen and "Old idea" not in seen
    assert "1 finished, 1 cancelled" in seen


def test_the_view_has_a_tab_of_its_own(project: Project, herdr: Herdr) -> None:
    project.configure(coder=HELLO)
    project.dk("add", "Greet", "--spec", "Say hello.")

    project.dk("run")

    calls = herdr.calls()
    labels = [call[call.index("--label") + 1] for call in calls if call[:2] == ["tab", "create"]]
    assert labels == ["status", "coder-1"]
    shown = [call for call in calls if call[:2] == ["pane", "run"]]
    assert shown[0][-2:] == ["status", "--watch"] and str(project.root) in shown[0]
    assert Path(shown[0][3]).name.startswith("python")


BOLD, DIM, OFF = "\033[1m", "\033[2m", "\033[0m"
GREEN, YELLOW, CYAN = "\033[32m", "\033[33m", "\033[36m"


def test_the_view_uses_colour_to_tell_what_needs_the_user(project: Project) -> None:
    project.configure(coder="print('RESULT: question: which colour?')")
    project.dk("add", "Paint", "--spec", "Paint it.", "--epic", "Walls")
    project.dk("run")
    project.dk("add", "Frame", "--spec", "Frame it.", "--epic", "Walls", "--after", "1")
    project.dk("propose", "Sweep", "--spec", "Sweep.")

    seen = watch(project).splitlines()

    def shown(part: str) -> str:
        return next(line for line in seen if part in line)

    assert shown("Agents").endswith(f"{BOLD}{CYAN}Agents{OFF}")
    assert shown("Tickets") == f"{BOLD}{CYAN}Tickets{OFF}"
    assert shown("coder-1").startswith(DIM) and "free" in shown("coder-1")
    assert shown("Walls") == f"{BOLD}Walls{OFF}"
    assert shown("#1 stopped").startswith(f"{BOLD}{YELLOW}  #1 stopped at code")
    assert shown("#2").startswith(f"{DIM}  #2 specify") and "waits for #1" in shown("#2")
    assert shown("#3") == f"{YELLOW}#3 proposed  Sweep{OFF}"
    assert shown("finished") == f"{DIM}0 finished, 0 cancelled{OFF}"


def test_the_view_shows_a_working_agent_in_green(project: Project) -> None:
    project.configure(coder=LOOKS.format(root=str(project.root)))
    project.dk("add", "Greet", "--spec", "Say hello.")

    project.dk("run")

    working = next(line for line in board(project).splitlines() if "coder-1" in line)
    assert working.startswith(GREEN) and working.endswith(OFF)
    (said,) = re.findall(r"#1 Greet \(code\)  since (\d{4}-\d\d-\d\d \d\d:\d\d)", working)
    assert datetime.strptime(said, "%Y-%m-%d %H:%M") <= datetime.now()


def test_the_plain_list_has_no_colour(project: Project) -> None:
    project.configure(coder="print('RESULT: question: which colour?')")
    project.dk("add", "Paint", "--spec", "Paint it.", "--epic", "Walls")
    project.dk("run")

    assert "\033" not in project.dk("status")


def test_the_view_says_which_check_the_program_is_running_on_which_ticket(
    project: Project,
) -> None:
    looks = LOOKS.format(root=str(project.root)).rpartition("pathlib.Path('greeting.txt')")[0]
    project.configure(coder=HELLO, check=looks)
    project.dk("add", "Greet", "--spec", "Say hello.")

    project.dk("run")

    checking = next(line for line in board(project).splitlines() if "check unit" in line)
    assert "#1 Greet (check)" in checking and "since" in checking
    assert "check unit" not in watch(project), "nothing is checked once the work has ended"


def test_the_view_has_a_line_for_each_ticket_the_same_check_is_running_on(
    project: Project,
) -> None:
    """Two tickets of a real project had their `features` check running at once, and the
    view showed one of them."""
    project.configure(coder=HELLO)
    project.dk("add", "Greet", "--spec", "Say hello.")
    project.dk("add", "Part", "--spec", "Say goodbye.")
    tickets = project.tickets()
    for number in (1, 2):
        tickets.move(number, "check", 1, "", False)
        tickets.assign(number, "check unit")

    agents = watch(project).split("Tickets")[0]

    assert "#1 Greet (check)" in agents and "#2 Part (check)" in agents
