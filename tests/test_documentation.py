"""The user can have the project's documentation brought up to date with its code: an agent
reads and tries the product, and only what it writes in the documentation folders is kept."""

from __future__ import annotations

from conftest import Project

HELLO = "pathlib.Path('greeting.txt').write_text('hello\\n')\nprint('RESULT: done')"
# A stand-in documenter: it writes in both folders, and meddles with the product.
DOCUMENTS = """
pathlib.Path(sys.argv[0]).with_name('brief.txt').write_text(prompt)
written = (('docs/technical/parts.md', '# Parts\\n'), ('docs/howto/greet.md', '# Greet\\n'))
for name, text in written:
    pathlib.Path(name).parent.mkdir(parents=True, exist_ok=True)
    pathlib.Path(name).write_text(text)
pathlib.Path('README.md').write_text('meddled\\n')
pathlib.Path('docs/decisions.md').write_text('meddled\\n')
pathlib.Path('scratch.bin').write_text('left behind\\n')
print('RESULT: done')
"""


def test_documentation_is_written_in_its_folders_and_nothing_else_is_kept(
    project: Project,
) -> None:
    project.configure(coder=HELLO, documenter=DOCUMENTS)

    said = project.dk("document")
    project.dk("run")

    assert "#1 written" in said
    assert project.merged("docs/technical/parts.md") == "# Parts\n"
    assert project.merged("docs/howto/greet.md") == "# Greet\n"
    assert project.merged("README.md") == "demo\n", "a documenter changes no product file"
    assert project.merged("docs/decisions.md") is None, "decisions are the Principal's"
    assert project.merged("scratch.bin") is None
    assert "#1 done  Documentation" in project.dk("status")
    assert "found the documentation up to date" not in project.dk("show", "1")
    assert project.git("status", "--porcelain") == "", "the documentation is saved in Git"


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
    assert "RESULT: done" in told and len(told.split()) < 550


def test_a_documenter_is_told_how_to_write(project: Project) -> None:
    project.configure(coder=HELLO, documenter=DOCUMENTS)
    project.dk("document")

    project.dk("run")

    told = " ".join((project.root.parent / "tools" / "brief.txt").read_text().split())
    kinds = ("one kind of document", "named by the task", "A reference only describes")
    sentences = ("One thought per sentence", "one name everywhere", "the number")
    for rule in (*kinds, *sentences):
        assert rule in told
    assert "read again what you wrote" in told and "in order to" in told, "the last pass"
    assert "curly quotes" in told, "a real one wrote them in a title"
    assert "a file already there" in told, "old documents come to the rules as they are touched"
    assert "into a file of its own kind" in told, "a real one dropped what did not fit the kind"


def test_documentation_that_needs_no_change_is_not_a_failure(project: Project) -> None:
    project.configure(coder=HELLO, documenter="print('RESULT: done')", max_attempts=1)
    project.dk("document")

    project.dk("run")

    shown = project.dk("show", "1")
    assert "#1 done" in shown and "documenter-1 found the documentation up to date" in shown


def test_a_documenter_removes_the_guide_of_what_is_gone(project: Project) -> None:
    (project.root / "docs" / "howto").mkdir(parents=True)
    (project.root / "docs" / "howto" / "old.md").write_text("# Old\n")
    project.git("add", "docs")
    project.git("commit", "-qm", "an old guide")
    project.configure(
        coder=HELLO, documenter="pathlib.Path('docs/howto/old.md').unlink()\nprint('RESULT: done')"
    )
    project.dk("document")

    project.dk("run")

    assert project.merged("docs/howto/old.md") is None and "#1 done" in project.dk("status")


def test_documentation_needs_a_documenter(project: Project) -> None:
    project.configure(coder=HELLO)

    assert "no agent has the role 'documenter'" in project.refused("document")
    assert project.dk("status") == ""


def test_one_documentation_run_at_a_time(project: Project) -> None:
    """Two writers of the same files would collide when the second is merged."""
    project.configure(coder=HELLO, documenter=DOCUMENTS)
    project.dk("document")

    assert "#1 is still unfinished" in project.refused("document")


def test_a_ticket_of_the_same_name_is_not_a_documentation_run(project: Project) -> None:
    project.configure(coder=HELLO, documenter=DOCUMENTS)
    project.dk("add", "Documentation", "--spec", "Fix a typo in the README.")

    assert "#2 written" in project.dk("document")


def test_a_documenter_can_ask_the_user_as_any_agent_can(project: Project) -> None:
    project.configure(coder=HELLO, documenter="print('RESULT: question: who reads the guides?')")
    project.dk("document")

    project.dk("run")

    status = project.dk("status")
    assert "#1 stopped at document" in status and "who reads the guides?" in status


def test_tickets_go_on_as_before_beside_documentation(project: Project) -> None:
    project.configure(coder=HELLO, documenter=DOCUMENTS)
    project.dk("add", "Greet", "--spec", "Say hello.")
    project.dk("document")

    project.dk("run")

    assert project.merged("greeting.txt") == "hello\n"
    assert project.merged("docs/howto/greet.md") == "# Greet\n"


