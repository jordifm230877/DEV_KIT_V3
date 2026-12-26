"""What the user, or the Principal for them, asks about an epic: say what it is for, name it,
close it, open it again, trust it.

A composer: it reads the process and writes the ticket list. It starts nothing.
"""

from __future__ import annotations

import os

from dk import agents, forms, process
from dk.tickets import Ticket, Tickets

SUITE = "Run the project's whole test suite;"  # how the ticket that closes an epic begins


def whole_suite(epic: str) -> str:
    """What the ticket that closes an epic asks for."""
    return f"{SUITE} {epic} closes when it passes."


def unfinished(tickets: Tickets, epic: str) -> list[int]:
    """The tickets of an epic that are neither merged nor given up, by number."""
    over = (process.DONE, process.CANCELLED)
    return [one.id for one in tickets.all() if one.epic == epic and one.step not in over]


def close(tickets: Tickets, epic: str, suite: bool) -> None:
    """Mark an epic as complete; only one whose tickets are all merged or given up. Where
    the project has a whole test suite (`suite`), write its run instead, which closes it."""
    if not any(epic and ticket.epic == epic for ticket in tickets.all()):
        raise LookupError(f"there is no epic '{epic}'")
    if left := unfinished(tickets, epic):
        raise LookupError(f"#{left[0]} is not finished")
    if suite:
        first = process.CLOSING[0].name
        number = tickets.add(f"Close {epic}", whole_suite(epic), first, epic, [])
        print(f"#{number} written; {epic} closes when the whole test suite passes")
        return
    tickets.close(epic)
    print(f"{epic} closed")


def reopen(tickets: Tickets, epic: str) -> None:
    if epic not in tickets.closed():
        raise LookupError(f"epic '{epic}' is not closed")
    tickets.reopen(epic)
    print(f"{epic} open again")


def _inside(tickets: Tickets, epic: str) -> list[Ticket]:
    """The tickets of an epic. LookupError when there is no such epic."""
    inside = [ticket for ticket in tickets.all() if ticket.epic == epic]
    if not epic or not inside and epic not in tickets.described():
        raise LookupError(f"there is no epic '{epic}'")
    return inside


def trust(tickets: Tickets, epic: str, given: bool) -> None:
    """The user trusts an epic, or no longer does; with no epic, say which are trusted.
    Tickets of it that wait for approval are taken up again, to go on as the rest will."""
    if not epic:
        return print(*sorted(tickets.trusted()) or ["no epic is trusted"], sep="\n")
    if os.environ.get(agents.WHO):
        raise LookupError("only the user can trust an epic; ask them to run this themselves")
    inside = _inside(tickets, epic)
    tickets.trust(epic, given)
    if not given:
        return print(f"behaviour tests of {epic} wait for your approval again")
    _taken_up(tickets, inside)
    print(f"behaviour tests of {epic} that a verifier approves go on without your approval")


def _taken_up(tickets: Tickets, inside: list[Ticket]) -> None:
    """Those of these tickets that wait for the user's approval no longer wait."""
    for ticket in inside:
        position = process.Position(ticket.step, ticket.attempts, ticket.note, ticket.stopped)
        if process.waiting(process.PROCESS, position):
            tickets.move(ticket.id, ticket.step, ticket.attempts, ticket.note, False)


def _unused(tickets: Tickets, name: str) -> None:
    """Refuse a name that an epic has, also a closed one."""
    named = tickets.described().keys() | tickets.closed() | tickets.trusted()
    if name in named | {ticket.epic for ticket in tickets.all()}:
        raise LookupError(f"there is already an epic '{name}'")


def _rename(tickets: Tickets, epic: str, name: str, inside: list[Ticket]) -> None:
    """Give an epic and all that is `inside` it a name that no epic has."""
    _unused(tickets, name)
    if any(ticket.step == process.CLOSING[0].name for ticket in inside):
        raise LookupError(f"wait: the whole test suite that closes '{epic}' knows it by its name")
    tickets.rename(epic, name)


def begin(tickets: Tickets, name: str, spec: str) -> None:
    """The user begins an epic, under a name that none has, by saying what it is for."""
    _unused(tickets, name)
    tickets.describe(name, spec)
    print(f"{name} described")


def forget(tickets: Tickets, epic: str) -> None:
    """The user deletes an epic that has no ticket: one that has is given up by its tickets,
    whose history stays."""
    if _inside(tickets, epic):
        raise LookupError(f"epic '{epic}' has tickets: only one with none is deleted")
    if epic in tickets.closed():
        raise LookupError(f"epic '{epic}' is closed: nothing in it changes")
    tickets.undescribe(epic)
    tickets.trust(epic, False)  # another so named is not the one trusted
    print(f"{epic} deleted")


def reword(tickets: Tickets, epic: str, name: str, spec: str) -> None:
    """The user gives an epic that is open another name, or says anew what it is for."""
    inside, said = _inside(tickets, epic), tickets.described().get(epic, "")
    if epic in tickets.closed():
        raise LookupError(f"epic '{epic}' is closed: nothing in it changes")
    if name != epic:
        _rename(tickets, epic, name, inside)
    if spec:
        tickets.describe(name, spec)
    elif said:
        tickets.undescribe(name)
        if not inside:  # nothing is left of it: another so named is not the one trusted
            tickets.trust(name, False)
    print(f"{name} saved")


def describe(tickets: Tickets, name: str, spec: str) -> None:
    """Say what an epic is for, or show what was said."""
    if spec:
        tickets.describe(name, forms.formed(spec, forms.EPIC, os.environ.get(agents.WHO, "")))
        print(f"{name} described")
    elif name in tickets.described():
        print(tickets.described()[name])
    else:
        raise LookupError(f"epic '{name}' has no description")
