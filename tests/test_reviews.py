"""Finished code is read and tried by a verifier before it is merged."""

from __future__ import annotations

from conftest import Project

HELLO = "pathlib.Path('greeting.txt').write_text('hello\\n')\nprint('RESULT: done')"
APPROVES = "print('RESULT: approved')"
WANTS_HELLO = (
    "said = pathlib.Path('greeting.txt').read_text()\n"
    "print('RESULT: approved' if said == 'hello\\n' else 'RESULT: rejected: it must say hello')"
)
LEARNS = (
    "said = 'hello' if 'it must say hello' in prompt else 'hi'\n"
    "pathlib.Path('greeting.txt').write_text(said + '\\n')\nprint('RESULT: done')"
)


def test_work_is_reviewed_once_before_merging(project: Project) -> None:
    """Three agents judged every ticket, each able to stop it; a second reviewer, QA, was
    asked after the verifier. A `qa` agent a project still lists is given nothing."""
    project.configure(coder=HELLO, verifier=WANTS_HELLO, qa="print('RESULT: rejected: no')")
    project.dk("add", "Greet", "--spec", "Say hello.")

    project.dk("run")

    assert project.merged("greeting.txt") == "hello\n"
    history = project.dk("show", "1")
    assert history.count("verifier-1 started") == 1 and "qa-1" not in history


def test_rejected_work_returns_to_the_coder_with_the_reason(project: Project) -> None:
    project.configure(coder=LEARNS, verifier=WANTS_HELLO)
    project.dk("add", "Greet", "--spec", "Say hello.")

    project.dk("run")

    assert project.merged("greeting.txt") == "hello\n"
    assert "it must say hello" in project.dk("show", "1")
    assert "[1 attempt]" in project.dk("status")


def test_a_reviewer_is_told_the_ticket_and_how_to_see_the_changes(project: Project) -> None:
    keeps = "pathlib.Path(sys.argv[0]).with_name('seen.txt').write_text(prompt)\n" + APPROVES
    project.configure(coder=HELLO, verifier=keeps)
    project.dk("add", "Greet", "--spec", "Say hello.")

    project.dk("run")

    seen = (project.root.parent / "tools" / "seen.txt").read_text()
    assert "Greet" in seen and "Say hello." in seen
    assert f"git diff {project.git('rev-parse', 'HEAD~1')}" in seen
    assert "in the background" in seen, "its own tool cuts off a command that runs long"
    assert len(seen.split()) < 300


def test_nothing_a_reviewer_changes_or_leaves_behind_is_merged(project: Project) -> None:
    meddles = (
        "pathlib.Path('greeting.txt').write_text('goodbye\\n')\n"
        "pathlib.Path('junk.txt').write_text('left behind\\n')\n" + APPROVES
    )
    project.configure(coder=HELLO, verifier=meddles)
    project.dk("add", "Greet", "--spec", "Say hello.")

    project.dk("run")

    assert project.merged("greeting.txt") == "hello\n"
    assert project.merged("junk.txt") is None


def test_a_reviewer_without_a_verdict_is_asked_again_not_the_coder(project: Project) -> None:
    undecided = (
        "marker = pathlib.Path(sys.argv[0]).with_name('asked.txt')\n"
        "if marker.exists():\n"
        "    print('RESULT: approved')\n"
        "else:\n"
        "    marker.write_text('once'); print('RESULT: done')"
    )
    project.configure(coder=HELLO, verifier=undecided)
    project.dk("add", "Greet", "--spec", "Say hello.")

    project.dk("run")

    history = project.dk("show", "1")
    assert "#1 done" in history
    assert history.count("verifier-1 started") == 2 and history.count("coder-1 started") == 1


def test_a_review_nobody_is_there_to_do_is_skipped_openly(project: Project) -> None:
    project.configure(coder=HELLO)
    project.dk("add", "Greet", "--spec", "Say hello.")

    said = project.dk("run")

    assert "#1 verify skipped" in said and "#1 verify passed" not in said
    assert "verify skipped: no verifier" in project.dk("show", "1")


def test_a_reviewer_with_a_question_stops_the_ticket_at_its_review(project: Project) -> None:
    project.configure(coder=HELLO, verifier="print('RESULT: question: hello to whom?')")
    project.dk("add", "Greet", "--spec", "Say hello.")

    project.dk("run")

    status = project.dk("status")
    assert "#1 stopped at verify" in status and "hello to whom?" in status
    assert project.merged("greeting.txt") is None


def test_a_later_review_is_told_what_the_last_one_asked_for_and_raises_only_new_faults(
    project: Project,
) -> None:
    """Each review was a fresh look at the whole work. On two real projects 70 of every 100
    points raised after a first rejection were about something no earlier review had named,
    and a ticket was sent back up to seven times."""
    writes = "pathlib.Path('greeting.txt').write_text(prompt)\nprint('RESULT: done')"
    twice = (
        "seen = pathlib.Path(sys.argv[0]).with_name('seen.txt')\n"
        "before = seen.read_text() if seen.exists() else ''\n"
        "seen.write_text(before + prompt + '=====')\n"
        "print(['RESULT: rejected: it must say hello', 'RESULT: rejected: no full stop',"
        " 'RESULT: approved'][before.count('=====')])"
    )
    project.configure(coder=writes, verifier=twice)
    project.dk("add", "Greet", "--spec", "Say hello.")

    project.dk("run")

    seen = (project.root.parent / "tools" / "seen.txt").read_text()
    first, second, third, _ = seen.split("=====")
    assert "Judge how the work is done" in first and "earlier review" not in first
    assert "earlier review" in second and "it must say hello" in second
    # Of the new points later reviews raised on a real project, 48 in 135 were the product
    # doing something wrong; the rest asked for tests, documents or style.
    assert "Raise nothing new unless the product does something wrong" in second
    assert "no further tests, documents or style" in second
    assert "Judge how the work is done" not in second
    assert "acceptance criteria one by one" in second and len(second.split()) < 300
    assert "no full stop" in third and "it must say hello" not in third
