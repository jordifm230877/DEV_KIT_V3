"""When an epic closes, the auditor draws the lessons of what was rejected, blocked or asked
in it and the verifier checks them. They are kept where the ticket list is, and those who write
tests or code are given the ones of their role with each ticket."""

from __future__ import annotations

from conftest import Project
from test_close_suite import suite

from dk import lessons

HELLO = "pathlib.Path('greeting.txt').write_text('hello\\n')\nprint('RESULT: done')"
LESSON = "- [coder] Bow before greeting. Prevents: a greeting without a bow. (#1, #2)\n"
# A verifier that sends the product back once, and keeps what it is told about lessons.
REJECTS_ONCE = """
tools = pathlib.Path(sys.argv[0]).parent
if 'lessons' in prompt.splitlines()[0]:
    (tools / 'checker.txt').write_text(prompt)
    print('RESULT: approved')
elif (tools / 'seen').exists():
    print('RESULT: approved')
else:
    (tools / 'seen').touch()
    print('RESULT: rejected: it does not bow')
"""
# An auditor that looks at the ticket it is pointed at, writes a lesson and meddles.
LEARNS = f"""
import re, shlex, subprocess
tools = pathlib.Path(sys.argv[0]).parent
with (tools / 'learner.txt').open('a') as told:
    told.write(prompt)
dk = shlex.split(re.search(r'`(.+) show N`', prompt)[1])
looked = subprocess.run([*dk, 'show', '1'], capture_output=True, text=True).stdout
(tools / 'looked.txt').write_text(looked)
file = pathlib.Path('docs/lessons.md')
file.parent.mkdir(exist_ok=True)
file.write_text({LESSON!r})
pathlib.Path('README.md').write_text('meddled\\n')
print('RESULT: done')
"""


def told(project: Project, name: str) -> str:
    return (project.root.parent / "tools" / f"{name}.txt").read_text()


def kept(project: Project) -> list[str]:
    """The lessons the project keeps, as `dk lessons` shows them without their place and day."""
    return ["- " + line.split(". ", 1)[1].rsplit("  ", 1)[0] for line in lessons_shown(project)]


def lessons_shown(project: Project) -> list[str]:
    return [line for line in project.dk("lessons").splitlines() if line[:1].isdigit()]


def rejected_once(project: Project, **others: str) -> None:
    """An epic with one ticket, merged after the verifier sent it back once."""
    project.configure(**{"coder": HELLO, "verifier": REJECTS_ONCE, **others})
    project.dk("add", "Greet", "--spec", "Say hello.", "--epic", "Manners")
    project.dk("run")


def test_closing_an_epic_has_the_lessons_of_what_went_wrong_in_it_kept(project: Project) -> None:
    rejected_once(project, auditor=LEARNS)

    said = project.dk("close", "Manners")
    project.dk("run")

    assert "Manners closed" in said and "#2 written" in said
    assert kept(project) == [LESSON.strip()]
    assert project.merged("docs/lessons.md") is None, "no file of them joins the project"
    assert project.merged("README.md") == "demo\n", "only the lessons are kept"
    assert "#2 done  Lessons of Manners" in project.dk("status")
    assert "kept 1 lessons, took out 0" in project.dk("show", "2")
    assert "rejected the work: it does not bow" in told(project, "looked")


def test_the_auditor_is_told_where_to_look_and_how_few_lessons_to_write(project: Project) -> None:
    rejected_once(project, auditor=LEARNS)
    project.dk("close", "Manners")

    project.dk("run")

    brief = told(project, "learner")
    assert "epic Manners" in brief and "#1" in brief
    for part in ("docs/lessons.md", "at most three", "or none", "AGENTS.md", "40 words", "[coder]"):
        assert part in brief
    assert "more than one ticket" in brief and "two at least" in brief
    assert "RESULT: done" in brief and len(brief.split()) < 300


