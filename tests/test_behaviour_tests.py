"""Behaviour tests are written before the code, approved by the user, and then read-only."""

from __future__ import annotations

import sys
from textwrap import indent

import pytest
from conftest import GIT, Project

from dk.agents import WHO

FEATURE = "Feature: Greeting\\n  Scenario: Polite\\n    Then it says hello\\n"
TESTER = (
    "polite = 'good morning' if 'say good morning' in prompt else 'hello'\n"
    "pathlib.Path('features').mkdir(exist_ok=True)\n"
    f"pathlib.Path('features/greet.feature').write_text('{FEATURE}'.replace('hello', polite))\n"
    "print('RESULT: done')"
)
HELLO = "pathlib.Path('greeting.txt').write_text('hello\\n')\nprint('RESULT: done')"
APPROVED_TEXT = FEATURE.replace("\\n", "\n")


def test_the_ticket_waits_for_the_user_to_read_the_behaviour_tests(project: Project) -> None:
    project.configure(coder=HELLO, tester=TESTER)
    project.dk("add", "Greet", "--spec", "Say hello.")

    project.dk("run")

    shown = project.dk("show", "1")
    assert "#1 stopped at approve" in shown and "dk approve 1" in shown
    assert "features/greet.feature" in shown and "Then it says hello" in shown
    assert "coder-1 started" not in shown


def test_behaviour_tests_wait_for_the_user_whatever_letters_name_their_file(
    project: Project,
) -> None:
    """Git writes “salutaci\\303\\263” for such a name: nothing was found under it, and the
    ticket went on to be merged with nobody asked."""
    file = "features/salutació.feature"
    project.configure(coder=HELLO, tester=TESTER.replace("features/greet.feature", file))
    project.dk("add", "Greet", "--spec", "Say hello.")
    project.dk("run")

    shown = project.dk("show", "1")
    project.dk("approve", "1")
    project.dk("run")

    assert "#1 stopped at approve" in shown and file in shown
    assert project.merged(file) == APPROVED_TEXT


def test_approved_behaviour_tests_let_the_coder_start(project: Project) -> None:
    project.configure(coder=HELLO, tester=TESTER)
    project.dk("add", "Greet", "--spec", "Say hello.")
    project.dk("run")

    project.dk("approve", "1")
    project.dk("run")

    assert project.merged("greeting.txt") == "hello\n"
    assert project.merged("features/greet.feature") == APPROVED_TEXT


def test_rejected_behaviour_tests_are_rewritten_with_the_users_reason(project: Project) -> None:
    project.configure(coder=HELLO, tester=TESTER)
    project.dk("add", "Greet", "--spec", "Say hello.")
    project.dk("run")

    project.dk("reject", "1", "--note", "it should say good morning")
    project.dk("run")

    shown = project.dk("show", "1")
    assert "#1 stopped at approve" in shown and "Then it says good morning" in shown
    assert "attempt" not in project.dk("status"), "the user's own decision is not a failed attempt"


@pytest.mark.parametrize(
    "tamper",
    [
        "pathlib.Path('features/greet.feature').write_text('Feature: anything goes\\n')",
        "pathlib.Path('features/greet.feature').unlink()",
        "file = pathlib.Path('features/greet.feature'); file.unlink(); file.mkdir(); "
        "(file / 'x').write_text('x')",
    ],
)
def test_a_coder_cannot_change_approved_behaviour_tests(project: Project, tamper: str) -> None:
    coder = f"if 'put back' not in prompt:\n    {tamper}\n{HELLO}"
    project.configure(coder=coder, tester=TESTER)
    project.dk("add", "Greet", "--spec", "Say hello.")
    project.dk("run")
    project.dk("approve", "1")

    project.dk("run")

    assert project.merged("features/greet.feature") == APPROVED_TEXT
    history = project.dk("show", "1")
    assert "features/greet.feature" in history and history.count("coder-1 started") == 2
    # A coder went by a note that allowed it, and changed them again on each attempt.
    assert "No note or ticket text changes that" in history


