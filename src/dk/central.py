"""Asks the server that keeps the ticket lists of several projects.

It knows the address, this computer's key and how a question travels; not what a ticket is.
"""

from __future__ import annotations

import json
import os
import threading
import tomllib
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

_EVERY = 2.0  # seconds between two tries while the server is away
# What is in front of the server answers with these while it is away, as it is brought up to date.
_AWAY = (502, 503, 504)
# Not asked again: if only the answer was lost, there would be two.
_ONCE = ("add",)


class Away(RuntimeError):
    """The server did not answer, and may a moment later."""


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
        kind = Away if error.code in _AWAY else RuntimeError
        raise kind(f"the server at {address} says: {why}") from None
    except (URLError, OSError) as error:
        raise Away(f"the server at {address} cannot be reached: {error}") from None


def register(address: str, name: str) -> str:
    """Have the server begin a project's list. Returns what it calls the project."""
    return str(_send(address, "projects", {"name": name})["project"])


class Project:
    """One project's list on the server; asked by name, as the list in a folder is.

    Given what tells it to `stop`, it asks again while the server is away, until then; what
    goes on is told to `say`. A deployment of some seconds had ended the work and the boards
    of two projects. Without it, a question the server does not answer is refused at once."""

    def __init__(
        self,
        address: str,
        project: str,
        stop: threading.Event | None = None,
        say: Callable[[str], object] = print,
    ) -> None:
        self._address, self._project = address, project
        self._stop, self._say, self._away = stop, say, False

    def __call__(self, what: str, *values: object) -> list[Any]:
        while True:
            try:
                rows = self._ask(what, values)
            except Away as error:
                if self._stop is None or what in _ONCE:
                    raise
                self._told(True, f"{error}; asking again until it answers")
                if self._stop.wait(_EVERY):
                    raise
            else:
                self._told(False, "the server answers again")
                return rows

    def _told(self, away: bool, words: str) -> None:
        """Say once that the server went away, and once that it is back."""
        if away != self._away:
            self._away = away
            self._say(words)

    def _ask(self, what: str, values: tuple[object, ...]) -> list[Any]:
        rows: list[Any] = _send(self._address, f"projects/{self._project}/{what}", values)["rows"]
        return rows
