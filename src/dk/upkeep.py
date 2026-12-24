"""Work on the whole project rather than on one ticket: audits and documentation runs, asked
for by the user, by the close of an epic or by the night shift.

A composer: it reads the settings, the process and the project's history, and writes the
ticket list. It starts nothing.
"""

from __future__ import annotations

import re
import shlex
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

from dk import audits, config, documents, epics, learning, lessons, nightly, process, triage
from dk.tickets import Ticket, Tickets
from dk.workspace import Workspace

_AUDIT = re.compile(rf"(?:{'|'.join(map(str.capitalize, audits.AUDITS))}) audit(?: of .+)?")


def _staffed(project: Path, steps: tuple[process.Step, ...]) -> bool:
    """Whether the project has somebody for the work these steps begin with."""
    return steps[0].role in config.load(project).roles


def _needs(project: Path, steps: tuple[process.Step, ...]) -> None:
    if not _staffed(project, steps):
        raise config.ConfigError(f"no agent has the role '{steps[0].role}'")


def work(ticket: Ticket) -> tuple[process.Step, ...]:
    """The process a ticket goes through or, once it is over, went through: its step no
    longer says which then, but how it was written does."""
    if ticket.step not in (process.DONE, process.CANCELLED):
        return process.of(ticket.step)
    begins = {
        epics.SUITE: process.CLOSING,
        lessons.DRAW: process.LESSONS,
        triage.REPORT: process.TRIAGE,
    }
    own = [steps for beginning, steps in begins.items() if ticket.spec.startswith(beginning)]
    if not own and not ticket.epic:
        own = [process.DOCUMENT] * (ticket.title == documents.TITLE)
        own += [process.AUDIT] * bool(_AUDIT.fullmatch(ticket.title))
    return own[0] if own else process.PROCESS


def auditor(project: Path) -> None:
    """Refuse when the project has nobody to carry out an audit."""
    _needs(project, process.AUDIT)


def _unfinished(tickets: Tickets, title: str) -> list[int]:
    """The audits or documentation runs of this title that are still to end: those at a
    step of their own process. A ticket the user gave the same title is neither."""
    return [
        ticket.id
        for ticket in tickets.all()
        if ticket.title == title and process.of(ticket.step) is not process.PROCESS
    ]


def audit(kind: str, note: str, project: Path, tickets: Tickets, component: str = "") -> None:
    """Ask for an audit of the whole project, or of the one component named."""
    auditor(project)
    named = config.load(project).components
    if component and component not in named:
        raise LookupError(f"no component '{component}'; named: {', '.join(named) or 'none'}")
    title = _audit_title(kind, component)
    only = audits.only(component, named[component]) if component else ""
    spec = "\n".join(filter(None, (audits.AUDITS[kind], only, note)))
    number = tickets.add(title, spec, process.AUDIT[0].name, "", [])
    print(f"#{number} written; its report will be {audits.report(title)}")


def _audit_title(kind: str, component: str = "") -> str:
    return f"{kind.capitalize()} audit" + (f" of {component}" if component else "")


def document(note: str, project: Path, tickets: Tickets) -> None:
    """Ask for the documentation to be brought up to date; one such run at a time, for two
    would write the same files."""
    _needs(project, process.DOCUMENT)
    unfinished = _unfinished(tickets, documents.TITLE)
    if unfinished:
        raise LookupError(f"#{unfinished[0]} is still unfinished")
    _document(f"{documents.WANTED}\n{note}".strip(), tickets)


def _document(spec: str, tickets: Tickets) -> None:
    number = tickets.add(documents.TITLE, spec, process.DOCUMENT[0].name, "", [])
    print(f"#{number} written; it will write under {' and '.join(documents.FOLDERS)}")


def _may_document(project: Path, tickets: Tickets) -> bool:
    """Whether a documentation run nobody asked for may be written: somebody documents, and
    no run is unfinished, which is said."""
    if not _staffed(project, process.DOCUMENT):
        return False
    unfinished = _unfinished(tickets, documents.TITLE)
    if unfinished:
        print(f"{documents.TITLE}: #{unfinished[0]} is still unfinished")
    return not unfinished


