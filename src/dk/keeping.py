"""Where a project's ticket list is kept: in its folder, or on a server for several computers.

A composer: it reads the project's settings and gives the list to whoever keeps it.
"""

from __future__ import annotations

from pathlib import Path

from dk import central, config
from dk.tickets import Folder, Tickets


def tickets(project: Path, home: Path) -> Tickets:
    """The project's ticket list, from where `devkit.toml` says it is kept."""
    served = config.server(project)
    return Tickets(central.Project(*served) if served else Folder(home / "tickets.db"))
