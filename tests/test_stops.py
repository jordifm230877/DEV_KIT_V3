"""A ticket that stops goes to the Principal first: it answers what the project already
answers, or explains the stop to the user."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest
from conftest import Herdr, Project

from dk.agents import WHO

PRINCIPAL = '[[agents]]\nname = "principal"\nrole = "principal"\nprogram = "pi"\nmodel = "m"\n'
ASKS = (
    "if 'use blue' not in prompt:\n"
    "    print('RESULT: question: which colour?'); sys.exit()\n"
    "pathlib.Path('colour.txt').write_text('blue\\n'); print('RESULT: done')"
)
ALWAYS_ASKS = "print('RESULT: question: which colour?')"
# Works on four files, one of which Git ignores, and stops halfway to ask. Whoever goes on once
# that is answered finds nothing left to do.
HALFWAY = """
import subprocess
def git(*args):
    subprocess.run(['git', *args], check=True)
if 'use blue' in prompt:
    print('RESULT: done'); sys.exit()
pathlib.Path('half.txt').write_text('half done')
pathlib.Path('README.md').write_text('half changed')
pathlib.Path('old.txt').unlink()
pathlib.Path('tool.jar').write_text('tool'); git('add', '-f', 'tool.jar')
print('RESULT: question: which colour?')
"""


@pytest.fixture
def pi(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A stand-in for the Pi program on PATH; what it says is written by each test."""
    folder = tmp_path / "bin"
    folder.mkdir()
    script = folder / "pi.py"
    launcher = folder / "pi"
    launcher.write_text(f'#!/bin/sh\nexec {sys.executable} {script} "$@"\n')
    launcher.chmod(0o755)
    monkeypatch.setenv("PATH", f"{folder}{os.pathsep}{os.environ['PATH']}")
    return script


def says(pi: Path, body: str) -> None:
    pi.write_text(
        "import sys, pathlib\nprompt = sys.argv[-1]\n"
        "seen = pathlib.Path(__file__).with_name('seen.txt')\n"
        "seen.write_text((seen.read_text() if seen.exists() else '') + prompt + '\\n=====\\n')\n"
        f"{body}\n"
    )


def seen(pi: Path) -> list[str]:
    """The brief of each job the Principal was given."""
    path = pi.with_name("seen.txt")
    return path.read_text().split("\n=====\n")[:-1] if path.exists() else []


def test_the_principal_answers_what_is_already_decided_and_the_ticket_goes_on(
    project: Project, pi: Path
) -> None:
    says(pi, "print('RESULT: done: use blue, as docs/decisions.md says')")
    project.configure(coder=ASKS, settings=PRINCIPAL)
    project.dk("add", "Paint", "--spec", "Paint it.")

    project.dk("run")

    assert project.merged("colour.txt") == "blue\n"
    shown = project.dk("show", "1")
    assert "#1 done" in shown
    assert "sent on by principal: use blue, as docs/decisions.md says" in shown


def test_the_principal_explains_to_the_user_what_it_cannot_answer(
    project: Project, pi: Path
) -> None:
    says(pi, "print('RESULT: question: the colour was never decided; choose one')")
    project.configure(coder=ASKS, settings=PRINCIPAL)
    project.dk("add", "Paint", "--spec", "Paint it.")

    project.dk("run")

    status = project.dk("status")
    assert "#1 stopped at code" in status and "question: which colour?" in status
    shown = project.dk("show", "1")
    assert "principal: the colour was never decided; choose one" in shown


ANSWERS = ["retry", "1", "--note", "use red"]


