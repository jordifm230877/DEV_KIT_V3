"""What the computers sent of a project for the page to show: its documents, the reports of
its audits and the last lines of an agent's work.
"""

from __future__ import annotations

import re
from typing import Any

from dk.audits import report
from dk.tickets import Ask

_REPORT = re.compile(report("(.+)", r"(\d{4}-\d\d-\d\d)"))  # an audit's report: its day, its kind


def _listed(ask: Ask) -> list[str]:
    return [path for path, _ in ask("documents")]


def documents(ask: Ask) -> dict[str, Any]:
    """The project's documents; the reports of the audits have their own page."""
    return {"files": [path for path in _listed(ask) if not _REPORT.fullmatch(path)]}


def audits(ask: Ask) -> dict[str, Any]:
    """The reports the audits left, by the day each was made, the latest day first."""
    days: dict[str, list[dict[str, str]]] = {}
    for path in _listed(ask):
        if found := _REPORT.fullmatch(path):
            name = found[2].replace("-", " ")
            days.setdefault(found[1], []).append({"path": path, "name": name})
    return {"days": [{"day": day, "reports": days[day]} for day in sorted(days, reverse=True)]}


def document(ask: Ask, path: str) -> dict[str, Any]:
    found = ask("read", path)
    if not found:
        raise LookupError(f"there is no document {path}")
    return {"path": path, "text": found[0][0]}


def work(ask: Ask, whose: str) -> dict[str, Any]:
    """The last lines of the work of an agent, given as COMPUTER/AGENT."""
    computer, _, agent = whose.partition("/")
    found = ask("worked", computer, agent)
    if not found:
        raise LookupError(f"{agent} of {computer} has sent no work")
    return {"computer": computer, "agent": agent, "lines": found[0][0]}
