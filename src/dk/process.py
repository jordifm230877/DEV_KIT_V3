"""The development process as a list of steps, and the rules for moving along it.

Pure: no files, no programs, no clock. Changing the process means changing `PROCESS`.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Literal

DONE = "done"
CANCELLED = "cancelled"  # the user no longer wants the ticket
PAUSED = "paused by the user"  # the note of a ticket left for later, before what it held
PROPOSED = "proposed"  # an agent suggests the ticket; nothing happens until the user accepts
PULL = "waits for its pull request"  # the note of a ticket sent to be merged, before where
CHANGED = "approved with the user's own changes"  # the note until the ticket's copy has them


@dataclass(frozen=True)
class Step:
    """`work` produces something, `review` judges it, `user` waits for the user's decision;
    the rest are done by the program."""

    name: str
    kind: Literal["work", "review", "user", "checks", "merge", "suite", "store"]
    role: str = ""
    required: bool = False  # a step whose role nobody has is skipped, unless required
    behaviour: bool = False  # about behaviour tests; skipped for a ticket that takes none


PROCESS: tuple[Step, ...] = (
    Step("specify", "work", "tester", behaviour=True),
    Step("vet", "review", "verifier", behaviour=True),
    Step("approve", "user", "tester", behaviour=True),
    Step("code", "work", "coder", required=True),
    Step("check", "checks"),
    Step("verify", "review", "verifier"),
    Step("merge", "merge"),
)
# An audit is carried like a ticket: an auditor writes a report, which joins the project.
AUDIT: tuple[Step, ...] = (
    Step("audit", "work", "auditor", required=True),
    Step("report", "merge"),
)
# So is bringing the documentation up to date: a documenter writes it and goes over what
# it wrote, and it joins too.
DOCUMENT: tuple[Step, ...] = (
    Step("document", "work", "documenter", required=True),
    Step("correct", "work", "documenter", required=True),
    Step("publish", "merge"),
)
# So is drawing the lessons of a closed epic: an auditor writes them, a verifier checks them,
# and they are kept with the ticket list, not in the project.
# Before, where lessons are old enough, a verifier weighs whether each has helped.
WEIGH = Step("weigh", "review", "verifier")
LEARN = Step("learn", "work", "auditor", required=True)
LESSONS: tuple[Step, ...] = (
    WEIGH,
    LEARN,
    Step("confirm", "review", "verifier"),
    Step("keep", "store"),
)


# So is closing an epic: the project's whole test suite is run, and the epic closes if it
# passes. What fails becomes a ticket, and the suite waits for it.
CLOSING: tuple[Step, ...] = (Step("suite", "suite"),)
# So is reading a report handed in from outside: the Principal's agent proposes a ticket for
# what it tells that is new, and nothing joins the project.
TRIAGE: tuple[Step, ...] = (Step("triage", "work", "principal", required=True),)


def of(step: str) -> tuple[Step, ...]:
    """The process that a ticket at this step is going through."""
    apart = (
        one
        for one in (AUDIT, DOCUMENT, LESSONS, CLOSING, TRIAGE)
        if step in [known.name for known in one]
    )
    return next(apart, PROCESS)


def whole(step: str) -> bool:
    """Whether a ticket at this step is work on the whole project, which writes what any
    other such work may write: an audit, a documentation run, the lessons of an epic."""
    return of(step) in (AUDIT, DOCUMENT, LESSONS)


@dataclass(frozen=True)
class Passed:
    """The step is complete; the ticket moves on."""


@dataclass(frozen=True)
class Skipped(Passed):
    """Nobody is there to do the step; the ticket moves on without it."""


@dataclass(frozen=True)
class Failed:
    """The work is not good enough; it goes back to whoever produced it."""

    reason: str


@dataclass(frozen=True)
class Lost:
    """The step produced nothing usable; the same step is done again."""

    reason: str


@dataclass(frozen=True)
class Stopped:
    """Only the user can decide what happens next."""

    reason: str


@dataclass(frozen=True)
class Waiting:
    """The step cannot end until something else has: other tickets, when it is done again
    then, or what goes on elsewhere, when it is looked at again `after` seconds. A reason
    is what is new for the ticket's history; "" when it waits as it did."""

    reason: str
    after: float = 0


Outcome = Passed | Failed | Lost | Stopped | Waiting


@dataclass(frozen=True)
class Position:
    """Where a ticket is: a step name, `DONE` or `CANCELLED`, the failed attempts so far, and a note
    for whoever takes the step next. A stopped ticket waits at its step for the user."""

    step: str
    attempts: int = 0
    note: str = ""
    stopped: bool = False

    @property
    def final(self) -> bool:
        return self.stopped or self.step in (DONE, CANCELLED, PROPOSED)


def start(process: Sequence[Step]) -> Position:
    """Where a new ticket begins."""
    return Position(process[0].name)


def stands(step: Step, outcome: Outcome) -> bool:
    """Whether what a step did is done, also when the run is cut short: a merge went through."""
    return step.kind == "merge" and isinstance(outcome, Passed)


def _rework(process: Sequence[Step], step: str) -> str:
    """The nearest step, at or before `step`, where work is produced."""
    names = [candidate.name for candidate in process]
    earlier = process[: names.index(step) + 1]
    return [candidate.name for candidate in earlier if candidate.kind == "work"][-1]


