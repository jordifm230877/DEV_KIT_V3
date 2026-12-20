"""The program has `crapper` and `dryer` look at a ticket's work before its checks, and a
coder can ask for the same look: one list of files and one rule for what counts.

Each agent ran them its own way before. A coder's `--changed` left out the test files and
what an earlier turn had saved; the verifier named every file. Of the 173 times a real
project's work was sent back, 32 were over what the coder's own run had not shown it."""

from __future__ import annotations

import json
import shutil

import pytest
from conftest import Programs, Project

REAL = {tool: shutil.which(tool) for tool in ("crapper", "dryer")}  # before any is hidden

# Stands in for crapper: a function scores what the comment after it says, and the report
# is laid out as the real one. Like the real one it ends well whatever it finds.
CRAPPER = """\
import re
with (here / "crapper-ran.jsonl").open("a") as ran:
    ran.write(json.dumps([pathlib.Path.cwd().name, sys.argv[1:]]) + "\\n")
sources = [name for name in sys.argv[1:] if name.endswith(".py")]
if not sources:
    print("No source files to analyze.")
    sys.exit(0)
print("CRAP Report\\n===========\\nLanguages: python\\n")
print(f"{'Function':<30} {'Namespace':<35} {'CC':>4} {'Cov%':>7} {'CRAP':>8}")
print("-" * 88)
for name in sources:
    for found in re.finditer(r"def (\\w+)\\(\\):  # (\\d+)", pathlib.Path(name).read_text()):
        where = name[:-3].replace("/", ".")
        print(f"{found[1]:<30} {where:<35} {int(found[2]):4d}   N/A       N/A")
print()
pathlib.Path(".metrics").mkdir(exist_ok=True)
pathlib.Path(".metrics/crap.edn").write_text("{:entries []}")
print("Wrote .metrics/crap.edn", file=sys.stderr)
"""
# Stands in for dryer: two functions are alike when they have the same lines after the first.
DRYER = """\
import itertools
with (here / "dryer-ran.jsonl").open("a") as ran:
    ran.write(json.dumps([pathlib.Path.cwd().name, sys.argv[1:]]) + "\\n")
sources = [name for name in sys.argv[1:] if name.endswith(".py")]
if not sources:
    print("No source files to analyze.")
    sys.exit(0)
forms = []
for name in sources:
    lines = pathlib.Path(name).read_text().splitlines()
    starts = [n for n, line in enumerate(lines) if line.startswith("def ")]
    for start, end in zip(starts, [*starts[1:], len(lines)]):
        forms.append((name, start + 1, end, "\\n".join(lines[start + 1 : end])))
alike = [(a, b) for a, b in itertools.combinations(forms, 2) if a[3] and a[3] == b[3]]
print(
    "\\n\\n".join(
        f"DUPLICATE score=1.00\\n  {a[0]}:{a[1]}-{a[2]}\\n  {b[0]}:{b[1]}-{b[2]}" for a, b in alike
    )
    or "No duplicate candidates found."
)
"""

# What a coder stand-in begins with: `write` leaves files, `look` asks for the look a coder
# is told to ask for, by the command in its instructions, and keeps what it was shown.
CODER = """\
import re, shlex, subprocess
number = prompt.split('Ticket #')[1].split(':')[0]
def write(**files):
    for name, text in files.items():
        path = pathlib.Path(name.replace('__', '/') + '.py')
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
def look():
    asked = re.search(r'`([^`]+ quality \\d+)`', prompt)[1]
    shown = subprocess.run(shlex.split(asked), capture_output=True, text=True)
    pathlib.Path(sys.argv[0]).with_name(f'shown-{number}.txt').write_text(shown.stdout)
"""
DONE = "print('RESULT: done')"


def tools(programs: Programs) -> None:
    programs.does("crapper", CRAPPER)
    programs.does("dryer", DRYER)


def given(project: Project, tool: str, copy: str = "ticket-1") -> list[list[str]]:
    """The files the tool was given each time it ran in a ticket's copy."""
    ran = project.root.parent / "bin" / f"{tool}-ran.jsonl"
    calls = [json.loads(line) for line in ran.read_text().splitlines()] if ran.exists() else []
    options = ("--no-coverage", "--threshold", "0.8")
    return [
        [word for word in words if word not in options] for where, words in calls if where == copy
    ]