def epic_closed(epic: str, project: Path, tickets: Tickets) -> None:
    """Have what a closed epic built documented, where somebody documents, and the lessons
    of what went wrong in it drawn, where somebody audits."""
    if _may_document(project, tickets):
        built = [
            f"#{ticket.id} {ticket.title}"
            for ticket in tickets.all()
            if ticket.epic == epic and ticket.step == process.DONE
        ]
        _document(documents.closed(epic, built), tickets)
    if process.LEARN.role in config.load(project).roles:
        _learn(epic, project, tickets)


def _due(tickets: Tickets) -> list[str]:
    """The lessons the project keeps that are old enough to weigh; none while a ticket
    weighs them, as four epics were once closed together."""
    ends = (process.DONE, process.CANCELLED)
    if any(lessons.WEIGH in one.spec and one.step not in ends for one in tickets.all()):
        return []
    kept = [(lesson, since) for lesson, since, _ in tickets.lessons()]
    given = set(tickets.given())
    weighed = {
        pair
        for one in tickets.all()
        if one.step == process.DONE
        for pair in lessons.counted(one.spec)
    }
    return lessons.due(kept, learning.merged(tickets), given, weighed)


def _learn(epic: str, project: Path, tickets: Tickets) -> None:
    """Write the ticket that draws an epic's lessons and weighs those old enough, unless
    nothing in it went wrong and no lesson is due."""
    title = lessons.title(epic)
    due = _due(tickets)
    troubled = [
        ticket.id
        for ticket in tickets.all()
        if ticket.epic == epic and any(map(lessons.TROUBLE.search, tickets.history(ticket.id)))
    ]
    if not troubled and not due:
        print(f"{title}: nothing was rejected, blocked or asked")
        return
    first = process.WEIGH if due else process.LEARN
    ends = (process.DONE, process.CANCELLED)  # four epics closed together added to the same
    ahead = [
        one.id
        for one in tickets.all()
        if process.of(one.step) is process.LESSONS and one.step not in ends
    ]
    number = tickets.add(title, lessons.wanted(epic, troubled, due), first.name, "", ahead)
    print(f"#{number} written; what it learns is kept with the tickets: dk lessons")


_PARTS = {"audit": process.AUDIT, "document": process.DOCUMENT}  # the work of a night's part


def night_staffed(project: Path, part: str) -> None:
    """Refuse a night shift, or the one `part` of it, where nobody does its work."""
    if part in ("", "audit"):
        auditor(project)
    if part == "document":
        _needs(project, process.DOCUMENT)


def nights_own(part: str) -> Callable[[Ticket], bool]:
    """Which tickets the night shift of this part carries out: its own work and no other;
    with no part, all."""
    apart = tuple(_PARTS.values())
    if part in _PARTS:
        return lambda ticket: process.of(ticket.step) is _PARTS[part]
    return lambda ticket: not part or process.of(ticket.step) not in apart


def reports(ticket: Ticket) -> bool:
    """Whether a ticket is the reading of a report handed in from outside."""
    return process.of(ticket.step) is process.TRIAGE


def hand_in(file: Path, commit: str, project: Path, tickets: Tickets) -> None:
    """Take in a report that something outside `dk` wrote on a commit of the project, for
    the Principal's agent to read. One on a commit whose report is held already is only
    noted: with nothing merged since, it tells the same."""
    role = config.PRINCIPAL
    if not any(agent.program for agent in config.load(project).with_role(role)):
        raise config.ConfigError(f"no agent of the role '{role}' has a program to read it")
    if not triage.named(commit):
        raise LookupError("--commit takes the commit by its hash, 7 to 40 of its characters")
    if not file.is_file():
        raise LookupError(f"no file {file}")
    text = file.read_text(errors="replace").replace("\0", "").strip()  # no NUL is kept or sent
    if not text:
        raise LookupError(f"{file} is empty")
    title, given_up = triage.title(commit), process.CANCELLED
    held = [
        one.id
        for one in tickets.all()
        if one.title == title and triage.on(one.spec) and one.step != given_up
    ]
    if held:
        tickets.record(held[0], triage.AGAIN)
        print(f"#{held[0]} already holds a report on {commit[:12]}: nothing more is read")
        return
    number = tickets.add(title, triage.wanted(commit, text), process.TRIAGE[0].name, "", [])
    print(f"#{number} written; a ticket will be proposed for what it tells that is new")


