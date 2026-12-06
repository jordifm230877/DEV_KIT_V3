# DevKit 3

A small conductor for a team of coding agents. You write tickets; the program gives each one
to an agent in a separate copy of your code, runs your project's checks itself, and merges
the work only when they pass.

Its goals, in order: simple to use, small enough to read, and built from pieces that can be
replaced one at a time.

- [Getting started](docs/getting-started.md): install it and use it, step by step.
- [The design](docs/design.md): why it is as it is.
- [The glossary](docs/glossary.md): the words these documents use.
- [The server](server/README.md): running one, for a project worked from several computers.

## Status

Working so far (see the [build order](docs/design.md#build-order)): you talk with a
Principal agent that writes the tickets, or write them yourself; a ticket goes from
written to merged through a coder, the project's checks and a verifier that reads the work
and tries it. With a test-writer agent, behaviour tests (Gherkin) are written first, wait
for your approval and are then read-only. With several coders, tickets advance side by
side; merges happen one at a time, each checked together with what was merged before it.
Audits, documentation runs, lessons and a night shift are built too. A server that keeps a
project's tickets for several computers is being built; what is described works today. Tried with a real model through Pi on small
throwaway projects; not yet run on macOS.

## Use

In a Git project, on the branch finished work should be merged into:

```bash
dk init --model MODEL     # writes devkit.toml and AGENTS.md; read them, fill them in, commit
dk check                  # finds what would stop the first ticket
dk talk                   # tell the Principal what you want; the work goes on behind it
```

or, without the conversation:

```bash
dk add "Greeting" --spec "Create greeting.txt containing hello." --epic "Manners"
dk run                    # work on every unfinished ticket
dk status                 # one line per ticket
```

[Getting started](docs/getting-started.md) has how to install it, every setting and every
command; `dk --help` and `dk COMMAND --help` list the commands and their options.

## Develop

Python 3.14 and [uv](https://docs.astral.sh/uv/). No runtime dependencies. Read
[AGENTS.md](AGENTS.md) first.

```bash
uv sync
uv run ruff format --check . && uv run ruff check . && uv run mypy && uv run pytest -q
```
