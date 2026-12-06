"""The server's page: the agents, the epics, the tickets and their behaviour tests of every
project, for whoever has a code; and what each computer sends for it while it works."""

from __future__ import annotations

import json
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest
from conftest import Project, Site, on_a_server
from test_behaviour_tests import APPROVED_TEXT, HELLO, TESTER

# A coder that, in the middle of its job, asks the site what the user's browser would.
pytestmark = on_a_server

LOOKS = """
from urllib.request import Request, urlopen
here = pathlib.Path(sys.argv[0]).parent
code = {"X-Code": (here / "code.txt").read_text()}
with urlopen(Request((here / "site.txt").read_text() + "board", headers=code)) as answer:
    (here / "board.json").write_bytes(answer.read())
pathlib.Path('greeting.txt').write_text('hello\\n')
print('RESULT: done')
"""


def refused(site: Site, path: str) -> tuple[int, str]:
    with pytest.raises(HTTPError) as error:
        site(path)
    return error.value.code, error.value.read().decode()


def test_the_board_lists_the_agents_and_the_tickets_of_each_epic(
    project: Project, site: Site
) -> None:
    project.configure(coder=HELLO, verifier="print('RESULT: approved')")
    project.dk("add", "Sign in", "--spec", "a", "--epic", "Access")
    project.dk("add", "Sign out", "--spec", "b", "--epic", "Access", "--after", "1")
    project.dk("add", "List items", "--spec", "c", "--epic", "Vault", "--after", "2")
    project.dk("propose", "Tidy", "--spec", "d")

    board = site("/api/board")

    assert (board["project"], board["agents"]) == ("project", []), "no computer is working"
    loose, access, vault = board["epics"]
    assert [epic["name"] for epic in board["epics"]] == ["", "Access", "Vault"]
    assert [ticket["id"] for ticket in access["tickets"]] == [1, 2]
    assert [ticket["title"] for ticket in loose["tickets"]] == ["Tidy"]
    first, second = access["tickets"]
    assert (first["kind"], first["step"], first["waits"]) == ("ticket", "specify", [])
    assert first["behaviour"] is True
    assert (second["kind"], second["follows"], second["waits"]) == ("held", [1], [1])
    assert (access["follows"], vault["follows"]) == ([], ["Access"])
    assert (access["done"], access["closed"]) == (0, False)


def test_the_board_has_what_each_epic_is_for(project: Project, site: Site) -> None:
    project.configure(coder=HELLO)
    project.dk("epic", "Access", "--spec", "Goal: people get in.")
    project.dk("add", "Sign in", "--spec", "a", "--epic", "Access")
    project.dk("propose", "Tidy", "--spec", "d")

    loose, access = site("/api/board")["epics"]

    assert (loose["description"], access["description"]) == ("", "Goal: people get in.")


def test_the_board_says_what_is_finished_and_which_epics_are_closed(
    project: Project, site: Site
) -> None:
    project.configure(coder=HELLO)
    project.dk("add", "Greet", "--spec", "a", "--epic", "Access")
    project.dk("add", "Never", "--spec", "b", "--epic", "Access")
    project.dk("cancel", "2")
    project.dk("run")
    project.dk("close", "Access")

    (access,) = site("/api/board")["epics"]

    assert [ticket["kind"] for ticket in access["tickets"]] == ["done", "cancelled"]
    assert (access["done"], access["closed"]) == (1, True)
    assert access["tickets"][1]["waits"] == []


def test_the_board_says_which_agent_is_on_which_ticket(project: Project, site: Site) -> None:
    idle = "print('RESULT: done')"  # in the conversation, when it has no job
    project.configure(coder=LOOKS, verifier="print('RESULT: approved')", principal=idle)
    project.dk("add", "Greet", "--spec", "Say hello.", "--no-behaviour-tests")

    project.dk("run")

    seen = json.loads((project.root.parent / "tools" / "board.json").read_text())
    coder, verifier = seen["agents"]
    assert (coder["name"], coder["ticket"], coder["computer"]) == ("coder-1", 1, "tests")
    assert coder["since"] and coder["role"] == "coder"
    assert verifier == {
        **{"computer": "tests", "name": "verifier-1", "role": "verifier"},
        **{"ticket": None, "since": "", "spent": ""},
    }
    assert seen["epics"][0]["tickets"][0]["worker"] == "coder-1"
    assert site("/api/board")["agents"] == [], "its computer no longer works on the project"
    assert site("/api/ticket/1")["computer"] == "tests"