@pytest.mark.parametrize("reply", ["done: use blue", "question: the colour was never decided"])
@pytest.mark.parametrize(
    ("decides", "left", "painted"),
    [
        ([["cancel", "1"]], "#1 cancelled  Paint", None),
        ([ANSWERS], "#1 done  Paint", "red\n"),
        ([ANSWERS, ["pause", "1"]], "#1 stopped at code  Paint  paused by the user", None),
    ],
)
def test_what_the_user_decides_while_the_principal_looks_at_a_stop_stands(
    project: Project,
    pi: Path,
    decides: list[list[str]],
    left: str,
    painted: str | None,
    reply: str,
) -> None:
    """A ticket given up from the page meanwhile was built and merged with its answer."""
    base = [sys.executable, "-m", "dk", "--project", str(project.root)]
    does = f"import os, subprocess\nos.environ.pop({WHO!r})\n" + "".join(
        f"subprocess.run({[*base, *one]}, check=True, stdout=sys.stderr)\n" for one in decides
    )
    says(pi, f"{does}\nprint('RESULT: {reply}')")
    coder = (
        "said = [one for one in ('blue', 'red') if f'use {one}' in prompt]\n"
        "if not said:\n"
        "    print('RESULT: question: which colour?'); sys.exit()\n"
        "pathlib.Path('colour.txt').write_text(said[0] + '\\n'); print('RESULT: done')"
    )
    project.configure(coder=coder, settings=PRINCIPAL)
    project.dk("add", "Paint", "--spec", "Paint it.")

    project.dk("run")

    assert project.merged("colour.txt") == painted and left in project.dk("status")
    assert "sent on by principal" not in project.dk("show", "1")


def test_a_ticket_goes_on_without_behaviour_tests_while_the_principal_looks_at_its_stop(
    project: Project, pi: Path
) -> None:
    sends_on = [sys.executable, "-m", "dk", "--project", str(project.root)]
    sends_on += ["retry", "1", "--no-behaviour-tests"]
    does = f"import os, subprocess\nos.environ.pop({WHO!r})\n"
    says(pi, f"{does}subprocess.run({sends_on}, check=True)\nprint('RESULT: done: write one')")
    greets = "pathlib.Path('greeting.txt').write_text('hello\\n')\nprint('RESULT: done')"
    blocked = "print('RESULT: blocked: no user sees this')"
    project.configure(coder=greets, tester=blocked, settings=PRINCIPAL)
    project.dk("add", "Greet", "--spec", "Say hello.")

    project.dk("run")

    assert project.merged("greeting.txt") == "hello\n"
    assert project.dk("show", "1").count("tester-1 started") == 1


def test_the_principal_is_told_the_ticket_what_happened_and_why_it_stopped(
    project: Project, pi: Path
) -> None:
    says(pi, "print('RESULT: question: choose one')")
    project.configure(coder=ASKS, settings=PRINCIPAL)
    project.dk("add", "Paint", "--spec", "Paint it nicely.")

    project.dk("run")

    (brief,) = seen(pi)
    for part in ("Ticket #1: Paint", "Paint it nicely.", "coder-1 started", "which colour?"):
        assert part in brief
    assert "RESULT: done: " in brief and "RESULT: question: " in brief
    assert "docs/decisions.md" in brief and "discovery" not in brief
    # It advised an exception for a coder; the program undid that coder's changes three times.
    assert "no note lets a coder change them" in brief
    # It advised `reject` on a ticket for tests a merged ticket had left; there was none to send.
    assert "Tests a merged ticket left" in brief and "this ticket's test-writer" in brief
    # It sent a ticket with nothing for a user to see back to the test-writer, three times.
    assert "`--no-behaviour-tests` when it stopped for behaviour tests" in brief
    assert len(brief.split()) < 450


def test_the_principal_answers_a_stop_once_and_then_it_is_the_users(
    project: Project, pi: Path
) -> None:
    says(pi, "print('RESULT: done: use green')")
    project.configure(coder=ALWAYS_ASKS, settings=PRINCIPAL)
    project.dk("add", "Paint", "--spec", "Paint it.")

    project.dk("run")

    assert "#1 stopped at code" in project.dk("status")
    assert len(seen(pi)) == 1


def test_a_ticket_out_of_attempts_goes_to_the_principal_too(project: Project, pi: Path) -> None:
    says(pi, "print('RESULT: question: the check cannot pass; fix the check command')")
    hello = "pathlib.Path('a.txt').write_text('a')\nprint('RESULT: done')"
    project.configure(coder=hello, check="sys.exit(1)", max_attempts=1, settings=PRINCIPAL)
    project.dk("add", "Paint", "--spec", "Paint it.")

    project.dk("run")

    assert "principal: the check cannot pass; fix the check command" in project.dk("show", "1")


