"""What the user or an agent asks to have written in the ticket list: a ticket, a proposal,
a ticket rewritten, a proposal moved to an epic.

A composer: it reads the process and the forms and writes the ticket list. It starts nothing.
"""

from __future__ import annotations

import argparse
import os
import re
from collections.abc import Callable

from dk import agents, forms, process, triage
from dk.tickets import Ticket, Tickets

Write = Callable[[str, str], tuple[str, str]]  # the user's editor: a title and a text, changed
# How a ticket's text begins each thing added to it later, by who said it.
ADDED = {"the user": "The user added later: ", "the Principal": "The Principal answered: "}
_LATER = re.compile(rf"\n\n(?=(?:{'|'.join(ADDED.values())}))")


def parted(spec: str) -> tuple[str, list[tuple[str, str]]]:
    """What a ticket asks for, and what was added to it later: who said each thing, and it."""
    asked, *later = _LATER.split(spec)
    return asked, [
        (who, one.removeprefix(begins))
        for one in later
        for who, begins in ADDED.items()
        if one.startswith(begins)
    ]


def agent() -> str:
    """The agent that asks, or "" for the user."""
    return os.environ.get(agents.WHO, "")


def _open(tickets: Tickets, epic: str) -> None:
    """Refuse an epic that takes no ticket: a closed one, or one an agent has not described."""
    if epic in tickets.closed():
        raise LookupError(f"epic '{epic}' is closed; put the ticket in another epic")
    if os.environ.get(agents.WHO) and epic and epic not in tickets.described():
        raise LookupError(
            f'say first what the epic is for: epic "{epic}" --spec "{forms.form(forms.EPIC)}"'
        )


def add(args: argparse.Namespace, tickets: Tickets) -> None:
    """Write a ticket. One an agent writes waits as a proposal does, for the user to read
    and accept it: written in a conversation, tickets were taken up before the user saw them."""
    who = agent()
    spec = forms.formed(args.spec, forms.TICKET, who)
    if who and not (args.behaviour_tests or args.no_behaviour_tests):
        raise LookupError(
            "say whether a user of the product sees the change: "
            "--behaviour-tests or --no-behaviour-tests"
        )
    if not args.epic:
        raise LookupError(
            'say which epic the ticket belongs to: --epic "NAME"; '
            "`dk propose` writes one that waits for you outside every epic"
        )
    _open(tickets, args.epic)
    tests, first = not args.no_behaviour_tests, process.PROCESS[0].name
    step = process.PROPOSED if who else first
    number = tickets.add(args.title, spec, step, args.epic, args.after, tests)
    if args.no_behaviour_tests:
        tickets.record(number, "no behaviour tests: decided when the ticket was written")
    if who:
        tickets.record(number, f"written by {who}")
    print(f"#{number} written" + ("; it waits for the user to accept it" if who else ""))


def propose(args: argparse.Namespace, tickets: Tickets) -> None:
    """Suggest a ticket; whoever does is named, with the ticket they were on when they did,
    whose epic it joins unless another is given."""
    if args.epic in tickets.closed():
        raise LookupError(f"epic '{args.epic}' is closed; put the ticket in another epic")
    on, spec = _on(tickets), forms.formed(args.spec, forms.TICKET, agent())
    epic = args.epic or "".join(ticket.epic for ticket in on)
    spec += "".join(triage.found(job.id, job.spec) for job in on if triage.on(job.spec))
    _proposed(tickets, tickets.add(args.title, spec, process.PROPOSED, epic, []), on)


def suggest(tickets: Tickets, title: str, spec: str, epic: str, follows: list[int]) -> None:
    """The user writes a ticket on the page, in an epic there is. It waits as a proposal, so
    that they read it again, and change it, before anybody works on it."""
    if epic not in tickets.described() and all(one.epic != epic for one in tickets.all()):
        raise LookupError(f"there is no epic '{epic}'")
    _open(tickets, epic)
    _proposed(tickets, tickets.add(title, spec, process.PROPOSED, epic, follows), [])


def _proposed(tickets: Tickets, number: int, on: list[Ticket]) -> None:
    tickets.record(number, f"proposed {_by(on)}")
    print(f"#{number} proposed; it waits for the user to accept it or turn it down")


def seen(tickets: Tickets, number: int, note: str) -> None:
    """Note on a ticket that the fault it is about was seen again. Whoever says so is named,
    with the ticket they were on: for a report, the job that names its commit."""
    tickets.get(number)
    tickets.record(number, f"seen again {_by(_on(tickets))}" + (f": {note}" if note else ""))
    print(f"#{number} noted")


def _on(tickets: Tickets) -> list[Ticket]:
    """The ticket whoever asks is on: none for the user, or for an agent on no job."""
    who = agent()
    return [ticket for ticket in tickets.all() if who and ticket.worker == who][:1]