def advance(
    process: Sequence[Step], position: Position, outcome: Outcome, max_attempts: int
) -> Position:
    """Where the ticket goes after the step at `position` ended with `outcome`."""
    if isinstance(outcome, Stopped):
        return replace(position, note=outcome.reason, stopped=True)
    if isinstance(outcome, Waiting):
        return replace(position, note=outcome.reason or position.note)
    if isinstance(outcome, Passed):
        names = [step.name for step in process]
        following = names.index(position.step) + 1
        return Position(names[following] if following < len(names) else DONE, position.attempts)
    attempts = position.attempts + 1
    spent = attempts >= max_attempts
    if isinstance(outcome, Lost):
        note = outcome.reason if spent else position.note
        return Position(position.step, attempts, note, spent)
    return Position(_rework(process, position.step), attempts, outcome.reason, spent)


def unapproved(step: str) -> bool:
    """Whether a ticket at this step has yet to get behaviour tests the user approved."""
    names = [one.name for one in PROCESS]
    return step in names and any(one.behaviour for one in PROCESS[names.index(step) :])


def due(step: str, behaviour: bool) -> str:
    """The step that is really next for a ticket at this one: those about behaviour tests are
    passed over for a ticket that takes none (`behaviour` false)."""
    names = [one.name for one in PROCESS]
    ahead = PROCESS[names.index(step) :] if step in names else ()
    return next((one.name for one in ahead if behaviour or not one.behaviour), step)


def untouched(position: Position, worker: str) -> bool:
    """Whether nobody has worked on the ticket yet: an agent proposed it, or it has not
    started, paused or not. What it asks for can still be rewritten."""
    waits = not position.stopped or position.note == PAUSED  # else an agent stopped it
    fresh = position.step == PROCESS[0].name and waits and not (position.attempts or worker)
    return position.step == PROPOSED or fresh


def undecided(position: Position) -> bool:
    """Whether what the ticket asks for still waits for the user's word: an agent proposed it,
    or its behaviour tests wait for their approval."""
    return position.step == PROPOSED or waiting(PROCESS, position)


def retry(position: Position) -> Position:
    """The user sends a stopped ticket on again, with a fresh set of attempts."""
    return Position(position.step, 0, position.note.removeprefix(PAUSED).strip())


def held_by(follows: Sequence[int], steps: Mapping[int, str]) -> list[int]:
    """Which of the tickets this one follows still hold it back; `steps` says where every
    ticket is. A merged ticket no longer does, nor one that was given up, nor one that is not
    there, as in a list whose move to a server was cut."""
    return [number for number in follows if steps.get(number, DONE) not in (DONE, CANCELLED)]


def preparing(step: str, roles: Collection[str], behaviour: bool = True) -> bool:
    """Whether work from this step ends with the user's decision before anything is built;
    `roles` are those somebody has, for a step whose role nobody has is skipped, and so
    are the steps about behaviour tests for a ticket that takes none (`behaviour` false)."""
    names = [one.name for one in PROCESS]
    ahead = PROCESS[names.index(step) :] if step in names else ()
    asked = [one for one in ahead if one.role in roles and (behaviour or not one.behaviour)]
    decisive = (one for one in ahead if one.required or (one.kind == "user" and one in asked))
    return any(one.kind == "user" for one in [*decisive][:1])


def building(step: str, roles: Collection[str], behaviour: bool = True) -> bool:
    """Whether a ticket at this step takes up a coder. An audit does not: counted as one, it
    kept every approved ticket waiting for as long as it lasted."""
    return of(step) is PROCESS and not preparing(step, roles, behaviour)


def cancel(position: Position) -> Position:
    """The ticket is given up, wherever it was; finished work stays finished."""
    if position.step in (DONE, CANCELLED):
        raise LookupError(f"is already {position.step}")
    return Position(CANCELLED, position.attempts)


def pause(position: Position) -> Position:
    """The user has the ticket left where it is, with its work, until it is sent on."""
    if position.final:
        raise LookupError(f"is already {'stopped' if position.stopped else position.step}")
    return replace(position, note=f"{PAUSED}\n{position.note}".strip(), stopped=True)


def waiting(process: Sequence[Step], position: Position) -> bool:
    """Whether the ticket waits for the user's own decision: one they paused there has it, and
    waits only to be sent on."""
    kinds = {step.name: step.kind for step in process}
    asked = position.stopped and not position.note.startswith(PAUSED)
    return asked and kinds.get(position.step) == "user"


def approve(process: Sequence[Step], position: Position) -> Position:
    """The user accepts what waits for them; the ticket moves on."""
    return advance(process, replace(position, stopped=False), Passed(), 1)


def send_back(process: Sequence[Step], position: Position) -> Position:
    """The user returns what they were asked to approve, or approved earlier and now find
    wrong, to whoever wrote it. It is the user's choice, not a failed attempt."""
    names = [step.name for step in process]
    asked = [step.name for step in process[: names.index(position.step) + 1] if step.kind == "user"]
    return Position(_rework(process, (asked or [position.step])[-1]), position.attempts)
