"""The page reads a file of behaviour tests as scenarios and changes them one by one: nothing
else in the file moves. The page's own reader, run with Node."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest
from invented import BOATS

READER = Path(__file__).parent.parent / "server" / "src" / "dkserver" / "pages" / "gherkin.js"
pytestmark = pytest.mark.skipif(
    not shutil.which("node"), reason="needs Node to run the page's code"
)
# What a test asks for has the file `text`, its scenario called `title` as `one`, and the
# `group` that is in; `put(one, close)` puts a scenario back where it was once it is out.
ASK = f"""
import * as it from {json.dumps(READER.as_uri())};
import {{ readFileSync }} from "node:fs";
const {{ asks, text = "", title, words }} = JSON.parse(readFileSync(0, "utf8"));
const file = it.read(text), place = (one) => one.scenarios.findIndex((x) => x.title === title);
const n = Math.max(0, file.groups.findIndex((some) => place(some) >= 0)), group = file.groups[n];
const one = group.scenarios[place(group)];
const own = one && it.flat(file.lines.slice(one.from, one.to));
const put = () => {{
  const left = it.read(it.removed(file, one)), now = left.groups[n], before = place(group) - 1;
  const close = !it.blank(file.lines[one.from - 1]);
  return it.added(left, now, before < 0 ? now.start : now.scenarios[before].to, own, close);
}};
console.log(JSON.stringify(eval(asks) ?? null));
"""


def page(asks: str, text: str = "", **given: str) -> Any:
    sent = json.dumps({"asks": asks, "text": text, **given})
    done = subprocess.run(
        ["node", "--input-type=module", "-e", ASK], input=sent, capture_output=True, text=True
    )
    assert not done.returncode, done.stderr
    return json.loads(done.stdout)


def outline(text: str) -> dict[str, list[str]]:
    """The scenarios under each rule; those under none go first, under ""."""
    said = "file.groups.map((x) => [x.rule?.title ?? '', x.scenarios.map((one) => one.title)])"
    return dict(page(said, text))


TAGGED = """# language: en
@port
Feature: Berths

  # Agreed with the port
  @slow @nightly

  Scenario: Deep water
    Given a boat of
      \"\"\"
      Scenario: not one
      @nor-a-tag
      \"\"\"
    Then it fits

  Example: Shallow water
    Then it does not
