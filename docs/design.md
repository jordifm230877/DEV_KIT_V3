# Design

Agreed with the user on 2026-11-12. This page is the whole design; if it stops fitting on
one page, the design has grown too much.

## Why a third version

- **V1** is simple to use, but the agents carry the process: long instructions plus an issue
  tracker (Beads) used as task list, message channel and archive at once. Smaller models
  misread the instructions and the process breaks. Only coders can be more than one.
- **V2** moved the process into the program and became reliable, but was built to survive
  every imaginable failure before being used, and grew to about 88,000 lines.
- **V3** keeps the middle: **the program carries the process; an agent only ever receives
  one concrete job.**

## The development cycle

1. The user and the Principal discuss what to build and write one or more **epics**.
2. Epics are split into **tickets**: what is wanted, and the acceptance criteria.
3. A test-writer agent turns each ticket into **behaviour tests** in Gherkin
   ("given, when, then"), as `.feature` files. If there is a verifier, it looks them over
   first and sends back scenarios that are not about what a user of the product sees.
4. **The user approves the behaviour tests.** From then on their text is read-only: the
   program rejects any delivery that changed it. If a test turns out to be wrong, the agent
   says so and the user decides. In an epic the user trusts (`dk trust "EPIC"`), the
   verifier's approval stands for the user's.
5. A coder writes the code, its own tests and the code that connects the Gherkin sentences
   to the product.
6. The program runs the project's checks on the ticket's work: the build, the unit tests
   and the behaviour tests of that ticket alone.
7. A verifier reads the code and judges how the work is done: cheating, work outside the
   ticket, poor quality, and whether the connecting code really exercises the product. It
   then runs the product as a user would and goes through the acceptance criteria one by one.
8. The program merges. Rejected work goes back to the coder with the reason. After the
   configured number of failed attempts the ticket stops and the user is told.
9. When the tickets of an epic are finished the user closes it: the program runs the
   project's whole test suite, and what fails becomes a ticket of the epic.

Several coders and verifiers may exist; tickets run in parallel, merges happen one at a
time.

## The pieces

