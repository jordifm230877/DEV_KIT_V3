"""Run another program to its end, within a time limit, and able to be stopped.

Shared groundwork for the pieces that start programs. It knows nothing about agents or checks.
"""

from __future__ import annotations

import contextlib
import os
import signal
import subprocess
import threading
import time
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

_LOOK_EVERY = 0.05
_GRACE = 10.0  # seconds a program has to tidy up once it is told to end
_QUIET = 60.0  # seconds without a word after which a program that has answered has finished


def _gone(child: subprocess.Popen[str]) -> bool:
    """Whether the program and everything it started have ended."""
    child.poll()  # an ended program still counts until it has been asked after
    try:
        os.killpg(child.pid, 0)
    except ProcessLookupError:
        return True
    return False


def _end(child: subprocess.Popen[str]) -> None:
    """Warn the program and what it started, so that they can tidy up; end whatever is
    still there `_GRACE` seconds later. Ended outright, a real project's check left its
    container running while the next check started."""
    with contextlib.suppress(ProcessLookupError):
        os.killpg(child.pid, signal.SIGTERM)
        warned = time.monotonic()
        while not _gone(child) and time.monotonic() - warned < _GRACE:
            time.sleep(_LOOK_EVERY)
        os.killpg(child.pid, signal.SIGKILL)


def _watch(
    child: subprocess.Popen[str],
    seconds: float,
    stop: threading.Event | None,
    finished: Callable[[], bool],
    ended: list[int | None],
    read: threading.Event,
) -> None:
    """Watch the program until all it prints is `read`, which what it started may hold
    open after it has ended; end them if that takes too long, if `stop` is set or once it
    has `finished`, and add to `ended` what `run` then returns."""
    deadline = time.monotonic() + seconds
    while not read.is_set():
        cut = time.monotonic() > deadline or (stop is not None and stop.is_set())
        if cut or finished():
            own = child.poll()  # its own way of ending counts, if it ended by itself
            ended.append(None if cut else 0 if own is None else own)
            _end(child)
            return
        time.sleep(_LOOK_EVERY)


def run(
    argv: Sequence[str],
    cwd: Path,
    show: Callable[[str], object],
    seconds: float,
    stop: threading.Event | None = None,
    feed: str | None = None,
    env: Mapping[str, str] | None = None,
    answered: Callable[[], bool] | None = None,
) -> int | None:
    """Give each line the program prints to `show`. Returns its exit code, or None if it
    was cut off for taking longer than `seconds` or because `stop` was set.

    A program that goes on running `_QUIET` seconds after its last line, while `answered`
    holds, is ended and counts as having ended well: an agent program waited without end
    for a server it had left running after its answer."""
    child = subprocess.Popen(
        list(argv),
        cwd=cwd,
        env={**os.environ, **(env or {})},
        stdin=subprocess.DEVNULL if feed is None else subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        start_new_session=True,
        text=True,
        errors="replace",
    )
    ended: list[int | None] = []
    heard = [time.monotonic()]

    def finished() -> bool:
        return answered is not None and time.monotonic() - heard[0] > _QUIET and answered()

    read = threading.Event()
    watch = (child, seconds, stop, finished, ended, read)
    threading.Thread(target=_watch, args=watch, daemon=True).start()
    if child.stdin is not None:
        with contextlib.suppress(BrokenPipeError):
            child.stdin.write(feed or "")
            child.stdin.close()
    assert child.stdout is not None
    for line in child.stdout:
        show(line)
        heard[0] = time.monotonic()
    read.set()
    code = child.wait()
    return ended[0] if ended else code
