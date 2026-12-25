"""The night shift: every kind of audit in one go, without repeating itself, beside or
instead of the work already going on."""

from __future__ import annotations

import fcntl
import threading
import time
from datetime import date

from conftest import Project

HELLO = "pathlib.Path('greeting.txt').write_text('hello\\n')\nprint('RESULT: done')"
# A stand-in auditor: its report says how many files the project has, so it differs when the
# project does.
AUDITS = """
import re
report = pathlib.Path(re.search(r"docs/audits/\\S+\\.md", prompt).group(0))
seen = sorted(p.name for p in pathlib.Path('.').iterdir() if p.suffix == '.txt')
report.parent.mkdir(parents=True, exist_ok=True)
report.write_text(f'# Findings\\n{seen}\\n')
print('RESULT: done')
"""
KINDS = ("security", "performance", "tests", "code", "suite")


def report(kind: str) -> str:
    return f"docs/audits/{date.today()}-{kind}-audit.md"


def test_a_night_shift_carries_out_every_kind_of_audit(project: Project) -> None:
    project.configure(coder=HELLO, auditor=AUDITS)

    project.dk("night")

    for kind in KINDS:
        assert project.merged(report(kind)) == "# Findings\n[]\n"
    assert project.dk("status").count("done") == len(KINDS)


def test_a_project_that_did_not_change_is_not_audited_again(project: Project) -> None:
    project.configure(coder=HELLO, auditor=AUDITS)
    project.dk("night")

    said = project.dk("night")

    assert said.count("nothing changed since its last report") == len(KINDS)
    assert len(project.dk("status").splitlines()) == len(KINDS)


def test_a_project_that_changed_is_audited_again(project: Project) -> None:
    project.configure(coder=HELLO, auditor=AUDITS)
    project.dk("night")
    (project.root / "new.txt").write_text("more\n")
    project.git("add", "new.txt")
    project.git("commit", "-qm", "more")

    project.dk("night")

    assert project.merged(report("tests")) == "# Findings\n['new.txt']\n"
    assert len(project.dk("status").splitlines()) == 2 * len(KINDS)
    assert project.dk("night").count("nothing changed since its last report") == len(KINDS)


def test_an_audit_that_waits_for_the_user_is_not_written_twice(project: Project) -> None:
    project.configure(coder=HELLO, auditor="print('RESULT: question: which server?')")
    project.dk("night")

    said = project.dk("night")

    assert "Security audit: #1 is still unfinished" in said
    assert len(project.dk("status").splitlines()) == len(KINDS)


def test_a_night_shift_also_goes_on_with_unfinished_tickets(project: Project) -> None:
    project.configure(coder=HELLO, auditor=AUDITS)
    project.dk("add", "Greet", "--spec", "Say hello.")

    project.dk("night")

    assert project.merged("greeting.txt") == "hello\n"


def test_a_night_shift_needs_an_auditor(project: Project) -> None:
    project.configure(coder=HELLO)

    assert "no agent has the role 'auditor'" in project.refused("night")
    assert project.dk("status") == ""


def test_beside_work_already_going_on_a_night_shift_only_writes_its_audits(
    project: Project,
) -> None:
    project.configure(coder=HELLO, auditor=AUDITS, principal="pass")
    project.dk("status")  # the project's own folder now exists
    with (project.root / ".devkit" / "running").open("w") as working:
        fcntl.flock(working, fcntl.LOCK_EX)

        said = project.dk("night")
        refused = project.refused("run") + project.refused("talk")

    assert "already going on" in said and refused.count("already going on") == 2
    assert project.dk("status").count("audit  ") == len(KINDS), (
        "written, left for the work going on"
    )
    project.dk("run")
    assert project.merged(report("security")) is not None, "free again afterwards"


DOCUMENTS = """
pathlib.Path('docs/howto').mkdir(parents=True, exist_ok=True)
pathlib.Path('docs/howto/greet.md').write_text('# Greet\\n')
print('RESULT: done')
"""


def test_a_night_of_audits_carries_out_the_audits_and_nothing_else(project: Project) -> None:
    project.configure(coder=HELLO, auditor=AUDITS, documenter=DOCUMENTS)
    project.dk("add", "Greet", "--spec", "Say hello.")

    project.dk("night", "audit")

    assert project.merged(report("security")) is not None
    assert project.merged("greeting.txt") is None, "the coder's ticket waits for its own time"
    assert "Documentation" not in project.dk("status")


