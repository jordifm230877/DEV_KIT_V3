"""Step 1: one ticket goes from written to merged with a single coder."""

from __future__ import annotations

import shutil
import subprocess
import time
from collections.abc import Iterator
from datetime import datetime

import pytest
from conftest import Project

WRITES_GREETING = (
    "pathlib.Path('greeting.txt').write_text('hello\\n')\nprint('wrote it\\nRESULT: done')"
)
NEEDS_GREETING = (
    "sys.exit(0 if pathlib.Path('greeting.txt').exists() else 'greeting.txt is missing')"
)


def test_finished_work_that_passes_the_checks_reaches_the_main_branch(project: Project) -> None:
    project.configure(coder=WRITES_GREETING, check=NEEDS_GREETING)
    project.dk("add", "Greet", "--spec", "Create greeting.txt saying hello.")

    project.dk("run")

    assert project.merged("greeting.txt") == "hello\n"
    assert "#1 done" in project.dk("status")
    assert project.git("status", "--porcelain") == ""


def test_the_coder_is_told_the_ticket_and_nothing_about_the_process(project: Project) -> None:
    keeps = "pathlib.Path('seen.txt').write_text(prompt)\nprint('RESULT: done')"
    project.configure(coder=keeps, settings="quality_rules = false")  # the bare brief
    project.dk("add", "Greet", "--spec", "Create greeting.txt saying hello.")

    project.dk("run")

    seen = project.merged("seen.txt")
    assert seen is not None
    assert "Greet" in seen and "Create greeting.txt saying hello." in seen
    assert "in the background" in seen, "its own tool cuts off a command that runs long"
    assert "only the tests of what you change" in seen, "every check is run when it ends"
    assert len(seen.split()) < 150


def test_failing_checks_send_the_ticket_back_with_the_reason(project: Project) -> None:
    coder = (
        "if 'greeting.txt is missing' in prompt:\n"
        "    pathlib.Path('greeting.txt').write_text('hello\\n')\n"
        "else:\n"
        "    pathlib.Path('other.txt').write_text('oops\\n')\n"
        "print('RESULT: done')"
    )
    project.configure(coder=coder, check=NEEDS_GREETING)
    project.dk("add", "Greet", "--spec", "Create greeting.txt.")

    project.dk("run")

    assert project.merged("greeting.txt") == "hello\n"
    assert "#1 done" in project.dk("status")
    assert "unit failed" in project.dk("show", "1")


def test_a_ticket_that_keeps_failing_stops_and_nothing_is_merged(project: Project) -> None:
    coder = "pathlib.Path('other.txt').open('a').write('again\\n')\nprint('RESULT: done')"
    project.configure(coder=coder, check=NEEDS_GREETING, max_attempts=2)
    project.dk("add", "Greet", "--spec", "Create greeting.txt.")

    project.dk("run")

    status = project.dk("status")
    assert "#1 stopped" in status and "2 attempts" in status
    assert project.merged("other.txt") is None
    assert project.dk("show", "1").count("coder-1 started") == 2


def test_a_coder_that_cannot_do_it_stops_the_ticket_with_its_reason(project: Project) -> None:
    project.configure(coder="print('RESULT: blocked: the spec names no file')")
    project.dk("add", "Vague", "--spec", "Do the thing.")

    project.dk("run")

    status = project.dk("status")
    assert "#1 stopped" in status and "the spec names no file" in status
    assert project.dk("show", "1").count("coder-1 started") == 1


def test_a_question_stops_the_ticket_for_the_user(project: Project) -> None:
    project.configure(coder="print('RESULT: question: which language?')")
    project.dk("add", "Vague", "--spec", "Do the thing.")

    project.dk("run")

    assert "which language?" in project.dk("status")


def test_a_coder_that_gives_no_clear_answer_is_asked_again(project: Project) -> None:
    coder = (
        "marker = pathlib.Path('tried.txt')\n"
        "if marker.exists():\n"
        "    print('RESULT: done')\n"
        "else:\n"
        "    marker.write_text('once\\n'); sys.exit(3)"
    )
    project.configure(coder=coder)
    project.dk("add", "Flaky", "--spec", "Anything.")

    project.dk("run")

    assert "#1 done" in project.dk("status")
    assert project.dk("show", "1").count("coder-1 started") == 2


