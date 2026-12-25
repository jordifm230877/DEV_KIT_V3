"""A merge cut short while the work is checked with what the project gained meanwhile, as when
the conversation is closed: those checks are made again before anything joins the project.

The next run found nothing new to take in, and merged what had never been checked. Found by
reading the code, 2026-12-25."""

from __future__ import annotations

import os
import shutil
import signal
import subprocess
import sys
import time
from collections.abc import Callable

import pytest
from conftest import Programs, Project
from test_pull_requests import GitHub, github  # noqa: F401

PULLS = 'merge = "pull-request"'
WORKS = """
mine = pathlib.Path({mine!r})
mine.parent.mkdir(parents=True, exist_ok=True)
mine.write_text('mine')
print('RESULT: done')
"""
# Another change joins the project meanwhile, too late for the ticket's copy to have it.
GAINS = """
import subprocess
came = pathlib.Path({root!r}, 'came.txt')
if not came.exists():
    came.write_text({came!r})
    for git in (['add', '-A'], ['commit', '-qm', 'came']):
        subprocess.run(['git', '-C', {root!r}, *git], check=True)
"""
# The first time it finds the two together it leaves files half written and goes on until it is
# cut off. After that it leaves a mark each time it runs to its end.
CHECK = """
import os, time
came, new, whose = pathlib.Path('came.txt'), pathlib.Path('new.txt'), os.getppid()
began, ended = (pathlib.Path({top!r}, name) for name in ('began', 'ended'))
if pathlib.Path({mine!r}).exists() and came.exists():
    if not began.exists():
        came.write_text('half written')
        new.write_text('half written')
        began.touch()
        while os.getppid() == whose:
            time.sleep(0.02)
        sys.exit('nobody waits for this any more')
    ended.open('a').write('x')
    apart = any(one.exists() and one.read_text() == 'apart' for one in (came, new))
    sys.exit('they do not work together' if apart else 0)
"""
# The user talks with the Principal until those checks are under way, and leaves.
LEAVES = """
import time
for _ in range(1000):
    if pathlib.Path({top!r}, 'began').exists():
        break
    time.sleep(0.02)
"""


def _set_up(
    project: Project, came: str, works: str = GAINS + WORKS, attempts: int = 1, **more: str
) -> None:
    """Work whose merge is cut short; `came` says whether it works with what came: `apart`."""
    where = {"root": str(project.root), "top": str(project.root.parent), "came": came}
    where["mine"] = "docs/howto/mine.md" if "documenter" in more else "mine.txt"
    coder, check, leaves = (body.format(**where) for body in (works, CHECK, LEAVES))
    more = {role: body or coder for role, body in more.items()}
    project.configure(coder, check, max_attempts=attempts, principal=leaves, **more)


def closed(project: Project) -> None:
    project.dk("talk")


def killed(project: Project) -> None:
    """The program ends with no time for anything, as when its terminal is closed."""
    run = subprocess.Popen([sys.executable, "-m", "dk", "--project", str(project.root), "run"])
    for _ in range(1000):
        if (project.root.parent / "began").exists():
            break
        time.sleep(0.02)
    run.kill()
    run.wait()


def as_git_does(project: Project, command: str, line: str) -> None:
    """Have a line of shell run each time Git is about to do `command`; needs `programs`."""
    git = project.root.parent / "bin" / "git"
    then = f'case "$*" in *"{command}"*) {line};; esac\nexec {shutil.which("git")} "$@"'
    git.write_text(f"#!/bin/sh\n{then}\n")
    git.chmod(0o755)


def ended(project: Project) -> int:
    """How many times the checks ran to their end on the work with what came."""
    mark = project.root.parent / "ended"
    return len(mark.read_text()) if mark.exists() else 0


