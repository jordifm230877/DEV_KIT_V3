"""Which of many lessons a ticket is given: those a small model says apply to what it asks
(an Ollama on the user's network, or OpenAI's Decisions API where this computer has a key
for it), or the nearest by the words they share where none answers."""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from urllib.request import Request, urlopen

_WAIT = 30  # seconds: its first answer after a rest loads the model; later ones take two
_MOST = 3000  # characters of a ticket the model is shown: its window is small
_ASKED = """\
A software team keeps lessons from past mistakes. Below is a new ticket and the numbered
lessons. Name the {most} lessons most likely to prevent a mistake on THIS ticket, most
relevant first, and say of each whether it applies: true if this ticket does or changes
what the lesson is about, or the lesson is a general rule for any ticket of this kind;
false if it is about a part of the product or a kind of work this ticket does not touch.

TICKET: {ticket}

LESSONS:
{lessons}"""

_LIKELY = 0.5  # how likely a lesson must be to apply, for the Decisions API to have chosen it
_APPLIES = """\
A software team keeps lessons from past mistakes. The input is a new ticket. This lesson
applies to it: the ticket does or changes what the lesson is about, or the lesson is a
general rule for any ticket of this kind. It does not apply if it is about a part of the
product or a kind of work this ticket does not touch.

LESSON: {lesson}"""


def _words(text: str) -> set[str]:
    return {word for word in re.findall(r"[a-z]+", text.lower()) if len(word) > 3}


def _decided(
    ticket: str, lessons: Sequence[str], model: str, address: str, key: str
) -> list[str] | None:
    """The lessons the Decisions API at `address` finds likely to apply, likeliest first;
    None where it does not answer or does not answer for each lesson."""
    questions = [
        {"type": "predicate", "instructions": _APPLIES.format(lesson=lesson[2:])}
        for lesson in lessons
    ]
    body = {"model": model, "input": ticket, "questions": questions}
    headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
    try:
        sent = Request(f"{address}/v1/decisions", json.dumps(body).encode(), headers)
        with urlopen(sent, timeout=_WAIT) as answer:
            answers = json.load(answer)["answers"]
        pairs = zip(answers, lessons, strict=True)  # an answer short is an answer unread
        found = [(one.get("probability", 0), lesson) for one, lesson in pairs]
    except OSError, ValueError, LookupError, TypeError, AttributeError:
        return None
    likely = sorted((each for each in found if each[0] >= _LIKELY), key=lambda each: -each[0])
    return [lesson for _, lesson in likely]


def _said(
    ticket: str, lessons: Sequence[str], most: int, model: str, address: str, key: str = ""
) -> list[str] | None:
    """The lessons the model at `address` says apply, nearest first; None where it does not
    answer or says nothing that can be read. With a `key` it is OpenAI's Decisions API that
    is asked there, else an Ollama."""
    if key:
        return _decided(ticket, lessons, model, address, key)
    one = {
        "type": "object",
        "properties": {
            "lesson": {"enum": [*range(1, len(lessons) + 1)]},
            "applies": {"type": "boolean"},
        },
        "required": ["lesson", "applies"],
    }
    numbers = {"type": "array", "items": one, "maxItems": most}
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
        named = [each["lesson"] for each in said if each["applies"]]
        return [lessons[place - 1] for place in named if 0 < place <= len(lessons)]
    except OSError, ValueError, LookupError, TypeError:
        return None


def nearest(
    ticket: str,
    lessons: Sequence[str],
    most: int,
    model: tuple[str, str] = ("", ""),
    key: str = "",
) -> list[str]:
    """The lessons to give, in their order: all while they are few, or those the `model`
    (its name, and where it answers; `key` is this computer's for that address, if it has
    one) says apply, fewer than may be given or none.
    Where it does not answer, those that share with the ticket the largest part of their
    words."""
    if len(lessons) <= most:
        return list(lessons)
    asked = _words(ticket)

    def shared(lesson: str) -> float:
        own = _words(lesson)
        return len(asked & own) / (len(own) or 1)

    named = _said(ticket, lessons, most, *model, key)
    chosen = (sorted(lessons, key=shared, reverse=True) if named is None else named)[:most]
    return [lesson for lesson in lessons if lesson in chosen]