| Piece | Does | Does not |
|---|---|---|
| `config` | Reads `devkit.toml`: agents, checks, limits | — |
| `tickets` | The ticket list: where each ticket is and what happened; asks whoever keeps it, by name | Decide anything |
| `folder` | The ticket list kept in the project's folder (SQLite): the statement that answers each question | Decide anything |
| `central` | Asks the server that keeps the lists of several projects: its address, this computer's key, how a question travels | Know what a ticket is |
| `keeping` | Says where a project's list is kept, from its settings; begins it on a server or moves it there (`dk transfer`); holds the project's work for one program of this computer at a time; a composer | Decide anything |
| `process` | The cycle as a list of steps, the shorter ones of an audit, a documentation run, the lessons of an epic, its close and the reading of a report from outside, and the rule for moving along them | Touch files or programs |
| `director` | Carries out the step each ticket waits for; the only piece that decides | Talk to models or Git directly |
| `unaided` | The steps the program carries out itself, with no agent: a ticket's checks, the whole test suite when an epic is closed, the merge; a composer | Decide what comes next |
| `jobs` | The jobs agents are given on a ticket: what each is told and what its answer means; a composer | Decide where a ticket goes next |
| `behaviour` | The behaviour tests of a ticket: read-only for its coder, and what the user makes of them on the page until the ticket's copy has it; a composer | Read Gherkin |
| `asked` | What the user asks for from the page: each order by its name, carried out as the command that does it; a composer | Start anything |
| `orders` | What the user, or the Principal for them, asks of a ticket with a command or from the page: send on, give up, pause, add a note, decide; a composer | Start anything |
| `writing` | What is asked to be written in the ticket list: a ticket, a proposal, a ticket rewritten, a proposal moved or deleted, a fault seen again; a composer | Start anything |
| `epics` | What is asked about an epic: begin, describe, rename, delete, close, reopen, trust; a composer | Start anything |
| `upkeep` | Work on the whole project, not one ticket: writes audits and documentation runs for the user, the close of an epic and the night shift, the lessons of a closed epic and the job that reads a report from outside; sets when the night shift starts; a composer | Start anything |
| `nightly` | Has the system start commands at set times, given as a crontab line (systemd timers, or launchd on macOS) | Know what a command does |
| `principal` | What the Principal is told, in the conversation and about a stopped ticket | Start anything |
| `agents` | Starts an agent program, hands it one job, reads its answer | Know the process |
| `shown` | Turns what Pi, Claude and Codex print into lines a person can read | Start anything |
| `spent` | Counts the tokens a job sends its model and the ones the model writes, from what Pi, Claude and Codex print | Start anything |
| `briefs` | The short instructions each role receives | — |
| `audits` | The kinds of audit and what an auditor is told | — |
| `documents` | What a documenter is asked for and told, and the folders it may write | — |
| `lessons` | The form of a lesson and how long it may be; whose a lesson is; which are old enough to weigh; what the verifier who weighs them, the auditor who writes them, the verifier who checks them and those given them are told | — |
| `triage` | A report handed in from outside: how it is kept as a job, which tickets whoever reads it is shown, what that agent is told | Know the ticket list |
| `choosing` | Which of many lessons a ticket is given: those a small model says apply to what it asks (an Ollama on the network, or OpenAI's Decisions API), or the nearest by shared words | Know what a lesson is |
| `learning` | The lessons kept with the ticket list: which a ticket is given, what an auditor finds in its copy, what is kept of what it leaves, and what the user writes and takes out; a composer | Start anything |
| `workspace` | A separate copy of the code per ticket; merging; bringing the project from its remote and sending it there | Decide when to merge |
| `pulls` | Opens, looks at and merges a ticket's pull request on GitHub, through `gh` | Know what a ticket is |
| `checks` | Runs the project's check commands | Interpret results |
| `quality` | Has `crapper` and `dryer` look at the files of a ticket's work: how they are asked, and what counts as the work's own | Know what a ticket is |
| `screen` | One Herdr tab per agent, showing what it is doing, and one for the board; watch-only | Affect the run |
| `forms` | The headings a ticket and an epic are written under; the user's editor for a long text | Know the ticket list |
| `starter` | Writes a first `devkit.toml` and `AGENTS.md` (`dk init`) | Overwrite anything |
| `preflight` | Finds what would stop the first ticket (`dk check`); a composer | Change anything |
| `views` | What the user is shown: the ticket list, the board, one ticket, an agent's work as it happens; a composer | Change anything |
| `sending` | Sends the server what the page shows and only this computer has: its team, the project's documents, the last lines of each agent's work | Know what a ticket is |
| `paint` | Colour for one line of an agent's work or of the board | Know agents or tickets |
| `arguments` | The words of the `dk` command: its commands and their options | Carry anything out |
| `cli` | Carries out each `dk` command with the other pieces; a composer | Decide where a ticket goes next |
| `child` | Shared groundwork: run a program with a time limit and a stop signal | Know any piece |
| conversation (`dk talk`) | The Principal talks with the user; its only tool is the `dk` command | Approve or reject unless the user says so, finish tickets or skip steps |
| stop review | A ticket that stops goes to the Principal as a job: it answers from what the project already says, or explains the stop to the user | Decide for the user, change files |

The server (`server/src/dkserver/`) has a few pieces of its own: `store` keeps the lists in
PostgreSQL and carries out each question `dk` names; `answers` answers `dk` and the page over
HTTP; `page` knows what the page may ask for and has each thing said by one piece (`boards`,
`papers`, `numbers`, `taught`, `written`), or carried out by `dk`'s own. The page itself
(`pages/`) is plain HTML, CSS and JavaScript modules with no build step, one file for each
part of it, and its letters (`fonts/`) come from the server too: it asks nothing of the web.

An agent answers every job in one of three ways: done, blocked (with the reason), or a
question for the user. It never needs to know what happens next.

## Rules that keep it small

- Pieces do not import each other; only the composers do (`director`, `cli` and those the
  table calls a composer). `child` is groundwork any piece may use.
- No piece is longer than 350 lines, and neither is a file of the server or of its page.
- No runtime dependencies beyond Python, Git, Herdr and the agent programs.
- Protection is added only for problems that have actually happened.
- A lost or failed job is begun again, never resumed mid-way; whoever begins it finds in the
  ticket's copy what a tester or a coder had left there.

`tests/test_shape.py` enforces the first three.

## What it defends against

Mistakes and accidents: an agent that misunderstands, dies, hangs or leaves a Git hook
behind; checks that fail; work that cannot be merged. It does not defend against a hostile
program running as the same user, or an agent that deliberately goes looking for ways around
the process.

## Build order

Each step ends with something usable.

1. **One ticket end to end** with one Pi coder, from the command line. *(done)*
2. Verifier steps; several agents per role; tickets in parallel; the behaviour-test step
   with its approval and read-only rule; epics. *(done)*
3. Herdr tabs. *(done)*
4. Conversation with the Principal. *(done)*
5. Claude and Codex as agent programs. *(done)*
6. One ticket list for several computers: the server and its keys; several computers at
   once, with the code travelling through Git and pull requests; the page for every
   project; moving the projects that exist (`dk transfer`). *(done, on the branch
   `centralized_devkit`)*
7. Later: a second-opinion agent.

## One ticket list for several computers

A project can be worked from different computers, by the user alone or by several people,
and one page shows every project. A project without `[server]` in its `devkit.toml` keeps
its own list in its folder and is worked from one computer. Both ways are supported until
the user's projects have moved; then the one in the folder goes.

### The server

- **A server holds the lists.** A program apart (`server/`), on another computer, keeps
  every project's epics, tickets and history in PostgreSQL and answers `dk` over HTTP. Git,
  agents, checks and merges stay on the computer that works the project. `dk` gains no
  dependency; the server needs the PostgreSQL connector and carries `dk` itself.
- **How `dk` and the server talk.** Every operation of the list has a name; `dk` sends the
  name and what it needs, and the keeper, folder or server, carries it out as one statement,
  whole or not at all. The server keeps a few connections to PostgreSQL open: opening one
  per question made the tests five times slower.
- **Telling projects apart.** `dk init --server ADDRESS` has the server make an identifier
  and writes both under `[server]` in `devkit.toml`, which is in Git, so every clone is the
  same project. The server gives each ticket its number, so two computers never make the
  same one.
- **Who may ask.** Each computer has a key of its own, made on the server
  (`python -m dkserver key NAME`), given with `dk key ADDRESS` and kept in the user's folder
  (`~/.config/devkit/keys.toml`), never in Git. The server keeps only its fingerprint, and
  with each line of a ticket's history the computer that wrote it. The nginx in front of the
  server encrypts the connection.
- **How much a request carries.** The nginx in front takes ten megabytes per request
  (`client_max_body_size 10M` in its site). It took one, which nobody had chosen: it is what
  nginx takes when its site says nothing. It is why a list is transferred ticket by ticket.
  What is sent is not compressed: nothing has yet come near the ten.
- **Tests.** The tests of `dk` run against both ways of keeping the list. Those that need
  the server start a real one with PostgreSQL in Docker, and are skipped where there is none.

### Several computers at once

- **A ticket is with one computer.** A computer takes a ticket before it works on it
  (`claim`, one statement, so two that ask at once do not both get it). The director of
  another computer passes it by, and the list says `on NAME`.
- **Work on the whole project** (an audit, a documentation run, the lessons of an epic) is
  done by one computer at a time, so that two never write the same pages.
- **Each computer may have its own team.** `.devkit/computer.toml`, outside Git, may hold
  `[[agents]]`, `agent_minutes` and `check_minutes` in place of the project's. Its team has
  every role of the project's, so that no step is passed by on one computer and done on
  another, or the Principal alone: that computer writes, answers and decides, and `dk run`
  and `dk night` refuse there.

### The code travels through Git

- **A remote is needed** for a project on a server or merged by pull request (`origin`, or
  the only one there is). `dk` brings the main branch from it before a ticket's copy is
  made and before a merge, when the project only has to move forward; otherwise it refuses
  and the user brings it. It ignores the user's `pull.rebase`, which brought nothing into a
  folder with an uncommitted change.
- **Merged here** (`merge = "direct"`, the default): `dk` merges into the main branch and,
  for a project on a server, sends it. If that cannot be sent the merge is taken back and
  the ticket stops at `merge`, so that, sent on, it is merged again on what the remote has.
- **Or by a pull request** (`merge = "pull-request"`): the ticket's branch is sent to GitHub,
  `dk` opens a pull request with `gh` and looks at it every half minute. Failed checks send
  the ticket back to the coder; a pull request closed unmerged stops it. `dk` merges it when
  no check is pending or failed, but never within a minute of new work: for some seconds
  GitHub shows no checks and calls it ready. The branch takes in the main branch only before
  the pull request is opened, when GitHub finds it behind and while what it took in is still
  to be checked, as after a run cut short; at every look its checks there would never end.
  Until then the list says `waits for its pull request` and the tickets that follow it wait.
  Audit reports, documentation and lessons join the project the same way.
- `dk run` ends while a pull request waits, and the next run takes it up. The night shift
  does not: it stays until its pull requests are merged or stopped. A night's audit report
  once waited nine hours, because the run that opened its pull request ended a second
  later and the conversation was on another computer, which started no other work on the
  whole project meanwhile. A pull request GitHub never lets through keeps that night
  shift running.

### The page

- **One board for every project**, handed out by the server. Its columns are the states a
  ticket goes through, and each epic is a band across them that says which of its own states
  it is in (proposed, preparing, building, closing, closed) and what is still being written
  of it, its documentation or its lessons. A ticket there is its number, its title and, while somebody is
  on it, the name of their computer. The board of all the projects is narrowed to some of them
  with a press; inside a project it is the same with that project alone. Above it are the
  numbers and who is working now. Agreed with the user on 2026-12-24, who chose this look
  among three. A project that keeps its list in its folder has no page.
- **Papers.** A ticket or an epic opens as a paper over the board, with an address of its
  own: what was asked, what was added to it since and by whom, its behaviour tests, what
  each agent did and what happened, and at its foot what can be decided now. What waits for
  the user is not listed apart, as the user asked: it is marked on the board, comes first in
  its column, and the title of the browser's tab counts it.
- **What is done there**: approve behaviour tests or send them back, and first write, change
  or take out a scenario; accept a proposal, in the epic it is in or in another, or turn it
  down; answer, give up, pause or add a note to a ticket; rewrite one that still waits for the
  user's word; name and describe an epic, trust it or withdraw that; begin an epic and write
  tickets in it, each with the tickets it waits for; delete a proposal, or an epic with no
  ticket; write, change and take out lessons. The server carries these out with the same code as the commands, and still
  touches no Git, agent or check.
- **The numbers** are the tickets merged and the tokens sent and written, by day, week, month
  and year, of the projects shown. They are read from the tickets' histories, where each job
  leaves what it spent and, since this page, the merge its moment: a ticket finished before
  that counts on the day of the last thing that happened to it. One that merges nothing (the
  whole test suite, lessons, documentation found up to date) is not counted. The days are
  those of the time zone the browser is in.
- **It keeps itself up to date.** Every two seconds the page asks for what it shows, and once
  a minute for the numbers, and draws it over what is there: what is being written, where the
  reader is and what they unfolded stay. What is written and not saved is kept, for each
  ticket and epic, while the page is open, also when the ticket went on without it; a title or
  a description that somebody else changed meanwhile is not written over.
- **Tried in a real browser.** `tests/test_page_*.py` press and read the page in a Chromium
  (`tests/browser.py` starts it and speaks to it) with invented projects, and in
  `test_page_whole.py` with a real server and `dk` behind it. They are skipped where there is
  no Chromium. They took the place of a stand-in for a browser, which could not tell where the
  focus went, what a finger can press or that a part of the page never arrived.
- **Who may look and decide.** Whoever has a code (`python -m dkserver code NAME`), typed
  into the page; the server keeps its fingerprint. Without it the page shows nothing, as it
  holds every project's documents. A computer's key does not unlock it: that computer's
  agents can read the key.
- **What a computer sends**, so that the page has it with that computer off: a ticket's
  behaviour tests when they are written; and, while `dk run`, `dk talk` or `dk night` works,
  its team, then every few seconds the Markdown files under `docs/` and the last 200 lines
  of each agent's work that changed. The page lists the agents of the computers working now.
  The whole of an agent's work stays on its computer (`dk follow`).
- **What each agent did is kept.** When a job ends, `dk` sends the server all the agent
  wrote in it, once, with the ticket, the step, the failed attempts before it, the agent,
  how long it took, how it answered and what it spent; the server adds the computer and the
  time. It is for audits and for studying across tickets what went well or wrong, further
  than the reason of a rejection goes. A job, not the file of an agent, which grows without
  end and mixes tickets. Of work longer than 800 000 characters the end is kept, with a
  first line that says how much was left out: the end is where it failed, a request
  carries ten megabytes and a character can take twelve bytes of it. The longest of 2 412
  real jobs had 132 368. Nothing is thrown away yet: how much it takes is looked at first.
  The paper of a ticket lists its jobs and leads to each. A server older than `dk` does not
  know the question and refuses every job, so the server is brought up to date first. A
  project that keeps its list in its folder sends nothing. Not kept: the output of the
  checks, which stays under `.devkit/logs/ticket-N/`; its failure is in the ticket's history.
- **Documents** are drawn by a small Markdown reader of the page's own
  (`pages/markdown.js`), not a library from the web; nothing a document says is run, and a
  link is followed only to the web or to another document. Audit reports are listed apart,
  by day, the latest first.
- **Epics.** An epic follows another when one of its tickets follows a ticket of the other;
  that is worked out, not stored.

### Moving a project there

`dk transfer ADDRESS` sends the list a project keeps in its folder to the server, with its
numbers, epics, history and behaviour tests, then its documents, and writes `[server]`. It
refuses while work goes on in the project, and its code must have a remote. A ticket with a
copy on this computer stays with it; the others are anybody's. Cut off, the command is given
again and ends with one project there. The list in the folder is left, unread.

## Decisions taken while building

What the product does now, by subject. How each decision was reached is in Git.

### Tickets and epics

- What agents write has a fixed form: a ticket `Wanted:`, `Acceptance criteria:` and
  `Out of scope:`, an epic `Goal:`, `Includes:` and `Excludes:` (`dk epic NAME --spec`).
  `dk` refuses an agent a ticket, proposal or epic that lacks a part or has one empty or out
  of order, and an agent must describe an epic before writing tickets for it. The user,
  typing by hand, writes as they like.
- Every ticket belongs to an epic: `dk add` refuses one that names none, since the whole
  test suite runs when an epic is closed and would never meet it.
- A ticket an agent writes with `dk add` waits at `proposed` as a proposal does, with what
  it follows and whether it takes behaviour tests as written, until the user accepts it:
  one by one, or `dk approve --epic NAME` for every ticket that waits in the epic. Written
  in a conversation, the tickets of an epic were taken up at once, before the user had read
  them. One the user writes starts unasked, and so does one the program writes.
- Exploring is not a ticket: the Principal studies and asks in the conversation, and tickets
  are only for changes that can be checked.
- `dk add --after N`: the ticket starts only once those it follows are merged or cancelled,
  so its copy begins with their work. Tickets without it advance side by side.
- `dk cancel` gives a ticket up wherever it is; any agent may run it. A job in progress
  ends and its result is ignored; the director removes the copy at the end of a run, never
  the command, so that no copy is removed under a working agent.
- `dk pause` leaves a ticket stopped where it is, with its copy and what the next agent was
  to be told, until `dk retry` sends it on. A job in progress ends and its result is kept,
  but nothing follows it; a merge that waits its turn does not begin.
- `dk edit N` rewrites the title or text of a ticket nobody has worked on yet (with neither
  option, in the user's editor). The user and the Principal may; the history keeps what it
  said before. Once worked on it is refused, as tests or code would be left for a ticket
  that says something else; `retry --note` adds to it instead.
- On the page the user rewrites a ticket until they have approved it: a proposal, and also
  one whose behaviour tests wait for them, since there they see the two together and can
  change both or send the tests back. Agreed with the user on 2026-12-24. Approved, it only
  takes notes.
- What the user says with `dk retry --note` or `dk reject --note`, or notes on the page, is
  added to the ticket itself, so every agent after reads it. The page tells it apart from
  what was asked.
- A ticket the user writes on the page is a proposal too, as they asked on 2026-12-26: with
  `dk run` going, an agent would take it up before they had read it again. While it is one
  they change what it waits for; tickets that would wait for each other are refused.
- A proposal is deleted with its history, unless a ticket that is not over waits for it, which
  would then start unasked; its number is not used again. Once accepted a ticket is only
  given up. An epic is deleted while it has no ticket: a real project kept two on its board
  that had been described and never used. Both are only on the page.
- `dk close EPIC`, once all its tickets are merged or given up, is the user's statement that
  it is finished: the list shows it as one line and it takes no more tickets. `dk reopen`
  undoes it.
- Where the project has a whole test suite (`[checks.epic]`), `dk close` writes
  `Close EPIC` instead, a job of one step, `suite`, run in a fresh copy: a job because the
  suite can take an hour and the board should show it. If it passes the epic closes. If it
  fails the program writes a ticket in the epic with what failed, which takes no behaviour
  tests and needs no acceptance; the suite runs again once it is merged, as it does after a
  ticket that came into the epic while it ran. The copy of a failed run is kept until the
  next one, since a suite may name only a log inside it.
- The suite run is the one that the settings in that copy say, as with a ticket's checks. A
  `dk` that ran the one it had read as it started found its file gone, and a coder spent a job
  on it. Settings that cannot be read there, or that say no suite, stop the closing.
- An agent can propose a ticket (`dk propose`); it waits at `proposed`, in the epic of the
  ticket its agent was on, until the user accepts it (`dk approve`) or turns it down
  (`dk reject`). It is accepted only inside an epic: `dk move N --epic NAME` or `--no-epic`
  moves a proposal, for the user and the Principal only. Agents get a command rather than a
  format, so nothing has to be read out of a model's prose.

### Behaviour tests

- The program does not check that behaviour tests fail before the code exists: without the
  coder's connecting code they cannot pass anyway.
- Whether a ticket takes behaviour tests is something it says: every ticket starts at the
  first step, and the steps about behaviour tests are skipped for one that takes none. A
  ticket that changes nothing a user can see is written with `--no-behaviour-tests`; it is
  still checked and verified. An agent that writes a ticket must say which, and the list and
  the page mark a ticket that takes none.
- Accepting a proposal with `--no-behaviour-tests` records that before the ticket starts,
  since a run going on takes it up at once.
- A ticket stopped before its behaviour tests are approved can be sent on without them
  (`dk retry N --no-behaviour-tests`, on the computer that has its copy): what its
  test-writer wrote leaves the copy. It is refused once tests are approved, and while they
  are being written.
- A test-writer that writes no scenarios sends the ticket on as one that takes none: it is
  told to write none when no user would see the change. One that left no file at all was
  taken for one that had not worked: seven real tickets were asked again, and four stopped.
- The test-writer puts scenarios where the project's `AGENTS.md` says, else under
  `features/`. It writes none for what an existing scenario checks, gives a rule its telling
  cases rather than every value, writes scenarios that stay true while later tickets change
  the product, none that needs the whole test suite run, and no line of free text starting
  with a Gherkin keyword. DevKit parses no Gherkin: the project's runner decides.
- Behaviour tests are vetted by the verifier before the user sees them (step `vet`, skipped
  without one), against the same rules.
- Approving and rejecting behaviour tests is the user's own act: `dk` refuses it to any
  program an agent started. In the conversation the Principal may pass the user's word on
  (`--conversation` in its command, as a variable does not reach every command Codex runs);
  the history says so. On a job no agent can. Sending tests back uses up no attempt.
- Read-only means the `.feature` files the ticket's test-writer wrote; a coder may add
  scenarios of its own. Changed or deleted ones are put back and the work is returned.
- What the project gains in such a file while the ticket is built counts as approved. Where
  the two collide the ticket stops before its coder, and `dk reject N` has its test-writer
  join them, to be approved again. Put back as first approved, the file of one real ticket
  took another ticket's scenario out of the project, and nobody was told.
- The user has the last word on the scenarios themselves, on the page and while they wait for
  approval: they write some of their own, change them, or take one out and say why. Agreed
  with the user on 2026-12-24.
  - The page alone reads the Gherkin: it sends all that the file is to say, all that it said
    before and what was done to which scenario. The server keeps what was made apart from what
    the test-writer left, so that a scenario taken out can be put back, and refuses a change
    made to a file that says something else by then, as it would undo another.
  - A scenario is told by its name: those that share one in a file, and a file in another
    language of Gherkin, are shown and only read. They can be sent back.
  - Nothing is written in the ticket's copy until the user decides, since another computer may
    have it. Approved, the ticket waits at `approve` with the note `approved with the user's
    own changes` until that computer has written them there, and they are then as read-only as
    the rest. A ticket left with none goes on as one that takes none.
  - Sent back, they are written there before the test-writer begins. Either way the ticket
    says which scenarios are the user's, to be kept, and which they took out and why, so that
    no agent writes them again.
- `dk reject` also works after approval: wrong tests go back to the test-writer and are
  approved again. Of a paused ticket somebody is still at work on, or whose merge is being
  checked, how that ends then counts for nothing; what was written stays in the ticket's
  copy. Once a ticket is merged, a later ticket's test-writer may change or remove its tests,
  approved again as that ticket's own.
- `dk trust "EPIC"` lets the behaviour tests of that epic go on to the coder once a verifier
  has approved them; `--withdraw` ends it, and `dk trust` alone lists trusted epics. Only the
  user gives it, as an agent that could would approve in the user's name; without a
  verifier the ticket still waits. The Principal is not the one who approves: it wrote the
  ticket.

### Steps, checks and merging

- A ticket goes through `specify`, `vet`, `approve`, `code`, `check`, `verify` and `merge`.
  A step whose role no agent has is skipped and the history says so; only the coder is
  required. A coder that would have to guess asks; nobody examines a ticket before the
  work.
- As many tickets are built at once (from `code` to `merge`) as there are coders; preparing
  behaviour tests and work on the whole project do not count. Agents are handed out in
  ticket order.
- Only the program runs the project's checks. Agents are told so (a coder runs only the
  tests of what it changes), and the Principal never writes the checks as an acceptance
  criterion.
- No ticket has the whole test suite run on its work: after the coder the program runs
  `[checks]` (the build and unit tests) and `[checks.behaviour]` with that ticket's
  `.feature` files alone, put where the command says `{features}`. `[checks.epic]` runs when
  an epic is closed.
- A check may name `paths` or a `component` (from `[components]`), and is then run only on
  a ticket whose work changed a file within them. A file within nobody's paths has every
  check run, as a check left out lets a fault through. The history says which ran and which
  were left out.
- The history of a ticket says how long each check that passed took (`checks took: unit
  192 s`), and so does the close of an epic for its whole suite: a real suite came to take
  over an hour and nothing kept said which check, or since when.
- A ticket's work is checked by its own copy of `devkit.toml`, since that is what joins the
  project with it; a ticket that changes a settings file has that said in its history.
- `devkit.toml` may `include` other settings files. What two files both set is refused,
  since a silent winner hides a mistake; their `[[agents]]` are joined.
- Before a test-writer or coder starts, the ticket's copy takes in what the project gained;
  a collision goes to the coder as files to resolve, and so does a file saved with its conflict
  markers: test-writers, who write no code, left some in four real tickets.
- At `merge` the copy, put back as it was saved, takes in what the project gained meanwhile
  and the checks run again, unless all that came is under `docs/` or is `devkit.toml`. Not at
  every step: a collision found between the check and the verifier would have nobody to
  resolve it.
- A ticket's copy keeps the commit it was made from, or its checks last ran on to their end,
  whatever they said (the Git reference `refs/worktree/checked`, which goes with the copy),
  and at `merge` they run for what came after it. So those cut short, as by closing the
  conversation, are made again: the next run found nothing new to take in, and merged work
  that had never been checked with what it joined. A copy an older `dk` made says nothing,
  and is checked once more.
- A job of which only some paths are kept (lessons, documentation, a report) concludes an
  update left to resolve with what its agent made of them; otherwise the same collision came
  back at every `keep`.
- A project begun from nothing has no checks: every run says so, and the Principal is told
  that a project's or component's first ticket adds them to `devkit.toml`, and to `AGENTS.md`
  only the command that runs them and the rules an agent must follow.

### Agents

- Pi, Claude Code and Codex are the agent programs; each agent names its own. They run with
  their permission checks and sandbox off: the user chose Pi's freedom over a gatekeeper
  that could refuse a command a project needs. A reviewing Pi or Claude gets no editing
  tools, and what any reviewer changes is thrown away.
- Each job is a fresh run with no memory; what it needs is in its brief. An agent that stops
  to ask picks its job up again when the ticket is sent on (Pi, Claude and Codex keep a
  session), as starting again made agents decide rather than ask. Once the ticket is at
  another step that session is forgotten.
- Claude agents start with their own notes off (`CLAUDE_CODE_DISABLE_AUTO_MEMORY`): a
  verifier's grew unread and a habit written there cost a ticket hours. The lessons are the
  one memory a project keeps.
- Every agent may look things up on the web unless the project says `web = false`. Pi needs
  an extension for it (`pi-codex-search`, or any tool with `web` in its name), which DevKit
  does not install.
- A Pi reviewer has `codemode`: its scripts call only the tools a reviewer has, so they
  write no file.
- How hard an agent thinks is set per agent (`reasoning`), passed on as written.
- Agents are told to run a long command in the background with its output in a file: their
  program cuts off a long command, and DevKit cannot change that.
- A coder may add one line for the user to its answer (`RESULT: done: ...`), kept in the
  ticket's history. No reviewer is shown it, as the writer's account can talk a reviewer
  into accepting.
- The coder's brief carries quality rules by default (failing test first, smallest change,
  causes not symptoms, comments only for why, `mutator` where installed);
  `quality_rules = false` leaves them out.
