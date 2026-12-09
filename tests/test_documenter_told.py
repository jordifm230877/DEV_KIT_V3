"""What a documenter is told: first to write, then to go over what it wrote."""

from __future__ import annotations

from conftest import Project
from test_documentation import DOCUMENTS, HELLO


def _told(project: Project, asked: str) -> str:
    return " ".join((project.root.parent / "tools" / asked).read_text().split())


def test_a_documenter_is_told_what_to_write_and_to_try_what_it_describes(
    project: Project,
) -> None:
    project.configure(coder=HELLO, documenter=DOCUMENTS)
    project.dk("document", "--note", "Start with the sign-in guide.")

    project.dk("run")

    told = (project.root.parent / "tools" / "brief.txt").read_text()
    for part in ("docs/technical/", "docs/howto/", "Start with the sign-in guide."):
        assert part in told
    for rule in ("what the code does now", "*.feature", "Carry out each step", "git log"):
        assert rule in told
    assert "headings" in told and "tables" in told, "what the page of `dk web` can show"
    assert "in the background" in told
    # A real one ran the whole suite of its project twice over, to write how tests are run.
    assert "never the project's whole test suite" in " ".join(told.split())
    assert "RESULT: done" in told and len(told.split()) < 900


def test_a_documenter_is_told_how_to_write(project: Project) -> None:
    project.configure(coder=HELLO, documenter=DOCUMENTS)
    project.dk("document")

    project.dk("run")

    told = " ".join((project.root.parent / "tools" / "brief.txt").read_text().split())
    kinds = ("one kind of document", "named by the task", "A reference only describes")
    sentences = ("One thought per sentence", "one name everywhere", "the number")
    for rule in (*kinds, *sentences):
        assert rule in told
    assert "in order to" not in told, "what a machine writes by habit is the second pass's"
    assert "a file already there" in told, "old documents come to the rules as they are touched"
    assert "into a file of its own kind" in told, "a real one dropped what did not fit the kind"


def test_a_documenter_is_told_to_keep_the_documentation_small_and_findable(
    project: Project,
) -> None:
    """A project had 83 guides of 125 words and 110 technical files, and no place to begin:
    one subject per file, with nothing said against a new file, had made them."""
    project.configure(coder=HELLO, documenter=DOCUMENTS)
    project.dk("document")

    project.dk("run")

    told = _told(project, "brief.txt")
    assert "before you start another" in told and "index.md" in told
    assert "the command that shows it" in told, "a count nobody can check goes stale"
    assert "point at one named thing" in told and "20 words" in told
    assert "The words of a link say where it goes" in told


def test_a_documenter_goes_over_what_it_wrote_against_what_a_machine_writes_by_habit(
    project: Project,
) -> None:
    """Asked to write and to correct itself at once, an agent writes and skips the rest."""
    project.configure(coder=HELLO, documenter=DOCUMENTS)
    project.dk("document")

    said = project.dk("run")

    told = _told(project, "correcting.txt")
    assert "#1 document passed" in said and "#1 correct passed" in said
    assert "docs/technical/parts.md" in told and "docs/howto/greet.md" in told
    assert "never what it says" in told and "Leave the other files alone" in told
    for habit in ("in order to", "not just X but Y", "crucial", "serves as", "dash", "emoji"):
        assert habit in told, habit
    assert "curly quotes" in told, "a real one wrote them in a title"
    assert "RESULT: done" in told and len(told.split()) < 400
    assert project.merged("docs/howto/greet.md") == "# Greet\n"


def test_documentation_that_needed_no_change_is_not_gone_over(project: Project) -> None:
    project.configure(coder=HELLO, documenter="print('RESULT: done')")
    project.dk("document")

    said = project.dk("run")

    assert "#1 correct skipped" in said and "#1 done" in project.dk("show", "1")


TWICE = """
going_over = prompt.startswith('You go over')
pathlib.Path('docs/howto').mkdir(parents=True, exist_ok=True)
pathlib.Path('docs/howto/greet.md').write_text('# Greet\\n' if going_over else '# Greet!!\\n')
if going_over:
    pathlib.Path('README.md').write_text('meddled\\n')
print('RESULT: done')
"""


def test_what_the_documenter_corrects_is_what_joins_the_project(project: Project) -> None:
    project.configure(coder=HELLO, documenter=TWICE)
    project.dk("document")

    project.dk("run")

    assert project.merged("docs/howto/greet.md") == "# Greet\n"
    assert project.merged("README.md") == "demo\n", "going over keeps to the two folders"