def shown(project: Project, number: int = 1) -> str:
    """What the coder of a ticket was shown when it asked for the look itself."""
    return (project.root.parent / "tools" / f"shown-{number}.txt").read_text()


def test_a_ticket_that_only_changes_tests_has_them_looked_at(
    project: Project, programs: Programs
) -> None:
    """On #513 of a real project `crapper --changed` said nothing of three functions under
    `tests/`, of 13, 11 and 10; the verifier, naming the files, sent the work back."""
    tools(programs)
    again = "13 if 'key_sample' not in prompt else 9"
    coder = CODER + f"write(tests__test_key=f'def key_sample():  # {{{again}}}\\n')\n" + DONE
    project.configure(coder=coder)
    project.dk("add", "Paste a key", "--spec", "A key can be pasted.")

    project.dk("run")

    assert given(project, "crapper")[0] == ["tests/test_key.py"]
    assert given(project, "dryer")[0] == ["tests/test_key.py"]
    history = project.dk("show", "1")
    assert "key_sample tests.test_key: 13" in history and "13 (was" not in history
    assert "[1 attempt]" in project.dk("status") and "#1 done" in project.dk("status")
    assert project.merged("tests/test_key.py") == "def key_sample():  # 9\n"
    assert project.merged(".metrics") is None, "what the tools write is not the ticket's work"


def test_what_an_earlier_turn_saved_is_looked_at_again_and_the_coder_sees_the_same(
    project: Project, programs: Programs
) -> None:
    """On the same ticket a function of 10 was in the coder's first run and gone from its
    next: the program had saved the work in between, and `--changed` reads `git status`."""
    tools(programs)
    coder = CODER + (
        "if not pathlib.Path('a.py').exists():\n"
        "    write(a='def first():  # 3\\n')\n"
        "elif not pathlib.Path('b.py').exists():\n"
        "    write(b='def second():  # 10\\n')\n"
        "    look()\n"
        "else:\n"
        "    write(b='def second():  # 9\\n')\n"
    )
    check = "sys.exit(0 if pathlib.Path('b.py').exists() else 'b.py is missing')"
    project.configure(coder=coder + DONE, check=check)
    project.dk("add", "Two files", "--spec", "Both are there.")

    project.dk("run")

    turns = given(project, "crapper")
    assert turns[0] == ["a.py"]
    assert turns[1] == turns[2] == ["a.py", "b.py"], "the coder's look, then the program's"
    finding = "second b: 10"
    assert finding in shown(project) and finding in project.dk("show", "1")
    assert "#1 done" in project.dk("status")


def test_code_written_twice_in_a_new_file_and_a_changed_one_is_found(
    project: Project, programs: Programs
) -> None:
    """On #496 `dryer --changed` had no file to look at; given the three by name it found
    two pairs, each across two files."""
    tools(programs)
    (project.root / "old.py").write_text("def one():\n    return 1\ndef two():\n    return 1\n")
    project.git("add", "old.py")
    project.git("commit", "-qm", "code written twice before the ticket")
    more = "pathlib.Path('old.py').read_text() + 'def three():\\n    return 3\\n'"
    coder = CODER + (
        "if 'new.py' in prompt:\n"
        "    write(new='def four():\\n    return 4\\n')\n"
        "else:\n"
        f"    write(old={more}, new='def four():\\n    return 3\\n')\n"
    )
    project.configure(coder=coder + DONE)
    project.dk("add", "A third", "--spec", "There is a third.")

    project.dk("run")

    assert given(project, "dryer")[0] == ["new.py", "old.py"], "together, in one run"
    history = project.dk("show", "1")
    assert "1.00 new.py:1-2 and old.py:5-6" in history
    assert "old.py:1-2" not in history, "written twice before the ticket: not its work"
    assert "#1 done" in project.dk("status")


