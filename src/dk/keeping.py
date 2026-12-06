"""Where a project's ticket list is kept: in its folder, or on a server for several computers.

A composer: it reads the project's settings and gives the list to whoever keeps it.
"""

from __future__ import annotations

import getpass
import json
import sys
from pathlib import Path

from dk import central, config, starter
from dk.tickets import Folder, Tickets


def tickets(project: Path, home: Path) -> Tickets:
    """The project's ticket list, from where `devkit.toml` says it is kept."""
    served = config.server(project)
    return Tickets(central.Project(*served) if served else Folder(home / "tickets.db"))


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
