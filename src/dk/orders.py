"""What the user, or the Principal for them, asks of a ticket with a command or from the
page: send it on, give it up, pause it, add to it, decide on what waits.

A composer: it reads the process and writes the ticket list, and takes out of a ticket's
copy the behaviour tests it is to go on without. It starts nothing.
"""

from __future__ import annotations

import os
from dataclasses import replace

from dk import agents, behaviour, process, writing
from dk.tickets import Ticket, Tickets
from dk.workspace import Workspace

_GIVEN_UP = "cancelled; its unmerged work is thrown away on the next run"


def _stopped(tickets: Tickets, number: int) -> tuple[Ticket, process.Position]:
    ticket = tickets.get(number)
    if not ticket.stopped:
        raise LookupError(f"#{number} is not stopped")
    return ticket, process.Position(ticket.step, ticket.attempts, ticket.note, ticket.stopped)


def _said(tickets: Tickets, number: int, what: str, words: str) -> None:
    """What the user says about a ticket becomes part of it, for every agent after."""
    if words:
        tickets.amend(number, writing.ADDED["the user"] + words)
    tickets.record(number, f"{what} by the user{': ' + words if words else ''}")


def note(tickets: Tickets, number: int, words: str) -> None:
    """Add to what a ticket says, wherever it is, while somebody is to work on it."""
    if tickets.get(number).step in (process.DONE, process.CANCELLED):
        raise LookupError(f"#{number} is over: nobody would read it")
    _said(tickets, number, "noted", words)
    print(f"#{number} noted; whoever works on it next reads it")


def retry(tickets: Tickets, number: int, answer: str, drafts: Workspace | None = None) -> None:
    """Send a stopped ticket on; given the copies as `drafts`, as one that takes no
    behaviour tests."""
    ticket, position = _stopped(tickets, number)
    if drafts:
        _untested(tickets, ticket, drafts)
    _said(tickets, number, "sent on", answer)  # before it is let go: work going on takes it up
    tickets.move(number, *vars(process.retry(position)).values())
    where = process.due(ticket.step, ticket.behaviour)
    how = "without behaviour tests" if drafts else f"at {where}"
    print(f"#{number} will continue {how} on the next run")


def _untested(tickets: Tickets, ticket: Ticket, drafts: Workspace) -> None:
    """Have the ticket go on to the coder with no behaviour tests, and none kept read-only:
    what its test-writer wrote before was never approved, and leaves the ticket's copy."""
    if not process.unapproved(ticket.step):
        raise LookupError(
            f"#{ticket.id} is past its behaviour tests; "
            f'approved ones change only with: dk reject {ticket.id} --note "..."'
        )
    if ticket.worker and ticket.note.startswith(process.PAUSED):
        # what they still write would be kept read-only, approved by nobody
        raise LookupError(
            f"#{ticket.id}: {ticket.worker} is at work on its behaviour tests; ask again after that"
        )
    if ticket.elsewhere:  # what was written is in the copy there, and would go on with it
        raise LookupError(f"#{ticket.id} is on {ticket.elsewhere}; ask for this there")
    if drafts.begun(ticket.id):
        drafts.forget(ticket.id, behaviour.TESTS)
    tickets.untested(ticket.id)
    tickets.protect(ticket.id, {}, {})
    tickets.record(ticket.id, "no behaviour tests: decided when the ticket was sent on")


def leave(tickets: Tickets, number: int, pause: bool = False) -> None:
    """Give the ticket up; or `pause` it, left with its work until it is sent on."""
    ticket, change = tickets.get(number), process.pause if pause else process.cancel
    try:
        left = change(process.Position(ticket.step, ticket.attempts, ticket.note, ticket.stopped))
    except LookupError as error:
        raise LookupError(f"#{number} {error}") from None
    tickets.move(number, *vars(left).values())
    tickets.record(number, process.PAUSED if pause else "cancelled")
    print(f"#{number} " + (f"paused; `dk retry {number}` sends it on" if pause else _GIVEN_UP))


def _answer(tickets: Tickets, number: int, accepted: bool, reason: str, tests: bool) -> None:
    """The user's word on a proposed ticket: it becomes a ticket like any other, or is given up.
    That it takes no behaviour tests is written before it becomes one: a run that is going
    takes the ticket up at once, as it then is."""
    first = process.start(process.PROCESS) if accepted else process.Position(process.CANCELLED)
    ticket = tickets.get(number)
    if accepted and not ticket.epic:
        raise LookupError(
            f'#{number} is in no epic; put it in one first: dk move {number} --epic "NAME"'
        )
    if accepted and not tests:
        tickets.untested(number)
    tickets.move(number, *vars(first).values())
    if not accepted:
        tickets.record(number, f"turned down by the user: {reason}")
        print(f"#{number} turned down")
        return
    tickets.record(number, "accepted by the user")
    if not tests:
        tickets.record(number, "no behaviour tests: decided when the ticket was accepted")
    where = process.due(first.step, tests and ticket.behaviour)
    print(f"#{number} accepted; it will start at {where} on the next run")


def approve(tickets: Tickets, number: int | None, epic: str, tests: bool, told: bool) -> None:
    """The user's yes to one ticket, or with none named to every ticket of an epic that
    waits to be accepted."""
    waiting = [t.id for t in tickets.all() if t.epic == epic and t.step == process.PROPOSED]
    if number is None and not waiting:
        raise LookupError(f"no ticket of epic '{epic}' waits to be accepted")
    for one in waiting if number is None else [number]:
        decide(tickets, one, True, "", tests, told)


def decide(
    tickets: Tickets,
    number: int,
    approved: bool,
    reason: str,
    tests: bool = True,
    told: bool = False,
) -> None:
    """The user's word on what waits for them. In the conversation the Principal may pass
    it on (`told`), since the user is there; an agent on a job decides nothing."""
    who = os.environ.get(agents.WHO)
    if who and not told:
        raise LookupError("only the user can approve or reject; ask them to run this themselves")
    if tickets.get(number).step == process.PROPOSED:
        _answer(tickets, number, approved, reason, tests)
    elif not tests:
        raise LookupError(f"#{number} is not a proposal; --no-behaviour-tests is for accepting one")
    else:
        _behaviour_tests(tickets, number, approved, reason)
    if who:
        tickets.record(number, f"passed on by {who} in the conversation, on the user's word")


def _judged(
    tickets: Tickets, number: int, approved: bool
) -> tuple[process.Position, process.Position]:
    """Where a ticket is whose behaviour tests the user judges, and where that puts it."""
    ticket, position = _stopped(tickets, number)
    if approved and not process.waiting(process.PROCESS, position):
        raise LookupError(
            f"#{number} is not waiting for your approval; "
            f'answer what stopped it with: dk retry {number} --note "..."'
        )
    if not approved and not ticket.protected:
        raise LookupError(f"#{number} has no behaviour tests to send back")
    decide = process.approve if approved else process.send_back
    return position, decide(process.PROCESS, position)


def _behaviour_tests(tickets: Tickets, number: int, approved: bool, reason: str) -> None:
    """The user's word on behaviour tests: they are approved, or go back to their writer.
    Those the user changed from the page are first written in the ticket's copy, by the
    computer that has it: approved, the ticket waits there for that."""
    position, decided = _judged(tickets, number, approved)
    changes = behaviour.told(tickets, number)
    words = "\n".join(filter(None, [reason, *changes]))
    _said(tickets, number, "approved" if approved else "rejected", words)
    print(f"#{number} will continue at {decided.step} on the next run")
    if approved and changes:
        decided = replace(position, note=process.CHANGED, stopped=False)
    tickets.move(number, *vars(decided).values())