def test_a_night_of_audits_can_be_of_some_kinds_alone(project: Project) -> None:
    project.configure(coder=HELLO, auditor=AUDITS)

    project.dk("night", "audit", "code", "suite")

    assert project.merged(report("code")) and project.merged(report("suite"))
    assert project.merged(report("security")) is None
    assert len(project.dk("status").splitlines()) == 2


def test_only_a_night_of_audits_takes_kinds_of_audit(project: Project) -> None:
    project.configure(coder=HELLO, auditor=AUDITS)

    assert "only after `dk night audit`" in project.refused("night", "tickets", "code")
    assert project.dk("status") == ""


def test_a_night_of_documentation_documents_and_nothing_else(project: Project) -> None:
    project.configure(coder=HELLO, auditor=AUDITS, documenter=DOCUMENTS)
    project.dk("add", "Greet", "--spec", "Say hello.")
    project.dk("audit", "security")

    project.dk("night", "document")

    assert project.merged("docs/howto/greet.md") == "# Greet\n"
    assert project.merged("greeting.txt") is None
    assert project.merged(report("security")) is None, "an audit asked for by day waits too"
    assert "#2 audit  Security audit" in project.dk("status")


def test_a_night_of_tickets_writes_no_audit_and_carries_none_out(project: Project) -> None:
    project.configure(coder=HELLO, auditor=AUDITS, documenter=DOCUMENTS)
    project.dk("add", "Greet", "--spec", "Say hello.")
    project.dk("audit", "security")

    project.dk("night", "tickets")

    assert project.merged("greeting.txt") == "hello\n"
    assert project.merged(report("security")) is None
    assert project.dk("status").count("audit  ") == 1, "none written, the one there not begun"


def test_a_night_of_tickets_needs_no_auditor(project: Project) -> None:
    project.configure(coder=HELLO)
    project.dk("add", "Greet", "--spec", "Say hello.")

    project.dk("night", "tickets")

    assert project.merged("greeting.txt") == "hello\n"


def test_a_night_of_documentation_needs_a_documenter(project: Project) -> None:
    project.configure(coder=HELLO, auditor=AUDITS)

    assert "no agent has the role 'documenter'" in project.refused("night", "document")


def test_a_part_waits_for_another_part_of_the_night_to_end(project: Project) -> None:
    """Two parts set for the same time: the one that is working carries out only its own
    work, so what the other writes would be left to nobody."""
    project.configure(coder=HELLO, auditor=AUDITS)
    project.dk("status")  # the project's own folder now exists
    with (project.root / ".devkit" / "running").open("w") as working:
        fcntl.flock(working, fcntl.LOCK_EX)
        working.write("tickets")
        working.flush()
        threading.Timer(1.0, lambda: fcntl.flock(working, fcntl.LOCK_UN)).start()
        began = time.monotonic()

        project.dk("night", "audit")

    assert time.monotonic() - began >= 1.0
    assert project.merged(report("security")) is not None


def test_a_part_that_has_ended_holds_nobody_back(project: Project) -> None:
    """What a part said it was doing is gone with it: the next one does not wait for work
    that is going on in full, such as a conversation."""
    project.configure(coder=HELLO, auditor=AUDITS, principal="pass")
    project.dk("night", "tickets")
    running = project.root / ".devkit" / "running"
    assert running.read_text() == ""
    with running.open("a") as working:
        fcntl.flock(working, fcntl.LOCK_EX)

        said = project.dk("night", "audit")

    assert "already going on" in said


def test_a_part_leaves_what_it_wrote_to_the_same_part_already_at_work(project: Project) -> None:
    project.configure(coder=HELLO, auditor=AUDITS)
    project.dk("status")  # the project's own folder now exists
    with (project.root / ".devkit" / "running").open("w") as working:
        fcntl.flock(working, fcntl.LOCK_EX)
        working.write("audit")
        working.flush()

        said = project.dk("night", "audit")

    assert "already going on" in said
    assert project.dk("status").count("audit  ") == len(KINDS), "written, left for the one at work"