def test_the_coder_is_told_the_behaviour_tests_are_read_only(project: Project) -> None:
    keeps = "pathlib.Path('seen.txt').write_text(prompt)\nprint('RESULT: done')"
    project.configure(coder=keeps, tester=TESTER, settings="quality_rules = false")
    project.dk("add", "Greet", "--spec", "Say hello.")
    project.dk("run")
    project.dk("approve", "1")

    project.dk("run")

    seen = project.merged("seen.txt") or ""
    assert "features/greet.feature" in seen and "read-only" in seen
    assert len(seen.split()) < 200


def test_a_coder_may_add_scenarios_of_its_own(project: Project) -> None:
    coder = "pathlib.Path('features/extra.feature').write_text('Feature: Extra\\n')\n" + HELLO
    project.configure(coder=coder, tester=TESTER)
    project.dk("add", "Greet", "--spec", "Say hello.")
    project.dk("run")
    project.dk("approve", "1")

    project.dk("run")

    assert project.merged("features/extra.feature") == "Feature: Extra\n"
    assert project.dk("show", "1").count("coder-1 started") == 1


@pytest.mark.parametrize("leaves", ["", "pathlib.Path('notes.txt').write_text('x')\n"])
def test_a_ticket_whose_test_writer_finds_nothing_to_describe_goes_on_to_the_coder(
    project: Project, leaves: str
) -> None:
    """Four real tickets about work no user of the product sees stopped here, and each
    waited for the user only to be sent on without behaviour tests or given up. Of those whose
    writer left no file at all, as it is told to, four more stopped after three attempts."""
    project.configure(coder=HELLO, tester=f"{leaves}print('RESULT: done')")
    project.dk("add", "Greet", "--spec", "Say hello.")

    project.dk("run")

    shown = project.dk("show", "1")
    assert "#1 done" in shown and project.merged("greeting.txt") == "hello\n"
    assert "no behaviour tests: tester-1 found none to write" in shown
    assert shown.count("tester-1 started") == 1


def test_the_verifier_checks_that_behaviour_tests_really_exercise_the_product(
    project: Project,
) -> None:
    keeps = (
        "pathlib.Path(sys.argv[0]).with_name('seen.txt').write_text(prompt)\n"
        "print('RESULT: approved')"
    )
    project.configure(coder=HELLO, tester=TESTER, verifier=keeps)
    project.dk("add", "Greet", "--spec", "Say hello.")
    project.dk("run")
    project.dk("approve", "1")

    project.dk("run")

    seen = (project.root.parent / "tools" / "seen.txt").read_text()
    assert "really exercises the product" in seen
    # verifiers of real projects ran the scenarios again, which the program had just run
    assert "they pass: run no behaviour test yourself" in " ".join(seen.split())
    assert len(seen.split()) < 300


def test_only_a_ticket_waiting_for_the_user_can_be_approved_or_rejected(project: Project) -> None:
    project.configure(coder="print('RESULT: question: which?')")
    project.dk("add", "Greet", "--spec", "Say hello.")
    project.dk("run")

    said = project.refused("approve", "1")
    assert "#1 is not waiting for your approval" in said
    assert 'answer what stopped it with: dk retry 1 --note "..."' in said
    assert "#1 has no behaviour tests to send back" in project.refused(
        "reject", "1", "--note", "no"
    )


def test_approved_behaviour_tests_that_turn_out_wrong_can_be_sent_back(project: Project) -> None:
    coder = (
        "wanted = pathlib.Path('features/greet.feature').read_text()\n"
        "if 'good morning' not in wanted:\n"
        "    print('RESULT: blocked: the scenario is wrong'); sys.exit()\n"
        "pathlib.Path('greeting.txt').write_text('good morning\\n'); print('RESULT: done')"
    )
    project.configure(coder=coder, tester=TESTER)
    project.dk("add", "Greet", "--spec", "Greet politely.")
    project.dk("run")
    project.dk("approve", "1")
    project.dk("run")
    assert "#1 stopped at code" in project.dk("status")

    project.dk("reject", "1", "--note", "it should say good morning")
    project.dk("run")
    shown = project.dk("show", "1")
    assert "#1 stopped at approve" in shown and "Then it says good morning" in shown
    project.dk("approve", "1")
    project.dk("run")

    assert project.merged("greeting.txt") == "good morning\n"
    assert "good morning" in (project.merged("features/greet.feature") or "")