def test_only_what_the_work_added_or_made_worse_counts(
    project: Project, programs: Programs
) -> None:
    """A function scores too much from 10 on; one that scored as much before the ticket is
    not the ticket's to split, and one it raised is."""
    tools(programs)
    (project.root / "legacy.py").write_text("def old():  # 12\ndef grows():  # 9\n")
    project.git("add", "legacy.py")
    project.git("commit", "-qm", "a function too complex before the ticket")
    grows = "9 if 'grows' in prompt else 10"
    coder = CODER + (
        f"write(legacy=f'def old():  # 12\\ndef grows():  # {{{grows}}}\\ndef nine():  # 9\\n')\n"
        "write(gone='def never():  # 30\\n')\n"
        "pathlib.Path('gone.py').unlink()\n"
    )
    project.configure(coder=coder + DONE)
    project.dk("add", "Longer", "--spec", "It is longer.")

    project.dk("run")

    assert given(project, "crapper")[0] == ["legacy.py"], "a file that is gone is not named"
    history = project.dk("show", "1")
    assert "grows legacy: 10 (was 9)" in history
    assert "old legacy" not in history and "nine legacy" not in history
    assert "[1 attempt]" in project.dk("status") and "#1 done" in project.dk("status")


def test_the_tools_are_asked_as_the_rule_says_and_judged_by_what_they_print(
    project: Project, programs: Programs
) -> None:
    """Both end well whatever they find, so nothing is read from how they end. `crapper`
    is asked for complexity alone: a test brings no function under 10 there."""
    tools(programs)
    alike = "DUPLICATE score=0.80\n  a.py:1-1\n  b.py:1-1"
    slow = "import time\ntime.sleep(0.2)\n"  # they have the time a check has, not less
    programs.does("dryer", f"{slow}print({alike!r} if pathlib.Path('b.py').exists() else 'none')")
    coder = CODER + (
        "write(a='def one():  # 1\\n')\n"
        "pathlib.Path('b.py').unlink() if 'a.py:1-1' in prompt else write(b='def two():  # 1\\n')\n"
    )
    project.configure(coder=coder + DONE, settings="check_minutes = 0.1")
    project.dk("add", "Alike", "--spec", "Two alike.")

    project.dk("run")

    assert programs.calls("crapper")[0] == ["--no-coverage", "a.py", "b.py"]
    assert programs.calls("dryer")[0] == ["--threshold", "0.8", "a.py", "b.py"]
    assert "0.80 a.py:1-1 and b.py:1-1" in project.dk("show", "1")
    assert "[1 attempt]" in project.dk("status") and "#1 done" in project.dk("status")


def test_a_look_that_found_nothing_is_told_from_one_that_had_nothing_to_look_at(
    project: Project, programs: Programs
) -> None:
    """`No source files to analyze` and a clean report both ended with 0."""
    tools(programs)
    coder = CODER + (
        "if number == '1':\n"
        "    write(fine='def fine():  # 3\\n')\n"
        "else:\n"
        "    pathlib.Path('notes.txt').write_text('no code\\n')\n"
        "look()\n"
    )
    project.configure(coder=coder + DONE)
    project.dk("add", "Code", "--spec", "Some code.")
    project.dk("add", "Notes", "--spec", "No code.")

    project.dk("run")

    clean = "quality of 1 file: crapper found nothing, dryer found nothing"
    empty = "quality of 1 file: crapper had no code to read, dryer had no code to read"
    assert clean in project.dk("show", "1") and clean in shown(project, 1)
    assert empty in project.dk("show", "2") and empty in shown(project, 2)
    assert "#1 done" in project.dk("status") and "#2 done" in project.dk("status")


