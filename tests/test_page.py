"""The server's page: the agents, the epics, the tickets and their behaviour tests of every
project, for whoever has a code; and what each computer sends for it while it works."""

from __future__ import annotations

import json
import re
from typing import Any
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest
from conftest import Project, Site, on_a_server
from test_behaviour_tests import APPROVED_TEXT, HELLO, TESTER

from dk import central

pytestmark = on_a_server
# A coder that, in the middle of its job, asks the site what the user's browser would.
LOOKS = """
from urllib.request import Request, urlopen
here = pathlib.Path(sys.argv[0]).parent
code = {"X-Code": (here / "code.txt").read_text()}
mine = (here / "site.txt").read_text()
for name, what in (("home", mine.partition("p/")[0] + "projects"), ("ticket", mine + "ticket/1")):
    with urlopen(Request(what, headers=code)) as answer:
        (here / f"{name}.json").write_bytes(answer.read())
pathlib.Path('greeting.txt').write_text('hello\\n')
print('RESULT: done')
"""


def board(project: Project, site: Site, home: Any = None) -> dict[str, Any]:
    """This project as the page shows it among all."""
    every = (home or site("/api/projects"))["projects"]
    found: dict[str, Any] = next(one for one in every if one["id"] == project.number)
    return found


def refused(site: Site, path: str) -> tuple[int, str]:
    with pytest.raises(HTTPError) as error:
        site(path)
    return error.value.code, error.value.read().decode()


def test_the_board_has_every_open_epic_with_its_tickets(project: Project, site: Site) -> None:
    project.configure(coder=HELLO)
    project.dk("add", "Sign in", "--spec", "a", "--epic", "Access")
    project.dk("add", "Sign out", "--spec", "b", "--epic", "Access", "--after", "1")
    project.dk("add", "List items", "--spec", "c", "--epic", "Vault", "--after", "2")
    project.dk("propose", "Tidy", "--spec", "d")

    mine = board(project, site)

    assert (mine["name"], mine["agents"]) == ("project", []), "no computer is working"
    access, vault = mine["epics"]
    assert [epic["name"] for epic in mine["epics"]] == ["Access", "Vault"]
    first, second = access["tickets"]
    assert (first["id"], first["title"], first["step"]) == (1, "Sign in", "specify")
    assert (first["kind"], first["waits"], first["worker"]) == ("queued", [], "")
    assert (second["kind"], second["waits"]) == ("held", [1])
    assert (access["follows"], vault["follows"]) == ([], ["Access"])
    assert access["trusted"] is False
    assert [(ticket["title"], ticket["kind"]) for ticket in mine["loose"]] == [("Tidy", "proposed")]
    assert (mine["done"], mine["total"], mine["closed"]) == (0, 4, [])


def test_an_epic_that_has_no_ticket_yet_is_on_the_board_too(project: Project, site: Site) -> None:
    project.configure(coder=HELLO)
    project.dk("epic", "Winter", "--spec", "Goal: to skate.")

    mine, winter = board(project, site), site("/api/epic/Winter")

    assert [(epic["name"], epic["tickets"]) for epic in mine["epics"]] == [("Winter", [])]
    assert mine["last"] == 0
    assert (winter["description"], winter["tickets"]) == ("Goal: to skate.", [])


def test_what_is_over_is_told_from_what_is_not(project: Project, site: Site) -> None:
    project.configure(coder=HELLO)
    for title, epic in (("Greet", "Access"), ("Never", "Access"), ("Wave", "Vault")):
        project.dk("add", title, "--spec", "a", "--epic", epic)
    project.dk("add", "Bow", "--spec", "a", "--epic", "Vault", "--after", "1")
    project.dk("cancel", "2")
    project.dk("cancel", "3")
    project.dk("propose", "Tidy", "--spec", "d")
    project.dk("reject", "5", "--note", "no")
    project.dk("run")
    project.dk("close", "Access")

    mine = board(project, site)

    (vault,) = mine["epics"]
    assert [ticket["kind"] for ticket in vault["tickets"]] == ["cancelled", "stopped"]
    assert vault["follows"] == [], "Access, which it follows, is closed: it holds nothing back"
    assert mine["closed"] == [{"name": "Access", "done": 1}]
    assert (mine["loose"], mine["ended"]) == ([], 0), "a proposal turned down is not shown"
    assert (mine["done"], mine["total"]) == (1, 2)
    assert mine["last"] == 5, "the numbers up to there are tickets, whatever the board shows"


