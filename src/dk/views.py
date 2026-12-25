"""What the user is shown: the ticket list, the board that redraws itself, one ticket.

A composer: it reads the ticket list, the configuration, the process and a ticket's copy.
"""

from __future__ import annotations

import sys
import time
from collections.abc import Collection, Iterator, Sequence
from functools import partial
from pathlib import Path

from dk import behaviour, config, paint, process, quality, spent
from dk.jobs import PRINCIPAL
from dk.tickets import Ticket, Tickets
from dk.workspace import Workspace

_LOOK_EVERY = 0.1
Row = tuple[str, str]  # what kind of line it is, and its words


def _marks(ticket: Ticket) -> str:
    """What a ticket's line says in brackets: that it takes no behaviour tests, and the
    attempts that failed."""
    marks = "" if ticket.behaviour else "  [no behaviour tests]"
    if ticket.attempts:
        marks += f"  [{ticket.attempts} attempt{'s' if ticket.attempts > 1 else ''}]"
    return marks


def line(ticket: Ticket, steps: dict[int, str]) -> str:
    step = process.due(ticket.step, ticket.behaviour)
    where = f"stopped at {step}" if ticket.stopped else step
    line = f"#{ticket.id} {where}  {ticket.title}{_marks(ticket)}"
    if ticket.stopped or ticket.note.startswith(process.PULL):
        line += f"  {ticket.note.splitlines()[0]}"
    if ticket.elsewhere and ticket.step not in (process.DONE, process.CANCELLED):
        line += f"  on {ticket.elsewhere}"
    held = process.held_by(ticket.follows, steps)
    if held and ticket.step != process.CANCELLED:
        line += "  waits for " + ", ".join(f"#{number}" for number in held)
    return line


def _counted(tickets: list[Ticket]) -> str:
    steps = [ticket.step for ticket in tickets]
    return f"{steps.count(process.DONE)} done, {steps.count(process.CANCELLED)} cancelled"


def kind(ticket: Ticket, steps: dict[int, str]) -> str:
    """What a ticket not yet over is to the user: `stopped`, `proposed`, `held` or `ticket`."""
    if ticket.stopped or ticket.step == process.PROPOSED:
        return "stopped" if ticket.stopped else "proposed"
    return "held" if process.held_by(ticket.follows, steps) else "ticket"


def _rows(
    tickets: list[Ticket], hidden: Sequence[str], closed: Collection[str], trusted: Collection[str]
) -> Iterator[Row]:
    steps = {ticket.id: ticket.step for ticket in tickets}
    listed = [ticket for ticket in tickets if ticket.step not in hidden]
    for epic in sorted({ticket.epic for ticket in listed}):
        inside = [ticket for ticket in listed if ticket.epic == epic]
        if epic in closed:
            yield "closed", f"{epic}  closed: {_counted(inside)}"
            continue
        if epic:
            yield "epic", epic + ("  [T]" if epic in trusted else "")
        for ticket in inside:
            yield kind(ticket, steps), ("  " if epic else "") + line(ticket, steps)


def status(tickets: list[Ticket], closed: Collection[str], trusted: Collection[str]) -> None:
    """Tickets without an epic first, then each epic with its tickets. A closed epic takes
    one line; one the user trusts is marked [T]."""
    for _, text in _rows(tickets, (), closed, trusted):
        print(text)


def _working(team: Sequence[config.Agent], tickets: list[Ticket]) -> Iterator[Row]:
    """A line for each agent, and one for each check the program itself is running."""
    names = {agent.name for agent in team}  # a check runs on several tickets at once
    busy = {
        (ticket.worker, ticket.elsewhere, ticket.worker not in names and ticket.id): ticket
        for ticket in tickets
        if ticket.worker
    }
    local = {
        (agent.name, "", False): None
        for agent in team
        if agent.role != PRINCIPAL or (agent.name, "", False) in busy
    }
    for (name, computer, _), on in (local | busy).items():
        if not on:
            yield "free", f"  {name:<12} free"
            continue
        if computer:
            name = f"{name} on {computer}"
        doing = f"#{on.id} {on.title} ({on.step})  since {on.since}"
        used = spent.said(on.spent)
        yield "busy", f"  {name:<12} {doing}{used and '  ' + used}"


