"""Where a project names a small model on the network, it chooses which of many lessons a
ticket is given; where it does not answer, they are chosen by the words they share."""

from __future__ import annotations

import json
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import pytest
from conftest import Project
from test_lessons import HELLO, KEEPS, told

WORDS = ["anchor", "ballast", "compass", "deck", "ensign", "fender"]


class Model:
    """Stands in for Ollama: it keeps what it is asked and answers what the test says."""

    def __init__(self) -> None:
        self.asked: list[tuple[str, Any]] = []
        self.says = '{"lessons": []}'
        self.decides: object = {"answers": []}  # what it answers as the Decisions API
        self.shown: list[str | None] = []  # the key each request came with
        self.address = ""


@pytest.fixture
def model() -> Iterator[Model]:
    made = Model()

    class Answers(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            sent = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            made.asked.append((self.path, sent))
            made.shown.append(self.headers["Authorization"])
            decides = self.path == "/v1/decisions"
            body = json.dumps(made.decides if decides else {"message": {"content": made.says}})
            self.send_response(200)
            self.send_header("Content-Length", str(len(body.encode())))
            self.end_headers()
            self.wfile.write(body.encode())

        def log_message(self, format: str, *args: object) -> None:
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Answers) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        made.address = f"http://127.0.0.1:{server.server_port}"
        yield made
        server.shutdown()


def says(*named: int, beside: tuple[int, ...] = ()) -> str:
    """The model's answer: the lessons it says apply and, `beside`, those it says do not."""
    each = [(place, True) for place in named] + [(place, False) for place in beside]
    return json.dumps({"lessons": [{"lesson": place, "applies": does} for place, does in each]})


def given(project: Project, address: str, lessons: int = 6, about: str = "anchor") -> str:
    """What a coder is told on a ticket about one thing, in a project that keeps lessons."""
    chooser = f'[lessons]\nmodel = "small"\nat = "{address}"\n'
    project.configure(coder=KEEPS + HELLO, settings=chooser)
    for word in WORDS[:lessons]:
        project.tickets().learn(f"- [coder] Mind the {word}. Prevents: a lost {word}. (#1)")
    project.dk("add", about.title(), "--spec", f"Mind the {about}.")
    project.dk("run")
    return told(project, "coder")


def minded(brief: str) -> list[str]:
    return [word for word in WORDS if f"- Mind the {word}." in brief]


def test_the_model_a_project_names_chooses_the_lessons_of_a_ticket(
    project: Project, model: Model
) -> None:
    model.says = says(5, 4, 3, 2, 1)

    brief = given(project, model.address, about="fender")

    assert minded(brief) == ["anchor", "ballast", "compass", "deck", "ensign"]
    ((path, sent),) = model.asked
    assert path == "/api/chat" and sent["model"] == "small" and sent["stream"] is False
    asked = sent["messages"][0]["content"]
    assert "Fender\nMind the fender." in asked and "6. Mind the fender." in asked
    assert sent["think"] is False and sent["options"]["temperature"] == 0, "quick and the same"
    asks = sent["format"]["properties"]["lessons"]
    assert asks["items"]["properties"]["lesson"] == {"enum": [1, 2, 3, 4, 5, 6]}
    assert asks["maxItems"] == 5 and "whether it applies" in asked


@pytest.mark.parametrize(
    ("answer", "named"),
    [
        (says(6, 2, beside=(1, 3, 4)), ["ballast", "fender"]),
        (says(6, 6, 9), ["fender"]),
        (says(beside=(1, 2, 3, 4, 5)), []),
    ],
)
def test_a_ticket_is_given_only_the_lessons_the_model_says_apply(
    project: Project, model: Model, answer: str, named: list[str]
) -> None:
    """Always five, a quarter of the lessons a real project's tickets were given had nothing
    to do with them: one about a page's layout came with four tickets on publishing files.
    One named twice, or that there is not, counts for nothing."""
    model.says = answer

    brief = given(project, model.address)

    assert minded(brief) == named


def test_a_model_that_says_nothing_usable_leaves_the_choice_to_shared_words(
    project: Project, model: Model
) -> None:
    model.says = "I would rather not"

    brief = given(project, model.address)

    assert minded(brief) == ["anchor", "ballast", "compass", "deck", "ensign"]


def test_a_model_that_does_not_answer_leaves_the_choice_to_shared_words(project: Project) -> None:
    brief = given(project, "http://127.0.0.1:9")  # nobody listens there

    assert minded(brief) == ["anchor", "ballast", "compass", "deck", "ensign"]


def test_no_model_is_asked_while_all_the_lessons_may_be_given(
    project: Project, model: Model
) -> None:
    brief = given(project, model.address, lessons=5)

    assert minded(brief) == WORDS[:5] and not model.asked


def test_a_project_is_told_what_its_lessons_setting_takes(project: Project) -> None:
    project.configure(coder=HELLO, settings='[lessons]\nmodel = "small"\n')

    assert "[lessons] takes `model` and `at`" in project.refused("run")
