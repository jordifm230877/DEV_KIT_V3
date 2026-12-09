"""What a documenter is asked for and told. Words only; it starts nothing."""

from __future__ import annotations

TITLE = "Documentation"
WANTED = "Bring the project's documentation up to date with its code."
# What a run that changed nothing leaves in its history, before the commit it looked at.
UP_TO_DATE = "found the documentation up to date at"
FOLDERS = ("docs/technical", "docs/howto")  # all a documenter may leave behind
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
and docs/howto/ is kept.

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


def closed(epic: str, built: list[str]) -> str:
    """What the run that follows the close of an epic is told besides; `built` are its
    finished tickets, each as "#number title"."""
    return (
        f"Epic {epic} has just been closed. Begin with what it built: {'; '.join(built)}. "
        "`git log --grep='Ticket #N:'` shows the work of ticket N."
    )


def brief(about: str, always: str) -> str:
    """`about` is the ticket as agents are told it, `always` the answers every agent may give."""
    return _DOCUMENTER.format(about=about, always=always)


def correcting(files: list[str], base: str, always: str) -> str:
    """What whoever goes over the documentation is told; `files` are those just written,
    `base` the commit before them."""
    return _CORRECTOR.format(files=", ".join(files), base=base, always=always)
