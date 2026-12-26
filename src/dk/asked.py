"""What the user asks for from the page: each order by its name and with what it needs, carried
out as the command of that name would.

A composer: it hands each order to the piece that knows how. It starts nothing.
"""

from __future__ import annotations

import contextlib
import io
from collections.abc import Callable
from dataclasses import dataclass

from dk import behaviour, epics, learning, orders, writing
from dk.tickets import Tickets


@dataclass(frozen=True)
class _Order:
    """An order as it came from a browser; each part is asked for as what it must be."""

    parts: dict[object, object]

    def as_sent(self, part: str, needed: str = "") -> str:
        """What a part says, to its last space, as a name may have one there; `needed` is
        what is answered when it says nothing."""
        said = str(self.parts.get(part) or "")
        if needed and not said.strip():
            raise LookupError(needed)
        return said

    def text(self, part: str, needed: str = "") -> str:
        return self.as_sent(part, needed).strip()

    def line(self, part: str, needed: str = "") -> str:
        """What a part says, all in one line."""
        return " ".join(self.text(part, needed).split())

    def yes(self, part: str) -> bool:
        return self.parts.get(part) is not False

    @property
    def follows(self) -> list[int] | None:
        """The tickets to wait for, each once; None from a page that does not say."""
        said = self.parts.get("follows")
        if said is None:
            return None
        if not isinstance(said, list) or not all(type(one) is int for one in said):
            raise LookupError("say which tickets to wait for, by their numbers")
        return sorted(set(said))

    @property
    def ticket(self) -> int:
        number = self.parts.get("ticket")
        if not isinstance(number, int):
            raise LookupError("say which ticket, by its number")
        return number


def _scenario(tickets: Tickets, order: _Order) -> None:
    title = order.line("title")
    done = behaviour.Done(order.text("did"), title, order.line("name") or title, order.line("why"))
    file, was, text = (order.as_sent(part) for part in ("file", "was", "text"))
    behaviour.change(tickets, order.ticket, file, was, text, done)


_NO_WORDS = "a ticket needs a title and a description"
_NO_NAME = "an epic needs a name"
_ORDERS: dict[object, Callable[[Tickets, _Order], None]] = {
    "approve": lambda tickets, order: orders.decide(
        tickets, order.ticket, True, "", order.yes("tests")
    ),
    "reject": lambda tickets, order: orders.decide(
        tickets, order.ticket, False, order.text("note", "say what must change")
    ),
    "retry": lambda tickets, order: orders.retry(tickets, order.ticket, order.text("note")),
    "cancel": lambda tickets, order: orders.leave(tickets, order.ticket),
    "pause": lambda tickets, order: orders.leave(tickets, order.ticket, pause=True),
    "note": lambda tickets, order: orders.note(
        tickets, order.ticket, order.text("note", "the note is empty")
    ),
    "add": lambda tickets, order: writing.suggest(
        *(tickets, order.line("title", _NO_WORDS), order.text("spec", _NO_WORDS)),
        *(order.as_sent("epic", "say which epic"), order.follows or []),
    ),
    "edit": lambda tickets, order: writing.reword(
        *(tickets, order.ticket, order.line("title", _NO_WORDS)),
        *(order.text("spec", _NO_WORDS), order.follows),
    ),
    "delete": lambda tickets, order: writing.delete(tickets, order.ticket),
    "move": lambda tickets, order: writing.move(tickets, order.ticket, order.as_sent("epic"), True),
    "scenario": _scenario,
    "trust": lambda tickets, order: epics.trust(
        tickets, order.as_sent("epic", "say which epic"), order.yes("given")
    ),
    "begin": lambda tickets, order: epics.begin(
        *(tickets, order.line("name", _NO_NAME)),
        order.text("spec", "say what it is for"),
    ),
    "forget": lambda tickets, order: epics.forget(tickets, order.as_sent("epic", "say which epic")),
    "describe": lambda tickets, order: epics.reword(
        *(tickets, order.as_sent("epic")),
        *(order.line("name", _NO_NAME), order.text("spec")),
    ),
    "learn": lambda tickets, order: learning.write(
        *(tickets, order.text("lesson"), order.text("whose")),
        *(order.line("text", "say what to do or not to do"), order.line("prevents")),
    ),
    "unlearn": lambda tickets, order: learning.forget(tickets, order.text("lesson")),
}


def carried_out(tickets: Tickets, order: object) -> str:
    """Carry out what the user asked for. Returns what the command prints; LookupError for
    what cannot be done."""
    parts = order if isinstance(order, dict) else {}
    if parts.get("do") not in _ORDERS:
        raise LookupError(f"the page cannot ask for {parts.get('do')}")
    with contextlib.redirect_stdout(io.StringIO()) as printed:
        _ORDERS[parts["do"]](tickets, _Order(parts))
    return printed.getvalue().strip()