def test_the_board_says_why_a_ticket_stopped(project: Project, site: Site) -> None:
    project.configure(coder="print('RESULT: question: which language?')")
    project.dk("add", "Vague", "--spec", "Do the thing.")
    project.dk("run")

    (ticket,) = site("/api/board")["epics"][0]["tickets"]

    assert (ticket["kind"], ticket["note"]) == ("stopped", "question: which language?")


def test_a_tickets_page_has_what_was_asked_what_happened_and_its_behaviour_tests(
    project: Project, site: Site
) -> None:
    project.configure(coder=HELLO, tester=TESTER)
    project.dk("add", "Greet", "--spec", "Say hello.", "--epic", "Access")
    project.dk("run")

    ticket = site("/api/ticket/1")

    assert (ticket["title"], ticket["spec"], ticket["epic"]) == ("Greet", "Say hello.", "Access")
    assert (ticket["kind"], ticket["approval"]) == ("stopped", True)
    assert any("tester-1 started" in line for line in ticket["history"])
    assert ticket["tests"] == [{"name": "features/greet.feature", "text": APPROVED_TEXT}]


def test_the_behaviour_tests_of_a_merged_ticket_can_still_be_read(
    project: Project, site: Site
) -> None:
    project.configure(coder=HELLO, tester=TESTER)
    project.dk("add", "Greet", "--spec", "Say hello.")
    project.dk("run")
    project.dk("approve", "1")
    project.dk("run")

    ticket = site("/api/ticket/1")

    assert (ticket["kind"], ticket["approval"]) == ("done", False)
    assert ticket["tests"] == [{"name": "features/greet.feature", "text": APPROVED_TEXT}]


def test_asking_for_what_is_not_there_says_so(project: Project, site: Site) -> None:
    project.configure(coder=HELLO)

    assert refused(site, "/api/ticket/7") == (404, '{"error": "there is no ticket #7"}')
    assert refused(site, "/api/nothing")[0] == 404
    assert refused(site, "/nothing.html")[0] == 404
    assert refused(site, "/../devkit.toml")[0] == 404
    assert refused(site, "/api/p/none/board")[0] == 404


def test_the_page_and_its_parts_are_served(project: Project, site: Site) -> None:
    project.configure(coder=HELLO)

    page = site("/")

    assert "<title>DevKit</title>" in page
    assert "api/" in site("/page.js") and "body" in site("/page.css")
    assert "markdown.js" in page and "function markdown" in site("/markdown.js")


def test_the_site_lists_the_documents_of_the_project(project: Project, site: Site) -> None:
    project.configure(coder=HELLO)
    (project.root / "docs" / "howto").mkdir(parents=True)
    (project.root / "docs" / "audits").mkdir()
    (project.root / "docs" / "howto" / "greet.md").write_text("# Greet\n")
    (project.root / "docs" / "audits" / "2026-11-17-security-audit.md").write_text("# Findings\n")
    (project.root / "docs" / "decisions.md").write_text("# Decisions\n")
    (project.root / "docs" / "notes.txt").write_text("not a document\n")
    (project.root / "docs" / "folder.md").mkdir()

    project.dk("run")

    assert site("/api/docs") == {
        "project": "project",
        "files": ["docs/decisions.md", "docs/howto/greet.md"],
    }


def test_the_site_lists_the_reports_of_the_audits_by_day_the_latest_first(
    project: Project, site: Site
) -> None:
    project.configure(coder=HELLO)
    audits = project.root / "docs" / "audits"
    audits.mkdir(parents=True)
    for name in (
        "2026-11-16-security-audit",
        "2026-11-17-tests-audit",
        "2026-11-17-performance-audit",
        "how-we-audit",
    ):
        (audits / f"{name}.md").write_text("# Findings\n")
    project.dk("run")

    def report(name: str) -> dict[str, str]:
        return {"path": f"docs/audits/{name}.md", "name": name[11:].replace("-", " ")}

    assert site("/api/audits") == {
        "project": "project",
        "days": [
            {
                "day": "2026-11-17",
                "reports": [
                    report("2026-11-17-performance-audit"),
                    report("2026-11-17-tests-audit"),
                ],
            },
            {"day": "2026-11-16", "reports": [report("2026-11-16-security-audit")]},
        ],
    }
    assert site("/api/docs")["files"] == ["docs/audits/how-we-audit.md"], "no day: a document"
    assert site("/api/doc/docs/audits/2026-11-16-security-audit.md")["text"] == "# Findings\n"


