"""Where a project's ticket list is kept: in its folder, or on a server for several computers.

A composer: it reads the project's settings and gives the list to whoever keeps it.
"""

from __future__ import annotations

import contextlib
import fcntl
import getpass
import json
import sys
import threading
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager
from pathlib import Path

from dk import central, config, sending, starter
from dk.folder import Folder
from dk.tickets import Ask, Tickets
from dk.workspace import Workspace

BUSY = "work is already going on in this project (`dk run`, `dk talk` or `dk night`)"


def tickets(
    project: Path,
    home: Path,
    stop: threading.Event | None = None,
    say: Callable[[str], object] = print,
) -> Tickets:
    """The project's ticket list, from where `devkit.toml` says it is kept. For what lasts,
    a list on a server is waited for while that is away, until `stop`, and `say` is told."""
    served = config.server(project)
    asked = central.Project(*served, stop, say) if served else Folder(home / "tickets.db")
    return Tickets(asked)


def workspace(project: Path, home: Path) -> Workspace:
    """The copies of the project's code. It travels through its remote when a server keeps
    its list, for other computers work it, or when it is merged by pull requests."""
    remote = config.server(project) or config.load(project).merge == config.PULL
    return Workspace(project, home / "work", bool(remote))


def _interrupted(listed: Tickets) -> None:
    """With the lock held, any job still listed here lost its program, as on a reboot."""
    for ticket in listed.all():
        if not ticket.worker or ticket.elsewhere:
            continue
        note = f"{ticket.worker} interrupted (started {ticket.since})"
        if any(ticket.spent):
            sent, written = ticket.spent
            note += f". Last reported usage was {sent} tokens in, {written} out."
        history = listed.history(ticket.id)
        if not history or not history[-1].endswith(note):  # recovery itself may have stopped here
            listed.record(ticket.id, note)
        listed.assign(ticket.id, "")


@contextmanager
def working(
    home: Path, listed: Tickets | None = None, refuse: bool = True, part: str = ""
) -> Iterator[str]:
    """Hold the project's work for this program among those of this computer. Gives ""
    when it has it; otherwise why not, or refuses with that.

    A program that carries out only a `part` of the work says so, and another that neither
    refuses nor does the same part waits for it to end: what it wrote would be left to nobody."""
    with (home / "running").open("a+") as running:
        try:
            fcntl.flock(running, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            if refuse:
                raise RuntimeError(BUSY) from None
            running.seek(0)
            if running.read() in ("", part):
                yield BUSY
                return
            fcntl.flock(running, fcntl.LOCK_EX)
        running.truncate(0)
        running.write(part)
        running.flush()
        try:
            if listed is not None:
                _interrupted(listed)
            yield ""
        finally:
            running.truncate(0)  # or the next to find work going on would wait for this part


def shown(project: Path, logs: dict[str, Path]) -> AbstractContextManager[None]:
    """While work goes on here, send the server what its page shows of it: this computer's
    team, the project's documents and each agent's work in `logs`. A project that keeps
    its list in its folder has no page."""
    served = config.server(project)
    if not served:
        return contextlib.nullcontext()
    team = [(agent.name, agent.role) for agent in config.load(project).agents]
    return sending.working(central.Project(*served), project, team, logs)


def key(address: str) -> None:
    """Keep the key this computer shows a server. It is asked for, not given with the
    command, where every program on this computer could read it."""
    given = (getpass.getpass("key: ") if sys.stdin.isatty() else sys.stdin.readline()).strip()
    if not given:
        raise LookupError("no key was given")
    central.keep(address, given)
    print(f"this computer's key for the server at {address} is kept")


def init(project: Path, listed: Tickets, model: str, program: str, address: str) -> None:
    """Write the files a project begins with and, given a server, begin its list there."""
    print(*starter.write(project, model, program), sep="\n")
    if not address:
        return
    if config.server(project):
        print("devkit.toml already says which server keeps its tickets; left as it is")
        return
    if listed.all():
        raise LookupError(
            f"this project has tickets in its folder; move them there with: dk transfer {address}"
        )
    _kept(project, address, central.register(address, project.name))
    print(f"its tickets are kept by the server at {address}; {_COMMIT}")


_COMMIT = "commit devkit.toml so that other computers find them"


def _kept(project: Path, address: str, number: str) -> None:
    """Write in the project's settings which server keeps its list, and what it calls it."""
    with (project / config.FILE).open("a") as settings:
        said = f"address = {json.dumps(address)}\nproject = {json.dumps(number)}"
        settings.write(f"\n[server]\n{said}\n")


def _copy(
    here: Ask, there: Ask, begun: Callable[[int], bool], text: Callable[[int, str], str]
) -> int:
    """Write all that the keeper of a list in its folder holds into a server's, which may
    hold part of it already: every ticket under its number, with its history and what its
    read-only files say (`text`), and the epics. A ticket `begun` on this computer stays
    with it. Returns how many tickets there are."""
    rows = here("all")
    for number, title, spec, step, tries, note, stop, files, epic, *rest in rows:
        follows, _, _, left, behaviour, _, _ = rest
        whole = (number, title, spec, step, tries, note, bool(stop), files, epic, follows, left)
        there("import", *whole, bool(behaviour), begun(number))
        there("relate", number, json.dumps(here("history", number)))
        there("tests", number, json.dumps({name: text(number, name) for name in json.loads(files)}))
    for (epic,) in here("closed"):
        there("close", epic)
    for (epic,) in here("trusted"):
        there("trust", epic)
    for name, description in here("described"):
        there("describe", name, description)
    for lesson, _, _ in here("lessons"):  # each as learnt now: the history has new places
        there("learn", lesson)
    return len(rows)


def transfer(project: Path, home: Path, address: str) -> None:
    """Move the list the project keeps in its folder to a server, and have the project go
    on from there. Cut off, it is done again: the server is told the same project, whose
    name for it is remembered in the project's folder until the move is over."""
    if config.server(project):
        raise LookupError("devkit.toml already says which server keeps its tickets")
    copies = Workspace(project, home / "work", True)
    with working(home):
        copies.bring()  # also says so when its code has no remote to travel through
        begun = home / "transfer"
        known = json.loads(begun.read_text()) if begun.exists() else {}
        number = known.get(address) or central.register(address, project.name)
        begun.write_text(json.dumps({address: number}))
        there = central.Project(address, number)
        moved = _copy(Folder(home / "tickets.db"), there, copies.begun, copies.text)
        sending.documents(there, project)
        _kept(project, address, number)
        begun.unlink()
    print(
        f"its {moved} tickets are now kept by the server at {address}; {_COMMIT}. "
        "The list in .devkit/tickets.db is left as it was, and is no longer read"
    )
