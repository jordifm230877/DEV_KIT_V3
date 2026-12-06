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
from dk.tickets import Folder, Tickets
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
def working(project: Path, home: Path, refuse: bool = True) -> Iterator[str]:
    """Hold the project's work for this program among those of this computer. Gives ""
    when it has it; otherwise why not, or refuses with that."""
    with (home / "running").open("w") as running:
        try:
            fcntl.flock(running, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            if refuse:
                raise RuntimeError(BUSY) from None
            yield BUSY
            return
        yield ""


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
            "this project has tickets in its folder; moving them to a server is not built yet"
        )
    number = central.register(address, project.name)
    with (project / config.FILE).open("a") as settings:
        said = f"address = {json.dumps(address)}\nproject = {json.dumps(number)}"
        settings.write(f"\n[server]\n{said}\n")
    print(
        f"its tickets are kept by the server at {address}; "
        "commit devkit.toml so that other computers find them"
    )