def test_sent_back_while_their_writer_is_stopped_the_tests_go_to_that_writer(
    project: Project,
) -> None:
    asks = "if 'morning' in prompt:\n    print('RESULT: question: which language?'); sys.exit()\n"
    project.configure(coder=HELLO, tester=asks + TESTER)
    project.dk("add", "Greet", "--spec", "Greet politely.")
    project.dk("run")
    project.dk("reject", "1", "--note", "it should say good morning")
    project.dk("run")
    assert "#1 stopped at specify" in project.dk("status")

    said = project.dk("reject", "1", "--note", "in English")

    assert "#1 will continue at specify on the next run" in said
    assert "in English" in project.dk("show", "1")


def test_a_later_ticket_changes_what_a_merged_one_had_approved(project: Project) -> None:
    project.configure(coder=HELLO, tester=TESTER)
    project.dk("add", "Greet", "--spec", "Say hello.")
    project.dk("run")
    project.dk("approve", "1")
    project.dk("run")
    assert project.merged("features/greet.feature") == APPROVED_TEXT

    project.dk("add", "Greet early", "--spec", "Make it say good morning.")
    project.dk("run")
    # Sending them back was tried on the later ticket, which had none of its own to send.
    shown = project.dk("show", "2")
    assert "#2 stopped at approve" in shown and "Then it says good morning" in shown
    project.dk("approve", "2")
    project.dk("run")

    assert "good morning" in (project.merged("features/greet.feature") or "")


def test_a_ticket_that_is_still_being_worked_on_cannot_be_sent_back(project: Project) -> None:
    project.configure(coder=HELLO, tester=TESTER)
    project.dk("add", "Greet", "--spec", "Say hello.")
    project.dk("run")
    project.dk("approve", "1")

    assert "#1 is not stopped" in project.refused("reject", "1", "--note", "no")


def the_user(project: Project, *commands: list[str]) -> str:
    """Python of an agent, or of a check, during whose work the user gives these commands."""
    base = [sys.executable, "-m", "dk", "--project", str(project.root)]
    given = [[*base, *command] for command in commands]
    return (
        f"import os, subprocess\nos.environ.pop({WHO!r}, None)\n"
        f"for one in {given}: subprocess.run(one, check=True, stdout=sys.stderr)\n"
    )


SENDS_BACK = (["pause", "1"], ["reject", "1", "--note", "it should say good morning"])


def test_work_whose_behaviour_tests_are_sent_back_meanwhile_is_not_merged(project: Project) -> None:
    """The end of the coder's job took the ticket on from where the user had just moved it."""
    project.configure(coder=the_user(project, *SENDS_BACK) + HELLO, tester=TESTER)
    project.dk("add", "Greet", "--spec", "Say hello.")
    project.dk("run")
    project.dk("approve", "1")

    project.dk("run")

    shown = project.dk("show", "1")
    assert "#1 stopped at approve" in shown and "Then it says good morning" in shown
    assert project.merged("greeting.txt") is None


def test_a_ticket_sent_back_while_its_merge_is_checked_is_not_merged(project: Project) -> None:
    """Its merge is checked, as the project gained something else since it was begun."""
    root = str(project.root)
    commits = "import subprocess\n" + "".join(
        f"subprocess.run({[*GIT, '-C', root, *what]}, check=True, stdout=sys.stderr)\n"
        for what in (["add", "other.txt"], ["commit", "-qm", "meanwhile"])
    )
    coder = f"pathlib.Path({root!r}, 'other.txt').write_text('x')\n{commits}{HELLO}"
    check = "if pathlib.Path('other.txt').exists():\n" + indent(
        the_user(project, *SENDS_BACK), "    "
    )
    project.configure(coder=coder, tester=TESTER, check=check)
    project.dk("add", "Greet", "--spec", "Say hello.")
    project.dk("run")
    project.dk("approve", "1")

    project.dk("run")

    shown = project.dk("show", "1")
    assert "#1 stopped at approve" in shown and "Then it says good morning" in shown
    assert project.merged("greeting.txt") is None


