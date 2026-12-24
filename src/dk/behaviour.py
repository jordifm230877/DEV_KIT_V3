"""The behaviour tests of a ticket: read-only once they are written, but for the user, who
changes them from the page while they wait for their approval.

What the user makes of them is kept with the ticket list, and the computer that has the
ticket's copy writes it there once they are approved or sent back. No Gherkin is read here:
the page sends all that a file is to say, and what was done to which scenario.

A composer: it writes the ticket list and the behaviour tests in a ticket's copy.
"""

from __future__ import annotations

from dataclasses import dataclass

from dk import process
from dk.tickets import Tickets
from dk.workspace import Workspace

TESTS = "*.feature"
WRITTEN, CHANGED, REMOVED, BACK = "written", "changed", "removed", "put back"
Marks = dict[str, dict[str, str]]  # by a scenario's name, what the user did to it
_TOLD = {
    WRITTEN: "I wrote the scenario “{name}” myself: keep it.",
    CHANGED: "I changed the scenario “{name}” myself: keep it so.",
    REMOVED: "I removed the scenario “{name}”: {why}",
}


@dataclass(frozen=True)
class Done:
    """What the user did to one scenario: what it was called, what it is called now and, of
    one they removed, why."""

    what: str
    title: str
    name: str
    why: str


@dataclass(frozen=True)
class Own:
    """What the user made of a ticket's behaviour tests, by file: all that each file they
    changed says now, "" when nothing is left of it, and its marks."""

    files: dict[str, str]
    marks: dict[str, Marks]


def own(tickets: Tickets, number: int) -> Own:
    _, made = tickets.tested(number)
    return Own(made.get("files", {}), made.get("marks", {}))


def texts(tickets: Tickets, number: int) -> dict[str, str]:
    """What each file of a ticket's behaviour tests says, as the user left it; without a
    server only the ticket's copy knows, and there is none here."""
    return tickets.tested(number)[0] | own(tickets, number).files


def _marked(marks: Marks, done: Done) -> Marks:
    """The marks of a file once this is done too. A scenario of the user's own stays that
    when they change it, and leaves nothing to tell when they take it out again."""
    left = dict(marks)
    mark = left.pop(done.title, {"did": "", "was": done.title, "why": ""})
    theirs = WRITTEN in (done.what, mark["did"])
    if theirs and done.what != REMOVED:
        left[done.name] = {"did": WRITTEN, "was": "", "why": ""}
    elif done.what == CHANGED:
        left[done.name] = {"did": CHANGED, "was": mark["was"], "why": ""}
    elif done.what == REMOVED and not theirs:
        if not done.why:
            raise LookupError("say why, so that no agent writes it again")
        left.setdefault(mark["was"], {"did": REMOVED, "was": mark["was"], "why": done.why})
    return left


def change(tickets: Tickets, number: int, file: str, was: str, text: str, done: Done) -> None:
    """The user has a file of behaviour tests that waits for their approval say `text`, made
    from what it said when they read it, `was`."""
    ticket = tickets.get(number)
    position = process.Position(ticket.step, ticket.attempts, ticket.note, ticket.stopped)
    if not process.waiting(process.PROCESS, position):
        raise LookupError(f"the behaviour tests of #{number} no longer change")
    if file not in ticket.protected:
        raise LookupError(f"#{number} has no behaviour test {file}")
    if done.what not in (WRITTEN, CHANGED, REMOVED, BACK) or not done.name:
        raise LookupError("say what was done, and to which scenario")
    if was != texts(tickets, number).get(file, ""):
        raise LookupError("these tests changed meanwhile: look at them, and save it again")
    now, (written, _) = own(tickets, number), tickets.tested(number)
    files, marks = (
        now.files | {file: text},
        now.marks | {file: _marked(now.marks.get(file, {}), done)},
    )
    if not marks[file] or text == written.get(file):  # as its test-writer left it
        del files[file], marks[file]
    tickets.retest(number, {"files": files, "marks": marks})
    why = f": {done.why}" if done.why else ""
    tickets.record(number, f"scenario {done.what} by the user: {done.name}{why}")
    print(f"scenario {done.what}")


def told(tickets: Tickets, number: int) -> list[str]:
    """What the user did to the ticket's behaviour tests, as they would tell the agents."""
    return [
        _TOLD[mark["did"]].format(name=name, why=mark["why"])
        for marks in own(tickets, number).marks.values()
        for name, mark in marks.items()
    ]


def keep(tickets: Tickets, workspace: Workspace, number: int) -> bool:
    """Have the behaviour tests in the ticket's copy be those its coder may not change and
    the user reads. Returns whether there is any."""
    tests = workspace.fingerprints(number, TESTS)
    tickets.protect(number, tests, {name: workspace.text(number, name) for name in tests})
    return bool(tests)


def take_in(tickets: Tickets, workspace: Workspace, number: int) -> bool:
    """Write the behaviour tests the user changed in the ticket's copy, as they left them:
    from then on they are the ticket's. Returns whether it is left with any."""
    left = own(tickets, number).files
    if not left:
        return True
    copy = workspace.prepare(number)
    for name, text in left.items():
        if text:
            (copy / name).write_text(text)
        else:
            (copy / name).unlink(missing_ok=True)  # gone already, if a run was cut right after
    workspace.save(number, "Behaviour tests as the user left them")
    return keep(tickets, workspace, number)
