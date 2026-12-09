"""Where a project's ticket list is kept: in its folder, or on a server for several computers.

A composer: it reads the project's settings and gives the list to whoever keeps it.
"""

from __future__ import annotations

import contextlib
import fcntl
import getpass
import json
import sys
from collections.abc import Iterator
from contextlib import AbstractContextManager, contextmanager
from pathlib import Path

from dk import central, config, sending, starter
from dk.tickets import Folder, Tickets, copy
from dk.workspace import Workspace

BUSY = "work is already going on in this project (`dk run`, `dk talk` or `dk night`)"


def tickets(project: Path, home: Path) -> Tickets:
    """The project's ticket list, from where `devkit.toml` says it is kept."""
    served = config.server(project)
    return Tickets(central.Project(*served) if served else Folder(home / "tickets.db"))


def workspace(project: Path, home: Path) -> Workspace:
    """The copies of the project's code. It travels through its remote when a server keeps
    its list, for other computers work it, or when it is merged by pull requests."""
    remote = config.server(project) or config.load(project).merge == config.PULL
    return Workspace(project, home / "work", bool(remote))


@contextmanager
def working(project: Path, home: Path, refuse: bool = True, part: str = "") -> Iterator[str]:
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


def transfer(project: Path, home: Path, address: str) -> None:
    """Move the list the project keeps in its folder to a server, and have the project go
    on from there. Cut off, it is done again: the server is told the same project, whose
    name for it is remembered in the project's folder until the move is over."""
    if config.server(project):
        raise LookupError("devkit.toml already says which server keeps its tickets")
    copies = Workspace(project, home / "work", True)
    with working(project, home):
        copies.bring()  # also says so when its code has no remote to travel through
        begun = home / "transfer"
        known = json.loads(begun.read_text()) if begun.exists() else {}
        number = known.get(address) or central.register(address, project.name)
        begun.write_text(json.dumps({address: number}))
        there = central.Project(address, number)
        moved = copy(Folder(home / "tickets.db"), there, copies.begun, copies.text)
        sending.documents(there, project)
        _kept(project, address, number)
        begun.unlink()
    print(
        f"its {moved} tickets are now kept by the server at {address}; {_COMMIT}. "
        "The list in .devkit/tickets.db is left as it was, and is no longer read"
    )
