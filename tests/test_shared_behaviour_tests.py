"""Behaviour tests the user approved, in a file that another ticket changed meanwhile. In a real
project the approved version was put back whole, and the other ticket's scenarios were gone."""

from __future__ import annotations

import pytest
from conftest import Project

FILE = "features/cart.feature"
STEPS = "".join(f"    Given {number}\n" for number in range(9))
OLD = f"Feature: Cart\n\n  Scenario: old\n{STEPS}"
THEIRS = OLD.replace("Cart\n", "Cart\n\n  Scenario: theirs\n", 1)
COLLIDES = f"{OLD}\n  Scenario: theirs\n"
JOINED = f"{COLLIDES}\n  Scenario: mine\n"
TESTER = f"""
cart = pathlib.Path({FILE!r})
if '<<<<<<<' in cart.read_text():
    assert {FILE!r} in prompt
    cart.write_text({JOINED!r})
elif 'mine' not in cart.read_text():
    cart.write_text(cart.read_text() + '\\n  Scenario: mine\\n')
print('RESULT: done')
"""
CODER = """
readme = pathlib.Path('README.md')
if '<<<<<<<' in readme.read_text():
    readme.write_text('both')
pathlib.Path('code.txt').write_text('code')
print('RESULT: done')
"""


def approved(project: Project, coder: str = CODER, **more: object) -> None:
    """A ticket whose approved tests add a scenario to a file that the project had."""
    (project.root / "features").mkdir()
    gains(project, {FILE: OLD})
    project.configure(coder, tester=TESTER, **more)  # type: ignore[arg-type]
    project.dk("add", "Paint", "--spec", "Paint it.")
    project.dk("run")
    project.dk("approve", "1")


def gains(project: Project, files: dict[str, str]) -> None:
    for name, text in files.items():
        (project.root / name).write_text(text)
    project.git("add", "-A", *files)
    project.git("commit", "-qm", "another ticket")


def scenarios(project: Project) -> list[str]:
    text = project.merged(FILE) or ""
    return [line.split()[1] for line in text.splitlines() if "Scenario:" in line]


def test_what_another_ticket_added_to_the_file_stays(project: Project) -> None:
    approved(project)
    gains(project, {FILE: THEIRS})

    project.dk("run")

    shown = project.dk("show", "1")
    assert "#1 done" in shown and scenarios(project) == ["theirs", "old", "mine"]
    assert shown.count("coder-1 started") == 1 and "You changed approved" not in shown


@pytest.mark.parametrize("ends", ["done", "question: which colour?"])
def test_so_it_does_when_other_files_collide(project: Project, ends: str) -> None:
    """As in the two real tickets, and also when the coder resolves them and stops to ask."""
    coder = f"""
readme = pathlib.Path('README.md')
asks = '<<<<<<<' in readme.read_text()
readme.write_text('both' if asks else 'ours')
if asks:
    import subprocess
    subprocess.run(['git', 'add', 'README.md'], check=True)
print('RESULT: ' + ({ends!r} if asks else 'done'))
"""
    check = "sys.exit(pathlib.Path('README.md').read_text() == 'ours')"
    approved(project, coder, check=check, max_attempts=1)
    project.dk("run")
    gains(project, {FILE: THEIRS, "README.md": "theirs"})

    project.dk("retry", "1")
    project.dk("run")
    if ends != "done":
        assert "which colour?" in project.dk("status")
        project.configure("print('RESULT: done')", "", tester=TESTER)
        project.dk("retry", "1", "--note", "Blue.")
        project.dk("run")

    assert "#1 done" in project.dk("status") and project.merged("README.md") == "both"
    assert scenarios(project) == ["theirs", "old", "mine"]
    assert "You changed approved" not in project.dk("show", "1")


