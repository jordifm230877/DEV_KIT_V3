"""A separate copy of the code for each ticket, and bringing finished work into the project.

The user's own checkout is only touched by the final merge. Git never runs hooks or helper
programs that an agent could have planted.
"""

from __future__ import annotations

import os
import subprocess
import tempfile
import threading
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path

# Names are given as they are, and one that is not UTF-8, as old computers left, is still read.
_SAFE = ("-c", "core.hooksPath=/dev/null", "-c", "core.quotePath=false")
_AUTHOR = ("-c", "user.name=DevKit", "-c", "user.email=devkit@localhost")
_CHECKED = "refs/worktree/checked"  # in a copy, and gone with it: see `checked`


class Workspace:
    def __init__(self, project: Path, home: Path, shared: bool = False) -> None:
        """`shared` says the project's work comes from its remote and goes there."""
        self.project, self._project, self._home, self._shared = project, project, home, shared
        self._alone = threading.RLock()  # one at a time on the project's own checkout

    def _git(self, cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
        command = ["git", *_SAFE, *_AUTHOR, *args]
        # In a copy without its `.git`, Git would take the user's checkout around it for it.
        env = os.environ | {"GIT_CEILING_DIRECTORIES": str(self._home)}
        return subprocess.run(command, cwd=cwd, env=env, capture_output=True, errors="replace")

    def _must(self, cwd: Path, *args: str) -> str:
        done = self._git(cwd, *args)
        if done.returncode != 0:
            raise RuntimeError(f"git {args[0]} failed: {done.stderr.strip()}")
        return done.stdout.strip()

    def _copy(self, ticket: int) -> Path:
        return self._home / f"ticket-{ticket}"

    def begun(self, ticket: int) -> bool:
        """Whether the ticket has a copy of the code on this computer."""
        return (self._copy(ticket) / ".git").exists()  # the folder alone may outlast it

    def prepare(self, ticket: int) -> Path:
        """The ticket's copy of the code, created on first use and kept between attempts."""
        copy = self._copy(ticket)
        with self._alone:
            if not self.begun(ticket):
                self.bring()  # a ticket starts from what every computer has merged
                self._home.mkdir(parents=True, exist_ok=True)
                branch = f"ticket/{ticket}"
                self._must(self._project, "worktree", "add", "-q", "-B", branch, str(copy))
                self.checked(ticket)  # what is there already is not to be checked at its merge
        return copy

    def unlock(self, ticket: int) -> bool:
        """Remove the lock that a Git ended in the middle of its work left on the copy.
        Returns whether there was one."""
        copy = self._copy(ticket)
        lock = copy / self._must(copy, "rev-parse", "--git-path", "index.lock")
        held = lock.exists()
        lock.unlink(missing_ok=True)
        return held

    def text(self, ticket: int, name: str) -> str:
        """What a file of the ticket says: in its copy, or in the project once that is gone."""
        file = (self._copy(ticket) if self.begun(ticket) else self._project) / name
        return file.read_text() if file.is_file() else ""

    def save(self, ticket: int, message: str) -> bool:
        """Record what the agent left. Returns whether the ticket has any work to show."""
        copy = self._copy(ticket)
        self._must(copy, "add", "-A")
        self._git(copy, "commit", "-qm", message)  # also concludes an update left to resolve
        return self._must(self._project, "rev-list", "--count", f"HEAD..ticket/{ticket}") != "0"

    def save_unfinished(self, ticket: int, message: str, but: dict[str, str]) -> None:
        """Record what an agent that did not end its work left, as far as Git can take it, `but`
        for its changes to these files, put back. Not while an update has files left to resolve:
        whoever goes on would not be told of those without conflict markers."""
        copy = self._copy(ticket)
        if self._git(copy, "diff", "--name-only", "--diff-filter=U").stdout:
            return
        self._write(copy, but)
        self._git(copy, "add", "-A", "--ignore-errors")
        self._git(copy, "commit", "-qm", message)

    def base(self, ticket: int) -> str:
        """The commit the ticket's work started from; `git diff <base>` shows the work."""
        return self._must(self._project, "merge-base", "HEAD", f"ticket/{ticket}")

    def changed(self, ticket: int, left: bool = False) -> list[str]:
        """The files the ticket's saved work changed, whatever the project gained meanwhile.
        A file moved counts in both places. With `left`, only those that are still there."""
        names = "--name-only", "--no-renames", *(["--diff-filter=d"] if left else [])
        base = self.base(ticket)
        return self._must(self._copy(ticket), "diff", *names, base, "HEAD").splitlines()

    def _since(self, ticket: int) -> str:
        """What the work is told from: the project an update takes in, or where it began."""
        taking = self._git(self._copy(ticket), "rev-parse", "-q", "--verify", "MERGE_HEAD")
        return taking.stdout.strip() or self.base(ticket)

    def work(self, ticket: int) -> list[str]:
        """The files of the ticket's work that its copy holds now, saved or not."""
        copy = self._copy(ticket)
        old = self._must(copy, "diff", "--name-only", "--diff-filter=d", self._since(ticket))
        new = self._must(copy, "ls-files", "--others", "--exclude-standard")
        return sorted({*old.splitlines(), *new.splitlines()})

    @contextmanager
    def before(self, ticket: int) -> Iterator[Path]:
        """The project as the ticket's work found it, in a folder that is gone afterwards."""
        folder = tempfile.mkdtemp(dir=self._home)  # beside the copies, not in memory
        self._must(self._project, "worktree", "add", "-q", "--detach", folder, self._since(ticket))
        try:
            yield Path(folder)
        finally:
            self._must(self._project, "worktree", "remove", "--force", folder)

    def changed_since(
        self, *files: str, apart: str = "", within: Sequence[str] = (), seen: str = ""
    ) -> bool:
        """Whether the project changed, apart from what is under `apart` (the folder of
        `files` when not given), since the latest of `files` (patterns) was written and
        since the commit `seen`; true when there is neither. With `within`, only what is
        at those paths counts."""
        latest = "log", "-1", "--format=%H", "--", *(f":(glob){one}" for one in files)
        beside = f":(exclude){apart or files[0].rpartition('/')[0]}"
        where = *([f":(glob){path}" for path in within] or ["."]), beside
        return all(
            self._git(self._project, "diff", "--quiet", since, "HEAD", "--", *where).returncode
            for since in (self._must(self._project, *latest), seen)
            if since
        )

    def restore(self, ticket: int) -> None:
        """Throw away anything not saved, such as what a reviewer changed or left behind."""
        copy = self._copy(ticket)
        self._must(copy, "checkout", "-qf", f"ticket/{ticket}")  # wherever they left it
        self._must(copy, "clean", "-qfd")

    def keep_only(self, ticket: int, *kept: str) -> None:
        """Throw away everything not saved in the copy, except what is at these paths: the
        files written, changed or removed there stay so."""
        copy = self._copy(ticket)
        if self._git(copy, "rev-parse", "-q", "--verify", "MERGE_HEAD").returncode == 0:
            # An update left to resolve ends with what the agent made of these paths. Left
            # open, the reset below forgot it, and the same collision came back every time.
            for path in kept:
                self._git(copy, "add", "-A", "--", path)
            self._git(copy, "commit", "-q", "--no-edit")
        self._must(copy, "reset", "-q")
        for path in kept:
            self._git(copy, "add", "-A", "--", path)  # nothing there is no trouble
        self._must(copy, "checkout", "-q", "--", ".")
        self._must(copy, "clean", "-qfd")

    def supersede(self, ticket: int, pattern: str, by: str) -> None:
        """Remove from the ticket's work the files matching `pattern`, all but `by`."""
        earlier = f":(glob){pattern}", f":(exclude,glob){by}"
        self._must(self._copy(ticket), "rm", "-rqf", "--ignore-unmatch", "--", *earlier)
        self.save(ticket, f"Remove what {by} takes the place of")

    def forget(self, ticket: int, pattern: str) -> None:
        """Have the files matching `pattern` be in the copy as the ticket found them: those
        it wrote go, those it changed or removed come back."""
        copy, found = self._copy(ticket), self._since(ticket)
        self._git(copy, "add", "-A", "--", pattern)  # `rm` knows only the files that Git does
        self._must(copy, "rm", "-rqf", "--ignore-unmatch", "--", pattern)
        self._git(copy, "checkout", "-q", found, "--", pattern)  # none is no trouble
        self.save(ticket, "Remove behaviour tests nobody approved")

    def fingerprints(self, ticket: int, pattern: str) -> dict[str, str]:
        """The files this ticket wrote that match `pattern`, each with its content's identity."""
        copy = self._copy(ticket)
        names = self._must(copy, "diff", "--name-only", self.base(ticket), "HEAD", "--", pattern)
        return {
            name: self._content(copy, "HEAD", name)
            for name in names.splitlines()
            if (copy / name).exists()
        }

    def tampered(self, ticket: int, fingerprints: dict[str, str]) -> list[str]:
        """Which of those files no longer have the content they were recorded with."""
        copy = self._copy(ticket)
        return [
            name
            for name, content in fingerprints.items()
            if self._content(copy, "HEAD", name) != content
        ]

    def approved(
        self, ticket: int, fingerprints: dict[str, str]
    ) -> tuple[dict[str, str], list[str]]:
        """Those files with what the copy took in for them from the project, and which of them
        collide with it. Told from Git's history alone: what an agent did to them meanwhile
        does not count as approved."""
        copy, came, now, clashes = self._copy(ticket), self._since(ticket), dict(fingerprints), []
        own = self._must(copy, "rev-list", "HEAD", f"^{came}").split()
        for name, content in fingerprints.items():
            last = next((one for one in own if self._content(copy, one, name) == content), "")
            if not last:
                continue  # the copy was made anew without it
            said = "--write-tree", "--name-only", "--no-messages", last, came
            joined = self._git(copy, "merge-tree", *said)
            if joined.returncode > 1:  # 1 is that some file collides
                raise RuntimeError(f"git merge-tree failed: {joined.stderr.strip()}")
            tree, *collide = joined.stdout.splitlines()
            now[name] = self._content(copy, tree, name)
            clashes += [name] if name in collide else []
        return {name: content for name, content in now.items() if content}, clashes

    def _content(self, copy: Path, where: str, name: str) -> str:
        """The identity of what a file says in a commit or a tree, "" when it is not there."""
        return self._git(copy, "rev-parse", "-q", "--verify", f"{where}:{name}").stdout.strip()

    def _write(self, copy: Path, fingerprints: dict[str, str]) -> None:
        for name, content in fingerprints.items():
            entry = "--add", "--replace", "--cacheinfo", f"100644,{content},{name}"
            self._git(copy, "update-index", *entry)  # one it cannot is compared again next time
            self._git(copy, "checkout", "-qf", "--", name)

    def put_back(self, ticket: int, fingerprints: dict[str, str]) -> None:
        self._write(self._copy(ticket), fingerprints)
        self.save(ticket, "Put back approved behaviour tests")

    def update(self, ticket: int, over: bool = False) -> list[str]:
        """Bring into the copy what the project gained since, `over` what is not saved there.
        Returns the files left with conflict markers for the coder to resolve."""
        copy, project = self._copy(ticket), self._must(self._project, "rev-parse", "HEAD")
        if over:
            if not (self.begun(ticket) or self._must(self._project, "log", f"..ticket/{ticket}")):
                return []  # all of it is in the project, and its copy was being removed
            self._must(copy, "checkout", "-qf", f"ticket/{ticket}")
            self._git(copy, "clean", "-qfd")  # a dead mount there cannot go, nor is in the way
        taken = self._git(copy, "merge", "-q", "--ff", "--no-edit", project)
        clashes = self._must(copy, "diff", "--name-only", "--diff-filter=U").splitlines()
        left = over and taken.returncode and not clashes  # refused, or settled by Git itself
        if left and self._git(copy, "commit", "-q", "--no-edit").returncode:
            raise RuntimeError(f"git merge failed: {taken.stderr.strip()}")
        if not over:  # test-writers, who write no code, had files saved with the markers in them
            marked = self._must(copy, "diff", "--name-only", "-G^<<<<<<< ", self._since(ticket))
            clashes = sorted({*clashes, *marked.splitlines()})
        return clashes

    def checked(self, ticket: int) -> None:
        """Remember that what is saved needs no checks at the merge, whatever they said of it."""
        branch = f"refs/heads/ticket/{ticket}"  # wherever the checks left the copy
        self._must(self._copy(ticket), "update-ref", _CHECKED, branch)

    def unchecked(self, ticket: int) -> list[str]:
        """The files the copy took in from the project since it was made or last `checked`; all
        of it, `.`, when nothing says when that was, as in one that an older `dk` made."""
        name = Path((self._copy(ticket) / ".git").read_text().strip()).name  # Git's for the copy
        since = f"worktrees/{name}/{_CHECKED}"  # where Git works though the project was moved
        came = "diff", "--name-only", "--no-renames", f"{since}...{self.base(ticket)}"
        found = self._git(self._project, *came)
        return ["."] if found.returncode else found.stdout.splitlines()

    def unsaved(self) -> list[str]:
        """The project's files that Git does not hold as they are now; copies lack them."""
        changed = self._must(self._project, "status", "--porcelain").splitlines()
        return [line[2:].strip() for line in changed]

    def discard(self, ticket: int) -> None:
        """Throw away the ticket's copy and everything in it, if it has one. Its folders are
        made writable first: a test of the product left one that was not, Git gave up halfway,
        and the merged ticket never ended."""
        copy = self._copy(ticket)
        if copy.exists():
            for folder, inside, _ in copy.walk():  # a link to a folder is not among `inside`
                for name in inside:
                    (folder / name).chmod(0o700)
            self._must(self._project, "worktree", "remove", "--force", str(copy))
            self._must(self._project, "branch", "-qD", f"ticket/{ticket}")

    def merge(self, ticket: int, title: str) -> str | None:
        """Bring the ticket into the project. Returns None, or why it could not be done."""
        message = f"Merge ticket #{ticket}: {title}"
        with self._alone:
            done = self._git(self._project, "merge", "--no-ff", "-qm", message, f"ticket/{ticket}")
            if done.returncode != 0:
                self._git(self._project, "merge", "--abort")
                return f"the merge could not be done:\n{(done.stderr or done.stdout).strip()}"
            if not self._shared:
                return None
            sent = self._git(self._project, "push", "-q", self._remote(), "HEAD")
            if sent.returncode == 0:
                return None
            # Taken back: kept, the project had gone apart from a remote that another
            # computer sent to meanwhile, and could not be brought from it again.
            self._must(self._project, "reset", "-q", "--keep", "HEAD^")
            return f"the merge could not be sent to the remote:\n{sent.stderr.strip()}"

    def send(self, ticket: int) -> bool:
        """Send the ticket's branch to the remote. Returns whether it had anything new."""
        branch, remote = f"ticket/{ticket}", self._remote()
        there = self._must(self._project, "ls-remote", remote, f"refs/heads/{branch}")
        if there.split()[:1] == [self._must(self._project, "rev-parse", branch)]:
            return False
        self._must(self._project, "push", "-q", remote, branch)
        return True

    def withdraw(self, ticket: int) -> None:
        """Take the ticket's branch from the remote, where its pull request left it."""
        self._git(self._project, "push", "-q", self._remote(), "--delete", f"ticket/{ticket}")

    def trunk(self) -> str:
        """The branch finished work joins: the one the project is on."""
        return self._must(self._project, "branch", "--show-current")

    def _remote(self) -> str:
        """The remote the project travels through: `origin`, or the only one it has."""
        known = self._must(self._project, "remote").split()
        if not known:
            raise RuntimeError(
                "a project kept by a server needs a Git remote, for its code to reach the "
                "other computers: `git remote add origin ADDRESS`"
            )
        return "origin" if "origin" in known else known[0]

    def bring(self) -> None:
        """Bring what other computers sent to the remote, when the project only has to move
        forward to have it. RuntimeError when there is no remote or the two went apart.
        Nothing to do for a project worked from this computer alone."""
        if not self._shared:
            return
        with self._alone:
            remote, branch = self._remote(), self.trunk()
            there = self._git(self._project, "ls-remote", "--exit-code", remote, branch)
            if there.returncode == 2:
                return  # nothing was sent there yet
            # Not as the user's own Git is set to pull: set to rebase, it brought nothing into
            # a folder with a change not committed.
            forward = "pull", "-q", "--no-rebase", "--ff-only", remote, branch
            came = self._git(self._project, *forward)
            if came.returncode != 0:
                raise RuntimeError(
                    f"what is at the remote {remote} could not be brought: bring it yourself "
                    f"(`git pull`) and start again\n{came.stderr.strip()}"
                )