def test_a_lesson_is_asked_for_in_words_a_later_ticket_can_follow(project: Project) -> None:
    """On a real project one model wrote the lessons and checked them: 19 of 42 named a file
    or a path of the tickets they came from, and were given to few tickets, or to many they
    had nothing to do with. Another model, told the same, named one in 7 of 56."""
    rejected_once(project, auditor=LEARNS)
    project.dk("close", "Manners")

    project.dk("run")

    for who in ("learner", "checker"):
        assert "only its tickets touched" in " ".join(told(project, who).split())


def test_the_verifier_checks_each_lesson_against_what_happened(project: Project) -> None:
    rejected_once(project, auditor=LEARNS)
    project.dk("close", "Manners")

    project.dk("run")

    brief = told(project, "checker")
    assert f"Added:\n{LESSON}" in brief and "git diff" not in brief
    for part in ("show N", "happened on each", "concretely", "AGENTS.md", "more than three"):
        assert part in brief
    assert "RESULT: rejected" in brief and len(brief.split()) < 300


def test_lessons_the_verifier_rejects_go_back_to_the_auditor(project: Project) -> None:
    doubts = REJECTS_ONCE.replace(
        "    print('RESULT: approved')\nelif",
        "    again = (tools / 'doubted').exists()\n    (tools / 'doubted').touch()\n"
        "    print('RESULT: approved' if again else 'RESULT: rejected: too vague')\nelif",
    )
    rejected_once(project, auditor=LEARNS, verifier=doubts)
    project.dk("close", "Manners")

    project.dk("run")

    assert "rejected the lessons: too vague" in told(project, "learner")
    assert kept(project) == [LESSON.strip()]


LONG = "- [coder] " + "word " * 36 + "(#1, #2)\n"  # 40 words: the role and the tickets count


def test_a_lesson_longer_than_it_may_be_is_not_kept(project: Project) -> None:
    """Every agent of its role may be given it with a ticket: a file of notes that nothing
    held short had reached 13,500 words."""
    rejected_once(project, auditor=LEARNS.replace(repr(LESSON), repr(LONG.replace("(", "word ("))))
    project.dk("close", "Manners")

    project.dk("run")

    assert kept(project) == []
    shown = project.dk("show", "2")
    assert "has 41 words and may have 40" in shown
    assert "checker.txt" not in [file.name for file in (project.root.parent / "tools").iterdir()]


def test_a_lesson_just_as_long_as_it_may_be_is_kept(project: Project) -> None:
    rejected_once(project, auditor=LEARNS.replace(repr(LESSON), repr(LONG)))
    project.dk("close", "Manners")

    project.dk("run")

    assert kept(project) == [LONG.strip()]


def test_a_lesson_that_does_not_say_whose_it_is_is_not_kept(project: Project) -> None:
    unowned = LESSON.replace("[coder] ", "")
    rejected_once(project, auditor=LEARNS.replace(repr(LESSON), repr(unowned)))
    project.dk("close", "Manners")

    project.dk("run")

    assert kept(project) == []
    assert "[tester], [coder] or [tester, coder]" in project.dk("show", "2")


def test_a_lesson_that_comes_from_one_ticket_is_not_kept(project: Project) -> None:
    """On a real project 13 of the 25 lessons of four days named one ticket, and most were
    that ticket's fix told again: later tickets were given them 30 times, and 5 times one
    was about what the ticket did. The lessons kept before are left as they are."""
    once = LESSON.replace("(#1, #2)", "(#1)")
    rejected_once(project, auditor=LEARNS.replace(repr(LESSON), repr(once)))
    project.dk("close", "Manners")

    project.dk("run")

    assert kept(project) == []
    assert "comes from two tickets at least" in project.dk("show", "2")