def test_the_board_says_which_agent_is_on_which_ticket(project: Project, site: Site) -> None:
    idle = "print('RESULT: done')"  # in the conversation, when it has no job
    project.configure(coder=LOOKS, verifier="print('RESULT: approved')", principal=idle)
    project.dk("add", "Greet", "--spec", "Say hello.", "--no-behaviour-tests")

    project.dk("run")

    home = json.loads((project.root.parent / "tools" / "home.json").read_text())
    seen = board(project, site, home)
    coder, verifier = seen["agents"]
    assert (coder["name"], coder["ticket"], coder["computer"]) == ("coder-1", 1, "tests")
    assert (coder["title"], coder["step"], coder["spent"]) == ("Greet", "code", [0, 0])
    assert coder["since"] and coder["role"] == "coder"
    assert verifier == {"computer": "tests", "name": "verifier-1", "role": "verifier"}
    (ticket,) = seen["epics"][0]["tickets"]
    assert (ticket["kind"], ticket["worker"], ticket["computer"]) == ("working", "coder-1", "tests")
    now = board(project, site)
    assert now["agents"] == [], "its computer no longer works on the project"


def test_the_board_says_every_ticket_the_same_check_is_running_on(
    project: Project, site: Site
) -> None:
    """Two tickets of a real project had their `features` check running at once, and the
    page, as the terminal's view did, showed one of them."""
    project.configure(coder=HELLO)
    project.dk("add", "Greet", "--spec", "Say hello.")
    project.dk("add", "Part", "--spec", "Say goodbye.")
    project.dk("add", "Bow", "--spec", "Bow.")
    project.dk("add", "Wave", "--spec", "Wave.")
    tickets = project.tickets()
    for number, step, who in (
        (1, "check", "check unit"),
        (2, "check", "check unit"),
        (3, "code", "principal-1"),
        (4, "code", ""),
    ):
        tickets.move(number, step, 0, "", False)
        assert tickets.claim(number)
        tickets.assign(number, who)
    sent = central.Project(project.server.split('"')[1], project.number)
    sent("here", json.dumps([["principal-1", "principal"], ["coder-1", "coder"]]))

    agents = board(project, site)["agents"]
    sent("gone")

    assert [(one["name"], one["role"], one.get("ticket")) for one in agents] == [
        ("principal-1", "principal", 3),
        ("coder-1", "coder", None),
        ("check unit", "", 1),
        ("check unit", "", 2),
    ]


def test_a_ticket_that_takes_no_behaviour_tests_waits_for_a_coder_from_the_start(
    project: Project, site: Site
) -> None:
    """It stood where a tester works, though none would touch it, until a coder was free."""
    project.configure(coder=HELLO, tester=TESTER)
    project.dk("add", "Tidy", "--spec", "Tidy up.", "--no-behaviour-tests")
    project.dk("add", "Greet", "--spec", "Say hello.")

    (epic,) = board(project, site)["epics"]

    assert [(one["step"], one["kind"]) for one in epic["tickets"]] == [
        ("code", "queued"),
        ("specify", "queued"),
    ]
    assert site("/api/ticket/1")["step"] == "code"


def test_a_list_cut_while_it_was_moved_here_can_still_be_read(project: Project, site: Site) -> None:
    """A ticket is sent before those with a higher number that it follows; with the list cut
    there, the page of every project failed."""
    project.configure(coder=HELLO)
    project.tickets().add("Greet", "Say hello.", "specify", "Manners", [])
    central.Project(project.server.split('"')[1], project.number)("follow", "[99]", 1)

    (epic,) = board(project, site)["epics"]

    assert (epic["tickets"][0]["kind"], epic["follows"]) == ("queued", [])
    assert site("/api/epic/Manners")["follows"] == site("/api/ticket/1")["waits"] == []