def board(
    team: Sequence[config.Agent], tickets: list[Ticket], trusted: Collection[str] = ()
) -> None:
    """What each agent is doing, the tickets not yet finished, and a count of the rest; in
    colour, so that what needs the user stands out. The Principal is listed only while it
    has a job: otherwise it is in the conversation."""
    rows: list[Row] = [("heading", "Agents"), *_working(team, tickets)]
    rows += [
        ("heading", "Tickets"),
        *_rows(tickets, (process.DONE, process.CANCELLED), (), trusted),
    ]
    steps = [ticket.step for ticket in tickets]
    done, cancelled = steps.count(process.DONE), steps.count(process.CANCELLED)
    rows.append(("count", f"{done} finished, {cancelled} cancelled"))
    for kind, text in rows:
        print(paint.part(kind, text))


def watch(project: Path, tickets: Tickets) -> None:
    """Show the board again every two seconds, until interrupted."""
    try:
        while True:
            print("\033[2J\033[H", end="")
            board(config.load(project).agents, tickets.all(), tickets.trusted())
            sys.stdout.flush()
            time.sleep(2)
    except KeyboardInterrupt:
        return


def follow(log: Path) -> None:
    """Show a file of an agent's work in colour, and what is added to it, until interrupted."""
    try:
        while not log.exists():
            time.sleep(_LOOK_EVERY)
        painted = paint.work()
        with log.open() as work:
            pending = ""
            while True:
                pending += work.readline()
                if pending.endswith("\n"):
                    print(painted(pending[:-1]), flush=True)
                    pending = ""
                else:
                    time.sleep(_LOOK_EVERY)
    except KeyboardInterrupt:
        return


def show(tickets: Tickets, workspace: Workspace, number: int) -> None:
    ticket = tickets.get(number)
    epic = [f"Epic: {ticket.epic}"] if ticket.epic else []
    steps = {other.id: other.step for other in tickets.all()}
    print(line(ticket, steps), *epic, ticket.spec, *tickets.history(ticket.id), sep="\n")
    position = process.Position(ticket.step, ticket.attempts, ticket.note, ticket.stopped)
    if process.waiting(process.PROCESS, position):
        texts = behaviour.texts(tickets, number)  # with a server, on every computer
        for name in sorted(ticket.protected):
            text = texts[name] if name in texts else (workspace.prepare(number) / name).read_text()
            print(f"\n--- {name}", text, sep="\n")


def looked(workspace: Workspace, number: int) -> None:
    """What `crapper` and `dryer` find in a ticket's work as its copy holds it now: the look
    the program takes before the checks, for the coder to take before it finishes."""
    if not workspace.begun(number):
        raise LookupError(f"ticket #{number} has no work on this computer")
    copy, before = workspace.prepare(number), partial(workspace.before, number)
    found = quality.look(copy, workspace.work(number), before)
    print("\n".join([found.said or "neither crapper nor dryer is installed", *found.wrong]))
    if found.wrong:
        raise LookupError("the work is sent back to you while these are there")


def lessons(tickets: Tickets, remove: int | None, given: int | None = None) -> None:
    """Show the lessons the project keeps, each with its day; or take out the one at a
    place; or show those that the agents working on a ticket were given."""
    if given is not None:
        number = tickets.get(given).id
        told = [lesson[2:] for ticket, lesson in tickets.given() if ticket == number and lesson]
        print(*(told or [f"#{number} was given no lessons"]), sep="\n")
        return
    kept = tickets.lessons()
    if remove is not None:
        if not 0 < remove <= len(kept):
            raise LookupError(f"there is no lesson {remove}: dk lessons shows them")
        tickets.unlearn(kept[remove - 1][0])
        print(f"taken out: {kept[remove - 1][0]}")
        return
    for place, (lesson, _, made) in enumerate(kept, 1):
        print(f"{place}. {lesson.removeprefix('- ')}  {made[:10]}")
    if not kept:
        print("this project keeps no lessons yet: they are drawn when an epic is closed")