def told_the_tester(project: Project) -> str:
    """What the test-writer of a first ticket was told; it writes one scenario."""
    tester = "pathlib.Path(sys.argv[0]).with_name('brief.txt').write_text(prompt)\n" + TESTER
    project.configure(coder=HELLO, tester=tester)
    project.dk("add", "Greet", "--spec", "Say hello.")
    project.dk("run")
    return (project.root.parent / "tools" / "brief.txt").read_text()


def test_the_test_writer_is_told_to_use_the_projects_own_folder(project: Project) -> None:
    brief = told_the_tester(project)

    assert "where this project keeps them" in brief and "AGENTS.md" in brief


def test_the_test_writer_is_told_that_scenarios_must_stay_true(project: Project) -> None:
    brief = told_the_tester(project)

    assert "stay true" in brief and "later tickets" in brief


def test_the_test_writer_is_told_what_would_stop_the_ticket_later(project: Project) -> None:
    """One approved scenario ran the whole suite from inside it, twice, and no check could
    end in time; another could not be read, a line of its text starting with `Scenarios`."""
    brief = told_the_tester(project)

    assert "No scenario may need the project's whole test suite run" in brief
    assert "No line of free text starts with a Gherkin keyword" in brief
    assert len(brief.split()) < 200


def test_the_test_writer_is_told_not_to_repeat_what_is_already_checked(project: Project) -> None:
    """Of some 180 scenarios in a real trial, fifty or more checked what another already
    did, most of them rows of limit values, each starting a test server."""
    brief = told_the_tester(project)

    assert "write none for what one already checks" in brief
    # Told only to write scenarios, it wrote some for upkeep no user sees; all were refused.
    assert "none when no user of the product would see the change" in brief
    assert "telling cases, not every value" in brief and "the coder tests" in brief
    assert len(brief.split()) < 200


def test_a_test_writer_asked_again_is_told_its_earlier_scenarios_are_its_to_rewrite(
    project: Project,
) -> None:
    first = told_the_tester(project)

    project.dk("reject", "1", "--note", "it should say good morning")
    project.dk("run")

    again = (project.root.parent / "tools" / "brief.txt").read_text()
    assert "yours to rewrite" not in first
    assert "features/greet.feature" in again and "yours to rewrite" in again


def test_a_ticket_written_without_behaviour_tests_goes_straight_to_the_coder(
    project: Project,
) -> None:
    """A ticket that changes nothing a user of the product sees: in a real trial the
    test-writer, with nothing to describe, left an empty file for the user to approve."""
    project.configure(coder=HELLO, tester=TESTER)
    project.dk("add", "Test server", "--spec", "A fixture.", "--no-behaviour-tests")
    project.dk("add", "Greet", "--spec", "Say hello.")

    project.dk("run")

    shown = project.dk("show", "1")
    assert "#1 done" in shown and "tester-1 started" not in shown
    assert "no behaviour tests: decided when the ticket was written" in shown
    assert project.merged("features/greet.feature") is None
    assert "#2 stopped at approve" in project.dk("status"), "other tickets still get theirs"


# The test-writer's one scenario is refused, and it then rightly writes none.
WITHDRAWS = (
    "marker = pathlib.Path(sys.argv[0]).with_name('wrote.txt')\n"
    "feature = pathlib.Path('features/run.feature')\n"
    "if marker.exists():\n"
    "    feature.unlink(missing_ok=True)\n"
    "else:\n"
    "    feature.parent.mkdir(exist_ok=True)\n"
    "    feature.write_text('Feature: Run\\n  Scenario: The suite passes under load\\n')\n"
    "marker.write_text('once'); print('RESULT: done')"
)
REFUSES_SCENARIOS = (
    "vetting = 'not yet shown to the user' in prompt\n"
    "print('RESULT: rejected: it is about the test run' if vetting else 'RESULT: approved')"
)


