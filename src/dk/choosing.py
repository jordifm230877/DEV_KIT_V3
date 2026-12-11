"""Which of many lessons a ticket is given: the nearest to what it asks, as a small model
on the user's network says, or by the words they share where none answers."""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from urllib.request import Request, urlopen

_WAIT = 30  # seconds: its first answer after a rest loads the model; later ones take two
_MOST = 3000  # characters of a ticket the model is shown: its window is small
_ASKED = """\
A software team keeps lessons from past mistakes. Below is a new ticket and the numbered
lessons. Choose the lessons most likely to prevent a mistake on THIS ticket.
Answer with the numbers of the {most} most relevant lessons, most relevant first:
{most} different numbers, none twice.

TICKET: {ticket}

LESSONS:
{lessons}"""


def _words(text: str) -> set[str]:
    return {word for word in re.findall(r"[a-z]+", text.lower()) if len(word) > 3}


def _said(ticket: str, lessons: Sequence[str], most: int, model: str, address: str) -> list[str]:
    """The lessons the model at an Ollama's `address` names, nearest first; none where it
    does not answer or says nothing that can be read."""
    numbers = {"type": "array", "items": {"enum": [*range(1, len(lessons) + 1)]}}
    listed = "\n".join(f"{place}. {lesson[2:]}" for place, lesson in enumerate(lessons, 1))
    asked = _ASKED.format(most=most, ticket=ticket[:_MOST], lessons=listed)
    body = {
        "model": model,
        "messages": [{"role": "user", "content": asked}],
        "stream": False,
        "think": False,
        "format": {"type": "object", "properties": {"lessons": numbers}, "required": ["lessons"]},
        "options": {"temperature": 0, "num_ctx": 8192},
    }
    try:  # no address is one that does not answer
        sent = Request(f"{address}/api/chat", json.dumps(body).encode())
        with urlopen(sent, timeout=_WAIT) as answer:
            said = json.loads(json.load(answer)["message"]["content"])["lessons"]
        return [lessons[place - 1] for place in said if 0 < place <= len(lessons)]
    except OSError, ValueError, LookupError, TypeError:
        return []


def nearest(
    ticket: str, lessons: Sequence[str], most: int, model: tuple[str, str] = ("", "")
) -> list[str]:
    """As many lessons as may be given, in their order: all, or those the `model` (its
    name, and where its Ollama answers) names. What it leaves short is filled with those
    that share with the ticket the largest part of their words."""
    if len(lessons) <= most:
        return list(lessons)
    asked = _words(ticket)

    def shared(lesson: str) -> float:
        own = _words(lesson)
        return len(asked & own) / (len(own) or 1)

    named = _said(ticket, lessons, most, *model)
    chosen = [*dict.fromkeys([*named, *sorted(lessons, key=shared, reverse=True)])][:most]
    return [lesson for lesson in lessons if lesson in chosen]