def test_what_the_project_gained_meanwhile_is_not_the_tickets_work(
    project: Project, programs: Programs
) -> None:
    """Each ticket writes a file of its own and both write `shared.py`: the second to merge
    takes in the first one's work, resolves the clash and is looked at again."""
    tools(programs)
    coder = CODER + (
        "said = pathlib.Path('shared.py')\n"
        "if said.exists() and '<<<<<<<' in said.read_text():\n"
        "    said.write_text('def both():  # 2\\n')\n"
        "    look()\n"
        "else:\n"
        "    said.write_text(f'def only_{number}():  # 2\\n')\n"
        "    write(**{f'own_{number}': 'def mine():  # 2\\n'})\n"
    )
    project.configure(coder=coder + DONE, coders=2)
    project.dk("add", "One", "--spec", "a")
    project.dk("add", "Two", "--spec", "b")

    project.dk("run")

    assert project.merged("shared.py") == "def both():  # 2\n"
    late = next(n for n in (1, 2) if (project.root.parent / "tools" / f"shown-{n}.txt").exists())
    lists = given(project, "crapper", f"ticket-{late}")
    assert len(lists) >= 3, "before the clash, the coder's look while resolving it, and after"
    assert all(files == [f"own_{late}.py", "shared.py"] for files in lists)


def test_a_file_with_an_accent_in_its_name_is_looked_at(
    project: Project, programs: Programs
) -> None:
    """Git writes such a name between quotes and in numbers unless told not to; taken as it
    came, the file was not found and was left out without a word."""
    tools(programs)
    again = "14 if 'suma' not in prompt else 4"
    coder = CODER + f"write(càlcul=f'def suma():  # {{{again}}}\\n')\n" + DONE
    project.configure(coder=coder)
    project.dk("add", "Add up", "--spec", "It adds up.")

    project.dk("run")

    assert given(project, "crapper")[0] == ["càlcul.py"]
    assert "suma càlcul: 14" in project.dk("show", "1")


def test_work_that_only_removes_files_has_nothing_looked_at(
    project: Project, programs: Programs
) -> None:
    """Given no file, either tool looks at the whole project."""
    tools(programs)
    (project.root / "legacy.py").write_text("def old():  # 12\n")
    project.git("add", "legacy.py")
    project.git("commit", "-qm", "a file to remove")
    project.configure(coder="pathlib.Path('legacy.py').unlink()\n" + DONE)
    project.dk("add", "Remove it", "--spec", "It is gone.")

    project.dk("run")

    assert programs.calls("crapper") == [] and programs.calls("dryer") == []
    said = "quality of 0 files: crapper had no code to read, dryer had no code to read"
    assert said in project.dk("show", "1") and "#1 done" in project.dk("status")


def test_a_tool_that_is_missing_or_cannot_be_run_holds_no_work_back(
    project: Project, programs: Programs
) -> None:
    programs.does("crapper", "sys.exit('crapper: no such option')")
    project.configure(coder=CODER + "write(a='def first():  # 30\\n')\n" + DONE)
    project.dk("add", "Greet", "--spec", "Say hello.")

    project.dk("run")

    said = "quality of 1 file: crapper could not be run, dryer is not installed"
    assert said in project.dk("show", "1") and "#1 done" in project.dk("status")


def test_one_more_of_what_was_there_before_is_the_works_own(
    project: Project, programs: Programs
) -> None:
    """Two functions of one name, as two methods of one class are to `crapper`, and code
    already written twice word for word: one more of either is found, though it looks
    like what was there."""
    tools(programs)
    twice = "def same():\n    return 1\ndef same():\n    return 1\n"
    (project.root / "legacy.py").write_text("def get():  # 12\ndef get():  # 3\n" + twice)
    project.git("add", "legacy.py")
    project.git("commit", "-qm", "too complex and written twice before the ticket")
    more = "def get():  # 12\\ndef get():  # 11\\n" + twice.replace("\n", "\\n")
    third = "def same():\\n    return 1\\n"
    coder = CODER + (
        f"mended = 'get legacy: 11' in prompt\n"
        f"write(legacy='{more}' + ('' if mended else '{third}'))\n"
        "if mended:\n"
        "    write(legacy=pathlib.Path('legacy.py').read_text().replace('# 11', '# 9'))\n"
    )
    project.configure(coder=coder + DONE)
    project.dk("add", "More", "--spec", "There is more.")

    project.dk("run")

    history = project.dk("show", "1")
    assert "get legacy: 11 (was 3)" in history and "get legacy: 12" not in history
    assert "legacy.py:3-4 and legacy.py:7-8" in history
    assert "legacy.py:5-6 and legacy.py:7-8" in history
    assert "legacy.py:3-4 and legacy.py:5-6" not in history, "written twice before the ticket"
    assert "[1 attempt]" in project.dk("status") and "#1 done" in project.dk("status")


