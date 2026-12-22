"""A lesson is weighed once enough tickets came after it: a verifier counts the rejections it
was to prevent before and after, and the auditor takes out or rewrites one that did not help."""

from __future__ import annotations

import pytest
from conftest import Project
from test_lessons import LEARNS, LESSON, WRITES, kept, told

from dk import lessons

OLD = "- [coder] Bow before greeting. Prevents: a greeting without a bow. (#1)\n"
NEW = "- [coder] Bow twice. Prevents: a greeting without a bow. (#2, #3)\n"
# A verifier that keeps what it is asked to weigh and answers with what the test names.
WEIGHS = """
tools = pathlib.Path(sys.argv[0]).parent
if prompt.startswith('You weigh'):
    (tools / 'weigher.txt').write_text(prompt)
    print('RESULT: VERDICT')
else:
    print('RESULT: approved')
"""
UNHELPFUL = "rejected: Bow before greeting: 1 before, 2 after"


@pytest.fixture
def two_tickets_are_enough(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(lessons, "ENOUGH", 2)


pytestmark = pytest.mark.usefixtures("two_tickets_are_enough")


def built(project: Project, tickets: int, verdict: str = "approved", **others: str) -> None:
    """A project with an epic of merged tickets, which learnt one lesson after the first."""
    learns = LEARNS.replace(repr(LESSON), repr(NEW))
    team = {"coder": WRITES, "verifier": WEIGHS.replace("VERDICT", verdict), "auditor": learns}
    project.configure(**{**team, **others})
    for number in range(tickets):
        project.dk("add", f"Greet {number}", "--spec", "Say hello.", "--epic", "Manners")
        if number < 2:  # the lesson is learnt between the first and the others
            project.dk("run")
        if not number:
            project.tickets().learn(OLD.strip())
    project.dk("run")


def test_a_lesson_enough_tickets_came_after_is_weighed_by_a_verifier(project: Project) -> None:
    built(project, tickets=3)

    said = project.dk("close", "Manners")
    project.dk("run")

    assert "#4 written" in said
    brief = told(project, "weigher")
    assert OLD.strip() in brief
    assert "before, 1 tickets: 1\n  after, 2 tickets: 2 3\n" in brief
    for part in (
        "for n in NUMBERS",
        "show $n",
        "grep 'rejected the '",
        "Prevents:",
        "half",
        "one of them left out",
    ):
        assert part in brief
    for part in ("thrown away", "write nothing outside it"):
        assert part in brief
    assert "RESULT: approved" in brief and "RESULT: rejected" in brief
    assert len(brief.split()) < 300


def test_the_auditor_is_told_which_lessons_did_not_help(project: Project) -> None:
    built(project, tickets=3, verdict=UNHELPFUL)
    project.dk("close", "Manners")

    project.dk("run")

    brief = told(project, "learner")
    assert "Bow before greeting: 1 before, 2 after" in brief
    for part in ("did not help", "take it out", "Prevents:"):
        assert part in brief
    assert len(brief.split()) < 330
    assert kept(project) == [NEW.strip()]
    assert "Bow before greeting: 1 before, 2 after" in project.dk("show", "4")


def test_lessons_that_helped_in_an_epic_without_trouble_ask_nothing_of_the_auditor(
    project: Project,
) -> None:
    built(project, tickets=3)
    project.dk("close", "Manners")

    project.dk("run")

    assert "#4 done  Lessons of Manners" in project.dk("status")
    assert not (project.root.parent / "tools" / "learner.txt").exists()
    assert kept(project) == [OLD.strip()]


def test_a_lesson_too_few_tickets_came_after_is_not_weighed(project: Project) -> None:
    built(project, tickets=2)

    said = project.dk("close", "Manners")

    assert "nothing was rejected, blocked or asked" in said
    assert "#3" not in project.dk("status")


def test_a_ticket_not_given_a_lesson_is_not_one_that_came_after_it(project: Project) -> None:
    """Of many lessons a ticket is given five: counted on tickets whose agents never saw
    it, a lesson would be found to help or not by what it had no part in."""
    project.configure(coder=WRITES, verifier=WEIGHS, auditor=LEARNS)
    project.dk("add", "Greet 0", "--spec", "Say hello.", "--epic", "Manners")
    project.dk("run")
    project.tickets().learn(OLD.strip().replace("[coder]", "[tester]"))  # nobody tests here
    for number in (1, 2):
        project.dk("add", f"Greet {number}", "--spec", "Say hello.", "--epic", "Manners")
    project.dk("run")

    said = project.dk("close", "Manners")

    assert "nothing was rejected, blocked or asked" in said


def test_a_young_lesson_is_left_alone_while_those_of_the_epic_are_drawn(project: Project) -> None:
    asks = "if 'in English' not in prompt:\n    print('RESULT: question: which language?')\n"
    built(project, tickets=2, coder=asks + "    sys.exit()\n" + WRITES)
    project.dk("retry", "1", "--note", "in English")
    project.dk("retry", "2", "--note", "in English")
    project.dk("run")
    project.dk("close", "Manners")

    project.dk("run")

    assert not (project.root.parent / "tools" / "weigher.txt").exists()
    assert "Old enough to weigh" not in told(project, "learner")
    assert kept(project) == [NEW.strip()]


def test_a_ticket_given_up_is_not_one_that_came_after(project: Project) -> None:
    built(project, tickets=2)
    project.dk("add", "Curtsy", "--spec", "Curtsy.", "--epic", "Manners")
    project.dk("cancel", "3")

    said = project.dk("close", "Manners")

    assert "nothing was rejected, blocked or asked" in said


def asked(project: Project) -> None:
    """Closing Manners has written #5, which is to weigh the lesson on #3 and #4."""
    built(project, tickets=3)
    project.dk("add", "Wave", "--spec", "Wave.", "--epic", "Gestures")
    project.dk("run")
    project.dk("close", "Manners")


def test_lessons_being_weighed_are_not_weighed_again_for_another_epic(project: Project) -> None:
    """On a real project four epics were closed at once: each would have had the same
    lessons weighed, and its auditor take the same ones out."""
    asked(project)

    said = project.dk("close", "Gestures")

    assert "nothing was rejected, blocked or asked" in said
    assert "Lessons of Gestures" not in project.dk("status")


def weighed_once(project: Project) -> None:
    """The lesson was weighed on #3 and #4."""
    asked(project)
    project.dk("run")


def test_a_lesson_weighed_is_left_until_as_many_new_tickets_were_given_it(
    project: Project,
) -> None:
    """Weighed at every close on its last tickets, the same ones again and again, two real
    projects weighed lessons 752 times in ten days and took 24 out, some that had passed
    twelve times: one doubtful ticket was counted until it decided."""
    weighed_once(project)
    project.dk("add", "Nod", "--spec", "Nod.", "--epic", "Gestures")
    project.dk("run")

    said = project.dk("close", "Gestures")

    assert "nothing was rejected, blocked or asked" in said
    assert "Lessons of Gestures" not in project.dk("status")


def test_a_lesson_is_weighed_again_on_the_tickets_given_it_since(project: Project) -> None:
    weighed_once(project)
    for title in ("Nod", "Smile", "Wink"):
        project.dk("add", title, "--spec", "Do so.", "--epic", "Gestures")
    project.dk("run")

    said = project.dk("close", "Gestures")
    project.dk("run")

    assert "#9 written" in said
    assert "before, 1 tickets: 1\n  after, 2 tickets: 7 8\n" in told(project, "weigher")


def test_a_weighing_given_up_is_not_one_that_was_done(project: Project) -> None:
    asked(project)
    project.dk("cancel", "5")

    said = project.dk("close", "Gestures")

    assert "#6 written" in said
