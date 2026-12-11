"""Of many lessons a ticket is given the nearest to what it asks."""

from __future__ import annotations

from dk import choosing

LONG = "- Greet every guest, mind anchors, ballast, compasses, decks, ensigns, fenders."
SHORT = "- Open doors."
BARE = "- Do it."  # no word long enough to tell anything


def test_the_lesson_that_shares_most_of_its_own_words_is_the_nearest() -> None:
    """Not the one that shares most words: a long lesson would be given with every ticket."""
    ticket = "Greet the guest\nOpen the doors for each guest."

    assert choosing.nearest(ticket, [LONG, BARE, SHORT], 1) == [SHORT]


def test_lessons_are_given_in_the_order_they_are_kept() -> None:
    ticket = "Greet the guest\nOpen the doors for each guest."

    assert choosing.nearest(ticket, [BARE, LONG, SHORT], 2) == [LONG, SHORT]


def test_no_more_lessons_than_may_be_given_are_all_given() -> None:
    assert choosing.nearest("Wave", [LONG, BARE, SHORT], 3) == [LONG, BARE, SHORT]