def test_a_ticket_whose_scenarios_were_all_refused_goes_on_without_them(
    project: Project,
) -> None:
    """A real ticket made an approved scenario reliable under load, which no user of the
    product sees. Its one scenario was refused, the test-writer then wrote none, and the
    ticket ran out of attempts with no way left but to cancel it and write it again."""
    project.configure(coder=HELLO, tester=WITHDRAWS, verifier=REFUSES_SCENARIOS)
    project.dk("add", "Steady test", "--spec", "Make the timing scenario reliable.")

    project.dk("run")

    shown = project.dk("show", "1")
    assert "#1 done" in shown and project.merged("greeting.txt") == "hello\n"
    assert shown.count("tester-1 started") == 2
    assert project.merged("features/run.feature") is None


def test_a_ticket_stopped_before_its_behaviour_tests_can_be_sent_on_without_them(
    project: Project,
) -> None:
    project.configure(coder=HELLO, tester="print('RESULT: blocked: no user sees this')")
    project.dk("add", "Steady test", "--spec", "Make the timing scenario reliable.")
    project.dk("run")
    assert "#1 stopped at specify" in project.dk("status")

    said = project.dk("retry", "1", "--no-behaviour-tests", "--note", "reliability work")
    project.dk("run")

    assert "#1 will continue without behaviour tests" in said
    shown = project.dk("show", "1")
    assert "#1 done" in shown and project.merged("greeting.txt") == "hello\n"
    assert "no behaviour tests: decided when the ticket was sent on" in shown


@pytest.mark.parametrize("ends", ["done", "blocked: no user sees this"])
def test_scenarios_nobody_approved_do_not_go_on_with_a_ticket_sent_on_without_them(
    project: Project, ends: str
) -> None:
    """A real ticket was sent on without behaviour tests after the verifier refused its
    scenarios; the refused file stayed in its copy, for the coder to remove or to be merged.
    So did one whose test-writer had stopped halfway."""
    drafts = (
        "pathlib.Path('features/draft.feature').write_text('Feature: Draft\\n')\n"
        "pathlib.Path('features/old.feature').write_text('Feature: Changed\\n')\n"
        "pathlib.Path('features/gone.feature').unlink(missing_ok=True)\n"
        f"print('RESULT: {ends}')"
    )
    (project.root / "features").mkdir()
    (project.root / "features" / "old.feature").write_text("Feature: Old\n")
    (project.root / "features" / "gone.feature").write_text("Feature: Kept\n")
    project.git("add", "-A")
    project.git("commit", "-qm", "scenarios an earlier ticket left")
    project.configure(coder=HELLO, tester=drafts, verifier=REFUSES_SCENARIOS)
    project.dk("add", "Steady test", "--spec", "Make the timing scenario reliable.")
    project.dk("run")
    assert "#1 stopped at specify" in project.dk("status")

    project.dk("retry", "1", "--no-behaviour-tests")
    project.dk("run")

    assert "#1 done" in project.dk("status") and project.merged("greeting.txt") == "hello\n"
    assert project.merged("features/draft.feature") is None
    assert project.merged("features/old.feature") == "Feature: Old\n"
    assert project.merged("features/gone.feature") == "Feature: Kept\n"


def test_those_that_other_tickets_brought_stay_when_it_goes_on_without_its_own(
    project: Project,
) -> None:
    """They had come in an update that its test-writer left to resolve, and went from the
    project with its own."""
    (project.root / "features").mkdir()
    (project.root / "features" / "cart.feature").write_text("Feature: Cart\n")
    project.git("add", "features")
    tester = (
        "if 'not that' in prompt:\n"
        "    for name in ('pay', 'draft'):\n"
        "        pathlib.Path(f'features/{name}.feature').write_text('Feature: Mine\\n')\n"
        "    print('RESULT: blocked: no user sees this'); sys.exit()\n"
        "pathlib.Path('features/cart.feature').write_text('Feature: Mine\\n')\n"
        "print('RESULT: done')"
    )
    project.configure(coder=HELLO, tester=tester)
    project.dk("add", "Greet", "--spec", "Say hello.")
    project.dk("run")
    (project.root / "features" / "cart.feature").write_text("Feature: Theirs\n")
    (project.root / "features" / "pay.feature").write_text("Feature: Pay\n")
    project.git("add", "features")
    project.git("commit", "-qm", "another ticket's scenarios")
    project.dk("reject", "1", "--note", "not that")
    project.dk("run")

    project.dk("retry", "1", "--no-behaviour-tests")
    project.dk("run")

    assert "#1 done" in project.dk("status") and project.merged("greeting.txt") == "hello\n"
    assert project.merged("features/cart.feature") == "Feature: Theirs\n"
    assert project.merged("features/pay.feature") == "Feature: Pay\n"
    assert project.merged("features/draft.feature") is None