@pytest.mark.parametrize("cut", [closed, killed])
def test_a_merge_cut_short_in_its_checks_has_them_made_again(
    project: Project, cut: Callable[[Project], None]
) -> None:
    _set_up(project, came="apart")
    project.dk("add", "Greet", "--spec", "Create mine.txt.")
    cut(project)
    assert "#1 merge" in project.dk("status")

    project.dk("run")

    assert project.merged("mine.txt") is None
    assert "they do not work together" in project.dk("show", "1")


def test_so_has_one_that_an_older_dk_cut_short(project: Project) -> None:
    """Its copies say nothing of what was checked in them, and there are some to go on with
    the day `dk` is updated."""
    _set_up(project, came="apart")
    project.dk("add", "Greet", "--spec", "Create mine.txt.")
    closed(project)
    shutil.rmtree(project.root / ".git" / "worktrees" / "ticket-1" / "refs")

    project.dk("run")

    assert project.merged("mine.txt") is None
    assert "they do not work together" in project.dk("show", "1")


def test_so_has_the_merge_of_documentation_which_has_no_checks_before_it(
    project: Project,
) -> None:
    _set_up(project, came="apart", documenter="")
    project.dk("document")
    closed(project)

    project.dk("run")

    assert project.merged("docs/howto/mine.md") is None
    assert "they do not work together" in project.dk("show", "1")


def test_documentation_that_does_not_go_with_what_came_goes_back_once_and_then_joins(
    project: Project,
) -> None:
    (project.root.parent / "began").touch()  # nothing is cut short here
    _set_up(project, came="apart", attempts=3, documenter="")
    project.dk("document")

    project.dk("run")

    assert "#1 done" in project.dk("status") and ended(project) == 1


def test_documentation_that_nothing_came_for_is_not_checked(project: Project) -> None:
    writes = WORKS.format(mine="docs/howto/mine.md")
    counts = f"pathlib.Path({str(project.root.parent)!r}, 'ended').open('a').write('x')"
    project.configure(writes, counts, documenter=writes)
    project.dk("document")

    project.dk("run")

    assert project.merged("docs/howto/mine.md") == "mine"
    assert ended(project) == 0


@pytest.mark.parametrize("left", ["came.txt", "new.txt"])
def test_what_those_checks_left_half_written_keeps_nothing_out(project: Project, left: str) -> None:
    """Git takes nothing in over a file that is not saved: the work was merged without having
    been checked with what it could not take in."""
    _set_up(project, came="fits")
    project.dk("add", "Greet", "--spec", "Create mine.txt.")
    closed(project)
    (project.root / left).write_text("apart")
    project.git("add", left)
    project.git("commit", "-qm", "came next")

    project.dk("run")

    assert project.merged("mine.txt") is None
    assert "they do not work together" in project.dk("show", "1")


def test_a_ticket_whose_copy_git_will_not_change_stops_and_says_why(project: Project) -> None:
    """A Git ended in the middle of its work leaves a lock, as when the computer goes off."""
    _set_up(project, came="fits")
    project.dk("add", "Greet", "--spec", "Create mine.txt.")
    closed(project)
    (project.root / ".git" / "worktrees" / "ticket-1" / "index.lock").touch()

    project.dk("run")

    assert "#1 stopped at merge" in project.dk("status")
    assert "index.lock" in project.dk("show", "1") and project.merged("mine.txt") is None


def test_what_git_cannot_bring_in_stops_the_ticket_and_says_why(project: Project) -> None:
    """A folder that a check left unwritable, and a file that came for it: the work was merged
    without having been checked with that file."""
    (project.root / "data").mkdir()
    (project.root / "data" / "old.txt").write_text("old")
    project.git("add", "data")
    gains = GAINS.replace("came.txt", "data/next.txt").format(root=str(project.root), came="next")
    closes = "pathlib.Path('data').chmod(0o500)"
    project.configure(gains + WORKS.format(mine="mine.txt"), closes)
    project.dk("add", "Greet", "--spec", "Create mine.txt.")

    project.dk("run")

    assert "#1 stopped at merge" in project.dk("status")
    assert "data/next.txt" in project.dk("show", "1") and project.merged("mine.txt") is None