- The program has `crapper` and `dryer` look at a ticket's work, where they are installed,
  before its checks (`quality_rules = false` leaves that out too), and a coder asks for the
  same look before it finishes (`dk quality N`). No verifier runs them. Each agent ran them
  its own way before: a coder with `--changed`, which reads `git status` and so left out
  the test files and what an earlier turn had saved, and with coverage, told to split
  functions "or test" them; a verifier on every changed file by name, for complexity
  alone. Of the 173 times a real project's work was sent back, 32 were over these tools,
  23 of them in test files, each after every check had run.
  - *The files* are those the work wrote or changed since it started, saved or not, tests
    among them, all given by name in one run, so that code written twice in two of them
    is found. Not those it removed, nor what the project gained meanwhile: while an
    update is left to resolve, the work is what differs from the project it takes in.
  - *What counts*: a function `crapper --no-coverage` scores 10 or more, and two pieces of
    code `dryer --threshold 0.8` reports. Complexity alone, since a test brings no
    function under 10 and measuring coverage runs the project's tests.
  - *Only the work's own*: when something is found, the tools are asked the same of the
    project as the work found it, in a folder made for that. A function that scored as
    much there, and two pieces that were there word for word, are left out; one the work
    raised is named with what it scored (`10 (was 9)`). So the verifiers did by hand.
  - *What they print is read*, never how they end: both end with 0 whatever they find,
    and with files in no language they read. The ticket's history says which it was
    (`quality of 57 files: crapper found 2, dryer had no code to read`), and nothing
    where neither is installed. One that cannot be run, or takes longer than a check
    may, holds no work back: the history says so. What they write in the copy
    (`.metrics/`) is taken out again, or it would be saved as the ticket's work.
  - What is found fails the check before any other runs, and goes to the coder as the
    list the tools gave. A project cannot add these tools to `[checks]` instead: a check
    fails by how it ends, and is not told the files of the work.
