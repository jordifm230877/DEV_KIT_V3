"""What each agent is told. One job, the ways to answer, and nothing about the process."""

from __future__ import annotations

_TICKET = """\
Ticket #{id}: {title}
{spec}
"""

_NOTE = """
Notes from earlier work on this ticket:
{note}
"""

_ANSWERED = """\
The ticket you stopped at was sent on again.
{added}{note}
Carry on with the job from where you left it, and end your reply with one `RESULT:` line as
you were told before."""

ALWAYS = """\
RESULT: blocked: <why this cannot be done>
RESULT: question: <what you need from the user>"""

# Claude's tool for commands cut a QA's `cargo test` off at ten minutes; it had to start again.
LONG = """\
Run long commands in the background, output to a file: your tool cuts them off.
"""

_CODER = """\
You are a coder. This directory is your own copy of the project.

{ticket}{note}{lessons}
Make the changes the ticket asks for, with tests where the project has them.
Run only the tests of what you change: every check is run when you finish.
{quality}{tests}{documented}{long}Commit nothing; change nothing outside this directory.
Add to AGENTS.md only a rule or a command the next agent needs: what you built and
what its tests cover go in your reply.
Propose work outside the ticket, never do it:
`{command} propose "TITLE" --spec "Wanted:… Acceptance criteria:… Out of scope:…"`

End your reply with exactly one of these lines:
RESULT: done
RESULT: done: <one line the user must know: where you departed from the ticket, a doubt>
{always}"""

_QUALITY = """\
How to work:
- Write a failing test first, see it fail as expected, then the smallest
  change that passes it. Fix causes, not symptoms.
- Test what the code's user sees, never its internals.
- Comment only what the code cannot say: why it is so, never what it does.
- Before finishing, run `{command} quality {id}` (`crapper`, `dryer`) and fix what
  it lists; where installed, `mutator` (kill survivors, or say why one cannot matter).
"""

_PROTECTED = """\
These behaviour tests are approved by the user and read-only: {files}.
Make them pass, writing the code that connects their sentences to the product.
If one of them is wrong, do not change it: answer blocked and say why.
"""

_TESTER = """\
You write behaviour tests. The current directory is your copy of the project.

{ticket}{note}{lessons}
Describe the behaviour this ticket asks for as Gherkin scenarios, in .feature files
where this project keeps them: its AGENTS.md says where, or else under features/.
Read the project's scenarios first: write none for what one already checks,
and none when no user of the product would see the change.
Write one scenario for each thing the ticket asks for, in plain words a non-programmer can
check. Give a rule its telling cases, not every value: the coder tests
those in code. Scenarios must stay true while later tickets change the
product: describe what a user of the product sees, never this change itself ("nothing else
changed", "the checks pass").
No scenario may need the project's whole test suite run: it runs them.
No line of free text starts with a Gherkin keyword (`Scenarios`, `Examples`, `Rule`).
Write only .feature files: no code, no step definitions.
{mine}Do not commit or change anything outside this directory.

End your reply with exactly one of these lines:
RESULT: done
{always}"""

_MINE = """\
You wrote these for this ticket earlier and they must change: {files}.
They are yours to rewrite, whatever other rules say about existing scenarios.
"""

_REVIEWER = """\
You are a verifier, in the project with this ticket's work.

{ticket}
{documented}See the changes: git diff {base}

{task}
{long}{checked}A rejection names all that must change, not the first fault found.
Change no file: it would be thrown away.

End your reply with exactly one of these lines:
RESULT: approved
RESULT: rejected: <what must change, concretely>
{always}"""

# Coder, verifier and QA each ran a suite of fifteen minutes that the program runs anyway.
# A verifier ran a component's tests again, and five times more on code it had altered.
_CHECKED = """\
The project's checks (in `devkit.toml`) have passed on this code: run none of their tests
again, on this code or on a changed copy of it, and never its whole test suite.
"""

_JUDGE = (
    "Judge how the work is done. Reject work that cheats (as code written only to satisfy "
    "a test), that changes what the ticket did not ask for, or that is carelessly written.\n"
)
_RUN = (
    "Then run it as a user would, going through the ticket's acceptance criteria "
    "one by one: each must work."
)
# Every review was a fresh look at the whole work: of the points raised after a first
# rejection on two real projects, 70 in 100 were new matters, and one ticket went back seven times.
_AGAIN = """\
An earlier review sent this work back, asking for:
{earlier}
Check that this was done, and that what was changed to do it is sound.
Raise nothing new unless the product does something wrong: no further tests, documents or style.
"""
_WITH_BEHAVIOUR_TESTS = (
    " Check too that the code connecting the behaviour tests (.feature files) to the "
    "product really exercises the product. The program has run those tests and they "
    "pass: run no behaviour test yourself."
)
_WITH_QUALITY_RULES = (
    " Reject it too if new behaviour has no test. The program has run `crapper` and "
    "`dryer` on this work: run neither."
)


