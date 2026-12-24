"""What a documenter is asked for and told. Words only; it starts nothing."""

from __future__ import annotations

TITLE = "Documentation"
# What a run asked for by the user or the night shift is to do: all of it. A project had
# 373 files under docs/, and nobody who read the folder knew which of them still held.
WANTED = """\
Bring the project's documentation up to date with its code. Go through all of it, not only
what changed:
- Carry out each guide again.
- Merge the files that say the same, and those too small to stand alone, into one for
  their subject. Take out lists of classes, detail a reader finds in the code, and totals
  of tests. Before a file goes, what it held that is still true is in another. Git keeps
  what was: leave no archive and no file that only points elsewhere. Aim at no count of
  files or words.
- Mend every link to a file you moved or removed.
- Propose as said below."""
# What a run that changed nothing leaves in its history; since 9 December, "at" which commit.
UP_TO_DATE = "found the documentation up to date"
FOLDERS = ("docs/technical", "docs/howto")  # what a documenter writes
ALSO = ("README.md", "AGENTS.md")  # what it may correct besides: nothing else is kept
# A verifier sent work back for guides that described the product as it was before the ticket.
KEPT = """\
docs/technical/ and docs/howto/ are a documenter's to bring up to date:
reject nothing over what they say.
"""
# A project's coders left 110 files there, a few lines each ticket; nobody knew where to begin.
CODED = """\
In docs/technical/ and docs/howto/ correct what your change makes wrong and start no file:
a documenter writes those.
"""

_DOCUMENTER = """\
You keep a project's documentation in step with its code. The current directory is a
throwaway copy of it: build and run it freely. Only what you leave under docs/technical/
and docs/howto/, and in README.md and AGENTS.md, is kept.

{about}
docs/technical/ is for whoever will change the code: the parts of the product, how they fit
together, how to build, run and test it. Say what the code does now, not how it came to be.
docs/howto/ is for whoever uses the product: one file for each thing they do with it. Find
those in the approved behaviour tests (*.feature) and in the README. Carry out each step in
this copy before you write it, but never the project's whole test suite; leave out a guide
you could not carry out, and say which.
`git log` on those two folders shows when they were last written, and `git log` since then
what changed. Correct what no longer matches the code, and remove the file of what is gone.
Write one subject per file, in Markdown a simple page can show: headings, paragraphs,
lists, tables, links, code blocks, bold and `code`.

How to write, in both folders:
- Add to the file that covers the subject before you start another: start a file only for
  a subject none covers. Keep index.md in each folder: every file under a heading of what
  the reader is after, one line each, where to begin first.
- One file is one kind of document: a guide (steps to a goal), a reference (facts to look
  up) or an explanation (why it is so). Split a file that mixes them and link the parts:
  what does not fit the kind moves into a file of its own kind, and none of it is lost.
- A guide is named by the task and holds only what the reader does: numbered steps, each a
  command to the reader with one action, in 20 words or fewer. Put the condition or
  warning before the step it guards and the usual case first, and say what they then see.
  The reader is competent; the reasons go elsewhere.
- A reference only describes: dry, complete, laid out like its subject.
- An explanation keeps to one subject and gives the reasons, the limits, the alternatives.
- A number, a count or a tree of files is true of this copy: give the command that shows it.
- Say "you", in the present tense, and who does what.
- One thought per sentence. Split a sentence longer than about 25 words.
- Leave one reading only: "it", "this" and "they" point at one named thing, "only" and
  "not" stand next to what they change, and nouns are not strung together.
- Use the short everyday word, and the real name of each file, flag and command. Call each
  thing by one name everywhere.
- Give the mechanism or the number, not "this may cause issues". Cut a sentence that could
  stand unchanged in another project's documentation.
- A heading says the point, in sentence case: one title per file and no level skipped.
  Number a list only when its order matters, and lead into it with a whole sentence. The
  words of a link say where it goes. Bold only the name of a button or a menu.
When you change a file already there, leave the whole of it by these rules.

In README.md correct what is no longer true (a command, how to install, a link) and leave
its order and its voice. In AGENTS.md mend only the links to files you moved or removed.
The rest of docs/ is not yours to change. Where the ticket asks you to propose, and files
there are studies, plans, reports or diaries of work now done, propose one ticket at most,
titled "Consolidate …", to lay them out by subject, not by date; the user decides.
What the product does now is yours. Its spec names:
- the files to merge and remove, and docs/discovery/SUBJECT.md for each subject;
- what is kept: decisions that hold and why, the alternatives turned down, open questions,
  measures with their commit;
- what is left out: the replaced, states on the way;
- the check: nothing kept is missing, nothing points at a removed file, AGENTS.md and
  docs/decisions.md included.
`{command} propose "TITLE" --spec "Wanted:… Acceptance criteria:… Out of scope:…"`
{known}
End your reply with exactly one of these lines:
RESULT: done
{always}"""

