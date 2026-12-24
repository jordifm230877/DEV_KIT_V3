"""A disposable Git project whose coder is a small script instead of a real model."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any
from urllib.request import Request, urlopen

import pytest

from dk import central, keeping
from dk.cli import main
from dk.tickets import Tickets

pytest_plugins = ["browser"]  # a tab of a real browser, for the tests of the page
EPIC = "Work"  # the epic of a ticket whose test names none
GIT = ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid"]
TOOLS = ("crapper", "dryer")


class Project:
    def __init__(self, root: Path, capsys: pytest.CaptureFixture[str]) -> None:
        self.root, self._capsys = root, capsys
        self.server = ""  # what its settings say of the server, when one keeps its ticket list
        self.number = ""  # what that server calls it

    def settings(self, text: str) -> None:
        """Write the project's `devkit.toml`, which goes on saying where its list is kept."""
        (self.root / "devkit.toml").write_text(self.server + text)

    def git(self, *args: str) -> str:
        done = subprocess.run([*GIT, *args], cwd=self.root, capture_output=True, text=True)
        assert done.returncode == 0, done.stderr
        return done.stdout.strip()

    def configure(
        self,
        coder: str,
        check: str = "",
        max_attempts: int = 3,
        settings: str = "",
        coders: int = 1,
        **others: str,
    ) -> None:
        """Each role is a Python body that finds its instructions in `prompt`.

        `others` adds one agent per extra role, for example `verifier="..."`.
        """
        tools = self.root.parent / "tools"
        tools.mkdir(exist_ok=True)
        (tools / "check.py").write_text(f"import sys, pathlib\n{check}\n")
        agents = ""
        for role, body in {"coder": coder, **others}.items():
            script = tools / f"{role}.py"
            given = "sys.argv[-1]" if role == "principal" else "sys.stdin.read()"
            script.write_text(f"import sys, pathlib\nprompt = {given}\n{body}\n")
            for number in range(1, (coders if role == "coder" else 1) + 1):
                command = json.dumps([sys.executable, str(script)])
                agents += (
                    f'[[agents]]\nname = "{role}-{number}"\nrole = "{role}"\n'
                    f"command = {command}\n\n"
                )
        check_command = json.dumps([sys.executable, str(tools / "check.py")])
        self.settings(  # committed, as a real project would
            f"max_attempts = {max_attempts}\n{settings}\n\n{agents}"
            f"[checks]\nunit = {check_command}\n"
        )
        self.git("add", "devkit.toml")
        self.git("commit", "-qm", "configure devkit")

    def dk(self, *args: str) -> str:
        if args[0] == "add" and "--epic" not in args:  # every ticket is written in an epic
            args = (*args, "--epic", EPIC)
        code = main(["--project", str(self.root), *args])
        output = self._capsys.readouterr().out
        assert code == 0, output
        return output

    def refused(self, *args: str) -> str:
        """The message of a command that `dk` could not carry out."""
        code = main(["--project", str(self.root), *args])
        assert code == 1
        return self._capsys.readouterr().out

    def tickets(self) -> Tickets:
        """The project's ticket list, for a test of a piece that is handed it."""
        (self.root / ".devkit").mkdir(exist_ok=True)
        return keeping.tickets(self.root, self.root / ".devkit")

    def merged(self, name: str) -> str | None:
        """The content of a file on the main branch, as the user would find it."""
        path = self.root / name
        return path.read_text() if path.exists() else None


@pytest.fixture(autouse=True)
def outside_herdr(monkeypatch: pytest.MonkeyPatch) -> None:
    """Tests never touch the Herdr session they may happen to be started from."""
    for name in ("HERDR_WORKSPACE_ID", "HERDR_BIN_PATH", "HERDR_TAB_ID", "HERDR_PANE_ID"):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture(autouse=True)
def without_quality_tools(monkeypatch: pytest.MonkeyPatch) -> None:
    """Tests never run the `crapper` and `dryer` this computer may have: the program runs
    them on every ticket's work where it finds them. A test that wants them writes stand-ins."""
    folders = os.environ["PATH"].split(os.pathsep)
    kept = [one for one in folders if not any(Path(one, tool).exists() for tool in TOOLS)]
    monkeypatch.setenv("PATH", os.pathsep.join(kept))


