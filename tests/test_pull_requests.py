"""A project several people work merges each ticket by a pull request on GitHub: `dk` sends
the ticket's branch, opens the pull request and merges it once its checks there passed.

GitHub is a stand-in for `gh` that keeps the pull requests in a file beside itself and
merges in the project's remote as GitHub would."""

from __future__ import annotations

import json
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from conftest import GIT, Programs, Project

DONE = "pathlib.Path('hello.txt').write_text('hello')\nprint('RESULT: done')"
GH = """
import subprocess
kept = here / "pulls.json"
pulls = json.loads(kept.read_text()) if kept.exists() else {}
args = sys.argv[1:]
def git(*what, cwd=None):
    return subprocess.run(["git", "-c", "user.name=GitHub", "-c", "user.email=gh@example.invalid",
                           *what], cwd=cwd, capture_output=True, text=True, check=True).stdout
if args[:2] == ["pr", "view"]:
    if args[2] not in pulls:
        sys.exit(f'no pull requests found for branch "{args[2]}"')
    print(json.dumps(pulls[args[2]]))
elif args[:2] == ["pr", "create"]:
    branch = args[args.index("--head") + 1]
    pulls[branch] = {"state": "OPEN", "url": f"https://github.invalid/pull/{len(pulls) + 1}",
                     "mergeable": "MERGEABLE", "mergeStateStatus": "CLEAN",
                     "statusCheckRollup": []}
    print(f"Creating pull request for {branch}\\n\\n" + pulls[branch]["url"])
elif args[:2] == ["pr", "merge"]:
    remote = git("remote", "get-url", "origin").strip()
    clone = here / "merging"
    git("clone", "-q", remote, str(clone))
    git("merge", "-q", "--no-ff", "-m", "Merge pull request", f"origin/{args[2]}", cwd=clone)
    git("push", "-q", "origin", "main", cwd=clone)
    subprocess.run(["rm", "-rf", str(clone)])
    pulls[args[2]]["state"] = "MERGED"
else:
    sys.exit(f"the stand-in for gh does not know {args}")
kept.write_text(json.dumps(pulls))
"""


class GitHub:
    def __init__(self, project: Project, programs: Programs) -> None:
        self._project, self._programs = project, programs
        self._kept = project.root.parent / "bin" / "pulls.json"
        programs.does("gh", GH)

    def says(self, branch: str, **what: object) -> None:
        """Have GitHub say this of the branch's pull request from now on."""
        pulls = json.loads(self._kept.read_text())
        pulls[branch] |= what
        self._kept.write_text(json.dumps(pulls))

    def checks(self, branch: str, **results: str) -> None:
        """The checks of the branch's pull request, each with how it ended or `PENDING`."""
        runs = [
            {"name": name, "status": "IN_PROGRESS", "conclusion": ""}
            if result == "PENDING"
            else {"name": name, "status": "COMPLETED", "conclusion": result}
            for name, result in results.items()
        ]
        self.says(branch, statusCheckRollup=runs)

    def asked(self, *first: str) -> list[list[str]]:
        return [call for call in self._programs.calls("gh") if call[: len(first)] == list(first)]

    def has(self, *args: str) -> str:
        """What Git says of the project's remote."""
        there = self._project.root.parent / "remote.git"
        return subprocess.run([*GIT, *args], cwd=there, capture_output=True, text=True).stdout


@pytest.fixture
def github(project: Project, programs: Programs) -> GitHub:
    remote = project.root.parent / "remote.git"
    if not remote.exists():  # a project that keeps its own list may merge this way too
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", remote], check=True)
        project.git("remote", "add", "origin", str(remote))
    project.configure(coder=DONE, settings='merge = "pull-request"')
    project.git("push", "-q", "origin", "main")
    return GitHub(project, programs)


def coder(project: Project, body: str) -> None:
    script = project.root.parent / "tools" / "coder.py"
    script.write_text(f"import sys, pathlib\nprompt = sys.stdin.read()\n{body}\n")


def test_a_finished_ticket_is_sent_as_a_pull_request_and_not_merged_here(
    project: Project, github: GitHub
) -> None:
    project.dk("add", "Greet", "--spec", "Say hello.")

    project.dk("run")

    waits = "#1 merge  Greet  waits for its pull request https://github.invalid/pull/1"
    assert waits in project.dk("status")
    assert project.merged("hello.txt") is None
    assert github.has("show", "ticket/1:hello.txt") == "hello"
    (opened,) = github.asked("pr", "create")
    assert opened[2:6] == ["--head", "ticket/1", "--base", "main"]
    assert "Greet" in opened[opened.index("--title") + 1]
    assert "Say hello." in opened[opened.index("--body") + 1]


