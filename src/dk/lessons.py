"""The lessons a project keeps from its finished work, and what the agents that weigh, write,
check and are given them are told. Words only; it starts nothing."""

from __future__ import annotations

import re
from collections.abc import Collection, Sequence

FILE = "docs/lessons.md"  # where the auditor finds the lessons kept, and leaves its own
WORDS = 40  # a lesson's: those of its role may be given it with every ticket
MOST = 5  # the lessons a ticket is given
# How the history of a ticket says that its work was sent back, or that an agent stopped.
TROUBLE = re.compile(r"rejected the |: (blocked|question): ")
ENOUGH = 10  # finished tickets given a lesson before it is weighed, and those counted after it
BEFORE = 20  # the finished tickets before a lesson that are counted
SINCE = 100  # the tickets finished since a lesson before it is asked how many were given it
FEW = 5  # of those, the tickets given a lesson that stays
DRAW = "Draw the lessons of epic "  # how the ticket that draws them begins
_ON = "On these tickets of it work was rejected"
QUIET = "Nothing in it was rejected, blocked or asked."
WEIGH = "Old enough to weigh, with the finished tickets before and after each:"
WEIGHED = "lessons weighed"  # what a verifier rejects when some did not help

_LEARNER = """\
You draw lessons from finished work, in a throwaway copy of the project. Only {file} is
kept: it holds the lessons the project keeps now, one a line.

{about}
Read what happened on each ticket named above: `{command} show N`.
Look for what went wrong on more than one ticket: what a verifier rejected, where an agent
was blocked or had to ask. A lesson is the rule those mistakes share, for a later ticket:
not one ticket's fix told again, and it names no file, function, screen or case only its
tickets touched.
Write at most three lessons, or none: most epics teach nothing new. Each is one line of
{file}, of {words} words at most:
`- [coder] What to do or not to do, concretely. Prevents: <the kind of rejection>. (#N, #M)`
It begins with whose it is: `[tester]` writes the behaviour tests, `[coder]` the code,
`[tester, coder]` is for both. Only they are given it, with the tickets nearest to it. It
ends with the tickets it comes from, two at least.
If a verifier says above that a lesson did not help, take it out, or write it again as a
new lesson.
Write none that AGENTS.md or the file already says, none that only asks for care.
Leave the other lines as they are: one that changes is a new lesson.

End your reply with exactly one of these lines:
RESULT: done
{always}"""

_CHECKER = """\
You check the lessons a project is about to keep, in a copy of it.

{about}
Added:
{added}
Taken out:
{gone}

Reject unless every lesson added:
- names the tickets it comes from, and `{command} show N` shows that it happened on each;
- says concretely what to do or not to do: one can tell whether an agent followed it;
- names after `Prevents:` the kind of rejection it is to prevent;
- is for who could have prevented it: `[tester]` writes the behaviour tests, `[coder]` the code;
- is the rule its tickets share, and would serve a later ticket about another service,
  page or file: reject one ticket's fix told again, a recipe for its files or fixtures,
  or one that names a file, function, screen or case only its tickets touched;
- neither repeats nor contradicts AGENTS.md or another lesson in {file}.
Reject more than three lessons added. A lesson taken out needs no reason.
A rejection names all that must change, not the first fault found.
Change no file: it would be thrown away.

End your reply with exactly one of these lines:
RESULT: approved
RESULT: rejected: <which lessons must go or change, and why>
{always}"""

