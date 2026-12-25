"""The steps the program carries out itself, with no agent: the checks of a ticket, the
whole test suite when an epic is closed, and the merge.

A composer: it runs the project's checks in the ticket's copy and writes the ticket list.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass
from functools import partial
from pathlib import Path

from dk import briefs, checks, config, epics, pulls, quality
from dk.config import Config, ConfigError
from dk.learning import Learning
from dk.process import PROCESS, PULL, Failed, Outcome, Passed, Stopped, Waiting, start
from dk.tickets import Ticket, Tickets
from dk.workspace import Workspace

_LOOK = 30  # seconds between two looks at a pull request that waits
MERGED = "merged"  # how the history of a ticket says that its work joined the project


@dataclass(frozen=True)
class Unaided:
    config: Config
    tickets: Tickets
    workspace: Workspace
    stop: threading.Event
    closed: Callable[[str], object]  # told the epic whose suite passed
    merging: threading.Lock  # merges happen one at a time

    def check(self, ticket: Ticket, logs: Path) -> Outcome:
        """Check the work as its own settings say: they join the project with it. Checked
        by the settings read when the work started, a real ticket that said which component
        its behaviour test belonged to had that test sent to every component."""
        mine = sorted(self.tickets.get(ticket.id).protected)
        try:
            settings = config.load(self.workspace.prepare(ticket.id))
        except ConfigError as error:
            return Failed(f"the settings in this work cannot be read: {error}")
        changed = self.workspace.changed(ticket.id)
        own = sorted(set(changed) & set(settings.files))
        if own:  # said, as work may also loosen what checks it
            self.tickets.record(ticket.id, f"settings: this work changes {', '.join(own)}")
        every, said = checks.chosen(
            settings.checks, settings.behaviour, settings.owns, changed, mine
        )
        if said:
            self.tickets.record(ticket.id, said)
        failure = (settings.quality_rules and self._looked(ticket)) or self._checked(
            ticket, every, logs
        )
        if self.stop.is_set():
            return Waiting("cut short")  # its result is not judged
        self.workspace.checked(ticket.id)
        return Failed(failure) if failure else Passed()

    def suite(self, ticket: Ticket, logs: Path) -> Outcome:
        """Run the whole test suite on the project as it is now, and as its own settings say;
        the epic closes if it passes, and what fails becomes a ticket of the epic that this run
        then waits for.

        The copy of a run that failed is kept until the next one, for whoever fixes it: a
        real suite named only a log in its copy, which had been thrown away."""
        self.workspace.discard(ticket.id)
        failure = None
        try:
            settings = config.load(self.workspace.prepare(ticket.id))
            if not settings.suite:
                return Stopped(
                    "the settings the project has in Git say no [checks.epic]: commit it"
                )
            failure = self._checked(ticket, settings.suite, logs)
        except ConfigError as error:
            return Stopped(f"the settings the project has in Git cannot be read: {error}")
        finally:
            if not failure:
                self.workspace.discard(ticket.id)
        if self.stop.is_set() or self._elsewhere(ticket):
            return Waiting("cut short or given up")  # its result is not judged
        if not failure:
            return self._closed(ticket)
        spec = briefs.suite_failed(ticket.epic, failure, logs, self.workspace.prepare(ticket.id))
        first = start(PROCESS).step
        fix = self.tickets.add(
            "Make the whole test suite pass", spec, first, ticket.epic, [], False
        )
        self.tickets.record(fix, "no behaviour tests: written by the program for a failing suite")
        self.tickets.follow(ticket.id, fix)
        return Waiting(f"the whole test suite failed: #{fix} written")

    def _closed(self, ticket: Ticket) -> Outcome:
        """Close the epic whose whole suite passed; not over a ticket that came into it
        meanwhile, which would be left where nobody looks."""
        for one in epics.unfinished(self.tickets, ticket.epic):
            if one != ticket.id:
                self.tickets.follow(ticket.id, one)
                return Waiting(f"#{one} came into {ticket.epic} meanwhile")
        self.closed(ticket.epic)
        return Passed()

    def _looked(self, ticket: Ticket) -> str:
        """Have `crapper` and `dryer` look at the work, where they are installed, before
        any check: a verifier found what they find only after every check had run, and a
        coder's own run of them had left files out. Returns what must change, or ""."""
        copy, before = self.workspace.prepare(ticket.id), partial(self.workspace.before, ticket.id)
        files, seconds = self.workspace.work(ticket.id), self.config.check_minutes * 60
        found = quality.look(copy, files, before, seconds, self.stop)
        if found.said:
            self.tickets.record(ticket.id, found.said)
        return "\n".join(found.wrong)

    def _checked(self, ticket: Ticket, every: dict[str, tuple[str, ...]], logs: Path) -> str | None:
        """Run these checks in the ticket's copy. Returns None, or what failed."""
        copy = self.workspace.prepare(ticket.id)
        seconds = self.config.check_minutes * 60

        def starting(name: str) -> None:  # the board shows it as it shows a working agent
            self.tickets.assign(ticket.id, f"check {name}")

        times: dict[str, float] = {}
        try:
            return checks.run(every, copy, logs, seconds, self.stop, starting, times.__setitem__)
        finally:
            self.tickets.assign(ticket.id, "")
            if times:  # a real suite took over an hour and nothing said which check it was
                self.tickets.record(ticket.id, checks.took(times))

    def merge(self, ticket: Ticket, logs: Path) -> Outcome:
        """Bring in what was merged meanwhile, check the two together, then merge; one
        ticket at a time."""
        with self.merging:
            return self._held(ticket) or self._merged(ticket, logs)

    def _elsewhere(self, ticket: Ticket) -> Outcome | None:
        """Whether the user moved the ticket while its step waited its turn or went on: they
        gave it up, or sent its behaviour tests back. Its work then joins nothing."""
        still = self.tickets.get(ticket.id).step == ticket.step
        return None if still else Waiting("moved by the user meanwhile")

    def _held(self, ticket: Ticket) -> Outcome | None:
        """Whether the user moved the ticket or paused it by the time its work would begin to
        join the project. Once it has begun, a pause does not cut it short."""
        paused = self.tickets.get(ticket.id).stopped
        return self._elsewhere(ticket) or (Waiting("") if paused else None)

    def _merged(self, ticket: Ticket, logs: Path) -> Outcome:
        if self.config.merge != config.PULL:
            stale = self._fresh(ticket, logs)
            return stale or self._joined(ticket, self.workspace.merge(ticket.id, ticket.title))
        try:
            return self._pulled(ticket, logs)
        except RuntimeError as error:  # GitHub or the remote would not have it
            return Stopped(str(error))

    def _fresh(self, ticket: Ticket, logs: Path) -> Outcome | None:
        """Have the ticket's copy gain what the main branch has, and check the two together.
        Returns None, or why the work cannot join the project: also when the user moved the
        ticket by the time they ended, as such checks take minutes."""
        try:
            self.workspace.bring()
            clashes = self.workspace.update(ticket.id, over=True)
        except (OSError, RuntimeError) as error:
            return Stopped(str(error))
        if clashes:
            return Failed(briefs.clash(clashes))
        together = self.check(ticket, logs / "together") if self._due(ticket) else Passed()
        return self._elsewhere(ticket) or (None if isinstance(together, Passed) else together)

    def _due(self, ticket: Ticket) -> bool:
        """Whether the ticket's copy took in something its work is still to be checked with."""
        copied = self.workspace.begun(ticket.id)
        return copied and checks.concern(self.workspace.unchecked(ticket.id))

    def _joined(self, ticket: Ticket, trouble: str | None) -> Outcome:
        if trouble:
            return Stopped(trouble)
        left = ""
        try:
            self.workspace.discard(ticket.id)
        except (OSError, RuntimeError) as error:
            # A test left in the copy a mount whose program had ended: the ticket, merged,
            # stayed at its merge and the work stopped. The work is in; the copy can wait.
            left = f"; its copy could not be removed: {error}"
        self.tickets.record(ticket.id, f"{MERGED}{left}")  # the page counts merges by day
        return Passed()

    def _pulled(self, ticket: Ticket, logs: Path) -> Outcome:
        """Take the ticket's pull request one move further: open it, wait for GitHub's
        checks, merge it."""
        where, branch = self.workspace.project, f"ticket/{ticket.id}"
        found = pulls.look(where, branch)
        if found and found.state == "MERGED":
            return self._landed(ticket)
        if found and found.state != "OPEN":
            return Stopped(f"its pull request was closed without being merged: {found.url}")
        stale = self._fresh(ticket, logs) if self._gains(ticket, found) else None
        if stale:
            return stale
        sent = self.workspace.send(ticket.id)
        if not found:
            title = f"#{ticket.id} {ticket.title}"
            url = pulls.open(where, branch, self.workspace.trunk(), title, ticket.spec)
            return Waiting(f"{PULL} {url}", _LOOK)
        return self._waited(ticket, found, sent)

    def _gains(self, ticket: Ticket, found: pulls.Pull | None) -> bool:
        """Whether the ticket's branch gains the main branch now: only before its pull request
        is opened, when GitHub finds it behind and while what it took in is still to be checked.
        At every look, its checks there would never end."""
        return not found or found.behind or self._due(ticket)

    def _waited(self, ticket: Ticket, found: pulls.Pull, sent: bool) -> Outcome:
        """Where an open pull request that has the ticket's work leaves it: `sent` says
        whether work went to it just now."""
        if sent:  # merged at once, GitHub had not begun to check what was just sent
            return Waiting(f"{PULL} {found.url}", _LOOK)
        if found.failed:
            failed = ", ".join(found.failed)
            return Failed(
                f"these checks of its pull request failed on GitHub: {failed}\n{found.url}"
            )
        if found.pending:
            return Waiting("", _LOOK)
        if held := self._held(ticket):
            return held
        pulls.merge(self.workspace.project, f"ticket/{ticket.id}")
        return self._landed(ticket)

    def keep(self, ticket: Ticket, logs: Path) -> Outcome:
        """Keep with the ticket list the lessons an auditor drew; its copy goes."""
        Learning(self.tickets, self.workspace).keep(ticket)
        self.workspace.discard(ticket.id)
        return Passed()

    def _landed(self, ticket: Ticket) -> Outcome:
        """The pull request is merged: this computer brings it, and the branch goes."""
        self.workspace.bring()
        self.workspace.withdraw(ticket.id)
        return self._joined(ticket, None)
