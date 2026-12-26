"""Sends the server what its page shows and only this computer has: its team, the project's
documents and the last lines of each agent's work.

It knows files and how to ask the server; not what a ticket or an agent is.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import threading
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import Any

Ask = Callable[..., list[Any]]  # a question for the server by its name and what it needs
_EVERY = 3.0  # seconds between two looks at what changed
_KEPT = 200  # the lines of an agent's work the page is given: its last
_END = 256 * 1024  # how much of the end of a file is read to find them
Mark = tuple[int, int]  # when a file last changed and its size: the same, it is not read again


def _text(raw: bytes) -> str:
    """What a file says, as PostgreSQL keeps it: it refuses a text with a zero byte, and a
    file may hold anything."""
    return raw.decode(errors="replace").replace("\0", "")


def _mark(file: Path) -> Mark:
    found = file.stat()
    return found.st_mtime_ns, found.st_size


def _documents(ask: Ask, project: Path, sent: dict[str, str], seen: dict[str, Mark]) -> None:
    """Send the Markdown files under `docs` that are not on the server as they are here, and
    have it forget those that are gone. `sent` is what it has: each path and fingerprint."""
    here = {
        file.relative_to(project).as_posix(): file
        for file in sorted((project / "docs").rglob("*.md"))
        if file.is_file()
    }
    for path, file in here.items():
        if seen.get(path) == (mark := _mark(file)):
            continue
        text = _text(file.read_bytes())
        if sent.get(path) != (now := hashlib.md5(text.encode()).hexdigest()):
            ask("document", path, text)
        sent[path], seen[path] = now, mark
    for path in sent.keys() - here.keys():
        ask("undocument", path)
        del sent[path]


def documents(ask: Ask, project: Path) -> None:
    """Send the project's documents as they are now, without any work going on."""
    _documents(ask, project, dict(ask("documents")), {})


def _work(ask: Ask, logs: dict[str, Path], seen: dict[str, Mark]) -> None:
    """Send the last lines of each file of an agent's work that changed."""
    for agent, log in logs.items():
        if not log.exists() or seen.get(agent) == (mark := _mark(log)):
            continue
        with log.open("rb") as work:
            work.seek(max(0, mark[1] - _END))
            lines = _text(work.read()).splitlines()[-_KEPT:]
        ask("work", agent, "\n".join(lines))
        seen[agent] = mark


@contextmanager
def working(
    ask: Ask, project: Path, team: Sequence[tuple[str, str]], logs: dict[str, Path]
) -> Iterator[None]:
    """Say that this computer works on the project, with this team: each agent's name and
    role. Until it ends, send every few seconds the documents and the work in `logs` (by
    agent) that changed, and once more at the end."""
    ask("here", json.dumps(team))
    sent = dict(ask("documents"))
    documents: dict[str, Mark] = {}
    work: dict[str, Mark] = {}
    over = threading.Event()

    def look() -> None:
        _documents(ask, project, sent, documents)
        _work(ask, logs, work)

    def keep_looking() -> None:
        while not over.is_set():
            # A look the server did not answer is made again: what was not sent still differs
            with contextlib.suppress(RuntimeError):
                look()
            over.wait(_EVERY)
        look()

    looking = threading.Thread(target=keep_looking)
    looking.start()
    try:
        yield
    finally:
        over.set()
        looking.join()
        ask("gone")