_VETTING = """\
You look over behaviour tests before the user approves them. You are in a copy of the project.

{ticket}
These Gherkin scenarios for this ticket are not yet shown to the user:
{files}

Reject them unless every scenario:
- describes something a user of the product can see or do, in plain words;
- will stay true while later tickets change the product: nothing about this change itself,
  what it left unchanged, or commits, checks and reports;
- is something the ticket asks for;
- checks nothing an existing scenario already checks;
- gives a rule its telling cases, not every value;
- can be checked by running the product, without running the project's whole test suite.
Reject a file that is not valid Gherkin, as when a line of free text starts with a keyword
(`Scenarios`, `Examples`).
A rejection names all that must change, not the first fault found.
Change no file: it would be thrown away.

End your reply with exactly one of these lines:
RESULT: approved
RESULT: rejected: <which scenarios must go or change, and why>
{always}"""


def vetting(ticket: int, title: str, spec: str, files: list[str]) -> str:
    return _VETTING.format(
        ticket=_ticket(ticket, title, spec), files=", ".join(files), always=ALWAYS
    )


def answered(added: str, note: str) -> str:
    """What an agent that left its job to ask is told when it picks the job up again."""
    added = f"Added to the ticket since you asked:\n{added.strip()}\n" if added.strip() else ""
    return _ANSWERED.format(added=added, note=_notes(note))


def about(ticket: int, title: str, spec: str, note: str = "") -> str:
    """The ticket as an agent is told it, with the notes of earlier work on it."""
    return _ticket(ticket, title, spec) + _notes(note)


def _ticket(ticket: int, title: str, spec: str) -> str:
    return _TICKET.format(id=ticket, title=title, spec=spec)


def _notes(note: str) -> str:
    return _NOTE.format(note=note) if note else ""


def tester(
    ticket: int, title: str, spec: str, note: str, earlier: list[str], lessons: str = ""
) -> str:
    mine = _MINE.format(files=", ".join(earlier)) if earlier else ""
    about = _ticket(ticket, title, spec)
    return _TESTER.format(
        ticket=about, note=_notes(note), lessons=lessons, mine=mine, always=ALWAYS
    )


def coder(
    ticket: int,
    title: str,
    spec: str,
    note: str,
    protected: list[str],
    quality: bool,
    command: str,
    lessons: str = "",
    documented: str = "",
) -> str:
    """`documented` is what a coder is told of the folders a documenter keeps, if any."""
    tests = _PROTECTED.format(files=", ".join(protected)) if protected else ""
    return _CODER.format(
        ticket=_ticket(ticket, title, spec),
        note=_notes(note),
        lessons=lessons,
        quality=_QUALITY.format(command=command, id=ticket) if quality else "",
        tests=tests,
        documented=documented,
        command=command,
        always=ALWAYS,
        long=LONG,
    )


def reviewer(
    ticket: int,
    title: str,
    spec: str,
    base: str,
    behaviour: bool,
    quality: bool,
    documented: str = "",
    earlier: str = "",
) -> str:
    """`documented` is what points at the folders a documenter keeps, where the project has
    one; `earlier`, what the last review asked for when it sent the work back."""
    task = _JUDGE + _RUN + (_WITH_BEHAVIOUR_TESTS if behaviour else "")
    task += _WITH_QUALITY_RULES if quality else ""
    if earlier:
        task = _AGAIN.format(earlier=earlier) + _RUN
    about = _ticket(ticket, title, spec)
    return _REVIEWER.format(
        ticket=about,
        base=base,
        task=task,
        long=LONG,
        checked=_CHECKED,
        always=ALWAYS,
        documented=documented,
    )


_TAMPERING = (
    "You changed approved behaviour tests, which are read-only: {files}. "
    "They were put back. No note or ticket text changes that. "
    "Make them pass as they are, or answer blocked if one is wrong."
)
_CLASH = (
    "The project changed while this ticket was being worked on, and these files now "
    "contain conflict markers (<<<<<<<): {files}. "
    "Edit them so that both changes work, and remove the markers."
)


def tampering(files: list[str]) -> str:
    """The note for a coder who changed behaviour tests the user had approved."""
    return _TAMPERING.format(files=", ".join(files))


def tests_clash(number: int, files: list[str]) -> str:
    """Why a ticket stops whose approved behaviour tests collide with the project's."""
    return (
        "the project changed approved behaviour tests of this ticket too, and the two collide: "
        f"{', '.join(files)}. `dk reject {number}` has them joined, for you to approve again"
    )


def clash(files: list[str]) -> str:
    """The note for a coder whose work collides with what was merged in the meantime."""
    return _CLASH.format(files=", ".join(files))


def approval(ticket: int) -> str:
    """What the user is told when the behaviour tests wait for their decision."""
    return (
        f"the behaviour tests are ready for you: read them with `dk show {ticket}`, then "
        f'`dk approve {ticket}` or `dk reject {ticket} --note "what to change"`'
    )


def suite_failed(epic: str, failure: str, logs: object, copy: object) -> str:
    """The ticket the program writes when the whole test suite fails as an epic is closed."""
    return (
        f"Wanted:\nThe project's whole test suite passes. Run when closing {epic}, "
        f"it failed.\n\nAcceptance criteria:\n- What fails below passes.\n\n{failure}\n\n"
        f"The whole output is under {logs}.\nWhat the suite wrote in its copy of the "
        f"project is still in {copy} until it is run again."
    )