def test_a_merge_that_cannot_be_done_goes_to_the_principal_too(project: Project, pi: Path) -> None:
    says(pi, "print('RESULT: question: move your own hello.txt away')")
    hello = "pathlib.Path('hello.txt').write_text('hello')\nprint('RESULT: done')"
    project.configure(coder=hello, settings=PRINCIPAL)
    project.dk("add", "Greet", "--spec", "Say hello.")
    (project.root / "hello.txt").write_text("the user's own")

    project.dk("run")

    assert "principal: move your own hello.txt away" in project.dk("show", "1")
    assert project.git("show", "ticket/1:hello.txt") == "hello"


def test_behaviour_tests_waiting_for_approval_are_not_a_stop_to_explain(
    project: Project, pi: Path
) -> None:
    says(pi, "print('RESULT: done: approve them')")
    tester = (
        "pathlib.Path('features').mkdir(exist_ok=True)\n"
        "pathlib.Path('features/a.feature').write_text('Feature: A\\n')\nprint('RESULT: done')"
    )
    project.configure(coder=ALWAYS_ASKS, tester=tester, settings=PRINCIPAL)
    project.dk("add", "Paint", "--spec", "Paint it.")

    project.dk("run")

    assert "#1 stopped at approve" in project.dk("status")
    assert seen(pi) == []


def test_a_principal_that_gives_no_clear_answer_leaves_the_stop_as_it_was(
    project: Project, pi: Path
) -> None:
    says(pi, "print('hmm')")
    project.configure(coder=ALWAYS_ASKS, settings=PRINCIPAL)
    project.dk("add", "Paint", "--spec", "Paint it.")

    project.dk("run")

    status = project.dk("status")
    assert "#1 stopped at code" in status and "question: which colour?" in status


def test_an_answer_without_words_is_not_an_answer(project: Project, pi: Path) -> None:
    says(pi, "print('RESULT: done')")
    project.configure(coder=ALWAYS_ASKS, settings=PRINCIPAL)
    project.dk("add", "Paint", "--spec", "Paint it.")

    project.dk("run")

    assert "#1 stopped at code" in project.dk("status")
    assert "sent on" not in project.dk("show", "1")


def test_the_principal_cannot_change_the_tickets_work(project: Project, pi: Path) -> None:
    says(
        pi,
        "pathlib.Path('scribble.txt').write_text('x')\nprint('RESULT: done: use blue')",
    )
    project.configure(coder=ASKS, settings=PRINCIPAL)
    project.dk("add", "Paint", "--spec", "Paint it.")

    project.dk("run")

    assert "#1 done" in project.dk("status")
    assert project.merged("scribble.txt") is None


def test_what_the_principal_makes_of_stops_is_shown_in_a_tab_of_its_own(
    project: Project, pi: Path, herdr: Herdr
) -> None:
    says(pi, "print('the colour was never decided')\nprint('RESULT: question: choose one')")
    project.configure(coder=ALWAYS_ASKS, settings=PRINCIPAL)
    project.dk("add", "Paint", "--spec", "Paint it.")

    project.dk("run")

    calls = herdr.calls()
    labels = [call[call.index("--label") + 1] for call in calls if call[:2] == ["tab", "create"]]
    assert "team_forum" in labels and "principal" not in labels
    shown = (project.root / ".devkit" / "logs" / "team_forum.log").read_text()
    assert "#1 Paint" in shown and "the colour was never decided" in shown


def test_the_principal_is_told_when_an_answer_of_its_own_is_safe(
    project: Project, pi: Path
) -> None:
    says(pi, "print('RESULT: question: choose one')")
    project.configure(coder=ASKS, settings=PRINCIPAL)
    project.dk("add", "Paint", "--spec", "Paint it.")

    project.dk("run")

    (brief,) = seen(pi)
    for part in ("follows from", "cheap to put right", "what you base it on"):
        assert part in brief
    for the_users in ("what is built", "approved behaviour tests", "left open"):
        assert the_users in brief


