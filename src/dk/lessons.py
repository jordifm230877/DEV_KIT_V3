"""The lessons a project keeps from its finished work, and what the agents that write, check
and read them are told. Words only; it starts nothing."""

from __future__ import annotations

import re
from collections.abc import Sequence

FILE = "docs/lessons.md"  # all that is kept of what the auditor leaves
LIMIT = 300  # words: the file is read before every ticket
READ = f"Read {FILE} first: what earlier work on this project taught.\n"
# How the history of a ticket says that its work was sent back, or that an agent stopped.
TROUBLE = re.compile(r"rejected the |: (blocked|question): ")
ENOUGH = 20  # finished tickets after a lesson before it is weighed, and those counted each side
QUIET = "Nothing in it was rejected, blocked or asked."
WEIGH = "Old enough to weigh, with the finished tickets before and after each:"
WEIGHED = "lessons weighed"  # what a verifier rejects when some did not help

_LEARNER = """\
You draw lessons from finished work, in a throwaway copy of the project. Only {file} is kept.

{about}
Read what happened on each ticket named above: `{command} show N`.
Look for what went wrong more than once or cost the most work: what a verifier rejected,
where an agent was blocked or had to ask.
Write at most three lessons, or none: most epics teach nothing new. Each is one line of {file}:
`- What to do or not to do, concretely. Prevents: <the kind of rejection>. (#N, #M)`
ending with the tickets it comes from. An agent starting any ticket of this project must be
able to follow it.
If a verifier says above that a lesson did not help, take it out, or write it again as a
new lesson that ends with the later tickets where it happened again.
Write none that AGENTS.md or the file already says, none about what will not come up
again, none that only asks for care.
The file may hold {limit} words and is read before every ticket: to add to a full one, take
out the lessons that matter least, or that the project's code or rules now make needless.

End your reply with exactly one of these lines:
RESULT: done
{always}"""

_CHECKER = """\
You check the lessons a project is about to keep, in a copy of it.

{about}
See what changed: git diff {base} -- {file}

Reject unless every lesson added:
- names the tickets it comes from, and `{command} show N` shows that it happened there;
- says concretely what to do or not to do: one can tell whether an agent followed it;
- names after `Prevents:` the kind of rejection it is to prevent;
- holds for later tickets of this project, not only for the one it comes from;
- neither repeats nor contradicts AGENTS.md or another lesson.
Reject more than three lessons added. A lesson taken out needs no reason.
A rejection names all that must change, not the first fault found.
Change no file: it would be thrown away.

End your reply with exactly one of these lines:
RESULT: approved
RESULT: rejected: <which lessons must go or change, and why>
{always}"""

_LESSON = re.compile(r"^- .*\(#\d+(, #\d+)*\)\s*$")
_WEIGHER = """\
You weigh the lessons a project keeps: whether each helped since it was written. You are in
a copy of the project that is thrown away: write nothing outside it.

{about}
Those who write tests and code read the lessons before every ticket. Each is to prevent
one kind of rejection: the one it names after `Prevents:`, or what its words say where it
names none.
See what reviewers rejected on the tickets from #A to #B:
`for n in $(seq A B); do {command} show $n | grep 'rejected the '; done`
For each lesson above count the rejections of its kind on its tickets before, and on its
tickets after. It did not help if those after, for each ticket, are more than half of those
before even with one of them left out: one doubtful case decides nothing.
Count what was rejected for the reason the lesson gives, not what looks like it.

End your reply with exactly one of these lines:
RESULT: approved
RESULT: rejected: <each lesson that did not help: its first words and its two counts>
{always}"""


def title(epic: str) -> str:
    return f"Lessons of {epic}"


def due(text: str, finished: Sequence[int]) -> list[str]:
    """The lessons of the file enough tickets came after, each with the tickets to count
    rejections on; `finished` are the project's merged tickets, in order."""
    found = []
    for line in filter(_LESSON.search, text.splitlines()):
        last = max(map(int, re.findall(r"\d+", line.rpartition("(")[2])))
        before = [number for number in finished if number <= last][-ENOUGH:]
        after = [number for number in finished if number > last][-ENOUGH:]
        if before and len(after) >= ENOUGH:
            found.append(f"{line}\n  before: {_span(before)}; after: {_span(after)}")
    return found


def _span(tickets: Sequence[int]) -> str:
    return f"{len(tickets)} tickets, #{tickets[0]} to #{tickets[-1]}"


def wanted(epic: str, troubled: list[int], weigh: Sequence[str] = ()) -> str:
    """What the ticket asks for; `troubled` are the tickets to learn from, `weigh` the
    lessons that are due."""
    numbers = ", ".join(f"#{number}" for number in troubled)
    learn = (
        f"On these tickets of it work was rejected, or an agent was blocked or had to ask: "
        f"{numbers}."
    )
    drawn = f"Draw the lessons of epic {epic}, now closed. {learn if troubled else QUIET}"
    return "\n".join([drawn, *(["", WEIGH, *weigh] if weigh else [])])


def idle(spec: str) -> bool:
    """Whether a ticket that asks this leaves the auditor nothing to do: nothing went wrong
    in its epic and no lesson was found not to help."""
    return QUIET in spec and f"rejected the {WEIGHED}" not in spec


def over(text: str) -> str:
    """Why the file cannot be kept as it is, if it has grown past its limit."""
    words = len(text.split())
    if words <= LIMIT:
        return ""
    return f"{FILE} has {words} words and may hold {LIMIT}: take out the lessons that matter least"


def brief(about: str, command: str, always: str) -> str:
    """`about` is the ticket as agents are told it, `always` the answers every agent may give."""
    return _LEARNER.format(about=about, file=FILE, command=command, limit=LIMIT, always=always)


def weigh(about: str, command: str, always: str) -> str:
    return _WEIGHER.format(about=about, command=command, always=always)


def check(about: str, base: str, command: str, always: str) -> str:
    return _CHECKER.format(about=about, base=base, file=FILE, command=command, always=always)