def test_a_collision_that_git_settles_itself_is_checked_and_joins(project: Project) -> None:
    """Git ends as at any collision, but no file is left to resolve. So it is with a package
    split in two that the project adds to, and with an answer that `git rerere` knows."""
    (project.root / "orders").mkdir()
    for name in "abcd":
        (project.root / "orders" / f"{name}.txt").write_text(name * 99)
    project.git("add", "orders")
    gains = GAINS.replace("came.txt", "orders/came.txt").format(root=str(project.root), came="new")
    splits = """
for name, there in zip('abcd', ('model', 'model', 'api', 'api')):
    pathlib.Path(there).mkdir(exist_ok=True)
    pathlib.Path('orders', f'{name}.txt').rename(pathlib.Path(there, f'{name}.txt'))
"""
    counts = f"pathlib.Path({str(project.root.parent)!r}, 'ended').open('a').write('x')"
    together = "if pathlib.Path('model').exists() and list(pathlib.Path('.').rglob('came.txt')):"
    works = WORKS.format(mine="mine.txt")
    project.configure(gains + splits + works, f"{together}\n    {counts}", max_attempts=1)
    project.dk("add", "Split", "--spec", "Split the orders.")

    project.dk("run")

    assert project.merged("model/a.txt") and project.merged("orders/a.txt") is None
    assert "#1 done" in project.dk("status") and ended(project) == 1


def test_a_merge_made_as_the_conversation_is_closed_is_a_ticket_done(
    project: Project, programs: Programs
) -> None:
    """Its copy was being removed: the next run found none, and the ticket never ended."""
    _set_up(project, came="fits", works=WORKS)
    as_git_does(project, "worktree remove", f"touch {project.root.parent}/began; sleep 0.7")
    project.dk("add", "Greet", "--spec", "Create mine.txt.")

    closed(project)

    assert project.merged("mine.txt") == "mine" and "#1 done" in project.dk("status")


@pytest.mark.parametrize("gone", ["ticket-1/.git", "ticket-1/devkit.toml", "ticket-1"])
def test_so_is_one_whose_copy_was_being_removed_as_the_program_was_ended(
    project: Project, programs: Programs, gone: str
) -> None:
    """With the folder gone, every run after that ended with an error. What goes first of it
    depends on the order in which its disk lists the files."""
    corrects = "pathlib.Path('README.md').write_text('corrected')\n"  # has had no checks yet
    _set_up(project, came="", works=corrects + WORKS, documenter="")
    copies = project.root / ".devkit" / "work"
    as_git_does(project, "worktree remove", f"rm -rf {copies / gone}; kill -9 $PPID; exit")
    project.dk("document")
    run = [sys.executable, "-m", "dk", "--project", str(project.root), "run"]
    assert subprocess.run(run).returncode == -signal.SIGKILL
    (project.root.parent / "bin" / "git").unlink()

    project.dk("run")

    assert project.merged("README.md") == "corrected" and "#1 done" in project.dk("status")


def test_but_one_that_the_user_merged_is_still_checked_with_what_came(project: Project) -> None:
    (project.root.parent / "began").touch()  # nothing is cut short here
    _set_up(project, came="", works=WORKS)
    (project.root / "mine.txt").write_text("the user's own")
    project.dk("add", "Greet", "--spec", "Create mine.txt.")
    project.dk("run")
    assert "the merge could not be done" in project.dk("show", "1")
    (project.root / "mine.txt").unlink()
    (project.root / "came.txt").write_text("apart")
    project.git("add", "came.txt")
    project.git("commit", "-qm", "came")
    project.git("merge", "-q", "--no-edit", "ticket/1")

    project.dk("retry", "1")
    project.dk("run")

    assert "they do not work together" in project.dk("show", "1")