SERVER = Path(__file__).parent.parent / "server" / "src"
POSTGRES = "postgres:17-bookworm"


def _answering(database: str) -> subprocess.Popen[str]:
    """Start the server as whoever runs it does, once its PostgreSQL takes questions."""
    env = os.environ | {"PYTHONPATH": str(SERVER), "DK_DATABASE": database, "DK_PORT": "0"}
    command = [sys.executable, "-m", "dkserver"]
    for _ in range(120):
        if (
            subprocess.run([*command, "key", "nobody"], env=env, capture_output=True).returncode
            == 0
        ):
            break
        time.sleep(0.5)
    return subprocess.Popen(command, env=env, stdout=subprocess.PIPE, text=True)


@pytest.fixture(scope="session")
def served() -> Iterator[tuple[str, str, str]]:
    """A real server with its PostgreSQL in Docker: its address, how its database is reached
    and a key it knows. Tests that need it are skipped where there is no Docker."""
    if not shutil.which("docker"):
        pytest.skip("the server's tests need Docker, for its PostgreSQL")
    name = f"dk-tests-{os.getpid()}"
    publish = ["-e", "POSTGRES_PASSWORD=dk", "-p", "127.0.0.1::5432"]
    subprocess.run(["docker", "run", "-d", "--rm", "--name", name, *publish, POSTGRES], check=True)
    try:
        port = subprocess.run(
            ["docker", "port", name, "5432"], capture_output=True, text=True, check=True
        ).stdout.strip()
        database = f"postgresql://postgres:dk@{port}/postgres"
        server = _answering(database)
        assert server.stdout is not None
        yield server.stdout.readline().split()[-1], database, new_key(database, "tests")
        server.terminate()
        server.wait()
    finally:
        subprocess.run(["docker", "rm", "-f", name], capture_output=True)


