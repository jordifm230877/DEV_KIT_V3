"""The server stops answering for a while, as when it is brought up to date: the work and the
board wait for it. A deployment of some seconds had stopped both in two real projects."""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from queue import Queue
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest
from conftest import SERVER, Project, on_a_server

from dk import central, sending

pytestmark = on_a_server
PATIENCE = 20.0
_BEGUN: list[subprocess.Popen[bytes]] = []


class Front:
    """Stands before the real server as nginx does."""

    def __init__(self, server: str) -> None:
        self.down = 0  # how many of the next questions find the server away
        self.cut = False  # it says nothing then, instead of what nginx says
        self.carries = False  # the server does what is asked, and only its answer is lost
        self.asked: list[str] = []
        front = self

        class Answers(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                body = self.rfile.read(int(self.headers["Content-Length"]))
                headers = {"Authorization": self.headers["Authorization"]}
                front.asked.append(self.path.rsplit("/", 1)[-1])
                away, front.down = front.down > 0, max(0, front.down - 1)
                status, answer = 502, b"<html>502 Bad Gateway</html>"
                if not away or front.carries:
                    found = self._real(Request(server + self.path, body, headers))
                    status, answer = (status, answer) if away else found
                if away and front.cut:
                    return
                self.send_response(status)
                self.end_headers()
                self.wfile.write(answer)

            def _real(self, asked: Request) -> tuple[int, bytes]:
                try:
                    with urlopen(asked) as real:
                        return 200, real.read()
                except HTTPError as error:
                    return error.code, error.read()
                except OSError:  # nginx says this of a server that ends without an answer
                    return 502, b""

            def log_message(self, format: str, *args: object) -> None:
                pass

        self.http = ThreadingHTTPServer(("127.0.0.1", 0), Answers)
        self.address = f"http://127.0.0.1:{self.http.server_port}"
        threading.Thread(target=self.http.serve_forever, daemon=True).start()


@pytest.fixture
def front(
    project: Project, served: tuple[str, str, str], monkeypatch: pytest.MonkeyPatch
) -> Iterator[Front]:
    """The project reaches its server through it."""
    monkeypatch.setattr(central, "_EVERY", 0.05)
    made = Front(served[0])
    central.keep(made.address, served[2])
    project.server = project.server.replace(served[0], made.address)
    project.configure(coder="pathlib.Path('greeting.txt').write_text('hi')\nprint('RESULT: done')")
    yield made
    while _BEGUN:  # one that a failed test left going
        _BEGUN.pop().kill()
    made.http.shutdown()
    made.http.server_close()


def until(true: object, what: str) -> None:
    limit = time.monotonic() + PATIENCE
    while not true():  # type: ignore[operator]
        assert time.monotonic() < limit, f"never came: {what}"
        time.sleep(0.03)


@pytest.mark.parametrize("cut", [False, True], ids=["as nginx says it", "with no answer"])
def test_the_work_goes_on_when_the_server_is_back(
    project: Project, front: Front, cut: bool
) -> None:
    project.dk("add", "Greet", "--spec", "Say hello.")
    front.cut = cut
    asked = len(front.asked)

    def away() -> None:
        until(lambda: "assign" in front.asked[asked:], "a job")
        front.down = 6

    falls = threading.Thread(target=away)
    falls.start()
    said = project.dk("run")
    falls.join()

    assert front.down == 0 and project.merged("greeting.txt") == "hi"
    # Once each; twice when a question that found it away ends after one that found it back
    assert 1 <= said.count("asking again until it answers") <= 2
    assert 1 <= said.count("the server answers again") <= 2


def test_a_command_the_user_waits_for_says_at_once_that_the_server_is_away(
    project: Project, front: Front
) -> None:
    front.down = 1

    assert "says: Bad Gateway" in project.refused("status")


def test_a_ticket_whose_answer_was_lost_is_not_written_twice(
    project: Project, front: Front
) -> None:
    ask = central.Project(front.address, project.number, threading.Event(), print)
    front.down, front.carries = 1, True

    with pytest.raises(RuntimeError, match="Bad Gateway"):
        ask("add", "Greet", "Say hello.", "specify", "", "[]", True)

    assert len(ask("all")) == 1


def test_waiting_for_the_server_ends_with_the_work(project: Project, front: Front) -> None:
    over = threading.Event()
    ask = central.Project(front.address, project.number, over, print)
    front.down = 10_000
    threading.Timer(0.3, over.set).start()

    with pytest.raises(RuntimeError, match="Bad Gateway"):
        ask("all")

    assert front.asked.count("all") > 1


def test_what_is_refused_is_not_asked_again(project: Project, front: Front) -> None:
    ask = central.Project(front.address, "not-a-number", threading.Event(), print)

    with pytest.raises(RuntimeError):
        ask("all")

    assert front.asked.count("all") == 1


def failing(monkeypatch: pytest.MonkeyPatch, how: Callable[[], Exception]) -> str:
    """The address of a server that fails at each question, once it knows who asks."""
    monkeypatch.syspath_prepend(str(SERVER))
    from dkserver import answers, store

    monkeypatch.setattr(ThreadingHTTPServer, "handle_error", lambda *about: None)

    class Store(store.Store):
        def __init__(self) -> None:
            pass

        def known(self, key: str, whose: str = "computer") -> str:
            return "laptop"

        def _run(self, statement: str, values: object = None) -> list[object]:
            if statement.startswith("SELECT 1 FROM project"):
                return [[1]]
            raise how()

    began: Queue[str] = Queue()
    about = (Store(), "127.0.0.1", 0, began.put)
    threading.Thread(target=answers.serve, args=about, daemon=True).start()
    address = began.get(timeout=PATIENCE)
    central.keep(address, "any")
    return address


def test_a_server_whose_database_is_away_is_away_too(
    project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    import psycopg

    address = failing(monkeypatch, lambda: psycopg.OperationalError("10.0.0.1 failed"))

    with pytest.raises(central.Away, match="its database does not answer") as said:
        central.Project(address, project.number)("all")
    assert "10.0.0.1" not in str(said.value)


def test_a_question_the_server_fails_at_is_not_asked_for_ever(
    project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    """It ended such a one with no answer, as if it were away: asked again, it fails again."""
    over = threading.Event()
    address = failing(monkeypatch, lambda: ZeroDivisionError("a mistake of ours"))
    threading.Timer(5, over.set).start()

    with pytest.raises(RuntimeError, match="the server failed: ZeroDivisionError"):
        central.Project(address, project.number, over, print)("all")

    assert not over.is_set()


# As from a terminal: what a shell leaves running behind it is not told of Ctrl-C.
_DK = """import signal, sys
signal.signal(signal.SIGINT, signal.default_int_handler)
from dk.cli import main
sys.exit(main())"""


def begin(project: Project, log: Path, *command: str) -> subprocess.Popen[bytes]:
    with log.open("wb") as said:
        program = subprocess.Popen(
            [sys.executable, "-u", "-c", _DK, "--project", str(project.root), *command],
            stdout=said,
            stderr=said,
            env=os.environ,
            start_new_session=True,
        )
    _BEGUN.append(program)
    return program


def test_the_board_goes_on_when_the_server_is_back(
    project: Project, front: Front, tmp_path: Path
) -> None:
    log = tmp_path / "board.txt"
    board = begin(project, log, "status", "--watch")
    try:
        until(lambda: "Tickets" in log.read_text(), "the board")
        front.down = 1
        until(lambda: "asking again until it answers" in log.read_text(), "what goes on")
        project.dk("add", "Greet", "--spec", "Say hello.")
        until(lambda: "#1 " in log.read_text(), "the board again")
    finally:
        board.send_signal(signal.SIGINT)
        assert board.wait(PATIENCE) == 0


def test_work_that_waits_for_the_server_can_be_interrupted(
    project: Project, front: Front, tmp_path: Path
) -> None:
    coder = project.root.parent / "tools" / "coder.py"
    coder.write_text("import time\ntime.sleep(1)\nprint('RESULT: done')")
    project.dk("add", "Greet", "--spec", "Say hello.")
    log, asked = tmp_path / "run.txt", len(front.asked)
    work = begin(project, log, "run")
    until(lambda: "assign" in front.asked[asked:], "a job")
    front.down = 10_000
    until(lambda: "asking again" in log.read_text(), "the server away")
    time.sleep(1.5)  # by now the job has ended too, and waits to be written down

    work.send_signal(signal.SIGINT)

    work.wait(PATIENCE)


def test_the_page_is_sent_what_changed_while_the_server_was_away(
    project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(sending, "_EVERY", 0.05)
    docs = project.root / "docs"
    docs.mkdir()
    sent: list[str] = []
    away = threading.Event()

    def ask(what: str, *values: object) -> list[object]:
        if away.is_set() and what == "document":
            away.clear()
            raise RuntimeError("the server is away")
        sent.append(f"{what} {values[0] if values else ''}")
        return []

    with sending.working(ask, project.root, [], {}):
        away.set()
        (docs / "one.md").write_text("one")
        until(lambda: not away.is_set(), "a look")
        until(lambda: "document docs/one.md" in sent, "the document")


def test_a_conversation_can_be_left_while_the_server_is_away(
    project: Project, front: Front, tmp_path: Path
) -> None:
    here = tmp_path / "leave"
    stays = f"import time\nwhile not pathlib.Path({str(here)!r}).exists(): time.sleep(0.05)"
    project.configure(coder="print('RESULT: done')", principal=stays)
    log = project.root / ".devkit" / "logs" / "tickets.log"
    talk = begin(project, tmp_path / "talk.txt", "talk")
    until(lambda: "all" in front.asked, "the work")
    front.down = 10_000
    until(lambda: log.exists() and "asking again" in log.read_text(), "the server away")

    here.touch()

    assert talk.wait(PATIENCE) == 1
    assert "Bad Gateway" in (tmp_path / "talk.txt").read_text()