def test_a_coder_that_changes_the_file_has_both_put_back(project: Project) -> None:
    changes = f"if 'put back' not in prompt:\n    pathlib.Path({FILE!r}).write_text('Feature: x')\n"
    approved(project, changes + CODER)
    gains(project, {FILE: THEIRS})

    project.dk("run")

    shown = project.dk("show", "1")
    assert "#1 done" in shown and scenarios(project) == ["theirs", "old", "mine"]
    assert "You changed approved" in shown and shown.count("coder-1 started") == 2


def test_a_change_to_them_that_a_check_saved_is_not_taken_for_approved(project: Project) -> None:
    changes = f"""
cart = pathlib.Path({FILE!r})
if not pathlib.Path('again.txt').exists():
    import subprocess
    cart.write_text('Feature: x')
    pathlib.Path('again.txt').write_text('x')
    subprocess.run(['git', 'add', '-A'], check=True)
    subprocess.run(['git', 'commit', '-qm', 'mine'], check=True)
    sys.exit(1)
"""
    approved(project, check=changes)

    project.dk("run")

    assert "#1 done" in project.dk("status") and scenarios(project) == ["old", "mine"]


def test_those_of_a_copy_that_was_lost_still_join(project: Project) -> None:
    approved(project)
    project.git("worktree", "remove", "--force", str(project.root / ".devkit/work/ticket-1"))

    project.dk("run")

    assert "#1 done" in project.dk("status") and scenarios(project) == ["old", "mine"]


def test_two_that_collide_are_joined_by_their_writer_and_approved_again(project: Project) -> None:
    approved(project)
    gains(project, {FILE: COLLIDES})

    project.dk("run")
    stopped = project.dk("show", "1")
    project.dk("retry", "1")
    project.dk("run")
    again = project.dk("show", "1")
    project.dk("reject", "1", "--note", "Join the two.")
    project.dk("run")
    asked = project.dk("show", "1")
    project.dk("approve", "1")
    project.dk("run")

    for shown in (stopped, again):
        assert "#1 stopped at code" in shown and "dk reject 1" in shown and FILE in shown
        assert "coder-1 started" not in shown, "nothing it built could join"
    assert "#1 stopped at approve" in asked and "Scenario: theirs" in asked
    assert "#1 done" in project.dk("status") and scenarios(project) == ["old", "theirs", "mine"]


def test_so_are_two_found_to_collide_at_the_merge(project: Project) -> None:
    other = f"""
root = pathlib.Path({str(project.root)!r})
if not (root / 'theirs.txt').exists():
    (root / 'theirs.txt').write_text('x')
    (root / {FILE!r}).write_text({COLLIDES!r})
    import subprocess
    subprocess.run(['git', 'add', '-A', 'theirs.txt', 'features'], cwd=root, check=True)
    subprocess.run(['git', 'commit', '-qm', 'another ticket'], cwd=root, check=True)
"""
    approved(project, check=other)

    project.dk("run")
    stopped = project.dk("show", "1")
    project.dk("reject", "1", "--note", "Join the two.")
    project.dk("run")
    project.dk("approve", "1")
    project.dk("run")

    assert "#1 stopped at code" in stopped and "dk reject 1" in stopped
    assert "#1 done" in project.dk("status") and scenarios(project) == ["old", "theirs", "mine"]


def test_a_file_that_the_project_moved_takes_the_new_scenario_along(project: Project) -> None:
    approved(
        project, f"assert {FILE!r} not in prompt, 'it is told of a file there is not'\n{CODER}"
    )
    project.git("mv", FILE, "features/basket.feature")
    project.git("commit", "-qm", "another ticket")

    project.dk("run")

    assert "#1 done" in project.dk("status") and project.merged(FILE) is None
    assert "Scenario: mine" in (project.merged("features/basket.feature") or "")


def test_one_that_the_project_removed_is_for_the_user_to_decide(project: Project) -> None:
    approved(project)
    project.git("rm", "-q", FILE)
    project.git("commit", "-qm", "another ticket")

    project.dk("run")

    assert "#1 stopped at code" in project.dk("status") and "dk reject 1" in project.dk("status")