def test_a_project_never_audited_has_no_days(project: Project, site: Site) -> None:
    project.configure(coder=HELLO)

    assert site("/api/audits")["days"] == []


def test_a_project_without_documents_has_an_empty_list(project: Project, site: Site) -> None:
    project.configure(coder=HELLO)

    assert site("/api/docs")["files"] == []


def test_a_document_is_handed_out_as_it_was_written(project: Project, site: Site) -> None:
    project.configure(coder=HELLO)
    (project.root / "docs" / "howto").mkdir(parents=True)
    (project.root / "docs" / "howto" / "instal·lació pas 1.md").write_text("# Instal·lació\n")
    project.dk("run")

    document = site("/api/doc/docs/howto/instal%C2%B7laci%C3%B3%20pas%201.md")

    assert document == {
        "project": "project",
        "path": "docs/howto/instal·lació pas 1.md",
        "text": "# Instal·lació\n",
    }


def test_only_the_documents_of_the_project_are_handed_out(project: Project, site: Site) -> None:
    project.configure(coder=HELLO)
    (project.root / "docs").mkdir()
    (project.root / "docs" / "decisions.md").write_text("# Decisions\n")
    project.dk("run")

    for path in (
        "docs/none.md",
        "devkit.toml",
        "docs/../devkit.toml",
        "/etc/hostname",
        "README.md",
    ):
        code, said = refused(site, f"/api/doc/{path}")
        assert code == 404 and "there is no document" in said, path


def test_a_document_changed_or_removed_is_so_on_the_page_once_work_goes_on(
    project: Project, site: Site
) -> None:
    project.configure(coder=HELLO)
    (project.root / "docs").mkdir()
    (project.root / "docs" / "decisions.md").write_text("# Decisions\n")
    (project.root / "docs" / "old.md").write_text("# Old\n")
    project.dk("run")

    (project.root / "docs" / "decisions.md").write_text("# Decided otherwise\n")
    (project.root / "docs" / "old.md").unlink()
    project.dk("run")

    assert site("/api/docs")["files"] == ["docs/decisions.md"]
    assert site("/api/doc/docs/decisions.md")["text"] == "# Decided otherwise\n"


def test_a_document_a_ticket_merges_reaches_the_page(project: Project, site: Site) -> None:
    writes = "pathlib.Path('docs').mkdir(); pathlib.Path('docs/new.md').write_text('# New\\n')"
    project.configure(coder=writes + "; print('RESULT: done')")
    project.dk("add", "Document", "--spec", "Write it.", "--no-behaviour-tests")

    project.dk("run")

    assert site("/api/doc/docs/new.md")["text"] == "# New\n"


def test_a_document_that_is_not_text_does_not_stop_the_work(project: Project, site: Site) -> None:
    """PostgreSQL keeps no text with a zero byte in it, and a file may hold anything."""
    project.configure(coder=HELLO)
    (project.root / "docs").mkdir()
    (project.root / "docs" / "odd.md").write_bytes(b"# Odd \x00 \xff one\n")

    project.dk("run")

    assert site("/api/doc/docs/odd.md")["text"].startswith("# Odd")


# A coder that waits until the page has the line it has just written, and keeps what it saw.
WATCHED = """
import json, time
from urllib.request import Request, urlopen
here = pathlib.Path(sys.argv[0]).parent
code = {"X-Code": (here / "code.txt").read_text()}
def asked(what):
    mine = (here / "site.txt").read_text()
    address = mine.partition("p/")[0] + what if what == "home" else mine + what
    try:
        with urlopen(Request(address, headers=code)) as answer:
            return json.loads(answer.read())
    except OSError:
        return {}
print("thinking about the greeting", flush=True)
for _ in range(100):
    seen = asked("work/tests/coder-1")
    if "thinking about the greeting" in seen.get("lines", ""):
        break
    time.sleep(0.2)
(here / "seen.json").write_text(json.dumps([seen, asked("home")]))
pathlib.Path('greeting.txt').write_text('hello\\n')
print('RESULT: done')
"""