def test_the_auditor_starts_from_the_lessons_kept_and_what_it_takes_out_goes(
    project: Project,
) -> None:
    old = "- [tester] Curtsy. Prevents: a stiff greeting. (#1)"
    sees = "pathlib.Path(sys.argv[0]).with_name('given.txt').write_text("
    sees += "pathlib.Path('docs/lessons.md').read_text())\n"
    rejected_once(project, auditor=sees + LEARNS)
    project.tickets().learn(old)
    project.dk("close", "Manners")

    project.dk("run")

    assert told(project, "given") == old + "\n"
    assert f"Taken out:\n{old}\n" in told(project, "checker")
    assert kept(project) == [LESSON.strip()]
    assert f"took out: {old}" in project.dk("show", "2"), "nothing else remembers it"


def test_a_file_of_lessons_left_in_the_project_is_not_read(project: Project) -> None:
    """Three real projects kept their lessons in `docs/lessons.md` when the list took them."""
    (project.root / "docs").mkdir()
    (project.root / "docs" / "lessons.md").write_text("- [coder] Stale. Prevents: x. (#9)\n")
    project.git("add", "docs")
    project.git("commit", "-qm", "lessons")
    keeps = "pathlib.Path(sys.argv[0]).with_suffix('.txt').write_text(prompt)\n"
    rejected_once(project, coder=keeps + HELLO, auditor="print('RESULT: done')")
    project.dk("close", "Manners")

    project.dk("run")

    assert kept(project) == [] and "Stale" not in told(project, "coder")
    assert "found no lesson to keep" in project.dk("show", "2")
    assert not (project.root.parent / "tools" / "checker.txt").exists(), "nothing to check"


def test_the_user_takes_a_lesson_out_by_its_place(project: Project) -> None:
    project.configure(coder=HELLO)
    for name in ("Bow", "Curtsy", "Wave"):
        project.tickets().learn(f"- [coder] {name}. Prevents: x. (#1)")

    said = project.dk("lessons", "--remove", "2")

    assert "Curtsy" in said
    assert [line[:16] for line in lessons_shown(project)] == [
        "1. [coder] Bow. ",
        "2. [coder] Wave.",
    ]
    assert "there is no lesson 3" in project.refused("lessons", "--remove", "3")


def test_an_auditor_that_finds_no_lesson_ends_it_there(project: Project) -> None:
    rejected_once(project, auditor="print('RESULT: done')")
    project.dk("close", "Manners")

    project.dk("run")

    assert "#2 done  Lessons of Manners" in project.dk("status")
    assert "found no lesson to keep" in project.dk("show", "2")
    assert not (project.root.parent / "tools" / "checker.txt").exists(), "nothing to check"


def test_an_epic_where_nothing_went_wrong_has_no_lessons_drawn(project: Project) -> None:
    writes = "pathlib.Path('said.txt').write_text(prompt)\nprint('RESULT: done')"
    project.configure(coder=writes, verifier=REJECTS_ONCE, auditor=LEARNS)
    project.dk("add", "Greet", "--spec", "Say hello.", "--epic", "Another, where it went wrong")
    project.dk("add", "Bow", "--spec", "Bow.", "--epic", "Manners")
    project.dk("run")

    said = project.dk("close", "Manners")

    assert "nothing was rejected, blocked or asked" in said
    assert "#3" not in project.dk("status")


def test_a_ticket_where_an_agent_had_to_ask_is_one_to_learn_from(project: Project) -> None:
    asks = "if 'in English' not in prompt:\n    print('RESULT: question: which language?')\n"
    asks += "    sys.exit()\n" + HELLO
    project.configure(coder=asks, auditor=LEARNS)
    project.dk("add", "Greet", "--spec", "Say hello.", "--epic", "Manners")
    project.dk("run")
    project.dk("retry", "1", "--note", "in English")
    project.dk("run")

    assert "#2 written" in project.dk("close", "Manners")


def test_without_an_auditor_no_lessons_are_drawn(project: Project) -> None:
    rejected_once(project)

    said = project.dk("close", "Manners")

    assert "Manners closed" in said and "#2" not in said