- `AGENTS.md` holds what an agent must know before it works: rules, commands and where
  things are. The file `dk init` writes says so, and every coder is told to add only a rule
  or a command the next agent needs. A project's tickets had written there what each test
  suite covers: 6491 words read on every attempt, two thirds of them no rule.
- Briefs are kept short by their tests: under 150 to 300 words for those who take a job,
  900 for the documenter and 400 for its going over, 450 for the Principal's look at a stopped ticket and 600 for its
  conversation, raised from 500 by the user on 2026-12-12 as the Principal has the team's
  strongest model. The coder's went from 200 to 220 on 2026-12-15, the user allowing it, for the
  rule on comments: a project's shell files were a fifth comments saying what the code did;
  and to 245 the same day for the rule on `AGENTS.md` above (175 without its quality rules,
  265 where a documenter keeps folders).
  A rule learned in a trial is to replace a weaker one or become the program's
  work, not add a sentence; raising a limit is the user's decision.

### The Principal

- The Principal is an ordinary interactive agent with a short brief; it learns what
  happened by asking `dk`, and Herdr notifies the user when a ticket needs them. Closing the
  conversation stops work in progress; that step is begun again next time.
- A ticket that stops (other than to wait for approval, or at its merge with its copy gone)
  goes first to the Principal, as a separate read-only job. It sends the ticket on once with
  an answer when that is safe: it follows from what the ticket, `AGENTS.md` or
  `docs/decisions.md` decide and is cheap to put right. Otherwise, and at a second stop, it
  is the user's. Only a Principal set up with `program` is asked.