def test_the_last_lines_of_an_agents_work_reach_the_page_while_it_works(
    project: Project, site: Site
) -> None:
    project.configure(coder=WATCHED)
    project.dk("add", "Greet", "--spec", "Say hello.", "--no-behaviour-tests")

    project.dk("run")

    work, home = json.loads((project.root.parent / "tools" / "seen.json").read_text())
    assert "thinking about the greeting" in work["lines"]
    assert (work["project"], work["computer"], work["agent"]) == ("project", "tests", "coder-1")
    (mine,) = [one for one in home["projects"] if one["id"] == project.number]
    (agent,) = mine["working"]
    assert (agent["name"], agent["computer"], agent["ticket"]) == ("coder-1", "tests", 1)
    assert (agent["title"], agent["step"], mine["computers"]) == ("Greet", "code", ["tests"])
    assert "RESULT: done" in site("/api/work/tests/coder-1")["lines"], "what it ended with"


def test_only_the_last_two_hundred_lines_of_an_agents_work_are_kept(
    project: Project, site: Site
) -> None:
    lines = "for n in range(300): print(f'line {n}')"
    project.configure(coder=lines + "\nprint('RESULT: done')")
    project.dk("add", "Greet", "--spec", "Say hello.", "--no-behaviour-tests")

    project.dk("run")

    kept = site("/api/work/tests/coder-1")["lines"].splitlines()
    assert len(kept) == 200 and "line 299" in kept and "line 99" not in kept


def test_an_agent_that_has_not_worked_has_no_lines(project: Project, site: Site) -> None:
    project.configure(coder=HELLO)

    code, said = refused(site, "/api/work/tests/coder-1")

    assert code == 404 and "coder-1" in said


def test_the_front_page_has_what_waits_for_the_user_in_every_project(
    project: Project, site: Site
) -> None:
    project.configure(coder="print('RESULT: question: which language?')")
    project.dk("add", "Vague", "--spec", "Do the thing.", "--no-behaviour-tests")
    project.dk("add", "Fine", "--spec", "Do it.", "--after", "1")
    project.dk("add", "Never", "--spec", "Not this.")
    project.dk("cancel", "3")
    project.dk("propose", "Tidy", "--spec", "d")
    project.dk("run")

    (mine,) = [one for one in site("/api/home")["projects"] if one["id"] == project.number]

    assert (mine["name"], mine["done"], mine["total"]) == ("project", 0, 3)
    assert [(one["id"], one["kind"]) for one in mine["needs"]] == [(1, "stopped"), (4, "proposed")]
    assert mine["needs"][0]["note"] == "question: which language?"
    assert (mine["working"], mine["computers"]) == ([], [])


def ask(address: str, code: str = "", sent: bytes | None = None) -> int:
    try:
        with urlopen(Request(address, sent, {"X-Code": code})) as answer:
            return int(answer.status)
    except HTTPError as error:
        return error.code


def test_the_page_shows_nothing_and_changes_nothing_without_a_code(
    project: Project, site: Site, served: tuple[str, str, str], code: str
) -> None:
    project.configure(coder="print('RESULT: question: which language?')")
    project.dk("add", "Vague", "--spec", "Do the thing.", "--no-behaviour-tests")
    project.dk("run")
    address, _, key = served
    mine = f"{address}/api/p/{project.number}"
    retry = json.dumps({"do": "retry", "ticket": 1, "note": "any"}).encode()

    for wrong in ("", "not-the-code", key):  # a computer's key, which its agents can read
        assert ask(f"{address}/api/home", wrong) == 401, wrong
        assert ask(f"{mine}/board", wrong) == 401, wrong
        assert ask(f"{mine}/order", wrong, retry) == 401, wrong
    assert "stopped at code" in project.dk("status"), "nobody sent it on"
    assert ask(f"{address}/", "") == 200, "the page itself, which then asks for the code"
    assert ask(f"{address}/api/home", code) == 200
    assert code not in site("/page.js") + json.dumps(site("/api/home"))


def test_a_code_does_not_let_a_program_in_as_a_computer(
    project: Project, served: tuple[str, str, str], code: str
) -> None:
    request = Request(
        f"{served[0]}/projects", b'{"name": "x"}', {"Authorization": f"Bearer {code}"}
    )

    with pytest.raises(HTTPError) as error:
        urlopen(request)

    assert error.value.code == 401
