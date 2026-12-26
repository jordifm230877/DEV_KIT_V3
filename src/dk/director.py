"""The director: the only piece that decides what happens next to a ticket.

It reads the ticket list, carries out the step each ticket is waiting for, and moves the
ticket according to the process. It never talks to a model or touches Git itself.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable, Collection
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, field, replace
from pathlib import Path
from queue import Empty, Queue

from dk import behaviour, briefs, principal, writing
from dk.config import Agent, Config, ConfigError
from dk.jobs import PRINCIPAL, Jobs, label
from dk.process import (
    CANCELLED,
    CHANGED,
    PROCESS,
    Outcome,
    Passed,
    Position,
    Skipped,
    Step,
    Stopped,
    Waiting,
    advance,
    building,
    held_by,
    of,
    pause,
    retry,
    whole,
)
from dk.tickets import Ticket, Tickets
from dk.unaided import Unaided
from dk.workspace import Workspace

_LOOK_EVERY = 0.05


def _position(ticket: Ticket) -> Position:
    return Position(ticket.step, ticket.attempts, ticket.note, ticket.stopped)


def _at(name: str) -> Step:
    return next(step for step in of(name) if step.name == name)


@dataclass(frozen=True)
class Director:
    config: Config
    tickets: Tickets
    workspace: Workspace
    logs: Path
    say: Callable[[str], None]

    notify: Callable[[str, str], object] = lambda title, body: None
    stop: threading.Event = field(default_factory=threading.Event)
    command: str = "dk"  # how an agent reaches this program
    closed: Callable[[str], object] = lambda epic: None  # told the epic whose suite passed
    only: Callable[[Ticket], bool] = lambda ticket: True  # the tickets it carries out

    _free: dict[str, Queue[Agent]] = field(default_factory=dict)
    _merging: threading.Lock = field(default_factory=threading.Lock)
    _later: dict[int, float] = field(default_factory=dict)  # when a waiting ticket is looked at

    @property
    def jobs(self) -> Jobs:
        return Jobs(self.config, self.tickets, self.workspace, self.logs, self.stop, self.command)

    def run(self, keep_going: bool = False, to_the_merge: bool = False) -> None:
        """Take every unfinished ticket as far as it can go: as many are built at once as
        there are coders, and behaviour tests are prepared meanwhile. Each agent does one job
        at a time; merges happen one at a time.

        With `keep_going`, wait for tickets to be written or sent on, until `stop` is set.
        With `to_the_merge`, wait while a ticket of this run is to be looked at again."""
        for agent in self.config.agents:
            self._free.setdefault(agent.role, Queue()).put(agent)
        with ThreadPoolExecutor(len(self.config.agents) + 1) as together:
            try:
                self._keep_on(together, keep_going, to_the_merge)
            except KeyboardInterrupt:
                self.stop.set()  # or a job that waits for the server would never let go
                raise
        for ticket in self.tickets.all():
            if ticket.step == CANCELLED:
                self.workspace.discard(ticket.id)

    def _keep_on(self, together: ThreadPoolExecutor, keep_going: bool, to_the_merge: bool) -> None:
        active: dict[int, Future[None]] = {}
        while not self.stop.is_set():
            self._take_up(together, active)
            if not active and not keep_going and not (to_the_merge and self._awaited()):
                break
            time.sleep(_LOOK_EVERY)

    def _awaited(self) -> bool:
        """Whether a ticket this run left waiting, as for its pull request, still waits."""
        return any(
            ticket.id in self._later and not ticket.stopped and not _position(ticket).final
            for ticket in self.tickets.all()
        )

    def _take_up(self, together: ThreadPoolExecutor, active: dict[int, Future[None]]) -> None:
        """Start on tickets that can advance and are not being worked on; let go of those
        that have gone as far as they can."""
        for number in [number for number, job in active.items() if job.done()]:
            active.pop(number).result()
        tickets = self.tickets.all()
        for ticket in filter(self.only, tickets):
            if self._may_start(ticket, tickets, active):
                ready, agent = self._reserve(ticket)
                if ready and self.tickets.claim(ticket.id):
                    active[ticket.id] = together.submit(self._drive, ticket, agent)
                elif agent:  # another computer took the ticket first
                    self._free[agent.role].put(agent)

    def _may_start(self, ticket: Ticket, tickets: list[Ticket], active: Collection[int]) -> bool:
        """As many tickets are built at once as there are coders, so that with one coder
        each is built on the one before it; preparing behaviour tests and audits do not count."""
        if self._waits(ticket, tickets, active) or len(active) > len(self.config.agents):
            return False
        if _at(ticket.step).kind == "merge":
            return True  # no coder's work: a pull request waited while the one coder built
        known = {other.id: other for other in tickets}
        roles = self._free.keys()
        built = sum(building(known[n].step, roles, known[n].behaviour) for n in active)
        coders = max(len(self.config.with_role("coder")), 1)
        return not building(ticket.step, roles, ticket.behaviour) or built < coders

    def _waits(self, ticket: Ticket, tickets: list[Ticket], active: Collection[int]) -> bool:
        """Whether the ticket cannot go on now, whoever is free to work on it."""
        steps = {other.id: other.step for other in tickets}
        waiting = _position(ticket).final or held_by(ticket.follows, steps)
        if ticket.id in active or waiting or ticket.elsewhere:
            return True
        if time.monotonic() < self._later.get(ticket.id, 0):
            return True
        # work on the whole project is done by one computer at a time
        return whole(ticket.step) and any(
            other.elsewhere and whole(other.step) and not other.stopped for other in tickets
        )

    def _reserve(self, ticket: Ticket) -> tuple[bool, Agent | None]:
        """Whether the ticket's step can start now, and the agent taken for it if it needs
        one. Taken here, in the order of the tickets, so that the earliest ticket goes first."""
        step = _at(ticket.step)
        skipped = step.behaviour and not ticket.behaviour  # no agent is taken for it
        if step.kind not in ("work", "review") or step.role not in self._free or skipped:
            return True, None
        try:
            return True, self._free[step.role].get_nowait()
        except Empty:
            return False, None

    def _drive(self, ticket: Ticket, agent: Agent | None) -> None:
        position = _position(ticket)
        helped = False  # the Principal answers a stop once; after that it is the user's
        while not position.final and not self.stop.is_set():
            step = _at(position.step)
            outcome, agent = self._perform(step, ticket, position, agent), None
            now = self.tickets.get(ticket.id)
            if now.step != step.name or (self.stop.is_set() and not isinstance(outcome, Passed)):
                return  # not judged: given up, sent back or cut short meanwhile
            position = advance(of(step.name), position, outcome, self.config.max_attempts)
            position = self._settle(step, ticket.id, position, outcome, now.stopped)
            if isinstance(outcome, Waiting) or now.stopped:
                return
            if position.stopped:
                position, helped = self._halt(step, ticket, position, helped), True

    def _settle(
        self, step: Step, number: int, position: Position, outcome: Outcome, paused: bool
    ) -> Position:
        """Write down where a step left the ticket, and when one that waits is looked at
        again. Paused meanwhile, the job's result is kept."""
        if paused and not position.final:
            position = pause(position)
        self.tickets.move(number, *vars(position).values())
        if isinstance(outcome, Waiting) and outcome.after:
            self._later[number] = time.monotonic() + outcome.after
        if isinstance(outcome, Waiting) and not outcome.reason:
            return position  # it waits as it did: said once, not at every look
        if not isinstance(outcome, Passed):
            self.tickets.record(number, f"{step.name}: {outcome.reason}")
        self.say(f"#{number} {step.name} {type(outcome).__name__.lower()}")
        return position

    def _halt(self, step: Step, ticket: Ticket, position: Position, helped: bool) -> Position:
        """Where a ticket that stopped is left: sent on by the Principal, or with the user."""
        # A copy made for the Principal to look at would begin the ticket's branch anew.
        gone = step.kind == "merge" and not self.workspace.begun(ticket.id)
        if step.kind != "user" and not helped and not gone:
            position = self._consult(ticket.id, position)
        if position.stopped:
            self.notify(f"#{ticket.id} {ticket.title} needs you", position.note)
        return position

    def _consult(self, number: int, position: Position) -> Position:
        """A ticket that stops goes to the Principal first. It sends the ticket on with an
        answer the project already holds, or explains the stop to the user."""
        able = [agent for agent in self.config.with_role(PRINCIPAL) if agent.program]
        if not able:
            return position
        ticket = self.tickets.get(number)
        brief = principal.stopped(
            number, ticket.title, ticket.spec, self.tickets.history(number)[-12:], position.note
        )
        agent = self._free[PRINCIPAL].get()
        try:
            reply = self.jobs.ask(agent, False, brief, ticket)
        finally:
            self._free[PRINCIPAL].put(agent)
        self.workspace.restore(number)
        now = _position(self.tickets.get(number))
        if now != position:  # the user decided meanwhile, and that stands
            return now
        if reply.kind == "done" and reply.text:
            self.tickets.amend(number, writing.ADDED["the Principal"] + reply.text)
            self.tickets.record(number, f"sent on by {agent.name}: {reply.text}")
            position = retry(position)
        elif reply.kind != "unclear":
            self.tickets.record(number, f"{agent.name}: {reply.text}")
            position = replace(position, note=f"{position.note}\n{agent.name}: {reply.text}")
        self.tickets.move(number, *vars(position).values())
        return position

    def _perform(
        self, step: Step, ticket: Ticket, position: Position, agent: Agent | None
    ) -> Outcome:
        logs = self.logs / f"ticket-{ticket.id}" / f"attempt-{position.attempts + 1}"
        work = Unaided(
            self.config, self.tickets, self.workspace, self.stop, self.closed, self._merging
        )
        own = {"checks": work.check, "suite": work.suite, "merge": work.merge, "store": work.keep}
        ticket = replace(self.tickets.get(ticket.id), step=step.name)
        if step.kind in own:  # the program's own work, for which no agent is taken
            return own[step.kind](ticket, logs)
        return self._assign(step, ticket, position, agent)

    def _assign(
        self, step: Step, ticket: Ticket, position: Position, agent: Agent | None
    ) -> Outcome:
        """Have the step done by an agent of its role, or by the user."""
        if step.behaviour and not ticket.behaviour:
            return Skipped()
        if position.note == CHANGED:
            return self._approved(ticket)
        if step.role not in self._free:
            if step.required:
                raise ConfigError(f"no agent has the role '{step.role}'")
            self.tickets.record(ticket.id, f"{step.name} skipped: no {step.role}")
            return Skipped()
        if step.kind == "user":
            return self._approval(ticket)
        work = self.jobs
        jobs = {"specify": work.specify, "vet": work.vet, "code": work.code, "audit": work.audit}
        jobs |= {
            "document": work.document,
            "correct": work.correct,
            "weigh": work.weigh,
            "learn": work.learn,
            "confirm": work.confirm,
            "triage": work.triage,
        }
        job = jobs.get(step.name, work.review)
        agent = agent or self._free[step.role].get()
        try:
            return job(agent, self.tickets.get(ticket.id), position)  # it may have waited for one
        finally:
            self._free[step.role].put(agent)

    def _approval(self, ticket: Ticket) -> Outcome:
        """Behaviour tests wait for the user, unless the user trusts the ticket's epic and a
        verifier has read them."""
        if ticket.epic not in self.tickets.trusted():
            return Stopped(briefs.approval(ticket.id))
        if not any(one.role in self._free for one in PROCESS if one.kind == "review"):
            self.tickets.record(ticket.id, f"{ticket.epic} is trusted, but there is no verifier")
            return Stopped(briefs.approval(ticket.id))
        if changes := behaviour.told(self.tickets, ticket.id):
            self.tickets.amend(ticket.id, writing.ADDED["the user"] + "\n".join(changes))
        said = f"behaviour tests approved by a verifier alone: the user trusts {ticket.epic}"
        self.tickets.record(ticket.id, said)
        return self._approved(ticket)

    def _approved(self, ticket: Ticket) -> Outcome:
        """The ticket goes on to the coder with its behaviour tests as the user left them."""
        if not behaviour.take_in(self.tickets, self.workspace, ticket.id):
            self.tickets.untested(ticket.id)
            self.tickets.record(ticket.id, "no behaviour tests: the user left none")
        return Passed()

    def shown(self) -> dict[str, Path]:
        """For each agent that is given jobs and has a tab, the file that fills with what it
        is doing."""
        return {
            label(agent): self.jobs.log(agent)
            for agent in self.config.agents
            if agent.tab and (agent.role != PRINCIPAL or agent.program)
        }
