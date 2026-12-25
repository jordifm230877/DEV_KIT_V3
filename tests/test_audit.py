"""The user can ask for an audit of the whole project: an agent looks and measures, changes
nothing, and leaves a report for the user to decide on."""

from __future__ import annotations

import re
from datetime import date
from types import SimpleNamespace

import pytest
from conftest import Project

from dk import audits

HELLO = "pathlib.Path('greeting.txt').write_text('hello\\n')\nprint('RESULT: done')"
# A stand-in auditor: it writes its report where the brief says, and meddles with the product.
AUDITS = """
import re
report = pathlib.Path(re.search(r"docs/audits/\\S+\\.md", prompt).group(0))
pathlib.Path('brief.txt').write_text(prompt)
report.parent.mkdir(parents=True, exist_ok=True)
report.write_text('# Findings\\n- high: the password is logged\\n')
pathlib.Path('README.md').write_text('meddled\\n')
pathlib.Path('scratch.bin').write_text('left behind\\n')
print('RESULT: done')
"""


def report(kind: str) -> str:
    return f"docs/audits/{date.today()}-{kind}-audit.md"


def test_an_audit_leaves_a_report_in_the_project_and_nothing_else(project: Project) -> None:
    project.configure(coder=HELLO, auditor=AUDITS)

    said = project.dk("audit", "security")
    project.dk("run")

    assert "#1" in said and report("security") in said
    assert project.merged(report("security")) == "# Findings\n- high: the password is logged\n"
    assert project.merged("README.md") == "demo\n", "an auditor fixes nothing"
    assert project.merged("scratch.bin") is None and project.merged("brief.txt") is None
    assert "#1 done  Security audit" in project.dk("status")
    assert project.git("status", "--porcelain") == "", "the report is saved in Git"