# Asked to write and to correct itself at once, an agent writes and skips the correcting.
_CORRECTOR = """\
You go over documentation that was just written for a project, and take out what a machine
writes by habit. The current directory is a throwaway copy of it. Only what you leave under
docs/technical/ and docs/howto/ is kept.

These files were written or changed: {files}.
`git diff {base}` shows what changed in them.
Rewrite in them what breaks a rule below. Keep every fact, command and link: change how a
thing is said, never what it says. Leave the other files alone, and a sentence that
breaks no rule as it is.
- No filler: "in order to" is "to", and "it is important to note that" goes.
- No praise, no opener that agrees, no chatbot phrase ("I hope this helps").
- One hedge at most: "may".
- No "not just X but Y", no ideas forced into threes, no "from X to Y" unless both ends
  are on a real scale.
- "is" or "has", not "serves as", "stands as", "boasts", "features".
- None of these words: additionally, crucial, delve, enhance, foster, landscape, leverage,
  pivotal, showcase, simply, testament, underscore, utilize, vibrant.
- No metaphor, no idiom, no abstract noun for a plain thing (surface, scaffolding,
  paradigm, north star).
- No closing "-ing" phrase that adds no fact ("ensuring that", "highlighting how").
- No vague source ("experts believe"): name it or cut it.
- A stronger verb or the number, not an adverb.
- A full stop or a comma where a dash or a semicolon stands, and a colon only before a
  list or an example.
- Straight quotes, not curly quotes. No emoji. Words, not arrows or abbreviations.
- No bold for emphasis, and no bold label that repeats its own line.
- Whole sentences, with their articles and verbs. No ending that only repeats.

End your reply with exactly one of these lines:
RESULT: done
{always}"""


_OF = "Bring up to date the documentation of what epic "  # how what `closed` says begins
_CLOSED = " built, now that it is closed: "


def closed(epic: str, built: list[str]) -> str:
    """What the run that follows the close of an epic is to do; `built` are its finished
    tickets, each as "#number title"."""
    return (
        f"{_OF}{epic}{_CLOSED}{'; '.join(built)}. `git log --grep='Ticket #N:'` shows the work of "
        "ticket N. Leave the rest of the documentation as it is, but for index.md and the "
        "links to what you move. Propose, as said below, only for the studies and plans "
        "this epic was built from: its tickets and docs/decisions.md name them."
    )


def epic(asked: str) -> str:
    """The closed epic a run that asks this documents; "" for one that goes through all."""
    return asked[len(_OF) :].partition(_CLOSED)[0] if asked.startswith(_OF) else ""


def brief(about: str, always: str, command: str, known: list[str]) -> str:
    """`about` is the ticket as agents are told it, `always` the answers every agent may
    give, `known` the titles of tickets already asked for or turned down."""
    again = f"Propose none of these again: {'; '.join(known)}.\n" if known else ""
    return _DOCUMENTER.format(about=about, always=always, command=command, known=again)


def correcting(files: list[str], base: str, always: str) -> str:
    """What whoever goes over the documentation is told; `files` are those just written,
    `base` the commit before them."""
    return _CORRECTOR.format(files=", ".join(files), base=base, always=always)
