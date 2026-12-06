"""`dk init --server` begins a project's ticket list on a server; `dk key` gives this
computer's key for it."""

from __future__ import annotations

import io
import os
import tomllib
from pathlib import Path

import pytest
from conftest import Project

from dk import central

BEGIN = ("init", "--model", "some/model", "--server")


@pytest.fixture
def address(served: tuple[str, str, str], monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> str:
    """A server this computer has a key for."""
    monkeypatch.setenv("DK_KEYS", str(tmp_path / "keys.toml"))
    central.keep(served[0], served[2])
    return served[0]


@pytest.fixture
def project(project: Project) -> Project:
    if project.server:
        pytest.skip("about a project that is not on a server yet")
    return project


def said(project: Project) -> dict[str, str]:
    written: dict[str, str] = tomllib.loads((project.root / "devkit.toml").read_text())["server"]
    return written


def test_a_project_begun_on_a_server_is_the_same_on_every_computer(
    project: Project, address: str
) -> None:
    told = project.dk(*BEGIN, address)
    project.git("add", "-A")
    project.git("commit", "-qm", "begin")
    other = Project(project.root.parent / "clone", project._capsys)
    project.git("clone", "-q", str(project.root), str(other.root))

    project.dk("add", "Greet", "--spec", "Say hello.")

    assert said(project)["address"] == address and f"kept by the server at {address}" in told
    assert "Greet" in other.dk("status")
    assert not (other.root / ".devkit" / "tickets.db").exists()


def test_beginning_twice_leaves_the_project_as_the_server_knows_it(
    project: Project, address: str
) -> None:
    project.dk(*BEGIN, address)
    first = said(project)
    project.dk("add", "Greet", "--spec", "Say hello.")

    told = project.dk(*BEGIN, address)

    assert said(project) == first and "Greet" in project.dk("status")
    assert "already says which server keeps its tickets" in told


def test_settings_that_were_there_gain_only_the_server(project: Project, address: str) -> None:
    (project.root / "devkit.toml").write_text('[checks]\nunit = ["true"]')

    project.dk(*BEGIN, address + "/")

    written = tomllib.loads((project.root / "devkit.toml").read_text())
    assert written["checks"] == {"unit": ["true"]} and written["server"]["address"] == address


def test_without_a_key_nothing_is_begun_until_one_is_given(
    project: Project, served: tuple[str, str, str], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    address, _, key = served
    monkeypatch.setenv("DK_KEYS", str(tmp_path / "folder" / "keys.toml"))

    refused = project.refused(*BEGIN, address)

    assert f"`dk key {address}`" in refused
    assert "server" not in (project.root / "devkit.toml").read_text()

    monkeypatch.setattr("sys.stdin", io.StringIO(f"  {key}\n"))
    told = project.dk("key", address + "/")
    project.dk(*BEGIN, address)

    assert said(project)["address"] == address and key not in told
    assert Path(os.environ["DK_KEYS"]).stat().st_mode & 0o077 == 0


def test_a_key_that_was_not_given_is_not_kept(
    project: Project, address: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    before = Path(os.environ["DK_KEYS"]).read_text()
    monkeypatch.setattr("sys.stdin", io.StringIO("\n"))

    assert "no key was given" in project.refused("key", address)
    assert Path(os.environ["DK_KEYS"]).read_text() == before


def test_a_project_with_tickets_in_its_folder_is_not_begun_on_a_server(
    project: Project, address: str
) -> None:
    project.dk("init", "--model", "some/model")
    project.dk("add", "Greet", "--spec", "Say hello.")

    refused = project.refused(*BEGIN, address)

    assert "has tickets in its folder" in refused and "Greet" in project.dk("status")
    assert "server" not in (project.root / "devkit.toml").read_text()
