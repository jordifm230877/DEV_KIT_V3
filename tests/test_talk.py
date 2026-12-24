"""The user talks to the Principal while the work goes on behind the conversation."""

from __future__ import annotations

import time
from pathlib import Path

import pytest
from conftest import Herdr, Project, on_a_server

HELLO = "pathlib.Path('greeting.txt').write_text('hello\\n')\nprint('RESULT: done')"
# A stand-in Principal: it finds the `dk` command in its brief and uses it like a model would.
PRINCIPAL = """
import re, shlex, subprocess, time
DK = shlex.split(re.search(r"`([^`]*-m dk[^`]*)`", prompt).group(1))
notes = pathlib.Path(sys.argv[0]).with_name("principal-notes.txt")

def dk(*args):
    if args[0] == "add" and "--epic" not in args:  # every ticket is written in an epic
        dk("epic", "Work", "--spec", "Goal: g. Includes: i. Excludes: e.")
        args = (*args, "--epic", "Work")
    done = subprocess.run([*DK, *args], capture_output=True, text=True)
    if args[0] == "add" and not done.returncode:  # it waits; the user, who is there, says yes
        subprocess.run([*DK, "approve", re.search(r"#(\\d+)", done.stdout).group(1)])
    return done.returncode, done.stdout

def spec(wanted):
    return f"Wanted: {wanted} Acceptance criteria: - it is so. Out of scope: the rest."

def wait_for(text, ticket="1"):
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        if text in dk("show", ticket)[1]:
            return
        time.sleep(0.05)
    notes.write_text(f"never saw: {text}")
    sys.exit(0)
"""


def until(there: Path) -> str:
    """Has the stand-in Principal stay in the conversation until this file is there."""
    return (
        "for _ in range(400):\n"
        f"    if pathlib.Path({str(there)!r}).exists(): break\n"
        "    time.sleep(0.05)\n"
    )


def notes(project: Project) -> str:
    path = project.root.parent / "tools" / "principal-notes.txt"
    return path.read_text() if path.exists() else ""


def test_a_ticket_the_principal_writes_is_done_while_the_conversation_is_open(
    project: Project,
) -> None:
    talk = PRINCIPAL + (
        "dk('epic', 'Manners', '--spec', 'Goal: g. Includes: i. Excludes: e.')\n"
        "dk('add', 'Greet', '--spec', spec('Say hello.'), '--behaviour-tests',"
        " '--epic', 'Manners')\n"
        "wait_for('#1 done')\n"
        "notes.write_text('saw it done')"
    )
    project.configure(coder=HELLO, principal=talk)

    project.dk("talk")

    assert notes(project) == "saw it done"
    assert project.merged("greeting.txt") == "hello\n"


def test_the_principal_is_told_its_role_and_not_how_the_process_works(project: Project) -> None:
    project.configure(coder=HELLO, principal="pathlib.Path('brief.txt').write_text(prompt)")

    project.dk("talk")

    brief = (project.root / "brief.txt").read_text()
    for word in (
        "add",
        "--after",
        "status",
        "show",
        "retry",
        "cancel",
        "close",
        "reopen",
        'epic "NAME" --spec "Goal: ... Includes: ... Excludes: ..."',
        '--spec "Wanted: ... Acceptance criteria: ... Out of scope: ..."',
        "the epic first",
        "--no-behaviour-tests",
        'retry NUMBER --note "TEXT" [--no-behaviour-tests]',
        "when it stopped for behaviour tests no user would see",
        "audit security|performance",
        'document [--note "FOCUS"]',
    ):
        assert word in brief
    assert "Before closing an epic" in brief and "the user decides" in brief
    # Tickets that listed `cargo test` as a criterion made each reviewer run all of it again.
    assert "never an acceptance criterion" in brief
    # A project begun from nothing has no checks when `dk init` runs, and nobody added them.
    assert "first ticket adds its checks to devkit.toml, and to AGENTS.md only" in brief
    # Told to add them "to AGENTS.md", a project's tickets wrote there what each suite covers:
    # 6491 words that every agent read on every attempt, two thirds of them no rule at all.
    assert "never what the tests cover" in brief
    # It passed on a note allowing a coder to change approved tests; the program undid them.
    assert "no note lets its coder change them" in brief
    # It advised `reject` on a ticket for tests a merged ticket had left; there was none to send.
    # Told that only a test-writer changes those, it refused a ticket to delete old scenarios.
    assert "once it is merged, any later ticket may change or remove them" in brief
    # Left to say nothing, it sent work no user sees to the test-writer: 27 scenarios refused.
    assert "--behaviour-tests | --no-behaviour-tests" in brief and "say which" in brief
    # A ticket said only "under the rules settled in discovery": the user no longer had them
    # in mind, and its test-writer and verifier read a million tokens between them to find them.
    assert "stands alone" in brief and "write out in full" in brief
    assert "`docs/discovery/FILE.md:LINE`" in brief and "as settled in discovery" in brief
    # It did not know that a ticket could be rewritten: the list was full at 450 words.
    assert "edit NUMBER" in brief and "nobody has worked on" in brief
    assert len(brief.split()) < 600