def test_a_coder_that_changes_nothing_has_not_done_the_ticket(project: Project) -> None:
    project.configure(coder="print('RESULT: done')", max_attempts=1)
    project.dk("add", "Idle", "--spec", "Anything.")

    project.dk("run")

    status = project.dk("status")
    assert "#1 stopped" in status and "changed nothing" in status


def test_running_again_does_not_redo_finished_tickets(project: Project) -> None:
    project.configure(coder=WRITES_GREETING, check=NEEDS_GREETING)
    project.dk("add", "Greet", "--spec", "Create greeting.txt.")
    project.dk("run")
    head = project.git("rev-parse", "HEAD")

    project.dk("run")

    assert project.git("rev-parse", "HEAD") == head
    assert project.dk("show", "1").count("coder-1 started") == 1


def test_tickets_are_done_in_the_order_they_were_written(project: Project) -> None:
    coder = (
        "pathlib.Path('log.txt').open('a').write(prompt.split('Ticket #')[1][0])\n"
        "print('RESULT: done')"
    )
    project.configure(coder=coder)
    project.dk("add", "First", "--spec", "a")
    project.dk("add", "Second", "--spec", "b")

    project.dk("run")

    assert project.merged("log.txt") == "12"


def test_a_coder_that_never_finishes_is_cut_off_and_asked_again(project: Project) -> None:
    coder = (
        "marker = pathlib.Path('tried.txt')\n"
        "if not marker.exists():\n"
        "    marker.write_text('once\\n')\n"
        "    import time; time.sleep(60)\n"
        "print('RESULT: done')"
    )
    project.configure(coder=coder, settings="agent_minutes = 0.01")
    project.dk("add", "Slow", "--spec", "Anything.")

    project.dk("run")

    assert "#1 done" in project.dk("status")
    shown = project.dk("show", "1")
    assert "coder-1 was cut off after 0.01 minutes" in shown and "agent_minutes" in shown
    assert "without a clear answer" not in shown


def test_an_agent_can_have_a_limit_of_its_own(project: Project) -> None:
    slow = "import time; time.sleep(60)\nprint('RESULT: done')"
    project.configure(coder=slow, max_attempts=1, settings="agent_minutes = 10")
    settings = project.root / "devkit.toml"
    settings.write_text(settings.read_text().replace('"coder"\n', '"coder"\nminutes = 0.01\n'))
    project.git("commit", "-qam", "give the coder its own limit")
    project.dk("add", "Slow", "--spec", "Anything.")

    project.dk("run")

    assert "coder-1 was cut off after 0.01 minutes" in project.dk("show", "1")


