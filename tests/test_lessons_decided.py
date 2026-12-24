"""Where this computer keeps a key for the address a project names, the lessons of a ticket
are chosen by OpenAI's Decisions API: of each lesson it says how likely it is to apply."""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import Project
from test_lessons_chosen import WORDS, Model, given, minded, model

from dk import central

__all__ = ["model"]


@pytest.fixture
def keyed(model: Model, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Model:
    """A model at an address this computer keeps a key for."""
    monkeypatch.setenv("DK_KEYS", str(tmp_path / "keys.toml"))
    central.keep(model.address, "secret")
    return model


def likely(*each: float | None) -> dict[str, object]:
    """Its answer: how likely each lesson is to apply, in their order; None, one refused."""
    refused = {"type": "refusal", "name": None}
    return {
        "answers": [
            refused if one is None else {"type": "predicate", "name": None, "probability": one}
            for one in each
        ]
    }


def test_with_a_key_for_its_address_the_decisions_api_chooses(
    project: Project, keyed: Model
) -> None:
    keyed.decides = likely(0.9, 0.2, 0.7, None, 0.5, 0.49)

    brief = given(project, keyed.address, about="fender")

    assert minded(brief) == ["anchor", "compass", "ensign"]
    ((path, sent),) = keyed.asked
    assert path == "/v1/decisions" and keyed.shown == ["Bearer secret"]
    assert sent["model"] == "small" and sent["input"] == "Fender\nMind the fender."
    assert [one["type"] for one in sent["questions"]] == ["predicate"] * 6
    assert "Mind the fender. Prevents: a lost fender." in sent["questions"][5]["instructions"]


def test_of_many_likely_lessons_the_likeliest_are_given(project: Project, keyed: Model) -> None:
    keyed.decides = likely(0.6, 0.95, 0.9, 0.8, 0.7, 0.99)

    assert minded(given(project, keyed.address)) == [
        "ballast",
        "compass",
        "deck",
        "ensign",
        "fender",
    ]


@pytest.mark.parametrize("answer", [{"error": "no"}, likely(0.9), "no"])
def test_an_answer_that_cannot_be_read_leaves_the_choice_to_shared_words(
    project: Project, keyed: Model, answer: object
) -> None:
    """One answer for six lessons would give the first lesson for whichever it was about."""
    keyed.decides = answer

    assert minded(given(project, keyed.address)) == WORDS[:5]


def test_without_a_key_the_address_is_asked_as_an_ollama(
    project: Project, model: Model, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DK_KEYS", str(tmp_path / "keys.toml"))

    given(project, model.address)

    assert [path for path, _ in model.asked] == ["/api/chat"] and model.shown == [None]