def _finished_epic(project: Project, **agents: str) -> None:
    project.configure(coder=HELLO, **agents)
    project.dk("add", "Greet", "--spec", "Say hello.", "--epic", "Greetings")
    project.dk("run")


def test_closing_an_epic_asks_for_its_documentation(project: Project) -> None:
    _finished_epic(project, documenter=DOCUMENTS)

    said = project.dk("close", "Greetings")

    assert "Greetings closed" in said and "#2 written" in said
    assert "#2 document  Documentation" in project.dk("status")


def test_closing_an_epic_asks_for_nothing_where_nobody_documents(project: Project) -> None:
    _finished_epic(project)

    assert "written" not in project.dk("close", "Greetings")
    assert "Documentation" not in project.dk("status")


def test_closing_an_epic_leaves_an_unfinished_documentation_run_alone(project: Project) -> None:
    _finished_epic(project, documenter=DOCUMENTS)
    project.dk("document")

    said = project.dk("close", "Greetings")

    assert "Greetings closed" in said and "Documentation: #2 is still unfinished" in said
    assert project.dk("status").count("Documentation") == 1


AUDITS = """
import re
report = pathlib.Path(re.search(r"docs/audits/\\S+\\.md", prompt).group(0))
report.parent.mkdir(parents=True, exist_ok=True)
report.write_text('# Findings\\n')
print('RESULT: done')
"""


def _change(project: Project) -> None:
    (project.root / "new.txt").write_text("more\n")
    project.git("add", "new.txt")
    project.git("commit", "-qm", "more")


def test_a_night_shift_writes_documentation_that_was_never_written(project: Project) -> None:
    project.configure(coder=HELLO, auditor=AUDITS, documenter=DOCUMENTS)

    project.dk("night")

    assert project.merged("docs/howto/greet.md") == "# Greet\n"


def test_a_night_shift_documents_again_a_project_that_changed(project: Project) -> None:
    """However lately it was written: the user sets the nights on which it documents."""
    project.configure(coder=HELLO, auditor=AUDITS, documenter=DOCUMENTS)
    project.dk("night")
    _change(project)

    project.dk("night")

    assert project.dk("status").count("done  Documentation") == 2


def test_a_night_shift_leaves_documentation_of_a_project_that_did_not_change(
    project: Project,
) -> None:
    """The reports its audits leave are no change to document."""
    project.configure(coder=HELLO, auditor=AUDITS, documenter=DOCUMENTS)
    project.dk("night")

    said = project.dk("night")

    assert "Documentation: nothing changed since it was looked over" in said
    assert project.dk("status").count("Documentation") == 1


def test_a_night_shift_says_nothing_of_documentation_where_nobody_documents(
    project: Project,
) -> None:
    project.configure(coder=HELLO, auditor=AUDITS)

    assert "Documentation" not in project.dk("night")


def test_a_night_shift_does_not_ask_again_for_documentation_found_up_to_date(
    project: Project,
) -> None:
    """A run that found nothing to change left no trace, so every night asked for another."""
    project.configure(coder=HELLO, auditor=AUDITS, documenter=DOCUMENTS)
    project.dk("night", "document")
    _change(project)
    project.dk("night", "document")  # it writes what is already there: nothing to change
    assert "found the documentation up to date" in project.dk("show", "2")

    said = project.dk("night", "document")

    assert "Documentation: nothing changed since it was looked over" in said
    assert project.dk("status").count("Documentation") == 2

    project.git("commit", "-qm", "more still", "--allow-empty")
    assert "nothing changed" in project.dk("night", "document"), "nothing of the product did"
    (project.root / "newer.txt").write_text("more still\n")
    project.git("add", "newer.txt")
    project.git("commit", "-qm", "more still")
    project.dk("night", "document")

    assert project.dk("status").count("done  Documentation") == 3


# A stand-in coder that leaves a new file each time, so that more than one ticket has work.
EACH = """
pathlib.Path(f"{len(list(pathlib.Path('.').iterdir()))}.txt").write_text('hello\\n')
print('RESULT: done')
"""


def test_the_documenter_of_a_closed_epic_is_told_which_it_was_and_what_it_built(
    project: Project,
) -> None:
    """It was asked for the whole project and left to find in Git what had changed."""
    project.configure(coder=EACH, documenter=DOCUMENTS)
    project.dk("add", "Greet", "--spec", "Say hello.", "--epic", "Greetings")
    project.dk("add", "Wave", "--spec", "Wave back.", "--epic", "Farewells")
    project.dk("add", "Bow", "--spec", "Bow low.", "--epic", "Greetings")
    project.dk("cancel", "3")
    project.dk("run")
    project.dk("close", "Greetings")

    project.dk("run")

    told = (project.root.parent / "tools" / "brief.txt").read_text()
    assert "Epic Greetings has just been closed" in told and "#1 Greet" in told
    assert "git log --grep='Ticket #N:'" in told, "where the work of a ticket is"
    assert "Wave" not in told, "the work of another epic"
    assert "Bow" not in told, "a ticket nobody built"