def halfway(project: Project, coder: str = HALFWAY, **more: str) -> None:
    (project.root / "old.txt").write_text("old")
    (project.root / ".gitignore").write_text("*.jar\n")
    project.git("add", "old.txt", ".gitignore")
    project.configure(coder=coder, settings=PRINCIPAL, **more)
    project.dk("add", "Paint", "--spec", "Paint it.")


def joined(project: Project) -> list[str | None]:
    """What the project has of the files such a coder worked on."""
    return [project.merged(name) for name in ("half.txt", "README.md", "old.txt", "tool.jar")]


ALL = ["half done", "half changed", None, "tool"]


def test_what_a_coder_left_half_done_is_there_when_the_principal_sends_it_on(
    project: Project, pi: Path
) -> None:
    """It was thrown away with whatever the Principal had left in the copy: hours of work in
    the two projects that use DevKit most, which the next coder began again."""
    says(
        pi,
        "import subprocess\n"
        "looked = subprocess.run(['git', 'show'], capture_output=True, text=True).stdout\n"
        "pathlib.Path(__file__).with_name('looked.txt').write_text(looked)\n"
        "pathlib.Path('half.txt').write_text('scribbled')\n"
        "pathlib.Path('README.md').unlink()\n"
        "pathlib.Path('scribble.txt').write_text('x')\n"
        "subprocess.run(['git', 'checkout', '-q', '--detach'], check=True)\n"
        "print('RESULT: done: use blue')",
    )
    halfway(project)

    project.dk("run")

    assert "#1 done" in project.dk("status")
    assert joined(project) == ALL and project.merged("scribble.txt") is None
    looked = pi.with_name("looked.txt").read_text()
    assert "Paint (half done)" in looked and "+half changed" in looked, "it sees what was left"
    work = project.git("log", "--grep=Ticket #1:", "--format=", "--name-only").splitlines()
    assert "half.txt" in work, "a documenter is told to look for a ticket's work so"


def test_so_it_is_when_the_principal_leaves_the_stop_to_the_user(
    project: Project, pi: Path
) -> None:
    says(pi, "print('RESULT: question: the colour was never decided; choose one')")
    halfway(project)
    project.dk("run")

    project.dk("retry", "1", "--note", "use blue")
    project.dk("run")

    assert joined(project) == ALL


def test_so_it_is_when_the_coder_ran_out_of_attempts_without_an_answer(
    project: Project, pi: Path
) -> None:
    says(pi, "print('RESULT: done: use blue')")
    halfway(project, HALFWAY.replace("RESULT: question: which colour?", "hmm"), max_attempts=1)

    project.dk("run")

    assert joined(project) == ALL


def test_so_are_the_behaviour_tests_a_tester_was_rewriting(project: Project, pi: Path) -> None:
    says(pi, "print('RESULT: done: use blue')")
    tester = """
pathlib.Path('features').mkdir(exist_ok=True)
if 'use blue' not in prompt:
    said = 'half rewritten' if 'not that' in prompt else 'refused'
    pathlib.Path('features/a.feature').write_text(f'Feature: {said}')
    if 'not that' in prompt:
        print('RESULT: question: which colour?'); sys.exit()
print('RESULT: done')
"""
    halfway(project, tester=tester)
    project.dk("run")
    project.dk("reject", "1", "--note", "not that")

    project.dk("run")

    assert "#1 stopped at approve" in project.dk("status")
    assert "Feature: half rewritten" in project.dk("show", "1")


def test_so_is_what_a_documenter_had_written(project: Project, pi: Path) -> None:
    says(pi, "print('RESULT: done: use blue')")
    documenter = """
page = pathlib.Path('docs/howto/paint.md')
if 'use blue' not in prompt and not page.exists():
    page.parent.mkdir(parents=True)
    page.write_text('half done')
    print('RESULT: question: which colour?'); sys.exit()
print('RESULT: done')
"""
    project.configure(documenter, settings=PRINCIPAL, documenter=documenter)
    project.dk("document")

    project.dk("run")

    assert "#1 done" in project.dk("status")
    assert project.merged("docs/howto/paint.md") == "half done"


