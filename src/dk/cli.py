"""The `dk` command: write tickets, run them, see where they are."""

from __future__ import annotations

import argparse
import contextlib
import io
import os
import shlex
import sys
import threading
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import replace
from functools import partial
from pathlib import Path

from dk import (
    agents,
    arguments,
    audits,
    config,
    epics,
    forms,
    keeping,
    nightly,
    orders,
    preflight,
    principal,
    screen,
    upkeep,
    views,
    writing,
)
from dk.director import Director
from dk.jobs import PRINCIPAL
from dk.tickets import Tickets
from dk.workspace import Workspace

HOME = ".devkit"
_ANYWHERE = ("init", "check", "follow", "key")  # commands that need no project to be there yet


_NO_CHECKS = (
    "this project has no checks: nothing proves that a ticket's work is right; "
    "list them under [checks] in devkit.toml"
)


def _command(project: Path) -> str:
    """This program, as an agent types it: for the Principal's work and for proposals."""
    return shlex.join([sys.executable, "-m", "dk", "--project", str(project)])


def _director(project: Path, home: Path, tickets: Tickets, say: Callable[[str], None]) -> Director:
    herdr = os.environ.get("HERDR_BIN_PATH", "herdr")
    inside = "HERDR_WORKSPACE_ID" in os.environ
    notify = partial(screen.notify, herdr) if inside else (lambda title, body: None)
    workspace = keeping.workspace(project, home)
    logs = home / "logs"
    settings = config.load(project)
    if not settings.checks:  # a project begun from nothing had none: its tickets merged unproved
        say(_NO_CHECKS)

    def closed(epic: str) -> None:
        with contextlib.redirect_stdout(io.StringIO()) as printed:
            _closed(epic, project, tickets)
        say(printed.getvalue().strip())

    command = _command(project)
    return Director(settings, tickets, workspace, logs, say, notify, command=command, closed=closed)


@contextmanager
def _watching(project: Path, director: Director, no_tabs: bool) -> Iterator[None]:
    """While the work goes on: inside Herdr, a tab for the board and one for each agent's
    work; and for a project on a server, what its page shows of this computer."""
    inside = os.environ.get("HERDR_WORKSPACE_ID", "")
    dk = (sys.executable, "-m", "dk", "--project", str(project))
    follows = {name: (*dk, "follow", str(log)) for name, log in director.shown().items()}
    everything = {"status": (*dk, "status", "--watch"), **follows}
    watched = everything if inside and not no_tabs else {}
    logs = {agent.name: director.jobs.log(agent) for agent in director.config.agents}
    tabs = screen.tabs(os.environ.get("HERDR_BIN_PATH", "herdr"), inside, watched)
    with keeping.shown(project, logs), tabs:
        yield


def _talk(project: Path, home: Path, tickets: Tickets, no_tabs: bool) -> None:
    """Open the conversation with the Principal; the work goes on behind it until it ends."""
    progress = home / "logs" / "tickets.log"
    progress.parent.mkdir(parents=True, exist_ok=True)

    def say(line: str) -> None:
        with progress.open("a") as log:
            log.write(line + "\n")

    director = _director(project, home, tickets, say)
    principals = director.config.with_role(PRINCIPAL)
    if not principals:
        raise config.ConfigError(f"no agent has the role '{PRINCIPAL}'")
    agent = principals[0]
    argv = agent.command or agents.conversation(
        agent.program, agent.model, director.config.web, agent.reasoning
    )
    trouble: list[Exception] = []

    def work() -> None:
        if director.config.only_talks:
            return  # another computer carries the tickets out
        try:
            director.run(keep_going=True)
        except Exception as error:  # reported when the conversation ends, and read before
            trouble.append(error)
            what = f"{type(error).__name__}: {error}"
            say(f"the work stopped, leave the conversation and open it again: {what}")

    behind = threading.Thread(target=work)
    herdr = os.environ.get("HERDR_BIN_PATH", "herdr")
    mine = "" if no_tabs else os.environ.get("HERDR_TAB_ID", "")
    watching = _watching(project, director, no_tabs)
    with keeping.working(home, tickets), watching, screen.named(herdr, mine, "Principal"):
        behind.start()
        try:
            # What is set for the agent's program does not reach every command it runs: Codex
            # runs them in a helper that outlives conversations. The command itself says it.
            brief = principal.conversation(f"{director.command} {arguments.TOLD}")
            agents.converse(argv, brief, project, agent.name)
        finally:
            director.stop.set()
            behind.join()
    if trouble:
        raise trouble[0]


def _check(project: Path, home: Path) -> None:
    workspace = Workspace(project, home / "work")
    found = preflight.run(config.load(project), project, workspace, home / "logs", PRINCIPAL)
    for fine, what in found:
        print(f"{'ok      ' if fine else 'PROBLEM '} {what}")
    wrong = sum(not fine for fine, _ in found)
    if wrong:
        raise LookupError(f"{wrong} thing{'s' if wrong > 1 else ''} to fix before starting")


def _works(director: Director) -> None:
    """Refuse to carry tickets out on a computer that has nobody for it."""
    if director.config.only_talks:
        raise config.ConfigError(
            "this computer has the Principal alone for this project (.devkit/computer.toml): "
            "`dk talk` writes and answers here, and another computer carries the tickets out"
        )


def _run(args: argparse.Namespace, project: Path, home: Path, tickets: Tickets) -> None:
    director = _director(project, home, tickets, print)
    _works(director)
    with keeping.working(home, tickets), _watching(project, director, args.no_tabs):
        director.run()


