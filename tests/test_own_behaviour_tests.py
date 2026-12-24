"""While behaviour tests wait for the user, the user writes scenarios of their own from the
page, changes those there are, and removes them saying why; what they approve is what is
built, and what they send back is what the test-writer starts from."""

from __future__ import annotations

from typing import Any

import pytest
from conftest import Project, Site, on_a_server
from test_behaviour_tests import APPROVED_TEXT, HELLO, TESTER
from test_page_orders import order

from dk import behaviour

pytestmark = on_a_server
FILE = "features/greet.feature"
RUDE = "  Scenario: Rude\n    Then it says nothing\n"
WARM = "  Scenario: Warm\n    Then it says hello there\n"
# Keep what they were told; the coder also what the behaviour tests said when it started.
CODER = f"""
tools = pathlib.Path(sys.argv[0]).parent
(tools / 'coder.txt').write_text(prompt)
seen = pathlib.Path('{FILE}')
(tools / 'seen.txt').write_text(seen.read_text() if seen.exists() else 'none')
{HELLO}"""
# Writes a first version; sent back, adds a scenario to what it finds.
ADDS = f"""
file = pathlib.Path('{FILE}')
if 'must change' in prompt:
    pathlib.Path(sys.argv[0]).with_name('tester.txt').write_text(prompt)
    found = file.read_text() if file.exists() else 'Feature: Greeting\\n'
    file.write_text(found + {WARM!r})
    print('RESULT: done')
else:
    exec({TESTER!r})
"""


def waiting(project: Project, **others: str) -> None:
    """A ticket whose behaviour tests, one scenario called Polite, wait for the user."""
    project.configure(**{"coder": CODER, "tester": ADDS, **others})
    project.dk("add", "Greet", "--spec", "Say hello.", "--epic", "Manners")
    project.dk("run")


def changed(project: Project, did: str, text: str, title: str, **more: Any) -> tuple[int, str]:
    """What the page asks when the user leaves the file saying `text`."""
    asked = {"do": "scenario", "ticket": 1, "file": FILE, "text": text, "title": title}
    asked["was"] = behaviour.texts(project.tickets(), 1).get(FILE, "")
    status, answer = order(project, **{"did": did, **asked, **more})
    return status, answer.get("said") or answer["error"]


def told(project: Project, who: str) -> str:
    return (project.root.parent / "tools" / f"{who}.txt").read_text()


def file_of(site: Site) -> dict[str, Any]:
    found: dict[str, Any]
    (found,) = site("/api/ticket/1")["tests"]
    return found


def test_a_scenario_the_user_writes_is_built_with_the_others(project: Project, site: Site) -> None:
    waiting(project)

    status, _ = changed(project, "written", APPROVED_TEXT + RUDE, "Rude")
    before = file_of(site)
    approved = order(project, do="approve", ticket=1)
    project.dk("run")

    assert status == 200
    assert (before["text"], before["was"]) == (APPROVED_TEXT + RUDE, APPROVED_TEXT)
    assert before["marks"] == {"Rude": {"did": "written", "was": "", "why": ""}}
    assert approved[0] == 200 and "code" in approved[1]["said"]
    assert told(project, "seen") == APPROVED_TEXT + RUDE
    assert "I wrote the scenario “Rude” myself" in told(project, "coder")
    assert project.merged(FILE) == APPROVED_TEXT + RUDE
    assert project.merged("greeting.txt") == "hello\n"
    after = file_of(site)
    assert (after["text"], after["marks"]) == (APPROVED_TEXT + RUDE, {})
    assert "scenario written by the user: Rude" in project.dk("show", "1")


def test_a_scenario_is_removed_with_the_reason_the_agents_read(
    project: Project, site: Site
) -> None:
    waiting(project)
    changed(project, "written", APPROVED_TEXT + RUDE, "Rude")
    left = APPROVED_TEXT.partition("  Scenario")[0] + RUDE

    refused = changed(project, "removed", left, "Polite")
    status, _ = changed(project, "removed", left, "Polite", why="nobody greets so")
    marks = file_of(site)["marks"]
    order(project, do="approve", ticket=1)
    notes = site("/api/ticket/1")["notes"]
    project.dk("run")

    assert refused[0] == 400 and "say why" in refused[1]
    assert status == 200
    assert marks["Polite"] == {"did": "removed", "was": "Polite", "why": "nobody greets so"}
    assert "I removed the scenario “Polite”: nobody greets so" in told(project, "coder")
    assert project.merged(FILE) == left
    ((note),) = notes
    assert note["by"] == "the user" and note["at"], "it is among the notes, with its time"
    assert "“Polite”: nobody greets so" in note["text"]