def test_lessons_are_drawn_once_the_whole_test_suite_has_passed(project: Project) -> None:
    project.configure(
        coder=HELLO,
        verifier=REJECTS_ONCE,
        auditor=LEARNS.replace("(#1, #2)", "(#1, #2) "),
        settings=suite(project, needs_cake=False),
    )
    project.dk("add", "Greet", "--spec", "Say hello.", "--epic", "Manners")
    project.dk("run")
    project.dk("close", "Manners")

    project.dk("run")

    status = project.dk("status")
    assert "Manners  closed" in status and "#3 done  Lessons of Manners" in status
    assert kept(project)


KEEPS = "pathlib.Path(sys.argv[0]).with_suffix('.txt').write_text(prompt)\n"
MINE = "- [coder] Bow before greeting. Prevents: a greeting without a bow. (#1)"
BOTH = "- [tester, coder] Name the guest. Prevents: a greeting to nobody. (#1)"
THEIRS = "- [tester] Say what the guest sees. Prevents: a scenario nobody can check. (#1)"


def test_a_coder_is_given_the_lessons_of_coders_and_a_verifier_none(project: Project) -> None:
    writes = KEEPS + "pathlib.Path('said.txt').write_text(prompt)\nprint('RESULT: done')"
    project.configure(coder=writes, verifier=KEEPS + "print('RESULT: approved')")
    project.dk("add", "Greet", "--spec", "Say hello.")
    project.dk("run")
    before = told(project, "coder") + told(project, "verifier")
    for lesson in (MINE, BOTH, THEIRS):
        project.tickets().learn(lesson)
    project.dk("add", "Bow", "--spec", "Bow.")

    project.dk("run")

    assert "taught" not in before, "no words are spent on lessons there are not"
    brief = told(project, "coder")
    assert "What earlier work on this project taught:\n" in brief
    assert "- Bow before greeting. Prevents: a greeting without a bow. (#1)\n" in brief
    assert "- Name the guest." in brief and "Say what the guest sees" not in brief
    assert "taught" not in told(project, "verifier"), "a lesson is not one more demand"


def test_a_tester_is_given_the_lessons_of_testers(project: Project) -> None:
    """Two lessons of a real project were about its behaviour tests, and their rejections
    grew from 2 to 12 and from 3 to 23: the tester who writes them was never told."""
    writes = "pathlib.Path('features').mkdir()\npathlib.Path('features/a.feature').write_text('')\n"
    project.configure(coder=HELLO, tester=KEEPS + writes + "print('RESULT: done')")
    for lesson in (MINE, BOTH, THEIRS):
        project.tickets().learn(lesson)
    project.dk("add", "Bow", "--spec", "Bow.")

    project.dk("run")

    brief = told(project, "tester")
    assert "- Say what the guest sees." in brief and "- Name the guest." in brief
    assert "Bow before greeting" not in brief


def test_the_lessons_a_ticket_was_given_are_shown(project: Project) -> None:
    """Of many lessons a ticket is given five, so that it came after a lesson no longer says
    that anybody working on it was told."""
    writes = "pathlib.Path('features').mkdir()\npathlib.Path('features/a.feature').write_text('')\n"
    project.configure(
        coder=WRITES, verifier=REJECTS_EACH_ONCE, tester=writes + "print('RESULT: done')"
    )
    project.dk("add", "Greet", "--spec", "Say hello.", "--no-behaviour-tests")
    project.dk("run")
    for lesson in (MINE, BOTH, THEIRS):
        project.tickets().learn(lesson)
    project.dk("add", "Bow", "--spec", "Bow.", "--no-behaviour-tests")
    project.dk("add", "Wave", "--spec", "Wave.")

    project.dk("run")

    assert project.dk("lessons", "--given", "1") == "#1 was given no lessons\n"
    coder = [f"{lesson[2:]}\n" for lesson in (MINE, BOTH)]
    assert project.dk("lessons", "--given", "2") == "".join(coder), "each once, however often"
    tester = [f"{lesson[2:]}\n" for lesson in (BOTH, THEIRS)]
    assert project.dk("lessons", "--given", "3") == "".join(tester), "its code is not begun"
    assert "there is no ticket #9" in project.refused("lessons", "--given", "9")