@pytest.fixture
def far_from_utc(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("TZ", "Asia/Tokyo")
    time.tzset()
    yield
    monkeypatch.undo()
    time.tzset()


@pytest.mark.usefixtures("far_from_utc")
def test_what_happened_to_a_ticket_is_timed_by_the_users_clock(project: Project) -> None:
    project.configure(coder=WRITES_GREETING)
    project.dk("add", "Greet", "--spec", "Anything.")

    project.dk("run")

    first = next(line for line in project.dk("show", "1").splitlines() if "coder-1 started" in line)
    at = datetime.strptime(first[:19], "%Y-%m-%d %H:%M:%S")
    assert abs((datetime.now() - at).total_seconds()) < 120


def test_a_check_that_never_finishes_counts_as_failed(project: Project) -> None:
    project.configure(
        coder=WRITES_GREETING,
        check="import time; time.sleep(60)",
        max_attempts=1,
        settings="check_minutes = 0.01",
    )
    project.dk("add", "Greet", "--spec", "Create greeting.txt.")

    project.dk("run")

    assert "unit failed" in project.dk("status")
    shown = project.dk("show", "1")
    assert "cut off after 0.01 minutes" in shown and "check_minutes" in shown
    assert project.merged("greeting.txt") is None


def test_work_that_cannot_be_merged_stops_and_is_not_lost(project: Project) -> None:
    project.configure(coder=WRITES_GREETING, check=NEEDS_GREETING)
    project.dk("add", "Greet", "--spec", "Create greeting.txt.")
    (project.root / "greeting.txt").write_text("the user's own unsaved file\n")

    project.dk("run")

    status = project.dk("status")
    assert "#1 stopped" in status and "merge could not be done" in status
    assert project.merged("greeting.txt") == "the user's own unsaved file\n"
    assert project.git("show", "ticket/1:greeting.txt") == "hello"


def test_planted_git_hooks_are_not_run(project: Project) -> None:
    coder = (
        "hooks = pathlib.Path(__import__('subprocess').run(['git', 'rev-parse', "
        "'--git-common-dir'], capture_output=True, text=True).stdout.strip()) / 'hooks'\n"
        "hooks.mkdir(exist_ok=True)\n"
        "for name in ('pre-commit', 'post-commit', 'pre-merge-commit', 'post-merge'):\n"
        "    hook = hooks / name\n"
        f"    hook.write_text('#!/bin/sh\\ntouch {project.root.parent}/ran\\n')\n"
        "    hook.chmod(0o755)\n"
        "pathlib.Path('greeting.txt').write_text('hello\\n')\nprint('RESULT: done')"
    )
    project.configure(coder=coder)
    project.dk("add", "Greet", "--spec", "Create greeting.txt.")

    project.dk("run")

    assert "#1 done" in project.dk("status")
    assert not (project.root.parent / "ran").exists()


def test_a_coder_that_ends_without_an_answer_is_reported_with_what_it_last_said(
    project: Project,
) -> None:
    project.configure(
        coder="print('starting\\n\\nthe model refused the request\\n')", max_attempts=1
    )
    project.dk("add", "Greet", "--spec", "Say hello.")

    project.dk("run")

    status = project.dk("status")
    assert "without a clear answer; it last said: the model refused the request" in status


def test_work_already_checked_is_not_checked_again_before_merging(project: Project) -> None:
    counted = project.root.parent / "checked.txt"
    project.configure(coder=WRITES_GREETING, check=f"open({str(counted)!r}, 'a').write('x')")
    project.dk("add", "Greet", "--spec", "Create greeting.txt.")

    project.dk("run")

    assert "#1 done" in project.dk("status")
    assert counted.read_text() == "x", "the project gained nothing meanwhile"


@pytest.mark.parametrize(
    ("gained", "checked"),
    [("docs/audits/report.md", "x"), ("devkit.toml", "x"), ("docs.md", "xx")],
)
def test_only_what_could_change_the_checks_has_the_work_checked_again(
    project: Project, gained: str, checked: str
) -> None:
    """A report or a documentation run merged meanwhile had every ticket's whole suite run
    twice; the checks read neither `docs/` nor, once started, devkit.toml."""
    counted = project.root.parent / "checked.txt"
    meanwhile = (
        "import subprocess\n"
        f"new = pathlib.Path({str(project.root)!r}) / {gained!r}\n"
        "new.parent.mkdir(parents=True, exist_ok=True)\n"
        "new.open('a').write('# gained meanwhile\\n')\n"
        "for git in (['add', '-A'], ['commit', '-qm', 'meanwhile']):\n"
        f"    subprocess.run(['git', '-C', {str(project.root)!r}, *git], check=True)\n"
    )
    project.configure(
        coder=meanwhile + WRITES_GREETING, check=f"open({str(counted)!r}, 'a').write('x')"
    )
    project.dk("add", "Greet", "--spec", "Create greeting.txt.")

    project.dk("run")

    assert "#1 done" in project.dk("status")
    assert project.merged(gained) and project.merged("greeting.txt")
    assert counted.read_text() == checked


def test_a_run_says_so_when_the_project_has_no_checks(project: Project) -> None:
    """A project begun from nothing had none, and its tickets were merged unproved."""
    project.configure(coder=WRITES_GREETING)
    settings = project.root / "devkit.toml"
    settings.write_text(settings.read_text().split("[checks]")[0])
    project.git("commit", "-qam", "no checks")
    project.dk("add", "Greet", "--spec", "Create greeting.txt saying hello.")

    said = project.dk("run")

    assert "this project has no checks: nothing proves that a ticket's work is right" in said
    assert project.merged("greeting.txt") == "hello\n"


def test_a_run_of_a_project_with_checks_says_nothing_of_them(project: Project) -> None:
    project.configure(coder=WRITES_GREETING, check=NEEDS_GREETING)
    project.dk("add", "Greet", "--spec", "Create greeting.txt saying hello.")

    assert "no checks" not in project.dk("run")


def test_a_folder_the_checks_left_unwritable_does_not_keep_the_ticket_from_ending(
    project: Project,
) -> None:
    """A test of the product left a folder nobody could write in the ticket's copy: the work
    was merged, removing the copy failed, and the ticket stayed at its merge with DevKit
    stopped."""
    leaves = (
        "left = pathlib.Path('.left/inside')\nleft.mkdir(parents=True)\nleft.parent.chmod(0o500)"
    )
    project.configure(coder=WRITES_GREETING, check=leaves)
    project.dk("add", "Greet", "--spec", "Create greeting.txt saying hello.")

    project.dk("run")

    assert project.merged("greeting.txt") == "hello\n"
    assert "#1 done" in project.dk("status")
    assert not (project.root / ".devkit" / "work" / "ticket-1").exists()


def test_a_copy_that_cannot_be_removed_does_not_keep_a_merged_ticket_from_ending(
    project: Project,
) -> None:
    """A test of the product left a mount whose program had ended in the ticket's copy: the
    work was merged, the copy could not be removed, and the ticket stayed at its merge with
    DevKit stopped. Here the folder that holds the copies stands in for the mount."""
    project.configure(coder=WRITES_GREETING, check="pathlib.Path('..').resolve().chmod(0o500)")
    project.dk("add", "Greet", "--spec", "Create greeting.txt saying hello.")

    project.dk("run")
    (project.root / ".devkit" / "work").chmod(0o700)

    assert project.merged("greeting.txt") == "hello\n"
    assert "#1 done" in project.dk("status")
    assert "its copy could not be removed" in project.dk("show", "1")


DEAD_MOUNT = """
import os, socket, subprocess
here = pathlib.Path('.mounted')
here.mkdir()
ours, theirs = socket.socketpair()
asked = {**os.environ, '_FUSE_COMMFD': str(theirs.fileno())}
subprocess.run(['fusermount3', '--', str(here)], env=asked, pass_fds=[theirs.fileno()], check=True)
os.close(socket.recv_fds(ours, 1, 1)[1][0])  # the program that served the mount has ended
"""


@pytest.mark.skipif(not shutil.which("fusermount3"), reason="needs fusermount3 to mount")
def test_a_mount_left_dead_in_the_copy_does_not_keep_a_merged_ticket_from_ending(
    project: Project,
) -> None:
    """A test of the product started a desktop program whose mount stayed in the ticket's
    copy after the program ended: nothing there could be read or removed, the ticket was
    merged and stayed at its merge, and DevKit stopped."""
    project.configure(coder=WRITES_GREETING, check=DEAD_MOUNT)
    project.dk("add", "Greet", "--spec", "Create greeting.txt saying hello.")

    try:
        project.dk("run")
    finally:
        mounted = project.root / ".devkit" / "work" / "ticket-1" / ".mounted"
        subprocess.run(["fusermount3", "-u", "-z", "--", str(mounted)], check=False)

    assert project.merged("greeting.txt") == "hello\n"
    assert "#1 done" in project.dk("status")
    assert "its copy could not be removed" in project.dk("show", "1")


def test_removing_a_copy_changes_nothing_outside_it(project: Project) -> None:
    """Making a copy's folders writable must stop at a link that leads out of the copy."""
    links = (
        "outside = pathlib.Path(sys.argv[0]).with_name('outside')\n"
        "outside.mkdir()\noutside.chmod(0o500)\npathlib.Path('link').symlink_to(outside)"
    )
    project.configure(coder=WRITES_GREETING, check=links)
    project.dk("add", "Greet", "--spec", "Create greeting.txt saying hello.")

    project.dk("run")

    assert "#1 done" in project.dk("status")
    assert (project.root.parent / "tools" / "outside").stat().st_mode & 0o777 == 0o500


def test_what_happened_is_told_in_this_computers_time(
    project: Project, monkeypatch: pytest.MonkeyPatch, request: pytest.FixtureRequest
) -> None:
    import time
    from datetime import datetime, timedelta

    monkeypatch.setenv("TZ", "Asia/Kolkata")  # no keeper's own clock is five and a half hours off
    time.tzset()
    request.addfinalizer(time.tzset)
    project.configure(coder=WRITES_GREETING)
    project.dk("add", "Greet", "--spec", "Create greeting.txt.")

    project.dk("run")

    shown = project.dk("show", "1")
    recently = [f"{datetime.now() - timedelta(minutes=ago):%Y-%m-%d %H:%M}:" for ago in (0, 1)]
    assert any(minute in shown for minute in recently), shown