def test_a_scenario_the_user_changes_is_the_one_built(project: Project, site: Site) -> None:
    waiting(project)
    first = APPROVED_TEXT.replace("Polite", "Kind")
    second = first.replace("Kind", "Kinder")

    changed(project, "changed", first, "Polite", name="Kind")
    changed(project, "changed", second, "Kind", name="Kinder")
    marks = file_of(site)["marks"]
    order(project, do="approve", ticket=1)
    project.dk("run")

    assert marks == {"Kinder": {"did": "changed", "was": "Polite", "why": ""}}
    assert "I changed the scenario “Kinder” myself" in told(project, "coder")
    assert project.merged(FILE) == second


def test_a_changed_scenario_that_is_removed_is_known_by_its_first_name(
    project: Project, site: Site
) -> None:
    waiting(project)
    changed(project, "changed", APPROVED_TEXT.replace("Polite", "Kind"), "Polite", name="Kind")

    changed(project, "removed", "", "Kind", why="not asked for")

    marks = {"Polite": {"did": "removed", "was": "Polite", "why": "not asked for"}}
    assert (file_of(site)["text"], file_of(site)["marks"]) == ("", marks)


def test_a_new_scenario_is_not_taken_for_a_removed_one_that_had_its_name(
    project: Project, site: Site
) -> None:
    waiting(project)
    kind = APPROVED_TEXT.replace("Polite", "Kind")
    changed(project, "changed", kind, "Polite", name="Kind")
    changed(project, "written", kind + RUDE.replace("Rude", "Polite"), "Polite")

    changed(project, "removed", RUDE.replace("Rude", "Polite"), "Kind", why="not asked for")

    assert file_of(site)["marks"] == {"Polite": {"did": "written", "was": "", "why": ""}}


def test_a_change_made_to_what_the_file_no_longer_says_is_refused(
    project: Project, site: Site
) -> None:
    """The page sends the file whole: of two scenarios saved one right after the other, the
    second order had been made without the first, and took it out of the file."""
    waiting(project)
    changed(project, "written", APPROVED_TEXT + RUDE, "Rude")

    late = changed(project, "written", APPROVED_TEXT + WARM, "Warm", was=APPROVED_TEXT)

    assert late == (400, "these tests changed meanwhile: look at them, and save it again")
    assert (file_of(site)["text"], [*file_of(site)["marks"]]) == (APPROVED_TEXT + RUDE, ["Rude"])


@pytest.mark.parametrize("undone", ["put back", "taken back", "as it was"])
def test_what_the_user_undoes_leaves_no_trace_in_the_ticket(
    project: Project, site: Site, undone: str
) -> None:
    waiting(project)
    if undone == "put back":
        changed(project, "removed", "", "Polite", why="a slip")
        changed(project, "put back", f"{APPROVED_TEXT}\n", "Polite")
    elif undone == "taken back":
        changed(project, "written", APPROVED_TEXT + RUDE, "Rude")
        changed(project, "changed", APPROVED_TEXT + RUDE.replace("Rude", "Bad"), "Rude", name="Bad")
        status, _ = changed(project, "removed", f"{APPROVED_TEXT}\n", "Bad")
        assert status == 200, "nobody needs to be told why the user takes back their own"
    else:
        changed(project, "changed", APPROVED_TEXT.replace("Pol", "Imp"), "Polite", name="Impite")
        changed(project, "changed", APPROVED_TEXT, "Impite", name="Polite")

    now = file_of(site)
    order(project, do="approve", ticket=1)

    assert (now["text"], now["marks"]) == (APPROVED_TEXT, {})
    assert site("/api/ticket/1")["step"] == "code", "it goes on at once: nothing has to be written"
    assert site("/api/ticket/1")["notes"] == []


def test_a_ticket_left_with_no_scenario_goes_on_without_behaviour_tests(
    project: Project, site: Site
) -> None:
    waiting(project)
    changed(project, "removed", "", "Polite", why="nothing here can be seen")

    order(project, do="approve", ticket=1)
    project.dk("run")

    ticket = site("/api/ticket/1")
    assert (ticket["kind"], ticket["behaviour"], ticket["tests"]) == ("done", False, [])
    assert told(project, "seen") == "none" and project.merged(FILE) is None
    assert "no behaviour tests: the user left none" in project.dk("show", "1")


def test_a_run_cut_as_it_wrote_what_the_user_left_goes_on(project: Project, site: Site) -> None:
    waiting(project)
    changed(project, "removed", "", "Polite", why="nothing here can be seen")
    order(project, do="approve", ticket=1)
    (project.root / ".devkit" / "work" / "ticket-1" / FILE).unlink()  # as far as it came

    project.dk("run")

    assert "#1 done" in project.dk("status") and project.merged(FILE) is None


