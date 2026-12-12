"""The kinds of audit and what an auditor is told. Words only; it starts nothing."""

from __future__ import annotations

from datetime import date
from pathlib import Path

EVERY_DAY = "????-??-??"  # as the day of a report: the pattern of those of every day


def report(title: str, day: object = None) -> str:
    """Where in the project the report of an audit with this title is written, today's
    unless `day` says another."""
    return f"docs/audits/{day or date.today()}-{title.lower().replace(' ', '-')}.md"


SUITE = "suite"  # the kind of audit that is told how long the checks took
_AUDITOR = """\
You audit a project, in a throwaway copy: build, run and measure freely. Only your
report is kept.

{about}
{timed}{tools}Use the scanners and profilers this kind of project has, if installed; name those
missing; install nothing. Do not fix anything.
Write your report to {report}. For each finding give its severity (high, medium or low),
where, and the evidence (the command and what it showed).
Report what you observed, not what might be. Say what you found fine, and what you could not check.
Propose a ticket for the findings that matter most, two at most, or none; the user decides:
`{command} propose "TITLE" --spec "Wanted:… Acceptance criteria:… Out of scope:…"`
Ask for nothing that holds only on this computer: no limit in milliseconds, but what
grows with what.
{known}End the report with the tools you recommend, after looking on the web: what each is
for and how to install it. Name first, apart, those this audit lacked and what each would
have shown; only they go in the `[audit]` line of devkit.toml, `tools = [...]`, by command.

End your reply with exactly one of these lines:
RESULT: done
{always}"""

AUDITS = {
    "security": "Audit the security of this project: how secrets and credentials are handled, "
    "what is done with input from outside, how cryptography is used, permissions, "
    "dependencies with known vulnerabilities, and container images if it has any.",
    "performance": "Audit the performance of this project: find where the product is slow or "
    "wasteful. Measure: time its start and its main operations and profile where you can. "
    "Point at code only with a measurement or a plain reason behind it.",
    "tests": "Audit how well this project's tests protect it. Break the code on purpose, "
    "(mutation testing, with a tool for its language) and find "
    "the changes no test notices. Look too for behaviour with no test and tests "
    "that would pass whatever the code did. Then try the unusual and wrong: empty, "
    "huge or malformed input, limits, work that fails halfway, is cancelled or times out. "
    "Name each such case that has no test. Ask for the cheapest test that would notice: a "
    "unit test before a behaviour test, one case for each kind of input rather than each input.",
    "code": "Audit how this project's code could be smaller and simpler for the same "
    "behaviour: fewer classes, functions and lines. Look for code nothing uses, code written "
    "twice, what an earlier design left behind, and functions that do too much or work "
    "wastefully. Measure with a tool for its language (dead code, duplication, complexity). "
    "For a change of design, name a recent change in the Git history that the present one "
    "made hard. Propose nothing that only moves code about or is a matter of taste; say how "
    "much each proposal would take out.",
    SUITE: "Audit how long this project's tests take and how they could be quicker while "
    "protecting as much. Find the slowest with the test runner's own report. Look, in this "
    "order, for: surroundings set up again for every test that could be shared; cases tried "
    "through behaviour tests that a unit test would cover; tests so alike they could be one; "
    "slow tests run on every ticket that could wait for the close of an epic; and checks in "
    "devkit.toml that could name `paths` or a `component`, to run only when theirs changed. "
    "A test may go only with proof: break the code it guards and name the other test that "
    "then fails. Say what time each proposal would save.",
}


def only(component: str, paths: tuple[str, ...]) -> str:
    """What the auditor of one component is told besides the kind of audit."""
    return (
        f"Look only at the component '{component}' of this project: {', '.join(paths)}. What "
        "it shares with the others is left to the audit of the whole project."
    )


def brief(
    about: str,
    report: str,
    tools: tuple[str, ...],
    command: str,
    known: list[str],
    always: str,
    timed: str,
    logs: Path,
) -> str:
    """`about` is the ticket as agents are told it, `known` the titles of tickets already
    asked for or turned down, `always` the answers every agent may give, `timed` how long
    the project's checks took, told only to who audits that."""
    expected = f"The project expects these tools: {', '.join(tools)}.\n" if tools else ""
    known_text = f"Propose none of these again: {'; '.join(known)}.\n" if known else ""
    timings = ""
    if AUDITS[SUITE] in about:
        if timed:
            timings = f"What the checks took on the tickets, by name:\n{timed}\n"
        timings += (
            f"Check logs in `{logs}` (**/check-*.log) for 'test timing' rows. "
            "Compare elapsed_s and summed worker_s.\n"
        )
    return _AUDITOR.format(
        about=about,
        timed=timings,
        tools=expected,
        report=report,
        command=command,
        known=known_text,
        always=always,
    )