def test_a_pull_request_is_merged_once_nothing_of_it_is_pending_or_failed(
    project: Project, github: GitHub
) -> None:
    project.dk("add", "Greet", "--spec", "Say hello.")
    project.dk("run")
    github.checks("ticket/1", build="SUCCESS", lint="SKIPPED")

    project.dk("run")

    assert "#1 done" in project.dk("status")
    assert project.merged("hello.txt") == "hello"
    assert github.has("show", "main:hello.txt") == "hello"
    assert "ticket/1" not in github.has("branch", "--list")
    assert not (project.root / ".devkit" / "work" / "ticket-1").exists()


@pytest.mark.parametrize(
    "says",
    [
        {"statusCheckRollup": [{"name": "build", "status": "IN_PROGRESS", "conclusion": ""}]},
        {"statusCheckRollup": [{"context": "ci/other", "state": "PENDING"}]},
        {"mergeStateStatus": "BLOCKED"},
        {"mergeable": "UNKNOWN"},
    ],
)
def test_a_pull_request_waits_while_github_is_not_ready_to_merge_it(
    project: Project, github: GitHub, says: dict[str, object]
) -> None:
    project.dk("add", "Greet", "--spec", "Say hello.")
    project.dk("run")
    github.says("ticket/1", **says)

    project.dk("run")

    assert "waits for its pull request" in project.dk("status")
    assert not github.asked("pr", "merge")
    assert project.dk("show", "1").count("  merge:") == 1, "said once, not at every look"
    github.says("ticket/1", mergeStateStatus="CLEAN", mergeable="MERGEABLE")
    github.checks("ticket/1", build="SUCCESS")
    project.dk("run")
    assert "#1 done" in project.dk("status")


def test_a_pull_request_github_has_just_heard_of_is_not_merged_yet(
    project: Project, github: GitHub
) -> None:
    """Tried on GitHub: for some seconds after a pull request is opened it has no checks
    and counts as ready, and only then do they start."""
    project.dk("add", "Greet", "--spec", "Say hello.")
    project.dk("run")
    now = datetime.now(UTC)
    github.says("ticket/1", updatedAt=f"{now - timedelta(seconds=20):%Y-%m-%dT%H:%M:%SZ}")

    project.dk("run")

    assert not github.asked("pr", "merge")
    github.says("ticket/1", updatedAt=f"{now - timedelta(seconds=200):%Y-%m-%dT%H:%M:%SZ}")
    project.dk("run")
    assert "#1 done" in project.dk("status")


def test_checks_that_fail_on_github_send_the_ticket_back_to_the_coder(
    project: Project, github: GitHub
) -> None:
    project.dk("add", "Greet", "--spec", "Say hello.")
    project.dk("run")
    github.checks("ticket/1", build="SUCCESS", tests="FAILURE")
    github.says("ticket/1", mergeStateStatus="UNSTABLE")
    coder(
        project,
        "pathlib.Path(sys.argv[0]).with_name('told.txt').write_text(prompt)\n"
        "pathlib.Path('hello.txt').write_text('hello again')\nprint('RESULT: done')",
    )

    project.dk("run")

    told = (project.root.parent / "tools" / "told.txt").read_text()
    assert "tests" in told and "https://github.invalid/pull/1" in told
    assert github.has("show", "ticket/1:hello.txt") == "hello again"
    assert not github.asked("pr", "merge"), "what was just sent has yet to be checked there"
    assert "waits for its pull request" in project.dk("status")
    assert len(github.asked("pr", "create")) == 1
    github.checks("ticket/1", build="SUCCESS", tests="SUCCESS")
    project.dk("run")
    assert project.merged("hello.txt") == "hello again"


def test_a_pull_request_closed_unmerged_stops_its_ticket(project: Project, github: GitHub) -> None:
    project.dk("add", "Greet", "--spec", "Say hello.")
    project.dk("run")
    github.says("ticket/1", state="CLOSED")

    project.dk("run")

    assert "#1 stopped at merge" in project.dk("status")
    assert "closed" in project.dk("show", "1")


def test_a_pull_request_merged_by_somebody_else_ends_its_ticket(
    project: Project, github: GitHub
) -> None:
    project.dk("add", "Greet", "--spec", "Say hello.")
    project.dk("run")
    subprocess.run(["gh", "pr", "merge", "ticket/1", "--merge"], cwd=project.root, check=True)

    project.dk("run")

    assert "#1 done" in project.dk("status") and project.merged("hello.txt") == "hello"
    assert len(github.asked("pr", "merge")) == 1


