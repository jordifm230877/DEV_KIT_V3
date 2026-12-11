"""Which of many lessons a ticket is given: the nearest to what it asks."""

from __future__ import annotations

import re
from collections.abc import Sequence


def _words(text: str) -> set[str]:
    return {word for word in re.findall(r"[a-z]+", text.lower()) if len(word) > 3}


def nearest(ticket: str, lessons: Sequence[str], most: int) -> list[str]:
    """As many lessons as may be given, in their order: all, or those that share with the
    ticket the largest part of their words."""
    asked = _words(ticket)

    def shared(lesson: str) -> float:
        own = _words(lesson)
        return len(asked & own) / (len(own) or 1)

    chosen = sorted(lessons, key=shared, reverse=True)[:most]
    return [lesson for lesson in lessons if lesson in chosen]