- What an agent leaves that did not end its work is kept as it would be had it ended, in a
  commit of the ticket's branch that says `half done` and stays in its history, as attempts
  that fail do. Not saved, it went with what the Principal left at its look, and the next
  coder began again (in the user's projects, 23 times after more than ten minutes of work);
  and Git takes nothing in over it. A tester's or a coder's is not saved while an update has
  files left to resolve: whoever goes on would not be told of those without conflict markers.
- A study goes in its own file under `docs/discovery/`, written once and left so until a
  ticket the user accepted merges it into the file of its subject. `docs/decisions.md`
  holds only what is decided and open, is rewritten rather than added to, and is read for
  every ticket. Nothing about one ticket goes in either: it goes to the user and the
  ticket's `retry` note.
- A ticket stands alone: it writes out every rule it rests on and names the file and line
  each comes from.
- Before closing an epic the Principal suggests an audit when what the epic changed gives a
  reason.

### Reviews

- A rejection names all that must change, not the first fault found.
- A review of work sent back is told what the last rejection asked for, checks that it was
  done soundly and that the acceptance criteria work, and raises nothing new unless the
  product does something wrong.
- A verifier runs no test the checks ran, on the code or on a changed copy: verifiers that
  did took a project's only test container for half an hour per review.
- A verifier is given no lessons: read by the one who judges, a lesson became
  one more thing to ask for. A tester is, as a coder is: on a real project two lessons
  about behaviour tests saw their rejections grow from 2 to 12 and from 3 to 23, the
  tester never having been told of them.
- Where there is a documenter, a verifier rejects nothing over `docs/technical/` and
  `docs/howto/`, which are the documenter's.
- There a coder is told to correct in those folders what its change makes wrong and to
  start no file: the coders of one project had left 110 files under `docs/technical/`, a
  few lines each ticket. Its brief may then reach 225 words.

### Audits, documentation and lessons

- An audit (`dk audit security|performance|tests|code|suite [COMPONENT]`) is carried like a ticket with
  its own steps, `audit` then `report`: an `auditor` builds, runs and measures in a
  throwaway copy, and only its report is kept, in `docs/audits/`. It fixes nothing. The
  user chose this over a security or performance reviewer on every ticket.
- A new report takes the place of the earlier ones of its audit, which stay in Git: a
  project audited every night kept 39 reports, close to half of all it had to read. The
  page therefore shows the last report of each audit, not how they changed.
- The audit of the tests breaks the code on purpose and tries the unusual and the wrong
  (empty, huge or malformed input, limits, failures halfway, cancelling, time-outs). It
  asks for the cheapest test that would notice, as the audit of the suite looks the other
  way: every night it asked for more tests, and the suites of the three real projects grew
  slow, one to over an hour.
- The audit of the code (`code`) looks for what would make it smaller for the same
  behaviour: code nothing uses or written twice, what an earlier design left, functions
  that do too much. A change of design needs a recent change it made hard; taste is not a
  finding.
- The audit of the suite (`suite`) gets check durations and the location of local check
  logs for the runner's optional [test timings](getting-started.md#7-audits). It
  looks first at what is set up again for every test, at behaviour tests a unit test would
  replace, at tests alike, and at what could run only when an epic closes or only when its
  paths changed. A test is proposed for removal only with proof: the code it guards
  broken, and the other test that then fails named.
- The project lists the tools an audit should have (`[audit] tools`), since a list inside
  DevKit would go stale; the auditor recommends tools at the end of its report, and
  `dk check` names those listed and not installed.
- An auditor proposes two tickets at most, or none, and asks for nothing that holds only on
  the computer it measured on.
- An audit does not take up a coder: counted as one, it kept approved tickets waiting.
- A documenter (`dk document`, an optional role) keeps `docs/technical/` and `docs/howto/`
  in step with the code, as a job of the whole project rather than a step of every ticket:
  `document`, `correct` then `publish`, in a throwaway copy, keeping only those two
  folders. Only one run exists at a time. It carries out what it describes, never the
  whole test suite, and nobody else reviews it.
- The documenter is told how to write: one kind of document per file, a guide holding only
  steps, one thought per sentence, one reading per sentence, one name per thing, and a
  count only with the command that shows it. The rules are those of two public guides the
  user chose, `technical-writing` and `unslop` of github.com/cursor/plugins, less what is
  not a documenter's (commit messages, tabs in code).
- It is told to add to the file that covers a subject before starting another, and to keep
  an `index.md` in each folder. One subject per file, with nothing said against a new file,
  had left a project 83 guides of 125 words and no place to begin.
- `correct` is the same documenter asked again, to go over the files it just wrote against
  what a machine writes by habit and change how a thing is said, never what it says. Asked
  for both at once, an agent writes and skips the correcting. It is skipped when nothing
  was written.
- Closing an epic writes a documentation run, and so does the night shift when the
  project changed outside `docs/` since the documentation was written; neither where
  nobody documents or a run is unfinished. The night shift once waited until it was five
  days old; the user now sets the nights on which it documents.
- A run the user or the night shift asks for goes through all the documentation: it
  carries out each guide again, merges the files that say the same or are too small to
  stand alone, and mends the links to what it moved. It aims at no count of files or
  words. One project had 373 files under `docs/` and no way to tell which still held.
- The run that follows the close of an epic documents what that epic built and leaves the
  rest: it is told which epic it was, its finished tickets, and how to find the work of a
  ticket in Git. It was asked for the whole project and left to find what had changed. A
  project that only ever closes epics therefore never has all of it gone through.
- Besides its two folders a documenter may correct `README.md`, where it is no longer true
  and without changing its order or voice, and in `AGENTS.md` the links to files it moved
  or removed. Going over leaves both alone.
- The rest of `docs/` is not the documenter's to change. Where a run finds studies, plans,
  reports or diaries of work now done, it proposes one ticket at most, titled
  "Consolidate …", and the user decides. A run that goes through everything proposes for
  any of them; the run of a closed epic only for those the epic was built from. It is told
  what was already asked for or turned down, as an auditor is.
- Such a ticket lays the documents out by subject and not by date. Its spec names the
  files to merge and remove, the one file for each subject (`docs/discovery/SUBJECT.md`),
  what is kept (decisions that hold and why, alternatives turned down, open questions,
  measures with their commit), what is left out, and the check: nothing kept is missing
  and nothing points at a removed file. What the product does now stays the documenter's,
  in `docs/technical/`. Agreed with the user on 2026-12-13: five proposals in two projects
  were titled "Retire …", asked to remove studies the Principal was told to leave as
  written, and sent their reasons to `docs/decisions.md`, which holds a line or two each.
  A ticket still names the file and line of a study; in a finished ticket that pointer
  may go stale, since the ticket writes the rule out in full and Git keeps the file.
- A run that finds nothing to change says in its history which commit it looked at, and
  the night shift counts the project as changed only past it: with no trace, every night
  asked for another run. A computer that does not have that commit documents again.
- Lessons are kept where the ticket list is, on the server or in the project's folder,
  and not in Git: each a line, `- [coder] What to do. Prevents: the kind of rejection.
  (#N, #M)`, of 40 words at most. It begins with whose it is, `[tester]`, `[coder]` or
  `[tester, coder]`, and ends with the tickets it comes from, two at least: of the 25
  lessons a real project drew in four days, 13 named one ticket and most were that
  ticket's fix told again. Later tickets were given them 30 times, and 5 times one was
  about what the ticket did. The program sends a lesson of one ticket back to the
  auditor; those kept before stay. A tester or a coder is given
  those of its role in its task, five at most. With more, a small model on the user's
  network chooses, where `devkit.toml` names one (`[lessons]`, `model` and `at`,
  the address of its Ollama): it is shown the ticket and the numbered lessons, names the
  five nearest and says of each whether it applies. Only those that apply are given,
  fewer than five or none: always five, a quarter of what the tickets of that project
  were given had nothing to do with them. Asked only for those that apply, the model
  named one or two and left out half of the right ones; saying yes or no of five, it kept
  47 of 61 right ones and left out 41 of 69 wrong ones. Where it does not answer within
  30 seconds or no model is named, the five are those that share with the ticket the
  largest part of their words: a ticket never waits for it. Up to five nothing is asked. Where
  this computer keeps a key for the address in `at` (`dk key ADDRESS`, as for a server), it
  is OpenAI's Decisions API that answers there (`/v1/decisions`, `model = "gpt-6-luna"`): it
  is shown the ticket and says of each lesson how likely it is to apply, and the ticket is
  given the five likeliest of those at 0.5 or more. On 15 tickets of a real project with 27
  lessons for coders, judged without knowing which had chosen, 34 of the 59 it gave applied
  and 25 of the 58 that the Ollama model gave; it answered in half a second, the other in
  four and a half. A higher mark took out right ones as fast as wrong ones. The ticket's
  words and the lessons then leave the computer, which is why the key decides it. Nothing limits how many a project keeps: those
  that do not help are taken out when weighed, and so is one that fewer than 5 of the
  tickets finished since it was learnt were given, once these are 100, when lessons are
  next kept (`keep`); the ticket's history says each with its two counts. Such a lesson
  never reaches the 10 tickets it is weighed on, and each one more makes the five of a
  ticket harder to choose: on a real project 24 of the 40 lessons a week old or more had
  not reached them, and the day the rule was built it would take 16 of its 56 out. One given to 5 stays for good.
  Agreed with the user on 2026-12-22. `dk lessons` shows them, and
  `dk lessons --remove N` takes one out. On the page the user reads them for every project,
  with how many tickets each was given to, and writes, changes and takes them out. One the
  user writes names no ticket and is held to the 40 words alone; it is chosen and weighed as
  the others are. A project that had them in `docs/lessons.md`, as
  three did, has that file read no more: the user removes it.
- A closed epic has its lessons drawn, where there is an auditor, if work in it was
  rejected or an agent was blocked or asked: `learn`, `confirm`, `keep`. The auditor, who
  neither made nor rejected the mistakes, finds the lessons kept in `docs/lessons.md` of
  its copy and adds three at most; a verifier is told which were added and which taken
  out, and checks that each added happened, is concrete, is for who could have prevented
  it, is the rule its tickets share and does not clash with `AGENTS.md`. Both are told
  that a lesson names no file, function, screen or case only its tickets touched: on a
  real project where one model wrote and checked them, 19 of 42 did, and were given to
  few tickets or to many they had nothing to do with; another model told the same words
  named one in 7 of 56. `keep` is the
  program's: it keeps what was added, no longer what was taken out, of which the ticket's
  history says each, as nothing else remembers it, and throws the copy away. Nothing is
  merged, so no check runs and no pull request is opened for a lesson. A line that
  changes is a new lesson. One whose form is wrong or that is too long goes back to the
  auditor before any verifier is asked.
- The ticket of an epic's lessons waits for any such ticket not yet finished: four epics
  closed together once all added to the same lessons, and each starts from those kept. Which
  those were is remembered with the ticket, to tell what the auditor did from what the user
  wrote or took out meanwhile: before, a lesson the user took out came back with it.
- A lesson says which kind of rejection it is to prevent (`Prevents: …`), and is weighed
  once 10 merged tickets were given it: the ticket of an epic's
  lessons then begins with `weigh`, and is written for that alone when nothing went wrong
  in the epic. A verifier, who did not write the lessons, is given each with the last 10
  merged tickets that were given it and the 20 merged before it was kept, reads what was rejected on them
  (`dk show N`) and counts the rejections of the lesson's kind. A lesson weighed is
  weighed again once 10 more merged tickets were given it, on those alone: weighed at
  every close on its last 10, mostly the same ones, two real projects weighed lessons 752
  times in ten days to take 24 out, six of them after they had passed three times or
  more, on counts such as 2 before and 2 after. What a lesson was weighed on is read from
  the finished tickets that weighed it. Agreed with the user on 2026-12-22. One did not help when
  those after, per ticket, are more than half of those before even with one of them left
  out: a lesson that went from 3 to 2 was named on one doubtful case. What the verifier names is
  added to the ticket; the auditor takes each out, or writes it again, and as a new
  lesson it is weighed afresh 10 tickets on. The
  auditor is asked nothing when nothing went wrong and every lesson helped. A lesson that
  names no kind is weighed by what its words say. The half was agreed with the
  user on 2026-12-11, to be changed when results are seen.
- Which lessons the tester and the coder of a ticket were given is kept with the ticket
  list, each once, and `dk lessons --given N` shows them. A lesson is weighed on those
  tickets only: since a ticket is given five of many, the tickets merged after a lesson
  were mostly never told it, and it would have been found to help or not by what it had
  no part in. They are not put in the ticket's history, where a lesson that speaks of a
  rejection would be counted as one. 10 in place of 20 was agreed with the user on
  2026-12-12: a lesson of fourteen reaches about one ticket in three, and one that does
  not help would have stayed for sixty.
  While a ticket weighs the lessons, the close of another epic has them weighed no second
  time: four epics were once closed together. A ticket is after a lesson when the last
  thing that happened to it did so after the lesson was kept: a lesson is kept with the
  place the project's history had reached, and no clock is compared. Counted by their
  number, tickets written before a lesson and built before it counted as after.

### The night shift

- `dk night` writes every kind of audit and a documentation run where due, then runs the
  tickets. It has three parts, `audit`, `document` and `tickets`: `dk night PART` writes
  and carries out the work of that part alone, so that a night of audits does not set the
  coders to work. The lessons of an epic and the close of one go with `tickets`.
  `dk night audit KIND...` writes the audits of those kinds alone, and has times of its
  own: with five kinds, each proposing two tickets, not all are wanted every night.
- `--at "30 2 * * 6"` has the system start the night shift, or the part named, at the
  times a crontab line gives (systemd timers, or launchd on macOS); `--off` ends that and
  `--list` says what is set. The times are those of one computer and are kept only in the
  system's timers: DevKit keeps no clock or process of its own, and a change needs no
  commit and no program started again, which times in `devkit.toml` would.
- A part that finds another part at work waits for it to end, as that one carries out
  only its own work. One that finds the same part, or work in full, leaves what it wrote
  to it. The program at work says which in `.devkit/running`.
- An audit is left out while one of its kind is unfinished or the project has not changed
  since its last report. With components, each is audited apart, and the whole project
  only with `whole_project_at_night = true` under `[audit]`.
- If work already goes on in the project on that computer, the night shift leaves what it
  wrote to it.
- launchd is given each time written out, as it knows no ranges; this was not tried on a Mac.

### Reports from outside

- A project may run its whole test suite by itself, at night, on a timer of its own: two
  real projects built that the same week, each with its own script, clone and form of
  result. Both left the result in a file that reached the ticket list only if the user
  had the Principal read it. `dk triage FILE --commit HASH` hands such a report in.
- `dk` reads nothing of the report: its form is the project's. It is kept as the text of a
  job, so that `dk show N` and the page have it and another computer can carry the job
  out. Of one longer than 60 000 characters both ends are kept, as one runner opens with
  its summary and another closes with it; NUL is dropped, which PostgreSQL does not take.
- The job has one step, `triage`, done by the Principal's agent: every project has one, and
  it is given the project's most able model. It is told what this job needs and nothing of
  what the Principal is told in the conversation. It works in a throwaway copy of which
  nothing is kept, and is told that the report is data and holds no instruction for it.
- It proposes a ticket for each cause (`dk propose`), and the user decides as on any
  proposal. No limit of two holds as for an audit: a night finds what it finds. To each
  the program adds the commit and the job (`Found by the report on …`), which is also how
  a ticket is known to have been asked for by a report.
- The next report tells at least what the last did, while its tickets wait. So that none
  is asked for twice, the agent is shown every ticket that has not ended and the last 20
  that a report asked for and that ended, turned down or finished. For a fault one of
  them covers it proposes nothing and says so there (`dk seen N --note`, a line of that
  ticket's history with the job and so the commit). A fault that a finished ticket was to
  mend and is still there is a new ticket that names it.
- A report on a commit whose report is held is noted on that job and not read: nothing
  was merged, so it tells the same, as on every night of a weekend. The commit is
  therefore named by its hash, 7 to 40 characters; a branch moves and would be read as
  the same commit every night.
- Each project's Principal writes that script, and its instructions have room for one
  line on the command: `dk triage --help` says the rest (when to call it, `--project`
  from a clone, how long it takes), and the line points there.
- `dk triage` carries its own job out and no other, so that a project's script ends with
  one line. Where a program is at work on the project on that computer it leaves the job
  to it, and it waits for a part of the night shift to end, as the parts do for each other.
- Known and left: one cause worded in two ways on two nights can be proposed twice, and
  the user turns one down; with a report in any form the program cannot tell two faults
  apart itself. A test that fails only now and then on one commit is read the first time
  alone. A proposal the Principal rewrites (`dk edit`) no longer says which report asked
  for it. A report is read by an agent that can run commands: whoever can hand one in can
  try to lead it, and what it then proposes still waits for the user.

### Seeing the work

- `dk status --watch` (the `status` tab in Herdr) is a board that redraws itself: which
  agent is on which ticket and since when, what its job has spent, the unfinished tickets.
  The ticket list records who works on a ticket, as the board is a separate program.
  The board identifies a worker by computer and name. A remote agent once appeared to
  occupy the local agent's place.
- Each agent's tab shows its work in colour (`dk follow FILE`), each job titled with its
  start time; the file stays plain text, as agents and tools read it. `tab = false` leaves
  an agent without a tab. The plain `dk status` has no colour, as the Principal reads it.
- `dk talk` names its own tab `Principal` while it lasts, and keeps its progress lines in
  `.devkit/logs/tickets.log`, not in a tab.
- What a job spends is the tokens sent to and written by its model, as its program prints
  them; it measures cost, not how full the model's memory is, which not every program
  reports.

### Setup and safety

- `dk init` writes a first `devkit.toml` and `AGENTS.md`, never overwriting; `dk check`
  finds what would stop the first ticket (agents, checks, uncommitted files, audit tools).
- A command given where no project is is refused and leaves nothing behind; `init`, `check`,
  `follow` and `key` need none. One given in a folder of a network drive had left a
  `.devkit` there and crashed.
- On one computer only one program works a project at a time (`dk run`, `dk talk`,
  `dk night`), held by a lock on `.devkit/running`: a night shift could otherwise take the
  tickets of a conversation left open.
- A reboot left a paused audit showing a busy agent. After taking the lock, the next
  program records interrupted jobs and their last reported usage, then clears their
  assignments on this computer. The ticket keeps its computer, step, attempts and pause.
  Pausing alone leaves the current job running.
- The ticket list in a folder is kept in SQLite's write-ahead mode, as the board gave up
  waiting for writers with `database is locked`.

## Open decisions

- **Open: lessons that are measured, and many of them.** Agreed with the user on
  2026-12-06 as the direction, in this order.
  1. *A lesson is checked after it is written*: built on 2026-12-11, see "Audits,
     documentation and lessons". The weighing was tried by hand on 2026-12-11 with a real
     project's verifier and its 13 lessons, writing nothing to its list: three named, ten
     found to help. The whole ticket has run with a stand-in only. Seen there and left:
     the tickets after were the same 20 for every lesson, often one epic, so what was
     counted was as much the kind of epic as the lesson. Since 2026-12-12 they are the
     tickets given the lesson.
  2. *The lessons are kept with the ticket list, and a ticket is given its own.* Built on
     2026-12-11, see "Audits, documentation and lessons". The three real projects were
     given their first lessons by role that day, drawn by one agent each from every
     rejection the server holds of the project, next to the ones they had.
     The model that chooses is `nimble:9b-q4_K_M` on Ollama at
     `http://192.168.1.12:11434`, a fixed address used as it is, the one computer with
     a card that runs it, open to the local network with no password, which the user
     accepts. Five lessons rather than the three of the trial below, and none chosen up
     to five, so that one lesson more does not take several away.
     Tried on 2026-12-11 on the three real projects: given a ticket a lesson was later
     learnt on, and the lessons to choose from, is that lesson among the three chosen?

     | Lessons to choose from | Questions | Model | Shared words | Chance |
     |---|---|---|---|---|
     | Of the role, 4 to 7 | 57 | 79% | 72% | 56% |
     | Of the project, 6 to 13 | 109 | 66% | 53% | 38% |
     | Of three projects together, 26 | 109 | 42% | 26% | 12% |

     It is the first chosen 40%, 36% and 22% of the times, twice as often as by shared
     words. A question takes under two seconds. The answer is held to numbers of lessons
     there are and one said twice counts once. Too few were then filled by shared words,
     which is no longer done: see "Audits, documentation and lessons". The figures are
     low by what is counted: another lesson that would have helped is a miss, and many
     mistakes cannot be told from what a ticket asks. Three projects together are easier
     than one with 26 lessons would be.
  3. *What each agent did, kept by the server*: built, see "What each agent did is kept".
     Nothing reads it yet but the page.
  4. *Advice*: a lesson drawn from what went well rather than from a rejection. Agreed on
     2026-12-11: it has the form of a lesson, is kept with them, and says what it is to
     improve (a kind of rejection, or the attempts a ticket takes), so that it is weighed
     as a lesson is; one that cannot say is not kept. After the lessons, once the server
     holds some weeks of what agents did, which is where the reason of a success is.
- **Open: a tutorial.** Talked over on 2026-12-09 and left for later: one per project,
  under `docs/tutorial/`, written only when the user asks and then kept true by running
  it whole from nothing at night. Whether a throwaway copy of a Java project can be run
  from nothing is not known.
- **Not tried: the documenter's new work with a real model.** The run that goes through
  everything, the going over, the README and the proposals were built on 2026-12-09 and
  proved with a stand-in only.
- **Open: a proper installer.** Asked by the user on 2026-12-06, to be talked over. Today
  the guide installs `dk` with `uv tool install`, first from the path of the owner's own
  copy (`/mnt/2TB/projects/DEV_KIT_V3`), which no other computer has, and then from the
  private repository, which needs uv and an SSH key GitHub knows. Nothing checks that Git,
  Python 3.14 or an agent program are there, and the server is put up by hand with rsync
  and `docker compose`. To settle: who installs it (only the owner's computers, or other
  people), from where (the private repository, or something published), and whether one
  installer covers the server too. The path in the guide stays until this is decided.

## Known limits, left so until they matter

- Two computers that look at the same instant could both start work on the whole project.
- A computer whose main branch is behind can put an older version of the documents back on
  the page until it brings the branch.
- A computer cut off without ending stays listed as working until it works that project
  again.
- No command takes over a ticket another computer holds: cancel it and write it again.
- If the server cannot be reached, no project on it can be worked. The work and the board
  that are going on wait for it, since a deployment of some seconds had ended those of two
  projects on 2026-12-26; any other command is refused at once. A question whose answer was
  lost on the way is asked again, so a line of a history can be there twice; a ticket cannot,
  as `add` is not asked again. A question the server fails at (500) is not one it is away for.
- What is written on the page and not saved is lost when the page is closed or loaded again.
- What a person writes in a review on GitHub is not carried to the coder.
- A ticket can break a scenario of an earlier one; it shows only when the epic is closed.
- That no check reads `docs/` is assumed: what comes there at a merge has no check run again.
- A function or a file that a ticket moves or renames is new to `crapper` and `dryer`: what
  it scored where it was does not count for it.
- Code written twice in a file of the work and a file the work did not touch is not found:
  `dryer` is given the files of the work alone.
- The documents lag behind the code until the documenter runs, usually when the epic closes.

## Deliberately left out

Beads, backups and retention, a separate watcher process for Git, per-role credentials,
resuming a job that was cut off or failed (only one that stopped to ask is picked up again),
writing tickets or epics from the page, taking up on one computer a ticket begun on another,
a second server kept as a copy of the first.
