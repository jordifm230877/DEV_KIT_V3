"""Asks the server that keeps the ticket lists of several projects.

It knows the address, this computer's key and how a question travels; not what a ticket is.
"""

from __future__ import annotations

import json
import os
import tomllib
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def _keys() -> Path:
    """Where this computer's keys are: in the user's folder, never in a project. `DK_KEYS`
    names another file, for the tests of this program."""
    return Path(os.environ.get("DK_KEYS") or Path.home() / ".config" / "devkit" / "keys.toml")


def _known() -> dict[str, str]:
    return tomllib.loads(_keys().read_text()) if _keys().exists() else {}


def key(address: str) -> str:
    """The key this computer has for what answers at `address`; none is ""."""
    return _known().get(address, "") if address else ""


def keep(address: str, key: str) -> None:
    """Remember the key this computer shows the server at `address`."""
    known = _known() | {address: key}
    _keys().parent.mkdir(parents=True, exist_ok=True)
    _keys().touch(mode=0o600)
    _keys().write_text("".join(f"{json.dumps(at)} = {json.dumps(k)}\n" for at, k in known.items()))


def _send(address: str, path: str, what: object) -> Any:
    key = _known().get(address)
    if not key:
        raise RuntimeError(
            f"this computer has no key for the server at {address}: "
            f"ask for one there and give it with `dk key {address}`"
        )
    headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
    asked = Request(f"{address}/{path}", json.dumps(what).encode(), headers)
    try:
        with urlopen(asked, timeout=60) as answer:
            return json.loads(answer.read())
    except HTTPError as error:
        try:
            why = json.loads(error.read())["error"]
        except ValueError, LookupError, TypeError:  # not the server's: what is in front of it
            why = error.reason
        raise RuntimeError(f"the server at {address} says: {why}") from None
    except (URLError, OSError) as error:
        raise RuntimeError(f"the server at {address} cannot be reached: {error}") from None


def register(address: str, name: str) -> str:
    """Have the server begin a project's list. Returns what it calls the project."""
    return str(_send(address, "projects", {"name": name})["project"])


class Project:
    """One project's list on the server; asked by name, as the list in a folder is."""

    def __init__(self, address: str, project: str) -> None:
        self._address, self._project = address, project

    def __call__(self, what: str, *values: object) -> list[Any]:
        rows: list[Any] = _send(self._address, f"projects/{self._project}/{what}", values)["rows"]
        return rows
