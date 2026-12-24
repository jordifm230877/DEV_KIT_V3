"""The lessons a project keeps with its ticket list: which a ticket is given, what an auditor
makes of them in its copy, and what the user does from the page.

A composer: it reads and writes the ticket list and the copy of a ticket that draws lessons.
"""

from __future__ import annotations

from dataclasses import dataclass

from dk import central, choosing, lessons, process
from dk.tickets import Ticket, Tickets
from dk.workspace import Workspace


def _kept(tickets: Tickets) -> list[str]:
    return [lesson for lesson, _, _ in tickets.lessons()]


def _worded(old: str, whose: str, text: str, prevents: str) -> str:
    """The line of a lesson as the user words it, with the tickets the `old` one came from."""
    if whose not in lessons.WHOSE:
        raise LookupError("say whose the lesson is: the tester, the coder or both")
    _, was, _, came = lessons.parts(old)
    if text != was and text[-1:].isalnum():
        text += "."  # what it prevents may follow it on the line
    line = lessons.written(whose, text, prevents, came)
    if long := lessons.too_long(line):
        raise LookupError(long)
    return line


def write(tickets: Tickets, old: str, whose: str, text: str, prevents: str) -> None:
    """The user writes a lesson; given an `old` one, in its place and with its tickets. A
    line that changes is a new lesson: what the old one was given with no longer counts."""
    kept, line = _kept(tickets), _worded(old, whose, text, prevents)
    if old and old not in kept:
        raise LookupError("that lesson is no longer kept")
    if line in kept and line != old:
        raise LookupError("the project already keeps that lesson")
    tickets.learn(line)  # first: cut off here, both are kept
    if old and line != old:
        tickets.unlearn(old)
    print("lesson kept")


def forget(tickets: Tickets, lesson: str) -> None:
    """The user takes a lesson out."""
    if lesson not in _kept(tickets):
        raise LookupError("that lesson is no longer kept")
    tickets.unlearn(lesson)
    print("lesson taken out")


def merged(tickets: Tickets) -> list[tuple[int, int]]:
    """The finished tickets of epics, each with where the project's history was when it
    ended, in that order."""
    reached = tickets.reached()
    ended = sorted(
        (reached.get(one.id, 0), one.id)
        for one in tickets.all()
        if one.epic and one.step == process.DONE
    )
    return [(number, at) for at, number in ended]


@dataclass(frozen=True)
class Learning:
    tickets: Tickets
    workspace: Workspace
    model: tuple[str, str] = ("", "")  # the one that chooses lessons, where it answers

    def given(self, ticket: Ticket, role: str) -> str:
        """What the project's earlier work taught those of a role, for this ticket."""
        mine = [lesson for lesson in _kept(self.tickets) if lessons.of(role, [lesson])]
        worded = lessons.of(role, mine)
        asked = f"{ticket.title}\n{ticket.spec}"
        key = central.key(self.model[1])
        chosen = choosing.nearest(asked, worded, lessons.MOST, self.model, key)
        for lesson in chosen:  # a lesson is weighed on the tickets that were given it
            self.tickets.give(ticket.id, mine[worded.index(lesson)])
        return lessons.told(chosen)

    def _written(self, ticket: Ticket) -> bool:
        """Whether an auditor has left anything in the ticket's copy."""
        return self.workspace.begun(ticket.id) and self.workspace.save(ticket.id, ticket.title)

    def begin(self, ticket: Ticket) -> None:
        """Put the lessons kept where the ticket's auditor finds them, and remember which
        they were: the user may change them meanwhile. At a later attempt the file is left
        as the auditor wrote it."""
        if not self._written(ticket):
            kept, file = _kept(self.tickets), self.workspace.prepare(ticket.id) / lessons.FILE
            file.parent.mkdir(exist_ok=True)
            file.write_text("".join(f"{lesson}\n" for lesson in kept))
            for lesson in ["", *kept]:  # "" says that it was handed them, also when there is none
                self.tickets.give(ticket.id, lesson)

    def drawn(self, ticket: Ticket) -> tuple[list[str], list[str]]:
        """The lessons the ticket's auditor adds to those kept, and those it takes out.
        Neither, where no auditor wrote: a file the project still has is not theirs."""
        if not self._written(ticket):
            return [], []
        kept = _kept(self.tickets)
        handed = [lesson for number, lesson in self.tickets.given() if number == ticket.id]
        # None: an older dk began the ticket, and remembered nothing
        added, gone = lessons.changed(self.workspace.text(ticket.id, lessons.FILE), handed or kept)
        return added, [lesson for lesson in gone if lesson in kept]

    def keep(self, ticket: Ticket) -> None:
        """Keep what the ticket's auditor drew, and no longer what it took out, nor a
        lesson that few tickets were given."""
        added, gone = self.drawn(ticket)
        for lesson in gone:
            self.tickets.unlearn(lesson)
        for lesson in added:
            self.tickets.learn(lesson)
        if added or gone:
            self.tickets.record(ticket.id, f"kept {len(added)} lessons, took out {len(gone)}")
        for lesson in gone:  # nothing else remembers one that is taken out
            self.tickets.record(ticket.id, f"took out: {lesson}")
        kept = [(lesson, since) for lesson, since, _ in self.tickets.lessons()]
        given = set(self.tickets.given())
        for lesson, told, since in lessons.seldom(kept, merged(self.tickets), given):
            self.tickets.unlearn(lesson)
            note = f"took out, given to {told} of the {since} tickets finished since: {lesson}"
            self.tickets.record(ticket.id, note)