def test_a_ticket_that_waits_for_the_reader_is_told_from_one_that_stopped(
    project: Project, site: Site
) -> None:
    project.configure(coder="print('RESULT: question: which language?')", tester=TESTER)
    project.dk("add", "Greet", "--spec", "Say hello.")
    project.dk("add", "Vague", "--spec", "Do the thing.", "--no-behaviour-tests")
    project.dk("add", "Later", "--spec", "Do it.", "--no-behaviour-tests")
    project.dk("pause", "3")
    project.dk("run")

    (epic,) = board(project, site)["epics"]

    assert [ticket["kind"] for ticket in epic["tickets"]] == ["yours", "stopped", "paused"]
    assert site("/api/ticket/2")["note"] == "question: which language?"


def test_a_tickets_page_has_what_was_asked_what_happened_and_its_behaviour_tests(
    project: Project, site: Site
) -> None:
    project.configure(coder=HELLO, tester=TESTER)
    project.dk("add", "Greet", "--spec", "Say hello.", "--epic", "Access")
    project.dk("run")

    ticket = site("/api/ticket/1")

    assert (ticket["title"], ticket["spec"], ticket["epic"]) == ("Greet", "Say hello.", "Access")
    assert (ticket["kind"], ticket["approval"], ticket["computer"]) == ("yours", True, "tests")
    assert ["tester-1 started"] in [line[1:] for line in ticket["history"]]
    (test,) = ticket["tests"]
    assert (test["name"], test["text"]) == ("features/greet.feature", APPROVED_TEXT)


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
    assert [test["text"] for test in ticket["tests"]] == [APPROVED_TEXT]


def test_asking_for_what_is_not_there_says_so(project: Project, site: Site) -> None:
    project.configure(coder=HELLO)

    assert refused(site, "/api/ticket/7") == (404, '{"error": "there is no ticket #7"}')
    assert refused(site, "/api/nothing")[0] == 404
    assert refused(site, "/nothing.html")[0] == 404
    assert refused(site, "/../devkit.toml")[0] == 404
    assert refused(site, "/api/p/none/docs")[0] == 404
    assert refused(site, "/api/epic/None")[0] == 404


def test_the_page_and_all_it_is_made_of_are_served(
    project: Project, served: tuple[str, str, str]
) -> None:
    """From the page itself to the last script, style and font that any of them names."""
    names = re.compile(r'(?:src=|href=|from |url\()"(?:\./)?([\w./-]+\.\w+)"')
    kinds, left = dict[str, str](), [""]
    while left:
        if (path := left.pop()) in kinds:
            continue
        with urlopen(f"{served[0]}/{path}") as answer:
            kinds[path], text = answer.headers["Content-Type"], answer.read()
        if not path.endswith(".woff2"):
            left += names.findall(text.decode())

    assert {"page.js", "draw.js", "base.css", "fonts/plex-sans.woff2"} <= kinds.keys()
    assert kinds["page.js"] == "text/javascript; charset=utf-8"
    assert kinds["fonts/plex-sans.woff2"] == "font/woff2"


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


def test_a_project_with_nothing_to_read_has_empty_lists(project: Project, site: Site) -> None:
    project.configure(coder=HELLO)

    assert site("/api/docs")["files"] == []
    assert site("/api/audits")["days"] == []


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
    address = mine.partition("p/")[0] + what if what == "projects" else mine + what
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
(here / "seen.json").write_text(json.dumps([seen, asked("projects")]))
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
    (agent,) = board(project, site, home)["agents"]
    assert (agent["name"], agent["computer"], agent["ticket"]) == ("coder-1", "tests", 1)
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
        assert ask(f"{address}/api/projects", wrong) == 401, wrong
        assert ask(f"{mine}/docs", wrong) == 401, wrong
        assert ask(f"{mine}/order", wrong, retry) == 401, wrong
    assert "stopped at code" in project.dk("status"), "nobody sent it on"
    assert ask(f"{address}/", "") == 200, "the page itself, which then asks for the code"
    assert ask(f"{address}/api/projects", code) == 200
    assert ask(f"{address}/api/home", code) == 404, "an older page left open draws no old list"
    assert code not in site("/page.js") + json.dumps(site("/api/projects"))


def test_a_code_does_not_let_a_program_in_as_a_computer(
    project: Project, served: tuple[str, str, str], code: str
) -> None:
    request = Request(
        f"{served[0]}/projects", b'{"name": "x"}', {"Authorization": f"Bearer {code}"}
    )

    with pytest.raises(HTTPError) as error:
        urlopen(request)

    assert error.value.code == 401
