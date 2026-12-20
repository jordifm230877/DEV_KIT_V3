"""What `crapper` and `dryer` find in a ticket's work: functions too complex and code
written twice. The one place that says how they are asked and what counts, so that a coder
and the program get the same answer on the same work.

Each agent ran them its own way before, and a coder's `--changed` left out the test files
and what an earlier turn had saved: of the 173 times a real project's work was sent back,
32 were over what the coder's own run had not shown it.
"""

from __future__ import annotations

import contextlib
import re
import shutil
import threading
from collections import Counter
from collections.abc import Callable, Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass
from functools import partial
from itertools import zip_longest
from pathlib import Path

from dk import child

COMPLEX = 10  # a function `crapper` scores this or more is too complex
ALIKE = "0.8"  # two pieces of code `dryer` ranks this or more are written twice
# Complexity alone. With coverage a coder was told to test such a function, which brings
# none under 10, and `crapper` ran the project's whole test suite to measure it.
_ASKED = {"crapper": ("--no-coverage",), "dryer": ("--threshold", ALIKE)}
_WRITES = {"crapper": ".metrics/crap.edn", "dryer": ".metrics/dry.edn"}  # in what they look at
_NO_CODE = "No source files to analyze."  # what both print of files in no language they read
_PAIR = re.compile(r"DUPLICATE score=(\S+)\n\s+(.+):(\d+)-(\d+)\n\s+(.+):(\d+)-(\d+)")
_SPLIT = f"Functions `crapper --no-coverage` scores {COMPLEX} or more, to split:"
_MERGE = f"Code `dryer --threshold {ALIKE}` finds written twice, to keep once:"

Pair = tuple[tuple[str, str], ...]  # where each of two pieces of code is, and its text


@dataclass(frozen=True)
class Found:
    wrong: tuple[str, ...]  # what the work must change, as lines to read; none when it is fine
    said: str  # what was looked at and how that went, in one line; "" where no tool is installed


def _ask(
    tool: str, root: Path, files: Sequence[str], seconds: float, stop: threading.Event | None
) -> str | None:
    """What the tool prints of these files of `root`; None when it could not be run. Both
    end well whatever they find, so nothing more is read from how they end."""
    if not files:  # given no file they would look at the whole project
        return _NO_CODE
    printed: list[str] = []
    report = root / _WRITES[tool]
    kept = report.read_bytes() if report.exists() else None
    code = child.run([tool, *_ASKED[tool], *files], root, printed.append, seconds, stop)
    if kept is None:  # the look leaves the work as it found it: what is there gets saved
        report.unlink(missing_ok=True)
        with contextlib.suppress(OSError):
            report.parent.rmdir()
    else:
        report.write_bytes(kept)
    return "".join(printed) if code == 0 else None


def _scores(printed: str) -> dict[str, list[int]]:
    """What each function scores, under the name and place `crapper` gives it, which
    several may share. A row of its report ends with the score, the coverage and CRAP."""
    found: dict[str, list[int]] = {}
    for line in printed.partition("-\n")[2].splitlines():
        row = line.rsplit(None, 3)
        if len(row) == 4 and row[1].isdigit():
            found.setdefault(" ".join(row[0].split()), []).append(int(row[1]))
    return found


def _complex(now: str, was: str) -> list[str]:
    """The functions that score too much, and more than they did before the work."""
    before, lines = _scores(was), []
    for who, scores in _scores(now).items():
        earlier = sorted(before.get(who, []), reverse=True)
        for score, old in zip_longest(sorted(scores, reverse=True), earlier, fillvalue=0):
            if score >= COMPLEX and score > old:
                lines.append(f"- {who}: {score}" + (f" (was {old})" if old else ""))
    return lines


def _pairs(printed: str, root: Path) -> list[tuple[str, Pair]]:
    """Each two pieces of code `dryer` finds alike: the line that says so, and the two."""

    def piece(file: str, first: str, last: str) -> tuple[str, str]:
        lines = (root / file).read_text(errors="replace").splitlines()
        return file, "\n".join(lines[int(first) - 1 : int(last)])

    return [
        (
            f"- {rank} {one}:{a}-{b} and {other}:{c}-{d}",
            tuple(sorted([piece(one, a, b), piece(other, c, d)])),
        )
        for rank, one, a, b, other, c, d in _PAIR.findall(printed)
    ]


def _twice(now: str, root: Path, was: str, earlier: Path) -> list[str]:
    """The code written twice that was not so, word for word, before the work."""
    known = Counter(pair for _, pair in _pairs(was, earlier))
    lines = []
    for line, pair in _pairs(now, root):
        if known[pair] > 0:
            known[pair] -= 1
        else:
            lines.append(line)
    return lines


Ask = Callable[[str, Path, Sequence[str]], str | None]  # a tool, where, and of which files


def _own(
    printed: dict[str, str | None],
    root: Path,
    files: Sequence[str],
    before: Callable[[], AbstractContextManager[Path]],
    ask: Ask,
) -> dict[str, list[str]]:
    """What each tool finds that is the work's own. Only when one finds something are
    they asked the same of the project as the work found it, and what was there is left out."""
    scored, alike = printed.get("crapper") or "", printed.get("dryer") or ""
    found = {"crapper": _complex(scored, ""), "dryer": [line for line, _ in _pairs(alike, root)]}
    if not any(found.values()):
        return found
    with before() as earlier:
        there = [file for file in files if (earlier / file).is_file()]
        was = {tool: ask(tool, earlier, there) or "" for tool in printed}
        return {
            "crapper": _complex(scored, was.get("crapper", "")),
            "dryer": _twice(alike, root, was.get("dryer", ""), earlier),
        }


def _went(printed: str | None, wrong: Sequence[str]) -> str:
    if printed is None:
        return "could not be run"
    return "had no code to read" if _NO_CODE in printed else f"found {len(wrong) or 'nothing'}"


def look(
    root: Path,
    files: Sequence[str],
    before: Callable[[], AbstractContextManager[Path]],
    seconds: float = 600,
    stop: threading.Event | None = None,
) -> Found:
    """Look at these files of the work in `root`, all at once so that code written in two
    of them is found. `before` gives the project as the work found it, in a folder."""
    files = [file for file in files if (root / file).is_file()]
    ask = partial(_ask, seconds=seconds, stop=stop)
    now = {tool: ask(tool, root, files) for tool in _ASKED if shutil.which(tool)}
    wrong = _own(now, root, files, before, ask)
    went = (
        f"{tool} {_went(now[tool], wrong[tool]) if tool in now else 'is not installed'}"
        for tool in _ASKED
    )
    said = f"quality of {len(files)} file{'' if len(files) == 1 else 's'}: {', '.join(went)}"
    told = ((_SPLIT, wrong["crapper"]), (_MERGE, wrong["dryer"]))
    lines = [line for head, found in told if found for line in (head, *found)]
    return Found(tuple(lines), said if now else "")