def _nightly(args: argparse.Namespace, project: Path) -> None:
    """Set, take away or list what starts the night shift by itself; nothing is started now."""
    part, starts = args.part, nightly.starts(project)
    words = [*filter(None, [part]), *args.kinds]  # each start is told apart by its words
    named = f"the night shift{part and f' ({" ".join(words)})'}"
    if args.at:
        upkeep.night_staffed(project, part)
        night = [sys.executable, "-m", "dk", "--project", str(project), "night"]
        nightly.start(project, "-".join(words), args.at, [*night, *words])
        ends = shlex.join(["dk", "night", *words, "--off"])
        print(f'{named} will start by itself at "{args.at}"; `{ends}` ends that')
    elif args.off:
        for one in ["-".join(words)] if part else starts:
            nightly.stop(project, one)
        print(f"{named} no longer starts by itself")
    else:
        lines = [f"{one.replace('-', ' ') or 'all':<9} {at}" for one, at in starts.items()]
        print("\n".join(lines) or "nothing starts by itself on this computer")


def _night(args: argparse.Namespace, project: Path, home: Path, tickets: Tickets) -> None:
    if args.kinds and args.part != "audit":
        raise LookupError("kinds of audit are named only after `dk night audit`")
    if args.at or args.off or args.list:
        return _nightly(args, project)
    director = replace(_director(project, home, tickets, print), only=upkeep.nights_own(args.part))
    _works(director)
    with keeping.working(home, tickets, refuse=False, part=args.part) as taken:
        upkeep.night(project, tickets, director.workspace, args.part, args.kinds)
        if taken:
            print(f"{taken}; it will carry these out")
            return
        with _watching(project, director, args.no_tabs):
            director.run(to_the_merge=True)


def _closed(epic: str, project: Path, tickets: Tickets) -> None:
    tickets.close(epic)
    print(f"{epic} closed")
    upkeep.epic_closed(epic, project, tickets)


def _close(epic: str, project: Path, tickets: Tickets) -> None:
    """Close an epic: at once, or by a run of the whole test suite where the project has one."""
    suite = bool(config.load(project).suite)
    epics.close(tickets, epic, suite)
    if not suite:
        upkeep.epic_closed(epic, project, tickets)


def _trusted(project: Path) -> bool:
    """Whether the command comes from the user or the Principal, not another agent."""
    who = os.environ.get(agents.WHO, "")
    return not who or who in {agent.name for agent in config.load(project).with_role(PRINCIPAL)}


def _edit(args: argparse.Namespace, project: Path, tickets: Tickets) -> None:
    if not _trusted(project):
        raise LookupError("only the user or the Principal can edit a ticket")
    writing.edit(tickets, args.ticket, args.title, args.spec, forms.write)


def _known(project: Path, command: str) -> None:
    """Refuse a command given where no project is. Given by mistake in a folder of a network
    drive, one left a `.devkit` there and ended in a crash: database is locked."""
    marks = (config.FILE, ".git", HOME)
    if command not in _ANYWHERE and not any((project / mark).exists() for mark in marks):
        raise config.ConfigError(
            f"there is no project in {project}: go to the project's folder or name it with "
            "--project; `dk init` begins one"
        )


def _execute(args: argparse.Namespace) -> None:
    project: Path = args.project.resolve()
    _known(project, args.command)
    home = project / HOME
    home.mkdir(exist_ok=True)
    (home / ".gitignore").write_text("*\n")
    tickets = keeping.tickets(project, home)
    copies = Workspace(project, home / "work")
    commands: dict[str, Callable[[], None]] = {
        "add": lambda: writing.add(args, tickets),
        "propose": lambda: writing.propose(args, tickets),
        "move": lambda: writing.move(tickets, args.ticket, args.epic, _trusted(project)),
        "audit": lambda: upkeep.audit(args.kind, args.note, project, tickets, args.part),
        "document": lambda: upkeep.document(args.note, project, tickets),
        "night": lambda: _night(args, project, home, tickets),
        "check": lambda: _check(project, home),
        "init": lambda: keeping.init(project, tickets, args.model, args.program, args.server),
        "key": lambda: keeping.key(args.server),
        "transfer": lambda: keeping.transfer(project, home, args.server),
        "run": lambda: _run(args, project, home, tickets),
        "talk": lambda: _talk(project, home, tickets, args.no_tabs),
        "status": lambda: (
            views.watch(project, tickets)
            if args.watch
            else views.status(tickets.all(), tickets.closed(), tickets.trusted())
        ),
        "follow": lambda: views.follow(args.log),
        "show": lambda: views.show(tickets, copies, args.ticket),
        "quality": lambda: views.looked(copies, args.ticket),
        "retry": lambda: orders.retry(
            tickets, args.ticket, args.note, copies if args.no_behaviour_tests else None
        ),
        "cancel": lambda: orders.leave(tickets, args.ticket),
        "pause": lambda: orders.leave(tickets, args.ticket, pause=True),
        "epic": lambda: epics.describe(tickets, args.name, args.spec),
        "close": lambda: _close(args.epic, project, tickets),
        "reopen": lambda: epics.reopen(tickets, args.epic),
        "lessons": lambda: views.lessons(tickets, args.remove, args.given),
        "edit": lambda: _edit(args, project, tickets),
        "trust": lambda: epics.trust(tickets, args.epic, not args.withdraw),
        "approve": lambda: orders.approve(
            tickets, args.ticket, args.epic, not args.no_behaviour_tests, args.conversation
        ),
        "reject": lambda: orders.decide(
            tickets, args.ticket, False, args.note, told=args.conversation
        ),
    }
    commands[args.command]()


def main(argv: Sequence[str] | None = None) -> int:
    try:
        _execute(arguments.parser(list(audits.AUDITS), list(agents.PROGRAMS)).parse_args(argv))
    except (config.ConfigError, agents.UnknownProgram, LookupError, RuntimeError) as error:
        print(f"dk: {error}")
        return 1
    return 0