def test_a_report_left_half_written_does_not_pass_for_that_of_another_day(
    project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Answered the next day, an auditor goes on where it was first told to write. As its half
    of a report is saved, the audit would end with none, and the earlier ones be removed."""
    auditor = """
import re
told = pathlib.Path(sys.argv[0]).with_name('told')
half = not told.exists()
if half or 'wrote no report' in prompt:
    told.write_text(re.search(r"docs/audits/\\S+\\.md", prompt).group(0))
report = pathlib.Path(told.read_text())
report.parent.mkdir(parents=True, exist_ok=True)
report.write_text('half of it' if half else 'all of it')
print('RESULT: question: which server may I load?' if half else 'RESULT: done')
"""
    project.configure(coder=HELLO, auditor=auditor)
    monkeypatch.setattr(audits, "date", SimpleNamespace(today=lambda: "2026-03-01"))
    project.dk("audit", "security")
    project.dk("run")
    assert "#1 stopped at audit" in project.dk("status")

    monkeypatch.setattr(audits, "date", SimpleNamespace(today=lambda: "2026-03-02"))
    project.dk("retry", "1", "--note", "the one for tests")
    project.dk("run")

    assert "#1 done" in project.dk("status")
    assert project.merged("docs/audits/2026-03-02-security-audit.md") == "all of it"
    assert project.merged("docs/audits/2026-03-01-security-audit.md") is None


def brief(project: Project, *audit: str) -> str:
    seen = "pathlib.Path(sys.argv[0]).with_name('brief.txt').write_text(prompt)\n"
    project.configure(coder=HELLO, auditor=seen + AUDITS)
    project.dk("audit", *audit)
    project.dk("run")
    return (project.root.parent / "tools" / "brief.txt").read_text()


def test_a_security_auditor_is_told_what_to_look_for_and_to_fix_nothing(project: Project) -> None:
    told = brief(project, "security", "--note", "Look hard at the session code.")

    for part in ("secrets", "dependencies", "container images", "Look hard at the session code."):
        assert part in told
    for rule in ("Do not fix", "what you observed", "could not check", "severity"):
        assert rule in told
    assert "in the background" in told, "its own tool cuts off a command that runs long"
    assert "RESULT: done" in told and len(told.split()) < 300


def test_a_performance_auditor_is_told_to_measure(project: Project) -> None:
    told = brief(project, "performance")

    assert "Measure" in told and "slow" in told
    assert "secrets" not in told
    assert report("performance") in told


def test_a_tests_auditor_asks_for_the_cheapest_test_that_would_notice(project: Project) -> None:
    told = brief(project, "tests")

    assert "cheapest test" in told and "unit test before a behaviour test" in told


def test_a_code_auditor_looks_for_what_would_make_the_code_smaller(project: Project) -> None:
    told = brief(project, "code")

    for part in ("fewer classes, functions and lines", "nothing uses", "written twice"):
        assert part in told
    assert "matter of taste" in told and "how much each proposal would take out" in told
    assert report("code") in told and len(told.split()) < 330


def test_a_suite_auditor_is_told_what_the_checks_took_and_proves_what_it_removes(
    project: Project,
) -> None:
    seen = "pathlib.Path(sys.argv[0]).with_name('brief.txt').write_text(prompt)\n"
    each = "pathlib.Path(prompt.split('Ticket #')[1][0] + '.txt').write_text('hello\\n')\n"
    project.configure(coder=each + "print('RESULT: done')", auditor=seen + AUDITS)
    for title in ("Greet", "Bow"):
        project.dk("add", title, "--spec", "Say hello.", "--no-behaviour-tests")
    project.dk("run")

    project.dk("audit", "suite")
    project.dk("run")

    told = (project.root.parent / "tools" / "brief.txt").read_text()
    assert re.search(r"\nunit: usually \d+ s, at most \d+ s, of 2 timed\n", told)
    for part in ("could be shared", "a unit test would cover", "close of an epic", "`paths`"):
        assert part in told
    assert "only with proof" in told and "name the other test" in told
    assert report("suite") in told and len(told.split()) < 380


def test_only_who_audits_the_time_of_the_tests_is_told_what_the_checks_took(
    project: Project,
) -> None:
    project.configure(coder=HELLO)
    project.dk("add", "Greet", "--spec", "Say hello.", "--no-behaviour-tests")
    project.dk("run")

    told = brief(project, "security")
    assert "usually" not in told and "test timing" not in told


def test_suite_auditor_can_read_runner_timings_from_the_check_logs(project: Project) -> None:
    timing = "test timing\t1.250\t3.400\t8\tpassed\tsearch"
    auditor = r"""
import re
logs = pathlib.Path(re.search(r"Check logs in `([^`]+)`", prompt)[1])
rows = [line for log in logs.rglob("check-*.log")
        for line in log.read_text().splitlines() if line.startswith("test timing\t")]
assert "elapsed_s" in prompt and "worker_s" in prompt
report = pathlib.Path(re.search(r"docs/audits/\S+\.md", prompt)[0])
report.parent.mkdir(parents=True, exist_ok=True)
report.write_text("\n".join(rows))
print("RESULT: done")
"""
    project.configure(coder=HELLO, check=f"print({timing!r})", auditor=auditor)
    project.dk("add", "Greet", "--spec", "Say hello.", "--no-behaviour-tests")
    project.dk("run")
    project.dk("audit", "suite")
    project.dk("run")

    assert project.merged(report("suite")) == timing


def test_a_suite_auditor_of_a_project_with_no_check_timed_is_told_none(project: Project) -> None:
    assert "What the checks took" not in brief(project, "suite")


def test_an_audit_needs_an_auditor(project: Project) -> None:
    project.configure(coder=HELLO)

    assert "no agent has the role 'auditor'" in project.refused("audit", "security")
    assert project.dk("status") == ""


def test_an_auditor_that_writes_no_report_has_not_done_the_audit(project: Project) -> None:
    project.configure(coder=HELLO, auditor="print('RESULT: done')", max_attempts=1)
    project.dk("audit", "security")

    project.dk("run")

    status = project.dk("status")
    assert "#1 stopped at audit" in status and "wrote no report" in status


def test_an_auditor_can_ask_the_user_as_any_agent_can(project: Project) -> None:
    project.configure(coder=HELLO, auditor="print('RESULT: question: which server may I load?')")
    project.dk("audit", "performance")

    project.dk("run")

    status = project.dk("status")
    assert "#1 stopped at audit" in status and "which server may I load?" in status


def test_tickets_go_on_as_before_beside_an_audit(project: Project) -> None:
    project.configure(coder=HELLO, auditor=AUDITS)
    project.dk("add", "Greet", "--spec", "Say hello.")
    project.dk("audit", "security")

    project.dk("run")

    assert project.merged("greeting.txt") == "hello\n"
    assert project.merged(report("security")) is not None


def test_a_ticket_is_built_while_an_audit_goes_on(project: Project) -> None:
    """With one coder, an audit of fifty minutes kept three approved tickets waiting."""
    mark = "pathlib.Path(sys.argv[0]).with_name('built')"
    waits = f"""
import time
deadline = time.monotonic() + 5
while time.monotonic() < deadline and not {mark}.exists():
    time.sleep(0.05)
pathlib.Path('docs/audits').mkdir(parents=True)
pathlib.Path(re.search(r"docs/audits/\\S+\\.md", prompt).group(0)).write_text(
    'built meanwhile\\n' if {mark}.exists() else 'nothing was built\\n')
print('RESULT: done')
"""
    project.configure(coder=f"{mark}.write_text('')\n{HELLO}", auditor="import re" + waits)
    project.dk("audit", "security")
    project.dk("add", "Greet", "--spec", "Say hello.")

    project.dk("run")

    assert project.merged(report("security")) == "built meanwhile\n"


def test_an_audit_begins_while_a_ticket_is_built(project: Project) -> None:
    mark = "pathlib.Path(sys.argv[0]).with_name('audited')"
    waits = f"""
import time
deadline = time.monotonic() + 5
while time.monotonic() < deadline and not {mark}.exists():
    time.sleep(0.05)
pathlib.Path('greeting.txt').write_text('audited meanwhile' if {mark}.exists() else 'alone')
print('RESULT: done')
"""
    project.configure(coder=waits, auditor=f"{mark}.write_text('')\n{AUDITS}")
    project.dk("add", "Greet", "--spec", "Say hello.")
    project.dk("audit", "security")

    project.dk("run")

    assert project.merged("greeting.txt") == "audited meanwhile"


TOOLS = '[audit]\ntools = ["cargo-audit", "gitleaks"]\n'


def test_an_auditor_is_told_which_tools_the_project_expects(project: Project) -> None:
    seen = "pathlib.Path(sys.argv[0]).with_name('brief.txt').write_text(prompt)\n"
    project.configure(coder=HELLO, auditor=seen + AUDITS, settings=TOOLS)
    project.dk("audit", "security")

    project.dk("run")

    told = (project.root.parent / "tools" / "brief.txt").read_text()
    assert "cargo-audit, gitleaks" in told and len(told.split()) < 300


def test_an_auditor_recommends_the_tools_this_project_should_have(project: Project) -> None:
    told = brief(project, "security")

    assert "recommend" in told and "on the web" in told and "how to install" in told
    # Twelve tools came as one list, most of no use to that audit's findings: none installed.
    assert "first, apart, those this audit lacked and what each would\nhave shown" in told
    assert "only they go in the `[audit]` line" in told
    assert "[audit]" in told, "where the user would list them"
    assert "expects" not in told, "no tools were listed for this project"


def test_an_audit_of_the_tests_breaks_the_code_to_see_whether_they_notice(project: Project) -> None:
    told = brief(project, "tests")

    assert "Break the code on purpose" in told and "no test notices" in told
    for case in ("malformed input", "limits", "fails halfway", "cancelled", "times out"):
        assert case in told, "what no ticket asks anyone to try"
    assert "Name each such case that has no test" in told
    assert "secrets" not in told and report("tests") in told
    assert len(told.split()) < 330


def test_an_auditor_proposes_tickets_for_what_matters_most(project: Project) -> None:
    told = brief(project, "security")

    assert f"--project {project.root} propose" in told
    told = " ".join(told.split())
    # Seventeen audits of a real project proposed 41 tickets; the user gave up 16 of them.
    assert "two at most, or none" in told and "the user decides" in told
    # One asked for stalls under 100 ms, as measured there: a graphics driver cost a day.
    assert "holds only on this computer" in told and "what grows with what" in told


def test_an_auditor_is_told_what_is_already_asked_for_or_was_turned_down(project: Project) -> None:
    seen = "pathlib.Path(sys.argv[0]).with_name('brief.txt').write_text(prompt)\n"
    project.configure(coder=HELLO, auditor=seen + AUDITS)
    project.dk("add", "Greet", "--spec", "Say hello.")
    project.dk("run")
    project.dk("propose", "Rotate the key", "--spec", "a")
    project.dk("propose", "Hide the log", "--spec", "b")
    project.dk("reject", "3", "--note", "no")
    project.dk("audit", "security")

    project.dk("run")

    told = (project.root.parent / "tools" / "brief.txt").read_text()
    assert "Rotate the key; Hide the log" in told
    assert "Greet" not in told, "what is merged can be found wanting again"
    assert "Security audit;" not in told and "; Security audit" not in told


def test_a_new_report_takes_the_place_of_the_earlier_ones_of_its_audit(project: Project) -> None:
    """A project that audited every night kept 39 reports, close to half of all it had to
    read, and each one made the report before it of no use."""
    kept = (
        "2026-01-02-performance-audit.md",
        "2026-01-02-security-audit-of-web.md",
        "2026-01-02-kernel-security-audit.md",  # somebody's own, not this audit's
        "notes.md",
    )
    (project.root / "docs/audits").mkdir(parents=True)
    for name in ("2026-01-01-security-audit.md", "2026-01-02-security-audit.md", *kept):
        (project.root / "docs/audits" / name).write_text("# Earlier\n")
    project.git("add", "-A")
    project.git("commit", "-qm", "earlier reports")
    project.configure(coder=HELLO, auditor=AUDITS)

    project.dk("audit", "security")
    project.dk("run")

    assert project.merged(report("security")) == "# Findings\n- high: the password is logged\n"
    assert project.merged("docs/audits/2026-01-01-security-audit.md") is None
    assert project.merged("docs/audits/2026-01-02-security-audit.md") is None
    for name in kept:
        assert project.merged(f"docs/audits/{name}") == "# Earlier\n", name


def test_an_auditor_that_writes_no_report_leaves_the_earlier_one(project: Project) -> None:
    (project.root / "docs/audits").mkdir(parents=True)
    (project.root / "docs/audits/2026-01-01-security-audit.md").write_text("# Earlier\n")
    project.git("add", "-A")
    project.git("commit", "-qm", "an earlier report")
    project.configure(coder=HELLO, auditor="print('RESULT: done')")

    project.dk("audit", "security")
    project.dk("run")

    assert project.merged("docs/audits/2026-01-01-security-audit.md") == "# Earlier\n"