def test_work_that_was_being_saved_as_the_conversation_was_closed_is_not_asked_for_again(
    project: Project, programs: Programs
) -> None:
    top = project.root.parent
    works = f"pathlib.Path({str(top)!r}, 'asked').open('a').write('x')\n{WORKS}"
    _set_up(project, came="", works=works)
    as_git_does(project, "commit -qm Ticket", f"touch {top}/began; sleep 0.7")
    project.dk("add", "Greet", "--spec", "Create mine.txt.")
    closed(project)

    project.dk("run")

    assert project.merged("mine.txt") == "mine" and (top / "asked").read_text() == "x"


def test_but_it_does_not_go_on_past_tests_that_the_user_sent_back_meanwhile(
    project: Project, programs: Programs
) -> None:
    top, tests = project.root.parent, "pathlib.Path('a.feature').write_text('Feature: A')\n"
    _set_up(project, came="", works=WORKS, tester=tests + "print('RESULT: done')")
    project.dk("add", "Greet", "--spec", "Create mine.txt.")
    project.dk("run")
    project.dk("approve", "1")
    dk = f"PATH={os.environ['PATH']!r} {sys.executable} -m dk --project {project.root}"
    sent = f"{dk} pause 1; {dk} reject 1 --note 'not that'"
    as_git_does(project, "commit -qm Ticket", f"touch {top}/began; {sent}; sleep 0.7")

    closed(project)

    assert "#1 specify" in project.dk("status")