def _made(database: str, what: str, name: str) -> str:
    env = os.environ | {"PYTHONPATH": str(SERVER), "DK_DATABASE": database}
    made = subprocess.run(
        [sys.executable, "-m", "dkserver", what, name],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    return made.stdout.strip()


def new_key(database: str, computer: str) -> str:
    """A key for a computer, made as whoever runs the server makes it."""
    return _made(database, "key", computer)


def new_code(database: str, person: str) -> str:
    """A code that unlocks the page for a person, made as whoever runs the server makes it."""
    return _made(database, "code", person)


@pytest.fixture(scope="session")
def code(served: tuple[str, str, str]) -> str:
    """A code the server's page is unlocked with."""
    return new_code(served[1], "reader")


@pytest.fixture(params=["folder", "server"])
def project(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    request: pytest.FixtureRequest,
    monkeypatch: pytest.MonkeyPatch,
) -> Project:
    """A project, once with its ticket list in its folder and once with a server keeping it."""
    root = tmp_path / "project"
    root.mkdir()
    made = Project(root, capsys)
    if request.param == "server":
        address, _, key = request.getfixturevalue("served")
        monkeypatch.setenv("DK_KEYS", str(tmp_path / "keys.toml"))
        central.keep(address, key)
        number = central.register(address, "project")
        made.number = number
        made.server = f'server.address = "{address}"\nserver.project = "{number}"\n'
    made.git("init", "-q", "-b", "main")
    (root / "README.md").write_text("demo\n")
    made.git("add", "README.md")
    made.git("commit", "-qm", "initial")
    if made.server:  # its code travels between computers through a remote
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", tmp_path / "remote.git"])
        made.git("remote", "add", "origin", str(tmp_path / "remote.git"))
    return made


FAKE_HERDR = """\
import json, pathlib, sys
calls = pathlib.Path(__file__).with_name("herdr-calls.jsonl")
before = calls.read_text().count("\\n") if calls.exists() else 0
with calls.open("a") as log:
    log.write(json.dumps(sys.argv[1:]) + "\\n")
if pathlib.Path(__file__).with_name("herdr-broken").exists():
    sys.exit(1)
if sys.argv[1:3] == ["tab", "get"]:
    print(json.dumps({"result": {"tab": {"label": "1", "tab_id": sys.argv[3]}}}))
if sys.argv[1:3] == ["tab", "create"]:
    n = before + 1
    made = {"tab": {"tab_id": f"w1:t{n}"}, "root_pane": {"pane_id": f"w1:p{n}"}}
    print(json.dumps({"result": made}))
"""


class Herdr:
    def __init__(self, folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        self._folder = folder
        script = folder / "herdr.py"
        script.write_text(FAKE_HERDR)
        launcher = folder / "herdr"
        launcher.write_text(f'#!/bin/sh\nexec {sys.executable} {script} "$@"\n')
        launcher.chmod(0o755)
        monkeypatch.setenv("HERDR_BIN_PATH", str(launcher))
        monkeypatch.setenv("HERDR_WORKSPACE_ID", "w1")

    def calls(self) -> list[list[str]]:
        log = self._folder / "herdr-calls.jsonl"
        return [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []

    def breaks(self) -> None:
        (self._folder / "herdr-broken").touch()


@pytest.fixture
def herdr(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Herdr:
    return Herdr(tmp_path, monkeypatch)


PREAMBLE = """\
import json, pathlib, sys
here = pathlib.Path(__file__).parent
me = pathlib.Path(__file__).stem
with (here / f"{me}-calls.jsonl").open("a") as log:
    log.write(json.dumps(sys.argv[1:]) + "\\n")
prompt = sys.argv[-1]

def emit(**event):
    print(json.dumps(event))

def claude_says(*parts):
    emit(type="assistant", message={"role": "assistant", "content": list(parts)})
"""


class Programs:
    """Stand-ins for the real programs on PATH; what each does is written by the test."""

    def __init__(self, folder: Path) -> None:
        self._folder = folder

    def does(self, name: str, body: str) -> None:
        script = self._folder / f"{name}.py"
        script.write_text(PREAMBLE + body + "\n")
        launcher = self._folder / name
        launcher.write_text(f'#!/bin/sh\nexec {sys.executable} {script} "$@"\n')
        launcher.chmod(0o755)

    def calls(self, name: str) -> list[list[str]]:
        log = self._folder / f"{name}-calls.jsonl"
        return [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []


@pytest.fixture
def programs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Programs:
    folder = tmp_path / "bin"
    folder.mkdir()
    monkeypatch.setenv("PATH", f"{folder}{os.pathsep}{os.environ['PATH']}")
    return Programs(folder)


def team(project: Project, program: str, *roles: str, settings: str = "", each: str = "") -> None:
    agents = settings + "".join(
        f'[[agents]]\nname = "{role}-1"\nrole = "{role}"\nprogram = "{program}"\n'
        f'model = "some-model"\n{each}\n'
        for role in roles
    )
    project.settings(f'{agents}[checks]\nunit = ["true"]\n')
    project.git("add", "devkit.toml")
    project.git("commit", "-qm", "configure devkit")


Site = Callable[[str], Any]
ALL = ("projects", "lessons", "numbers/")  # what the page asks of every project at once
on_a_server = pytest.mark.parametrize("project", ["server"], indirect=True)  # only they have a page


@pytest.fixture
def site(project: Project, served: tuple[str, str, str], code: str) -> Site:
    """Ask the server's page as a browser where the user typed their code would. What is
    asked under `/api/` is asked of this project, except what is of them all (`ALL`)."""
    address = served[0]
    mine = f"{address}/api/p/{project.number}/"
    tools = project.root.parent / "tools"
    tools.mkdir(exist_ok=True)
    (tools / "site.txt").write_text(mine)
    (tools / "code.txt").write_text(code)

    def get(path: str) -> Any:
        about = path.removeprefix("/api/")
        whole = address + path if about == path or about.startswith(ALL) else mine + about
        with urlopen(Request(whole, headers={"X-Code": code})) as answer:
            text = answer.read().decode()
            return json.loads(text) if "json" in answer.headers["Content-Type"] else text

    return get