def test_sent_back_the_test_writer_starts_from_what_the_user_left(
    project: Project, site: Site
) -> None:
    waiting(project)
    changed(project, "written", APPROVED_TEXT + RUDE, "Rude")

    order(project, do="reject", ticket=1, note="one more must change it all")
    project.dk("run")

    now = file_of(site)
    assert (now["text"], now["marks"]) == (APPROVED_TEXT + RUDE + WARM, {}), "they wait again"
    assert site("/api/ticket/1")["kind"] == "yours"
    assert "I wrote the scenario “Rude” myself: keep it" in told(project, "tester")
    order(project, do="approve", ticket=1)
    project.dk("run")
    assert project.merged(FILE) == APPROVED_TEXT + RUDE + WARM


def test_sent_back_with_none_left_what_is_written_next_waits_for_the_user(
    project: Project, site: Site
) -> None:
    waiting(project)
    changed(project, "removed", "", "Polite", why="not this one")

    order(project, do="reject", ticket=1, note="they must change")
    project.dk("run")

    assert site("/api/ticket/1")["kind"] == "yours"
    assert file_of(site)["text"] == "Feature: Greeting\n" + WARM


def test_behaviour_tests_change_only_while_they_wait_for_the_user(
    project: Project, site: Site
) -> None:
    waiting(project)
    unknown = changed(project, "written", RUDE, "Rude", file="../../.bashrc")
    odd = changed(project, "burnt", RUDE, "Rude")
    nameless = changed(project, "written", RUDE, "")
    order(project, do="approve", ticket=1)
    late = changed(project, "written", APPROVED_TEXT + RUDE, "Rude")

    assert [status for status, _ in (unknown, odd, nameless, late)] == [400] * 4
    assert "no behaviour test" in unknown[1] and "no longer change" in late[1]
    assert file_of(site)["text"] == APPROVED_TEXT


def test_once_its_epic_is_trusted_what_the_user_left_is_built(project: Project, site: Site) -> None:
    waiting(project, verifier="print('RESULT: approved')")
    changed(project, "written", APPROVED_TEXT + RUDE, "Rude")
    left = APPROVED_TEXT.partition("  Scenario")[0] + RUDE
    changed(project, "removed", left, "Polite", why="nobody greets so")

    order(project, do="trust", epic="Manners")
    project.dk("run")

    assert project.merged(FILE) == left
    assert "I removed the scenario “Polite”: nobody greets so" in told(project, "coder")


def test_the_terminal_shows_and_approves_what_the_user_left(project: Project, site: Site) -> None:
    waiting(project)
    changed(project, "written", APPROVED_TEXT + RUDE, "Rude")

    shown = project.dk("show", "1")
    said = project.dk("approve", "1")
    waits = site("/api/ticket/1")
    project.dk("run")

    assert "Then it says nothing" in shown
    assert "continue at code" in said
    assert (waits["kind"], waits["editable"]) == ("queued", False)
    assert "approved with the user's own changes" in waits["note"]
    assert project.merged(FILE) == APPROVED_TEXT + RUDE


def test_the_terminal_shows_them_also_where_their_copy_is_not(project: Project, site: Site) -> None:
    """On another computer than the one that wrote them, `dk show` made itself a copy of the
    project, found no such file in it and ended in a traceback."""
    waiting(project)
    copy = project.root / ".devkit" / "work" / "ticket-1"
    project.git("worktree", "remove", "--force", str(copy))
    project.git("branch", "-D", "ticket/1")

    shown = project.dk("show", "1")

    assert "Then it says hello" in shown
    assert not copy.exists()


def test_no_coder_changes_what_the_user_wrote(project: Project, site: Site) -> None:
    meddles = (
        f"if 'put back' not in prompt:\n    pathlib.Path('{FILE}').write_text('Feature: x\\n')"
    )
    waiting(project, coder=f"{meddles}\n{HELLO}")
    changed(project, "written", APPROVED_TEXT + RUDE, "Rude")
    order(project, do="approve", ticket=1)

    project.dk("run")

    assert project.merged(FILE) == APPROVED_TEXT + RUDE
    assert project.dk("show", "1").count("coder-1 started") == 2


def test_the_users_changes_are_kept_while_no_computer_has_written_them(
    project: Project, site: Site
) -> None:
    """Paused before its computer took them in, it waits to be sent on and not for a word they
    have given: it is still what they approved."""
    waiting(project)
    changed(project, "written", APPROVED_TEXT + RUDE, "Rude")
    order(project, do="approve", ticket=1)
    order(project, do="pause", ticket=1)
    paused = site("/api/ticket/1")

    assert (paused["kind"], paused["approval"], paused["editable"]) == ("paused", False, False)
    assert "#1 stopped at approve  Greet  paused by the user" in project.dk("status")
    order(project, do="retry", ticket=1)
    project.dk("run")

    assert project.merged(FILE) == APPROVED_TEXT + RUDE