def test_a_collision_in_code_that_a_test_writer_leaves_is_for_the_coder(project: Project) -> None:
    """It writes no code, and in four tickets of a real project it had the files saved with
    the conflict markers in them. No coder was told."""
    coder = """
if 'say good morning' not in prompt:
    pathlib.Path('README.md').write_text('ours')
elif 'README.md' in prompt:
    pathlib.Path('README.md').write_text('both')
print('RESULT: done')
"""
    check = "sys.exit(pathlib.Path('README.md').read_text() == 'ours')"
    project.configure(coder, check, max_attempts=1, tester=TESTER)
    project.dk("add", "Greet", "--spec", "Say hello.")
    project.dk("run")
    project.dk("approve", "1")
    project.dk("run")
    (project.root / "README.md").write_text("theirs")
    project.git("commit", "-qam", "another ticket")
    project.dk("reject", "1", "--note", "say good morning")
    project.dk("run")

    project.dk("approve", "1")
    project.dk("run")

    assert "#1 done" in project.dk("status") and project.merged("README.md") == "both"


def test_approved_behaviour_tests_are_not_dropped_by_sending_the_ticket_on(
    project: Project,
) -> None:
    project.configure(coder="print('RESULT: question: which language?')", tester=TESTER)
    project.dk("add", "Greet", "--spec", "Say hello.")
    project.dk("run")
    project.dk("approve", "1")
    project.dk("run")
    assert "#1 stopped at code" in project.dk("status")

    refused = project.refused("retry", "1", "--no-behaviour-tests")

    assert "#1 is past its behaviour tests" in refused and "dk reject 1" in refused


def test_a_ticket_is_sent_on_without_behaviour_tests_only_once_nobody_writes_them(
    project: Project,
) -> None:
    """Allowed meanwhile, those being written were kept read-only and merged: nobody was asked."""
    without = ("retry", "1", "--no-behaviour-tests")
    command = [sys.executable, "-m", "dk", "--project", str(project.root), *without]
    meanwhile = (
        f"said = subprocess.run({command}, capture_output=True, text=True).stdout\n"
        "pathlib.Path(sys.argv[0]).with_name('said.txt').write_text(said)\n"
    )
    tester = the_user(project, ["pause", "1"]) + meanwhile + TESTER
    project.configure(coder=HELLO, tester=tester)
    project.dk("add", "Greet", "--spec", "Say hello.")

    project.dk("run")
    said = (project.root.parent / "tools" / "said.txt").read_text()
    project.dk(*without)
    project.dk("run")

    assert "#1: tester-1 is at work on its behaviour tests" in said
    assert "#1 done" in project.dk("status") and project.merged("greeting.txt") == "hello\n"
    assert project.merged("features/greet.feature") is None


def test_a_ticket_paused_before_anybody_began_it_goes_on_without_behaviour_tests(
    project: Project,
) -> None:
    project.configure(coder=HELLO, tester=TESTER)
    project.dk("add", "Greet", "--spec", "Say hello.")
    project.dk("pause", "1")

    project.dk("retry", "1", "--no-behaviour-tests")
    project.dk("run")

    assert "#1 done" in project.dk("status") and project.merged("greeting.txt") == "hello\n"
    assert project.merged("features/greet.feature") is None


IN_TURN = (
    "pathlib.Path('log.txt').open('a').write(prompt.split('Ticket #')[1][0])\nprint('RESULT: done')"
)


def test_tickets_without_behaviour_tests_are_still_built_one_on_the_other(
    project: Project,
) -> None:
    project.configure(coder=IN_TURN, tester=TESTER)
    project.dk("add", "First", "--spec", "a", "--no-behaviour-tests")
    project.dk("add", "Second", "--spec", "b", "--no-behaviour-tests")

    project.dk("run")

    assert project.merged("log.txt") == "12"
    assert project.dk("show", "2").count("coder-1 started") == 1