def test_only_the_tickets_that_follow_one_wait_for_its_pull_request(
    project: Project, github: GitHub
) -> None:
    coder(
        project,
        "name = 'b' if 'second' in prompt else 'c' if 'third' in prompt else 'a'\n"
        "pathlib.Path(name + '.txt').write_text(name)\nprint('RESULT: done')",
    )
    project.dk("add", "A", "--spec", "The first.")
    project.dk("add", "B", "--spec", "The second.", "--after", "1")
    project.dk("add", "C", "--spec", "The third.")

    project.dk("run")

    status = project.dk("status")
    assert "#1 merge  A  waits for its pull request" in status
    assert "#3 merge  C  waits for its pull request" in status
    assert "waits for #1" in status and "coder-1 started" not in project.dk("show", "2")
    project.dk("run")
    assert github.has("show", "ticket/2:a.txt") == "a", "it starts from what was merged"


def test_a_pull_request_is_looked_at_while_the_only_coder_builds_another_ticket(
    project: Project, github: GitHub
) -> None:
    """A real ticket's pull request failed its checks on GitHub and nothing was done about
    it: the project's one coder was building the next ticket, and the wait counted as his."""
    coder(
        project,
        "import subprocess, time\n"
        "remote = pathlib.Path(sys.argv[0]).parent.parent / 'remote.git'\n"
        "seen = lambda: subprocess.run(['git', 'cat-file', '-e', 'main:b.txt'], cwd=remote,\n"
        "                              capture_output=True).returncode == 0\n"
        "if 'second' in prompt:\n"
        "    pathlib.Path('b.txt').write_text('b')\n"
        "else:\n"
        "    ends = time.monotonic() + 10\n"
        "    while not seen() and time.monotonic() < ends:\n"
        "        time.sleep(0.1)\n"
        "    pathlib.Path('a.txt').write_text('merged' if seen() else 'not merged')\n"
        "print('RESULT: done')",
    )
    project.dk("add", "A", "--spec", "The first.")
    project.dk("pause", "1")
    project.dk("add", "B", "--spec", "The second.")
    project.dk("run")
    assert "#2 merge  B  waits for its pull request" in project.dk("status")
    github.checks("ticket/2", build="SUCCESS")
    project.dk("retry", "1", "--note", "go on")

    project.dk("run")

    assert github.has("show", "ticket/1:a.txt") == "merged"


def test_a_commit_status_that_failed_sends_the_ticket_back_as_a_check_does(
    project: Project, github: GitHub
) -> None:
    """A service that reports to GitHub the older way says `context` and `state`, where a
    check run says `name` and `conclusion`."""
    project.dk("add", "Greet", "--spec", "Say hello.")
    project.dk("run")
    github.says("ticket/1", statusCheckRollup=[{"context": "ci/legacy", "state": "FAILURE"}])

    project.dk("run")

    assert "failed on GitHub: ci/legacy" in project.dk("show", "1")
    assert not github.asked("pr", "merge")


@pytest.mark.parametrize("found", [{"mergeStateStatus": "BEHIND"}, {"mergeable": "CONFLICTING"}])
def test_a_branch_github_finds_behind_gains_what_the_main_branch_has(
    project: Project, github: GitHub, tmp_path: Path, found: dict[str, object]
) -> None:
    project.dk("add", "Greet", "--spec", "Say hello.")
    project.dk("run")
    other = Project(tmp_path / "other", project._capsys)
    project.git("clone", "-q", str(tmp_path / "remote.git"), str(other.root))
    (other.root / "notes.txt").write_text("notes\n")
    other.git("add", "notes.txt")
    other.git("commit", "-qm", "notes")
    other.git("push", "-q", "origin", "main")
    github.says("ticket/1", **found)

    project.dk("run")

    assert github.has("show", "ticket/1:notes.txt") == "notes\n"
    assert not github.asked("pr", "merge")


def test_a_branch_has_what_the_main_branch_gained_meanwhile_before_it_is_sent(
    project: Project, github: GitHub, tmp_path: Path
) -> None:
    remote, other = str(tmp_path / "remote.git"), str(tmp_path / "other")
    coder(
        project,
        "import subprocess\n"
        "def git(*args, cwd=None):\n"
        "    subprocess.run(['git', '-c', 'user.name=T', '-c', 'user.email=t@example.invalid',"
        " *args], cwd=cwd, check=True, capture_output=True)\n"
        f"git('clone', '-q', {remote!r}, {other!r})\n"
        f"pathlib.Path({other!r}, 'notes.txt').write_text('notes')\n"
        f"git('add', 'notes.txt', cwd={other!r})\n"
        f"git('commit', '-qm', 'notes', cwd={other!r})\n"
        f"git('push', '-q', 'origin', 'main', cwd={other!r})\n" + DONE,
    )
    project.dk("add", "Greet", "--spec", "Say hello.")

    project.dk("run")

    assert github.has("show", "ticket/1:notes.txt") == "notes"