def _by(on: list[Ticket]) -> str:
    """Who asks, with the ticket they were on when they did."""
    during = "".join(f" while on #{ticket.id} {ticket.title}" for ticket in on)
    return f"by {agent() or 'the user'}{during}"


def move(tickets: Tickets, number: int, epic: str, allowed: bool) -> None:
    """Put a proposal in an epic, or with "" in none. `allowed` says whether whoever asks
    is the user or the Principal."""
    if not allowed:
        raise LookupError("only the user or the Principal can move a proposal")
    ticket = tickets.get(number)
    if ticket.step != process.PROPOSED:
        raise LookupError(f"#{number} is not a proposal; only a proposal is moved")
    _open(tickets, epic)
    tickets.file(number, epic)
    where = f"to {epic}" if epic else f"out of {ticket.epic or 'no epic'}"
    tickets.record(number, f"moved {where} by {os.environ.get(agents.WHO) or 'the user'}")
    print(f"#{number} moved {where}")


def edit(tickets: Tickets, number: int, title: str, spec: str, write: Write | None) -> None:
    """Rewrite a ticket nobody has worked on; with no new words, in the user's editor (`write`)."""
    old = tickets.get(number)
    position = process.Position(old.step, old.attempts, old.note, old.stopped)
    if not process.untouched(position, old.worker):
        raise LookupError(f"#{number} has been worked on; to add to it: dk retry {number} --note")
    title, spec = _words(old, title, spec, write)
    spec = forms.formed(spec, forms.TICKET, agent()) if spec else old.spec
    _rewritten(tickets, old, title or old.title, spec)


def _behind(tickets: list[Ticket], first: int) -> set[int]:
    """The tickets that one waits for, also through others."""
    ahead = {one.id: one.follows for one in tickets}
    behind, new = set[int](), {first}
    while new:
        new = {number for one in new for number in ahead.get(one, [])} - behind
        behind |= new
    return behind


def _wait(tickets: Tickets, ticket: Ticket, follows: list[int]) -> None:
    """Have a proposal wait for these tickets alone. Two that waited for each other, also
    through others, would never start."""
    number, every = ticket.id, tickets.all()
    if ticket.step != process.PROPOSED:
        raise LookupError(f"#{number} was accepted: what it waits for no longer changes")
    if number in follows:
        raise LookupError(f"#{number} cannot wait for itself")
    for first in follows:
        tickets.get(first)
        if number in _behind(every, first):
            raise LookupError(f"#{first} waits for #{number} already: neither would ever start")
    tickets.wait(number, follows)
    these = ", ".join(f"#{one}" for one in follows) or "nothing"
    tickets.record(number, f"the user has it wait for {these}")


def delete(tickets: Tickets, number: int) -> None:
    """The user deletes a proposal, with its history. One they turn down is kept instead."""
    if tickets.get(number).step != process.PROPOSED:
        raise LookupError(f"#{number} was accepted: give it up instead")
    over = (process.DONE, process.CANCELLED)
    for one in tickets.all():
        if number in one.follows and one.step not in over:
            raise LookupError(
                f"#{one.id} waits for #{number}: change that first, or turn this down"
            )
    if not tickets.delete(number):
        raise LookupError(f"#{number} was accepted, or another ticket waits for it, just now")
    print(f"#{number} deleted")


def reword(
    tickets: Tickets, number: int, title: str, spec: str, follows: list[int] | None = None
) -> None:
    """The user has a ticket whose text still waits for their word say something else, from
    the page, or a proposal wait for other tickets (`follows`). What was added to it since it
    was written stays."""
    old = tickets.get(number)
    if not process.undecided(process.Position(old.step, old.attempts, old.note, old.stopped)):
        raise LookupError(f"#{number} was accepted: its text no longer changes; add a note to it")
    asked, _ = parted(old.spec)
    if follows is not None and follows != sorted(old.follows):
        _wait(tickets, old, follows)
    if (title, spec) == (old.title, asked):
        return print(f"#{number} edited")
    _rewritten(tickets, old, title, spec + old.spec[len(asked) :])


def _rewritten(tickets: Tickets, old: Ticket, title: str, spec: str) -> None:
    """Put a title and a text in place of a ticket's; its history keeps what it said."""
    tickets.rewrite(old.id, title, spec)
    was = f"edited by {agent() or 'the user'}; it said: {old.title}: {old.spec}"
    tickets.record(old.id, " ".join(was.split()))
    print(f"#{old.id} edited")


def _words(old: Ticket, title: str, spec: str, write: Write | None) -> tuple[str, str]:
    """The new title and text: those given, or what the user writes in their editor."""
    if title or spec:
        return title, spec
    if agent() or not write:
        raise LookupError("say the new text with --spec, the new title with --title")
    return write(old.title, old.spec)
