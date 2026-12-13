"""A documentation run the user or the night shift asks for goes through all of it: it
merges what says the same, keeps the README true and mends the links to what it moved. The
run that follows the close of an epic documents that epic and leaves the rest."""

from __future__ import annotations

from conftest import Project
from test_documentation import HELLO

# A stand-in documenter: besides its folders it corrects the README and a link in AGENTS.md.
WHOLE = """
if prompt.startswith('You keep'):
    pathlib.Path(sys.argv[0]).with_name('brief.txt').write_text(prompt)
    pathlib.Path('docs/howto').mkdir(parents=True, exist_ok=True)
    pathlib.Path('docs/howto/greet.md').write_text('# Greet\\n')
    pathlib.Path('README.md').write_text('demo, as it is now\\n')
    pathlib.Path('AGENTS.md').write_text('See docs/howto/greet.md\\n')
    pathlib.Path('docs/decisions.md').write_text('meddled\\n')
else:
    pathlib.Path(sys.argv[0]).with_name('correcting.txt').write_text(prompt)
print('RESULT: done')
"""


def _told(project: Project, asked: str = "brief.txt") -> str:
    return " ".join((project.root.parent / "tools" / asked).read_text().split())


def test_a_run_the_user_asks_for_goes_through_all_the_documentation(project: Project) -> None:
    """A project had 373 files under docs/ and nobody who read the folder knew which still
    held: the user asked for its size to be kept under control."""
    project.configure(coder=HELLO, documenter=WHOLE)
    project.dk("document")

    project.dk("run")

    told = _told(project)
    assert "Go through all of it" in told and "Carry out each guide again" in told
    assert "Merge the files that say the same" in told and "Git keeps what was" in told
    assert "no count of files or words" in told, "what is useful is not cut to reach a number"
    assert len(told.split()) < 900


def test_the_run_of_a_night_shift_goes_through_all_the_documentation(project: Project) -> None:
    project.configure(coder=HELLO, documenter=WHOLE)

    project.dk("night", "document")

    assert "Go through all of it" in _told(project)


def test_the_run_of_a_closed_epic_documents_that_epic_and_leaves_the_rest(
    project: Project,
) -> None:
    project.configure(coder=HELLO, documenter=WHOLE)
    project.dk("add", "Greet", "--spec", "Say hello.", "--epic", "Greetings")
    project.dk("run")
    project.dk("close", "Greetings")

    project.dk("run")

    told = _told(project)
    assert "what epic Greetings built" in told and "Leave the rest" in told
    assert "Go through all of it" not in told and len(told.split()) < 900


def test_a_documenter_keeps_the_readme_true_and_mends_links_in_the_agents_file(
    project: Project,
) -> None:
    project.configure(coder=HELLO, documenter=WHOLE)
    project.dk("document")

    project.dk("run")

    told = _told(project)
    assert "In README.md correct what is no longer true" in told and "AGENTS.md" in told
    assert project.merged("README.md") == "demo, as it is now\n"
    assert project.merged("AGENTS.md") == "See docs/howto/greet.md\n"
    assert project.merged("docs/decisions.md") is None, "the rest of docs/ is not its to change"
    going_over = _told(project, "correcting.txt")
    assert "docs/howto/greet.md" in going_over
    assert "README.md" not in going_over, "its order and voice are the user's"


def test_a_documenter_proposes_what_to_do_with_the_documents_that_are_not_its_own(
    project: Project,
) -> None:
    """Plans, reports and diaries of work long done, 21 of them in one project: they are
    somebody's, so the documenter says what it would do and the user decides."""
    project.configure(coder=HELLO, documenter=WHOLE)
    project.dk("propose", "Merge the boot diaries", "--spec", "a")
    project.dk("document")

    project.dk("run")

    told = _told(project)
    assert f"--project {project.root} propose" in told and "the user decides" in told
    assert "plans, reports or diaries" in told and "one ticket at most" in told
    assert "Propose none of these again: Merge the boot diaries." in told
    # Five tickets titled "Retire …" asked to remove studies the Principal was told to leave
    # as written, and sent their reasons to a file that holds a line or two for each decision.
    assert 'titled "Consolidate …"' in told and "docs/discovery/SUBJECT.md" in told
    assert "by subject, not by date" in told
    assert "the alternatives turned down" in told and "measures with their commit" in told
    assert "nothing kept is missing" in told
    assert "AGENTS.md and docs/decisions.md included" in told
