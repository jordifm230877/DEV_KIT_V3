"""A project whose ticket list is kept by a server, so that several computers work on it."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest
from conftest import Project, new_key

from dk import central

DONE = "pathlib.Path('hello.txt').write_text('hello')\nprint('RESULT: done')"


@pytest.fixture
def project(project: Project) -> Project:
    if not project.server:
        pytest.skip("about a project kept by a server")
    project.configure(coder=DONE)
    return project


def elsewhere(project: Project, name: str = "clone") -> Project:
    """The same project as another computer has it: a clone, with its own `.devkit`."""
    other = Project(project.root.parent / name, project._capsys)
    project.git("clone", "-q", str(project.root), str(other.root))
    return other


def test_a_ticket_written_on_one_computer_is_seen_on_another(project: Project) -> None:
    project.dk("add", "Greet", "--spec", "Say hello.")
    other = elsewhere(project)

    assert "#1" in other.dk("status") and "Say hello." in other.dk("show", "1")
    assert not (other.root / ".devkit" / "tickets.db").exists()


def test_two_computers_never_give_two_tickets_the_same_number(project: Project) -> None:
    other = elsewhere(project)

    project.dk("add", "One", "--spec", "a")
    other.dk("add", "Two", "--spec", "b")
    project.dk("add", "Three", "--spec", "c")

    listed = project.dk("status")
    assert "#1" in listed and "#2" in listed and "#3" in listed and "Two" in listed


def test_each_project_has_its_own_tickets_and_numbers(project: Project, tmp_path: Path) -> None:
    project.dk("add", "Greet", "--spec", "Say hello.")
    project.dk("epic", "Work", "--spec", "What the first project is for.")
    address = project.server.split('"')[1]
    second = Project(tmp_path / "second", project._capsys)
    shutil.copytree(project.root, second.root)
    second.server = (
        f'server.address = "{address}"\nserver.project = "{central.register(address, "second")}"\n'
    )
    second.configure(coder=DONE)

    assert "Greet" not in second.dk("status")
    assert "#1" in second.dk("add", "Other", "--spec", "b")
    assert "Other" not in project.dk("status")
    assert "Say hello." in project.dk("show", "1") and "Say hello." not in second.dk("show", "1")


def test_what_is_said_of_an_epic_in_one_project_is_not_said_in_another(
    project: Project, tmp_path: Path
) -> None:
    address = project.server.split('"')[1]
    second = Project(tmp_path / "second", project._capsys)
    shutil.copytree(project.root, second.root)
    second.server = (
        f'server.address = "{address}"\nserver.project = "{central.register(address, "second")}"\n'
    )
    second.configure(coder="print('RESULT: done')")
    for one in (project, second):
        one.dk("add", "Greet", "--spec", "Say hello.")
        one.dk("epic", "Work", "--spec", f"What {one.root.name} is for.")
        one.dk("trust", "Work")
    project.dk("cancel", "1")
    second.dk("cancel", "1")

    second.dk("trust", "Work", "--withdraw")

    assert "[T]" in project.dk("status") and "[T]" not in second.dk("status")
    assert "What project is for." in project.dk("epic", "Work")
    assert "What second is for." in second.dk("epic", "Work")

    second.dk("close", "Work")
    project.dk("close", "Work")
    second.dk("reopen", "Work")

    assert "closed" in project.dk("status") and "closed" not in second.dk("status")
    assert second.dk("show", "1").count("cancelled") == project.dk("show", "1").count("cancelled")


def test_what_happened_to_a_ticket_is_seen_from_every_computer(project: Project) -> None:
    project.dk("add", "Greet", "--spec", "Say hello.")
    project.dk("run")
    other = elsewhere(project)

    shown = other.dk("show", "1")
    assert "#1 done" in other.dk("status") and "coder-1 started" in shown


def test_a_computer_without_a_key_is_told_how_to_give_one(
    project: Project, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("DK_KEYS", str(tmp_path / "none.toml"))

    refused = project.refused("status")

    assert "this computer has no key for the server at http://" in refused
    assert "`dk key http://" in refused


def test_a_key_the_server_does_not_know_is_refused(project: Project) -> None:
    project.dk("add", "Greet", "--spec", "Say hello.")
    central.keep(project.server.split('"')[1], "a-key-nobody-was-given")

    refused = project.refused("show", "1")

    assert "does not know the key of this computer" in refused and "Say hello." not in refused


def test_a_new_key_for_a_computer_takes_the_place_of_its_old_one(
    project: Project, served: tuple[str, str, str]
) -> None:
    address, database, _ = served
    lost = new_key(database, "laptop")
    central.keep(address, lost)
    project.dk("status")

    central.keep(address, new_key(database, "laptop"))
    project.dk("status")

    central.keep(address, lost)
    assert "does not know the key of this computer" in project.refused("status")


def test_the_keys_of_two_servers_are_both_kept(project: Project) -> None:
    central.keep("https://another.example", "its-key")

    project.dk("status")
    central.keep(project.server.split('"')[1], "a-wrong-key")

    assert 'another.example" = "its-key"' in Path(os.environ["DK_KEYS"]).read_text()
    assert "does not know the key" in project.refused("status")


def test_an_address_written_with_a_last_stroke_is_the_same_server(project: Project) -> None:
    address = project.server.split('"')[1]
    project.server = project.server.replace(address, address + "/")
    project.configure(coder="print('RESULT: done')")

    assert "#1" in project.dk("add", "Greet", "--spec", "Say hello.")


def test_a_key_is_kept_where_only_the_user_reads_it(project: Project) -> None:
    keys = Path(os.environ["DK_KEYS"])

    assert keys.stat().st_mode & 0o077 == 0


def test_a_server_that_cannot_be_reached_is_said_and_nothing_is_kept_in_the_folder(
    project: Project,
) -> None:
    address = project.server.split('"')[1]
    central.keep("http://127.0.0.1:9", "any")
    project.server = project.server.replace(address, "http://127.0.0.1:9")
    project.configure(coder=DONE)

    refused = project.refused("add", "Greet", "--spec", "Say hello.", "--epic", "Work")

    assert "the server at http://127.0.0.1:9 cannot be reached" in refused
    assert not (project.root / ".devkit" / "tickets.db").exists()


def test_a_project_the_server_does_not_keep_is_said(project: Project) -> None:
    number = project.server.split('"')[3]
    for unknown in ("00000000-0000-4000-8000-000000000000", "not-a-number"):
        project.server = project.server.replace(number, unknown)
        number = unknown
        project.configure(coder=DONE)

        assert f"keeps no project {unknown}" in project.refused("status")


def test_settings_that_do_not_say_which_project_are_refused(project: Project) -> None:
    project.server = 'server.address = "http://127.0.0.1:9"\n'
    project.configure(coder=DONE)

    assert "[server] takes `address` and `project`" in project.refused("status")


def test_an_answer_from_something_in_front_of_the_server_is_said_as_it_came(
    project: Project,
) -> None:
    """The server is reached through nginx, which answers by itself while the server is down."""
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer

    class Down(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            self.send_response(502, "Bad Gateway")
            self.end_headers()
            self.wfile.write(b"<html>502 Bad Gateway</html>")

        def log_message(self, format: str, *args: object) -> None:
            pass

    with HTTPServer(("127.0.0.1", 0), Down) as front:
        threading.Thread(target=front.serve_forever, daemon=True).start()
        address = f"http://127.0.0.1:{front.server_port}"
        central.keep(address, "any")
        project.server = project.server.replace(project.server.split('"')[1], address)
        project.configure(coder="print('RESULT: done')")

        refused = project.refused("status")
        front.shutdown()

    assert f"the server at {address} says: Bad Gateway" in refused
