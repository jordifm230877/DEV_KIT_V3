"""What the projects merged and what they spent, by day, for the page to add up by week, month
and year.

Both are read from the histories of the tickets, which go back to the first one: what an
agent did in a job is kept whole only since it was first sent here.
"""

from __future__ import annotations

from dk import documents, epics, lessons, triage
from dk.tickets import Ask

_MERGES_NOTHING = [epics.SUITE, lessons.DRAW, triage.REPORT]  # how the text of such work begins


def by_day(ask: Ask, zone: str) -> list[list[object]]:
    """Each day of a project, as the time zone of whoever reads has them, on which something
    was merged or spent: the day, the tickets merged, the tokens sent and those written."""
    days: dict[str, list[int]] = {}
    for day, merged in ask("merged", zone, _MERGES_NOTHING, documents.UP_TO_DATE):
        days[day] = [merged, 0, 0]
    for day, sent, written in ask("spent", zone):
        days[day] = [days.get(day, [0])[0], sent, written]
    return [[day, *days[day]] for day in sorted(days)]