def test_a_pull_request_that_cannot_be_merged_stops_its_ticket_with_what_github_said(
    project: Project, github: GitHub, programs: Programs
) -> None:
    project.dk("add", "Greet", "--spec", "Say hello.")
    project.dk("run")
    programs.does("gh", "if sys.argv[1:3] == ['pr', 'merge']:\n    sys.exit('squash only')\n" + GH)

    project.dk("run")

    assert "#1 stopped at merge" in project.dk("status")
    assert "squash only" in project.dk("show", "1")


@pytest.mark.parametrize(
    ("order", "left"), [("cancel", "#1 cancelled"), ("pause", "#1 stopped at merge")]
)
def test_a_pull_request_whose_ticket_is_stopped_while_it_is_looked_at_is_not_merged(
    project: Project, github: GitHub, programs: Programs, order: str, left: str
) -> None:
    project.dk("add", "Greet", "--spec", "Say hello.")
    project.dk("run")
    asks = [sys.executable, "-m", "dk", "--project", str(project.root), order, "1"]
    said = "check=True, capture_output=True"
    looks = f"if sys.argv[1:3] == ['pr', 'view']:\n    subprocess.run({asks}, {said})\n"
    programs.does("gh", "import subprocess\n" + looks + GH)

    project.dk("run")

    assert github.asked("pr", "merge") == [] and left in project.dk("status")
    assert project.merged("hello.txt") is None


@pytest.mark.parametrize(
    ("order", "left"), [("cancel", "#2 cancelled"), ("pause", "#2 stopped at merge")]
)
def test_a_ticket_stopped_while_it_waits_its_turn_to_merge_is_not_merged(
    project: Project, github: GitHub, monkeypatch: pytest.MonkeyPatch, order: str, left: str
) -> None:
    """Merges take turns, and the checks of the one before may take an hour."""
    asks = [sys.executable, "-m", "dk", "--project", str(project.root), order, "2"]
    kept = str(project.root.parent / "bin" / "pulls.json")
    check = (
        "import pathlib, subprocess, time\n"
        "if pathlib.Path('1.txt').exists() and pathlib.Path('gained.txt').exists():\n"
        "    time.sleep(1)  # the other one is looked at meanwhile, and waits\n"
        f"    kept = pathlib.Path({kept!r})\n"
        '    passed = \'"COMPLETED", "conclusion": "SUCCESS"\'\n'
        '    pending = \'"IN_PROGRESS", "conclusion": ""\'\n'
        "    kept.write_text(kept.read_text().replace(pending, passed))\n"
        f"    subprocess.run({asks}, check=True)"
    )
    (project.root.parent / "tools" / "check.py").write_text(check)
    numbered = "pathlib.Path(prompt.split('Ticket #')[1][0] + '.txt').write_text('x')"
    coder(project, f"{numbered}\nprint('RESULT: done')")
    project.dk("add", "First", "--spec", "x")
    project.dk("add", "Second", "--spec", "y")
    project.dk("run")
    (project.root / "gained.txt").write_text("x")
    project.git("add", "gained.txt")
    project.git("commit", "-qm", "meanwhile")
    project.git("push", "-q", "origin", "main")
    github.says("ticket/1", mergeStateStatus="BEHIND")
    github.checks("ticket/2", build="PENDING")

    monkeypatch.setattr("dk.unaided._LOOK", 0.1)
    project.dk("run")

    assert left in project.dk("status")
    assert "2.txt" not in github.has("ls-tree", "--name-only", "main")


def test_a_night_shift_stays_until_its_pull_request_is_merged(
    project: Project, github: GitHub, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A night's audit report waited nine hours for its pull request: the run that opened it
    ended a second later, the conversation was on another computer, and that one started no
    other work on the whole project meanwhile."""
    monkeypatch.setattr("dk.unaided._LOOK", 0.1)
    writes = "pathlib.Path('docs/howto').mkdir(parents=True, exist_ok=True)\n"
    writes += "pathlib.Path('docs/howto/greet.md').write_text('# Greet\\n')\nprint('RESULT: done')"
    project.configure(coder=DONE, documenter=writes, settings='merge = "pull-request"')

    project.dk("night", "document")

    assert "#1 done  Documentation" in project.dk("status")
    assert github.has("show", "main:docs/howto/greet.md") == "# Greet\n"


def test_how_a_project_merges_is_one_of_two_ways(project: Project) -> None:
    project.configure(coder=DONE, settings='merge = "rebase"')

    said = project.refused("run")

    assert "direct" in said and "pull-request" in said