def test_what_came_is_taken_in_and_checked_where_the_users_git_only_fast_forwards(
    project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Git refused to take it in, as the user had told it to in their own merges, and the work
    was merged without having been checked with it."""
    config = project.root.parent / "gitconfig"
    config.write_text("[user]\n\tname = U\n\temail = u@x.invalid\n[merge]\n\tff = only\n")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(config))
    (project.root.parent / "began").touch()  # nothing is cut short here
    _set_up(project, came="fits")
    project.dk("add", "Greet", "--spec", "Create mine.txt.")

    project.dk("run")

    assert "#1 done" in project.dk("status") and ended(project) == 1


def test_work_that_shows_what_a_collision_looks_like_joins_the_project(project: Project) -> None:
    """Its lines are like the markers that Git leaves, and nobody has anything to resolve."""
    (project.root.parent / "began").touch()  # nothing is cut short here
    shows = WORKS.replace("write_text('mine')", "write_text('<<<<<<< HEAD')")
    _set_up(project, came="fits", works=GAINS + shows)
    project.dk("add", "Greet", "--spec", "Create mine.txt.")

    project.dk("run")

    assert "#1 done" in project.dk("status") and project.merged("mine.txt") == "<<<<<<< HEAD"


def test_a_merge_cut_short_before_its_first_check_is_not_made(
    project: Project, programs: Programs
) -> None:
    """`crapper` and `dryer` look at the work before its checks, and a project may have none
    besides: the merge was made as the conversation was being closed."""
    _set_up(project, came="fits")
    where = {"top": str(project.root.parent), "mine": "mine.txt"}
    programs.does("crapper", CHECK.format(**where))
    settings = project.root / "devkit.toml"
    settings.write_text(settings.read_text().split("[checks]")[0])
    project.git("commit", "-qam", "no checks")
    project.dk("add", "Greet", "--spec", "Create mine.txt.")

    closed(project)
    assert project.merged("mine.txt") is None
    project.dk("run")

    assert project.merged("mine.txt") == "mine"
    assert ended(project) == 1


def test_a_branch_is_not_sent_before_the_checks_that_were_cut_short_are_made_again(
    project: Project,
    github: GitHub,  # noqa: F811
) -> None:
    _set_up(project, came="apart", settings=PULLS)
    project.dk("add", "Greet", "--spec", "Create mine.txt.")
    closed(project)

    project.dk("run")

    assert not github.asked("pr", "create")
    assert "they do not work together" in project.dk("show", "1")


def test_nor_is_one_that_was_behind_when_github_no_longer_says_so(
    project: Project,
    github: GitHub,  # noqa: F811
) -> None:
    """After the main branch moves, GitHub says that it does not know until it has worked out
    how the pull request stands."""
    _set_up(project, came="apart", works=WORKS, settings=PULLS)
    project.dk("add", "Greet", "--spec", "Create mine.txt.")
    project.dk("run")
    (project.root / "came.txt").write_text("apart")
    project.git("add", "came.txt")
    project.git("commit", "-qm", "came")
    project.git("push", "-q", "origin", "main")
    github.says("ticket/1", mergeStateStatus="BEHIND")
    closed(project)
    github.says("ticket/1", mergeStateStatus="UNKNOWN", mergeable="UNKNOWN")

    project.dk("run")

    assert github.has("show", "ticket/1:mine.txt") == "mine"
    assert github.has("show", "ticket/1:came.txt") == ""
    assert "they do not work together" in project.dk("show", "1")


def test_once_made_again_they_are_not_made_at_every_look_at_the_pull_request(
    project: Project,
    github: GitHub,  # noqa: F811
) -> None:
    _set_up(project, came="fits", settings=PULLS)
    own = project.root.parent / "own" / "ticket-1"  # so that Git calls the copy something else
    project.git("worktree", "add", "-q", "--detach", str(own))
    project.dk("add", "Greet", "--spec", "Create mine.txt.")
    closed(project)
    project.dk("run")
    assert "waits for its pull request" in project.dk("status")

    project.dk("run")

    assert project.merged("mine.txt") == "mine"
    assert ended(project) == 1


def test_the_pull_request_of_each_ticket_is_checked_with_the_others_merged_meanwhile(
    project: Project,
    github: GitHub,  # noqa: F811
) -> None:
    """What was checked last, in another ticket's copy, says nothing of this one."""
    writes = "name = 'one.txt' if '#1' in prompt else 'two.txt'\npathlib.Path(name).touch()"
    apart = "both = pathlib.Path('one.txt').exists() and pathlib.Path('two.txt').exists()"
    project.configure(
        f"{writes}\nprint('RESULT: done')",
        f"{apart}\nsys.exit('they do not work together' if both else 0)",
        max_attempts=1,
        settings=PULLS,
    )
    project.dk("add", "One", "--spec", "Create one.txt.")
    project.dk("run")
    github.checks("ticket/1", build="PENDING")
    project.dk("add", "Two", "--spec", "Create two.txt.")
    project.dk("run")
    project.dk("run")
    assert "#2 done" in project.dk("status")
    github.says("ticket/1", mergeStateStatus="BEHIND")

    project.dk("run")

    assert "they do not work together" in project.dk("show", "1")
    assert github.has("ls-tree", "--name-only", "ticket/1", "two.txt") == ""


def test_what_the_coder_already_had_is_not_checked_again_at_the_merge(project: Project) -> None:
    (project.root.parent / "began").touch()  # nothing is cut short here
    rejects_once = (
        "asked = pathlib.Path(sys.argv[0]).with_name('asked')\n"
        "print('RESULT: approved' if asked.exists() else 'RESULT: rejected: once more')\n"
        "asked.touch()"
    )
    _set_up(project, came="fits", attempts=2, verifier=rejects_once)
    project.dk("add", "Greet", "--spec", "Create mine.txt.")

    project.dk("run")

    assert project.merged("mine.txt") == "mine"
    assert ended(project) == 1


def test_a_file_that_the_project_moved_into_its_documentation_left_its_code(
    project: Project,
) -> None:
    (project.root / "used.txt").write_text("used")
    project.git("add", "used.txt")
    moves = f"""
import subprocess
if pathlib.Path({str(project.root)!r}, 'used.txt').exists():
    pathlib.Path({str(project.root)!r}, 'docs').mkdir()
    for git in (['mv', 'used.txt', 'docs/used.txt'], ['commit', '-qm', 'moved']):
        subprocess.run(['git', '-C', {str(project.root)!r}, *git], check=True)
"""
    needs = "sys.exit(0 if pathlib.Path('used.txt').exists() else 'it needs used.txt')"
    project.configure(moves + WORKS.format(mine="mine.txt"), needs, max_attempts=1)
    project.dk("add", "Greet", "--spec", "Create mine.txt.")

    project.dk("run")

    assert project.merged("mine.txt") is None
    assert "it needs used.txt" in project.dk("show", "1")


@pytest.mark.parametrize("where", ["--detach", "-b look", "HEAD^"])
def test_a_copy_that_its_verifier_left_elsewhere_in_git_is_put_back(
    project: Project, where: str
) -> None:
    """The verifier is told which commit the work started from, and may go and look there.
    What the copy took in afterwards was not in the ticket's branch: the work was merged as
    if nothing had come, or, once it was sent back, as it was before its correction."""
    (project.root.parent / "began").touch()  # nothing is cut short here
    looks = (
        f"import subprocess\nsubprocess.run(['git', 'checkout', '-q', *{where.split()!r}])\n"
        "print('RESULT: approved')"
    )
    _set_up(project, came="apart", verifier=looks)
    project.dk("add", "Greet", "--spec", "Create mine.txt.")

    project.dk("run")

    assert project.merged("mine.txt") is None
    assert "they do not work together" in project.dk("show", "1")


@pytest.mark.parametrize("where", ["HEAD", "main"])
def test_so_is_one_that_its_checks_left_elsewhere(project: Project, where: str) -> None:
    """At the project's own commit, what came was taken for checked with the work."""
    (project.root.parent / "began").touch()  # nothing is cut short here
    _set_up(project, came="apart")
    check = project.root.parent / "tools" / "check.py"
    moves = f"subprocess.run(['git', 'checkout', '-q', '--detach', {where!r}])\n"
    check.write_text(f"{check.read_text()}import subprocess\n{moves}")
    project.dk("add", "Greet", "--spec", "Create mine.txt.")

    project.dk("run")

    assert project.merged("mine.txt") is None
    assert "they do not work together" in project.dk("show", "1")


def test_a_correction_is_what_joins_wherever_its_verifier_left_the_copy(project: Project) -> None:
    corrects = (
        "right = 'too short' in prompt\n"
        "pathlib.Path('mine.txt').write_text('right' if right else 'wrong')\n"
        "print('RESULT: done')"
    )
    rejects = (
        "import subprocess\nsubprocess.run(['git', 'checkout', '-q', '--detach'])\n"
        "right = pathlib.Path('mine.txt').read_text() == 'right'\n"
        "print('RESULT: approved' if right else 'RESULT: rejected: too short')"
    )
    project.configure(corrects, verifier=rejects)
    project.dk("add", "Greet", "--spec", "Create mine.txt.")

    project.dk("run")

    assert project.merged("mine.txt") == "right"


def test_a_folder_left_of_a_copy_never_has_git_change_the_users_own_files(
    project: Project,
    github: GitHub,  # noqa: F811
) -> None:
    """Without a `.git` of its own, Git takes a folder for part of the project around it. A
    real project had one, empty, where the copy of a finished ticket had been."""
    project.dk("add", "Greet", "--spec", "Say hello.")
    project.dk("run")
    (project.root / ".devkit" / "work" / "ticket-1" / ".git").unlink()
    project.git("worktree", "prune")  # as Git does by itself after some time
    (project.root / "README.md").write_text("not committed yet\n")
    github.says("ticket/1", mergeStateStatus="BEHIND")

    project.dk("run")

    assert project.merged("README.md") == "not committed yet\n"


def test_nor_does_one_whose_coder_took_that_out_of_it(project: Project) -> None:
    """What the user had not committed was saved as the ticket's work, in the main branch."""
    project.configure("pathlib.Path('.git').unlink()\nprint('RESULT: done')")
    (project.root / "README.md").write_text("not committed yet\n")
    before = project.git("log", "--oneline", "--all")
    project.dk("add", "Greet", "--spec", "Say hello.")

    assert "not a git repository" in project.refused("run")

    assert project.git("status", "--porcelain") == "M README.md"
    assert project.git("log", "--oneline", "--all") == before


def test_nor_does_one_that_is_there_before_the_copy(project: Project) -> None:
    (project.root / ".devkit" / "work" / "ticket-1").mkdir(parents=True)
    works = "pathlib.Path('hello.txt').write_text('hello')\nprint('RESULT: done')"
    project.configure(works, "sys.exit(0 if pathlib.Path('hello.txt').exists() else 1)")
    (project.root / "README.md").write_text("not committed yet\n")
    project.dk("add", "Greet", "--spec", "Say hello.")

    project.dk("run")

    assert "#1 done" in project.dk("status") and project.merged("hello.txt") == "hello"
    assert project.merged("README.md") == "not committed yet\n"


@pytest.mark.parametrize("known", [False, True], ids=["to-git-it-is-there", "git-knows"])
def test_a_pull_request_behind_whose_copy_is_gone_stops_no_ticket_but_its_own(
    project: Project,
    github: GitHub,  # noqa: F811
    programs: Programs,
    known: bool,
) -> None:
    """Every run ended with an error. Its branch keeps the work: a copy made for the Principal's
    look would begin it anew."""
    programs.does("pi", "print('RESULT: done: go on')")
    principal = '[[agents]]\nname = "principal"\nrole = "principal"\nprogram = "pi"\nmodel = "m"\n'
    with (project.root / "devkit.toml").open("a") as settings:
        settings.write(principal)
    project.git("commit", "-qam", "a Principal")
    project.dk("add", "Greet", "--spec", "Say hello.")
    project.dk("run")
    shutil.rmtree(project.root / ".devkit" / "work" / "ticket-1")
    if known:
        project.git("worktree", "prune")
    github.says("ticket/1", mergeStateStatus="BEHIND")
    project.dk("add", "Another", "--spec", "Say hello.")

    project.dk("run")

    status = project.dk("status")
    assert "#1 stopped at merge" in status and "ticket-1" in project.dk("show", "1")
    assert "waits for its pull request" in status
    assert project.git("show", "ticket/1:hello.txt") == "hello"


@pytest.mark.parametrize("cut", [closed, killed])
def test_a_coder_cut_short_goes_on_from_what_it_had_half_done(
    project: Project, cut: Callable[[Project], None]
) -> None:
    """Only at a merge is the copy put back before it takes in what came."""
    half_done = """
import subprocess, time
half, began = pathlib.Path('half.txt'), pathlib.Path({top!r}, 'began')
if not began.exists():
    commit = 'git -c user.name=it -c user.email=it commit -q --allow-empty -m begun'
    subprocess.run(commit, shell=True, check=True)
    half.write_text('half done')
    subprocess.run(['git', 'add', 'half.txt'], check=True)
    began.touch()
    time.sleep(60)
pathlib.Path({mine!r}).write_text(half.read_text() if half.exists() else 'begun again')
print('RESULT: done')
"""
    _set_up(project, came="", works=half_done)
    project.dk("add", "Greet", "--spec", "Create mine.txt.")
    cut(project)
    (project.root / "README.md").write_text("came next\n")
    project.git("commit", "-qam", "came next")

    project.dk("run")

    assert project.merged("mine.txt") == "half done"


@pytest.mark.parametrize("renamed", [False, True])
def test_a_pull_request_is_merged_though_its_ticket_has_no_copy_here_any_more(
    project: Project,
    github: GitHub,  # noqa: F811
    renamed: bool,
) -> None:
    """The copies take room, and the branch is all that a waiting pull request needs while
    GitHub does not find it behind. Nor does Git know the copies of a project whose folder was
    renamed meanwhile."""
    project.dk("add", "Greet", "--spec", "Say hello.")
    project.dk("run")
    if renamed:
        project.root = project.root.rename(project.root.with_name("renamed"))
    else:
        shutil.rmtree(project.root / ".devkit" / "work" / "ticket-1")

    project.dk("run")

    assert "#1 done" in project.dk("status")
    assert github.has("show", "main:hello.txt") == "hello"
