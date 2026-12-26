# Getting started

From nothing to a first ticket merged. About ten minutes. The words used here are in the
[glossary](glossary.md).

## 1. What you need

- Linux or macOS, Git, Python 3.14 and [uv](https://docs.astral.sh/uv/).
- An agent program on your `PATH`, already logged in: [Pi](https://pi.dev) (check with
  `pi --list-models`), Claude Code (`claude`) or Codex (`codex`).
- Optional: [Herdr](https://herdr.dev). Inside it you get one tab per agent.

## 2. Install the `dk` command

```bash
uv tool install --editable /mnt/2TB/projects/DEV_KIT_V3
dk --help
```

`--editable` runs the code in that folder, so pulling or changing it needs no reinstall. To
remove it: `uv tool uninstall devkit3`.

On a computer with no copy of the code, install it from the repository. It is private, so
that computer needs an SSH key GitHub knows:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh      # uv, if it is not there; brings Python 3.14
uv tool install git+ssh://git@github.com/jordifm230877/DEV_KIT_V3.git
dk --help
```

To take a newer version later: `uv tool upgrade devkit3`. DevKit has not yet been run on
macOS; to see what holds there, clone the repository and run `uv run pytest -q` in it.

## 3. Set up a project

The project must be a Git repository with at least one commit, and you should be on the
branch you want finished work merged into. Every command works on the project in the
current folder; `dk --project FOLDER COMMAND` names another.

The quick way writes a first `devkit.toml` and `AGENTS.md`, with a Principal, a test-writer,
a coder and a verifier on one model (`--program pi`, `claude` or `codex`; `pi` if left out)
and, for a kind of project it recognises (Rust so far), the right checks. It never
overwrites either file:

```bash
dk init --model openai-codex/gpt-6.1-sol
```

Read both files, fill in what is marked, and commit them. Then, before the first ticket:

```bash
dk check
```

It asks every agent one small question, runs every check under `[checks]` once, names
missing audit tools and lists files that are not committed. Fix whatever it reports as
`PROBLEM`; each would otherwise stop a ticket after it had used up its attempts.

Every setting `devkit.toml` takes, with the defaults commented out:

```toml
max_attempts = 3            # failed attempts before a ticket stops and waits for you
# agent_minutes = 90        # one job of an agent that takes longer is cut off and done again
# check_minutes = 30        # one check that takes longer fails
# merge = "pull-request"    # each ticket merged by a pull request on GitHub (section 10); "direct" if left out
# quality_rules = false     # coders are not told how to work well; crapper and dryer are not run
# web = false               # agents may not look things up on the web
# include = ["devkit/agents.toml", "auth/devkit.toml"]   # more settings in other files

[[agents]]
name = "principal"          # the agent you talk to with `dk talk`
role = "principal"
program = "pi"              # or "claude" or "codex"
model = "openai-codex/gpt-6.1-sol"
# reasoning = "high"        # how hard it thinks; its program's default if left out
# minutes = 120             # its own limit in place of agent_minutes
# tab = false               # it works without a Herdr tab

[[agents]]
name = "tester-1"           # writes the behaviour tests you approve before any code
role = "tester"
program = "pi"
model = "openai-codex/gpt-6.1-sol"

[[agents]]
name = "coder-1"
role = "coder"
program = "pi"
model = "openai-codex/gpt-6.1-sol"

[[agents]]
name = "verifier-1"         # reads the code and tries the result as a user would
role = "verifier"
program = "pi"
model = "openai-codex/gpt-6.1-sol"

# An "auditor" and a "documenter" are written the same way (section 7).

[checks]                    # REPLACE with your project's own commands; each must exit 0
unit = ["python3", "-m", "unittest", "-q"]   # on every ticket: the build and the unit tests

[checks.behaviour]          # on a ticket's work, with the .feature files of that ticket alone
run = ["behave", "{features}"]

[checks.epic]               # the whole test suite, only when an epic is closed
all = ["behave"]

# [audit]                   # section 7
# tools = ["cargo-audit", "gitleaks"]
# whole_project_at_night = true

# [components]              # below
# auth = ["auth/**", "shared/**"]
```

The checks above only fit a Python project. A Rust project would have, for example,
`unit = ["cargo", "test", "--lib"]` and `lint = ["cargo", "clippy", "--", "-D", "warnings"]`.
A check whose command is not installed fails every ticket, so never leave the example as it
is. Then commit it:

```bash
git add devkit.toml && git commit -m "Configure DevKit"
```

Things to know:

- **Commit everything agents must see.** Each ticket is worked on in a copy of what Git
  holds; uncommitted files, `AGENTS.md` included, do not exist for the agents.
- **Only the coder is required.** Leave out the verifier and the review is skipped.
  Leave out the Principal and you write tickets yourself with `dk add`. Leave out the
  tester, together with `[checks.behaviour]`, and tickets go straight to the coder.
- **More agents is more lines.** Add `coder-2` with `role = "coder"` and two tickets advance
  at once. The same works for verifiers. Behaviour tests for later tickets are written
  while the coders are busy.
- **Each agent names its own program and model**, so a team can mix them. `model` is
  whatever that program calls its models (`sonnet`, `gpt-5-codex`, `provider/name`...).
- **Any program can be an agent**: give `command = ["my-agent", "--flag"]` instead of
  `program` and `model`. It receives the instructions on standard input (or in place of an
  `"{instructions}"` argument) and must end its output with one line: `RESULT: done` (a
  coder or test-writer), `RESULT: approved` or `RESULT: rejected: <what must change>` (a
  reviewer), `RESULT: blocked: <why>` or `RESULT: question: <what>`.
- **`reasoning`** is passed to the agent's program in its own way (Pi `--thinking`, Claude
  `--effort`, Codex `model_reasoning_effort`), so use a level that program knows: `low`,
  `medium`, `high` and `xhigh` in all three. Codex refuses a level it does not know, which
  `dk check` shows; Pi and Claude warn and use their default.
- **Checks** are whatever proves your project works: tests, lint, a build. DevKit runs them
  itself in the ticket's copy of the code.
- **`[checks.behaviour]`** is `behave` for Python, your Cucumber command for Java. DevKit
  puts the ticket's own `.feature` files where the command says `"{features}"`, and runs
  it after the coder. Inside a longer word, as in `"FEATURES={features}"`, they go there
  with spaces between them. A ticket without behaviour tests skips it.
- **`[checks.epic]`** is everything the project can test. No ticket waits for it: it is
  run when you close an epic, so keep what is slow there and `[checks]` quick. Until then
  a ticket can break a scenario of an earlier one without anybody noticing.
- **In a repository of several components**, a check can say what it is for, and is then
  run only on a ticket that changed something there:

  ```toml
  [checks.auth]
  run = ["make", "-C", "auth", "test"]
  paths = ["auth/**", "shared/**"]

  [checks.behaviour.auth]              # given only the ticket's .feature files under auth/
  run = ["make", "-C", "auth", "behave", "FEATURES={features}"]
  paths = ["auth/**"]
  ```

  A check without `paths` is run on every ticket. A ticket that changed a file within no
  check's paths has every check run, so list shared files under each component that uses
  them; `docs/` and `devkit.toml` belong to none and count for nothing. The ticket's
  history says which checks ran and which were left out. A ticket in one component can
  still break another: that shows when the epic is closed, since `[checks.epic]` is always
  run whole.

  Components named once under `[components]` save repeating the paths: a check then says
  `component = "auth"` instead of `paths`. Audits use the same names (section 7).
- **`devkit.toml` can be split.** `include` names other files written like it, with paths
  from the project's folder. Any section can go in them. A setting two files both make is
  refused, with the name of the file; agents are the exception, and those of every file
  make the team. An included file includes no further files.
- **A ticket's work is checked as its own `devkit.toml` says.** A ticket that adds a check,
  or says which component some files belong to, is checked with that, and so are the
  tickets that receive it once it is merged; its history then says `settings: this work
  changes devkit.toml`. The agents and the limits are read from the project when the work
  starts.
- **DevKit makes the commits**, one per step, with the ticket's title as the message; one that
  says `half done` holds what an agent left that did not end its work. Agents are told not to
  commit, so do not ask in `AGENTS.md` for anything in commit messages.
- **Coders are told how to work well**: failing test first, smallest change, fix causes,
  and to run `mutator` on what they changed where it is installed. The verifier rejects
  work with no test for new behaviour.
- **DevKit runs `crapper` and `dryer` itself**, where they are installed, on the files of
  a ticket's work before its checks: every file the work wrote or changed, tests too. A
  function that scores 10 or more (`crapper --no-coverage`) or code written twice
  (`dryer --threshold 0.8`) sends the work back to the coder with the list, unless it was
  already so before the ticket. `dk quality N` shows the same for ticket N at any moment;
  coders are told to run it before they finish. Add neither tool to `[checks]`.
  `quality_rules = false` leaves this and the rules above out.
- **A job that takes over `agent_minutes` is cut off** and done again; what the agent had
  done is kept. An agent or a check that takes too long, or that is running when you stop
  the work, is told to end (`SIGTERM`) and has ten seconds to tidy up what it started, such
  as a container; then it is ended outright. A check's limit counts from when it starts,
  whatever it waits for meanwhile.
- **An agent that has answered and says nothing more for a minute has finished**, even if
  its program goes on running, as Claude does while a server it started is still up: the
  program is ended the same way and the answer stands.
- **A computer may have its own team and time limits**, a weaker one fewer agents and
  longer limits. `[[agents]]`, `agent_minutes` and `check_minutes` in
  `.devkit/computer.toml`, which Git does not see, take the place of the project's on that
  computer; nothing else may go there. Its team has the same roles as the project's, or the
  Principal alone. With the Principal alone, `dk talk` writes tickets, answers and decides there, `dk run`
  and `dk night` refuse, and another computer carries the tickets out.
- **Agents may look things up on the web.** Claude and Codex search by themselves; Pi needs
  an extension for it (`pi install npm:pi-codex-search`). `web = false` takes the web away
  from all of them.
- **The verifier reads the changes, then runs the product** and goes through the ticket's
  acceptance criteria one by one. Once it has sent work back, the next review of that
  ticket checks that what was asked for was done and that the criteria work; it still
  rejects when the product does something wrong, but asks for no further tests, documents
  or style.
- **Project conventions belong in `AGENTS.md`**, which the agents read. (Pi and Codex do by
  themselves; a Claude agent is told to. In the conversation a Claude Principal reads
  `CLAUDE.md` only: put `@AGENTS.md` in it.)

## 4. First ticket

Open a terminal in the project, inside Herdr if you use it, and run:

```bash
dk talk
```

Tell the Principal what you want. While it is not yet clear what to build, it explores
with you: it reads code, tries things out, asks, and writes each study in a file of its own
under `docs/discovery/`, and what is decided now in `docs/decisions.md`, which stays short.
No ticket is written in that phase. When you say it is clear enough, it proposes epics and
tickets and writes them once you agree; each waits until you accept it (section 7), and
then the work starts behind the conversation. An epic
says its goal, what it includes and what it excludes; a ticket what is wanted, its
acceptance criteria and what is out of scope.

In Herdr the tab you talk in is named `Principal` while the conversation lasts, a `status`
tab says which agent is on which ticket and lists the unfinished tickets, and each agent
has a tab showing what it is doing (`--no-tabs` opens none). Outside Herdr,
`dk status --watch` in another terminal shows the same board; a project kept on a server
also has one on its page (section 10). Next to a working agent the board says how many
tokens its job has sent to the model and how many the model wrote so far; `dk show NUMBER`
lists the same for each job that ended. The terminal shows jobs on other computers on
separate lines, for example `coder-1 on laptop`. After a crash, the next `dk run`, `dk talk`
or `dk night` on that computer clears interrupted jobs from the board. Paused tickets stay
paused. Ask the Principal how things are going whenever you like. Leaving the conversation
(Ctrl-D) stops the work. A job cut short is begun again next time: a coder finds what was
written, and checks run anew.

When a ticket is finished, its changes are merged into your branch as one merge commit.

## 5. When a ticket needs you

A ticket that stops goes to the Principal first. When it can answer safely (the answer
follows from the ticket, `AGENTS.md` or `docs/decisions.md`, and would be cheap to put right)
it sends the ticket on with that answer, once, saying what it is based on. It never decides
what is built, changes approved behaviour tests or makes a choice you left open. Otherwise
it writes for you what happened, why, and what it recommends: `dk show N` has it on a line
starting with the Principal's name, and in Herdr the `team_forum` tab shows it being worked
out.

Herdr shows a notification, and `dk status` shows the ticket as stopped with the reason:

| It says | What to do |
|---|---|
| `question: ...` or `blocked: ...` | Tell the Principal your answer, or `dk retry N --note "answer"`; the agent goes on from where it stopped |
| a check or review failed too many times | Read `dk show N`, then `dk retry N --note "hint"` for a fresh set of attempts |
| it stopped before its behaviour tests were approved, for a change no user of the product sees | `dk retry N --no-behaviour-tests`: the ticket goes on to the coder without them, and what the test-writer had written for it is thrown away |
| `the merge could not be done` | Usually your own uncommitted changes are in the way. Commit or move them, then `dk retry N` |
| `the behaviour tests are ready for you` | See the next section |
| a coder says an approved scenario is wrong | `dk reject N --note "what to change"`: the test-writer rewrites it and you approve again |

Whatever you write in `--note` is added to the ticket, so every agent that works on it
afterwards reads it.

A ticket nobody has worked on yet can be rewritten: `dk edit N --title "..." --spec "..."`,
or with neither, in your editor (`$VISUAL` or `$EDITOR`). Only you and the Principal can.
On the page (section 10) you can also rewrite one whose behaviour tests wait for you, change
what a proposal waits for, and delete a proposal for good, history and all.

A ticket you no longer want: `dk cancel N`, or tell the Principal. Its unmerged work is
thrown away.

A ticket you want left for later, as when the coders are needed elsewhere: `dk pause N`. It
shows as stopped, `paused by the user`, and nobody starts on it; its work is kept. A job an
agent is doing on it is left to end and its result counts, but nothing follows it.
`dk retry N` sends it on from where it was.

An epic whose tickets are all finished: `dk close "EPIC NAME"`, or tell the Principal.
Where the project has a whole test suite (`[checks.epic]`, committed), closing writes a run of it,
listed in the epic as `Close EPIC NAME` and carried out by `dk run`, `dk talk` or
`dk night`. If the suite passes, the epic is closed. If it fails, the program writes a
ticket in the epic with what failed, which goes straight to a coder, and runs the suite
again once that ticket is merged. Until then the copy of the project the suite failed in
is kept, with whatever logs the suite wrote there. `dk cancel` on the run gives the closing
up. A closed epic takes one line in `dk status` and accepts no more tickets.
`dk reopen "EPIC NAME"` undoes it.

## 6. Behaviour tests

With a tester in the configuration, every ticket starts with Gherkin scenarios
(`.feature` files) that you approve before any code is written. If there is a verifier, it
looks them over first and sends back any that are not about what a user of the product
sees, so what reaches you is already filtered. Say in `AGENTS.md` where the scenarios go
and where the code that connects them to your product goes (for `behave`, `features/` and
`features/steps/`). Without that, scenarios go under `features/`.

When the scenarios are ready the ticket waits. **In a second terminal** in the project:

```bash
dk show 3                              # read the scenarios
dk approve 3                           # or:
dk reject 3 --note "what to change"
```

For a project kept on a server they are easiest to read and decide on in its page
(section 10). There you can also change them before you approve: write a scenario of your
own, change one, or remove one and say why, which the agents are told so that none writes it
again. A removed one can be put back until you decide. Once you approve, they are what the
coder has to build.

Only you can approve: `dk` refuses this to any agent, the Principal included. After
approval the scenarios are read-only. A coder that changes one has it put back and the work
returned; a coder that thinks one is wrong stops and tells you why. If another ticket changed
the same file meanwhile and the two collide, the ticket stops: `dk reject 3` has its
test-writer join them, and you approve the result.

An epic you trust need not wait for you: after `dk trust "EPIC"`, the behaviour tests of
its tickets go on to the coder once a verifier has approved them. `dk trust` alone lists
the trusted epics (marked `[T]` in `dk status`), and `dk trust "EPIC" --withdraw` has them
wait for you again. Only you can trust an epic.

## 7. Audits

To have the whole project looked over, ask the Principal or run `dk audit security`,
`dk audit performance` or `dk audit tests` (add `--note "..."` to say what to look at in
particular). An audit of the tests breaks the code on purpose, in its throwaway copy, to see
whether the tests notice; on a large project it is slow, so give the auditor a longer limit
(`minutes = 240` under its `[[agents]]`). It needs an agent with the role `auditor` in
`devkit.toml`:

```toml
[[agents]]
name = "auditor-1"
role = "auditor"
program = "pi"
model = "provider/model-name"
```

The audit is carried out like a ticket: you see it in `dk status` and in the auditor's tab.
The auditor works in a throwaway copy, where it may build, run and measure, and uses the
scanners and profilers it finds installed (`cargo audit`, `trivy`, ...). It fixes nothing.
Its report arrives in `docs/audits/`, with the severity and the evidence of each finding.
It takes the place of the earlier reports of the same audit; Git keeps those.
For the findings that matter most, two at most, it proposes a ticket (see below).

The report ends with the tools the auditor recommends for this project, after looking on
the web for current ones, and how to install each: first the ones it missed in this audit,
with what each would have shown, then the others. DevKit installs nothing itself. Install
those you want and list their commands in `devkit.toml`:

```toml
[audit]
tools = ["cargo-audit", "gitleaks"]
```

The auditor is then told to use them, and `dk check` names those that are not installed.

Where `devkit.toml` names `[components]` (section 3), `dk audit security auth` audits that
component alone: the auditor is told its paths, and the report is its own,
`docs/audits/DAY-security-audit-of-auth.md`. Without a component the audit is of the whole
project, which is where what the components share and how they talk to each other is seen.
When you ask the Principal to close an epic, it suggests an audit if what the epic changed
gives a reason.

Two more audits look at what the work leaves behind as it grows:

- `dk audit code` looks for what would make the code smaller for the same behaviour: code
  nothing uses or written twice, what an earlier design left, functions that do too much.
- `dk audit suite` looks for where the time of the tests goes and how they could be
  quicker while protecting as much. It is told how long each check took on the tickets
  (`dk show N` says it too: `checks took: unit 192 s`). It proposes removing a test only
  with proof that another test notices the same fault.

For more detail, a runner can print a tab-separated table to standard output.
The suite auditor looks for lines starting with `test timing` in this computer's
`check-*.log` files under `.devkit/logs/`. No runner configuration is required in DevKit.

```text
test timing	elapsed_s	worker_s	cases	result	name
test timing	1.250	3.400	8	passed	search
```

`elapsed_s` measures seconds from the first worker starting to the last finishing.
`worker_s` adds the individual worker durations, including overlapping time.
`cases` counts the assigned cases, or `-` when unknown. Compare like selections.
The command exit status still decides whether the check passes.

Known vulnerabilities in dependencies and container images are better caught on every
ticket by a scanner under `[checks]` than by an audit now and then.

### Documentation

`dk document` (add `--note "..."` to say what to write or correct in particular) has the
project's documentation brought up to date with its code. It needs an agent with the role
`documenter` in `devkit.toml`, written like the auditor above. The documenter works in a
throwaway copy, where it may build and run the product. It goes through all the
documentation: it carries out each guide again, merges the files that say the same, and
mends the links to what it moved. Only what it leaves in two folders is kept:

- `docs/technical/` — for whoever will change the code: the parts of the product, how they
  fit together, how to build, run and test it.
- `docs/howto/` — for whoever uses the product: one guide for each thing they do with it,
  taken from the approved behaviour tests and tried by the documenter before it is written.

It may also correct `README.md` where it is no longer true, leaving its order and voice,
and in `AGENTS.md` the links to files it moved. The rest of `docs/` it does not change:
where it finds plans, reports or diaries of work now done, it proposes one ticket to merge
or remove them, and you accept or reject it as any proposal.

It is carried out like a ticket and only one runs at a time. The documenter is asked twice:
to write (`document`), then to go over what it wrote and take out what a machine writes by
habit (`correct`). Each folder has an `index.md` that says where to begin. Nobody else
reviews what it writes: read it yourself.

Where there is a documenter, a coder corrects in those two folders what its change makes
wrong, and starts no file there.

Where a project has a documenter, two things ask for a run without you: closing an epic,
whose run documents only what that epic built, and the night shift when the
project, apart from `docs/`, changed since the documentation was written or last found up
to date.

### Lessons

Where a project has an auditor, closing an epic also has its lessons drawn. Nothing is
asked of you, and the epic does not wait for it.

- A ticket `Lessons of EPIC` is written when the epic's tickets include some where work
  was rejected, or an agent was blocked or had to ask. With none, no ticket is written.
- The auditor reads those tickets and adds three lessons at most to those the project
  keeps, or none. Each is one line of 40 words at most saying whose it is (`[tester]`,
  `[coder]` or both), what to do or not to do, which kind of rejection it is to prevent
  (`Prevents: …`), and the tickets it comes from, two at least: what went wrong on one
  ticket only is not kept as a lesson.
- A verifier checks that each lesson happened on the tickets it names, is concrete, and
  neither repeats nor contradicts `AGENTS.md`. What it rejects goes back to the auditor.
- Lessons are kept with the ticket list, not in a file of the project. A tester or a
  coder finds those of its role in its task, five at most: the nearest to the ticket.
  Verifiers are given none.
- With more than five for a role, a small model on your network can choose them, if
  `devkit.toml` names one that an Ollama serves:

  ```toml
  [lessons]
  model = "nimble:9b-q4_K_M"
  at = "http://192.168.1.12:11434"
  ```

  It gives only the lessons it says apply to the ticket: fewer than five, or none.
  With `model = "gpt-6-luna"` and `at = "https://api.openai.com"` it is OpenAI's Decisions
  API that chooses, once you have given this computer your key for it with
  `dk key https://api.openai.com`. The ticket's words and the lessons then go to OpenAI.
  Without it, or when it does not answer, the five are those that share most of their
  words with the ticket.
- A lesson is weighed once 10 merged tickets were given it: before the auditor writes, a
  verifier counts the rejections of the lesson's kind on those tickets and on the 20 before it.
  One that did not fall to half is named in the ticket, and the auditor takes it out or
  writes it again. The ticket is written for this alone when nothing went wrong in the epic.
  A lesson that was weighed is weighed again once 10 more merged tickets were given it.
- A lesson that fewer than 5 of the 100 tickets finished since it was learnt were given is
  taken out when lessons are next kept: `dk show` of that ticket says which.

`dk lessons` shows the lessons kept, each with its place and the day it was kept;
`dk lessons --remove N` takes out one you find wrong, and `dk lessons --given N` shows
those the tester and the coder of ticket N were given. The page of the server (section 10)
has those of every project, and there you can also write, change and remove them. A project
that kept them in `docs/lessons.md` no longer has that file read: remove it.

Claude agents started by DevKit keep no notes of their own between jobs; the lessons are
what the project remembers. Your own Claude sessions are not affected.

### Proposed tickets and a coder's notes

An auditor, and a coder that comes across work its ticket does not cover, propose a ticket
instead of doing the work. A proposed ticket is listed as `proposed` and nothing happens to
it until you decide:

```bash
dk show 14                             # what is proposed, by whom, and on which ticket
dk move 14 --epic "Accounts"           # put it in an epic; --no-epic takes it out of one
dk approve 14                          # it becomes a ticket like any other; add
                                       # --no-behaviour-tests if a user of the product sees nothing of it
dk reject 14 --note "why not"          # it is given up
```

The tickets the Principal writes for you wait the same way, so that you read them before
anyone works on them: `dk show N` each, `dk edit N` or tell the Principal what to change,
then `dk approve N`, or all that wait in an epic at once:

```bash
dk approve --epic "Accounts"
```

A ticket you write yourself with `dk add` starts without this.

A proposal is accepted only inside an epic. One an auditor makes belongs to none, so you
or the Principal move it first; no other agent can, and only a proposal is moved.
Only you can decide: ask the Principal to explain a proposal or to look into it first, but
`dk` refuses the decision to any agent.

A coder may also end its work with one line for you, such as where it departed from the
ticket or what it is unsure of; `dk show N` has it as `coder-1 noted: ...`. The reviewers
are not shown it.

### The night shift

`dk night` writes every audit and then works like `dk run`. It needs an auditor. It leaves
out an audit that is still unfinished, and one whose last report the project has not
changed since, so the same findings do not come back every morning. It also writes a
documentation run when one is due (see *Documentation* above).

In a project that names `[components]`, the night shift audits each component instead,
and only those with a change within their paths since their last report. The whole project
is then not audited at night, and a change outside every component brings no audit, unless
`whole_project_at_night = true` is under `[audit]`.

The night shift has three parts, and `dk night PART` does one alone:

- `audit` writes the audits and carries them out; no coder is set to work.
- `document` writes a documentation run, where one is due, and carries it out. It needs a
  documenter.
- `tickets` goes on with the unfinished tickets and writes nothing. It needs no auditor.

To have the night shift, or one part, start by itself, give its times as a crontab line
does: minute, hour, day of the month, month, weekday (0 or 7 is Sunday; names such as `sat`
and `jan` are taken too).

```bash
dk night audit --at "30 2 * * 6"       # audits, Saturdays at 02:30; starts nothing now
dk night audit code suite --at "0 4 * * 0"   # only these kinds of audit, Sundays at 04:00
dk night document --at "0 3 * * 1,4"   # documentation, Mondays and Thursdays at 03:00
dk night tickets --at "30 2 * * *"     # tickets, every day at 02:30
dk night --at "30 2 * * *"             # or all of it at once, every day
dk night --list                        # what starts by itself on this computer
dk night audit --off                   # the audits no longer; without a part, nothing does
```

Giving a part new times replaces its old ones. The times belong to this computer and are
kept nowhere in the project: changing them needs no commit and no `dk talk` started again.
Two parts set for the same time take turns.

This uses your system's own timers (systemd, for your account); the computer must be on,
and where you are not kept logged in, `loginctl enable-linger` lets it run without you. On
macOS it uses launchd instead: you must be logged in, and a Mac asleep at that time starts
the night shift when it wakes. On a system with neither, have your own scheduler run
`dk night`. In the morning, `dk status` lists what was proposed.

Only one of `dk run`, `dk talk` and `dk night` works on a project at a time: a night shift
that finds work going on writes its audits and leaves them to it.

### A test run of your own at night

A project may run its whole test suite by itself, with its own script and timer, on what
was merged that day. Have the script end by handing `dk` what it found, or nobody reads it:

```bash
# the suite ran on $COMMIT and wrote what failed to night.txt
dk --project /path/to/project triage night.txt --commit "$COMMIT"
```

Call it only when something failed. The report is yours to shape, as text or JSON: say
what failed and how to see it fail, not the whole output; of more than 60 000 characters
only both ends are kept. `--commit` takes the hash of the commit the suite ran on.

The agent you have as Principal reads it, with instructions of its own for this, in a
throwaway copy: it proposes a ticket for each cause, and they wait for you as every
proposal does (`dk show N` names the report and its commit). It is shown the tickets
there are, so a fault that is still not mended the next night is not proposed again: it
is noted on the ticket that covers it, as `seen again`. A report on a commit that was
already read is noted and not read: nothing was merged in between.

The command returns when the report has been read, which can take as long as one job of
the agent; give the script's timer that much time. Where `dk talk` or `dk run` is at work
on the project, it reads the report instead and the command returns at once.

## 8. Every command

`dk --help` and `dk COMMAND --help` give every option. `dk run`, `dk talk` and `dk night`
take `--no-tabs` to open no Herdr tabs.

```bash
dk init --model MODEL [--program pi|claude|codex] [--server ADDRESS]   # sections 3, 10
dk check
dk talk
dk run                                 # work on every unfinished ticket, then exit
dk night [audit|document|tickets] [--at "30 2 * * 6" | --off | --list]   # section 7
dk epic "Accounts" --spec "Goal: ... Includes: ... Excludes: ..."   # without --spec, show it
dk add "Title" --spec "What is wanted and how to tell it is done" --epic "Accounts"
dk add "Next" --spec "..." --epic "Accounts" --after 1   # not started until ticket 1 is merged
dk add "Test server" --spec "..." --epic "Accounts" --no-behaviour-tests   # nothing a user sees
dk status [--watch]
dk show 1
dk follow .devkit/logs/coder-1.log     # one agent's work in colour, as it grows
dk retry 1 [--note "..."] [--no-behaviour-tests]   # section 5
dk edit 1 [--title "..."] [--spec "..."]
dk pause 1
dk cancel 1
dk approve 1 [--no-behaviour-tests]    # sections 6, 7; --epic "Accounts": all that wait in it
dk reject 1 --note "what to change"
dk propose "Title" --spec "..." [--epic "Accounts"]
dk move 1 --epic "Accounts" | --no-epic
dk trust ["Accounts"] [--withdraw]     # section 6
dk close "Accounts"                    # section 5
dk reopen "Accounts"
dk audit security|performance|tests [COMPONENT] [--note "..."]   # section 7
dk document [--note "..."]
dk triage night.txt --commit HASH      # a report from outside; section 7
dk seen 14 [--note "..."]              # its fault was seen again
dk key ADDRESS                         # section 10
dk transfer ADDRESS
```

## 9. Where things are

Everything DevKit keeps is in `.devkit/` inside the project; Git ignores it.

- `.devkit/logs/<agent>.log` — everything each agent did, newest at the bottom, as plain
  text; `dk follow` and the agent tabs show it in colour.
- `.devkit/logs/tickets.log` — progress during `dk talk`.
- `.devkit/logs/ticket-N/attempt-M/check-<name>.log` — full output of each check.
- `.devkit/work/ticket-N/` — the ticket's copy of the code while it is in progress.
- `.devkit/tickets.db` — the ticket list of a project not kept on a server.
- `.devkit/computer.toml` — this computer's own settings, if any (section 3).

Deleting `.devkit/` forgets the tickets of a project not kept on a server; your code and
merged work are not affected.

## 10. The same project on several computers

A server can keep a project's tickets instead of its folder; [the server's
README](../server/README.md) says how to run one. On each computer, once, with the key
whoever runs the server made for it:

```bash
dk key https://THE-SERVER        # asks for the key and keeps it in ~/.config/devkit/keys.toml
```

For a new project, on one computer:

```bash
dk init --model MODEL --server https://THE-SERVER
```

and commit `devkit.toml`, which now says where the tickets are (`[server]`). A project that
already has tickets in its folder is moved instead, with no `dk run`, `dk talk` or `dk night`
going on in it:

```bash
dk transfer https://THE-SERVER
```

Its tickets keep their numbers, epics and history, its Markdown documents under `docs/`
reach the server's page, and `devkit.toml` gains `[server]` for you to commit. A ticket with
work begun stays with this computer. If the command is cut off, give it again. The old list
stays in `.devkit/tickets.db`, unread.

Either way the project needs a Git remote (`git remote add origin ADDRESS`): its code
reaches the other computers through it. Every clone of the project then shows and works the same tickets;
logs and each ticket's copy stay on the computer that does the work.

- Several computers may work the project at once. Each takes a ticket before working on
  it, and the ticket stays with that computer: the others show it as `on NAME` and leave
  it alone. If that computer is gone for good, cancel the ticket and write it again.
  Writing tickets, answering and looking are always possible, from any computer.
- An audit, a documentation run and the lessons of an epic are work on the whole project:
  a computer leaves them for later while another has one going.
- Before it makes a ticket's copy and before a merge, `dk` brings what is at the remote;
  when a ticket is merged, it sends the project there. If the project and the remote went
  different ways, `dk` says so and waits for you to `git pull`. A merge that could not be
  sent is taken back and stops its ticket at `merge`; `dk retry` does it again.
- While the server cannot be reached, as when it is brought up to date, a command says so
  and does nothing. `dk run`, `dk talk`, `dk night` and `dk status --watch` ask again until
  it answers and then go on by themselves.

**The page.** The server has one page for all its projects, at its own address. It opens
locked: type the code whoever runs the server made for you; the browser keeps it until you
press *Lock*, which locks it in every tab. *Light* and *Dark*, beside it, change how it
looks. A project that keeps its tickets in its folder has no page.

- *The board* has a column for each state a ticket goes through and a row for each epic,
  whose own state is marked under its name. A ticket shows its number, its title
  and, while somebody is on it, the name of their computer. In orange is what waits for you:
  an answer, or your approval. The proposals are in the first column.
  *New epic*, under a project's epics, begins one: say its name and what it is for.
- *Which projects.* The board begins with every project. Press the names at the top to see
  only some, or a project's own title to go into it: there you have its board alone, its
  lessons, its documents under *Documentation* and its audit reports under *Audits*, by day,
  the latest first.
- *Above the board* are the tickets merged and the tokens spent today, this week, this month
  and this year, in the projects you see, and who is working now. Press one of these to open
  its ticket; the agent's name there leads to what it is writing.
- *A ticket* opens over the board when you press it: what was asked, your notes and the
  agents', its behaviour tests, what each agent did and all that happened to it. What you can
  decide is at its foot: accept or turn down, approve or send back, answer, pause, give up.
  Its title and text can be changed while it waits for your word: as a proposal, and again
  once its behaviour tests are ready. A note can be added until it ends, and whoever works on
  it next reads it. A proposal can also be deleted, with its history; one you turn down is
  kept as cancelled, with your reason.
- *An epic* opens the same way, and there you can change its name and description and trust
  it. *New ticket* writes a ticket in it, with all those it is to wait for. It stays a
  proposal, which you can still change, until you accept it. While an epic has no ticket you
  can delete it. It is closed with `dk close` (section 5). Once closed it no longer changes;
  until its documentation and its lessons are written it stays on the board and says so.
- *Lessons* has those of the projects you see, with the tickets they come from and how many
  tickets each was given to. There you can write one, change it or remove it.

The page has what each computer sent it. A ticket's behaviour tests arrive when they are
written. While `dk run`, `dk talk` or `dk night` goes on, the computer sends every few
seconds the Markdown files under `docs/` that changed, as they are in its folder, and the
last 200 lines of each agent's work; all of an agent's work stays in `.devkit/logs/`. A
computer that is cut off without ending stays listed as working until it works again.

When a job ends, the computer also sends all the agent wrote in it. A ticket has them on
the page under *What happened*: who, at which step, how it answered, how long it took and
what it spent; each leads to the whole of it. Nothing of this is thrown away.
Bring the server up to date before `dk`: an older server refuses the jobs it is sent.

**Merging by pull request.** With several people on a project, have each ticket merged by a
pull request on GitHub: `merge = "pull-request"` in `devkit.toml`. This works for a project
that keeps its own tickets too. It needs `gh`, GitHub's program, signed in (`gh auth login`)
on every computer that carries tickets out. At its merge `dk` sends the ticket's branch
`ticket/N`, opens the pull request and goes on with other tickets; the list says `waits for
its pull request` and the tickets that follow that one wait. While `dk run` or `dk talk`
go on, `dk` looks at it every half minute: checks that fail on GitHub send the ticket back
to the coder, a branch GitHub finds behind or in conflict gains the main branch (a real
collision goes to the coder), and when nothing is pending or failed `dk` merges it. A pull
request you close without merging stops its ticket. What a person writes in a review on
GitHub is not carried to the coder yet, and the pull request of a ticket you cancel is left
open for you to close.

## 11. Limits to keep in mind

- Agents run as you, with your own settings for their program and full access to your
  machine: Claude and Codex are started with their permission checks and sandbox off, as
  Pi has none. DevKit guards against mistakes, not against an agent that deliberately
  works around it.
- Pi, Claude Code and Codex are known as agent programs; any other command-line agent can
  be plugged in with `command = [...]` (section 3).