def test_code_written_twice_that_the_work_changed_is_the_works_own(
    project: Project, programs: Programs
) -> None:
    """Left out is what was there word for word. A piece the work changed, were it only
    its first line, is the one to merge with its like: the change had to be made twice."""
    tools(programs)
    (project.root / "legacy.py").write_text("def one():\n    return 1\ndef two():\n    return 1\n")
    project.git("add", "legacy.py")
    project.git("commit", "-qm", "code written twice before the ticket")
    coder = CODER + (
        "last = 'return 2' if 'legacy.py:1-2' in prompt else 'return 1'\n"
        "write(legacy=f'def uno():\\n    return 1\\ndef two():\\n    {last}\\n')\n"
    )
    project.configure(coder=coder + DONE)
    project.dk("add", "Rename", "--spec", "One is uno.")

    project.dk("run")

    assert "1.00 legacy.py:1-2 and legacy.py:3-4" in project.dk("show", "1")
    assert "[1 attempt]" in project.dk("status") and "#1 done" in project.dk("status")


def test_a_coder_is_refused_the_look_of_a_ticket_with_no_work_here(project: Project) -> None:
    project.configure(coder=DONE)

    assert "has no work on this computer" in project.refused("quality", "7")


def test_without_the_tools_nothing_is_looked_at_and_nothing_said(project: Project) -> None:
    project.configure(coder=CODER + "write(a='def first():  # 30\\n')\nlook()\n" + DONE)
    project.dk("add", "Greet", "--spec", "Say hello.")

    project.dk("run")

    assert "quality" not in project.dk("show", "1") and "#1 done" in project.dk("status")
    assert "neither crapper nor dryer is installed" in shown(project)


def test_a_project_can_turn_the_look_off(project: Project, programs: Programs) -> None:
    tools(programs)
    coder = CODER + "write(a='def first():  # 30\\n')\n" + DONE
    project.configure(coder=coder, settings="quality_rules = false")
    project.dk("add", "Greet", "--spec", "Say hello.")

    project.dk("run")

    assert given(project, "crapper") == [] and "#1 done" in project.dk("status")


TEN = "def ten(x):\n" + "".join(f"    if x == {n}:\n        return {n}\n" for n in range(9))
NINE = "def nine(x):\n" + "".join(f"    if x == {n}:\n        return {n}\n" for n in range(8))
MEAN = (
    "def {name}({many}):\n    {kept} = [{one} for {one} in {many} if {one} > 1]\n"
    "    total = sum({kept})\n    count = len({kept})\n"
    "    return total / count if count else 0\n"
)


@pytest.mark.skipif(not all(REAL.values()), reason="crapper and dryer are not installed")
def test_the_real_tools_are_read_as_they_print(project: Project, programs: Programs) -> None:
    """What they print is read, so a change in how they print must show here."""
    for tool, path in REAL.items():
        programs.does(tool, f"import os\nos.execv({path!r}, [{path!r}, *sys.argv[1:]])")
    first = TEN + NINE + MEAN.format(name="mean", many="values", kept="large", one="value")
    again = MEAN.format(name="test_average", many="rows", kept="big", one="row")
    files = f"write(scores={first!r}, tests__test_scores={again!r})\n"
    mended = f"write(scores={NINE!r}, tests__test_scores={again!r})\n"
    coder = CODER + f"if 'ten' in prompt:\n    {mended}else:\n    {files}"
    project.configure(coder=coder + DONE)
    project.dk("add", "Scores", "--spec", "The mean of the large scores.")

    project.dk("run")

    history = project.dk("show", "1")
    assert "ten scores: 10" in history and "nine scores" not in history
    assert "scores.py:" in history and "tests/test_scores.py:1-5" in history
    assert "[1 attempt]" in project.dk("status") and "#1 done" in project.dk("status")
    assert project.merged(".metrics") is None