def test_the_principal_explores_itself_and_keeps_tickets_for_changes(project: Project) -> None:
    project.configure(coder=HELLO, principal="pathlib.Path('brief.txt').write_text(prompt)")

    project.dk("talk")

    brief = (project.root / "brief.txt").read_text()
    assert brief.index("Explore") < brief.index("never tickets") < brief.index("Plan")
    # Told only to read and ask, it proposed two tickets to try things out on a throwaway
    # server, one of them to "record decisions with the user": no coder talks with the user.
    assert "try things out with throwaway scripts and data" in brief
    assert brief.index("Finding out and deciding") < brief.index("never tickets")
    # One file for everything reached 13,500 words that every examiner read for every ticket.
    assert "`docs/decisions.md`" in brief and "rewrite it" in brief
    assert "`docs/discovery/DATE-topic.md`" in brief
    # Told to leave a study as written, it stood against every ticket that merged studies.
    assert "until a ticket the user accepted merges it into the file of its subject" in brief
    assert "docs/discovery.md` is yours to split" in brief
    # Told only where not to write it, it wrote what it found about one ticket there anyway.
    about_one = brief[brief.index("about one ticket") :]
    assert about_one.index("`retry` note") < about_one.index("docs/discovery.md` is yours")


def test_the_principal_approves_in_the_conversation_where_the_user_tells_it_to(
    project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The user told it to approve a ticket; it was refused and gave them a command to type."""
    tester = (
        "pathlib.Path('features').mkdir(exist_ok=True)\n"
        "pathlib.Path('features/greet.feature').write_text('Feature: Greeting\\n')\n"
        "print('RESULT: done')"
    )
    talk = PRINCIPAL + (
        "dk('add', 'Greet', '--spec', spec('Say hello.'), '--behaviour-tests')\n"
        "wait_for('stopped at approve')\n"
        # Codex runs its commands in a helper that outlives conversations: of what the
        # conversation was started with, they had only what an older one had been given.
        "import os\n"
        "kept = ('PATH', 'DK_AGENT', 'DK_KEYS')  # the last, where the tests' key is\n"
        "old = {name: os.environ[name] for name in kept if name in os.environ}\n"
        "done = subprocess.run([*DK, 'approve', '1'], capture_output=True, text=True, env=old)\n"
        "notes.write_text(f'{done.returncode} {done.stdout}')"
    )
    project.configure(coder=HELLO, tester=tester, principal=talk)

    project.dk("talk")

    assert notes(project).startswith("0 "), notes(project)
    assert "#1 stopped at approve" not in project.dk("status")
    shown = project.dk("show", "1")
    assert "approved by the user" in shown and "in the conversation, on the user's word" in shown
    # Outside the conversation the user is not there: a Principal on a job decides nothing.
    project.dk("add", "Bow", "--spec", "Bow.", "--epic", "Manners")
    project.dk("run")
    monkeypatch.setenv("DK_AGENT", "principal-1")
    assert "only the user" in project.refused("approve", "2")


def test_no_agent_can_approve_or_reject(project: Project, monkeypatch: pytest.MonkeyPatch) -> None:
    who = "pathlib.Path('who.txt').write_text(__import__('os').environ['DK_AGENT'])"
    project.configure(coder=who + "\nprint('RESULT: done')")
    project.dk("add", "Greet", "--spec", "Say hello.")
    project.dk("run")
    assert project.merged("who.txt") == "coder-1"

    monkeypatch.setenv("DK_AGENT", "coder-1")

    assert "only the user" in project.refused("approve", "1")
    assert "only the user" in project.refused("reject", "1", "--note", "no")


def test_an_answer_given_during_the_conversation_lets_the_ticket_continue(
    project: Project,
) -> None:
    asks = (
        "if 'Catalan' in prompt:\n"
        "    pathlib.Path('greeting.txt').write_text('hola\\n'); print('RESULT: done')\n"
        "else:\n"
        "    print('RESULT: question: which language?')"
    )
    talk = PRINCIPAL + (
        "dk('add', 'Greet', '--spec', spec('Say hello.'), '--behaviour-tests')\n"
        "wait_for('which language?')\n"
        "dk('retry', '1', '--note', 'Catalan')\n"
        "wait_for('#1 done')\n"
    )
    project.configure(coder=asks, principal=talk)

    project.dk("talk")

    assert project.merged("greeting.txt") == "hola\n", project.dk("show", "1") + notes(project)


def test_closing_the_conversation_stops_the_work_without_judging_it(project: Project) -> None:
    slow = "import time; time.sleep(60)\nprint('RESULT: done')"
    talk = (
        PRINCIPAL
        + "dk('add', 'Slow', '--spec', spec('x'), '--behaviour-tests')\n"
        + "wait_for('coder-1 started')\n"
    )
    project.configure(coder=slow, principal=talk)
    started = time.monotonic()

    project.dk("talk")

    assert time.monotonic() - started < 20
    status = project.dk("status")
    assert "#1 code" in status and "attempt" not in status and "stopped" not in status


def test_closing_the_conversation_does_not_judge_a_merge_still_being_checked(
    project: Project,
) -> None:
    """What two tickets did is checked together before the second is merged. Cut short, that
    check says nothing of the work, which is not sent back to its coder."""
    top = str(project.root.parent)
    both = f"two, began = (pathlib.Path({top!r}, name) for name in ('two', 'began'))\n"
    coder = both + (
        "import time\nnumber = prompt.split('Ticket #')[1][0]\n"
        "if number == '2': two.touch()\n"
        "while not two.exists(): time.sleep(0.05)\n"
        f"while number == '2' and not pathlib.Path({str(project.root)!r}, '1.txt').exists():\n"
        "    time.sleep(0.05)\n"
        "pathlib.Path(number + '.txt').write_text('x')\nprint('RESULT: done')"
    )
    check = both + (
        "import time\n"
        "if pathlib.Path('1.txt').exists() and pathlib.Path('2.txt').exists():\n"
        "    began.touch(); time.sleep(60)"
    )
    leaves = PRINCIPAL + (
        "for one in ('One', 'Two'): dk('add', one, '--spec', spec('x'), '--no-behaviour-tests')\n"
        + until(project.root.parent / "began")
    )
    project.configure(coder=coder, check=check, principal=leaves, coders=2)

    project.dk("talk")

    status = project.dk("status")
    assert "#1 done" in status and "#2 merge" in status
    assert "attempt" not in status and "stopped" not in status


@on_a_server
def test_work_that_joins_the_project_as_the_conversation_closes_is_done(project: Project) -> None:
    """Its merge was not judged: the list still said `merge`, its copy was gone, and every run
    after that failed over it."""
    slow = project.root.parent / "remote.git" / "hooks" / "pre-receive"
    slow.write_text(f"#!/bin/sh\ntouch {project.root.parent}/joined\nsleep 1\n")
    slow.chmod(0o755)
    leaves = PRINCIPAL + (
        "dk('add', 'Greet', '--spec', spec('x'), '--no-behaviour-tests')\n"
        + until(project.root.parent / "joined")
    )
    project.configure(coder=HELLO, principal=leaves)

    project.dk("talk")

    assert project.merged("greeting.txt") == "hello\n"
    assert "#1 done" in project.dk("status")
    project.dk("run")


def test_talking_needs_a_principal(project: Project) -> None:
    project.configure(coder=HELLO)

    assert "no agent has the role 'principal'" in project.refused("talk")


def test_inside_herdr_the_user_is_told_when_a_ticket_needs_them(
    project: Project, herdr: Herdr
) -> None:
    talk = (
        PRINCIPAL
        + "dk('add', 'Vague', '--spec', spec('x'), '--behaviour-tests')\n"
        + "wait_for('stopped at code')\n"
    )
    project.configure(coder="print('RESULT: question: which language?')", principal=talk)

    project.dk("talk")

    calls = herdr.calls()
    told = [call for call in calls if call[:2] == ["notification", "show"]]
    assert len(told) == 1 and "#1 Vague" in told[0][2]
    assert "which language?" in told[0][told[0].index("--body") + 1]
    labels = [call[call.index("--label") + 1] for call in calls if call[:2] == ["tab", "create"]]
    assert labels == ["status", "coder-1"], "the board already lists the tickets"
    progress = (project.root / ".devkit" / "logs" / "tickets.log").read_text()
    assert "#1" in progress, "what happened is still kept in a file"


def renames(herdr: Herdr) -> list[list[str]]:
    return [call[2:] for call in herdr.calls() if call[:2] == ["tab", "rename"]]


def test_inside_herdr_the_conversations_tab_is_named_and_gets_its_name_back(
    project: Project, herdr: Herdr, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HERDR_TAB_ID", "w1:t0")
    project.configure(coder=HELLO, principal="pass")

    project.dk("talk")

    assert renames(herdr) == [["w1:t0", "Principal"], ["w1:t0", "1"]]


def test_the_conversations_tab_keeps_its_name_when_tabs_are_not_wanted(
    project: Project, herdr: Herdr, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HERDR_TAB_ID", "w1:t0")
    project.configure(coder=HELLO, principal="pass")

    project.dk("talk", "--no-tabs")

    assert renames(herdr) == []


def test_a_herdr_that_cannot_name_the_tab_does_not_stop_the_conversation(
    project: Project, herdr: Herdr, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HERDR_TAB_ID", "w1:t0")
    herdr.breaks()
    project.configure(coder=HELLO, principal="pathlib.Path('talked.txt').write_text('x')")

    project.dk("talk")

    assert (project.root / "talked.txt").exists()
    assert renames(herdr) == [["w1:t0", "Principal"]], "no earlier name was learnt to give back"


def test_outside_a_herdr_tab_nothing_is_asked_of_herdr(project: Project, herdr: Herdr) -> None:
    project.configure(coder=HELLO, principal="pass")

    project.dk("talk", "--no-tabs")

    assert herdr.calls() == []


def test_what_stops_the_work_is_written_down_while_the_conversation_is_still_open(
    project: Project,
) -> None:
    """The work behind a conversation ended on an error twice in a day, and the error was
    kept until the conversation closed: for two hours no ticket moved and nobody knew why."""
    talk = PRINCIPAL + (
        "pathlib.Path('.devkit/work').write_text('in the way')\n"  # no copy can be made
        "dk('add', 'Greet', '--spec', spec('Say hello.'), '--no-behaviour-tests')\n"
        "log = pathlib.Path('.devkit/logs/tickets.log')\n"
        "deadline = time.monotonic() + 20\n"
        "seen = lambda: log.read_text() if log.exists() else ''\n"
        "while time.monotonic() < deadline and 'the work stopped' not in seen():\n"
        "    time.sleep(0.05)\n"
        "notes.write_text(seen())"
    )
    project.configure(coder=HELLO, principal=talk)

    with pytest.raises(OSError):  # and it is still what the conversation ends with
        project.dk("talk")

    assert "the work stopped, leave the conversation and open it again:" in notes(project)
    assert "FileExistsError" in notes(project) and ".devkit/work" in notes(project)