def test_so_it_is_where_git_cannot_take_all_that_the_copy_holds(project: Project, pi: Path) -> None:
    """As with a repository that a test of the product began there and gave no commit."""
    says(pi, "print('RESULT: done: use blue')")
    asks = "print('RESULT: question"
    begins = HALFWAY.replace(asks, "git('init', '-q', 'begun')\n" + asks)
    halfway(project, "import shutil\nshutil.rmtree('begun', ignore_errors=True)\n" + begins)

    project.dk("run")

    assert "#1 done" in project.dk("status") and joined(project) == ALL


def test_whoever_goes_on_is_told_what_came_meanwhile_over_what_is_half_done(
    project: Project, pi: Path
) -> None:
    """Git brings nothing in over what is not saved, and that was said to nobody: a ticket that
    stopped to wait for another one's work never got it."""
    root = str(project.root)
    says(
        pi,
        f"import subprocess\npathlib.Path({root!r}, 'half.txt').write_text('theirs')\n"
        "for git in (['add', 'half.txt'], ['commit', '-qm', 'came']):\n"
        f"    subprocess.run(['git', '-C', {root!r}, *git], check=True)\n"
        "print('RESULT: done: use blue')",
    )
    resolves = "if 'conflict markers' in prompt:\n    pathlib.Path('half.txt').write_text('both')\n"
    halfway(project, resolves + HALFWAY)

    project.dk("run")

    assert "#1 done" in project.dk("status") and joined(project) == ["both", *ALL[1:]]


def test_an_approved_test_is_not_among_what_a_stopped_coder_leaves(
    project: Project, pi: Path
) -> None:
    """Whoever went on, who had not touched it, was told off for the change and lost an attempt."""
    says(pi, "print('RESULT: done: use blue')")
    writes = "pathlib.Path('features').mkdir()\n"
    writes += "pathlib.Path('features/a.feature').write_text('Feature: A')\nprint('RESULT: done')"
    changes = "pathlib.Path('features/a.feature').write_text('Feature: A made easy')\n"
    changes += "git('add', 'features')\n"
    asks = "print('RESULT: question"
    halfway(project, HALFWAY.replace(asks, changes + asks), max_attempts=1, tester=writes)
    project.dk("run")
    project.dk("approve", "1")

    project.dk("run")

    assert "#1 done" in project.dk("status") and joined(project) == ALL
    assert project.merged("features/a.feature") == "Feature: A"


def sent_on_without_tests(project: Project, pi: Path) -> None:
    """The user does so while the Principal looks; a real one did after 19 seconds."""
    order = [sys.executable, "-m", "dk", "--project", str(project.root)]
    order += ["retry", "1", "--no-behaviour-tests"]
    says(pi, f"import subprocess\nsubprocess.run({order!r}, check=True)\nprint('RESULT: done: do')")


def test_behaviour_tests_the_user_did_without_meanwhile_do_not_come_back(
    project: Project, pi: Path
) -> None:
    sent_on_without_tests(project, pi)
    drafts = "pathlib.Path('draft.feature').write_text('Feature: Draft')\n"
    paints = "pathlib.Path('colour.txt').write_text('blue')\nprint('RESULT: done')"
    asks = f"{drafts}print('RESULT: question: does a user see this?')"
    project.configure(coder=paints, tester=asks, settings=PRINCIPAL)
    project.dk("add", "Paint", "--spec", "Paint it.")

    project.dk("run")

    assert "#1 done" in project.dk("status") and project.merged("colour.txt") == "blue"
    assert project.merged("draft.feature") is None


