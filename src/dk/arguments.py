"""The `dk` command: write tickets, run them, see where they are."""

from __future__ import annotations

import argparse
from pathlib import Path

TOLD = "--conversation"  # in the command the Principal is given for the conversation
NIGHT = ("audit", "document", "tickets")  # the parts of a night shift, each with its own times
# For whoever writes the script that ends with it: the Principal is told one line of this.
_TRIAGE = """\
Hand in what a test run outside dk found, as a script of the project does at night. Call
it only when something failed. FILE says what failed and how to see it fail, in any form,
not the whole output. Where the tests ran in a clone or another copy of the project, name
the project itself: `dk --project PATH triage FILE --commit HASH`. A ticket is proposed for
each fault no ticket covers; the user decides on it. It returns when the report has been
read, which can take as long as one job of an agent: give the script's timer that long.
Where `dk talk` or `dk run` is at work on the project, that reads it and this returns at once.
"""


def _address(written: str) -> str:
    """A server's address as it is kept: without a last stroke."""
    return written.rstrip("/")


def parser(audits: list[str], programs: list[str]) -> argparse.ArgumentParser:
    """`audits` are the kinds of audit there are, `programs` the agent programs known."""
    parser = argparse.ArgumentParser(prog="dk", description=__doc__)
    parser.add_argument("--project", type=Path, default=Path.cwd(), help="the project directory")
    parser.add_argument(
        TOLD, action="store_true", help="put there by `dk talk`: the user is present"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    add = commands.add_parser("add", help="write a new ticket")
    add.add_argument("title")
    add.add_argument("--spec", required=True, help="what is wanted and how to tell it is done")
    add.add_argument("--epic", default="", help="the epic it belongs to; every ticket has one")
    tests = add.add_mutually_exclusive_group()
    tests.add_argument(
        "--behaviour-tests",
        action="store_true",
        help="for a ticket that changes what a user of the product sees; so it is, unsaid",
    )
    tests.add_argument(
        "--no-behaviour-tests",
        action="store_true",
        help="for a ticket that changes nothing a user of the product can see",
    )
    add.add_argument(
        "--after",
        type=int,
        action="append",
        default=[],
        help="a ticket that must be merged before this one starts; may be repeated",
    )
    propose = commands.add_parser("propose", help="suggest a ticket; the user decides on it")
    propose.add_argument("title")
    propose.add_argument("--spec", required=True, help="what is wanted and why")
    propose.add_argument("--epic", default="", help="the larger piece of work this belongs to")
    move = commands.add_parser("move", help="put a proposed ticket in an epic, or take it out")
    move.add_argument("ticket", type=int)
    where = move.add_mutually_exclusive_group(required=True)
    where.add_argument("--epic", default="", help="the epic it joins")
    where.add_argument("--no-epic", action="store_true", help="it belongs to no epic")
    audit = commands.add_parser("audit", help="have the whole project audited; leaves a report")
    audit.add_argument("kind", choices=audits)
    audit.add_argument("part", nargs="?", default="", help="one of [components]; else all")
    audit.add_argument("--note", default="", help="what to look at in particular")
    document = commands.add_parser("document", help="have the documentation brought up to date")
    document.add_argument("--note", default="", help="what to write or correct in particular")
    for name, text in (
        ("night", "audit everything that changed, and go on with unfinished tickets"),
        ("run", "work on every unfinished ticket"),
        ("talk", "talk with the Principal while the work goes on"),
    ):
        command = commands.add_parser(name, help=text)
        command.add_argument("--no-tabs", action="store_true", help="do not open Herdr tabs")
        if name == "night":
            command.add_argument(
                "part", nargs="?", default="", choices=NIGHT, help="only this part of it; else all"
            )
            command.add_argument(
                "kinds", nargs="*", choices=audits, help="of `audit`: only these kinds of audit"
            )
            command.add_argument(
                "--at", default="", help='start it by itself, as a crontab line: "30 2 * * 6"'
            )
            command.add_argument("--off", action="store_true", help="no longer start it by itself")
            command.add_argument("--list", action="store_true", help="what starts by itself here")
    init = commands.add_parser("init", help="write a first devkit.toml and AGENTS.md")
    init.add_argument("--model", required=True, help="the model every agent starts with")
    init.add_argument("--program", default="pi", choices=programs, help="their program")
    init.add_argument(
        "--server", default="", type=_address, help="the server that will keep its tickets"
    )
    transfer = commands.add_parser("transfer", help="move the project's tickets to a server")
    transfer.add_argument("server", type=_address, help="the server's address")
    key = commands.add_parser("key", help="give this computer's key for a server; it is asked")
    key.add_argument("server", type=_address, help="the server's address")
    commands.add_parser("check", help="find what would stop the first ticket")
    status = commands.add_parser("status", help="list the tickets")
    status.add_argument("--watch", action="store_true", help="keep showing agents and tickets")
    show = commands.add_parser("show", help="one ticket and everything that happened to it")
    show.add_argument("ticket", type=int)
    told = "hand in a report from outside, as a night's tests"
    triage = commands.add_parser("triage", help=told, description=_TRIAGE)
    triage.add_argument("file", type=Path)
    triage.add_argument("--commit", required=True, help="the hash of the commit the tests ran on")
    seen = commands.add_parser("seen", help="note on a ticket that its fault was seen again")
    seen.add_argument("ticket", type=int)
    seen.add_argument("--note", default="", help="what the ticket does not say yet")
    quality = commands.add_parser("quality", help="what crapper and dryer find in its work")
    quality.add_argument("ticket", type=int)
    retry = commands.add_parser("retry", help="send a stopped ticket on again")
    retry.add_argument("ticket", type=int)
    retry.add_argument("--note", default="", help="an answer or instruction for the agent")
    retry.add_argument(
        "--no-behaviour-tests",
        action="store_true",
        help="go on to the coder: the ticket changes nothing a user of the product can see",
    )
    for name, text in (
        ("cancel", "give a ticket up and throw its work away"),
        ("pause", "leave a ticket and its work until `dk retry` sends it on"),
    ):
        commands.add_parser(name, help=text).add_argument("ticket", type=int)
    follow = commands.add_parser("follow", help="show a file of an agent's work, in colour")
    follow.add_argument("log", type=Path)
    epic = commands.add_parser("epic", help="say what an epic is for, or show it")
    epic.add_argument("name")
    epic.add_argument("--spec", default="", help="its goal, what it includes and what it excludes")
    commands.add_parser("close", help="mark an epic as complete").add_argument("epic")
    kept = commands.add_parser("lessons", help="show the lessons the project keeps")
    kept.add_argument("--remove", type=int, metavar="N", help="take out the one at this place")
    kept.add_argument("--given", type=int, metavar="TICKET", help="those its agents were given")
    commands.add_parser("reopen", help="open a closed epic again").add_argument("epic")
    edit = commands.add_parser("edit", help="rewrite a ticket nobody has worked on yet")
    edit.add_argument("ticket", type=int)
    edit.add_argument("--title", default="", help="its new title")
    edit.add_argument("--spec", default="", help="its new text; neither: in your editor")
    trust = commands.add_parser("trust", help="have an epic's behaviour tests go on unapproved")
    trust.add_argument("epic", nargs="?", default="", help="none: say which are trusted")
    trust.add_argument("--withdraw", action="store_true", help="they wait for you again")
    approve = commands.add_parser("approve", help="accept what waits for you")
    which = approve.add_mutually_exclusive_group(required=True)
    which.add_argument("ticket", type=int, nargs="?")
    which.add_argument("--epic", default="", help="every ticket of it that waits to be accepted")
    approve.add_argument(
        "--no-behaviour-tests", action="store_true", help="for a proposed ticket you accept"
    )
    reject = commands.add_parser("reject", help="send back what waits for you")
    reject.add_argument("ticket", type=int)
    reject.add_argument("--note", required=True, help="what must change")
    return parser
