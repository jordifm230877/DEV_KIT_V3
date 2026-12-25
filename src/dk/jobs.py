"""The jobs agents are given on a ticket: what each is told, and what its answer means.

It asks the agent, saves or throws away what it left in the ticket's copy, and says how the
step ended. It never decides where the ticket goes next.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, replace
from pathlib import Path

from dk import agents, audits, behaviour, briefs, checks, documents, lessons, shown, spent, triage
from dk.config import PRINCIPAL as PRINCIPAL
from dk.config import Agent, Config
from dk.learning import Learning
from dk.process import DONE, PROCESS, Failed, Lost, Outcome, Passed, Position, Skipped, Stopped, of
from dk.tickets import Asking, Ticket, Tickets
from dk.workspace import Workspace

FORUM = "team_forum"  # where the Principal's look at stopped tickets is shown
_SENT_BACK = "rejected the work: "  # how a ticket's history says its work was sent back


def _unclear(agent: Agent, reply: agents.Reply) -> Lost:
    if reply.late:
        limit = "the limit for one job (`minutes` of the agent or `agent_minutes` in devkit.toml)"
        return Lost(f"{agent.name} was {reply.text}, {limit}; what it had done is kept")
    last = f"; it last said: {reply.text}" if reply.text else ""
    return Lost(f"{agent.name} ended without a clear answer{last}")


def label(agent: Agent) -> str:
    return FORUM if agent.role == PRINCIPAL else agent.name


@dataclass
class Jobs:
    config: Config
    tickets: Tickets
    workspace: Workspace
    logs: Path
    stop: threading.Event
    command: str = "dk"  # how an agent reaches this program, to propose a ticket

    def log(self, agent: Agent) -> Path:
        """The file that fills with what the agent is doing."""
        return self.logs / f"{label(agent)}.log"

    def ask(
        self, agent: Agent, writes: bool, brief: str, ticket: Ticket, session: str = ""
    ) -> agents.Reply:
        argv = agent.command or agents.command(
            agent.program, agent.model, writes, self.config.web, session, agent.reasoning
        )
        copy = self.workspace.prepare(ticket.id)
        self.tickets.assign(ticket.id, agent.name)
        self.tickets.record(ticket.id, f"{agent.name} started")
        count, show = spent.counter(agent.program), shown.reader(agent.program)
        used, said, began = [(0, 0)], [""], time.monotonic()
        reply = agents.Reply("unclear")

        def plain(line: str) -> str:
            if (now := count(line)) != used[-1]:  # the board shows it as it grows
                used.append(now)
                self.tickets.spend(ticket.id, now)
            said.append(show(line))
            return said[-1]

        try:
            reply = agents.ask(
                *(argv, brief, copy, self.log(agent)),
                (agent.minutes or self.config.agent_minutes) * 60,
                title=f"#{ticket.id} {ticket.title} ({ticket.step})",
                plain=plain,
                stop=self.stop,
                name=agent.name,
            )
            return reply
        finally:
            if self.workspace.unlock(ticket.id):  # Pi ends outright the Git it started
                self.tickets.record(ticket.id, f"removed the Git lock {agent.name} left")
            if any(used[-1]):
                self.tickets.record(ticket.id, f"{agent.name} used {spent.said(used[-1])}")
            facts = (time.monotonic() - began, reply.kind, reply.text, used[-1], "".join(said))
            self.tickets.did(ticket, agent.name, *facts)
            self.tickets.assign(ticket.id, "")

    def _resumed(
        self, agent: Agent, writes: bool, brief: str, ticket: Ticket, note: str = ""
    ) -> agents.Reply:
        """Ask the agent; if a job was left on this ticket to ask something and the agent's
        program can pick it up, it goes on from there with what was added to the ticket."""
        left = ticket.asking if ticket.asking and ticket.asking.program == agent.program else None
        if left and not agent.command:
            brief = briefs.answered(ticket.spec[left.known :], note)
        reply = self.ask(agent, writes, brief, ticket, left.session if left else "")
        asked = reply.session if reply.kind in ("blocked", "question") else ""
        still = self.tickets.get(ticket.id).step == ticket.step  # not sent back meanwhile
        now = Asking(agent.program, asked, len(ticket.spec)) if asked and still else None
        self.tickets.leave(ticket.id, now)
        return reply

    def _fresh(self, ticket: Ticket, note: str) -> str:
        """Bring into the copy what the project gained since it was made. Returns the note
        for whoever works next, with the files to resolve if the two collide."""
        self.workspace.prepare(ticket.id)
        clashes = self.workspace.update(ticket.id)
        return f"{note}\n{briefs.clash(clashes)}".strip() if clashes else note

    def _work(
        self, agent: Agent, brief: str, ticket: Ticket, only: tuple[str, ...] = (), note: str = ""
    ) -> Outcome | None:
        """Have the agent do work; with `only`, nothing but what is at those paths is left
        of it. Returns why the work is not done, or None when the agent says that it is."""
        reply = self._resumed(agent, True, brief, ticket, note)
        if only:
            self.workspace.keep_only(ticket.id, *only)
        if reply.kind == "done":
            if reply.text:  # for the user and the Principal; no reviewer is shown it
                self.tickets.record(ticket.id, f"{agent.name} noted: {reply.text}")
            return None
        # Not saved, it went with whatever the Principal left as it looked at the stop.
        half = f"Ticket #{ticket.id}: {ticket.title} (half done)"
        approved = ticket.protected if agent.role == "coder" else {}
        self.workspace.save_unfinished(ticket.id, half, approved)
        if reply.kind in ("blocked", "question"):
            return Stopped(f"{reply.kind}: {reply.text}")
        return _unclear(agent, reply)

    def _saved(self, ticket: Ticket) -> bool:
        """Record what an agent left. Returns whether the ticket has any work to show."""
        return self.workspace.save(ticket.id, f"Ticket #{ticket.id}: {ticket.title}")

    def _produce(
        self, agent: Agent, brief: str, ticket: Ticket, only: str = "", note: str = ""
    ) -> Outcome:
        """Have the agent do work that must leave something; with `only`, that one file."""
        trouble = self._work(agent, brief, ticket, (only,) if only else (), note)
        if trouble:
            return trouble
        # What an earlier job left half done may be the report of another day.
        if self._saved(ticket) and (self.workspace.prepare(ticket.id) / only).exists():
            return Passed()
        missing = f"wrote no report at {only}" if only else "changed nothing"
        return Failed(f"{agent.name} said it was done but {missing}")

    def document(self, agent: Agent, ticket: Ticket, position: Position) -> Outcome:
        """Have the documentation brought up to date; of what the documenter leaves, only
        its two folders and two files are kept. Finding nothing to change is a job done."""
        about = briefs.about(ticket.id, ticket.title, ticket.spec, position.note) + briefs.LONG
        brief = documents.brief(about, briefs.ALWAYS, self.command, self._known())
        trouble = self._work(agent, brief, ticket, documents.FOLDERS + documents.ALSO)
        if not trouble and not self._saved(ticket):
            seen = self.workspace.base(ticket.id)  # the night shift asks again only past it
            self.tickets.record(ticket.id, f"{agent.name} {documents.UP_TO_DATE} at {seen}")
        return trouble or Passed()

    def correct(self, agent: Agent, ticket: Ticket, position: Position) -> Outcome:
        """Have what the documenter wrote gone over, if it wrote anything."""
        written = self.workspace.changed(ticket.id, left=True)
        files = [file for file in written if file.startswith(documents.FOLDERS)]
        if not files:
            return Skipped()
        base = self.workspace.base(ticket.id)
        brief = documents.correcting(files, base, briefs.ALWAYS)
        trouble = self._work(agent, brief, ticket, documents.FOLDERS)
        if not trouble:
            self._saved(ticket)
        return trouble or Passed()

    learning = property(lambda self: Learning(self.tickets, self.workspace, self.config.lessons))

    def weigh(self, agent: Agent, ticket: Ticket, position: Position) -> Outcome:
        """Have the lessons old enough weighed; those found not to help are added to the ticket."""
        about = briefs.about(ticket.id, ticket.title, ticket.spec)
        brief = lessons.weigh(about, self.command, briefs.ALWAYS)
        found = self._judge(agent, brief, ticket, lessons.WEIGHED)
        if isinstance(found, Failed):
            self.tickets.amend(ticket.id, found.reason)
        return Passed() if isinstance(found, Failed) else found

    def learn(self, agent: Agent, ticket: Ticket, position: Position) -> Outcome:
        """Have the lessons of a closed epic drawn, from those kept; of what the auditor
        leaves, only their file is kept. Finding none is a job done."""
        if lessons.idle(ticket.spec):
            return Skipped()
        self.learning.begin(ticket)
        about = briefs.about(ticket.id, ticket.title, ticket.spec, position.note)
        brief = lessons.brief(about, self.command, briefs.ALWAYS)
        trouble = self._work(agent, brief, ticket, (lessons.FILE,))
        added, gone = self.learning.drawn(ticket)
        if trouble or (long := lessons.wrong(added)):
            return trouble or Failed(long)
        if not added and not gone:
            self.tickets.record(ticket.id, f"{agent.name} found no lesson to keep")
        return Passed()

    def confirm(self, agent: Agent, ticket: Ticket, position: Position) -> Outcome:
        """Have the lessons checked against what happened, if any were written."""
        added, gone = self.learning.drawn(ticket)
        if not added and not gone:
            return Skipped()
        about = briefs.about(ticket.id, ticket.title, ticket.spec)
        brief = lessons.check(about, added, gone, self.command, briefs.ALWAYS)
        return self._judge(agent, brief, ticket, "lessons")

    def _known(self) -> list[str]:
        """The titles of the tickets asked for or turned down, not to be proposed again."""
        return [
            other.title
            for other in self.tickets.all()
            if other.step != DONE and of(other.step) is PROCESS
        ]

    def audit(self, agent: Agent, ticket: Ticket, position: Position) -> Outcome:
        """Have the project looked over; of what the auditor leaves, only its report is kept."""
        where = audits.report(ticket.title)
        about = briefs.about(ticket.id, ticket.title, ticket.spec, position.note) + briefs.LONG
        job = about, where, self.config.audit_tools, self.command, self._known(), briefs.ALWAYS
        timed = checks.times(self.tickets.said(checks.TOOK))
        brief = audits.brief(*job, timed, self.logs)
        outcome = self._produce(agent, brief, ticket, where)
        if isinstance(outcome, Passed):  # the earlier reports are in Git for who wants them
            earlier = audits.report(ticket.title, audits.EVERY_DAY)
            self.workspace.supersede(ticket.id, earlier, where)
        return outcome

    def triage(self, agent: Agent, ticket: Ticket, position: Position) -> Outcome:
        """Have a report from outside read: the agent proposes, and nothing it leaves is kept."""
        about = briefs.about(ticket.id, ticket.title, ticket.spec, position.note) + briefs.LONG
        ordinary = [one for one in self.tickets.all() if of(one.step) is PROCESS]
        brief = triage.brief(about, ticket.spec, ordinary, self.command, briefs.ALWAYS)
        trouble = self._work(agent, brief, ticket)
        self.workspace.discard(ticket.id)
        return trouble or Passed()

    def specify(self, agent: Agent, ticket: Ticket, position: Position) -> Outcome:
        if ticket.protected:  # sent back, maybe with changes of the user's own
            behaviour.take_in(self.tickets, self.workspace, ticket.id)
            ticket = self.tickets.get(ticket.id)
        note = self._fresh(ticket, position.note)
        about = (ticket.id, ticket.title, ticket.spec, note, sorted(ticket.protected))
        brief = briefs.tester(*about, self.learning.given(ticket, agent.role))
        trouble = self._work(agent, brief, ticket, note=note)
        if trouble:
            return trouble
        self._saved(ticket)
        if not behaviour.keep(self.tickets, self.workspace, ticket.id):
            # nothing a user would see: the ticket goes on as one that takes none
            self.tickets.untested(ticket.id)
            self.tickets.record(ticket.id, f"no behaviour tests: {agent.name} found none to write")
        return Passed()

    def code(self, agent: Agent, ticket: Ticket, position: Position) -> Outcome:
        note = self._fresh(ticket, position.note)
        tests, clashes = self.workspace.approved(ticket.id, ticket.protected)
        if clashes:  # joined by a coder, nobody would have approved them
            return Stopped(briefs.tests_clash(ticket.id, clashes))
        ticket = replace(ticket, protected=tests)
        brief = briefs.coder(
            *(ticket.id, ticket.title, ticket.spec, note, sorted(tests)),
            *(self.config.quality_rules, self.command, self.learning.given(ticket, agent.role)),
            self._documented(documents.CODED),
        )
        outcome = self._produce(agent, brief, ticket, note=note)
        changed = self.workspace.tampered(ticket.id, tests)
        if isinstance(outcome, Passed) and changed:
            self.workspace.put_back(ticket.id, tests)
            return Failed(briefs.tampering(changed))
        return outcome

    def vet(self, agent: Agent, ticket: Ticket, position: Position) -> Outcome:
        """Have the behaviour tests looked over before the user is asked to approve them."""
        if not ticket.protected:
            return Skipped()
        tests = sorted(ticket.protected)
        brief = briefs.vetting(ticket.id, ticket.title, ticket.spec, tests)
        return self._judge(agent, brief, ticket, "behaviour tests")

    def review(self, agent: Agent, ticket: Ticket, position: Position) -> Outcome:
        base = self.workspace.base(ticket.id)
        brief = briefs.reviewer(
            *(ticket.id, ticket.title, ticket.spec, base),
            *(bool(ticket.protected), self.config.quality_rules),
            self._documented(documents.KEPT),
            self._asked(ticket),
        )
        return self._judge(agent, brief, ticket, "work")

    def _asked(self, ticket: Ticket) -> str:
        """What the last review of this ticket's work asked for, if one sent it back."""
        said = [line.partition(_SENT_BACK)[2] for line in self.tickets.history(ticket.id)]
        return next(filter(None, reversed(said)), "")

    def _documented(self, told: str) -> str:
        """What an agent is told of the folders a documenter keeps, where there is one."""
        return told if self.config.with_role("documenter") else ""

    def _judge(self, agent: Agent, brief: str, ticket: Ticket, what: str) -> Outcome:
        reply = self._resumed(agent, False, brief, ticket)
        self.workspace.restore(ticket.id)
        if reply.kind in ("blocked", "question"):
            return Stopped(f"{reply.kind}: {reply.text}")
        if reply.kind == "rejected":
            return Failed(f"{agent.name} rejected the {what}: {reply.text}")
        if reply.kind != "approved":
            return _unclear(agent, reply)
        return Passed()
