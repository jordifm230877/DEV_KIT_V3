"""Where a documenter keeps the documentation, a coder is told what of it is theirs."""

from __future__ import annotations

from conftest import Project

SEEN = "pathlib.Path(sys.argv[0]).with_suffix('.seen').write_text(prompt)\n"
HELLO = SEEN + "pathlib.Path('greeting.txt').write_text('hello\\n')\nprint('RESULT: done')"


def told(project: Project) -> str:
    project.dk("add", "Greet", "--spec", "Say hello.")
    project.dk("run")
    return (project.root.parent / "tools" / "coder.seen").read_text()


def test_a_coder_corrects_the_documentation_of_what_it_changes_and_starts_no_file(
    project: Project,
) -> None:
    """A project's coders had left 110 files under docs/technical/, a few lines at a time:
    whoever read the folder could not tell where to begin."""
    project.configure(coder=HELLO, documenter="print('RESULT: done')")

    brief = told(project)

    assert "docs/technical/ and docs/howto/" in brief
    assert "correct what your change makes wrong" in brief and "start no file" in brief
    assert len(brief.split()) < 225, "the 200 of a coder with its rules, and this"


def test_a_coder_is_told_nothing_of_documentation_where_nobody_documents(
    project: Project,
) -> None:
    project.configure(coder=HELLO)

    assert "docs/technical" not in told(project)