def test_nor_do_they_with_an_update_left_to_resolve(project: Project, pi: Path) -> None:
    """Taken out but not saved, they would be back once the Principal had looked."""
    sent_on_without_tests(project, pi)
    tester = """
if 'no user sees this' in prompt:
    print('RESULT: blocked: then I write none'); sys.exit()
for name in ('draft.feature', 'README.md'):
    pathlib.Path(name).write_text('ours')
print('RESULT: done')
"""
    resolves = "if 'README.md' in prompt:\n    pathlib.Path('README.md').write_text('both')\n"
    project.configure(resolves + "print('RESULT: done')", tester=tester, settings=PRINCIPAL)
    project.dk("add", "Paint", "--spec", "Paint it.")
    project.dk("run")
    (project.root / "README.md").write_text("theirs")
    project.git("commit", "-qam", "another ticket")
    project.dk("reject", "1", "--note", "no user sees this")

    project.dk("run")

    assert "#1 done" in project.dk("status") and project.merged("README.md") == "both"
    assert project.merged("draft.feature") is None


def test_so_is_a_collision_the_coder_had_resolved(project: Project, pi: Path) -> None:
    """A real coder resolved the same one three times. Kept only as an update still open, it
    would have kept out what the project gained next, for which the ticket had stopped."""
    says(pi, "print('RESULT: question: the user has the hint')")
    root, resolved = str(project.root), project.root.parent / "tools" / "resolved"
    coder = f"""
import subprocess
def git(*args, cwd='.'):
    subprocess.run(['git', *args], cwd=cwd, check=True, stdout=sys.stderr)
one = pathlib.Path('one.txt')
if not one.exists():
    one.write_text('ours'); pathlib.Path({root!r}, one).write_text('theirs')
    git('add', one, cwd={root!r}); git('commit', '-qm', 'theirs', cwd={root!r})
elif '<<<<<<<' in one.read_text():
    one.write_text('both'); git('add', one)
    pathlib.Path({str(resolved)!r}).open('a').write('x')
if one.read_text() == 'both' and not pathlib.Path('hint.txt').exists():
    print('RESULT: blocked: there is no hint'); sys.exit()
print('RESULT: done')
"""
    halfway(project, coder)
    project.dk("run")
    assert "#1 stopped at code" in project.dk("status")
    (project.root / "hint.txt").write_text("in Catalan")
    project.git("add", "hint.txt")
    project.git("commit", "-qm", "the hint")

    project.dk("retry", "1")
    project.dk("run")

    assert "#1 done" in project.dk("status") and project.merged("one.txt") == "both"
    assert resolved.read_text() == "x"


def test_one_it_had_yet_to_resolve_is_told_again_to_whoever_goes_on(
    project: Project, pi: Path
) -> None:
    """Git puts no markers in a file that one side removed: saved as it was, nobody would know
    of it."""
    says(pi, "print('RESULT: done: use blue')")
    root = str(project.root)
    coder = f"""
import subprocess
old = pathlib.Path('old.txt')
if 'use blue' in prompt:
    if 'old.txt' in prompt: old.unlink()
elif 'conflict markers' in prompt:
    print('RESULT: question: which colour?'); sys.exit()
else:
    old.write_text('ours')
    for git in (['rm', '-q', 'old.txt'], ['commit', '-qm', 'it goes']):
        subprocess.run(['git', '-C', {root!r}, *git], check=True)
print('RESULT: done')
"""
    halfway(project, coder)

    project.dk("run")

    assert "#1 done" in project.dk("status") and project.merged("old.txt") is None


def test_what_a_check_left_goes_once_the_principal_has_looked(project: Project, pi: Path) -> None:
    says(pi, "print('RESULT: done: use blue')")
    fails_once = (
        "once = pathlib.Path(sys.argv[0]).with_name('once')\n"
        "if not once.exists():\n"
        "    once.touch(); pathlib.Path('left.txt').touch(); sys.exit(1)"
    )
    done = "pathlib.Path('a.txt').write_text('a')\nprint('RESULT: done')"
    project.configure(coder=done, check=fails_once, max_attempts=1, settings=PRINCIPAL)
    project.dk("add", "Paint", "--spec", "Paint it.")

    project.dk("run")

    assert "#1 done" in project.dk("status")
    assert project.merged("a.txt") == "a" and project.merged("left.txt") is None