"""
CLOSE = """Feature: Prices
Background:
Given a list
Scenario: One
Then 1
Scenario: Two
Then 2
@last
Scenario Template: Three
Then <n>
Scenarios: some
|n|
|3|
Examples: others
|n|
|4|
"""
BARE = "Feature: Nothing yet\n\n  Rule: Boats are paid for\n    Which is said here.\n"
FILES = {"boats": BOATS, "tagged": TAGGED, "close": CLOSE}


def every() -> list[tuple[str, str]]:
    names = [
        (kind, title)
        for kind, text in FILES.items()
        for of in outline(text).values()
        for title in of
    ]
    assert len(names) == 8
    return names


def test_the_scenarios_of_a_file_are_found_under_their_rules() -> None:
    rules = ["", "Every boat has a place it fits", "One booking is cancelled as one"]
    first, second = "A tender shares the berth", "The price follows the berths"

    assert outline(BOATS) == dict(
        zip(rules, [[], [first, second], ["Cancelling frees both berths"]], strict=True)
    )
    assert outline(TAGGED) == {"": ["Deep water", "Shallow water"]}
    assert outline(CLOSE) == {"": ["One", "Two", "Three"]}


def test_what_is_said_of_all_the_scenarios_is_told_by_where_it_stands() -> None:
    ruled = "Feature: A\nBackground:\nGiven a\nRule: R\nBackground:\nGiven b\n"
    asks = "[file.feature.title, file.background, ...file.groups.map((x) => x.background)]"

    title, everywhere, first, inside = page(asks, ruled)

    assert (title, everywhere["head"], first, inside["head"]) == ("A", 1, None, 4)


def test_a_scenario_goes_with_its_tags_and_comments() -> None:
    assert page("own", TAGGED, title="Deep water").startswith(
        "# Agreed with the port\n@slow @nightly\n\nScenario: Deep water\n  Given a boat of\n"
    )
    assert page("own", CLOSE, title="Three").startswith("@last\nScenario Template: Three")
    assert page("own", CLOSE, title="Two") == "Scenario: Two\nThen 2"
    assert page("own", BOATS, title="Cancelling frees both berths") == (
        "Scenario: Cancelling frees both berths\n"
        "  When she cancels the booking\n  Then both berths are free"
    )


def test_a_quoted_text_ends_with_the_marks_that_began_it() -> None:
    script = 'Given the script\n```\n"""Say hello."""\n```'
    text = f"Feature: A\nScenario: One\n{script}\nThen 1\nScenario: Two\nThen 2\n"

    assert outline(text) == {"": ["One", "Two"]}
    kinds = "it.linesOf(file.lines.slice(one.from, one.to)).map((x) => x.kind)"
    assert page(kinds, text, title="One") == ["step", "quote", "quote", "quote", "step"]


def test_a_cell_can_hold_the_mark_that_parts_the_cells() -> None:
    row = "  | berth\\|dock | 2 | ends in \\| |"

    said = page("it.linesOf([text])[0].cells.map((cell) => cell.trim())", row)

    assert said == ["berth|dock", "2", "ends in |"]


def test_a_scenario_saved_as_it_was_or_put_back_leaves_the_file_as_it_was() -> None:
    for kind, title in every():
        text = FILES[kind]

        assert page("it.changed(file, one, own)", text, title=title) == text, title
        assert page("put()", text, title=title) == text, title
        assert title not in str(outline(page("it.removed(file, one)", text, title=title)))


def test_a_file_that_ends_with_no_line_end_gets_one() -> None:
    assert page("it.changed(file, one, own)", CLOSE.rstrip("\n"), title="One") == CLOSE


def test_other_words_take_the_place_of_a_scenario_as_deep_as_it_stood() -> None:
    words = "\n@quick\nScenario: Tenders\n\n  Then both fit\n\n"

    said = page(
        "it.changed(file, one, words)", BOATS, title="A tender shares the berth", words=words
    )

    old = BOATS[BOATS.index("    Scenario: A tender") : BOATS.index("\n    @slow")]
    assert said == BOATS.replace(old, "    @quick\n    Scenario: Tenders\n\n      Then both fit\n")


def test_a_scenario_taken_out_takes_the_empty_lines_after_it() -> None:
    start, end = BOATS.index("    Scenario: A tender"), BOATS.index("    @slow")

    assert page("it.removed(file, one)", BOATS, title="A tender shares the berth") == (
        BOATS[:start] + BOATS[end:]
    )
    only = "Feature: A\n\n  Scenario: Only\n    Then it is\n"
    assert page("it.removed(file, one)", only, title="Only") == "", "nothing is left of the file"


def test_a_new_scenario_stands_as_those_around_it() -> None:
    add = "it.added(file, group, one ? one.to : group.start, words)"
    words = "Scenario: New\n  Then it is"

    after = page(add, CLOSE, title="One", words=words)
    first = page(add, "Feature: A\n  Some words.\n", words=words)
    alone = page(add, "Feature: A\nScenario: One\nThen 1", title="One", words=words)
    ruled = page(add.replace("group", "file.groups[1]"), BARE, words=words)

    assert after == CLOSE.replace("Then 1\n", "Then 1\n\nScenario: New\n  Then it is\n\n")
    assert first == "Feature: A\n  Some words.\n\n  Scenario: New\n    Then it is\n"
    assert alone == "Feature: A\nScenario: One\nThen 1\n\nScenario: New\n  Then it is\n"
    assert ruled == f"{BARE}\n    Scenario: New\n      Then it is\n"


def test_a_file_without_its_scenarios_keeps_all_the_rest() -> None:
    assert page("it.bare(text)", CLOSE) == "Feature: Prices\nBackground:\nGiven a list\n"
    assert outline(page("it.bare(text)", BOATS)) == dict.fromkeys(outline(BOATS), [])
    tight = "Feature: A\nScenario: One\nThen 1\nRule: B\nScenario: Two\nThen 2\n"
    assert page("it.bare(text)", tight) == "Feature: A\nRule: B\n"


@pytest.mark.parametrize(
    ("words", "why"),
    [
        ("", "Begin with “Scenario:” and what it shows."),
        ("When she cancels", "Begin with “Scenario:” and what it shows."),
        ("Feature: A\n  Then it ends", "Begin with “Scenario:” and what it shows."),
        ("Mine\nScenario: A\n  Then it ends", "Begin with “Scenario:” and what it shows."),
        ("Scenario:\n  Then it ends", "Give the scenario a name after “Scenario:”."),
        ("Scenario: A\n  Then x\nScenario: B\n  Then y", "Write one scenario at a time."),
        ("Scenario: A\n  Then x\n  Thus   y", "no word of Gherkin: “Thus y”."),
        ("Scenario: A\n  Given\n  Then x", "One line has only its first word."),
        ("Scenario: A\n  When x\n  And y", "a line that begins with “Then”."),
        ("Scenario Outline: A\n  Then <x>", "An outline needs its “Examples:” table."),
        ('Scenario: A\n  Then x\n  """\n  Thus\n  Then\n  """', ""),
        ("@a\n# b\n\nScenario: A\n  * x\n  But y\n  Then z\n  | a |", ""),
        ("Scenario Outline: A\n  Then <x>\n  Examples: some\n    | x |\n    | 1 |", ""),
        ("Scenario Template: A\n  Then <x>\n  Scenarios:\n    | x |\n    | 1 |", ""),
        ("Example: A\n  Then x", ""),
    ],
)
def test_what_is_no_scenario_is_told_why(words: str, why: str) -> None:
    said = page("it.wrong(words)", words=words)

    assert said.endswith(why) and bool(said) == bool(why)


def test_the_name_of_what_the_user_wrote_is_its_first_heading() -> None:
    assert page("it.titleOf(words)", words="@a\nScenario:  Two   boats \n Then x") == "Two boats"
    assert page("it.titleOf(words)", words="Then x") == ""


def test_the_lines_of_a_scenario_are_told_by_what_they_are() -> None:
    text = '@a\nScenario: A\n\n  A word on it\n  Given x\n  *\n  """\n  Then\n  """\n  |a| b |'
    lines = page("it.linesOf(words.split('\\n'))", words=text + "\nExamples: some")

    assert [one["kind"] for one in lines] == [
        *("note", "note", "step", "step", "quote", "quote", "quote", "cells", "step"),
    ]
    assert lines[1] == {"kind": "note", "line": "A word on it"}
    assert lines[2] == {"kind": "step", "word": "Given", "rest": "x"}
    assert lines[3]["rest"] == "" and lines[7]["cells"] == ["a", " b "]
    assert lines[8] == {"kind": "step", "word": "Examples", "rest": " some"}
