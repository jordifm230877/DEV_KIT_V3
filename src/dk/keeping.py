"""Where a project's ticket list is kept: in its folder, or on a server for several computers.

A composer: it reads the project's settings and gives the list to whoever keeps it.
"""

from __future__ import annotations

import fcntl
import getpass
import json
import sys
import threading
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from pathlib import Path

from dk import central, config, starter
from dk.tickets import Folder, Tickets
from dk.workspace import Workspace

BUSY = "work is already going on in this project (`dk run`, `dk talk` or `dk night`)"


def tickets(project: Path, home: Path) -> Tickets:
    """The project's ticket list, from where `devkit.toml` says it is kept."""
    served = config.server(project)
    return Tickets(central.Project(*served) if served else Folder(home / "tickets.db"))


def workspace(project: Path, home: Path) -> Workspace:
    """The copies of the project's code; sent to its remote when a server keeps its list."""
    return Workspace(project, home / "work", bool(config.server(project)))


@contextmanager
def _turn(project: Path, home: Path, lasts: float) -> Iterator[str]:
    """Hold the project's turn on its server, asking again before it is lost, and bring
    what other computers sent. Gives the computer that has the turn instead, if any."""
    served = config.server(project)
    if not served:
        yield ""
        return
    ask = central.Project(*served)
    has = [row[0] for row in ask("take_turn", lasts)] or ["another computer"]
    if has[0]:
        yield f"this project is being worked from the computer {has[0]}"
        return
    ended = threading.Event()

    def renew() -> None:
        while not ended.wait(lasts / 3):
            with suppress(RuntimeError):  # the work itself says so when the server stays away
                ask("take_turn", lasts)

    again = threading.Thread(target=renew, daemon=True)
    again.start()
    try:
        workspace(project, home).bring()
        yield ""
    finally:
        ended.set()
        again.join()
        ask("give_turn")


@contextmanager
def working(project: Path, home: Path, refuse: bool = True, lasts: float = 60) -> Iterator[str]:
    """Hold the project's work for this program: among the programs of this computer and,
    when a server keeps its list, among computers, for `lasts` seconds at a time. Gives ""
    when it has it; otherwise who has it, or refuses with that."""
    with (home / "running").open("w") as running:
        try:
            fcntl.flock(running, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            taken = BUSY
        else:
            taken = ""
        with _turn(project, home, lasts) if not taken else _nothing() as elsewhere:
            taken = taken or elsewhere
            if taken and refuse:
                raise RuntimeError(taken)
            yield taken


@contextmanager
def _nothing() -> Iterator[str]:
    yield ""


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