def timed(project: Path, part: str, kinds: Sequence[str], at: str, off: bool) -> None:
    """Set, take away or list what starts the night shift by itself; nothing is started now."""
    starts = nightly.starts(project)
    words = [*filter(None, [part]), *kinds]  # each start is told apart by its words
    named = f"the night shift{part and f' ({" ".join(words)})'}"
    if at:
        night_staffed(project, part)
        night = [sys.executable, "-m", "dk", "--project", str(project), "night"]
        nightly.start(project, "-".join(words), at, [*night, *words])
        ends = shlex.join(["dk", "night", *words, "--off"])
        print(f'{named} will start by itself at "{at}"; `{ends}` ends that')
    elif off:
        for one in ["-".join(words)] if part else starts:
            nightly.stop(project, one)
        print(f"{named} no longer starts by itself")
    else:
        lines = [f"{one.replace('-', ' ') or 'all':<9} {at}" for one, at in starts.items()]
        print("\n".join(lines) or "nothing starts by itself on this computer")


def night(
    project: Path,
    tickets: Tickets,
    workspace: Workspace,
    part: str = "",
    kinds: Sequence[str] = (),
) -> None:
    """Write what the night shift, or the one `part` of it, has to do: the audits, of
    these `kinds` or of all, then a documentation run where one is due."""
    night_staffed(project, part)
    if part in ("", "audit"):
        _nightly_audits(project, tickets, workspace, kinds or tuple(audits.AUDITS))
    if part in ("", "document"):
        _nightly_documentation(project, tickets, workspace)


def _nightly_audits(
    project: Path, tickets: Tickets, workspace: Workspace, kinds: Sequence[str]
) -> None:
    """An audit of each of these kinds, except one still unfinished or one whose last report the
    project has not changed since.

    Where the project names components, each is audited apart, and the whole only if the
    project asks for it."""
    settings = config.load(project)
    parts = settings.components
    whole = [""] if settings.audit_whole_at_night or not parts else []
    for kind, part in ((kind, part) for kind in kinds for part in (*parts, *whole)):
        title = _audit_title(kind, part)
        unfinished = _unfinished(tickets, title)
        if unfinished:
            print(f"{title}: #{unfinished[0]} is still unfinished")
        elif not workspace.changed_since(
            audits.report(title, audits.EVERY_DAY), within=parts.get(part, ())
        ):
            print(f"{title}: nothing changed since its last report")
        else:
            audit(kind, "", project, tickets, part)


def _seen(tickets: Tickets) -> str:
    """The commit at which the last documentation run found nothing to change, if it did."""
    runs = [ticket.id for ticket in tickets.all() if ticket.title == documents.TITLE]
    said = " ".join(tickets.history(max(runs))) if runs else ""
    return said.partition(f"{documents.UP_TO_DATE} at ")[2].partition(" ")[0]


def _nightly_documentation(project: Path, tickets: Tickets, workspace: Workspace) -> None:
    """A documentation run when the project, apart from its `docs`, changed since the last
    was written."""
    written = [f"{folder}/**" for folder in documents.FOLDERS]
    if not _may_document(project, tickets):
        return
    if not workspace.changed_since(*written, apart="docs", seen=_seen(tickets)):
        print(f"{documents.TITLE}: nothing changed since it was looked over")
    else:
        _document(documents.WANTED, tickets)