def test_a_lesson_is_weighed_on_the_last_ten_tickets_given_it_and_twenty_before() -> None:
    finished = [(number, number) for number in range(1, 61)]
    given = {(number, "a") for number in range(41, 61, 2)} | {(3, "a"), (30, "a"), (44, "b")}

    assert lessons.due([("a", 30)], finished, given - {(59, "a")}) == []
    (due,) = lessons.due([("a", 30)], finished, given | {(39, "a")})
    assert due == (
        "a\n  before, 20 tickets: " + " ".join(map(str, range(11, 31))) + "\n"
        "  after, 10 tickets: 41 43 45 47 49 51 53 55 57 59"
    )


def test_of_many_lessons_a_ticket_is_given_the_five_nearest_to_it(project: Project) -> None:
    project.configure(coder=KEEPS + HELLO)
    far = ["anchor", "ballast", "compass", "deck", "ensign"]
    for word in (*far, "curtsy"):
        project.tickets().learn(f"- [coder] Mind the {word}. Prevents: a lost {word}. (#1)")
    project.dk("add", "Curtsy", "--spec", "Have the guest curtsy.")

    project.dk("run")

    brief = told(project, "coder")
    assert brief.count("- Mind the ") == 5 and "- Mind the curtsy." in brief


# A coder and a verifier for several tickets: each product is sent back once.
WRITES = "import re\nn = re.search(r'Ticket #(\\d+)', prompt)[1]\n"
WRITES += "pathlib.Path(f'greeting-{n}.txt').write_text('hello\\n')\nprint('RESULT: done')"
REJECTS_EACH_ONCE = """
import re
tools = pathlib.Path(sys.argv[0]).parent
seen = tools / ('seen-' + re.search(r'Ticket #(\\d+)', prompt)[1])
if 'lessons' in prompt.splitlines()[0]:
    added = re.search(r'Added:\\n((?:- .+\\n)*)', prompt)[1]
    with (tools / 'added.txt').open('a') as told:
        told.write(str(len(added.splitlines())))
    print('RESULT: approved')
elif seen.exists():
    print('RESULT: approved')
else:
    seen.touch()
    print('RESULT: rejected: it does not bow')
"""
# An auditor that adds its epic's lesson to those the file holds, taking out conflict markers.
ADDS = """
import re
file = pathlib.Path('docs/lessons.md')
file.parent.mkdir(exist_ok=True)
old = file.read_text() if file.exists() else ''
kept = [line for line in old.splitlines() if line[:1] == '-']
mine = '- [coder] Lesson of ' + re.search(r'epic (\\w+)', prompt)[1] + '. (#1, #2)'
file.write_text('\\n'.join(dict.fromkeys([*kept, mine])) + '\\n')
print('RESULT: done')
"""


def test_lessons_of_two_epics_closed_together_are_both_kept(project: Project) -> None:
    """On a real project four epics had their lessons drawn at once. Each added to the one
    file, so the later ones collided. Now each waits for the one before it."""
    project.configure(coder=WRITES, verifier=REJECTS_EACH_ONCE, auditor=ADDS)
    project.dk("add", "Greet", "--spec", "Say hello.", "--epic", "Manners")
    project.dk("add", "Wave", "--spec", "Wave.", "--epic", "Gestures")
    project.dk("run")
    project.dk("close", "Manners")
    project.dk("close", "Gestures")

    project.dk("run")

    status = project.dk("status")
    assert "done  Lessons of Manners" in status and "done  Lessons of Gestures" in status
    both = ["- [coder] Lesson of Gestures. (#1, #2)", "- [coder] Lesson of Manners. (#1, #2)"]
    assert sorted(kept(project)) == both
    added = told(project, "added")
    assert set(added) == {"1"}, "the verifier is shown the lessons of its own epic alone"