WHOSE = ("tester", "coder", "tester, coder")
_FORM = re.compile(rf"^- \[({'|'.join(WHOSE)})\] .+\(#\d+(, #\d+)*\)$")
# A lesson as it is kept: whose it is, what it says, the kind it prevents, its tickets.
_PARTS = re.compile(r"- \[(.+?)\] (.+?)(?: Prevents: (.+?)\.?)?(?: \((#\d+(?:, #\d+)*)\))?")
_SEVERAL = re.compile(r"\(#\d+(, #\d+)+\)$")
_WEIGHER = """\
You weigh the lessons a project keeps: whether each helped since it was written. You are in
a copy of the project that is thrown away: write nothing outside it.

{about}
Those who write tests and code are given lessons of their role with a ticket; the tickets
after a lesson are those it was given with. Each is to prevent
one kind of rejection: the one it names after `Prevents:`, or what its words say where it
names none.
See what reviewers rejected on tickets, with the numbers given under a lesson:
`for n in NUMBERS; do {command} show $n | grep 'rejected the '; done`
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


def due(
    kept: Sequence[tuple[str, int]],
    finished: Sequence[tuple[int, int]],
    given: Collection[tuple[int, str]],
    weighed: Collection[tuple[int, str]] = (),
) -> list[str]:
    """The lessons enough tickets were given since they were kept or last weighed, each
    with the tickets to count rejections on. `kept` are the lessons with where the
    project's history was when each was learnt; `finished` its merged tickets with where
    it was when each ended, in that order; `given` each ticket with a lesson somebody
    working on it was told; `weighed` each ticket with a lesson already weighed on it."""
    found = []
    for line, since in kept:
        before = [number for number, at in finished if at <= since][-BEFORE:]
        told = [number for number, at in finished if at > since and (number, line) in given]
        new = _since(told, [number for number in told if (number, line) in weighed])
        after = new[-ENOUGH:]
        if before and len(after) >= ENOUGH:
            found.append(f"{line}\n  {_span('before', before)}\n  {_span('after', after)}")
    return found


def seldom(
    kept: Sequence[tuple[str, int]],
    finished: Sequence[tuple[int, int]],
    given: Collection[tuple[int, str]],
) -> list[tuple[str, int, int]]:
    """The lessons that few of the tickets finished since they were learnt were given, once
    these are many: each with how many were given it, and of how many. `kept`, `finished`
    and `given` are those of `due`."""
    found = []
    for line, since in kept:
        after = [number for number, at in finished if at > since]
        told = sum((number, line) in given for number in after)
        if len(after) >= SINCE and told < FEW:
            found.append((line, told, len(after)))
    return found


def _since(told: Sequence[int], weighed: Sequence[int]) -> Sequence[int]:
    """The tickets told a lesson after the last one it was weighed on."""
    return told[max(map(told.index, weighed), default=-1) + 1 :]


def _span(when: str, tickets: Sequence[int]) -> str:
    return f"{when}, {len(tickets)} tickets: {' '.join(map(str, tickets))}"


def counted(spec: str) -> list[tuple[int, str]]:
    """Each ticket a lesson was weighed on, with the lesson, as `wanted` wrote them."""
    found = re.findall(r"^(- .+)\n  before, .+\n  after, \d+ tickets: (.+)$", spec, re.M)
    return [(int(number), line) for line, numbers in found for number in numbers.split()]


def wanted(epic: str, troubled: list[int], weigh: Sequence[str] = ()) -> str:
    """What the ticket asks for; `troubled` are the tickets to learn from, `weigh` the
    lessons that are due."""
    numbers = ", ".join(f"#{number}" for number in troubled)
    learn = f"{_ON}, or an agent was blocked or had to ask: {numbers}."
    drawn = f"{DRAW}{epic}, now closed. {learn if troubled else QUIET}"
    return "\n".join([drawn, *(["", WEIGH, *weigh] if weigh else [])])


def epic(spec: str) -> str:
    """The closed epic whose lessons a ticket that asks this draws; "" for any other."""
    found = re.match(rf"{DRAW}(.+), now closed\. (?:{_ON}|{QUIET})", spec)
    return found[1] if found else ""


def idle(spec: str) -> bool:
    """Whether a ticket that asks this leaves the auditor nothing to do: nothing went wrong
    in its epic and no lesson was found not to help."""
    return QUIET in spec and f"rejected the {WEIGHED}" not in spec


def changed(text: str, kept: Sequence[str]) -> tuple[list[str], list[str]]:
    """The lessons the auditor's file adds to those kept, and those it takes out."""
    left = dict.fromkeys(line.strip() for line in text.splitlines() if line.startswith("- "))
    return [line for line in left if line not in kept], [line for line in kept if line not in left]


def wrong(added: Sequence[str]) -> str:
    """Why a lesson added cannot be kept as it is written, if one cannot."""
    for line in added:
        if not _FORM.search(line):
            whose = "[tester], [coder] or [tester, coder]"
            return f"a lesson begins with {whose} and ends with its tickets, as (#N, #M): {line}"
        if not _SEVERAL.search(line):
            return f"a lesson comes from two tickets at least, and this one names one: {line}"
        if long := too_long(line):
            return long
    return ""


def too_long(line: str) -> str:
    words = len(line.split())
    return f"this lesson has {words} words and may have {WORDS}: {line}" if words > WORDS else ""


def written(whose: str, text: str, prevents: str, tickets: Sequence[int]) -> str:
    """The line a lesson is kept as."""
    kind = f" Prevents: {prevents.removesuffix('.')}." if prevents else ""
    came = f" ({', '.join(f'#{number}' for number in tickets)})" if tickets else ""
    return f"- [{whose}] {text}{kind}{came}"


def parts(line: str) -> tuple[str, str, str, list[int]]:
    """What `written` made the line of. One in no such form is all text."""
    found = _PARTS.fullmatch(line)
    whose, text, prevents, came = found.groups() if found else ("", line, "", "")
    return whose, text, prevents or "", [int(number) for number in re.findall(r"\d+", came or "")]


def of(role: str, kept: Sequence[str]) -> list[str]:
    """The lessons of a role, as one of that role is given them."""
    return [f"- {line.partition('] ')[2]}" for line in kept if role in line.partition("]")[0]]


def told(given: Sequence[str]) -> str:
    return (
        "".join(f"{line}\n" for line in ("What earlier work on this project taught:", *given))
        if given
        else ""
    )


def brief(about: str, command: str, always: str) -> str:
    """`about` is the ticket as agents are told it, `always` the answers every agent may give."""
    return _LEARNER.format(about=about, file=FILE, command=command, words=WORDS, always=always)


def weigh(about: str, command: str, always: str) -> str:
    return _WEIGHER.format(about=about, command=command, always=always)


def check(about: str, added: Sequence[str], gone: Sequence[str], command: str, always: str) -> str:
    said = ("\n".join(lines) or "none" for lines in (added, gone))
    return _CHECKER.format(
        about=about, added=next(said), gone=next(said), file=FILE, command=command, always=always
    )
